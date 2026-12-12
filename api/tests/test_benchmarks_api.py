import uuid
from datetime import date

import pytest

from app.domain import TestCheckpoint
from app.repositories import benchmarks as benchmarks_repo


@pytest.fixture()
def checkpoint(sample_user) -> TestCheckpoint:
    return benchmarks_repo.put_checkpoint(
        TestCheckpoint(
            user_id=sample_user.user_id,
            cycle_id=uuid.uuid4(),
            planned_date=date(2027, 1, 1),
            checkpoint_label="Baseline",
        )
    )


def test_list_checkpoints_is_chronological(client, sample_user, checkpoint):
    benchmarks_repo.put_checkpoint(
        checkpoint.model_copy(
            update={
                "checkpoint_id": uuid.uuid4(),
                "planned_date": date(2026, 12, 1),
                "checkpoint_label": "Earlier",
            }
        )
    )
    response = client.get("/benchmarks/checkpoints", params={"user_id": str(sample_user.user_id)})
    assert response.status_code == 200
    assert [c["checkpoint_label"] for c in response.json()] == ["Earlier", "Baseline"]


def test_record_and_list_results_by_test_name(client, sample_user, checkpoint):
    params = {"user_id": str(sample_user.user_id)}
    for name, value in [("Half Crimp 20mm 10s Max Hang", "75"), ("Bodyweight", "152")]:
        created = client.post(
            "/benchmarks/results",
            params=params,
            json={
                "checkpoint_id": str(checkpoint.checkpoint_id),
                "test_name": name,
                "result": value,
                "recorded_date": "2027-01-01",
            },
        )
        assert created.status_code == 201

    listed = client.get(
        "/benchmarks/results", params={**params, "test_name": "Half Crimp 20mm 10s Max Hang"}
    )
    assert [r["result"] for r in listed.json()] == ["75"]

    everything = client.get("/benchmarks/results", params=params)
    assert len(everything.json()) == 2


def test_results_for_one_test_come_back_chronologically(client, sample_user, checkpoint):
    params = {"user_id": str(sample_user.user_id)}
    for day, value in [("2027-03-07", "85"), ("2027-01-01", "75")]:
        client.post(
            "/benchmarks/results",
            params=params,
            json={
                "checkpoint_id": str(checkpoint.checkpoint_id),
                "test_name": "Hang",
                "result": value,
                "recorded_date": day,
            },
        )
    listed = client.get("/benchmarks/results", params={**params, "test_name": "Hang"})
    assert [r["result"] for r in listed.json()] == ["75", "85"]


def test_record_result_rejects_unknown_checkpoint(client, sample_user):
    response = client.post(
        "/benchmarks/results",
        params={"user_id": str(sample_user.user_id)},
        json={"checkpoint_id": str(uuid.uuid4()), "test_name": "x"},
    )
    assert response.status_code == 422


def test_record_result_rejects_another_users_checkpoint(client, checkpoint):
    response = client.post(
        "/benchmarks/results",
        params={"user_id": str(uuid.uuid4())},
        json={"checkpoint_id": str(checkpoint.checkpoint_id), "test_name": "x"},
    )
    assert response.status_code == 422
