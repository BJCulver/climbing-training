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
from ..db import get_session_factory
from ..models import AiStatus, Session

logger = logging.getLogger(__name__)

# Upload keys are always uploads/<user_id>/<YYYY-MM-DD>/<uuid>.<ext> —
# the presigned-URL endpoint (routers/uploads.py) generates keys in
# exactly this shape, so this is the one place that parses it back.
UPLOAD_KEY_PREFIX = "uploads/"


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


def start_transcription_job(
    transcribe_client: Any, *, job_name: str, media_s3_uri: str, output_bucket: str
) -> None:
    transcribe_client.start_transcription_job(
        TranscriptionJobName=job_name,
        Media={"MediaFileUri": media_s3_uri},
        MediaFormat="webm",
        LanguageCode="en-US",
        OutputBucketName=output_bucket,
        OutputKey=f"transcripts/{job_name}.json",
    )


def handler(event: dict, _context: Any) -> None:
    settings = get_settings()
    session_local = get_session_factory()
    db = session_local()

    transcribe_client = boto3.client("transcribe", region_name=settings.aws_region)

    try:
        for record in event["Records"]:
            bucket = record["s3"]["bucket"]["name"]
            key = record["s3"]["object"]["key"]

            session_row = Session(
                user_id=user_id_from_upload_key(key),
                date=date_from_upload_key(key),
                raw_input_audio_s3_key=key,
                ai_status=AiStatus.transcribing,
            )
            db.add(session_row)
            db.flush()  # assigns session_row.id

            job_name = job_name_for_session(session_row.id)
            media_s3_uri = f"s3://{bucket}/{key}"
            start_transcription_job(
                transcribe_client,
                job_name=job_name,
                media_s3_uri=media_s3_uri,
                output_bucket=bucket,
            )
            logger.info("Started Transcribe job %s for session %s", job_name, session_row.id)

        db.commit()
    finally:
        db.close()
