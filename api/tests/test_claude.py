"""ask_claude against Anthropic's real SDK, with only the network faked."""

import json

import anthropic
import httpx2
import pytest

from app.dynamo import reset_clients
from app.services import claude


def _reply(content: list[dict], stop_reason: str = "end_turn") -> dict:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-haiku-5-5",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }


@pytest.fixture()
def api(monkeypatch):
    """api(status, body) answers every call; returns the requests received."""

    def _serve(status: int, body: dict) -> list[httpx2.Request]:
        seen = []

        def respond(request):
            seen.append(request)
            return httpx2.Response(status, json=body)

        client = anthropic.Anthropic(
            api_key="test",
            max_retries=0,
            http_client=httpx2.Client(transport=httpx2.MockTransport(respond)),
        )
        monkeypatch.setattr(claude, "_client", lambda: client)
        return seen

    return _serve


def test_sends_the_prompt_and_returns_the_text(api):
    seen = api(200, _reply([{"type": "text", "text": '{"effort": 5}'}]))
    assert claude.ask_claude(system="be brief", prompt="hello") == '{"effort": 5}'
    sent = json.loads(seen[0].content)
    assert sent["model"] == "claude-haiku-5-5"
    assert sent["system"] == "be brief"
    assert sent["messages"] == [{"role": "user", "content": "hello"}]
    assert sent["thinking"] == {"type": "disabled"}


def test_skips_a_leading_thinking_block(api):
    thinking = {"type": "thinking", "thinking": "", "signature": "s"}
    api(200, _reply([thinking, {"type": "text", "text": "hi"}]))
    assert claude.ask_claude(system="s", prompt="p") == "hi"


@pytest.mark.parametrize(
    "content, stop_reason",
    [
        ([], "refusal"),
        ([{"type": "text", "text": '{"effort":'}], "max_tokens"),
        ([], "end_turn"),
    ],
)
def test_an_incomplete_reply_is_an_error(api, content, stop_reason):
    api(200, _reply(content, stop_reason))
    with pytest.raises(claude.ClaudeError, match=stop_reason):
        claude.ask_claude(system="s", prompt="p")


@pytest.mark.parametrize("status", [400, 401, 429, 500])
def test_api_errors_become_claude_errors(api, status):
    api(status, {"type": "error", "error": {"type": "x", "message": "no"}})
    with pytest.raises(claude.ClaudeError):
        claude.ask_claude(system="s", prompt="p")


def test_not_set_up_is_an_error():
    with pytest.raises(claude.ClaudeError, match="isn't set up"):
        claude.ask_claude(system="s", prompt="p")


def test_an_api_key_works_for_local_dev(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "local-key")
    reset_clients()
    assert claude._client().api_key == "local-key"


@pytest.fixture()
def federated(monkeypatch):
    """As in Lambda: identified by AWS. Records what is asked of STS and Anthropic."""
    asked = {"exchange": [], "sts": []}
    for name, value in {
        "FEDERATION_RULE_ID": "fdrl_1",
        "ORGANIZATION_ID": "org-1",
        "SERVICE_ACCOUNT_ID": "svac_1",
        "WORKSPACE_ID": "wrkspc_1",
    }.items():
        monkeypatch.setenv(f"ANTHROPIC_{name}", value)
    reset_clients()

    class FakeSts:
        def get_web_identity_token(self, **kwargs):
            asked["sts"].append(kwargs)
            return {"WebIdentityToken": "aws-signed"}

    monkeypatch.setattr(claude.boto3, "client", lambda *a, **k: FakeSts())

    def respond(request):
        if request.url.path == "/v1/oauth/token":
            asked["exchange"].append(json.loads(request.content))
            return httpx2.Response(200, json={"access_token": "short-lived", "expires_in": 600})
        asked["authorization"] = request.headers.get("authorization")
        return httpx2.Response(200, json=_reply([{"type": "text", "text": "hi"}]))

    transport = httpx2.MockTransport(respond)
    monkeypatch.setattr(
        httpx2.Client, "_transport_for_url", lambda self, url: transport, raising=True
    )
    return asked


def test_lambda_swaps_its_aws_identity_for_a_short_lived_pass(federated):
    assert claude.ask_claude(system="s", prompt="p") == "hi"
    claude.ask_claude(system="s", prompt="p")

    assert [s["Audience"] for s in federated["sts"]] == [["https://api.anthropic.com"]]  # reused
    exchange = federated["exchange"][0]
    assert exchange["assertion"] == "aws-signed"
    assert exchange["federation_rule_id"] == "fdrl_1"
    assert exchange["service_account_id"] == "svac_1"
    assert federated["authorization"] == "Bearer short-lived"
