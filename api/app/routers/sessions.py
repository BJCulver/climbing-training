import uuid

import boto3
from fastapi import APIRouter, Depends, HTTPException, Response

from ..auth import current_user
from ..config import Settings, get_settings
from ..domain import DRAFT_STATUSES, LOGGED_STATUSES, AiStatus, Session, User, WorkoutEntry
from ..dynamo import ConflictError
from ..repositories import schedule as schedule_repo
from ..repositories import sessions as sessions_repo
from ..repositories import workouts as workouts_repo
from ..schemas import (
    NoteCreate,
    SessionConfirm,
    SessionCreate,
    SessionRead,
    SessionUpdate,
    WorkoutEntryRead,
)
from ..services.extract import draft_from_text
from ..services.transcribe import job_name_for_session
from ..session_types import require_known, types_for

router = APIRouter(prefix="/sessions", tags=["sessions"])

ALREADY_LOGGED = "This draft was already confirmed or discarded."


def _week_start_for(user_id: uuid.UUID, day):
    week = schedule_repo.resolve_week(user_id, day)
    return week.week_start_date if week else None


def _owned_session(session_id: uuid.UUID, user: User) -> Session:
    session = sessions_repo.get(session_id)
    # 404 rather than 403 for someone else's session: don't confirm it exists.
    if session is None or session.user_id != user.user_id:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.post("", response_model=SessionRead, status_code=201)
def create_session(body: SessionCreate, user: User = Depends(current_user)) -> Session:
    require_known(user, [body.session_type, *body.extra_types])
    session = Session(
        user_id=user.user_id,
        schedule_week_start=_week_start_for(user.user_id, body.date),
        **body.model_dump(),
    )
    return sessions_repo.put(session)


@router.post("/from-note", response_model=SessionRead, status_code=201)
def create_from_note(
    body: NoteCreate,
    user: User = Depends(current_user),
) -> Session:
    """A pasted/typed note -> AI draft for review. Same extraction as voice memos, minus Transcribe."""
    session = Session(
        user_id=user.user_id,
        date=body.date,
        schedule_week_start=_week_start_for(user.user_id, body.date),
        raw_input_text=body.text,
        ai_status=AiStatus.transcribing,
    )
    # Saved first, so the text survives even if this times out waiting for Claude.
    sessions_repo.create(session)
    return draft_from_text(session, body.text, types_for(user))


@router.get("/{session_id}", response_model=SessionRead)
def get_session(session_id: uuid.UUID, user: User = Depends(current_user)) -> Session:
    return _owned_session(session_id, user)


@router.get("/{session_id}/workout-entries", response_model=list[WorkoutEntryRead])
def get_session_entries(
    session_id: uuid.UUID, user: User = Depends(current_user)
) -> list[WorkoutEntry]:
    session = _owned_session(session_id, user)
    return workouts_repo.list_for_session(user.user_id, session.session_id, session.date)


@router.get("", response_model=list[SessionRead])
def list_sessions(drafts: bool = False, user: User = Depends(current_user)) -> list[Session]:
    """Confirmed/manual sessions by default; `?drafts=true` for AI drafts awaiting review."""
    return [s for s in sessions_repo.list_for_user(user.user_id) if s.is_draft == drafts]


@router.post("/{session_id}/confirm", response_model=SessionRead)
def confirm_draft(
    session_id: uuid.UUID, body: SessionConfirm, user: User = Depends(current_user)
) -> Session:
    """
    Accept a reviewed AI draft. The submitted entries replace the draft's entries.
    One that's still transcribing can be filled in by hand too, so none can get stuck.
    """
    session = _owned_session(session_id, user)
    if not session.is_draft:
        raise HTTPException(status_code=409, detail=ALREADY_LOGGED)
    # Before touching entries: a rejected confirm must leave the draft intact.
    require_known(user, [body.session_type, *body.extra_types])

    fields = body.model_dump(exclude={"workout_entries"})
    confirmed = session.model_copy(update={**fields, "ai_status": AiStatus.confirmed})
    entries = [
        WorkoutEntry(
            user_id=user.user_id,
            session_id=session.session_id,
            date=session.date,
            **entry.model_dump(),
        )
        for entry in body.workout_entries
    ]
    try:
        return sessions_repo.replace(
            confirmed,
            if_status=DRAFT_STATUSES,
            remove=workouts_repo.list_for_session(user.user_id, session.session_id, session.date),
            add=entries,
        )
    except ConflictError:
        raise HTTPException(status_code=409, detail=ALREADY_LOGGED) from None


@router.put("/{session_id}", response_model=SessionRead)
def update_session(
    session_id: uuid.UUID, body: SessionUpdate, user: User = Depends(current_user)
) -> Session:
    """Correct a logged session. Its measurements move with it if the date changes."""
    session = _owned_session(session_id, user)
    if session.is_draft:
        raise HTTPException(status_code=409, detail="Confirm this draft in Review first.")
    require_known(user, [body.session_type, *body.extra_types])

    updated = session.model_copy(
        update={
            **body.model_dump(),
            "schedule_week_start": _week_start_for(user.user_id, body.date),
        }
    )
    entries = (
        workouts_repo.list_for_session(user.user_id, session.session_id, session.date)
        if body.date != session.date
        else []
    )
    try:
        return sessions_repo.replace(
            updated,
            if_status=LOGGED_STATUSES,
            remove=entries,
            add=[e.model_copy(update={"date": body.date}) for e in entries],
        )
    except ConflictError:
        raise HTTPException(
            status_code=409, detail="This session changed or was deleted. Reload to see it."
        ) from None


@router.delete("/{session_id}", status_code=204)
def delete_session(
    session_id: uuid.UUID,
    user: User = Depends(current_user),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Discard a draft or delete a logged session — entries and any audio/transcript go too."""
    session = _owned_session(session_id, user)
    for entry in workouts_repo.list_for_session(user.user_id, session.session_id, session.date):
        workouts_repo.delete(entry)

    if session.raw_input_audio_s3_key and settings.audio_bucket:
        s3 = boto3.client("s3", region_name=settings.aws_region)
        for key in (
            session.raw_input_audio_s3_key,
            f"transcripts/{job_name_for_session(session.session_id)}.json",
        ):
            s3.delete_object(Bucket=settings.audio_bucket, Key=key)

    sessions_repo.delete(session.session_id)
    return Response(status_code=204)
