"""
Integration tests through the real FastAPI app + a real (in-memory by
default) database — not mocks — since the schedule-week auto-link is
exactly the kind of thing that looks right in isolation and isn't.
"""


def test_create_session_links_to_schedule_week(client, sample_user, sample_schedule_week):
    response = client.post(
        "/sessions",
        params={"user_id": str(sample_user.id)},
        json={"date": "2027-01-06", "session_type": "aerobic_arc", "effort": 4, "pain": 0},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["schedule_week_id"] == str(sample_schedule_week.id)
    assert body["session_type"] == "aerobic_arc"


def test_create_session_outside_any_schedule_week_has_null_week(client, sample_user):
    response = client.post(
        "/sessions",
        params={"user_id": str(sample_user.id)},
        json={"date": "2020-01-01", "session_type": "rest"},
    )
    assert response.status_code == 201
    assert response.json()["schedule_week_id"] is None


def test_get_session_round_trips(client, sample_user):
    created = client.post(
        "/sessions",
        params={"user_id": str(sample_user.id)},
        json={"date": "2027-01-06", "effort": 5},
    ).json()

    fetched = client.get(f"/sessions/{created['id']}")
    assert fetched.status_code == 200
    assert fetched.json() == created


def test_get_missing_session_returns_404(client):
    import uuid

    response = client.get(f"/sessions/{uuid.uuid4()}")
    assert response.status_code == 404


def test_list_sessions_orders_most_recent_first(client, sample_user):
    client.post("/sessions", params={"user_id": str(sample_user.id)}, json={"date": "2027-01-01"})
    client.post("/sessions", params={"user_id": str(sample_user.id)}, json={"date": "2027-01-10"})

    response = client.get("/sessions", params={"user_id": str(sample_user.id)})
    dates = [row["date"] for row in response.json()]
    assert dates == ["2027-01-10", "2027-01-01"]
