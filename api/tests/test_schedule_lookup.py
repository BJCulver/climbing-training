"""
resolve_week is the one non-obvious DynamoDB query in the app: "latest
week starting on/before d", then an end-date check in code. These are
the cases that query shape could get wrong.
"""

import uuid
from datetime import date

from app.domain import ScheduleWeek
from app.repositories import schedule as schedule_repo


def test_date_inside_week_resolves(sample_user, sample_schedule_week):
    week = schedule_repo.resolve_week(sample_user.user_id, date(2027, 1, 6))
    assert week == sample_schedule_week


def test_exact_start_boundary_is_inclusive(sample_user, sample_schedule_week):
    week = schedule_repo.resolve_week(sample_user.user_id, sample_schedule_week.week_start_date)
    assert week == sample_schedule_week


def test_exact_end_boundary_is_inclusive(sample_user, sample_schedule_week):
    week = schedule_repo.resolve_week(sample_user.user_id, sample_schedule_week.week_end_date)
    assert week == sample_schedule_week


def test_date_before_any_week_returns_none(sample_user, sample_schedule_week):
    assert schedule_repo.resolve_week(sample_user.user_id, date(2026, 1, 1)) is None


def test_date_after_last_week_returns_none(sample_user, sample_schedule_week):
    """The candidate week exists but ended already — the code-side end check must reject it."""
    assert schedule_repo.resolve_week(sample_user.user_id, date(2028, 1, 1)) is None


def test_date_in_gap_between_weeks_returns_none(sample_user, sample_schedule_week):
    later = sample_schedule_week.model_copy(
        update={
            "week_start_date": date(2027, 1, 18),
            "week_end_date": date(2027, 1, 24),
            "label": "later",
        }
    )
    schedule_repo.put_week(later)

    assert schedule_repo.resolve_week(sample_user.user_id, date(2027, 1, 14)) is None
    assert schedule_repo.resolve_week(sample_user.user_id, date(2027, 1, 20)).label == "later"


def test_another_users_week_is_not_returned(sample_schedule_week):
    assert schedule_repo.resolve_week(uuid.uuid4(), sample_schedule_week.week_start_date) is None


def test_list_weeks_is_chronological(sample_user, sample_schedule_week):
    earlier = ScheduleWeek(
        **{
            **sample_schedule_week.model_dump(),
            "week_start_date": date(2026, 12, 28),
            "week_end_date": date(2027, 1, 3),
            "label": "earlier",
        }
    )
    schedule_repo.put_week(earlier)

    labels = [w.label for w in schedule_repo.list_weeks(sample_user.user_id)]
    assert labels == ["earlier", "Aerobic Base - Wk1"]
