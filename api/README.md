# api

FastAPI backend on Lambda (via Mangum) behind API Gateway, storing everything in DynamoDB. See `../docs/architecture.md` and `../docs/data-model.md` (table key schemas and which query each one serves).

## Local dev

```
uv venv .venv && uv pip install -r requirements-dev.txt --python .venv/bin/python
cp .env.example .env
docker run -p 8001:8000 amazon/dynamodb-local      # or skip and point at real AWS
.venv/bin/python -m scripts.local_tables            # creates the 8 tables locally
.venv/bin/uvicorn app.main:app --reload
```

## Tests

```
.venv/bin/python -m pytest
```

Every test runs inside moto's in-memory AWS with all 8 tables created from `scripts/local_tables.py` — no Docker, no database service, same backend locally and in CI. `tests/test_table_specs.py` fails if those table definitions drift from `infra/modules/data/main.tf`. `@pytest.mark.eval` tests (real Bedrock calls) are excluded by default — run with `-m eval` deliberately; they cost a small amount of money.

## Seeding Cycle 1

Once the tables exist and you have a user id:

```
.venv/bin/python -m scripts.seed_cycle_1 <user_id>
```

Idempotent — re-running updates in place rather than duplicating.

## Building the Lambda package

```
./build.sh
```

Installs dependencies for Lambda's runtime platform (`x86_64-manylinux2014`, Python 3.12) into `build/` alongside the app code — this is what Terraform's `archive_file` zips. Needs [uv](https://docs.astral.sh/uv/).

## Layout

```
app/
  main.py          FastAPI app + Mangum handler
  config.py        Settings (env vars; table names arrive as TABLE_<NAME>)
  domain.py        Item models for each table
  dynamo.py        Table lookup, Decimal<->float conversion, paginated query helper
  schemas.py       API request/response contract
  repositories/    One module per table — each encodes its access pattern
  routers/         sessions, workout-entries, schedule, benchmarks, uploads
  services/
    transcribe.py  Lambda: S3 upload -> start Transcribe job
    extract.py     Lambda: Transcribe complete -> Bedrock extraction -> draft
scripts/
  local_tables.py  Table key schemas (mirrors Terraform) + local creation
  seed_cycle_1.py  Ports the Cycle 1 plan from the original spreadsheet
tests/
```

## Known gaps (Phase 1 scope, not yet done)

- No real auth dependency yet — routes take `user_id` as a query param with a `TODO(Phase 1)` marker. Wiring the Cognito JWT -> `User` lookup (`repositories/users.get_by_cognito_sub` already exists for it) replaces all of those.
- No referential integrity from the database — DynamoDB has no foreign keys. The routers check the references that matter (a workout entry's session, a result's checkpoint, both scoped to the same user); anything else is the caller's responsibility.
