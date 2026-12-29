"""/plan endpoints against the real seeded Cycle 1 plan in moto DynamoDB."""

import pytest

from app import dynamo
from app.dynamo import ConflictError
from app.repositories import plans as plans_repo
from scripts.seed_cycle_1 import seed


@pytest.fixture()
def seeded(sample_user):
    seed(sample_user.user_id)


def test_week_shows_block_targets_and_progress(auth_client, seeded):
    auth_client.post(
        "/sessions",
        json={"date": "2026-12-29", "session_type": "limit_boulder", "extra_types": ["prehab"]},
    )

    body = auth_client.get("/plan/week", params={"today": "2026-12-30"}).json()

    assert body["block_name"] == "Aerobic Base"
    assert body["week"]["label"] == "Aerobic Base - Wk1 (Cycle 1)"
    targets = {t["session_type"]: t for t in body["adherence"]["targets"]}
    assert targets["limit_boulder"]["done"] == 1
    assert targets["prehab"] == {**targets["prehab"], "done": 1, "target": 2, "status": "on_track"}
    assert body["adherence"]["days_left"] == 5


def test_week_for_an_explicit_date(auth_client, seeded):
    body = auth_client.get(
        "/plan/week", params={"on_date": "2027-02-03", "today": "2027-02-03"}
    ).json()
    assert body["block_name"] == "Strength"
    assert body["week"]["week_number"] == 1


def test_week_outside_the_schedule_is_null(auth_client, seeded):
    assert auth_client.get("/plan/week", params={"today": "2030-01-01"}).json() is None


def test_history_lists_started_weeks_newest_first_with_deviations(auth_client, seeded):
    # Base Wk1 (Dec 28 - Jan 3): only one ARC logged, then the week ends.
    auth_client.post("/sessions", json={"date": "2026-12-28", "session_type": "aerobic_arc"})

    history = auth_client.get("/plan/history", params={"today": "2027-01-05"}).json()

    labels = [w["week"]["label"] for w in history]
    assert labels[0] == "Aerobic Base - Wk2 (Cycle 1)"  # current week first
    assert labels[-1] == "Maintenance (pre-trip) - Cycle 1"
    base_wk1 = next(w for w in history if w["week"]["label"].startswith("Aerobic Base - Wk1"))
    assert base_wk1["adherence"]["status"] == "missed"
    assert "Missed prehab: 0/2" in base_wk1["adherence"]["callouts"]


def test_history_excludes_weeks_that_havent_started(auth_client, seeded):
    history = auth_client.get("/plan/history", params={"today": "2026-12-14"}).json()
    assert [w["week"]["label"] for w in history] == ["Maintenance (pre-trip) - Cycle 1"]


def test_week_without_a_matching_template_week_has_no_targets(auth_client, sample_user):
    from datetime import date

    from app.domain import BlockTemplate, ScheduleWeek
    from app.repositories import plans as plans_repo
    from app.repositories import schedule as schedule_repo

    import uuid

    template = plans_repo.put_template(BlockTemplate(user_id=sample_user.user_id, name="Empty"))
    schedule_repo.put_week(
        ScheduleWeek(
            user_id=sample_user.user_id,
            week_start_date=date(2027, 6, 7),
            week_end_date=date(2027, 6, 13),
            cycle_id=uuid.uuid4(),
            block_template_id=template.template_id,
            week_number=3,
            label="orphan",
        )
    )
    body = auth_client.get("/plan/week", params={"today": "2027-06-08"}).json()
    assert body["block_name"] == "Empty"
    assert body["prescription"]["targets"] == []
    assert body["adherence"]["status"] == "met"


def test_week_with_a_deleted_template(auth_client, sample_user):
    import uuid
    from datetime import date

    from app.domain import ScheduleWeek
    from app.repositories import schedule as schedule_repo

    schedule_repo.put_week(
        ScheduleWeek(
            user_id=sample_user.user_id,
            week_start_date=date(2027, 6, 7),
            week_end_date=date(2027, 6, 13),
            cycle_id=uuid.uuid4(),
            block_template_id=uuid.uuid4(),
            week_number=1,
            label="dangling",
        )
    )
    body = auth_client.get("/plan/week", params={"today": "2027-06-08"}).json()
    assert body["block_name"] == "(missing template)"


def test_upcoming_returns_the_next_week_before_the_plan_starts(auth_client, seeded):
    body = auth_client.get("/plan/upcoming", params={"today": "2026-12-12"}).json()
    assert body["week"]["label"] == "Maintenance (pre-trip) - Cycle 1"
    assert body["week"]["week_start_date"] == "2026-12-14"
    assert [t["session_type"] for t in body["prescription"]["targets"]] == ["prehab"]


def test_upcoming_skips_weeks_already_started(auth_client, seeded):
    body = auth_client.get("/plan/upcoming", params={"today": "2026-12-15"}).json()
    assert body["week"]["label"] == "Trip / Rest - Cycle 1"


def test_upcoming_is_null_after_the_last_week(auth_client, seeded):
    assert auth_client.get("/plan/upcoming", params={"today": "2030-01-01"}).json() is None


def _deload(auth_client):
    weeks = auth_client.get("/plan/weeks", params={"today": "2026-12-12"}).json()
    return next(w for w in weeks if w["block_name"] == "Deload")


def test_all_weeks_are_returned_chronologically(auth_client, seeded):
    weeks = auth_client.get("/plan/weeks", params={"today": "2026-12-12"}).json()
    assert len(weeks) == 19
    starts = [w["week"]["week_start_date"] for w in weeks]
    assert starts == sorted(starts)
    assert weeks[0]["block_name"] == "Maintenance"


def test_editing_a_target_updates_every_week_sharing_that_template_week(auth_client, seeded):
    deload = _deload(auth_client)
    url = (
        f"/plan/templates/{deload['week']['block_template_id']}"
        f"/weeks/{deload['week']['week_number']}/targets/prehab"
    )
    response = auth_client.put(url, json={"count": 3, "max_count": 4})
    assert response.status_code == 200
    prehab = next(t for t in response.json()["targets"] if t["session_type"] == "prehab")
    assert (prehab["count"], prehab["max_count"]) == (3, 4)
    assert prehab["description"] == "15-20 min wrist + shoulder circuit"  # kept

    weeks = auth_client.get("/plan/weeks", params={"today": "2026-12-12"}).json()
    deloads = [w for w in weeks if w["block_name"] == "Deload"]
    assert len(deloads) == 2
    for w in deloads:
        t = next(t for t in w["prescription"]["targets"] if t["session_type"] == "prehab")
        assert t["count"] == 3


def test_adding_and_removing_a_target(auth_client, seeded):
    deload = _deload(auth_client)
    base = f"/plan/templates/{deload['week']['block_template_id']}/weeks/1/targets"

    added = auth_client.put(f"{base}/strength_board", json={"count": 1}).json()
    assert any(t["session_type"] == "strength_board" for t in added["targets"])

    removed = auth_client.put(f"{base}/strength_board", json={"count": 0}).json()
    assert not any(t["session_type"] == "strength_board" for t in removed["targets"])


def test_cap_below_target_is_rejected(auth_client, seeded):
    deload = _deload(auth_client)
    url = f"/plan/templates/{deload['week']['block_template_id']}/weeks/1/targets/prehab"
    assert auth_client.put(url, json={"count": 3, "max_count": 1}).status_code == 422


def test_editing_unknown_or_foreign_template_is_404(
    client, act_as, other_user, auth_client, seeded
):
    import uuid

    deload = _deload(auth_client)
    assert (
        auth_client.put(
            f"/plan/templates/{uuid.uuid4()}/weeks/1/targets/prehab", json={"count": 1}
        ).status_code
        == 404
    )
    assert (
        auth_client.put(
            f"/plan/templates/{deload['week']['block_template_id']}/weeks/9/targets/prehab",
            json={"count": 1},
        ).status_code
        == 404
    )
    act_as(other_user)
    assert (
        client.put(
            f"/plan/templates/{deload['week']['block_template_id']}/weeks/1/targets/prehab",
            json={"count": 1},
        ).status_code
        == 404
    )


def _set_target(client, template_id, session_type, count):
    url = f"/plan/templates/{template_id}/weeks/1/targets/{session_type}"
    return client.put(url, json={"count": count, "max_count": None})


@pytest.fixture()
def base_template(seeded, sample_user):
    return plans_repo.find_template_by_name(sample_user.user_id, "Aerobic Base")


def test_two_edits_at_once_are_both_kept(auth_client, base_template, monkeypatch):
    real = plans_repo.get_template
    calls = []

    def edited_meanwhile(*args):
        template = real(*args)
        calls.append(1)
        if len(calls) == 1:
            assert _set_target(auth_client, args[1], "prehab", 6).status_code == 200
        return template

    monkeypatch.setattr(plans_repo, "get_template", edited_meanwhile)
    response = _set_target(auth_client, base_template.template_id, "rope_day", 5)
    assert response.status_code == 200

    saved = real(base_template.user_id, base_template.template_id)
    week = next(w for w in saved.weeks if w.week_number == 1)
    counts = {t.session_type: t.count for t in week.prescription.targets}
    assert (counts["prehab"], counts["rope_day"]) == (6, 5)


def test_an_edit_that_keeps_losing_says_so(auth_client, base_template, monkeypatch):
    def _always_beaten(_template):
        raise ConflictError

    monkeypatch.setattr(plans_repo, "replace_template", _always_beaten)
    assert _set_target(auth_client, base_template.template_id, "prehab", 6).status_code == 409


def test_a_template_saved_before_versions_can_be_edited(auth_client, base_template):
    table = dynamo.table("block_templates")
    key = {"user_id": str(base_template.user_id), "template_id": str(base_template.template_id)}
    table.update_item(Key=key, UpdateExpression="REMOVE version")
    assert _set_target(auth_client, base_template.template_id, "prehab", 6).status_code == 200
