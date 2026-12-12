"""Through the real FastAPI app into moto DynamoDB — no repository mocks."""

import uuid


def test_create_session_links_to_schedule_week(client, sample_user, sample_schedule_week):
    response = client.post(
        "/sessions",
        params={"user_id": str(sample_user.user_id)},
        json={"date": "2027-01-06", "session_type": "aerobic_arc", "effort": 4, "pain": 0},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["schedule_week_start"] == "2027-01-04"
    assert body["session_type"] == "aerobic_arc"


def test_create_session_outside_any_schedule_week_has_null_week(client, sample_user):
    response = client.post(
        "/sessions",
        params={"user_id": str(sample_user.user_id)},
        json={"date": "2020-01-01", "session_type": "rest"},
    )
    assert response.status_code == 201
    assert response.json()["schedule_week_start"] is None


def test_create_session_rejects_out_of_range_effort(client, sample_user):
    response = client.post(
        "/sessions",
        params={"user_id": str(sample_user.user_id)},
        json={"date": "2027-01-06", "effort": 11},
    )
    assert response.status_code == 422


def test_get_session_round_trips(client, sample_user):
    created = client.post(
        "/sessions", params={"user_id": str(sample_user.user_id)}, json={"date": "2027-01-06"}
    ).json()

    fetched = client.get(f"/sessions/{created['session_id']}")
    assert fetched.status_code == 200
    assert fetched.json() == created


def test_get_missing_session_returns_404(client):
    assert client.get(f"/sessions/{uuid.uuid4()}").status_code == 404


def test_list_sessions_orders_most_recent_first(client, sample_user):
    for day in ["2027-01-01", "2027-01-10", "2027-01-05"]:
        client.post("/sessions", params={"user_id": str(sample_user.user_id)}, json={"date": day})

    response = client.get("/sessions", params={"user_id": str(sample_user.user_id)})
    assert [row["date"] for row in response.json()] == ["2027-01-10", "2027-01-05", "2027-01-01"]


def test_list_sessions_is_scoped_to_user(client, sample_user):
    client.post(
        "/sessions", params={"user_id": str(sample_user.user_id)}, json={"date": "2027-01-01"}
    )
    client.post("/sessions", params={"user_id": str(uuid.uuid4())}, json={"date": "2027-01-02"})

    response = client.get("/sessions", params={"user_id": str(sample_user.user_id)})
    assert [row["date"] for row in response.json()] == ["2027-01-01"]
