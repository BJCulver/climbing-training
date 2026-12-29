# Data model

DynamoDB, 8 tables, `PAY_PER_REQUEST` billing (see `docs/decisions/0009-dynamodb-over-rds-postgres.md` for why — this replaced an RDS Postgres design estimated at ~$60/month sitting idle). Each table's key schema is chosen for the specific access pattern it needs to serve, not generic CRUD — that's the real difference from the relational version this superseded.

`api/app/repositories/*.py` implements this. If the two differ, this file is wrong.

## Tables

| Table | Keys | Access pattern it serves |
|---|---|---|
| `users` | PK `user_id` · GSI1 PK `cognito_sub` | Point lookup by id; look up by Cognito sub during auth |
| `cycles` | PK `user_id` · SK `cycle_id` | List all cycles for a user |
| `block_templates` | PK `user_id` · SK `template_id` | List/get templates for a user. `weeks` is a nested list attribute (`[{week_number, prescription}, ...]`) — weeks are never read independently of their template, so there's no separate table for them (see below). |
| `schedule_weeks` | PK `user_id` · SK `week_start_date` (ISO string) | "Which week covers date X" — query PK=user_id, SK ≤ X, descending, limit 1, then verify `week_end_date` ≥ X in code. "List all weeks for a user" is the same query with no SK bound. |
| `sessions` | PK `session_id` · GSI1 PK `user_id`, SK `date#session_id` | Point lookup by id (the AI pipeline recovers a session_id alone from the Transcribe job name — this is why the table's own PK is session_id, not user_id). GSI1 serves "list a user's sessions by date." |
| `workout_entries` | PK `user_id` · SK `date#entry_id` · GSI1 PK `user_id`, SK `exercise#date#entry_id` | "List entries for a user by date" (table); "progression over time for exercise X" (GSI1) — the API supports it, but no screen uses it yet. |
| `test_checkpoints` | PK `user_id` · SK `planned_date#checkpoint_id` | List checkpoints for a user in chronological order. |
| `test_results` | PK `user_id` · SK `test_name#recorded_date#result_id` | "All results for test X over time" via `begins_with(SK, test_name)`. The Tests page loads all results and filters in the browser. |

## Item shapes (the Pydantic models in `api/app/domain.py` are the source of truth; this is the summary)

- **users**: `user_id, email, cognito_sub, created_at, session_types, read_only`
  - `read_only`: true for the public guest account; the API refuses it anything but reads.
  - `session_types`: `[{key, label, abbr, tracked, archived}]`, the user's own list of session types, or null until they first edit it, meaning the defaults in `api/app/session_types.py`. Sessions and plan targets store the `key`, which never changes; `label` and `abbr` can. Untracked types are never called out as unplanned; archived ones are hidden from pickers and the AI but still render. See `docs/decisions/0010-user-defined-session-types.md`.
- **cycles**: `user_id, cycle_id, label, start_date, end_date, notes`
- **block_templates**: `user_id, template_id, name, source (hand_authored|ai_generated), status (active|proposed|archived), parent_template_id, weeks: [{week_number, prescription}], version`
  - `version` goes up with each edit. An edit saves only if it's unchanged since it was read, so two at once can't overwrite each other.
  - `prescription`: `{targets: [{session_type, count, max_count, description}], progression_rule, notes}`. A week is a set of **targets** — "this many sessions of this type, on whatever days suit" — deliberately with no day-of-week assignment. `max_count` is an optional cap worth flagging when exceeded (PE overtraining, anything in a deload). `api/app/services/adherence.py` compares a week's confirmed sessions against these to produce the "behind / missed / over cap / unplanned" callouts.
- **schedule_weeks**: `user_id, week_start_date, week_end_date, cycle_id, block_template_id, week_number, label, notes`
- **sessions**: `session_id, user_id, date, schedule_week_start, session_type, extra_types, duration_min, effort, pain, notes, raw_input_text, raw_input_audio_s3_key, ai_processed, ai_status`
- **workout_entries**: `user_id, entry_id, date, session_id, exercise, metrics: {...}, rpe, notes`
- **test_checkpoints**: `user_id, checkpoint_id, cycle_id, planned_date, checkpoint_label, status (planned|done)`
- **test_results**: `user_id, result_id, checkpoint_id, test_name, result, unit, notes, recorded_date`

Sessions count toward plan targets via `session_type` plus `extra_types` ("also did" — one gym visit often covers limit bouldering, fingerboard and prehab). AI drafts (`ai_status` transcribing / ready_for_review / extraction_failed) don't count until confirmed. A session is saved together with its measurements in one transaction, on condition that its `ai_status` is still what's expected.

## What changed vs. the RDS version

- `block_template_weeks` folded into `block_templates` (nested list) — it was always read/written with its parent anyway.
- No foreign keys — DynamoDB doesn't enforce them. Referential integrity (e.g. a `workout_entries.session_id` pointing at a real session) is the application's job now: the routers check the references that matter.
- No migrations — table *shape* is whatever Terraform creates (key schema only); *item* shape lives entirely in the Pydantic models and repository code, versioned the same as any other code change. There is no `alembic upgrade head` step anymore.

## Designed for, not built yet: AI-generated/adjusted plans

`block_templates` has `source`, `status` and `parent_template_id` so a future "AI proposes a plan change" feature can save a draft for review. Nothing uses them yet.
