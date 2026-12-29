"""
handler()'s orchestration against moto S3/DynamoDB. ask_claude is
monkeypatched; it's covered in test_claude.py, and the parsing it feeds
in test_extract_parsing.py.
"""

import json
import uuid
from datetime import date

import boto3
import pytest

from app.domain import AiStatus, Session, SessionTypeDef
from app.repositories import sessions as sessions_repo
from app.repositories import users as users_repo
from app.repositories import workouts as workouts_repo
from app.services import extract as extract_module
from app.services.claude import ClaudeError
from app.services.transcribe import job_name_for_session
from app.session_types import DEFAULT_SESSION_TYPES

BUCKET = "test-audio-bucket"


@pytest.fixture()
def pending_session(sample_user) -> Session:
    return sessions_repo.put(
        Session(
            user_id=sample_user.user_id,
            date=date(2027, 1, 6),
            raw_input_audio_s3_key=f"uploads/{sample_user.user_id}/2027-01-06/abc.webm",
            ai_status=AiStatus.transcribing,
        )
    )


def _event(job_name: str, status: str = "COMPLETED") -> dict:
    """The real EventBridge shape — captured from a live run. It has no Media/output
    location; an earlier fixture invented one, which hid a crash in production."""
    return {
        "version": "0",
        "detail-type": "Transcribe Job State Change",
        "source": "aws.transcribe",
        "account": "123456789012",
        "region": "us-east-1",
        "resources": [],
        "detail": {"TranscriptionJobName": job_name, "TranscriptionJobStatus": status},
    }


@pytest.fixture(autouse=True)
def audio_bucket_env(monkeypatch):
    from app.dynamo import reset_clients

    monkeypatch.setenv("AUDIO_BUCKET", BUCKET)
    reset_clients()


def _put_transcript(job_name: str, text: str) -> None:
    s3 = boto3.client("s3", region_name="us-east-1")
    s3.create_bucket(Bucket=BUCKET)
    s3.put_object(
        Bucket=BUCKET,
        Key=f"transcripts/{job_name}.json",
        Body=json.dumps({"results": {"transcripts": [{"transcript": text}]}}),
    )


@pytest.fixture()
def alerted(logs_what_the_alarm_counts):
    with logs_what_the_alarm_counts("drafts_failed"):
        yield


def test_handler_writes_extracted_session_and_workout_entries(monkeypatch, pending_session):
    job_name = job_name_for_session(pending_session.session_id)
    _put_transcript(job_name, "did limit boulders, felt an 8/10")
    monkeypatch.setattr(
        extract_module,
        "ask_claude",
        lambda *a, **k: json.dumps(
            {
                "session_type": "limit_boulder",
                "effort": 8,
                "workout_entries": [{"exercise": "limit boulder", "metrics": {"top_grade": "V6"}}],
            }
        ),
    )

    extract_module.handler(_event(job_name), None)

    refreshed = sessions_repo.get(pending_session.session_id)
    assert refreshed.ai_status == AiStatus.ready_for_review
    assert refreshed.session_type == "limit_boulder"
    assert refreshed.effort == 8
    assert refreshed.raw_input_text == "did limit boulders, felt an 8/10"

    entries = workouts_repo.list_for_user(pending_session.user_id)
    assert [(e.exercise, e.session_id) for e in entries] == [
        ("limit boulder", pending_session.session_id)
    ]


def test_handler_marks_failed_job_without_asking_claude(monkeypatch, pending_session, alerted):
    def _fail_if_called(*_a, **_k):
        raise AssertionError("ask_claude should not be called for a FAILED job")

    monkeypatch.setattr(extract_module, "ask_claude", _fail_if_called)

    extract_module.handler(_event(job_name_for_session(pending_session.session_id), "FAILED"), None)

    assert sessions_repo.get(pending_session.session_id).ai_status == AiStatus.extraction_failed


def test_handler_marks_extraction_failed_on_bad_model_output(monkeypatch, pending_session, alerted):
    job_name = job_name_for_session(pending_session.session_id)
    _put_transcript(job_name, "mumble mumble")
    monkeypatch.setattr(extract_module, "ask_claude", lambda *a, **k: "not json at all")

    extract_module.handler(_event(job_name), None)

    refreshed = sessions_repo.get(pending_session.session_id)
    assert refreshed.ai_status == AiStatus.extraction_failed
    assert refreshed.raw_input_text == "mumble mumble"  # kept for the Review page / retry
    assert workouts_repo.list_for_user(pending_session.user_id) == []


def test_handler_ignores_event_for_a_discarded_session(monkeypatch, caplog):
    monkeypatch.setattr(
        extract_module, "ask_claude", lambda *a, **k: pytest.fail("should not be called")
    )
    extract_module.handler(_event(job_name_for_session(uuid.uuid4())), None)  # no exception
    assert not [r for r in caplog.records if r.levelname == "ERROR"]  # so no alert email


def test_claude_unavailable_marks_the_draft_failed_and_keeps_the_text(
    monkeypatch, pending_session, alerted
):
    """Never a crash: that would 500 a pasted note or strand a voice memo at "transcribing"."""

    def _down(**_k):
        raise ClaudeError("out of credit")

    monkeypatch.setattr(extract_module, "ask_claude", _down)
    extract_module.draft_from_text(pending_session, "easy ARC day", DEFAULT_SESSION_TYPES)

    refreshed = sessions_repo.get(pending_session.session_id)
    assert refreshed.ai_status == AiStatus.extraction_failed
    assert refreshed.raw_input_text == "easy ARC day"


def test_missing_transcript_marks_draft_failed_instead_of_crashing(pending_session, alerted):
    boto3.client("s3", region_name="us-east-1").create_bucket(Bucket=BUCKET)  # no transcript in it
    extract_module.handler(_event(job_name_for_session(pending_session.session_id)), None)
    assert sessions_repo.get(pending_session.session_id).ai_status == AiStatus.extraction_failed


def test_handler_uses_the_session_owners_types(monkeypatch, pending_session, sample_user):
    sample_user.session_types = [SessionTypeDef(key="campus", label="Campus board", abbr="CB")]
    users_repo.put(sample_user)
    job_name = job_name_for_session(pending_session.session_id)
    _put_transcript(job_name, "campus board today")
    seen = {}

    def _fake(*, prompt, **_k):
        seen["prompt"] = prompt
        return json.dumps({"session_type": "campus"})

    monkeypatch.setattr(extract_module, "ask_claude", _fake)
    extract_module.handler(_event(job_name), None)

    assert "campus: Campus board" in seen["prompt"]
    assert "limit_boulder" not in seen["prompt"]
    refreshed = sessions_repo.get(pending_session.session_id)
    assert refreshed.ai_status == AiStatus.ready_for_review
    assert refreshed.session_type == "campus"


def _extracts(monkeypatch, output: dict, meanwhile=lambda: None):
    """Claude answers with `output`; `meanwhile` happens while it's thinking."""

    def _fake(**_k):
        meanwhile()
        return json.dumps(output)

    monkeypatch.setattr(extract_module, "ask_claude", _fake)


ONE_ENTRY = {"effort": 3, "workout_entries": [{"exercise": "limit boulder"}]}


def test_a_repeated_event_leaves_a_confirmed_session_alone(monkeypatch, pending_session):
    """EventBridge can deliver twice, and the second can come after the user confirmed."""
    job_name = job_name_for_session(pending_session.session_id)
    _put_transcript(job_name, "did limit boulders")
    _extracts(monkeypatch, ONE_ENTRY)
    extract_module.handler(_event(job_name), None)
    confirmed = sessions_repo.get(pending_session.session_id).model_copy(
        update={"ai_status": AiStatus.confirmed, "effort": 9}
    )
    sessions_repo.put(confirmed)

    _extracts(monkeypatch, ONE_ENTRY, meanwhile=lambda: pytest.fail("asked Claude again"))
    extract_module.handler(_event(job_name), None)
    extract_module.handler(_event(job_name, "FAILED"), None)

    assert sessions_repo.get(pending_session.session_id) == confirmed
    assert len(workouts_repo.list_for_user(pending_session.user_id)) == 1


def test_two_events_at_once_save_the_measurements_once(monkeypatch, pending_session):
    job_name = job_name_for_session(pending_session.session_id)
    _put_transcript(job_name, "did limit boulders")

    def second_event():
        _extracts(monkeypatch, ONE_ENTRY)
        extract_module.handler(_event(job_name), None)

    _extracts(monkeypatch, ONE_ENTRY, meanwhile=second_event)
    extract_module.handler(_event(job_name), None)

    assert len(workouts_repo.list_for_user(pending_session.user_id)) == 1


def test_a_draft_discarded_while_claude_reads_it_stays_gone(monkeypatch, pending_session):
    job_name = job_name_for_session(pending_session.session_id)
    _put_transcript(job_name, "did limit boulders")
    _extracts(
        monkeypatch, ONE_ENTRY, meanwhile=lambda: sessions_repo.delete(pending_session.session_id)
    )

    extract_module.handler(_event(job_name), None)

    assert sessions_repo.get(pending_session.session_id) is None
    assert workouts_repo.list_for_user(pending_session.user_id) == []
