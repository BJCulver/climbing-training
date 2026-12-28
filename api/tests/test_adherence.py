"""compute_adherence is pure — every deviation case tested without AWS or a clock."""

import uuid
from datetime import date

from app.domain import AiStatus, PlanTarget, Session, SessionTypeDef
from app.services.adherence import TargetStatus, WeekStatus, compute_adherence
from app.session_types import DEFAULT_SESSION_TYPES

MON, SUN = date(2027, 1, 4), date(2027, 1, 10)
USER = uuid.uuid4()

TARGETS = [
    PlanTarget(session_type="aerobic_arc", count=1),
    PlanTarget(session_type="prehab", count=2),
    PlanTarget(session_type="limit_boulder", count=1, max_count=2),
]


def s(day: int, primary: str | None, *extra: str, **kw) -> Session:
    return Session(
        user_id=USER, date=date(2027, 1, day), session_type=primary, extra_types=list(extra), **kw
    )


def run(sessions, today, targets=TARGETS, types=DEFAULT_SESSION_TYPES):
    return compute_adherence(
        targets, sessions, week_start=MON, week_end=SUN, today=today, types=types
    )


def by_type(result):
    return {t.session_type: t for t in result.targets}


def test_fresh_week_is_on_track():
    result = run([], today=MON)
    assert result.status is WeekStatus.on_track
    assert result.days_left == 7
    assert result.callouts == []


def test_everything_done_is_met():
    result = run(
        [
            s(4, "aerobic_arc", "prehab"),
            s(6, "limit_boulder", "prehab"),
        ],
        today=date(2027, 1, 7),
    )
    assert result.status is WeekStatus.met
    assert all(t.status is TargetStatus.met for t in result.targets)


def test_extra_types_count_toward_targets():
    """One gym session: limit boulder + fingerboard + prehab counts for all three."""
    result = run([s(5, "limit_boulder", "prehab")], today=MON)
    assert by_type(result)["prehab"].done == 1
    assert by_type(result)["limit_boulder"].done == 1


def test_behind_when_remaining_sessions_dont_fit_days_left():
    # Saturday, nothing done: 2 prehab still possible in 2 days, ARC+boulder too — on track...
    assert run([], today=date(2027, 1, 9)).status is WeekStatus.on_track
    # ...Sunday: 2 prehab needed, 1 day left -> at risk.
    result = run([], today=SUN)
    assert result.status is WeekStatus.behind
    assert by_type(result)["prehab"].status is TargetStatus.at_risk
    assert "2 more prehab needed, only 1 day left" in result.callouts


def test_completed_week_reports_misses():
    result = run([s(4, "aerobic_arc")], today=date(2027, 1, 11))
    assert result.complete and result.days_left == 0
    assert result.status is WeekStatus.missed
    assert "Missed prehab: 0/2" in result.callouts
    assert "Missed limit boulder: 0/1" in result.callouts


def test_exceeding_a_cap_is_flagged_even_if_target_met():
    result = run([s(d, "limit_boulder") for d in (4, 5, 6)], today=date(2027, 1, 7))
    assert by_type(result)["limit_boulder"].status is TargetStatus.over
    assert result.status is WeekStatus.over
    assert "3 limit boulder sessions — cap is 2" in result.callouts


def test_over_outranks_missed_for_the_week_status():
    result = run([s(d, "limit_boulder") for d in (4, 5, 6)], today=date(2027, 1, 11))
    assert result.status is WeekStatus.over


def test_unplanned_types_are_called_out_but_rest_and_other_are_not():
    result = run(
        [s(4, "power_endurance"), s(5, "rest"), s(6, "other")],
        today=MON,
    )
    assert result.unplanned == {"power_endurance": 1}
    assert "1 unplanned power endurance session" in result.callouts


def test_drafts_do_not_count_until_confirmed():
    sessions = [
        s(4, "aerobic_arc", ai_status=AiStatus.ready_for_review),
        s(5, "aerobic_arc", ai_status=AiStatus.transcribing),
        s(6, "aerobic_arc", ai_status=AiStatus.extraction_failed),
    ]
    assert by_type(run(sessions, today=MON))["aerobic_arc"].done == 0
    confirmed = [s(4, "aerobic_arc", ai_status=AiStatus.confirmed)]
    assert by_type(run(confirmed, today=MON))["aerobic_arc"].done == 1


def test_sessions_outside_the_week_are_ignored():
    sessions = [
        Session(user_id=USER, date=date(2027, 1, 3), session_type="aerobic_arc"),
        Session(user_id=USER, date=date(2027, 1, 11), session_type="aerobic_arc"),
    ]
    assert by_type(run(sessions, today=MON))["aerobic_arc"].done == 0


def test_optional_target_with_zero_count_is_met_by_default():
    targets = [PlanTarget(session_type="fingerboard", count=0, max_count=1)]
    result = run([], today=date(2027, 1, 11), targets=targets)
    assert result.status is WeekStatus.met


def test_future_week_has_all_days_left():
    assert run([], today=date(2026, 12, 1)).days_left == 7


def test_irregular_length_week():
    """Schedule weeks aren't always 7 days (e.g. the 9-day trip week)."""
    result = compute_adherence(
        TARGETS,
        [],
        week_start=date(2026, 12, 19),
        week_end=date(2026, 12, 27),
        today=date(2026, 12, 19),
        types=DEFAULT_SESSION_TYPES,
    )
    assert result.days_left == 9


def test_default_labels_read_as_they_always_have():
    labels = {
        t.key: run([], today=MON, targets=[PlanTarget(session_type=t.key, count=1)])
        .targets[0]
        .label
        for t in DEFAULT_SESSION_TYPES
    }
    assert labels == {
        "aerobic_arc": "ARC",
        "rope_day": "rope day",
        "limit_boulder": "limit boulder",
        "strength_board": "board/strength",
        "power_endurance": "power endurance",
        "fingerboard": "fingerboard",
        "prehab": "prehab",
        "rest": "rest",
        "other": "other",
    }


def test_custom_types_use_their_label_and_tracked_flag():
    types = [
        SessionTypeDef(key="campus", label="Campus board", abbr="CB"),
        SessionTypeDef(key="yoga", label="Yoga", abbr="YG", tracked=False),
    ]
    result = run([s(4, "campus", "yoga")], today=MON, targets=[], types=types)
    assert result.unplanned == {"campus": 1}
    assert result.callouts == ["1 unplanned campus board session"]
