"""The public demo account: sees everything, changes nothing, spends nothing."""

import re
import uuid

import pytest
from fastapi.routing import APIRoute

from app.domain import User
from app.dynamo import reset_clients
from app.main import app
from app.repositories import users

WRITES = sorted(
    (method, route.path)
    for route in app.routes
    if isinstance(route, APIRoute)
    for method in route.methods - {"GET", "HEAD", "OPTIONS"}
    if route.path != "/client-errors"  # only writes to the log; see test_client_errors.py
)


@pytest.fixture()
def demo(client, monkeypatch):
    """Signed in through the real current_user, which is what enforces this."""
    sub = str(uuid.uuid4())
    users.put(User(email="guest@example.com", cognito_sub=sub, read_only=True))
    monkeypatch.setenv("DEV_AUTH_USER_SUB", sub)
    reset_clients()
    return client


def test_there_are_writes_to_check():
    assert ("POST", "/sessions/from-note") in WRITES
    assert ("POST", "/uploads/presign") in WRITES


@pytest.mark.parametrize("method, path", WRITES)
def test_every_write_is_refused(demo, method, path):
    url = re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path)
    response = demo.request(method, url, json={})
    assert response.status_code == 403
    assert "read-only" in response.json()["detail"]


@pytest.mark.parametrize("path", ["/sessions", "/plan/weeks", "/session-types"])
def test_reading_works(demo, path):
    assert demo.get(path).status_code == 200


def test_the_app_can_tell_which_accounts_are_read_only(demo, act_as, sample_user):
    assert demo.get("/me").json() == {"read_only": True}
    act_as(sample_user)
    assert demo.get("/me").json() == {"read_only": False}
