"""
Settings, all from env vars. In Lambda, Terraform sets TABLE_<NAME> for
each DynamoDB table (see infra/modules/data). Locally, .env points at
DynamoDB Local with AWS_ENDPOINT_URL_DYNAMODB.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    aws_region: str = "us-east-1"
    # Read here because boto3 sees only real environment variables, not .env —
    # without it, local work would quietly use the live tables.
    aws_endpoint_url_dynamodb: str | None = None

    table_users: str = "climbing-dev-users"
    table_cycles: str = "climbing-dev-cycles"
    table_block_templates: str = "climbing-dev-block-templates"
    table_schedule_weeks: str = "climbing-dev-schedule-weeks"
    table_sessions: str = "climbing-dev-sessions"
    table_workout_entries: str = "climbing-dev-workout-entries"
    table_test_checkpoints: str = "climbing-dev-test-checkpoints"
    table_test_results: str = "climbing-dev-test-results"

    audio_bucket: str | None = None

    # See app/services/claude.py. The IDs aren't secret; the API key is, and is
    # only for local dev.
    anthropic_model: str = "claude-haiku-5-5"
    anthropic_federation_rule_id: str | None = None
    anthropic_organization_id: str | None = None
    anthropic_service_account_id: str | None = None
    anthropic_workspace_id: str | None = None
    anthropic_api_key: str | None = None

    # Local dev only — see app/auth.py. Ignored behind API Gateway.
    dev_auth_user_sub: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
