"""
The plan as the app shows it: what this week asks for, how you're doing
against it, and how past weeks went. Read-only — the plan itself comes
from block templates + the schedule (see scripts/seed_cycle_1.py).
"""

import uuid
from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..auth import current_user
from ..domain import Prescription, ScheduleWeek, Session, User
from ..repositories import plans as plans_repo
from ..repositories import schedule as schedule_repo
from ..repositories import sessions as sessions_repo
from ..schemas import ScheduleWeekRead
from ..services.adherence import WeekAdherence, compute_adherence

router = APIRouter(prefix="/plan", tags=["plan"])


def get_today(today: date | None = None) -> date:
    """The client's local date (`?today=`), falling back to the server's.

    Lambda runs in UTC, so without the client's date an evening request in
    the US could land in tomorrow — the wrong week on a Sunday night."""
    return today or date.today()


class WeekPlan(BaseModel):
    week: ScheduleWeekRead
    block_name: str
    prescription: Prescription
    adherence: WeekAdherence


def _prescription_for(
    user_id: uuid.UUID, week: ScheduleWeek, cache: dict
) -> tuple[str, Prescription]:
    if week.block_template_id not in cache:
        cache[week.block_template_id] = plans_repo.get_template(user_id, week.block_template_id)
    template = cache[week.block_template_id]
    if template is None:
        return "(missing template)", Prescription()
    match = next((w for w in template.weeks if w.week_number == week.week_number), None)
    return template.name, match.prescription if match else Prescription()


def _week_plan(
    user_id: uuid.UUID, week: ScheduleWeek, sessions: list[Session], today: date, cache: dict
) -> WeekPlan:
    block_name, prescription = _prescription_for(user_id, week, cache)
    return WeekPlan(
        week=ScheduleWeekRead.model_validate(week, from_attributes=True),
        block_name=block_name,
        prescription=prescription,
        adherence=compute_adherence(
            prescription.targets,
            sessions,
            week_start=week.week_start_date,
            week_end=week.week_end_date,
            today=today,
        ),
    )


@router.get("/week", response_model=WeekPlan | None)
def get_week(
    on_date: date | None = None,
    user: User = Depends(current_user),
    today: date = Depends(get_today),
) -> WeekPlan | None:
    """The week covering `on_date` (default: today), with progress against its targets."""
    week = schedule_repo.resolve_week(user.user_id, on_date or today)
    if week is None:
        return None
    sessions = sessions_repo.list_for_user(user.user_id)
    return _week_plan(user.user_id, week, sessions, today, {})


@router.get("/upcoming", response_model=WeekPlan | None)
def get_upcoming(
    user: User = Depends(current_user), today: date = Depends(get_today)
) -> WeekPlan | None:
    """The next week that hasn't started — what to show when today falls outside the plan."""
    upcoming = [w for w in schedule_repo.list_weeks(user.user_id) if w.week_start_date > today]
    if not upcoming:
        return None
    return _week_plan(user.user_id, upcoming[0], [], today, {})


@router.get("/history", response_model=list[WeekPlan])
def get_history(
    user: User = Depends(current_user), today: date = Depends(get_today)
) -> list[WeekPlan]:
    """Every week that has started, newest first — where the deviations show up over time."""
    weeks = [w for w in schedule_repo.list_weeks(user.user_id) if w.week_start_date <= today]
    sessions = sessions_repo.list_for_user(user.user_id)
    cache: dict = {}
    return [_week_plan(user.user_id, w, sessions, today, cache) for w in reversed(weeks)]
