"""
Settings. In Lambda, DATABASE_URL isn't set directly — DB_SECRET_ARN +
DB_ENDPOINT + DB_NAME are, and db.py resolves the password from Secrets
Manager at connection time. Locally/in tests, just set DATABASE_URL and
skip Secrets Manager entirely.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str | None = None

    db_secret_arn: str | None = None
    db_endpoint: str | None = None
    db_name: str | None = None

    audio_bucket: str | None = None
    bedrock_model_id: str | None = None

    aws_region: str = "us-east-1"


@lru_cache
def get_settings() -> Settings:
    return Settings()
