"""/plan endpoints against the real seeded Cycle 1 plan in moto DynamoDB."""

import pytest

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
