"""Through the real FastAPI app into moto DynamoDB — no repository mocks."""

import uuid
from datetime import date

import pytest

from app.domain import AiStatus, Session
from app.repositories import sessions as sessions_repo
from app.routers import sessions as sessions_router


def test_create_session_links_to_schedule_week(auth_client, sample_schedule_week):
    response = auth_client.post(
        "/sessions",
        json={"date": "2027-01-06", "session_type": "aerobic_arc", "effort": 4, "pain": 0},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["schedule_week_start"] == "2027-01-04"
    assert body["session_type"] == "aerobic_arc"


def test_create_session_outside_any_schedule_week_has_null_week(auth_client):
    response = auth_client.post("/sessions", json={"date": "2020-01-01", "session_type": "rest"})
    assert response.status_code == 201
    assert response.json()["schedule_week_start"] is None


def test_create_session_rejects_out_of_range_effort(auth_client):
    response = auth_client.post("/sessions", json={"date": "2027-01-06", "effort": 11})
    assert response.status_code == 422


def test_get_session_round_trips(auth_client):
    created = auth_client.post("/sessions", json={"date": "2027-01-06"}).json()

    fetched = auth_client.get(f"/sessions/{created['session_id']}")
    assert fetched.status_code == 200
    assert fetched.json() == created


def test_get_missing_session_returns_404(auth_client):
    assert auth_client.get(f"/sessions/{uuid.uuid4()}").status_code == 404


def test_cannot_read_another_users_session(client, act_as, sample_user, other_user):
    act_as(other_user)
    theirs = client.post("/sessions", json={"date": "2027-01-06"}).json()

    act_as(sample_user)
    assert client.get(f"/sessions/{theirs['session_id']}").status_code == 404


def test_list_sessions_orders_most_recent_first(auth_client):
    for day in ["2027-01-01", "2027-01-10", "2027-01-05"]:
        auth_client.post("/sessions", json={"date": day})

    response = auth_client.get("/sessions")
    assert [row["date"] for row in response.json()] == ["2027-01-10", "2027-01-05", "2027-01-01"]


def test_list_sessions_is_scoped_to_user(client, act_as, sample_user, other_user):
    act_as(sample_user)
    client.post("/sessions", json={"date": "2027-01-01"})
    act_as(other_user)
    client.post("/sessions", json={"date": "2027-01-02"})

    act_as(sample_user)
    assert [row["date"] for row in client.get("/sessions").json()] == ["2027-01-01"]


@pytest.fixture()
def logged(auth_client) -> str:
    """A logged session's URL, with one measurement."""
    created = auth_client.post("/sessions", json={"date": "2027-01-06", "effort": 7}).json()
    entry = {"date": "2027-01-06", "session_id": created["session_id"], "exercise": "Deadlift"}
    assert auth_client.post("/workout-entries", json=entry).status_code == 201
    return f"/sessions/{created['session_id']}"


def test_a_logged_session_can_be_corrected(auth_client, logged):
    response = auth_client.put(logged, json={"date": "2027-01-06", "effort": 4, "notes": "easy"})
    assert response.status_code == 200
    saved = auth_client.get(logged).json()
    assert (saved["effort"], saved["notes"]) == (4, "easy")
    assert len(auth_client.get(f"{logged}/workout-entries").json()) == 1


def test_moving_a_session_takes_its_week_and_measurements_along(
    auth_client, logged, sample_schedule_week
):
    response = auth_client.put(logged, json={"date": "2027-02-20"})
    assert response.json()["schedule_week_start"] is None  # outside the only week

    response = auth_client.put(logged, json={"date": "2027-01-08"})
    assert response.json()["schedule_week_start"] == "2027-01-04"
    assert [s["date"] for s in auth_client.get("/sessions").json()] == ["2027-01-08"]
    [entry] = auth_client.get("/workout-entries").json()
    assert (entry["date"], entry["exercise"]) == ("2027-01-08", "Deadlift")


def test_a_session_deleted_while_it_is_corrected_stays_deleted(auth_client, logged, monkeypatch):
    real = sessions_router._week_start_for

    def deleted_meanwhile(*args):
        auth_client.delete(logged)
        return real(*args)

    monkeypatch.setattr(sessions_router, "_week_start_for", deleted_meanwhile)
    assert auth_client.put(logged, json={"date": "2027-01-06"}).status_code == 409
    assert auth_client.get(logged).status_code == 404


def test_a_draft_cannot_skip_review(auth_client, sample_user):
    draft = sessions_repo.put(
        Session(
            user_id=sample_user.user_id,
            date=date(2027, 1, 6),
            ai_status=AiStatus.ready_for_review,
        )
    )
    response = auth_client.put(f"/sessions/{draft.session_id}", json={"date": "2027-01-06"})
    assert response.status_code == 409


def test_cannot_correct_another_users_session(client, act_as, sample_user, other_user):
    act_as(sample_user)
    session = client.post("/sessions", json={"date": "2027-01-06"}).json()
    act_as(other_user)
    url = f"/sessions/{session['session_id']}"
    assert client.put(url, json={"date": "2027-01-06"}).status_code == 404


@pytest.mark.parametrize("day", ["9999-01-06", "0207-01-06"])
def test_a_mistyped_year_is_refused(auth_client, day):
    assert auth_client.post("/sessions", json={"date": day}).status_code == 422
