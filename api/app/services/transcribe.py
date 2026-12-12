"""
Lambda handler: triggered by an S3 upload under uploads/ (see the
pipeline Terraform module). Starts an Amazon Transcribe job and creates
the `sessions` row that the rest of the AI-logging pipeline updates.

Job naming convention: the Transcribe job name encodes the session id
(`session-<uuid>`) so extract.py can recover which session a completed
job belongs to from the EventBridge event alone, with no extra lookup
table needed. Job names must be unique per account/region, which a
fresh UUID per session already guarantees.
"""

import logging
import uuid
from datetime import date
from typing import Any

import boto3

from ..config import get_settings
from ..domain import AiStatus, Session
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
) -> None:
    transcribe_client.start_transcription_job(
        TranscriptionJobName=job_name,
        Media={"MediaFileUri": media_s3_uri},
        MediaFormat=media_format_for_key(media_s3_uri),
        LanguageCode="en-US",
        OutputBucketName=output_bucket,
        OutputKey=f"transcripts/{job_name}.json",
    )


def handler(event: dict, _context: Any) -> None:
    transcribe_client = boto3.client("transcribe", region_name=get_settings().aws_region)

    for record in event["Records"]:
        bucket = record["s3"]["bucket"]["name"]
        key = record["s3"]["object"]["key"]
        user_id = user_id_from_upload_key(key)
        day = date_from_upload_key(key)
        week = schedule_repo.resolve_week(user_id, day)

        session = sessions_repo.put(
            Session(
                user_id=user_id,
                date=day,
                schedule_week_start=week.week_start_date if week else None,
                raw_input_audio_s3_key=key,
                ai_status=AiStatus.transcribing,
            )
        )

        job_name = job_name_for_session(session.session_id)
        start_transcription_job(
            transcribe_client,
            job_name=job_name,
            media_s3_uri=f"s3://{bucket}/{key}",
            output_bucket=bucket,
        )
        logger.info("Started Transcribe job %s for session %s", job_name, session.session_id)
