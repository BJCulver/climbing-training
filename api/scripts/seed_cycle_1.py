"""
Seeds Cycle 1 (Dec 2026 - Apr 2027) — ported from the Google Sheet
built during planning (docs/planning/climbing-coaching-conversation.md;
docs/data-model.md documents the mapping in detail).

This is Phase 2 of the plan ("port the plan data") as code: the Block
Templates library, the Schedule mapping calendar weeks to those
templates, and the Test Schedule checkpoints. Idempotent — matched by
name/label, so re-running updates rather than duplicates.

Run once a real DB + user exist:
    python -m scripts.seed_cycle_1 <user_id>
"""

import sys
import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.db import get_session_factory
from app.models import BlockTemplate, BlockTemplateWeek, Cycle, ScheduleWeek, TestCheckpoint

# --- Block Templates -------------------------------------------------
# Each week's `prescription` is {"sessions": [...], "fingerboard": {...},
# "prehab": {...}, "notes": "..."} — see docs/data-model.md on why this
# replaced the Sheet's fixed Session A/B/C/Fingerboard/Prehab columns.

TEMPLATES: dict[str, list[dict]] = {
    "Maintenance": [
        {
            "week_number": 1,
            "sessions": [{"role": "Maintenance", "description": "Keep current routine as-is."}],
            "fingerboard": {"description": "As currently doing"},
            "prehab": {"description": "2x/wk if not already"},
            "notes": "Priority is letting niggles calm before the next real block starts. Cap any board session.",
        }
    ],
    "Trip/Rest": [
        {
            "week_number": 1,
            "sessions": [
                {"role": "Rest/Trip", "description": "Rest, or casual/easy climbing if available."}
            ],
            "fingerboard": {"description": "Skip unless pain-free and convenient"},
            "prehab": {"description": "Light, if convenient"},
            "notes": "Doubles as recovery before/after a block. Don't chase volume here.",
        }
    ],
    "Aerobic Base": [
        {
            "week_number": 1,
            "sessions": [
                {
                    "role": "ARC",
                    "description": "20-25 min continuous easy climbing, mild pump only (1-2/10). Footboard (~25deg) or feet-on-ground.",
                },
                {
                    "role": "Rope day",
                    "description": "Easy mileage, up-and-down on short routes, practice shaking out, 2-3 relaxed falls.",
                },
                {
                    "role": "Limit boulder",
                    "description": "1 session, capped 45 min or fixed attempts. Let grade/problems float to current limit.",
                },
            ],
            "fingerboard": {"description": "1x/wk, short, 10-15 min @ ~80-85%, only if no pain"},
            "prehab": {"description": "2x/wk, 15-20 min wrist+shoulder circuit"},
            "progression_rule": "Within-block: ARC duration increases ~5 min/week across the 4 weeks. Between cycles: if this felt easy throughout, start the next Base block at the higher end of the range.",
            "notes": "Log every session (incl. skips) - Wk1-4 double as the follow-through test on first use.",
        },
        {
            "week_number": 2,
            "sessions": [
                {"role": "ARC", "description": "25-30 min, same mild-pump rule."},
                {
                    "role": "Rope day",
                    "description": "Same as Wk1, add 1-2 new routes/problems to flash for sequence reading.",
                },
                {"role": "Limit boulder", "description": "1 session, same cap."},
            ],
            "fingerboard": {"description": "1x/wk, short, if no pain"},
            "prehab": {"description": "2x/wk"},
            "progression_rule": "See Wk1 progression rule.",
        },
        {
            "week_number": 3,
            "sessions": [
                {"role": "ARC", "description": "30-40 min."},
                {
                    "role": "Rope day",
                    "description": "Slightly more mileage, keep gripping relaxed.",
                },
                {"role": "Limit boulder", "description": "1 session, same cap."},
            ],
            "fingerboard": {"description": "1x/wk, short"},
            "prehab": {"description": "2x/wk"},
            "progression_rule": "See Wk1 progression rule.",
            "notes": "Follow-through check-in on first use: how many of the last 2 weeks' sessions actually happened and got logged?",
        },
        {
            "week_number": 4,
            "sessions": [
                {"role": "ARC", "description": "30-45 min, upper end of base volume."},
                {"role": "Rope day", "description": "Normal mileage."},
                {"role": "Limit boulder", "description": "1 session, same cap."},
            ],
            "fingerboard": {"description": "1x/wk, short"},
            "prehab": {"description": "2x/wk"},
            "progression_rule": "See Wk1 progression rule.",
            "notes": "End of block: retest benchmarks.",
        },
    ],
    "Deload": [
        {
            "week_number": 1,
            "sessions": [
                {"role": "ARC/easiest", "description": "15-20 min, easy."},
                {"role": "Rope day", "description": "Short and easy, no pushing."},
                {
                    "role": "Touch",
                    "description": "Skip or very light/short touch of whatever was the focus of the block just finished.",
                },
            ],
            "fingerboard": {"description": "Light or skip"},
            "prehab": {"description": "2x/wk - keep this one, it's low-strain"},
            "progression_rule": "No progression - intentionally ~40-60% less total load than the block just finished, same frequency, moderate-high intensity on what's kept.",
            "notes": "Retest benchmarks at the end of this week.",
        }
    ],
    "Strength": [
        {
            "week_number": 1,
            "sessions": [
                {
                    "role": "Limit boulder",
                    "description": "Low volume, high intensity, full 3-5 min rest between attempts. Drill board-style movement, cutting feet, catching the swing at submax grades first.",
                },
                {
                    "role": "Home wall",
                    "description": "45deg: board-power + cut-loose drills, capped 45 min or fixed attempts.",
                },
                {"role": "Rope day", "description": "Maintain comfort, moderate mileage."},
            ],
            "fingerboard": {
                "description": "2x/wk heavier: max hangs on one limit-boulder day (~5x7-10s near-max, >=3 min rest); lighter repeaters session standalone. SET THE LOAD NOW from latest test results."
            },
            "prehab": {"description": "2x/wk"},
            "progression_rule": "Between-cycle only: hold hangboard load/edge AND weighted pull-up/deadlift/bench weight CONSTANT through all 4 weeks. Increase only at the START of the next Strength block, from the retest.",
            "notes": "1x/wk ARC or footboard circuit (15-20 min) to maintain aerobic base.",
        },
        {
            "week_number": 2,
            "sessions": [
                {
                    "role": "Limit boulder",
                    "description": "Same structure and target intensity as Wk1.",
                },
                {"role": "Home wall", "description": "Same cap."},
                {"role": "Rope day", "description": "Maintain."},
            ],
            "fingerboard": {"description": "2x/wk, same loads as Wk1 - do not increase."},
            "prehab": {"description": "2x/wk"},
            "progression_rule": "Loads fixed for the whole block.",
        },
        {
            "week_number": 3,
            "sessions": [
                {"role": "Limit boulder", "description": "Same structure."},
                {"role": "Home wall", "description": "Same cap."},
                {"role": "Rope day", "description": "Maintain."},
            ],
            "fingerboard": {"description": "2x/wk, same loads."},
            "prehab": {"description": "2x/wk"},
            "progression_rule": "Loads fixed for the whole block.",
            "notes": "Check in on wrist/shoulder - highest finger/board load block.",
        },
        {
            "week_number": 4,
            "sessions": [
                {"role": "Limit boulder", "description": "Same structure."},
                {"role": "Home wall", "description": "Same cap."},
                {"role": "Rope day", "description": "Maintain."},
            ],
            "fingerboard": {"description": "2x/wk, same loads."},
            "prehab": {"description": "2x/wk"},
            "progression_rule": "Log final test results this week to set next cycle's loads.",
            "notes": "Last week before the outside check/retest.",
        },
    ],
    "Power Endurance": [
        {
            "week_number": 1,
            "sessions": [
                {
                    "role": "PE #1",
                    "description": "Linked boulder circuits or 4x4s, 1:2 work:rest ratio (~1 min on / 2 min off x4).",
                },
                {
                    "role": "PE #2",
                    "description": "Gym steep-route laps or elevator-shaft route intervals, longer rests, moderate difficulty.",
                },
                {
                    "role": "Rope day",
                    "description": "Redpoint burns outside if weather allows, else indoor lead mileage.",
                },
            ],
            "fingerboard": {"description": "1x/wk, light"},
            "prehab": {"description": "2x/wk"},
            "progression_rule": "Within-block: shift work:rest ratio 1:2 (Wk1-2) to 1:1 (Wk3-4). Between-cycle: use PE benchmark results to decide whether next PE block starts 1:2 or 1:1.",
            "notes": "2-3 PE sessions/wk max, 48-72h apart. Don't extend past 4 weeks.",
        },
        {
            "week_number": 2,
            "sessions": [
                {"role": "PE #1", "description": "Same 1:2 ratio, slightly harder problems."},
                {
                    "role": "PE #2",
                    "description": "Same, shorten rest slightly as fitness improves.",
                },
                {"role": "Rope day", "description": "Outside/indoor."},
            ],
            "fingerboard": {"description": "1x/wk, light"},
            "prehab": {"description": "2x/wk"},
            "progression_rule": "Still 1:2 - don't rush the ratio shift.",
        },
        {
            "week_number": 3,
            "sessions": [
                {
                    "role": "PE #1",
                    "description": "Shift toward 1:1 ratio (~1 min on/1 min off x4) if tolerating well.",
                },
                {
                    "role": "PE #2",
                    "description": "Shorter rest, closer to redpoint-level problems/sections.",
                },
                {"role": "Rope day", "description": "Push toward redpoint burns."},
            ],
            "fingerboard": {"description": "1x/wk, light"},
            "prehab": {"description": "2x/wk"},
            "progression_rule": "Transition to 1:1 here.",
            "notes": "Peak-load week - watch recovery closely.",
        },
        {
            "week_number": 4,
            "sessions": [
                {
                    "role": "PE #1",
                    "description": "1:1 ratio, hardest linked circuits of the block.",
                },
                {"role": "PE #2", "description": "Shortest rest intervals of the block."},
                {"role": "Rope day", "description": "Redpoint burns."},
            ],
            "fingerboard": {"description": "1x/wk, light"},
            "prehab": {"description": "2x/wk"},
            "progression_rule": "Retest benchmarks this week.",
            "notes": "Last full-load week - this fitness builds and fades fast, timed right before taper.",
        },
    ],
    "Taper/Road": [
        {
            "week_number": 1,
            "sessions": [
                {
                    "role": "Home/road",
                    "description": "If home: 1 more PE session, reduced volume. If traveling: routes on weekends, boulder/rest weekdays.",
                },
                {
                    "role": "Mileage",
                    "description": "Indoor lead mileage (home) or easy-moderate onsighting (road) - moderate, not maximal.",
                },
                {"role": "Rope day", "description": "Either way."},
            ],
            "fingerboard": {"description": "Light"},
            "prehab": {"description": "2x/wk"},
            "notes": "If traveling, treat the first 1-2 weeks as moderate mileage, not redpoint pushing.",
        },
        {
            "week_number": 2,
            "sessions": [
                {
                    "role": "Home/road",
                    "description": "If home: taper - cut volume substantially, keep a little intensity. If traveling: continue weekend routes, push toward redpoint as comfort builds.",
                },
                {"role": "Rope day", "description": "Light."},
            ],
            "fingerboard": {"description": "Light or skip"},
            "prehab": {"description": "2x/wk - keep this up even while tapering/traveling"},
            "notes": "Arrive at the goal trip fresh, not fried.",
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


def _get_or_create_template(db: DbSession, user_id: uuid.UUID, name: str) -> BlockTemplate:
    existing = db.execute(
        select(BlockTemplate).where(BlockTemplate.user_id == user_id, BlockTemplate.name == name)
    ).scalar_one_or_none()
    if existing:
        return existing
    template = BlockTemplate(user_id=user_id, name=name)
    db.add(template)
    db.flush()
    return template


def _upsert_week(db: DbSession, template: BlockTemplate, week: dict) -> None:
    week_number = week["week_number"]
    existing = db.execute(
        select(BlockTemplateWeek).where(
            BlockTemplateWeek.block_template_id == template.id,
            BlockTemplateWeek.week_number == week_number,
        )
    ).scalar_one_or_none()

    prescription = {
        "sessions": week["sessions"],
        "fingerboard": week.get("fingerboard", {}),
        "prehab": week.get("prehab", {}),
        "progression_rule": week.get("progression_rule", ""),
        "notes": week.get("notes", ""),
    }

    if existing:
        existing.prescription = prescription
    else:
        db.add(
            BlockTemplateWeek(
                block_template_id=template.id,
                week_number=week_number,
                prescription=prescription,
            )
        )


def _get_or_create_cycle(db: DbSession, user_id: uuid.UUID) -> Cycle:
    existing = db.execute(
        select(Cycle).where(Cycle.user_id == user_id, Cycle.label == CYCLE_LABEL)
    ).scalar_one_or_none()
    if existing:
        return existing
    cycle = Cycle(user_id=user_id, label=CYCLE_LABEL, start_date=CYCLE_START, end_date=CYCLE_END)
    db.add(cycle)
    db.flush()
    return cycle


def seed(db: DbSession, user_id: uuid.UUID) -> None:
    templates_by_name = {}
    for name, weeks in TEMPLATES.items():
        template = _get_or_create_template(db, user_id, name)
        templates_by_name[name] = template
        for week in weeks:
            _upsert_week(db, template, week)

    cycle = _get_or_create_cycle(db, user_id)

    for week_start, week_end, template_name, week_number, label, notes in SCHEDULE:
        existing = db.execute(
            select(ScheduleWeek).where(
                ScheduleWeek.user_id == user_id,
                ScheduleWeek.cycle_id == cycle.id,
                ScheduleWeek.week_start_date == week_start,
            )
        ).scalar_one_or_none()
        template = templates_by_name[template_name]
        if existing:
            existing.week_end_date = week_end
            existing.block_template_id = template.id
            existing.week_number = week_number
            existing.label = label
            existing.notes = notes
        else:
            db.add(
                ScheduleWeek(
                    user_id=user_id,
                    cycle_id=cycle.id,
                    week_start_date=week_start,
                    week_end_date=week_end,
                    block_template_id=template.id,
                    week_number=week_number,
                    label=label,
                    notes=notes,
                )
            )

    for planned_date, checkpoint_label in CHECKPOINTS:
        existing = db.execute(
            select(TestCheckpoint).where(
                TestCheckpoint.user_id == user_id,
                TestCheckpoint.cycle_id == cycle.id,
                TestCheckpoint.checkpoint_label == checkpoint_label,
            )
        ).scalar_one_or_none()
        if not existing:
            db.add(
                TestCheckpoint(
                    user_id=user_id,
                    cycle_id=cycle.id,
                    planned_date=planned_date,
                    checkpoint_label=checkpoint_label,
                )
            )

    db.commit()


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: python -m scripts.seed_cycle_1 <user_id>", file=sys.stderr)
        sys.exit(1)

    user_id = uuid.UUID(sys.argv[1])
    session_local = get_session_factory()
    db = session_local()
    try:
        seed(db, user_id)
        print(f"Seeded Cycle 1 for user {user_id}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
