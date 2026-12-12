import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from ..db import get_db
from ..models import Session as SessionModel
from ..schemas import SessionCreate, SessionRead
from ..services.schedule_lookup import resolve_schedule_week

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", response_model=SessionRead, status_code=201)
def create_session(
    body: SessionCreate,
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
    db: DbSession = Depends(get_db),
) -> SessionModel:
    schedule_week = resolve_schedule_week(db, user_id, body.date)

    session_row = SessionModel(
        user_id=user_id,
        schedule_week_id=schedule_week.id if schedule_week else None,
        **body.model_dump(),
    )
    db.add(session_row)
    db.commit()
    db.refresh(session_row)
    return session_row


@router.get("/{session_id}", response_model=SessionRead)
def get_session(session_id: uuid.UUID, db: DbSession = Depends(get_db)) -> SessionModel:
    session_row = db.get(SessionModel, session_id)
    if session_row is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session_row


@router.get("", response_model=list[SessionRead])
def list_sessions(
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
    db: DbSession = Depends(get_db),
) -> list[SessionModel]:
    stmt = (
        select(SessionModel)
        .where(SessionModel.user_id == user_id)
        .order_by(SessionModel.date.desc())
    )
    return list(db.execute(stmt).scalars())
