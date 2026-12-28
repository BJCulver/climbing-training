"""/session-types, and the routes that validate against the user's list."""

from datetime import date

import pytest

from app.domain import (
    AiStatus,
    BlockTemplate,
    PlanTarget,
    Prescription,
    Session,
    SessionTypeDef,
    TemplateWeek,
    WorkoutEntry,
)
from app.repositories import plans as plans_repo
from app.repositories import sessions as sessions_repo
from app.repositories import users as users_repo
from app.repositories import workouts as workouts_repo
from app.session_types import DEFAULT_SESSION_TYPES, key_for_label


def _keys(client):
    return [t["key"] for t in client.get("/session-types").json()]


def _add(client, label="Campus board", abbr="CB", **extra):
    return client.post("/session-types", json={"label": label, "abbr": abbr, **extra})


def test_defaults_until_edited(auth_client, sample_user):
    listed = auth_client.get("/session-types").json()
    assert listed == [t.model_dump() for t in DEFAULT_SESSION_TYPES]
    assert users_repo.get(sample_user.user_id).session_types is None  # reading saves nothing


def test_added_type_can_be_logged(auth_client):
    created = _add(auth_client, " Campus board ")
    assert created.status_code == 201
    assert created.json() == {
        "key": "campus_board",
        "label": "Campus board",
        "abbr": "CB",
        "tracked": True,
        "archived": False,
    }
    assert _keys(auth_client) == [*(t.key for t in DEFAULT_SESSION_TYPES), "campus_board"]
    logged = auth_client.post(
        "/sessions", json={"date": "2027-01-06", "session_type": "campus_board"}
    )
    assert logged.status_code == 201


@pytest.mark.parametrize(
    "body", [{"label": "  ", "abbr": "X"}, {"label": "Yoga", "abbr": "TOOLONG"}, {"label": "Yoga"}]
)
def test_invalid_types_are_rejected(auth_client, body):
    assert auth_client.post("/session-types", json=body).status_code == 422


def test_editing_keeps_the_key(auth_client):
    edited = auth_client.patch(
        "/session-types/rope_day", json={"label": "Lead day", "key": "sneaky", "tracked": False}
    ).json()
    assert edited == {
        "key": "rope_day",
        "label": "Lead day",
        "abbr": "RD",
        "tracked": False,
        "archived": False,
    }
    assert edited in auth_client.get("/session-types").json()


def test_duplicate_labels_are_rejected_but_recasing_your_own_is_fine(auth_client):
    assert _add(auth_client, "PREHAB").status_code == 409
    url = "/session-types/rope_day"
    assert auth_client.patch(url, json={"label": "prehab"}).status_code == 409
    assert auth_client.patch(url, json={"label": "ROPE DAY"}).status_code == 200


def test_hiding_and_unhiding(auth_client):
    url = "/session-types/fingerboard"
    assert auth_client.patch(url, json={"archived": True}).json()["archived"] is True
    assert "fingerboard" in _keys(auth_client)
    clash = _add(auth_client, "Fingerboard")
    assert clash.status_code == 409 and "(hidden)" in clash.json()["detail"]
    assert auth_client.patch(url, json={"archived": False}).json()["archived"] is False


def test_unused_type_can_be_deleted_and_then_isnt_accepted(auth_client):
    assert auth_client.delete("/session-types/rope_day").status_code == 204
    assert "rope_day" not in _keys(auth_client)
    rejected = auth_client.post(
        "/sessions", json={"date": "2027-01-06", "session_type": "rope_day"}
    )
    assert rejected.status_code == 422


@pytest.mark.parametrize("status", [AiStatus.none, AiStatus.ready_for_review])
@pytest.mark.parametrize(
    "types", [{"session_type": "rope_day"}, {"session_type": "rest", "extra_types": ["rope_day"]}]
)
def test_type_used_by_a_session_cant_be_deleted(auth_client, sample_user, types, status):
    sessions_repo.put(
        Session(user_id=sample_user.user_id, date=date(2027, 1, 6), ai_status=status, **types)
    )
    response = auth_client.delete("/session-types/rope_day")
    assert response.status_code == 409
    assert "sessions" in response.json()["detail"]
    assert "rope_day" in _keys(auth_client)


def test_type_used_by_a_plan_cant_be_deleted(auth_client, sample_user):
    targets = [PlanTarget(session_type="rope_day", count=1)]
    plans_repo.put_template(
        BlockTemplate(
            user_id=sample_user.user_id,
            name="Base",
            weeks=[TemplateWeek(week_number=1, prescription=Prescription(targets=targets))],
        )
    )
    response = auth_client.delete("/session-types/rope_day")
    assert response.status_code == 409
    assert "your plan" in response.json()["detail"]


def test_unknown_type_is_404(auth_client):
    assert auth_client.patch("/session-types/nope", json={"abbr": "N"}).status_code == 404
    assert auth_client.delete("/session-types/nope").status_code == 404


def test_lists_are_per_user(client, act_as, sample_user, other_user):
    act_as(sample_user)
    _add(client)
    act_as(other_user)
    assert "campus_board" not in _keys(client)
    response = client.post("/sessions", json={"date": "2027-01-06", "session_type": "campus_board"})
    assert response.status_code == 422


def test_edits_start_from_the_saved_user_not_a_stale_one(client, sample_user):
    """current_user reads a lagging index; a second edit mustn't undo the first."""
    from app.auth import current_user
    from app.main import app

    app.dependency_overrides[current_user] = lambda: sample_user.model_copy()
    _add(client, "Campus board", "CB")
    _add(client, "Yoga", "YG")
    assert _keys(client)[-2:] == ["campus_board", "yoga"]


@pytest.mark.parametrize(
    "types", [{"session_type": "nope"}, {"session_type": "rest", "extra_types": ["nope"]}]
)
def test_unknown_types_are_rejected_on_create_and_confirm(auth_client, sample_user, types):
    created = auth_client.post("/sessions", json={"date": "2027-01-06", **types})
    assert created.status_code == 422

    draft = sessions_repo.put(
        Session(
            user_id=sample_user.user_id,
            date=date(2027, 1, 6),
            ai_status=AiStatus.ready_for_review,
        )
    )
    workouts_repo.put(
        WorkoutEntry(
            user_id=sample_user.user_id,
            session_id=draft.session_id,
            date=draft.date,
            exercise="hangs",
        )
    )
    confirmed = auth_client.post(f"/sessions/{draft.session_id}/confirm", json=types)
    assert confirmed.status_code == 422
    assert sessions_repo.get(draft.session_id).ai_status == AiStatus.ready_for_review
    assert len(workouts_repo.list_for_user(sample_user.user_id)) == 1  # entries untouched


def test_archived_type_is_still_accepted(auth_client, sample_user):
    sample_user.session_types = [SessionTypeDef(key="yoga", label="Yoga", abbr="YG", archived=True)]
    users_repo.put(sample_user)
    response = auth_client.post("/sessions", json={"date": "2027-01-06", "session_type": "yoga"})
    assert response.status_code == 201


def test_plan_target_must_be_a_known_type(auth_client, sample_user):
    template = plans_repo.put_template(
        BlockTemplate(
            user_id=sample_user.user_id,
            name="Base",
            weeks=[TemplateWeek(week_number=1, prescription=Prescription())],
        )
    )
    base = f"/plan/templates/{template.template_id}/weeks/1/targets"
    assert auth_client.put(f"{base}/nope", json={"count": 1}).status_code == 422
    assert auth_client.put(f"{base}/prehab", json={"count": 1}).status_code == 200


def test_keys_from_labels():
    assert key_for_label("Campus board!", set()) == "campus_board"
    assert key_for_label("Yoga", {"yoga", "yoga_2"}) == "yoga_3"
    assert key_for_label("瑜伽", set()) == "type"
    assert len(key_for_label("x" * 40, {"x" * 36})) <= 40
