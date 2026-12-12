"""
DB session plumbing. Locally/in tests, set DATABASE_URL and this never
touches Secrets Manager. In Lambda, DB_SECRET_ARN/DB_ENDPOINT/DB_NAME are
set instead and the password is resolved from Secrets Manager once per
cold start (get_engine is cached, so warm invocations reuse the
connection pool rather than re-resolving/reconnecting).
"""

import json
from collections.abc import Generator
from functools import lru_cache

import boto3
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .config import get_settings


def _resolve_database_url() -> str:
    settings = get_settings()
    if settings.database_url:
        return settings.database_url

    if not (settings.db_secret_arn and settings.db_endpoint and settings.db_name):
        raise RuntimeError(
            "No DATABASE_URL, and not enough of DB_SECRET_ARN/DB_ENDPOINT/DB_NAME "
            "to resolve one from Secrets Manager."
        )

    client = boto3.client("secretsmanager", region_name=settings.aws_region)
    secret = json.loads(client.get_secret_value(SecretId=settings.db_secret_arn)["SecretString"])
    return (
        f"postgresql+psycopg://{secret['username']}:{secret['password']}"
        f"@{settings.db_endpoint}/{settings.db_name}"
    )


@lru_cache
def get_engine() -> Engine:
    return create_engine(_resolve_database_url(), pool_pre_ping=True)


def get_session_factory() -> sessionmaker:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency — one session per request."""
    session_local = get_session_factory()
    db = session_local()
    try:
        yield db
    finally:
        db.close()
