"""
Lambda handler: triggered by the EventBridge rule on Transcribe job
completion/failure. Fetches the transcript, asks Bedrock Claude to
extract structured session/workout data from it, and writes a draft —
never a confirmed fact — for the Review page to show.

`build_extraction_prompt` and `parse_extraction_response` are pure
(no AWS calls) and unit-tested directly. `invoke_bedrock` and `handler`
are the thin AWS-calling wrappers around them, exercised with
moto-mocked S3/Transcribe and a mocked Bedrock client in tests — no
real Bedrock calls outside the explicit @pytest.mark.eval suite.
"""

import json
import logging
from typing import Any

import boto3
from pydantic import ValidationError

from ..config import get_settings
from ..domain import AiStatus, WorkoutEntry
from ..repositories import sessions as sessions_repo
from ..repositories import workouts as workouts_repo
from ..schemas import ExtractedSession
from .transcribe import session_id_from_job_name

logger = logging.getLogger(__name__)

EXTRACTION_SYSTEM_PROMPT = """\
You extract structured climbing-training data from a spoken session log.
Only use information actually present in the transcript — never invent
numbers, exercises, or feelings the climber didn't mention. If something
isn't mentioned, leave it null/empty rather than guessing.
"""


class ExtractionParseError(ValueError):
    """Bedrock's output didn't fit the expected schema."""


def build_extraction_prompt(transcript: str) -> str:
    schema = ExtractedSession.model_json_schema()
    return (
        f'Transcript:\n"""\n{transcript}\n"""\n\n'
        "Extract the session as JSON matching this schema exactly "
        f"(respond with ONLY the JSON, no other text):\n{json.dumps(schema)}"
    )


def parse_extraction_response(raw_model_output: str) -> ExtractedSession:
    """
    Raises ExtractionParseError (never returns something half-valid)
    if the model's output isn't valid JSON matching ExtractedSession —
    the caller must treat that as a failed extraction, not a partial
    success, per "never auto-commit an AI guess as ground truth."
    """
    try:
        payload = json.loads(raw_model_output)
    except json.JSONDecodeError as exc:
        raise ExtractionParseError(f"Model output wasn't valid JSON: {exc}") from exc

    try:
        return ExtractedSession.model_validate(payload)
    except ValidationError as exc:
        raise ExtractionParseError(f"Model output didn't match the schema: {exc}") from exc


def invoke_bedrock(bedrock_client: Any, *, model_id: str, transcript: str) -> str:
    body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 1024,
        "system": EXTRACTION_SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": build_extraction_prompt(transcript)}],
    }
    response = bedrock_client.invoke_model(modelId=model_id, body=json.dumps(body))
    response_body = json.loads(response["body"].read())
    return response_body["content"][0]["text"]


def handler(event: dict, _context: Any) -> None:
    settings = get_settings()
    s3_client = boto3.client("s3", region_name=settings.aws_region)
    bedrock_client = boto3.client("bedrock-runtime", region_name=settings.aws_region)

    detail = event["detail"]
    job_name = detail["TranscriptionJobName"]
    session_id = session_id_from_job_name(job_name)

    session = sessions_repo.get(session_id)
    if session is None:
        logger.error("No session for job %s (session %s)", job_name, session_id)
        return

    if detail["TranscriptionJobStatus"] == "FAILED":
        session.ai_status = AiStatus.extraction_failed
        sessions_repo.put(session)
        return

    transcript_bucket = detail["Media"]["MediaFileUri"].split("/")[2]
    transcript_obj = s3_client.get_object(
        Bucket=transcript_bucket, Key=f"transcripts/{job_name}.json"
    )
    transcribe_output = json.loads(transcript_obj["Body"].read())
    session.raw_input_text = transcribe_output["results"]["transcripts"][0]["transcript"]

    try:
        raw_output = invoke_bedrock(
            bedrock_client, model_id=settings.bedrock_model_id, transcript=session.raw_input_text
        )
        extracted = parse_extraction_response(raw_output)
    except ExtractionParseError:
        logger.exception("Extraction failed for session %s", session_id)
        session.ai_status = AiStatus.extraction_failed
        sessions_repo.put(session)
        return

    session.session_type = extracted.session_type
    session.duration_min = extracted.duration_min
    session.effort = extracted.effort
    session.pain = extracted.pain
    session.notes = extracted.notes
    session.ai_status = AiStatus.ready_for_review

    # Entries first, session status last: if this Lambda dies midway the
    # session still reads "transcribing", not "ready" with missing entries.
    for entry in extracted.workout_entries:
        workouts_repo.put(
            WorkoutEntry(
                user_id=session.user_id,
                session_id=session.session_id,
                date=session.date,
                **entry.model_dump(),
            )
        )
    sessions_repo.put(session)
