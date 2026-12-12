import uuid

from fastapi import APIRouter, Depends, HTTPException

from ..auth import current_user
from ..domain import Session, User
from ..repositories import schedule as schedule_repo
from ..repositories import sessions as sessions_repo
from ..schemas import SessionCreate, SessionRead

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", response_model=SessionRead, status_code=201)
def create_session(body: SessionCreate, user: User = Depends(current_user)) -> Session:
    week = schedule_repo.resolve_week(user.user_id, body.date)
    session = Session(
        user_id=user.user_id,
        schedule_week_start=week.week_start_date if week else None,
        **body.model_dump(),
    )
    return sessions_repo.put(session)


@router.get("/{session_id}", response_model=SessionRead)
def get_session(session_id: uuid.UUID, user: User = Depends(current_user)) -> Session:
    session = sessions_repo.get(session_id)
    # 404 rather than 403 for someone else's session: don't confirm it exists.
    if session is None or session.user_id != user.user_id:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.get("", response_model=list[SessionRead])
def list_sessions(user: User = Depends(current_user)) -> list[Session]:
    return sessions_repo.list_for_user(user.user_id)
