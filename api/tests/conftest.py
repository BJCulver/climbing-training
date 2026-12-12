import os
import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import get_db
from app.main import app
from app.models import Base, BlockTemplate, Cycle, ScheduleWeek, User


@pytest.fixture()
def engine():
    """
    Defaults to in-memory SQLite so the full suite runs with no
    external dependencies. Set TEST_DATABASE_URL to a real Postgres
    (e.g. from testcontainers, or CI's service container) to run the
    same tests against the real engine the app actually uses in prod.
    """
    database_url = os.environ.get("TEST_DATABASE_URL", "sqlite:///:memory:")
    kwargs = {}
    if database_url.startswith("sqlite"):
        kwargs = {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool}

    eng = create_engine(database_url, **kwargs)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture()
def session_factory(engine):
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture()
def db_session(session_factory):
    db = session_factory()
    yield db
    db.close()


@pytest.fixture()
def client(session_factory):
    def _override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def sample_user(db_session) -> User:
    user = User(email="ben@example.com", cognito_sub=str(uuid.uuid4()))
    db_session.add(user)
    db_session.commit()
    return user


@pytest.fixture()
def sample_schedule_week(db_session, sample_user) -> ScheduleWeek:
    """One schedule week covering a known 7-day range, for schedule-lookup tests."""
    cycle = Cycle(
        user_id=sample_user.id,
        label="Cycle 1",
        start_date=date(2027, 1, 1),
        end_date=date(2027, 4, 30),
    )
    template = BlockTemplate(user_id=sample_user.id, name="Aerobic Base")
    db_session.add_all([cycle, template])
    db_session.flush()

    week = ScheduleWeek(
        user_id=sample_user.id,
        cycle_id=cycle.id,
        week_start_date=date(2027, 1, 4),
        week_end_date=date(2027, 1, 10),
        block_template_id=template.id,
        week_number=1,
        label="Aerobic Base - Wk1",
    )
    db_session.add(week)
    db_session.commit()
    return week
