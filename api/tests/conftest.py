"""
Every test runs inside moto's in-memory AWS with all 8 tables created
from scripts/local_tables.py (which test_table_specs.py keeps in sync
with the Terraform). Unlike the old SQLite-locally / Postgres-in-CI
split, this is the same backend everywhere — no "passes here, hangs
there" surprises.
"""

import re
import uuid
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.auth import current_user
from app.domain import BlockTemplate, Cycle, ScheduleWeek, User
from app.dynamo import reset_clients
from app.main import app
from app.repositories import plans as plans_repo
from app.repositories import schedule as schedule_repo
from app.repositories import users as users_repo
from app.services import claude
from scripts.local_tables import create_tables

FAKE_AWS_ENV = {
    "AWS_ACCESS_KEY_ID": "testing",
    "AWS_SECRET_ACCESS_KEY": "testing",
    "AWS_SESSION_TOKEN": "testing",
    "AWS_DEFAULT_REGION": "us-east-1",
}


@pytest.fixture(autouse=True)
def aws(monkeypatch):
    for key, value in FAKE_AWS_ENV.items():
        monkeypatch.setenv(key, value)
    # A real endpoint override (e.g. DynamoDB Local in someone's shell or .env)
    # must never leak into tests; empty wins over both.
    monkeypatch.setenv("AWS_ENDPOINT_URL_DYNAMODB", "")
    # Nor a real way to reach Claude; empty values also win over a .env file.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_FEDERATION_RULE_ID", "")
    claude._client.cache_clear()
    reset_clients()
    with mock_aws():
        create_tables(boto3.resource("dynamodb", region_name="us-east-1"))
        yield
    reset_clients()


@pytest.fixture()
def client():
    """Unauthenticated: no API Gateway claims and no DEV_AUTH_USER_SUB."""
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def sample_user() -> User:
    return users_repo.put(User(email="ben@example.com", cognito_sub=str(uuid.uuid4())))


@pytest.fixture()
def other_user() -> User:
    return users_repo.put(User(email="someone@example.com", cognito_sub=str(uuid.uuid4())))


@pytest.fixture()
def act_as(client):
    """act_as(user) makes subsequent requests authenticate as `user`.

    Re-reads the user each request, as the real one does.
    Overrides current_user itself; the real claim-reading logic is tested
    separately in test_auth.py (including through the Mangum handler)."""

    def _act_as(user: User) -> None:
        app.dependency_overrides[current_user] = lambda: users_repo.get(user.user_id)

    return _act_as


@pytest.fixture()
def auth_client(client, act_as, sample_user):
    """A client authenticated as sample_user."""
    act_as(sample_user)
    return client


@pytest.fixture()
def sample_schedule_week(sample_user) -> ScheduleWeek:
    """One schedule week covering Jan 4-10 2027, for schedule-lookup tests."""
    cycle = plans_repo.put_cycle(
        Cycle(
            user_id=sample_user.user_id,
            label="Cycle 1",
            start_date=date(2027, 1, 1),
            end_date=date(2027, 4, 30),
        )
    )
    template = plans_repo.put_template(
        BlockTemplate(user_id=sample_user.user_id, name="Aerobic Base")
    )
    return schedule_repo.put_week(
        ScheduleWeek(
            user_id=sample_user.user_id,
            week_start_date=date(2027, 1, 4),
            week_end_date=date(2027, 1, 10),
            cycle_id=cycle.cycle_id,
            block_template_id=template.template_id,
            week_number=1,
            label="Aerobic Base - Wk1",
        )
    )


@pytest.fixture()
def logs_what_the_alarm_counts(caplog):
    """Checks that an error is logged with the phrase a metric filter in
    infra/modules/alerts looks for, so the log line and its alarm can't drift apart."""
    terraform = (Path(__file__).parents[2] / "infra/modules/alerts/main.tf").read_text()

    @contextmanager
    def check(metric_filter: str):
        block = terraform.split(f'"aws_cloudwatch_log_metric_filter" "{metric_filter}"')[1]
        phrase = re.search(r'pattern\s*=\s*"\\"(.+?)\\""', block).group(1)
        yield
        lines = [r.getMessage() for r in caplog.get_records("call") if r.levelname == "ERROR"]
        assert any(phrase in line for line in lines), lines

    return check
