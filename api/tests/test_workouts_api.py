import uuid


def test_create_and_list_workout_entries(client, sample_user):
    created = client.post(
        "/workout-entries",
        params={"user_id": str(sample_user.user_id)},
        json={
            "date": "2027-01-06",
            "exercise": "Max Hang - Half Crimp 20mm",
            "metrics": {"added_weight_lb": 25, "hang_duration_sec": 10},
            "rpe": 8,
        },
    )
    assert created.status_code == 201
    assert created.json()["metrics"] == {"added_weight_lb": 25, "hang_duration_sec": 10}

    listed = client.get("/workout-entries", params={"user_id": str(sample_user.user_id)})
    assert len(listed.json()) == 1


def test_fractional_metrics_survive_the_decimal_round_trip(client, sample_user):
    """DynamoDB stores numbers as Decimal; 2.5 must come back as 2.5, not '2.5' or 2."""
    client.post(
        "/workout-entries",
        params={"user_id": str(sample_user.user_id)},
        json={"date": "2027-01-06", "exercise": "Bodyweight", "metrics": {"weight_lb": 152.5}},
    )
    listed = client.get("/workout-entries", params={"user_id": str(sample_user.user_id)})
    assert listed.json()[0]["metrics"] == {"weight_lb": 152.5}


def test_list_filters_by_exercise_via_gsi(client, sample_user):
    params = {"user_id": str(sample_user.user_id)}
    for exercise, day in [
        ("Deadlift", "2027-01-06"),
        ("Bodyweight", "2027-01-06"),
        ("Deadlift", "2027-01-13"),
    ]:
        client.post(
            "/workout-entries",
            params=params,
            json={"date": day, "exercise": exercise, "metrics": {}},
        )

    response = client.get("/workout-entries", params={**params, "exercise": "Deadlift"})
    results = response.json()
    assert [r["exercise"] for r in results] == ["Deadlift", "Deadlift"]
    assert [r["date"] for r in results] == ["2027-01-13", "2027-01-06"]


def test_exercise_filter_does_not_prefix_match(client, sample_user):
    params = {"user_id": str(sample_user.user_id)}
    client.post(
        "/workout-entries",
        params=params,
        json={"date": "2027-01-06", "exercise": "Deadlift", "metrics": {}},
    )
    client.post(
        "/workout-entries",
        params=params,
        json={"date": "2027-01-06", "exercise": "Deadlift Romanian", "metrics": {}},
    )

    response = client.get("/workout-entries", params={**params, "exercise": "Deadlift"})
    assert [r["exercise"] for r in response.json()] == ["Deadlift"]


def test_rejects_entry_pointing_at_nonexistent_session(client, sample_user):
    response = client.post(
        "/workout-entries",
        params={"user_id": str(sample_user.user_id)},
        json={"date": "2027-01-06", "exercise": "x", "session_id": str(uuid.uuid4())},
    )
    assert response.status_code == 422


def test_rejects_entry_pointing_at_another_users_session(client, sample_user):
    other = client.post(
        "/sessions", params={"user_id": str(uuid.uuid4())}, json={"date": "2027-01-06"}
    ).json()

    response = client.post(
        "/workout-entries",
        params={"user_id": str(sample_user.user_id)},
        json={"date": "2027-01-06", "exercise": "x", "session_id": other["session_id"]},
    )
    assert response.status_code == 422


def test_accepts_entry_linked_to_own_session(client, sample_user):
    params = {"user_id": str(sample_user.user_id)}
    session = client.post("/sessions", params=params, json={"date": "2027-01-06"}).json()

    response = client.post(
        "/workout-entries",
        params=params,
        json={"date": "2027-01-06", "exercise": "x", "session_id": session["session_id"]},
    )
    assert response.status_code == 201
    assert response.json()["session_id"] == session["session_id"]
