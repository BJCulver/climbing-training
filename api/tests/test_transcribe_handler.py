"""
Exercises the real start_transcribe Lambda handler against moto-mocked
S3/Transcribe — no real AWS calls, no cost, deterministic. This is the
pattern the testing strategy calls for; extract.py's pure functions are
covered directly in test_extract_parsing.py instead of re-mocking the
same pattern for Bedrock.
"""

import boto3
import pytest
from moto import mock_aws

from app.models import AiStatus, Session
from app.services import transcribe as transcribe_module


@pytest.fixture()
def patched_session_factory(monkeypatch, session_factory):
    monkeypatch.setattr(transcribe_module, "get_session_factory", lambda: session_factory)
    return session_factory


@mock_aws
def test_handler_creates_session_and_starts_transcribe_job(patched_session_factory, sample_user):
    s3 = boto3.client("s3", region_name="us-east-1")
    s3.create_bucket(Bucket="test-audio-bucket")

    key = f"uploads/{sample_user.id}/2027-01-06/{'a' * 32}.webm"
    s3.put_object(Bucket="test-audio-bucket", Key=key, Body=b"fake audio bytes")

    event = {"Records": [{"s3": {"bucket": {"name": "test-audio-bucket"}, "object": {"key": key}}}]}

    transcribe_module.handler(event, None)

    # Closed explicitly: an open session here holds a lock on a real
    # Postgres backend that the next test's create_all/drop_all would
    # block on forever (unlike each test's fully isolated SQLite DB
    # locally, every test in a CI run shares the same real database).
    db = patched_session_factory()
    try:
        sessions = db.query(Session).all()
        assert len(sessions) == 1
        assert sessions[0].user_id == sample_user.id
        assert sessions[0].ai_status == AiStatus.transcribing
        assert sessions[0].raw_input_audio_s3_key == key
        session_id = sessions[0].id
    finally:
        db.close()

    transcribe_client = boto3.client("transcribe", region_name="us-east-1")
    jobs = transcribe_client.list_transcription_jobs()["TranscriptionJobSummaries"]
    assert len(jobs) == 1
    assert jobs[0]["TranscriptionJobName"] == transcribe_module.job_name_for_session(session_id)


def test_job_name_round_trips_to_session_id(sample_user):
    job_name = transcribe_module.job_name_for_session(sample_user.id)
    assert transcribe_module.session_id_from_job_name(job_name) == sample_user.id


def test_date_from_upload_key_parses_the_convention():
    key = "uploads/11111111-1111-1111-1111-111111111111/2027-03-15/abc.webm"
    assert str(transcribe_module.date_from_upload_key(key)) == "2027-03-15"


def test_user_id_from_upload_key_parses_the_convention():
    user_id = "11111111-1111-1111-1111-111111111111"
    key = f"uploads/{user_id}/2027-03-15/abc.webm"
    assert str(transcribe_module.user_id_from_upload_key(key)) == user_id
