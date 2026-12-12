"""
Resolve which ScheduleWeek a given date falls into.

This is the direct replacement for the Google Sheet's hardcoded-range
VLOOKUP (see docs/decisions and the spreadsheet handoff notes) — a real
date-range query instead of a formula bounded to a fixed row range that
had to be manually extended. No hardcoded range here: this just works
for however many schedule_weeks rows exist, forever.
"""

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from ..models import ScheduleWeek


def resolve_schedule_week(db: DbSession, user_id: uuid.UUID, on_date: date) -> ScheduleWeek | None:
    """
    Returns the ScheduleWeek covering `on_date` for this user, or None
    if no schedule_weeks row covers it (e.g. logging a session before
    any cycle was planned, or past the end of the last planned week).
    """
    stmt = select(ScheduleWeek).where(
        ScheduleWeek.user_id == user_id,
        ScheduleWeek.week_start_date <= on_date,
        ScheduleWeek.week_end_date >= on_date,
    )
    return db.execute(stmt).scalar_one_or_none()
