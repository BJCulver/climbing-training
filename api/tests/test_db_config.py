import json

import boto3
import pytest
from moto import mock_aws

from app import db as db_module
from app.config import Settings


@pytest.fixture()
def no_database_url_env(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)


def test_resolve_database_url_prefers_explicit_database_url(monkeypatch, no_database_url_env):
    monkeypatch.setattr(
        db_module, "get_settings", lambda: Settings(database_url="postgresql://explicit/db")
    )
    assert db_module._resolve_database_url() == "postgresql://explicit/db"


def test_resolve_database_url_raises_with_nothing_to_go_on(monkeypatch, no_database_url_env):
    monkeypatch.setattr(db_module, "get_settings", lambda: Settings())
    with pytest.raises(RuntimeError, match="No DATABASE_URL"):
        db_module._resolve_database_url()


@mock_aws
def test_resolve_database_url_builds_from_secrets_manager(monkeypatch, no_database_url_env):
    secrets_client = boto3.client("secretsmanager", region_name="us-east-1")
    secret = secrets_client.create_secret(
        Name="db-secret",
        SecretString=json.dumps({"username": "climbing_app", "password": "s3cr3t"}),
    )

    monkeypatch.setattr(
        db_module,
        "get_settings",
        lambda: Settings(
            db_secret_arn=secret["ARN"],
            db_endpoint="db.example.internal:5432",
            db_name="climbing",
            aws_region="us-east-1",
        ),
    )

    url = db_module._resolve_database_url()
    assert url == "postgresql+psycopg://climbing_app:s3cr3t@db.example.internal:5432/climbing"
