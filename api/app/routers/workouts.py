import uuid

from fastapi import APIRouter, HTTPException

from ..domain import WorkoutEntry
from ..repositories import sessions as sessions_repo
from ..repositories import workouts as workouts_repo
from ..schemas import WorkoutEntryCreate, WorkoutEntryRead

router = APIRouter(prefix="/workout-entries", tags=["workout-entries"])


@router.post("", response_model=WorkoutEntryRead, status_code=201)
def create_workout_entry(
    body: WorkoutEntryCreate,
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
) -> WorkoutEntry:
    # No foreign keys in DynamoDB — the referential check lives here now.
    if body.session_id is not None:
        session = sessions_repo.get(body.session_id)
        if session is None or session.user_id != user_id:
            raise HTTPException(status_code=422, detail="session_id does not exist")
    return workouts_repo.put(WorkoutEntry(user_id=user_id, **body.model_dump()))


@router.get("", response_model=list[WorkoutEntryRead])
def list_workout_entries(
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
    exercise: str | None = None,
) -> list[WorkoutEntry]:
    return workouts_repo.list_for_user(user_id, exercise=exercise)
