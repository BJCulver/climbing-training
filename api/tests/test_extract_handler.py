"""
handler()'s orchestration against moto S3/DynamoDB. invoke_bedrock is
monkeypatched — it's the one thin function that actually talks to
Bedrock; the parsing it feeds is covered in test_extract_parsing.py.
"""

import io
import json
from datetime import date

import boto3
import pytest

from app.domain import AiStatus, Session, SessionTypeDef
from app.repositories import sessions as sessions_repo
from app.repositories import users as users_repo
from app.repositories import workouts as workouts_repo
from app.services import extract as extract_module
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


def test_handler_writes_extracted_session_and_workout_entries(monkeypatch, pending_session):
    job_name = job_name_for_session(pending_session.session_id)
    _put_transcript(job_name, "did limit boulders, felt an 8/10")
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


def test_handler_marks_failed_job_without_touching_bedrock(monkeypatch, pending_session):
    def _fail_if_called(*_a, **_k):
        raise AssertionError("invoke_bedrock should not be called for a FAILED job")

    monkeypatch.setattr(extract_module, "invoke_bedrock", _fail_if_called)

    extract_module.handler(_event(job_name_for_session(pending_session.session_id), "FAILED"), None)

    assert sessions_repo.get(pending_session.session_id).ai_status == AiStatus.extraction_failed


def test_handler_marks_extraction_failed_on_bad_model_output(monkeypatch, pending_session):
    job_name = job_name_for_session(pending_session.session_id)
    _put_transcript(job_name, "mumble mumble")
    monkeypatch.setattr(extract_module, "invoke_bedrock", lambda *a, **k: "not json at all")

    extract_module.handler(_event(job_name), None)

    refreshed = sessions_repo.get(pending_session.session_id)
    assert refreshed.ai_status == AiStatus.extraction_failed
    assert refreshed.raw_input_text == "mumble mumble"  # kept for the Review page / retry
    assert workouts_repo.list_for_user(pending_session.user_id) == []


def test_handler_ignores_event_for_unknown_session(monkeypatch):
    monkeypatch.setattr(
        extract_module, "invoke_bedrock", lambda *a, **k: pytest.fail("should not be called")
    )
    import uuid

    extract_module.handler(_event(job_name_for_session(uuid.uuid4())), None)  # no exception


class FakeBedrock:
    """Answers invoke_model with a fixed raw response body, recording the request."""

    def __init__(self, reply: dict | str):
        self.raw = reply if isinstance(reply, str) else json.dumps(reply)
        self.captured = {}

    def invoke_model(self, modelId, body):
        self.captured = {"model_id": modelId, "body": json.loads(body)}
        return {"body": io.BytesIO(self.raw.encode())}


def test_invoke_bedrock_builds_the_request_and_unwraps_the_text():
    bedrock = FakeBedrock({"content": [{"type": "text", "text": '{"effort": 5}'}]})

    text = extract_module.invoke_bedrock(
        bedrock, model_id="m-1", transcript="hello", types=DEFAULT_SESSION_TYPES
    )

    captured = bedrock.captured

    assert text == '{"effort": 5}'
    assert captured["model_id"] == "m-1"
    assert "hello" in captured["body"]["messages"][0]["content"]
    assert captured["body"]["system"] == extract_module.EXTRACTION_SYSTEM_PROMPT
    assert captured["body"]["thinking"] == {"type": "disabled"}


def test_invoke_bedrock_skips_a_leading_thinking_block():
    bedrock = FakeBedrock(
        {
            "content": [
                {"type": "thinking", "thinking": "", "signature": "sig"},
                {"type": "text", "text": '{"effort": 5}'},
            ]
        }
    )
    text = extract_module.invoke_bedrock(
        bedrock, model_id="m-1", transcript="hello", types=DEFAULT_SESSION_TYPES
    )
    assert text == '{"effort": 5}'


@pytest.mark.parametrize(
    "reply",
    [
        {"content": [], "stop_reason": "refusal"},
        {
            "content": [{"type": "thinking", "thinking": "", "signature": "sig"}],
            "stop_reason": "max_tokens",
        },
        {"message": "no content key"},
        "not json",
    ],
)
def test_unusable_reply_marks_the_draft_failed_and_keeps_the_text(pending_session, reply):
    """Never a crash: that would 500 a pasted note or strand a voice memo at "transcribing"."""
    extract_module.draft_from_text(
        pending_session, "easy ARC day", FakeBedrock(reply), "m-1", DEFAULT_SESSION_TYPES
    )

    refreshed = sessions_repo.get(pending_session.session_id)
    assert refreshed.ai_status == AiStatus.extraction_failed
    assert refreshed.raw_input_text == "easy ARC day"


def test_missing_transcript_marks_draft_failed_instead_of_crashing(pending_session):
    boto3.client("s3", region_name="us-east-1").create_bucket(Bucket=BUCKET)  # no transcript in it
    extract_module.handler(_event(job_name_for_session(pending_session.session_id)), None)
    assert sessions_repo.get(pending_session.session_id).ai_status == AiStatus.extraction_failed


def test_handler_uses_the_session_owners_types(monkeypatch, pending_session, sample_user):
    sample_user.session_types = [SessionTypeDef(key="campus", label="Campus board", abbr="CB")]
    users_repo.put(sample_user)
    job_name = job_name_for_session(pending_session.session_id)
    _put_transcript(job_name, "campus board today")
    seen = {}

    def _fake(*_a, types, **_k):
        seen["keys"] = [t.key for t in types]
        return json.dumps({"session_type": "campus"})

    monkeypatch.setattr(extract_module, "invoke_bedrock", _fake)
    extract_module.handler(_event(job_name), None)

    assert seen["keys"] == ["campus"]
    refreshed = sessions_repo.get(pending_session.session_id)
    assert refreshed.ai_status == AiStatus.ready_for_review
    assert refreshed.session_type == "campus"
