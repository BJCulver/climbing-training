"""
Seeds Cycle 1 (Dec 2026 - Apr 2027) — ported from the Google Sheet
built during planning (docs/planning/climbing-coaching-conversation.md;
docs/data-model.md documents the mapping in detail).

This is Phase 2 of the plan ("port the plan data") as code: the Block
Templates library, the Schedule mapping calendar weeks to those
templates, and the Test Schedule checkpoints. Idempotent — matched by
name/label, so re-running updates rather than duplicates.

Run once the tables + a user exist:
    python -m scripts.seed_cycle_1 <user_id>
"""

import sys
import uuid
from datetime import date

from app.domain import (
    BlockTemplate,
    Cycle,
    PlanTarget,
    Prescription,
    ScheduleWeek,
    TemplateWeek,
    TestCheckpoint,
)
from app.repositories import benchmarks as benchmarks_repo
from app.repositories import plans as plans_repo
from app.repositories import schedule as schedule_repo

# --- Block Templates -------------------------------------------------
# Each week is a set of targets — "this many sessions of this type, any
# day that week" — rather than day-by-day slots. max_count marks caps
# worth flagging (PE overtraining, anything in a deload, the wrist).
#
# T(type, count, max_count, description)


def T(session_type: str, count: int, max_count: int | None = None, description: str = "") -> dict:
    return {
        "session_type": session_type,
        "count": count,
        "max_count": max_count,
        "description": description,
    }


PREHAB = T("prehab", 2, description="15-20 min wrist + shoulder circuit")

BASE_PROGRESSION = (
    "Within-block: ARC duration up ~5 min/week. Between cycles: if this felt easy "
    "throughout, start the next Base block at the higher end."
)
STRENGTH_PROGRESSION = (
    "Between-cycle only: hangboard load/edge and weighted pull-up/deadlift/bench "
    "weight stay CONSTANT all 4 weeks — set from the latest test results, raised only "
    "at the start of the next Strength block."
)
PE_PROGRESSION = (
    "Within-block: work:rest 1:2 (Wk1-2) to 1:1 (Wk3-4), harder problems / shorter "
    "rests as tolerated. 48-72h between PE sessions."
)


def _base_week(n: int, arc_minutes: str, rope: str, notes: str = "") -> dict:
    return {
        "week_number": n,
        "targets": [
            T(
                "aerobic_arc",
                1,
                description=f"{arc_minutes} min continuous, mild pump only (1-2/10)",
            ),
            T("rope_day", 1, description=rope),
            T(
                "limit_boulder",
                1,
                2,
                "Capped 45 min or fixed attempts; grade floats to today's limit",
            ),
            T("fingerboard", 1, 1, "Short, 10-15 min @ ~80-85%, only if no pain"),
            PREHAB,
        ],
        "progression_rule": BASE_PROGRESSION,
        "notes": notes,
    }


def _strength_week(n: int, notes: str = "") -> dict:
    return {
        "week_number": n,
        "targets": [
            T(
                "limit_boulder",
                1,
                description="Low volume, full 3-5 min rests; board-style moves, cutting feet",
            ),
            T(
                "strength_board",
                1,
                description="45deg home wall: board power + cut-loose drills, capped 45 min",
            ),
            T("rope_day", 1, description="Maintain comfort, moderate mileage"),
            T(
                "fingerboard",
                2,
                2,
                "Max hangs ~5x7-10s near-max (>=3 min rest) + one lighter repeaters day",
            ),
            T(
                "aerobic_arc",
                1,
                description="15-20 min ARC/footboard circuit to hold the aerobic base",
            ),
            PREHAB,
        ],
        "progression_rule": STRENGTH_PROGRESSION,
        "notes": notes,
    }


def _pe_week(n: int, pe1: str, pe2: str, notes: str = "") -> dict:
    return {
        "week_number": n,
        "targets": [
            T("power_endurance", 2, 3, f"{pe1}. {pe2}"),
            T(
                "rope_day",
                1,
                description="Redpoint burns outside if weather allows, else indoor lead mileage",
            ),
            T("fingerboard", 1, 1, "Light — PE and heavy fingerboarding compete for recovery"),
            PREHAB,
        ],
        "progression_rule": PE_PROGRESSION,
        "notes": notes,
    }


TEMPLATES: dict[str, list[dict]] = {
    "Maintenance": [
        {
            "week_number": 1,
            "targets": [PREHAB],
            "notes": "Keep the current routine; let niggles calm before the next block. Cap any board session.",
        }
    ],
    "Trip/Rest": [
        {
            "week_number": 1,
            "targets": [T("prehab", 0, description="Light, if convenient")],
            "notes": "Recovery. Rest or casual climbing — don't chase volume.",
        }
    ],
    "Aerobic Base": [
        _base_week(
            1,
            "20-25",
            "Easy mileage, up-and-down on short routes, practice shaking out, 2-3 relaxed falls",
            "Wk1-4 double as the follow-through test on first use: log everything, incl. skips.",
        ),
        _base_week(2, "25-30", "Same as Wk1, plus flash 1-2 new routes for sequence reading"),
        _base_week(
            3,
            "30-40",
            "Slightly more mileage, keep gripping relaxed",
            "Follow-through check-in: how many of the last 2 weeks' sessions happened and got logged?",
        ),
        _base_week(4, "30-45", "Normal mileage", "End of block: retest benchmarks."),
    ],
    "Deload": [
        {
            "week_number": 1,
            "targets": [
                T("aerobic_arc", 1, 1, "15-20 min, easy"),
                T("rope_day", 1, 1, "Short and easy, no pushing"),
                T("limit_boulder", 0, 1, "Optional light touch only"),
                T("fingerboard", 0, 1, "Light or skip"),
                PREHAB,
            ],
            "progression_rule": "No progression — ~40-60% less total load than the block just finished.",
            "notes": "Retest benchmarks at the end of this week.",
        }
    ],
    "Strength": [
        _strength_week(1, "Set loads now from the latest test results."),
        _strength_week(2, "Same loads as Wk1 — do not increase."),
        _strength_week(3, "Check in on wrist/shoulder — highest finger/board load block."),
        _strength_week(4, "Log final test results this week to set next cycle's loads."),
    ],
    "Power Endurance": [
        _pe_week(
            1,
            "PE #1: 4x4s or linked circuits at 1:2 work:rest",
            "PE #2: steep-route laps, longer rests",
        ),
        _pe_week(
            2, "PE #1: same 1:2 ratio, slightly harder problems", "PE #2: shorten rests slightly"
        ),
        _pe_week(
            3,
            "PE #1: shift toward 1:1 if tolerating well",
            "PE #2: closer to redpoint-level sections",
            "Peak-load week — watch recovery closely.",
        ),
        _pe_week(
            4,
            "PE #1: 1:1, hardest circuits of the block",
            "PE #2: shortest rests of the block",
            "Retest benchmarks. This fitness fades fast — timed right before taper.",
        ),
    ],
    "Taper/Road": [
        {
            "week_number": 1,
            "targets": [
                T("power_endurance", 1, 1, "If home: one reduced-volume PE session"),
                T(
                    "rope_day",
                    2,
                    description="Lead mileage / easy-moderate onsighting — moderate, not maximal",
                ),
                T("fingerboard", 0, 1, "Light"),
                PREHAB,
            ],
            "progression_rule": "No new progression — arrive fresh.",
            "notes": "If on the road, treat the first 1-2 weeks as moderate mileage, not redpoint pushing.",
        },
        {
            "week_number": 2,
            "targets": [
                T("rope_day", 1, description="Light"),
                T("power_endurance", 0, 1, "Optional, small"),
                T("fingerboard", 0, 1, "Light or skip"),
                PREHAB,
            ],
            "progression_rule": "No new progression.",
            "notes": "Arrive at the trip fresh, not fried.",
        },
    ],
}

# --- Schedule: calendar weeks -> (Cycle, Block Template, Week#) ------

CYCLE_LABEL = "Cycle 1"
CYCLE_START = date(2026, 12, 14)
CYCLE_END = date(2027, 4, 30)

SCHEDULE: list[tuple[date, date, str, int, str, str]] = [
    # (week_start, week_end, template, week_number, label, notes)
    (
        date(2026, 12, 14),
        date(2026, 12, 18),
        "Maintenance",
        1,
        "Maintenance (pre-trip) - Cycle 1",
        "Keep current routine, protect wrist",
    ),
    (
        date(2026, 12, 19),
        date(2026, 12, 27),
        "Trip/Rest",
        1,
        "Trip / Rest - Cycle 1",
        "Rest or casual climbing",
    ),
    (
        date(2026, 12, 28),
        date(2027, 1, 3),
        "Aerobic Base",
        1,
        "Aerobic Base - Wk1 (Cycle 1)",
        "Follow-through test begins",
    ),
    (date(2027, 1, 4), date(2027, 1, 10), "Aerobic Base", 2, "Aerobic Base - Wk2 (Cycle 1)", ""),
    (date(2027, 1, 11), date(2027, 1, 17), "Aerobic Base", 3, "Aerobic Base - Wk3 (Cycle 1)", ""),
    (
        date(2027, 1, 18),
        date(2027, 1, 24),
        "Aerobic Base",
        4,
        "Aerobic Base - Wk4 (Cycle 1)",
        "End of follow-through test",
    ),
    (
        date(2027, 1, 25),
        date(2027, 1, 31),
        "Deload",
        1,
        "Deload - Wk1 (Cycle 1, post-Base)",
        "Retest benchmarks at end of this week",
    ),
    (
        date(2027, 2, 1),
        date(2027, 2, 7),
        "Strength",
        1,
        "Strength - Wk1 (Cycle 1)",
        "Set loads from latest test results; hold constant through block",
    ),
    (date(2027, 2, 8), date(2027, 2, 14), "Strength", 2, "Strength - Wk2 (Cycle 1)", ""),
    (date(2027, 2, 15), date(2027, 2, 21), "Strength", 3, "Strength - Wk3 (Cycle 1)", ""),
    (date(2027, 2, 22), date(2027, 2, 28), "Strength", 4, "Strength - Wk4 (Cycle 1)", ""),
    (
        date(2027, 3, 1),
        date(2027, 3, 7),
        "Deload",
        1,
        "Deload - Wk1 (Cycle 1, post-Strength)",
        "Outside check this week + retest benchmarks",
    ),
    (
        date(2027, 3, 8),
        date(2027, 3, 14),
        "Power Endurance",
        1,
        "Power Endurance - Wk1 (Cycle 1)",
        "",
    ),
    (
        date(2027, 3, 15),
        date(2027, 3, 21),
        "Power Endurance",
        2,
        "Power Endurance - Wk2 (Cycle 1)",
        "",
    ),
    (
        date(2027, 3, 22),
        date(2027, 3, 28),
        "Power Endurance",
        3,
        "Power Endurance - Wk3 (Cycle 1)",
        "",
    ),
    (
        date(2027, 3, 29),
        date(2027, 4, 4),
        "Power Endurance",
        4,
        "Power Endurance - Wk4 (Cycle 1)",
        "Retest benchmarks pre-taper",
    ),
    (date(2027, 4, 5), date(2027, 4, 11), "Taper/Road", 1, "Taper/Road - Wk1 (Cycle 1)", ""),
    (
        date(2027, 4, 12),
        date(2027, 4, 18),
        "Taper/Road",
        2,
        "Taper/Road - Wk2 (Cycle 1)",
        "Adjust length once departure date is fixed",
    ),
    (
        date(2027, 4, 19),
        date(2027, 4, 30),
        "Trip/Rest",
        1,
        "Trip - Southeast (Cycle 1)",
        "Edit dates once travel is confirmed",
    ),
]

CHECKPOINTS: list[tuple[date, str]] = [
    (date(2026, 12, 28), "Baseline (start of Aerobic Base)"),
    (date(2027, 1, 31), "End Base / Start Strength"),
    (date(2027, 3, 7), "End Strength / Start PE (outside check)"),
    (date(2027, 4, 4), "End PE / Pre-Taper"),
]


def _prescription(week: dict) -> Prescription:
    return Prescription(
        targets=[PlanTarget(**t) for t in week["targets"]],
        progression_rule=week.get("progression_rule", ""),
        notes=week.get("notes", ""),
    )


def seed(user_id: uuid.UUID) -> None:
    """Idempotent: existing templates/cycle/checkpoints are matched by name/label and
    overwritten in place (same ids), schedule weeks by their (user, start date) key."""
    templates_by_name: dict[str, BlockTemplate] = {}
    for name, weeks in TEMPLATES.items():
        existing = plans_repo.find_template_by_name(user_id, name)
        template = BlockTemplate(
            user_id=user_id,
            name=name,
            weeks=[
                TemplateWeek(week_number=w["week_number"], prescription=_prescription(w))
                for w in weeks
            ],
            **({"template_id": existing.template_id} if existing else {}),
        )
        templates_by_name[name] = plans_repo.put_template(template)

    existing_cycle = plans_repo.find_cycle_by_label(user_id, CYCLE_LABEL)
    cycle = plans_repo.put_cycle(
        Cycle(
            user_id=user_id,
            label=CYCLE_LABEL,
            start_date=CYCLE_START,
            end_date=CYCLE_END,
            **({"cycle_id": existing_cycle.cycle_id} if existing_cycle else {}),
        )
    )

    for week_start, week_end, template_name, week_number, label, notes in SCHEDULE:
        schedule_repo.put_week(
            ScheduleWeek(
                user_id=user_id,
                week_start_date=week_start,
                week_end_date=week_end,
                cycle_id=cycle.cycle_id,
                block_template_id=templates_by_name[template_name].template_id,
                week_number=week_number,
                label=label,
                notes=notes or None,
            )
        )

    existing_checkpoints = {
        c.checkpoint_label: c for c in benchmarks_repo.list_checkpoints(user_id)
    }
    for planned_date, checkpoint_label in CHECKPOINTS:
        if checkpoint_label not in existing_checkpoints:
            benchmarks_repo.put_checkpoint(
                TestCheckpoint(
                    user_id=user_id,
                    cycle_id=cycle.cycle_id,
                    planned_date=planned_date,
                    checkpoint_label=checkpoint_label,
                )
            )


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: python -m scripts.seed_cycle_1 <user_id>", file=sys.stderr)
        sys.exit(1)
    user_id = uuid.UUID(sys.argv[1])
    seed(user_id)
    print(f"Seeded Cycle 1 for user {user_id}")


if __name__ == "__main__":
    main()
