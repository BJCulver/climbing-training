import uuid
from datetime import date

from fastapi import APIRouter

from ..domain import ScheduleWeek
from ..repositories import schedule as schedule_repo
from ..schemas import ScheduleWeekRead

router = APIRouter(prefix="/schedule", tags=["schedule"])


@router.get("/current", response_model=ScheduleWeekRead | None)
def get_current_week(
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
    on_date: date | None = None,
) -> ScheduleWeek | None:
    return schedule_repo.resolve_week(user_id, on_date or date.today())


@router.get("", response_model=list[ScheduleWeekRead])
def list_schedule(
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
) -> list[ScheduleWeek]:
    return schedule_repo.list_weeks(user_id)
