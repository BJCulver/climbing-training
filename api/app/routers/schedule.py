from datetime import date

from fastapi import APIRouter, Depends

from ..auth import current_user
from ..domain import ScheduleWeek, User
from ..repositories import schedule as schedule_repo
from ..schemas import ScheduleWeekRead

router = APIRouter(prefix="/schedule", tags=["schedule"])


@router.get("/current", response_model=ScheduleWeekRead | None)
def get_current_week(
    on_date: date | None = None, user: User = Depends(current_user)
) -> ScheduleWeek | None:
    return schedule_repo.resolve_week(user.user_id, on_date or date.today())


@router.get("", response_model=list[ScheduleWeekRead])
def list_schedule(user: User = Depends(current_user)) -> list[ScheduleWeek]:
    return schedule_repo.list_weeks(user.user_id)
