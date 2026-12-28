# Climbing Training App

A lightweight climbing log that makes it quick to record a session and easy to see whether you're sticking to your training plan. Type or say what you did, and Claude turns it into a draft for you to check.

**Try it:** https://climbing-training.culver-climbs.workers.dev

- Email: `guest@example.com`
- Password: `Climb-Guest-2027`

The guest account is read-only and full of made-up training. Real accounts are invite-only.

| This week's targets | Pain and effort over time | Plan vs. what happened | Checking an AI draft |
|---|---|---|---|
| ![This week's plan, with each target's progress](docs/images/week.png) | ![Calendar of sessions colored by pain](docs/images/history.png) | ![Grid of planned and completed sessions by week](docs/images/plan.png) | ![A spoken note turned into an editable session](docs/images/review.png) |

*Screenshots use made-up data from `api/scripts/seed_demo.py`.*

**Built with:** React and TypeScript (installable PWA) on Cloudflare; Python and FastAPI on AWS Lambda; DynamoDB, Cognito and Amazon Transcribe; Claude for reading notes; all AWS resources in Terraform.

## How I built this

I wanted a more usable climbing app: one that makes logging quick and program adherence easy to see. It grew out of a Google Sheet that proved out the idea of reusable training blocks, a weekly schedule and periodic tests (`docs/data-model.md` shows how the sheet's tabs became this schema).

I aimed for lightweight and affordable throughout, and prototyped rapidly with Claude Code over a few days:

- **First version, December 12, 2026:** 37 commits in about five hours, from an empty repo to a working API, web app, voice-memo pipeline and Terraform-managed AWS deployment.
- **Making it usable, December 26-28, 2026:** user-defined session types, browser tests, deploys from GitHub, Cloudflare hosting, and the move from Bedrock to Anthropic's API.
- **What that pace meant:** some early decisions were reversed (ADR 0009 replaced 0004, and 0011 replaced 0005). Early pull requests were merged once checks passed, without a written review. Several bugs only showed up against the live system, where the mocks had been too forgiving.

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
