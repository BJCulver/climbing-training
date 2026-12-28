"""
Fills a demo account with four months of made-up training, so every screen has
something to show. Reuses Cycle 1's block templates, shifted to end today.

It only ever writes to the account whose email is DEMO_EMAIL, and refuses if
that account already has sessions. It leaves the account read-only, because its
login is public (see README.md).

    python -m scripts.seed_demo <cognito sub of the demo account>
"""

import random
import sys
import uuid
from datetime import date, timedelta

from app.domain import (
    AiStatus,
    BlockTemplate,
    CheckpointStatus,
    Cycle,
    ScheduleWeek,
    Session,
    SessionTypeDef,
    TemplateWeek,
    TestCheckpoint,
    TestResult,
    User,
    WorkoutEntry,
)
from app.repositories import benchmarks, plans, schedule, sessions, users, workouts
from app.session_types import DEFAULT_SESSION_TYPES
from scripts.seed_cycle_1 import TEMPLATES, _prescription

DEMO_EMAIL = "guest@example.com"

FALL = (
    [("Aerobic Base", n) for n in (1, 2, 3, 4)]
    + [("Deload", 1)]
    + [("Strength", n) for n in (1, 2, 3, 4)]
    + [("Deload", 1)]
    + [("Power Endurance", n) for n in (1, 2, 3, 4)]
    + [("Taper/Road", 1), ("Trip/Rest", 1)]
)
WINTER = FALL[:10]

SICK_WEEK = 6  # in the first Strength block
# Worst pain by week: a finger tweak in Strength that settles over the deload.
PAIN = {7: 3, 8: 5, 9: 3, 10: 2, 11: 1}

# type: (minutes, effort) ranges, then notes to pick from
FLAVOR: dict[str, tuple[tuple[int, int], tuple[int, int], list[str]]] = {
    "aerobic_arc": (
        (25, 45),
        (3, 5),
        [
            "Traversed until I forgot my own name. Barely pumped.",
            "Autobelay laps next to a birthday party. Mental training counts.",
            "Forearms fine, podcast terrible.",
            "Kept the pump at 2/10. Shook out on every jug like a pro.",
        ],
    ),
    "rope_day": (
        (75, 130),
        (5, 8),
        [
            "Flashed the purple 11b, then fell off the warm-up.",
            "Took three practice whips. Belayer says I scream less now.",
            "One-hung the green 12a. Beta was wrong the whole time.",
            "Easy mileage. Practiced not strangling the holds.",
        ],
    ),
    "limit_boulder": (
        (45, 80),
        (7, 9),
        [
            "V6 project: stuck the crux twice, fell off the top jug both times.",
            "Everything felt greasy. Blamed humidity, then the shoes, then the setter.",
            "Sent the slab V5 nobody else wanted.",
            "Three real attempts, forty minutes of brushing.",
        ],
    ),
    "strength_board": (
        (40, 60),
        (7, 9),
        [
            "Board at 45 degrees. Feet cut on everything, on purpose this time.",
            "Heavy pulls, long rests, questionable playlist.",
            "Matched last week's loads and they felt lighter.",
        ],
    ),
    "power_endurance": (
        (50, 75),
        (8, 10),
        [
            "4x4s. Saw through time on the last set.",
            "Linked circuits at 1:1. Could not open the car door after.",
            "Hung on for set 3, set 4 was performance art.",
        ],
    ),
    "fingerboard": (
        (15, 35),
        (6, 8),
        [
            "Max hangs felt snappy.",
            "Stared at the timer like it owed me money.",
            "Crisp half crimp, stopped before it got silly.",
        ],
    ),
    "prehab": (
        (15, 20),
        (2, 3),
        [
            "Wrist circuit and band work in front of the TV.",
            "Rice bucket. Found a Lego in it.",
            "Shoulders and wrists. Boring, did it anyway.",
        ],
    ),
    "yoga": (
        (30, 60),
        (2, 4),
        ["Hips remain theoretical.", "Fell asleep in savasana. Counted it as recovery."],
    ),
}

# Start of Base, end of Base, end of Strength, end of PE
BENCHMARKS: dict[str, tuple[str, list[str]]] = {
    "Half Crimp 20mm 10s Max Hang": ("lb added", ["35", "37.5", "47.5", "50"]),
    "3FD 20mm 10s Max Hang": ("lb added", ["25", "25", "35", "37.5"]),
    "7-3 Bodyweight 20mm Repeaters": ("reps", ["21", "25", "28", "36"]),
    "3 Rep Max Weighted Pull-up": ("lb added", ["45", "45", "60", "60"]),
    "3 Rep Max Deadlift": ("lb", ["225", "225", "255", "250"]),
    "Side Split Width": ("in", ["52", "53", "53.5", "55"]),
    "Bodyweight": ("lb", ["158", "157", "160", "156"]),
    "Wrist pain (worst in last week)": ("0-10", ["2", "1", "3", "1"]),
}


def _entries(kind: str, week: int, minutes: int) -> list[tuple[str, dict]]:
    gain = 2.5 * (week // 4)
    if kind == "fingerboard":
        hang = {"added_weight_lb": 30 + gain, "hang_duration_sec": 10, "sets": 5}
        return [("Max Hang - Half Crimp 20mm", hang)]
    if kind == "strength_board":
        return [
            ("Weighted Pull-up", {"added_weight_lb": 35 + 2 * gain, "reps": 3, "sets": 4}),
            ("Deadlift", {"weight_lb": 205 + 4 * gain, "reps": 3, "sets": 3}),
        ]
    if kind == "limit_boulder":
        grade = "V5" if week < 6 else "V6"
        return [("Limit Boulder", {"top_grade": grade, "attempts": 6 + week % 7})]
    if kind == "aerobic_arc":
        return [("ARC", {"duration_min": minutes})]
    return []


def seed(user: User, today: date) -> dict[str, int]:
    if user.email != DEMO_EMAIL:
        raise ValueError(f"Refusing: only {DEMO_EMAIL} can be filled with demo data")
    if sessions.list_for_user(user.user_id):
        raise ValueError("Refusing: this account already has sessions")

    rng = random.Random(7)
    uid = user.user_id
    user.session_types = [
        *(t.model_copy() for t in DEFAULT_SESSION_TYPES),
        SessionTypeDef(key="yoga", label="Yoga", abbr="YG"),
    ]
    user.read_only = True
    users.put(user)

    templates = {
        name: plans.put_template(
            BlockTemplate(
                user_id=uid,
                name=name,
                weeks=[
                    TemplateWeek(week_number=w["week_number"], prescription=_prescription(w))
                    for w in weeks
                ],
            )
        )
        for name, weeks in TEMPLATES.items()
    }

    this_monday = today - timedelta(days=today.weekday())
    first = this_monday - timedelta(weeks=len(FALL))
    logged = 0

    def log(day: date, kind: str, week: int, extra: list[str] | None = None) -> None:
        nonlocal logged
        minutes, effort, notes = FLAVOR[kind]
        worst = PAIN.get(week, 0)
        length = 5 * round(rng.randint(*minutes) / 5)
        session = sessions.put(
            Session(
                user_id=uid,
                date=day,
                schedule_week_start=day - timedelta(days=day.weekday()),
                session_type=kind,
                extra_types=extra or [],
                duration_min=length,
                effort=rng.randint(*effort),
                pain=max(0, worst - rng.randint(0, 1)) if worst else rng.choice([0, 0, 0, 1]),
                notes=rng.choice(notes)
                + (" Left ring finger grumpy." if worst >= 3 and kind != "prehab" else ""),
            )
        )
        logged += 1
        for exercise, metrics in _entries(kind, week, length):
            workouts.put(
                WorkoutEntry(
                    user_id=uid,
                    session_id=session.session_id,
                    date=day,
                    exercise=exercise,
                    metrics=metrics,
                    rpe=session.effort,
                )
            )

    cycles = []
    for label, blocks, start in (
        ("Fall cycle (demo)", FALL, first),
        ("Winter cycle (demo)", WINTER, this_monday),
    ):
        cycle = plans.put_cycle(
            Cycle(
                user_id=uid,
                label=label,
                start_date=start,
                end_date=start + timedelta(weeks=len(blocks), days=-1),
            )
        )
        cycles.append(cycle)
        for i, (block, number) in enumerate(blocks):
            monday = start + timedelta(weeks=i)
            schedule.put_week(
                ScheduleWeek(
                    user_id=uid,
                    week_start_date=monday,
                    week_end_date=monday + timedelta(days=6),
                    cycle_id=cycle.cycle_id,
                    block_template_id=templates[block].template_id,
                    week_number=number,
                    label=f"{block} - Wk{number}",
                    notes="Sick all week. Ate soup."
                    if cycle is cycles[0] and i == SICK_WEEK
                    else None,
                )
            )

    for i, (block, number) in enumerate(FALL):
        monday = first + timedelta(weeks=i)
        if i == SICK_WEEK:
            log(monday, "prehab", i)
            continue
        if block == "Trip/Rest":
            for offset in (1, 2, 4):
                log(monday + timedelta(days=offset), "rope_day", i)
            continue
        week = next(w for w in TEMPLATES[block] if w["week_number"] == number)
        planned = [t["session_type"] for t in week["targets"] for _ in range(t["count"])]
        planned = [kind for kind in planned if rng.random() > 0.1]
        if block == "Deload" and i == 4:
            planned += ["limit_boulder", "limit_boulder"]  # couldn't help it: over the cap
        if i % 3 == 0:
            planned.append("yoga")  # unplanned
        extras = ["prehab"] if "prehab" in planned and "limit_boulder" in planned else []
        if extras:
            planned.remove("prehab")
        days = sorted(rng.sample(range(7), min(6, len(planned))))
        rng.shuffle(planned)
        for n, kind in enumerate(planned):
            also = extras if kind == "limit_boulder" else []
            extras = [] if also else extras
            log(monday + timedelta(days=days[n % len(days)]), kind, i, also)

    log(today, "aerobic_arc", len(FALL))

    for text, fields in (
        (
            "Did about an hour on the board, mostly falling off the same yellow V6. "
            "Effort 8. Then 4 sets of 3 pull-ups with 45 pounds. Finger fine.",
            {
                "session_type": "limit_boulder",
                "duration_min": 60,
                "effort": 8,
                "pain": 0,
                "notes": "Mostly falling off the same yellow V6.",
                "ai_status": AiStatus.ready_for_review,
            },
        ),
        (
            "uh hang on is this recording... okay never mind",
            {"ai_status": AiStatus.extraction_failed},
        ),
    ):
        draft = sessions.put(
            Session(
                user_id=uid,
                date=today,
                schedule_week_start=this_monday,
                raw_input_text=text,
                ai_processed=True,
                **fields,
            )
        )
        if draft.ai_status == AiStatus.ready_for_review:
            workouts.put(
                WorkoutEntry(
                    user_id=uid,
                    session_id=draft.session_id,
                    date=today,
                    exercise="Weighted Pull-up",
                    metrics={"added_weight_lb": 45, "reps": 3, "sets": 4},
                )
            )

    marks = [
        (cycles[0], 0, "Baseline"),
        (cycles[0], 4, "End Base / Start Strength"),
        (cycles[0], 9, "End Strength / Start PE"),
        (cycles[0], 13, "End PE / Pre-Taper"),
        (cycles[1], len(FALL) + 4, "End Base / Start Strength (winter)"),
        (cycles[1], len(FALL) + 9, "End Strength (winter)"),
    ]
    for n, (cycle, week, label) in enumerate(marks):
        day = first + timedelta(weeks=week, days=0 if n == 0 else 6)
        done = day <= today
        checkpoint = benchmarks.put_checkpoint(
            TestCheckpoint(
                user_id=uid,
                cycle_id=cycle.cycle_id,
                planned_date=day,
                checkpoint_label=label,
                status=CheckpointStatus.done if done else CheckpointStatus.planned,
            )
        )
        if done:
            for name, (unit, values) in BENCHMARKS.items():
                benchmarks.put_result(
                    TestResult(
                        user_id=uid,
                        checkpoint_id=checkpoint.checkpoint_id,
                        test_name=name,
                        result=values[n],
                        unit=unit,
                        recorded_date=day,
                    )
                )
    return {"sessions": logged, "drafts": 2, "weeks": len(FALL) + len(WINTER)}


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m scripts.seed_demo <cognito sub>")
    sub = str(uuid.UUID(sys.argv[1]))
    user = users.get_by_cognito_sub(sub) or User(email=DEMO_EMAIL, cognito_sub=sub)
    print(seed(user, date.today()))


if __name__ == "__main__":
    main()
