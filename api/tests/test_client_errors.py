"""Errors sent from the web app end up in the log, where an alarm counts them."""

import uuid

import pytest

from app.domain import User
from app.dynamo import reset_clients
from app.repositories import users

ERROR = {"where": "save session", "message": "x is undefined", "stack": "at f (index.js:1:2)"}


@pytest.fixture()
def signed_in(client, monkeypatch):
    def _signed_in(read_only: bool) -> User:
        sub = str(uuid.uuid4())
        monkeypatch.setenv("DEV_AUTH_USER_SUB", sub)
        reset_clients()
        return users.put(User(email="a@example.com", cognito_sub=sub, read_only=read_only))

    return _signed_in


def test_a_web_app_error_is_logged_and_counted(
    client, signed_in, caplog, logs_what_the_alarm_counts
):
    user = signed_in(read_only=False)
    with logs_what_the_alarm_counts("client_errors"):
        assert client.post("/client-errors", json=ERROR).status_code == 204
    assert "x is undefined" in caplog.text
    assert str(user.user_id) in caplog.text


def test_guests_can_report_errors_too(client, signed_in, logs_what_the_alarm_counts):
    signed_in(read_only=True)
    with logs_what_the_alarm_counts("client_errors"):
        assert client.post("/client-errors", json=ERROR).status_code == 204


def test_a_message_cannot_fake_another_log_line(client, signed_in, caplog):
    signed_in(read_only=False)
    client.post("/client-errors", json={**ERROR, "message": "a\n[ERROR] Draft failed"})
    assert all("\n" not in r.getMessage() for r in caplog.records if r.levelname == "ERROR")


def test_oversized_and_signed_out_reports_are_refused(client, signed_in):
    assert client.post("/client-errors", json=ERROR).status_code == 401
    signed_in(read_only=False)
    assert client.post("/client-errors", json={**ERROR, "stack": "x" * 4001}).status_code == 422
