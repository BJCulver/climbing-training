from datetime import date, timedelta

from app.repositories import benchmarks as benchmarks_repo
from app.repositories import plans as plans_repo
from app.repositories import schedule as schedule_repo
from scripts.seed_cycle_1 import CHECKPOINTS, SCHEDULE, TEMPLATES, seed


def _counts(user_id):
    return (
        len(plans_repo.list_templates(user_id)),
        sum(len(t.weeks) for t in plans_repo.list_templates(user_id)),
        len(plans_repo.list_cycles(user_id)),
        len(schedule_repo.list_weeks(user_id)),
        len(benchmarks_repo.list_checkpoints(user_id)),
    )


EXPECTED = (
    len(TEMPLATES),
    sum(len(weeks) for weeks in TEMPLATES.values()),
    1,
    len(SCHEDULE),
    len(CHECKPOINTS),
)


def test_seed_creates_expected_items(sample_user):
    seed(sample_user.user_id)
    assert _counts(sample_user.user_id) == EXPECTED


def test_seed_is_idempotent(sample_user):
    seed(sample_user.user_id)
    first_ids = {t.name: t.template_id for t in plans_repo.list_templates(sample_user.user_id)}
    seed(sample_user.user_id)

    assert _counts(sample_user.user_id) == EXPECTED
    second_ids = {t.name: t.template_id for t in plans_repo.list_templates(sample_user.user_id)}
    assert first_ids == second_ids  # updated in place, not re-created under new ids


def test_seeded_schedule_resolves_the_follow_through_test_start(sample_user):
    seed(sample_user.user_id)
    week = schedule_repo.resolve_week(sample_user.user_id, date(2026, 12, 28))
    assert week.label == "Aerobic Base - Wk1 (Cycle 1)"


def test_every_day_of_cycle_1_resolves_to_exactly_its_own_week(sample_user):
    seed(sample_user.user_id)
    for week_start, week_end, _template, _n, label, _notes in SCHEDULE:
        day = week_start
        while day <= week_end:
            resolved = schedule_repo.resolve_week(sample_user.user_id, day)
            assert resolved is not None and resolved.label == label, day
            day += timedelta(days=1)


def test_schedule_weeks_point_at_real_templates(sample_user):
    seed(sample_user.user_id)
    template_ids = {t.template_id for t in plans_repo.list_templates(sample_user.user_id)}
    for week in schedule_repo.list_weeks(sample_user.user_id):
        assert week.block_template_id in template_ids


def test_strength_prescription_holds_loads_constant(sample_user):
    seed(sample_user.user_id)
    strength = plans_repo.find_template_by_name(sample_user.user_id, "Strength")
    assert [w.week_number for w in strength.weeks] == [1, 2, 3, 4]
    assert "constant" in strength.weeks[0].prescription.progression_rule.lower()


def test_seeded_weeks_are_targets_not_days(sample_user):
    seed(sample_user.user_id)
    pe = plans_repo.find_template_by_name(sample_user.user_id, "Power Endurance")
    targets = {t.session_type.value: t for t in pe.weeks[0].prescription.targets}
    assert targets["power_endurance"].count == 2
    assert targets["power_endurance"].max_count == 3  # the overtraining cap gets flagged
    assert targets["prehab"].count == 2
