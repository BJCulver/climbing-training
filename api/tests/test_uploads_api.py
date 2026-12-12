from datetime import date

import boto3
import pytest
from moto import mock_aws

from app.config import Settings, get_settings
from app.main import app
from app.routers.uploads import build_upload_key


def test_build_upload_key_matches_the_pipeline_convention(sample_user):
    key = build_upload_key(sample_user.id, "audio/webm", today=date(2027, 1, 6))
    assert key.startswith(f"uploads/{sample_user.id}/2027-01-06/")
    assert key.endswith(".webm")


def test_build_upload_key_maps_unknown_content_type_to_bin(sample_user):
    key = build_upload_key(sample_user.id, "application/octet-stream")
    assert key.endswith(".bin")


@pytest.fixture()
def override_settings():
    app.dependency_overrides[get_settings] = lambda: Settings(
        audio_bucket="test-audio-bucket", aws_region="us-east-1"
    )
    yield
    app.dependency_overrides.pop(get_settings, None)


@mock_aws
def test_presign_upload_returns_a_url_and_matching_key(client, sample_user, override_settings):
    boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="test-audio-bucket")

    response = client.post(
        "/uploads/presign",
        params={"user_id": str(sample_user.id)},
        json={"content_type": "audio/webm"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["s3_key"].startswith(f"uploads/{sample_user.id}/")
    assert body["s3_key"].endswith(".webm")
    assert "test-audio-bucket" in body["upload_url"]
