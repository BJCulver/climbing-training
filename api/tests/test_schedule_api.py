def test_get_current_week(client, sample_user, sample_schedule_week):
    response = client.get(
        "/schedule/current",
        params={"user_id": str(sample_user.id), "on_date": "2027-01-06"},
    )
    assert response.status_code == 200
    assert response.json()["id"] == str(sample_schedule_week.id)


def test_get_current_week_outside_any_week_returns_null(client, sample_user):
    response = client.get(
        "/schedule/current",
        params={"user_id": str(sample_user.id), "on_date": "2099-01-01"},
    )
    assert response.status_code == 200
    assert response.json() is None


def test_list_schedule_returns_all_weeks_for_user(client, sample_user, sample_schedule_week):
    response = client.get("/schedule", params={"user_id": str(sample_user.id)})
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["label"] == "Aerobic Base - Wk1"
