import uuid


def _post(client, **body):
    return client.post("/workout-entries", json={"metrics": {}, **body})


def test_create_and_list_workout_entries(auth_client):
    created = _post(
        auth_client,
        date="2027-01-06",
        exercise="Max Hang - Half Crimp 20mm",
        metrics={"added_weight_lb": 25, "hang_duration_sec": 10},
        rpe=8,
    )
    assert created.status_code == 201
    assert created.json()["metrics"] == {"added_weight_lb": 25, "hang_duration_sec": 10}
    assert len(auth_client.get("/workout-entries").json()) == 1


def test_fractional_metrics_survive_the_decimal_round_trip(auth_client):
    """DynamoDB stores numbers as Decimal; 152.5 must come back as 152.5."""
    _post(auth_client, date="2027-01-06", exercise="Bodyweight", metrics={"weight_lb": 152.5})
    assert auth_client.get("/workout-entries").json()[0]["metrics"] == {"weight_lb": 152.5}


def test_list_filters_by_exercise_via_gsi(auth_client):
    for exercise, day in [
        ("Deadlift", "2027-01-06"),
        ("Bodyweight", "2027-01-06"),
        ("Deadlift", "2027-01-13"),
    ]:
        _post(auth_client, date=day, exercise=exercise)

    results = auth_client.get("/workout-entries", params={"exercise": "Deadlift"}).json()
    assert [r["exercise"] for r in results] == ["Deadlift", "Deadlift"]
    assert [r["date"] for r in results] == ["2027-01-13", "2027-01-06"]


def test_exercise_filter_does_not_prefix_match(auth_client):
    _post(auth_client, date="2027-01-06", exercise="Deadlift")
    _post(auth_client, date="2027-01-06", exercise="Deadlift Romanian")

    results = auth_client.get("/workout-entries", params={"exercise": "Deadlift"}).json()
    assert [r["exercise"] for r in results] == ["Deadlift"]


def test_entries_are_scoped_to_user(client, act_as, sample_user, other_user):
    act_as(other_user)
    _post(client, date="2027-01-06", exercise="theirs")
    act_as(sample_user)
    assert client.get("/workout-entries").json() == []


def test_rejects_entry_pointing_at_nonexistent_session(auth_client):
    response = _post(auth_client, date="2027-01-06", exercise="x", session_id=str(uuid.uuid4()))
    assert response.status_code == 422


def test_rejects_entry_pointing_at_another_users_session(client, act_as, sample_user, other_user):
    act_as(other_user)
    theirs = client.post("/sessions", json={"date": "2027-01-06"}).json()

    act_as(sample_user)
    response = _post(client, date="2027-01-06", exercise="x", session_id=theirs["session_id"])
    assert response.status_code == 422


def test_accepts_entry_linked_to_own_session(auth_client):
    session = auth_client.post("/sessions", json={"date": "2027-01-06"}).json()

    response = _post(auth_client, date="2027-01-06", exercise="x", session_id=session["session_id"])
    assert response.status_code == 201
    assert response.json()["session_id"] == session["session_id"]
