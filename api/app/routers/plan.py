"""
The plan as the app shows it: what this week asks for, how you're doing
against it, and how past weeks went. Targets can be edited here; the rest of the plan
comes from block templates + the schedule (see scripts/seed_cycle_1.py).
"""

import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator

from ..auth import current_user
from ..domain import PlanTarget, Prescription, ScheduleWeek, Session, User
from ..dynamo import ConflictError
from ..repositories import plans as plans_repo
from ..repositories import schedule as schedule_repo
from ..repositories import sessions as sessions_repo
from ..schemas import ScheduleWeekRead
from ..session_types import require_known, types_for
from ..services.adherence import WeekAdherence, compute_adherence

router = APIRouter(prefix="/plan", tags=["plan"])

EDIT_ATTEMPTS = 5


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
    user: User, week: ScheduleWeek, sessions: list[Session], today: date, cache: dict
) -> WeekPlan:
    block_name, prescription = _prescription_for(user.user_id, week, cache)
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
            types=types_for(user),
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
    return _week_plan(user, week, sessions, today, {})


@router.get("/upcoming", response_model=WeekPlan | None)
def get_upcoming(
    user: User = Depends(current_user), today: date = Depends(get_today)
) -> WeekPlan | None:
    """The next week that hasn't started — what to show when today falls outside the plan."""
    upcoming = [w for w in schedule_repo.list_weeks(user.user_id) if w.week_start_date > today]
    if not upcoming:
        return None
    return _week_plan(user, upcoming[0], [], today, {})


@router.get("/history", response_model=list[WeekPlan])
def get_history(
    user: User = Depends(current_user), today: date = Depends(get_today)
) -> list[WeekPlan]:
    """Every week that has started, newest first — where the deviations show up over time."""
    weeks = [w for w in schedule_repo.list_weeks(user.user_id) if w.week_start_date <= today]
    sessions = sessions_repo.list_for_user(user.user_id)
    cache: dict = {}
    return [_week_plan(user, w, sessions, today, cache) for w in reversed(weeks)]


@router.get("/weeks", response_model=list[WeekPlan])
def get_all_weeks(
    user: User = Depends(current_user), today: date = Depends(get_today)
) -> list[WeekPlan]:
    """The whole schedule, chronologically, each week with its targets and (for weeks
    that have started) adherence — what the Plan grid renders."""
    weeks = schedule_repo.list_weeks(user.user_id)
    sessions = sessions_repo.list_for_user(user.user_id)
    cache: dict = {}
    return [_week_plan(user, w, sessions, today, cache) for w in weeks]


class TargetUpdate(BaseModel):
    count: int = Field(ge=0)
    max_count: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _cap_not_below_target(self) -> "TargetUpdate":
        if self.max_count is not None and self.max_count < self.count:
            raise ValueError("max_count can't be below count")
        return self


@router.put(
    "/templates/{template_id}/weeks/{week_number}/targets/{session_type}",
    response_model=Prescription,
)
def update_target(
    template_id: uuid.UUID,
    week_number: int,
    session_type: str,
    body: TargetUpdate,
    user: User = Depends(current_user),
) -> Prescription:
    """
    Set one target on a template week. Template weeks can be shared by several
    calendar weeks (both deloads use "Deload" week 1), so this changes all of
    them — the grid says so. count 0 with no cap removes the target.
    """
    require_known(user, [session_type])
    # Each edit rewrites the whole template, so if another edit lands in
    # between, start again from what it saved.
    for _ in range(EDIT_ATTEMPTS):
        template = plans_repo.get_template(user.user_id, template_id)
        week = (
            next((w for w in template.weeks if w.week_number == week_number), None)
            if template
            else None
        )
        if week is None:
            raise HTTPException(status_code=404, detail="Template week not found")

        targets = week.prescription.targets
        existing = next((t for t in targets if t.session_type == session_type), None)
        others = [t for t in targets if t.session_type != session_type]
        if body.count == 0 and body.max_count is None:
            week.prescription.targets = others
        else:
            week.prescription.targets = [
                *others,
                PlanTarget(
                    session_type=session_type,
                    count=body.count,
                    max_count=body.max_count,
                    description=existing.description if existing else "",
                ),
            ]
        try:
            plans_repo.replace_template(template)
        except ConflictError:
            continue
        return week.prescription
    raise HTTPException(status_code=409, detail="The plan is being changed elsewhere. Try again.")
