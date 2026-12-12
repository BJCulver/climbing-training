"""
The real current_user logic — no dependency override. The Mangum tests
send a genuine API Gateway HTTP API (v2) event through the Lambda
handler, which is exactly the path production traffic takes.
"""

import json
import uuid

import pytest

from app.domain import User
from app.dynamo import reset_clients
from app.main import handler
from app.repositories import users as users_repo


class _LambdaContext:
    function_name = "test"
    aws_request_id = "req-1"


def _api_gateway_event(path: str, claims: dict | None) -> dict:
    request_context = {
        "http": {
            "method": "GET",
            "path": path,
            "protocol": "HTTP/1.1",
            "sourceIp": "203.0.113.1",
            "userAgent": "pytest",
        },
        "stage": "$default",
        "requestId": "req-1",
        "domainName": "abc.execute-api.us-east-1.amazonaws.com",
        "accountId": "123456789012",
        "apiId": "abc",
    }
    if claims is not None:
        request_context["authorizer"] = {"jwt": {"claims": claims, "scopes": None}}
    return {
        "version": "2.0",
        "routeKey": "ANY /{proxy+}",
        "rawPath": path,
        "rawQueryString": "",
        "headers": {"host": "abc.execute-api.us-east-1.amazonaws.com"},
        "requestContext": request_context,
        "isBase64Encoded": False,
    }


def _invoke(path: str, claims: dict | None) -> dict:
    return handler(_api_gateway_event(path, claims), _LambdaContext())


@pytest.fixture()
def dev_sub(monkeypatch):
    sub = str(uuid.uuid4())
    monkeypatch.setenv("DEV_AUTH_USER_SUB", sub)
    reset_clients()
    return sub


def test_verified_claims_identify_an_existing_user(sample_user):
    response = _invoke("/sessions", {"sub": sample_user.cognito_sub})
    assert response["statusCode"] == 200
    assert json.loads(response["body"]) == []


def test_first_request_provisions_the_user_record():
    sub = str(uuid.uuid4())
    response = _invoke("/sessions", {"sub": sub, "email": "new@example.com"})

    assert response["statusCode"] == 200
    user = users_repo.get_by_cognito_sub(sub)
    assert user is not None and user.email == "new@example.com"


def test_repeat_requests_do_not_duplicate_the_user():
    sub = str(uuid.uuid4())
    _invoke("/sessions", {"sub": sub})
    first = users_repo.get_by_cognito_sub(sub)
    _invoke("/sessions", {"sub": sub})
    assert users_repo.get_by_cognito_sub(sub) == first


def test_api_gateway_event_without_claims_is_rejected():
    assert _invoke("/sessions", None)["statusCode"] == 401


def test_dev_override_cannot_apply_behind_api_gateway(dev_sub):
    """Even with DEV_AUTH_USER_SUB set, an unauthorized API Gateway event stays 401."""
    assert _invoke("/sessions", None)["statusCode"] == 401
    assert users_repo.get_by_cognito_sub(dev_sub) is None


def test_claims_without_a_subject_are_rejected():
    assert _invoke("/sessions", {"email": "x@example.com"})["statusCode"] == 401


def test_requests_are_scoped_to_the_token_subject(sample_user, other_user):
    from datetime import date

    from app.domain import Session
    from app.repositories import sessions as sessions_repo

    sessions_repo.put(Session(user_id=other_user.user_id, date=date(2027, 1, 6)))

    response = _invoke("/sessions", {"sub": sample_user.cognito_sub})
    assert json.loads(response["body"]) == []


def test_local_request_without_dev_override_is_rejected(client):
    assert client.get("/sessions").status_code == 401


def test_local_dev_override_authenticates(client, dev_sub):
    assert client.get("/sessions").status_code == 200
    assert isinstance(users_repo.get_by_cognito_sub(dev_sub), User)
