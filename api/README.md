# api

FastAPI backend on Lambda (via Mangum) behind API Gateway, storing everything in DynamoDB. See `../docs/architecture.md` and `../docs/data-model.md` (table key schemas and which query each one serves).

## Local dev

```
uv venv .venv && uv pip install -r requirements-dev.txt --python .venv/bin/python
cp .env.example .env              # set DEV_AUTH_USER_SUB to act as a Cognito user locally
docker run -p 8001:8000 amazon/dynamodb-local      # or skip and point at real AWS
.venv/bin/python -m scripts.local_tables            # creates the 8 tables locally
.venv/bin/uvicorn app.main:app --reload
```

## Tests

```
.venv/bin/python -m pytest
```

Every test runs inside moto's in-memory AWS with all 8 tables created from `scripts/local_tables.py` — no Docker, no database service, same backend locally and in CI. `tests/test_table_specs.py` fails if those table definitions drift from `infra/modules/data/main.tf`. `@pytest.mark.eval` tests (real calls to Claude) are excluded by default — run with `-m eval` deliberately; they cost a small amount of money.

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
  session_types.py Default session types, and lookups into a user's own list
  repositories/    One module per table — each encodes its access pattern
  routers/         sessions, session-types, workout-entries, schedule, benchmarks, uploads
  services/
    transcribe.py  Lambda: S3 upload -> start Transcribe job
    extract.py     Lambda: Transcribe complete -> extraction by Claude -> draft
    claude.py      The only code that calls Claude (Anthropic's API)
scripts/
  local_tables.py  Table key schemas (mirrors Terraform) + local creation
  seed_cycle_1.py  Ports the Cycle 1 plan from the original spreadsheet
  e2e_server.py    This API on in-memory AWS, for the browser tests in ../web/e2e
tests/
```

## Auth

`app/auth.py`'s `current_user` dependency identifies the caller from the Cognito claims API Gateway has already verified (exposed by Mangum as `request.scope["aws.event"]`), and provisions a `users` item on first use. Locally, `DEV_AUTH_USER_SUB` stands in — ignored whenever an API Gateway event is present. No route takes a user id from the client.

## Known gaps

- No referential integrity from the database — DynamoDB has no foreign keys. The routers check the references that matter (a workout entry's session, a result's checkpoint, both scoped to the same user); anything else is the caller's responsibility.
