# Climbing Training App

A self-coached climbing training log and plan — mobile-first PWA, Python/FastAPI backend, Terraform-defined AWS infrastructure, with voice-memo/note logging interpreted via Amazon Transcribe + AWS Bedrock (Claude).

This grew out of a Google Sheet (see `docs/planning/climbing-coaching-conversation.md` for the original planning conversation, and `docs/data-model.md` for how the Sheet's tabs map onto this app's schema) that proved out the domain model: reusable block templates (Aerobic Base / Deload / Strength / Power Endurance / Taper-Road), a date-range schedule mapping calendar weeks to those templates, tidy per-metric workout logging for progressive overload, and a test-schedule/results split for periodic benchmarks.

## Repo layout

```
infra/   Terraform — all AWS resources
api/     Python/FastAPI backend (Lambda via Mangum)
web/     React/TypeScript PWA (Vite), with browser tests in web/e2e
scripts/ set up a computer, deploy checks
docs/    architecture, data model, decisions (ADRs), runbook
```

See `docs/architecture.md` for the system diagram and `docs/decisions/` for why things are built this way.

## Getting started

```
scripts/setup.sh           # once: installs everything inside this folder
source scripts/env.sh      # in each new terminal
cd web && npm run dev
```

Deploys run from GitHub (Actions > deploy). See `docs/runbook.md` for both.
