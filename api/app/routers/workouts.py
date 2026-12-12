import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from ..db import get_db
from ..models import WorkoutEntry
from ..schemas import WorkoutEntryCreate, WorkoutEntryRead

router = APIRouter(prefix="/workout-entries", tags=["workout-entries"])


@router.post("", response_model=WorkoutEntryRead, status_code=201)
def create_workout_entry(
    body: WorkoutEntryCreate,
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
    db: DbSession = Depends(get_db),
) -> WorkoutEntry:
    entry = WorkoutEntry(user_id=user_id, **body.model_dump())
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@router.get("", response_model=list[WorkoutEntryRead])
def list_workout_entries(
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
    exercise: str | None = None,
    db: DbSession = Depends(get_db),
) -> list[WorkoutEntry]:
    stmt = select(WorkoutEntry).where(WorkoutEntry.user_id == user_id)
    if exercise:
        stmt = stmt.where(WorkoutEntry.exercise == exercise)
    stmt = stmt.order_by(WorkoutEntry.date.desc())
    return list(db.execute(stmt).scalars())
