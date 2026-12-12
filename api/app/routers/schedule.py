import uuid
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from ..db import get_db
from ..models import ScheduleWeek
from ..schemas import ScheduleWeekRead
from ..services.schedule_lookup import resolve_schedule_week

router = APIRouter(prefix="/schedule", tags=["schedule"])


@router.get("/current", response_model=ScheduleWeekRead | None)
def get_current_week(
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
    on_date: date | None = None,
    db: DbSession = Depends(get_db),
) -> ScheduleWeek | None:
    return resolve_schedule_week(db, user_id, on_date or date.today())


@router.get("", response_model=list[ScheduleWeekRead])
def list_schedule(
    user_id: uuid.UUID,  # TODO(Phase 1): from the authenticated-user dependency
    db: DbSession = Depends(get_db),
) -> list[ScheduleWeek]:
    stmt = (
        select(ScheduleWeek)
        .where(ScheduleWeek.user_id == user_id)
        .order_by(ScheduleWeek.week_start_date)
    )
    return list(db.execute(stmt).scalars())
