"""
handler()'s own orchestration (DB lookup, transcript fetch, writing the
draft) is covered here with S3 mocked via moto and invoke_bedrock
monkeypatched directly — simpler and just as valid as mocking
boto3's bedrock-runtime client, since invoke_bedrock is the one
function that actually talks to Bedrock and is itself a thin,
separately-reviewable wrapper (see test_extract_parsing.py for the
pure parsing logic it depends on).
"""

import json
from datetime import date

import boto3
import pytest
from moto import mock_aws

from app.models import AiStatus, Session, WorkoutEntry
from app.services import extract as extract_module
from app.services.transcribe import job_name_for_session


@pytest.fixture()
def patched_session_factory(monkeypatch, session_factory):
    monkeypatch.setattr(extract_module, "get_session_factory", lambda: session_factory)
    return session_factory


@pytest.fixture()
def pending_session(db_session, sample_user):
    session_row = Session(
        user_id=sample_user.id,
        date=date(2027, 1, 6),
        raw_input_audio_s3_key=f"uploads/{sample_user.id}/2027-01-06/abc.webm",
        ai_status=AiStatus.transcribing,
    )
    db_session.add(session_row)
    db_session.commit()
    return session_row


def _completed_job_event(job_name: str, bucket: str) -> dict:
    return {
        "detail": {
            "TranscriptionJobName": job_name,
            "TranscriptionJobStatus": "COMPLETED",
            "Media": {"MediaFileUri": f"s3://{bucket}/uploads/whatever.webm"},
        }
    }


@mock_aws
def test_handler_writes_extracted_session_and_workout_entries(
    monkeypatch, patched_session_factory, pending_session
):
    bucket = "test-audio-bucket"
    job_name = job_name_for_session(pending_session.id)
    transcript_key = f"transcripts/{job_name}.json"

    s3 = boto3.client("s3", region_name="us-east-1")
    s3.create_bucket(Bucket=bucket)
    s3.put_object(
        Bucket=bucket,
        Key=transcript_key,
        Body=json.dumps(
            {"results": {"transcripts": [{"transcript": "did limit boulders, felt an 8/10"}]}}
        ),
    )

    monkeypatch.setattr(
        extract_module,
        "invoke_bedrock",
        lambda *a, **k: json.dumps(
            {
                "session_type": "limit_boulder",
                "effort": 8,
                "workout_entries": [{"exercise": "limit boulder", "metrics": {"top_grade": "V6"}}],
            }
        ),
    )

    extract_module.handler(_completed_job_event(job_name, bucket), None)

    # Closed explicitly — see the comment in test_transcribe_handler.py
    # on why a leaked open session here hangs the *next* test against a
    # real Postgres backend (not an issue against SQLite locally).
    db = patched_session_factory()
    try:
        refreshed = db.get(Session, pending_session.id)
        assert refreshed.ai_status == AiStatus.ready_for_review
        assert refreshed.session_type == "limit_boulder"
        assert refreshed.effort == 8
        assert refreshed.raw_input_text == "did limit boulders, felt an 8/10"

        entries = db.query(WorkoutEntry).filter_by(session_id=pending_session.id).all()
        assert len(entries) == 1
        assert entries[0].exercise == "limit boulder"
    finally:
        db.close()


@mock_aws
def test_handler_marks_failed_job_without_touching_bedrock(
    monkeypatch, patched_session_factory, pending_session
):
    job_name = job_name_for_session(pending_session.id)

    def _fail_if_called(*_a, **_k):
        raise AssertionError("invoke_bedrock should not be called for a FAILED job")

    monkeypatch.setattr(extract_module, "invoke_bedrock", _fail_if_called)

    event = {
        "detail": {
            "TranscriptionJobName": job_name,
            "TranscriptionJobStatus": "FAILED",
            "Media": {"MediaFileUri": "s3://test-audio-bucket/uploads/whatever.webm"},
        }
    }
    extract_module.handler(event, None)

    db = patched_session_factory()
    try:
        refreshed = db.get(Session, pending_session.id)
        assert refreshed.ai_status == AiStatus.extraction_failed
    finally:
        db.close()


@mock_aws
def test_handler_marks_extraction_failed_on_bad_model_output(
    monkeypatch, patched_session_factory, pending_session
):
    bucket = "test-audio-bucket"
    job_name = job_name_for_session(pending_session.id)
    transcript_key = f"transcripts/{job_name}.json"

    s3 = boto3.client("s3", region_name="us-east-1")
    s3.create_bucket(Bucket=bucket)
    s3.put_object(
        Bucket=bucket,
        Key=transcript_key,
        Body=json.dumps({"results": {"transcripts": [{"transcript": "mumble mumble"}]}}),
    )

    monkeypatch.setattr(extract_module, "invoke_bedrock", lambda *a, **k: "not json at all")

    extract_module.handler(_completed_job_event(job_name, bucket), None)

    db = patched_session_factory()
    try:
        refreshed = db.get(Session, pending_session.id)
        assert refreshed.ai_status == AiStatus.extraction_failed
    finally:
        db.close()
