"""
resolve_schedule_week replaces the Sheet's hardcoded-range VLOOKUP — a
real query over however many schedule_weeks rows exist, with no range
to remember to extend. These are the cases that hack got wrong, or
could easily have.
"""

from datetime import date

from app.services.schedule_lookup import resolve_schedule_week


def test_date_inside_week_resolves(db_session, sample_user, sample_schedule_week):
    result = resolve_schedule_week(db_session, sample_user.id, date(2027, 1, 6))
    assert result is not None
    assert result.id == sample_schedule_week.id


def test_exact_start_boundary_is_inclusive(db_session, sample_user, sample_schedule_week):
    result = resolve_schedule_week(db_session, sample_user.id, sample_schedule_week.week_start_date)
    assert result is not None
    assert result.id == sample_schedule_week.id


def test_exact_end_boundary_is_inclusive(db_session, sample_user, sample_schedule_week):
    result = resolve_schedule_week(db_session, sample_user.id, sample_schedule_week.week_end_date)
    assert result is not None
    assert result.id == sample_schedule_week.id


def test_date_before_any_week_returns_none(db_session, sample_user, sample_schedule_week):
    result = resolve_schedule_week(db_session, sample_user.id, date(2026, 1, 1))
    assert result is None


def test_date_after_all_weeks_returns_none(db_session, sample_user, sample_schedule_week):
    result = resolve_schedule_week(db_session, sample_user.id, date(2028, 1, 1))
    assert result is None


def test_another_users_week_is_not_returned(db_session, sample_schedule_week):
    """A date that matches someone else's schedule_weeks row shouldn't resolve for this user."""
    import uuid

    result = resolve_schedule_week(db_session, uuid.uuid4(), sample_schedule_week.week_start_date)
    assert result is None
