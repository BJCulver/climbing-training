"""Through the real FastAPI app into moto DynamoDB — no repository mocks."""

import uuid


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
