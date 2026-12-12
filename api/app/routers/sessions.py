import uuid

from fastapi import APIRouter, HTTPException

from ..domain import Session
from ..repositories import schedule as schedule_repo
from ..repositories import sessions as sessions_repo
from ..schemas import SessionCreate, SessionRead

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", response_model=SessionRead, status_code=201)
def create_session(
    body: SessionCreate,
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
) -> Session:
    week = schedule_repo.resolve_week(user_id, body.date)
    session = Session(
        user_id=user_id,
        schedule_week_start=week.week_start_date if week else None,
        **body.model_dump(),
    )
    return sessions_repo.put(session)


@router.get("/{session_id}", response_model=SessionRead)
def get_session(session_id: uuid.UUID) -> Session:
    session = sessions_repo.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.get("", response_model=list[SessionRead])
def list_sessions(
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
) -> list[Session]:
    return sessions_repo.list_for_user(user_id)
