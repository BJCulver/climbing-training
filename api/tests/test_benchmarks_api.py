from datetime import date

from app.models import Cycle, TestCheckpoint


def _make_checkpoint(db_session, user):
    cycle = Cycle(
        user_id=user.id,
        label="Cycle 1",
        start_date=date(2027, 1, 1),
        end_date=date(2027, 4, 30),
    )
    db_session.add(cycle)
    db_session.flush()

    checkpoint = TestCheckpoint(
        user_id=user.id,
        cycle_id=cycle.id,
        planned_date=date(2027, 1, 1),
        checkpoint_label="Baseline",
    )
    db_session.add(checkpoint)
    db_session.commit()
    return checkpoint


def test_list_checkpoints(client, db_session, sample_user):
    _make_checkpoint(db_session, sample_user)

    response = client.get("/benchmarks/checkpoints", params={"user_id": str(sample_user.id)})
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["checkpoint_label"] == "Baseline"


def test_record_and_list_results(client, db_session, sample_user):
    checkpoint = _make_checkpoint(db_session, sample_user)

    created = client.post(
        "/benchmarks/results",
        params={"user_id": str(sample_user.id)},
        json={
            "checkpoint_id": str(checkpoint.id),
            "test_name": "Half Crimp 20mm 10s Max Hang",
            "result": "75",
            "unit": "lb added",
        },
    )
    assert created.status_code == 201

    listed = client.get(
        "/benchmarks/results",
        params={"user_id": str(sample_user.id), "test_name": "Half Crimp 20mm 10s Max Hang"},
    )
    assert len(listed.json()) == 1
    assert listed.json()[0]["result"] == "75"
