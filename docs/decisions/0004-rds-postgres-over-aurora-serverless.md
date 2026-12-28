# 0004 — RDS Postgres in a VPC (with interface endpoints) over Aurora Serverless + Data API

**Status: superseded by 0009** — this design was estimated at ~$60/month idle; replaced with DynamoDB.

**Context:** Needed a relational DB reachable from Lambda. Two realistic options: (a) a single small RDS Postgres instance, with Lambda in a VPC reaching it directly, or (b) Aurora Serverless v2 + the Data API, which lets Lambda talk to the DB over HTTPS without VPC networking at all.

**Decision:** Option (a) — a single small RDS Postgres instance, Lambda in private subnets, VPC interface endpoints for the AWS APIs Lambda also needs (S3, Secrets Manager, Transcribe, Bedrock) instead of a NAT Gateway.

**Why:** Simplest mental model — standard wire-protocol Postgres, usable with any ORM/tooling, predictable cost. A NAT Gateway's ~$32/mo baseline isn't worth it for a handful of AWS API calls when interface endpoints cover them. Aurora Serverless v2's actual scale-to-zero behavior/pricing wasn't something to assume without verifying current docs for the target region, so it's noted as the fallback if the VPC/endpoint setup turns out more annoying than expected in practice — not ruled out, just not the default.
