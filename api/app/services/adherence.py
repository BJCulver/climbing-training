"""
Plan adherence: how a week's logged sessions compare to its targets.

Pure — no AWS, no clock (callers pass `today`) — so every deviation case
is unit-tested directly. Targets are counts per week, deliberately with
no day-of-week assignment; "behind" is judged by whether the remaining
sessions still fit in the days left, not by any fixed schedule.
"""

import enum
from collections import Counter
from collections.abc import Sequence
from datetime import date

from pydantic import BaseModel

from ..domain import PlanTarget, Session, SessionTypeDef


def _in_sentence(label: str) -> str:
    """How a type reads mid-sentence: "Rope day" -> "rope day",
    "Board / strength" -> "board/strength", but "ARC" stays."""
    label = label.replace(" / ", "/")
    return label if label.isupper() else label.lower()


class TargetStatus(str, enum.Enum):
    met = "met"
    on_track = "on_track"
    at_risk = "at_risk"
    missed = "missed"
    over = "over"


class WeekStatus(str, enum.Enum):
    met = "met"
    on_track = "on_track"
    behind = "behind"
    missed = "missed"
    over = "over"


class TargetProgress(BaseModel):
    session_type: str
    label: str
    target: int
    max_count: int | None
    done: int
    status: TargetStatus
    description: str


class WeekAdherence(BaseModel):
    week_start_date: date
    week_end_date: date
    days_left: int
    complete: bool
    status: WeekStatus
    targets: list[TargetProgress]
    unplanned: dict[str, int]
    callouts: list[str]


def _days_left(start: date, end: date, today: date) -> int:
    """Training days still available, counting today (you can still train today)."""
    if today > end:
        return 0
    return (end - max(start, today)).days + 1


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def _target_status(target: PlanTarget, done: int, days_left: int, complete: bool) -> TargetStatus:
    if target.max_count is not None and done > target.max_count:
        return TargetStatus.over
    if done >= target.count:
        return TargetStatus.met
    if complete:
        return TargetStatus.missed
    if target.count - done > days_left:
        return TargetStatus.at_risk
    return TargetStatus.on_track


def compute_adherence(
    targets: list[PlanTarget],
    sessions: list[Session],
    *,
    week_start: date,
    week_end: date,
    today: date,
    types: Sequence[SessionTypeDef],
) -> WeekAdherence:
    """`types` are the user's session types: labels for callouts, and which
    ones are untracked (never flagged as unplanned)."""
    by_key = {t.key: t for t in types}

    def label_of(key: str) -> str:
        return _in_sentence(by_key[key].label) if key in by_key else key

    counts: Counter[str] = Counter()
    for session in sessions:
        if week_start <= session.date <= week_end and not session.is_draft:
            counts.update(session.all_types)

    days_left = _days_left(week_start, week_end, today)
    complete = today > week_end

    progress: list[TargetProgress] = []
    callouts: list[str] = []
    for target in targets:
        done = counts.get(target.session_type, 0)
        status = _target_status(target, done, days_left, complete)
        label = label_of(target.session_type)
        progress.append(
            TargetProgress(
                session_type=target.session_type,
                label=label,
                target=target.count,
                max_count=target.max_count,
                done=done,
                status=status,
                description=target.description,
            )
        )
        if status is TargetStatus.over:
            callouts.append(f"{_plural(done, label + ' session')} — cap is {target.max_count}")
        elif status is TargetStatus.missed:
            callouts.append(f"Missed {label}: {done}/{target.count}")
        elif status is TargetStatus.at_risk:
            callouts.append(
                f"{target.count - done} more {label} needed, "
                f"only {_plural(days_left, 'day')} left"
            )

    planned = {t.session_type for t in targets}
    untracked = {t.key for t in types if not t.tracked}
    unplanned = {t: n for t, n in counts.items() if t not in planned and t not in untracked}
    for session_type, n in sorted(unplanned.items()):
        callouts.append(f"{_plural(n, 'unplanned ' + label_of(session_type) + ' session')}")

    statuses = {p.status for p in progress}
    if TargetStatus.over in statuses:
        week_status = WeekStatus.over
    elif TargetStatus.missed in statuses:
        week_status = WeekStatus.missed
    elif TargetStatus.at_risk in statuses:
        week_status = WeekStatus.behind
    elif statuses <= {TargetStatus.met}:
        week_status = WeekStatus.met
    else:
        week_status = WeekStatus.on_track

    return WeekAdherence(
        week_start_date=week_start,
        week_end_date=week_end,
        days_left=days_left,
        complete=complete,
        status=week_status,
        targets=progress,
        unplanned=unplanned,
        callouts=callouts,
    )
