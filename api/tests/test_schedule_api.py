def test_get_current_week(client, sample_user, sample_schedule_week):
    response = client.get(
        "/schedule/current",
        params={"user_id": str(sample_user.user_id), "on_date": "2027-01-06"},
    )
    assert response.status_code == 200
    assert response.json()["label"] == "Aerobic Base - Wk1"


def test_get_current_week_outside_any_week_returns_null(client, sample_user):
    response = client.get(
        "/schedule/current",
        params={"user_id": str(sample_user.user_id), "on_date": "2099-01-01"},
    )
    assert response.status_code == 200
    assert response.json() is None


def test_list_schedule_returns_all_weeks_for_user(client, sample_user, sample_schedule_week):
    response = client.get("/schedule", params={"user_id": str(sample_user.user_id)})
    assert response.status_code == 200
    assert [w["label"] for w in response.json()] == ["Aerobic Base - Wk1"]
