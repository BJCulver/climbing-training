from fastapi import APIRouter, Depends, HTTPException

from ..auth import current_user
from ..domain import User, WorkoutEntry
from ..repositories import sessions as sessions_repo
from ..repositories import workouts as workouts_repo
from ..schemas import WorkoutEntryCreate, WorkoutEntryRead

router = APIRouter(prefix="/workout-entries", tags=["workout-entries"])


@router.post("", response_model=WorkoutEntryRead, status_code=201)
def create_workout_entry(
    body: WorkoutEntryCreate, user: User = Depends(current_user)
) -> WorkoutEntry:
    # No foreign keys in DynamoDB — the referential check lives here now.
    if body.session_id is not None:
        session = sessions_repo.get(body.session_id)
        if session is None or session.user_id != user.user_id:
            raise HTTPException(status_code=422, detail="session_id does not exist")
    return workouts_repo.put(WorkoutEntry(user_id=user.user_id, **body.model_dump()))


@router.get("", response_model=list[WorkoutEntryRead])
def list_workout_entries(
    exercise: str | None = None, user: User = Depends(current_user)
) -> list[WorkoutEntry]:
    return workouts_repo.list_for_user(user.user_id, exercise=exercise)
