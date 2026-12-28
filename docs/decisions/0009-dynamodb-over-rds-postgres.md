# 0009 — DynamoDB over RDS Postgres (supersedes 0004)

**Context:** The RDS-in-a-VPC design (0004) was estimated at ~$60/month sitting idle (an estimate made at the time, not a bill) — ~$15 for RDS itself, ~$44 for the 3 VPC interface endpoints (secretsmanager, transcribe, bedrock-runtime) needed because Lambda was in a VPC at all. For a single-user personal project, that's disproportionate to actual usage.

**Decision:** DynamoDB, `PAY_PER_REQUEST` billing, no VPC at all. Lambda reaches DynamoDB/S3/Transcribe/Bedrock/Cognito directly over the public AWS API via IAM — no private networking needed once there's no RDS instance to protect.

**Why:** This isn't just cheaper DynamoDB vs. RDS — removing the database is what removes the VPC, which is what removes the $44/mo of interface endpoints (or a NAT Gateway, same problem). With PAY_PER_REQUEST billing, an idle table costs $0; a personal climber logging a few sessions a week costs cents. Secrets Manager also disappears entirely — there's no DB password to manage.

**Cost accepted:** No more relational joins/date-range SQL — access patterns are now designed per-table (partition/sort key choices) rather than queried ad hoc. `docs/data-model.md` documents each table's key schema and the access pattern it serves. The `sessions` table is keyed by `session_id` directly (not `user_id`) specifically because the AI pipeline (`services/extract.py`) looks a session up by ID alone, recovered from the Transcribe job name — a secondary GSI lookup for that specific hot path would've been needless indirection.
