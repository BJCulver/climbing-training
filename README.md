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

## How it works

```mermaid
---
title: "Climbing Training: container diagram"
---
flowchart TB
  climber["<b>Climber</b><br/>[Person]<br/>Logs training, checks progress"]
  cognito["<b>Cognito</b><br/>[External: AWS]<br/>Signs users in"]

  subgraph system["Climbing Training"]
    app["<b>Web app</b><br/>[React, on Cloudflare]<br/>Logging, plan, history, review"]
    gateway["<b>API Gateway</b><br/>[AWS]<br/>Checks sign-in tokens"]
    api["<b>Backend</b><br/>[Python, FastAPI on Lambda]<br/>Handles requests"]
    files[("<b>File storage</b><br/>[S3]<br/>Audio and transcripts")]
    start["<b>Start function</b><br/>[Python on Lambda]<br/>Begins transcription"]
    extract["<b>Extract function</b><br/>[Python on Lambda]<br/>Turns transcripts into drafts"]
    db[("<b>Database</b><br/>[DynamoDB]<br/>Users, plans, sessions")]
  end

  transcribe["<b>Transcribe</b><br/>[External: AWS]<br/>Turns speech into text"]
  claude["<b>Claude Haiku</b><br/>[External: Anthropic]<br/>Turns text into fields"]

  climber -->|"logs and reviews sessions"| app
  app -->|"signs in"| cognito
  app -->|"sends requests with a token"| gateway
  gateway -->|"passes on valid requests"| api
  api -->|"reads and saves data"| db
  api -->|"sends typed notes"| claude
  app -->|"uploads audio"| files
  files -.->|"audio uploaded"| start
  start -->|"creates the session"| db
  start -->|"starts a job"| transcribe
  transcribe -->|"saves the transcript"| files
  transcribe -.->|"job finished"| extract
  extract -->|"reads the transcript"| files
  extract -->|"sends the transcript"| claude
  extract -->|"saves the draft"| db

  classDef person fill:#08427b,stroke:#052e56,color:#ffffff
  classDef own fill:#1168bd,stroke:#0b4884,color:#ffffff
  classDef external fill:#6b6b6b,stroke:#4a4a4a,color:#ffffff
  class climber person
  class app,gateway,api,files,start,extract,db own
  class cognito,transcribe,claude external
  style system fill:none,stroke:#888888,stroke-dasharray:5 5
```

**Key:** solid arrows are requests; dashed arrows are events that start the next step. Blue is part of this project; gray is an outside service.

- **Typed note:** the backend asks Claude to structure the note, saves the draft and returns it, all in one request.
- **Voice note:** the app gets an upload link from the backend and sends the audio straight to S3. Transcription and Claude then run in the background, and the draft appears on the Review page.

Drafts don't count toward the plan until you confirm them.

More: [architecture](docs/architecture.md), including the voice-note sequence · [data model](docs/data-model.md)

## Key decisions

- **[DynamoDB over Postgres](docs/decisions/0009-dynamodb-over-rds-postgres.md):** an always-on database and its private network were estimated at ~$60/month for one user. On-demand tables cost almost nothing when idle.
- **[Anthropic's API over Bedrock](docs/decisions/0011-anthropic-api-over-bedrock.md):** Bedrock refused calls from this AWS account. Signing in with short-lived AWS identity tokens means there's no API key to store.
- **[Web app over native](docs/decisions/0001-pwa-over-native.md):** installs on a phone and records audio, with no app store.
- **[User-defined session types](docs/decisions/0010-user-defined-session-types.md):** tracking something new doesn't need a code change.
- **[Terraform over CDK](docs/decisions/0002-terraform-over-cdk.md):** chosen for practice; I know CDK better.

[All decision records](docs/decisions/)

## Testing and operations

- API tests run against in-memory AWS, and web tests against a mocked API. CI enforces coverage on both.
- Browser tests run the real app against the real API, with only AWS faked.
- Every table can be restored to any moment in the last 35 days.
- Errors in the browser, the API and the background functions all go to CloudWatch, and each kind sends an email.
- Every six hours a scheduled browser signs in as the guest, and checks the account is still read-only.
- Deploys run from GitHub: plan, wait for approval, apply exactly that plan. No AWS keys are stored.

More: [runbook](docs/runbook.md)

## Known limits

- Voice notes haven't been tried on a real phone.
- Nothing measures how accurately Claude reads notes.

## How I built this

I wanted a more usable climbing app: one that makes logging quick and program adherence easy to see. It grew out of a Google Sheet that proved out the idea of reusable training blocks, a weekly schedule and periodic tests.

I aimed for lightweight and affordable throughout, and prototyped rapidly with Claude Code over a few days:

- **First version, December 12, 2026:** 37 commits in about five hours, from an empty repo to a working API, web app, voice-memo pipeline and Terraform-managed AWS deployment.
- **Making it usable, December 26-28, 2026:** user-defined session types, browser tests, deploys from GitHub, Cloudflare hosting, and the move from Bedrock to Anthropic's API.
- **What that pace meant:** some early decisions were reversed (ADR 0009 replaced 0004, and 0011 replaced 0005). Early pull requests were merged once checks passed, without a written review. Several bugs only showed up against the live system, where the mocks had been too forgiving.

## Repo layout

```
api/      Python/FastAPI backend
web/      React/TypeScript app, with browser tests in web/e2e
infra/    Terraform for AWS
scripts/  computer setup, deploy checks
docs/     architecture, data model, decisions, runbook
```

## Getting started

Needs macOS, Linux or WSL.

```
scripts/setup.sh           # once: installs everything inside this folder
source scripts/env.sh      # in each new terminal
cd web && npm run dev
```

This uses the live API, so the guest login above works. To run the API locally, see [api/README.md](api/README.md).
