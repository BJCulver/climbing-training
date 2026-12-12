def test_create_and_list_workout_entries(client, sample_user):
    created = client.post(
        "/workout-entries",
        params={"user_id": str(sample_user.id)},
        json={
            "date": "2027-01-06",
            "exercise": "Max Hang - Half Crimp 20mm",
            "metrics": {"added_weight_lb": 25, "hang_duration_sec": 10},
            "rpe": 8,
        },
    )
    assert created.status_code == 201
    assert created.json()["metrics"] == {"added_weight_lb": 25, "hang_duration_sec": 10}

    listed = client.get("/workout-entries", params={"user_id": str(sample_user.id)})
    assert len(listed.json()) == 1


def test_list_workout_entries_filters_by_exercise(client, sample_user):
    client.post(
        "/workout-entries",
        params={"user_id": str(sample_user.id)},
        json={"date": "2027-01-06", "exercise": "Deadlift", "metrics": {"weight_lb": 225}},
    )
    client.post(
        "/workout-entries",
        params={"user_id": str(sample_user.id)},
        json={"date": "2027-01-06", "exercise": "Bodyweight", "metrics": {"weight_lb": 152}},
    )

    response = client.get(
        "/workout-entries", params={"user_id": str(sample_user.id), "exercise": "Deadlift"}
    )
    results = response.json()
    assert len(results) == 1
    assert results[0]["exercise"] == "Deadlift"
