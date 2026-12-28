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
from collections.abc import Sequence
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from pydantic import ValidationError

from ..config import get_settings
from ..domain import AiStatus, Session, SessionTypeDef, WorkoutEntry
from ..repositories import sessions as sessions_repo
from ..repositories import users as users_repo
from ..repositories import workouts as workouts_repo
from ..schemas import ExtractedSession
from ..session_types import DEFAULT_SESSION_TYPES, types_for
from .transcribe import session_id_from_job_name

logger = logging.getLogger(__name__)

EXTRACTION_SYSTEM_PROMPT = """\
You extract structured climbing-training data from a spoken or written session log.
Only use information actually present in the input — never invent numbers,
exercises, or feelings the climber didn't mention. If something isn't
mentioned, leave it null/empty rather than guessing.

session_type is the main focus of the session; extra_types lists any other
session types also done in it (e.g. a limit-bouldering session that also
included fingerboarding and prehab). Don't repeat session_type in extra_types.

For workout_entries.metrics, use snake_case keys with the unit in the name
so entries are comparable over time: added_weight_lb, weight_lb,
hang_duration_sec, reps, sets, duration_min, top_grade, attempts, edge_mm.
"""


class ExtractionParseError(ValueError):
    """Bedrock's output didn't fit the expected schema."""


def _pickable(types: Sequence[SessionTypeDef]) -> list[SessionTypeDef]:
    return [t for t in types if not t.archived]


def build_extraction_prompt(transcript: str, types: Sequence[SessionTypeDef]) -> str:
    """`types` are the user's session types; archived ones aren't offered to the model."""
    pickable = _pickable(types)
    schema = ExtractedSession.model_json_schema()
    key_schema = {"type": "string", "enum": [t.key for t in pickable]}
    schema["properties"]["session_type"]["anyOf"] = [key_schema, {"type": "null"}]
    schema["properties"]["extra_types"]["items"] = key_schema
    type_list = "\n".join(f"- {t.key}: {t.label}" for t in pickable)
    return (
        f'Transcript:\n"""\n{transcript}\n"""\n\n'
        f"The climber's session types (key: name) — use the key, only from this list, "
        f"and null if none fits:\n{type_list}\n\n"
        "Extract the session as JSON matching this schema exactly "
        f"(respond with ONLY the JSON, no other text):\n{json.dumps(schema)}"
    )


def parse_extraction_response(
    raw_model_output: str, types: Sequence[SessionTypeDef]
) -> ExtractedSession:
    """
    Raises ExtractionParseError (never returns something half-valid)
    if the model's output isn't valid JSON matching ExtractedSession, or
    names a session type that isn't one of the user's current `types` —
    the caller must treat that as a failed extraction, not a partial
    success, per "never auto-commit an AI guess as ground truth."
    """
    try:
        payload = json.loads(raw_model_output)
    except json.JSONDecodeError as exc:
        raise ExtractionParseError(f"Model output wasn't valid JSON: {exc}") from exc

    try:
        extracted = ExtractedSession.model_validate(payload)
    except ValidationError as exc:
        raise ExtractionParseError(f"Model output didn't match the schema: {exc}") from exc

    known = {t.key for t in _pickable(types)}
    unknown = {extracted.session_type, *extracted.extra_types} - known - {None}
    if unknown:
        raise ExtractionParseError(f"Model invented session types: {', '.join(sorted(unknown))}")
    return extracted


def _reply_text(raw_body: str | bytes) -> str:
    """
    The text of a Messages API response. Blocks are picked by type, not
    position: a reply can start with a thinking block, or have no text at all
    (a refusal, or max_tokens reached first).
    """
    try:
        body = json.loads(raw_body)
        text = "".join(b["text"] for b in body["content"] if b["type"] == "text")
    except (ValueError, KeyError, TypeError) as exc:
        raise ExtractionParseError(f"Unexpected Bedrock response: {exc!r}") from exc
    if not text:
        raise ExtractionParseError(f"No text in reply (stop_reason: {body.get('stop_reason')})")
    return text


def invoke_bedrock(
    bedrock_client: Any, *, model_id: str, transcript: str, types: Sequence[SessionTypeDef]
) -> str:
    body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 4096,
        # Newer models think by default. This is simple extraction, and thinking
        # would add latency and use up max_tokens before the JSON is finished.
        "thinking": {"type": "disabled"},
        "system": EXTRACTION_SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": build_extraction_prompt(transcript, types)}],
    }
    response = bedrock_client.invoke_model(modelId=model_id, body=json.dumps(body))
    return _reply_text(response["body"].read())


def draft_from_text(
    session: Session,
    text: str,
    bedrock_client: Any,
    model_id: str,
    types: Sequence[SessionTypeDef],
) -> Session:
    """
    Turn free text (a transcript or a pasted note) into a draft on `session`:
    extracted fields + workout entries, ai_status ready_for_review — or
    extraction_failed, keeping the text, if the model's output is unusable.
    Shared by the Transcribe-completion Lambda and the paste-a-note endpoint.
    """
    session.raw_input_text = text
    session.ai_processed = True
    try:
        extracted = parse_extraction_response(
            invoke_bedrock(bedrock_client, model_id=model_id, transcript=text, types=types),
            types,
        )
    except (ExtractionParseError, ClientError, BotoCoreError):
        # Bad model output *or* Bedrock itself unavailable (throttled, no
        # model access, network): either way the user still has their text
        # and can fill the draft in by hand on the Review page — never leave
        # it stuck at "transcribing" or turn it into a 500.
        logger.exception("Extraction failed for session %s", session.session_id)
        session.ai_status = AiStatus.extraction_failed
        return sessions_repo.put(session)

    session.session_type = extracted.session_type
    session.extra_types = extracted.extra_types
    session.duration_min = extracted.duration_min
    session.effort = extracted.effort
    session.pain = extracted.pain
    session.notes = extracted.notes
    session.ai_status = AiStatus.ready_for_review

    # Entries first, session status last: if this dies midway the session
    # isn't left reading "ready" with entries missing.
    for entry in extracted.workout_entries:
        workouts_repo.put(
            WorkoutEntry(
                user_id=session.user_id,
                session_id=session.session_id,
                date=session.date,
                **entry.model_dump(),
            )
        )
    return sessions_repo.put(session)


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

    # The real "Transcribe Job State Change" event carries only the job name
    # and status — no media/output location. Transcripts are written to the
    # audio bucket by design (see transcribe.start_transcription_job).
    try:
        transcript_obj = s3_client.get_object(
            Bucket=settings.audio_bucket, Key=f"transcripts/{job_name}.json"
        )
        transcribe_output = json.loads(transcript_obj["Body"].read())
        transcript = transcribe_output["results"]["transcripts"][0]["transcript"]
    except (ClientError, BotoCoreError, KeyError, IndexError, ValueError):
        # Deterministic failure: mark it so the user can fill it in, rather
        # than raise (Lambda would retry the same failure) and leave the
        # draft stuck at "transcribing".
        logger.exception("Couldn't read transcript for session %s", session_id)
        session.ai_status = AiStatus.extraction_failed
        sessions_repo.put(session)
        return

    user = users_repo.get(session.user_id)
    types = types_for(user) if user else DEFAULT_SESSION_TYPES
    draft_from_text(session, transcript, bedrock_client, settings.bedrock_model_id, types)
