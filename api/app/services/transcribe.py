"""
Lambda handler: triggered by an S3 upload under uploads/ (see the
pipeline Terraform module). Starts an Amazon Transcribe job and creates
the `sessions` row that the rest of the AI-logging pipeline updates.

Job naming convention: the Transcribe job name encodes the session id
(`session-<uuid>`) so extract.py can recover which session a completed
job belongs to from the EventBridge event alone, with no extra lookup
table needed.

The session id comes from the upload's key, so the same upload always means
the same session and job. S3 can deliver an event twice and Lambda retries a
failed one; neither makes a second draft.
"""

import logging
import uuid
from datetime import date
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from ..config import get_settings
from ..domain import AiStatus, Session
from ..dynamo import ConflictError
from ..repositories import schedule as schedule_repo
from ..repositories import sessions as sessions_repo

logger = logging.getLogger(__name__)

# Upload keys are always uploads/<user_id>/<YYYY-MM-DD>/<uuid>.<ext> —
# routers/uploads.py generates exactly this shape; the two functions
# below are the only place that parses it back.


def job_name_for_session(session_id: uuid.UUID) -> str:
    return f"session-{session_id}"


def session_id_from_job_name(job_name: str) -> uuid.UUID:
    return uuid.UUID(job_name.removeprefix("session-"))


def session_id_for_upload(key: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, key)


def date_from_upload_key(key: str) -> date:
    _prefix, _user_id, date_str, _filename = key.split("/", 3)
    return date.fromisoformat(date_str)


def user_id_from_upload_key(key: str) -> uuid.UUID:
    _prefix, user_id_str, _date_str, _filename = key.split("/", 3)
    return uuid.UUID(user_id_str)


# Transcribe needs the container format named explicitly; it comes from the
# extension routers/uploads.py chose from the upload's content type.
MEDIA_FORMAT_BY_EXTENSION = {"webm": "webm", "m4a": "mp4", "mp4": "mp4", "mp3": "mp3", "wav": "wav"}


def media_format_for_key(key: str) -> str:
    ext = key.rsplit(".", 1)[-1].lower()
    if ext not in MEDIA_FORMAT_BY_EXTENSION:
        raise ValueError(f"Unsupported audio format for Transcribe: {key}")
    return MEDIA_FORMAT_BY_EXTENSION[ext]


def start_transcription_job(
    transcribe_client: Any, *, job_name: str, media_s3_uri: str, output_bucket: str
) -> bool:
    """False if this job was already started by an earlier try."""
    try:
        transcribe_client.start_transcription_job(
            TranscriptionJobName=job_name,
            Media={"MediaFileUri": media_s3_uri},
            MediaFormat=media_format_for_key(media_s3_uri),
            LanguageCode="en-US",
            OutputBucketName=output_bucket,
            OutputKey=f"transcripts/{job_name}.json",
        )
    except transcribe_client.exceptions.ConflictException:
        return False
    return True


def _session_for_upload(key: str) -> Session | None:
    """The upload's draft, new or from an earlier try. None if there's nothing left to do."""
    user_id = user_id_from_upload_key(key)
    day = date_from_upload_key(key)
    week = schedule_repo.resolve_week(user_id, day)
    session = Session(
        session_id=session_id_for_upload(key),
        user_id=user_id,
        date=day,
        schedule_week_start=week.week_start_date if week else None,
        raw_input_audio_s3_key=key,
        ai_status=AiStatus.transcribing,
    )
    try:
        return sessions_repo.create(session)
    except ConflictError:
        existing = sessions_repo.get(session.session_id)
    # Its text arrived, or the user has filled it in or discarded it.
    if existing is None or existing.raw_input_text is not None or not existing.is_draft:
        return None
    return existing


def _set_status(session: Session, status: AiStatus) -> None:
    changed = session.model_copy(update={"ai_status": status})
    try:
        sessions_repo.replace(changed, if_status={session.ai_status})
    except ConflictError:
        logger.info("Session %s has moved on; leaving it as it is", session.session_id)


def handler(event: dict, _context: Any) -> None:
    transcribe_client = boto3.client("transcribe", region_name=get_settings().aws_region)

    for record in event["Records"]:
        bucket = record["s3"]["bucket"]["name"]
        key = record["s3"]["object"]["key"]
        session = _session_for_upload(key)
        if session is None:
            logger.info("Nothing left to do for %s", key)
            continue

        job_name = job_name_for_session(session.session_id)
        try:
            started = start_transcription_job(
                transcribe_client,
                job_name=job_name,
                media_s3_uri=f"s3://{bucket}/{key}",
                output_bucket=bucket,
            )
        except (ClientError, BotoCoreError, ValueError):
            # The user can fill this in by hand meanwhile. Raising makes Lambda
            # try again, and counts toward the alarm.
            _set_status(session, AiStatus.extraction_failed)
            raise
        if started and session.ai_status == AiStatus.extraction_failed:
            _set_status(session, AiStatus.transcribing)  # this try worked
        logger.info("Transcribe job %s: %s", job_name, "started" if started else "already started")
