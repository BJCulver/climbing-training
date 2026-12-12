# Data model

The conceptual model was proved out in a Google Sheet before any code existed (see `docs/planning/climbing-coaching-conversation.md`). The concepts carry over directly; two places where the Sheet's *physical* shape was a spreadsheet-specific workaround were deliberately generalized rather than ported as-is (see "Departures from the Sheet" below).

This is the reference for the SQLAlchemy models in `api/app/models.py` — when they diverge, this file is wrong and should be updated, not the other way around.

## Tables

| Table | Key columns | = Sheet tab | Notes |
|---|---|---|---|
| `users` | id, email, cognito_sub, created_at | — | Didn't exist in the Sheet (single user). Every other table has a `user_id`. |
| `cycles` | id, user_id, label, start_date, end_date, notes | Overview's block calendar / Schedule's Cycle column | |
| `block_templates` | id, user_id, name, source, status, parent_template_id | Block Templates (template identity) | `source`/`status`/`parent_template_id` don't exist in the Sheet — see below. |
| `block_template_weeks` | id, block_template_id, week_number, prescription (JSONB) | Block Templates (per-week rows) | `prescription` replaces fixed Session A/B/C/Fingerboard/Prehab columns — see below. |
| `schedule_weeks` | id, user_id, cycle_id, week_start_date, week_end_date, block_template_id, week_number, label, notes | Schedule | Real date-range query replaces the Sheet's hardcoded-range VLOOKUP. |
| `sessions` | id, user_id, date, schedule_week_id, session_type, duration_min, effort, pain, notes, raw_input_text, raw_input_audio_s3_key, ai_processed, ai_status | Daily Log | The `raw_input_*`/`ai_*` columns are new — they support the AI logging pipeline. |
| `workout_entries` | id, user_id, session_id, date, exercise, metrics (JSONB), rpe, notes | Workout Detail | `metrics` replaces fixed Value1/Unit1/Value2/Unit2 columns — see below. |
| `test_checkpoints` | id, user_id, cycle_id, planned_date, checkpoint_label, status | Test Schedule | |
| `test_results` | id, user_id, checkpoint_id, test_name, result, unit, notes, recorded_date | Test Results | |

## Departures from the Sheet

A spreadsheet needs fixed columns. Two places in the original design used fixed columns to represent genuinely variable-shaped data, which was a constraint of the medium, not a feature of the domain. Both are generalized here:

- **`workout_entries.metrics`** (JSONB) replaces `Value 1 / Unit 1 / Value 2 / Unit 2`. E.g. `{"added_weight_lb": 25, "hang_duration_sec": 10}` for a max hang, `{"top_grade": "V6", "attempts": 4}` for a limit boulder session. Self-describing, extends to new exercise types without a migration, still indexable/queryable via Postgres's JSONB operators.
- **`block_template_weeks.prescription`** (JSONB) replaces `Session A / Session B / Session C / Fingerboard / Prehab`. Shape: `{"sessions": [{"role": "...", "description": "...", "progression_rule": "..."}, ...], "fingerboard": {...}, "prehab": {...}, "notes": "..."}`. A week might prescribe 2 sessions or 5 — named slots forced an arbitrary max of 3. This shape is also deliberately the one an LLM would naturally emit if asked to generate or adjust a week's plan (see next section).

`schedule_weeks` needed no change — a template/week-number reference plus a date range was already generic.

## Designed for, not built yet: AI-generated/adjusted plans

`block_templates.source` (`hand_authored` | `ai_generated`), `.status` (`active` | `proposed` | `archived`), and `.parent_template_id` (self-FK) exist so a future "AI proposes a plan adjustment based on recent test results/sessions" feature has somewhere to land a draft without another migration. The workflow this anticipates: an AI call proposes a new `block_templates` row (`status = proposed`, `parent_template_id` pointing at what it's adjusting) with its own `block_template_weeks`, the user reviews it on the same kind of Review page used for AI-interpreted sessions, and only an explicit approval flips it to `status = active`. Not scoped or built yet — this is schema groundwork only.
