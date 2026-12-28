# Climbing Training App

A self-coached climbing training log and plan — mobile-first PWA, Python/FastAPI backend, Terraform-defined AWS infrastructure, with voice-memo/note logging interpreted via Amazon Transcribe and Claude.

This grew out of a Google Sheet (see `docs/data-model.md` for how the Sheet's tabs map onto this app's schema) that proved out the domain model: reusable block templates (Aerobic Base / Deload / Strength / Power Endurance / Taper-Road), a date-range schedule mapping calendar weeks to those templates, tidy per-metric workout logging for progressive overload, and a test-schedule/results split for periodic benchmarks.

## Repo layout

```
infra/   Terraform — all AWS resources
api/     Python/FastAPI backend (Lambda via Mangum)
web/     React/TypeScript PWA (Vite), with browser tests in web/e2e
scripts/ set up a computer, deploy checks
docs/    architecture, data model, decisions (ADRs), runbook
```

See `docs/architecture.md` for the system diagram and `docs/decisions/` for why things are built this way.

## Rapid initial development

This was built quickly, by one person working with Claude Code.

- **First version, December 12, 2026:** 37 commits in about five hours, from an empty repo to a working API, web app, voice-memo pipeline and Terraform-managed AWS deployment.
- **Making it usable, December 26-28, 2026:** user-defined session types, browser tests, deploys from GitHub, Cloudflare hosting, and the move from Bedrock to Anthropic's API.
- **What that pace meant:** some early decisions were reversed (ADR 0009 replaced 0004, and 0011 replaced 0005). Early pull requests were merged once checks passed, without a written review. Several bugs only showed up against the live system, where the mocks had been too forgiving.

## Getting started

```
scripts/setup.sh           # once: installs everything inside this folder
source scripts/env.sh      # in each new terminal
cd web && npm run dev
```

Deploys run from GitHub (Actions > deploy). See `docs/runbook.md` for both.
