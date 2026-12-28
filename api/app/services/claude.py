"""
The one place that calls Claude, through Anthropic's own API.

In Lambda there is no API key. AWS signs a short-lived token saying which IAM
role is asking, and Anthropic swaps it for a pass that lasts minutes (Workload
Identity Federation; docs/runbook.md has the setup). Locally, ANTHROPIC_API_KEY
in .env works instead.
"""

from functools import lru_cache
from typing import TYPE_CHECKING

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from ..config import get_settings

if TYPE_CHECKING:
    from anthropic import Anthropic

AUDIENCE = "https://api.anthropic.com"

# The API Lambda gets 29 seconds in all, so two tries have to fit inside that.
TIMEOUT_SECONDS = 11
MAX_RETRIES = 1


class ClaudeError(Exception):
    """No usable answer, whatever the reason: not set up, unreachable, refused, cut off."""


def _aws_identity_token() -> str:
    # Only regional STS endpoints offer this call.
    region = get_settings().aws_region
    sts = boto3.client(
        "sts", region_name=region, endpoint_url=f"https://sts.{region}.amazonaws.com"
    )
    response = sts.get_web_identity_token(
        Audience=[AUDIENCE], SigningAlgorithm="RS256", DurationSeconds=300
    )
    return response["WebIdentityToken"]


@lru_cache
def _client() -> "Anthropic":
    """Kept between requests, so a warm Lambda reuses its pass; the SDK renews it."""
    # Imported here because it's slow to load and most API requests never need it.
    from anthropic import Anthropic, WorkloadIdentityCredentials

    settings = get_settings()
    options = {"timeout": TIMEOUT_SECONDS, "max_retries": MAX_RETRIES}
    if settings.anthropic_federation_rule_id:
        return Anthropic(
            credentials=WorkloadIdentityCredentials(
                identity_token_provider=_aws_identity_token,
                federation_rule_id=settings.anthropic_federation_rule_id,
                organization_id=settings.anthropic_organization_id,
                service_account_id=settings.anthropic_service_account_id,
                workspace_id=settings.anthropic_workspace_id,
            ),
            **options,
        )
    if settings.anthropic_api_key:
        return Anthropic(api_key=settings.anthropic_api_key, **options)
    raise ClaudeError("Claude isn't set up: no federation rule or API key configured")


def ask_claude(*, system: str, prompt: str) -> str:
    """Claude's text reply. Raises ClaudeError if there isn't a complete one."""
    client = _client()
    from anthropic import AnthropicError

    try:
        message = client.messages.create(
            model=get_settings().anthropic_model,
            max_tokens=4096,
            # Haiku 5.5 thinks by default. For simple extraction that only adds
            # delay and uses up max_tokens.
            thinking={"type": "disabled"},
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
    except (AnthropicError, ClientError, BotoCoreError) as exc:
        raise ClaudeError(f"Call to Claude failed: {exc}") from exc

    text = "".join(block.text for block in message.content if block.type == "text")
    if message.stop_reason != "end_turn" or not text:
        raise ClaudeError(f"No complete reply (stop_reason: {message.stop_reason})")
    return text
