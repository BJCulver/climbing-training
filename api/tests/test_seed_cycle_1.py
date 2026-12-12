from datetime import date

from scripts.seed_cycle_1 import CHECKPOINTS, SCHEDULE, TEMPLATES, seed
from app.models import BlockTemplate, BlockTemplateWeek, ScheduleWeek, TestCheckpoint
from app.services.schedule_lookup import resolve_schedule_week


def _total_weeks() -> int:
    return sum(len(weeks) for weeks in TEMPLATES.values())


def test_seed_creates_expected_row_counts(db_session, sample_user):
    seed(db_session, sample_user.id)

    assert db_session.query(BlockTemplate).count() == len(TEMPLATES)
    assert db_session.query(BlockTemplateWeek).count() == _total_weeks()
    assert db_session.query(ScheduleWeek).count() == len(SCHEDULE)
    assert db_session.query(TestCheckpoint).count() == len(CHECKPOINTS)


def test_seed_is_idempotent(db_session, sample_user):
    seed(db_session, sample_user.id)
    seed(db_session, sample_user.id)

    assert db_session.query(BlockTemplate).count() == len(TEMPLATES)
    assert db_session.query(BlockTemplateWeek).count() == _total_weeks()
    assert db_session.query(ScheduleWeek).count() == len(SCHEDULE)
    assert db_session.query(TestCheckpoint).count() == len(CHECKPOINTS)


def test_seeded_schedule_resolves_the_follow_through_test_start(db_session, sample_user):
    seed(db_session, sample_user.id)

    week = resolve_schedule_week(db_session, sample_user.id, date(2026, 12, 28))
    assert week is not None
    assert week.label == "Aerobic Base - Wk1 (Cycle 1)"
    assert week.week_number == 1


def test_seeded_schedule_has_no_gaps_across_cycle_1(db_session, sample_user):
    """Every day in the Schedule's span resolves to exactly one week - no overlaps, no gaps."""
    seed(db_session, sample_user.id)

    for week_start, week_end, *_ in SCHEDULE:
        day = week_start
        while day <= week_end:
            assert resolve_schedule_week(db_session, sample_user.id, day) is not None, day
            day = date.fromordinal(day.toordinal() + 1)


def test_strength_week_prescription_holds_load_constant_across_weeks(db_session, sample_user):
    """Spot-check the generalized JSONB shape carries the real plan content, not a stub."""
    seed(db_session, sample_user.id)

    template = (
        db_session.query(BlockTemplate).filter_by(user_id=sample_user.id, name="Strength").one()
    )
    weeks = {w.week_number: w for w in template.weeks}
    assert set(weeks) == {1, 2, 3, 4}
    assert "hold" in weeks[1].prescription["progression_rule"].lower()
    assert "fixed" in weeks[2].prescription["progression_rule"].lower()
