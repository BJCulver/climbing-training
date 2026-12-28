"""The demo account's fake data: fills every screen, and can't touch a real account."""

import uuid
from datetime import date

import pytest

from app.domain import User
from app.repositories import users
from scripts.seed_demo import DEMO_EMAIL, seed

TODAY = date(2026, 12, 28)


@pytest.fixture()
def demo_user() -> User:
    return users.put(User(email=DEMO_EMAIL, cognito_sub=str(uuid.uuid4())))


def test_every_screen_has_something_to_show(client, act_as, demo_user):
    seed(demo_user, TODAY)
    act_as(demo_user)
    today = {"today": TODAY.isoformat()}

    logged = client.get("/sessions").json()
    assert len(logged) > 60
    assert max(s["date"] for s in logged) <= TODAY.isoformat()
    assert len(client.get("/sessions", params={"drafts": "true"}).json()) == 2
    assert client.get("/plan/week", params=today).json()["block_name"] == "Aerobic Base"
    statuses = {w["adherence"]["status"] for w in client.get("/plan/history", params=today).json()}
    assert {"met", "missed", "over"} <= statuses
    assert len(client.get("/benchmarks/checkpoints").json()) == 6
    assert len(client.get("/benchmarks/results").json()) == 32
    assert users.get(demo_user.user_id).read_only  # its login is public


def test_refuses_any_other_account(sample_user):
    with pytest.raises(ValueError, match="Refusing"):
        seed(sample_user, TODAY)


def test_refuses_to_run_twice(demo_user):
    seed(demo_user, TODAY)
    with pytest.raises(ValueError, match="already has sessions"):
        seed(demo_user, TODAY)
