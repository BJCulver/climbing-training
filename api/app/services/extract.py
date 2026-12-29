"""
Lambda handler: triggered by the EventBridge rule on Transcribe job
completion/failure. Fetches the transcript, asks Claude to
extract structured session/workout data from it, and writes a draft —
never a confirmed fact — for the Review page to show.

`build_extraction_prompt` and `parse_extraction_response` are pure
(no outside calls) and unit-tested directly. `handler` is the thin
wrapper around them, exercised with moto-mocked S3/Transcribe and a fake
Claude in tests.
"""

import json
import logging
import re
from collections.abc import Sequence
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from pydantic import ValidationError

from ..config import get_settings
from ..domain import AiStatus, Session, SessionTypeDef, WorkoutEntry
from ..dynamo import ConflictError
from ..repositories import sessions as sessions_repo
from ..repositories import users as users_repo
from ..schemas import ExtractedSession
from ..session_types import DEFAULT_SESSION_TYPES, types_for
from .claude import ClaudeError, ask_claude
from .transcribe import session_id_from_job_name

# Every failure below logs "Draft failed", which is what sends the alert email
# (infra/modules/alerts).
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
    """Claude's output didn't fit the expected schema."""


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


def _without_code_fence(text: str) -> str:
    """Models sometimes wrap JSON in ```json ... ``` even when told not to."""
    match = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", text, re.DOTALL)
    return match.group(1) if match else text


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
        payload = json.loads(_without_code_fence(raw_model_output))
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


def _finish_draft(
    session: Session, status: AiStatus, entries: Sequence[WorkoutEntry] = ()
) -> Session:
    """
    Save the result, unless the draft has moved on: events can arrive twice,
    and the user can discard a draft or fill it in while this runs. Their
    version wins.
    """
    session.ai_status = status
    try:
        return sessions_repo.replace(session, if_status={AiStatus.transcribing}, add=entries)
    except ConflictError:
        logger.info("Session %s has moved on; leaving it as it is", session.session_id)
        return sessions_repo.get(session.session_id) or session


def draft_from_text(
    session: Session,
    text: str,
    types: Sequence[SessionTypeDef],
) -> Session:
    """
    Turn free text (a transcript or a pasted note) into a draft on `session`,
    which is already saved as "transcribing":
    extracted fields + workout entries, ai_status ready_for_review — or
    extraction_failed, keeping the text, if the model's output is unusable.
    Shared by the Transcribe-completion Lambda and the paste-a-note endpoint.
    """
    session.raw_input_text = text
    session.ai_processed = True
    try:
        extracted = parse_extraction_response(
            ask_claude(
                system=EXTRACTION_SYSTEM_PROMPT, prompt=build_extraction_prompt(text, types)
            ),
            types,
        )
    except (ExtractionParseError, ClaudeError):
        # Bad model output *or* Claude itself unavailable (not set up, out of
        # credit, network): either way the user still has their text
        # and can fill the draft in by hand on the Review page — never leave
        # it stuck at "transcribing" or turn it into a 500.
        logger.exception("Draft failed: couldn't read the note for session %s", session.session_id)
        return _finish_draft(session, AiStatus.extraction_failed)

    session.session_type = extracted.session_type
    session.extra_types = extracted.extra_types
    session.duration_min = extracted.duration_min
    session.effort = extracted.effort
    session.pain = extracted.pain
    session.notes = extracted.notes
    entries = [
        WorkoutEntry(
            user_id=session.user_id,
            session_id=session.session_id,
            date=session.date,
            **entry.model_dump(),
        )
        for entry in extracted.workout_entries
    ]
    return _finish_draft(session, AiStatus.ready_for_review, entries)


def handler(event: dict, _context: Any) -> None:
    settings = get_settings()
    s3_client = boto3.client("s3", region_name=settings.aws_region)

    detail = event["detail"]
    job_name = detail["TranscriptionJobName"]
    session_id = session_id_from_job_name(job_name)

    session = sessions_repo.get(session_id)
    if session is None:
        # Discarded while it was being transcribed.
        logger.info("No session for job %s any more", job_name)
        return
    if session.ai_status != AiStatus.transcribing:
        logger.info("Session %s is already %s", session_id, session.ai_status.value)
        return

    if detail["TranscriptionJobStatus"] == "FAILED":
        logger.error("Draft failed: transcription failed for session %s", session_id)
        _finish_draft(session, AiStatus.extraction_failed)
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
        logger.exception("Draft failed: couldn't fetch the transcript for session %s", session_id)
        _finish_draft(session, AiStatus.extraction_failed)
        return

    user = users_repo.get(session.user_id)
    types = types_for(user) if user else DEFAULT_SESSION_TYPES
    draft_from_text(session, transcript, types)
