"""The real start_transcribe handler against moto S3/Transcribe/DynamoDB."""

import boto3
import pytest
from botocore.exceptions import ClientError

from app.domain import AiStatus
from app.repositories import sessions as sessions_repo
from app.services import transcribe as transcribe_module


def _upload_event(bucket: str, key: str) -> dict:
    return {"Records": [{"s3": {"bucket": {"name": bucket}, "object": {"key": key}}}]}


@pytest.mark.parametrize("ext", ["webm", "m4a", "mp3"])
def test_handler_creates_session_and_starts_transcribe_job(sample_user, sample_schedule_week, ext):
    s3 = boto3.client("s3", region_name="us-east-1")
    s3.create_bucket(Bucket="test-audio-bucket")
    key = f"uploads/{sample_user.user_id}/2027-01-06/{'a' * 32}.{ext}"
    s3.put_object(Bucket="test-audio-bucket", Key=key, Body=b"fake audio bytes")

    transcribe_module.handler(_upload_event("test-audio-bucket", key), None)

    sessions = sessions_repo.list_for_user(sample_user.user_id)
    assert len(sessions) == 1
    session = sessions[0]
    assert session.ai_status == AiStatus.transcribing
    assert session.raw_input_audio_s3_key == key
    assert str(session.date) == "2027-01-06"
    assert session.schedule_week_start == sample_schedule_week.week_start_date

    jobs = boto3.client("transcribe", region_name="us-east-1").list_transcription_jobs()
    names = [j["TranscriptionJobName"] for j in jobs["TranscriptionJobSummaries"]]
    assert names == [transcribe_module.job_name_for_session(session.session_id)]


def test_job_name_round_trips_to_session_id(sample_user):
    job_name = transcribe_module.job_name_for_session(sample_user.user_id)
    assert transcribe_module.session_id_from_job_name(job_name) == sample_user.user_id


def test_upload_key_parsing_matches_the_convention():
    user_id = "11111111-1111-1111-1111-111111111111"
    key = f"uploads/{user_id}/2027-03-15/abc.webm"
    assert str(transcribe_module.date_from_upload_key(key)) == "2027-03-15"
    assert str(transcribe_module.user_id_from_upload_key(key)) == user_id


def test_media_format_comes_from_the_extension():
    assert transcribe_module.media_format_for_key("s3://b/uploads/u/d/x.webm") == "webm"
    assert transcribe_module.media_format_for_key("s3://b/uploads/u/d/x.m4a") == "mp4"
    assert transcribe_module.media_format_for_key("s3://b/uploads/u/d/x.MP3") == "mp3"
    with pytest.raises(ValueError):
        transcribe_module.media_format_for_key("s3://b/uploads/u/d/x.bin")


@pytest.fixture()
def upload(sample_user) -> dict:
    s3 = boto3.client("s3", region_name="us-east-1")
    s3.create_bucket(Bucket="test-audio-bucket")
    key = f"uploads/{sample_user.user_id}/2027-01-06/{'a' * 32}.webm"
    s3.put_object(Bucket="test-audio-bucket", Key=key, Body=b"fake audio bytes")
    return _upload_event("test-audio-bucket", key)


def _only_draft(user):
    [session] = sessions_repo.list_for_user(user.user_id)
    return session


def _refuse(*_a, **_k):
    raise ClientError({"Error": {"Code": "LimitExceededException"}}, "StartTranscriptionJob")


def test_the_same_upload_event_twice_makes_one_draft_and_one_job(sample_user, upload):
    transcribe_module.handler(upload, None)
    transcribe_module.handler(upload, None)

    assert _only_draft(sample_user).ai_status == AiStatus.transcribing
    jobs = boto3.client("transcribe", region_name="us-east-1").list_transcription_jobs()
    assert len(jobs["TranscriptionJobSummaries"]) == 1


def test_a_job_that_cannot_start_leaves_one_draft_to_fill_in(monkeypatch, sample_user, upload):
    """Lambda calls the handler three times in all."""
    with monkeypatch.context() as broken:
        broken.setattr(transcribe_module, "start_transcription_job", _refuse)
        for _ in range(3):
            with pytest.raises(ClientError):  # what makes Lambda retry, and the alarm count it
                transcribe_module.handler(upload, None)
        assert _only_draft(sample_user).ai_status == AiStatus.extraction_failed

    transcribe_module.handler(upload, None)  # and a later try can still work
    assert _only_draft(sample_user).ai_status == AiStatus.transcribing


@pytest.mark.parametrize(
    "change",
    [{"raw_input_text": "easy day"}, {"ai_status": AiStatus.confirmed}],
    ids=["read", "confirmed"],
)
def test_a_late_repeat_leaves_a_finished_draft_alone(monkeypatch, sample_user, upload, change):
    transcribe_module.handler(upload, None)
    finished = _only_draft(sample_user).model_copy(update=change)
    sessions_repo.put(finished)
    monkeypatch.setattr(transcribe_module, "start_transcription_job", _refuse)

    transcribe_module.handler(upload, None)

    assert _only_draft(sample_user) == finished


def test_a_late_repeat_does_not_restart_a_recording_transcribe_could_not_read(sample_user, upload):
    transcribe_module.handler(upload, None)
    failed = _only_draft(sample_user).model_copy(update={"ai_status": AiStatus.extraction_failed})
    sessions_repo.put(failed)

    transcribe_module.handler(upload, None)

    assert _only_draft(sample_user).ai_status == AiStatus.extraction_failed


def test_a_draft_confirmed_while_the_job_fails_to_start_is_kept(monkeypatch, sample_user, upload):
    def confirmed_meanwhile(*_a, **_k):
        done = _only_draft(sample_user).model_copy(update={"ai_status": AiStatus.confirmed})
        sessions_repo.put(done)
        _refuse()

    monkeypatch.setattr(transcribe_module, "start_transcription_job", confirmed_meanwhile)
    with pytest.raises(ClientError):
        transcribe_module.handler(upload, None)
    assert _only_draft(sample_user).ai_status == AiStatus.confirmed
