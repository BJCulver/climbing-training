# Architecture

Mobile-first PWA → AWS (API Gateway + Lambda + RDS Postgres), with an async voice-memo → Transcribe → Bedrock (Claude) pipeline for AI-assisted session logging.

```mermaid
flowchart LR
  subgraph Client
    PWA["React PWA (phone browser)"]
  end

  subgraph AWS
    CF[CloudFront] --> S3Web["S3: static site"]
    PWA -->|HTTPS| CF
    PWA -->|"OAuth2/PKCE"| Cognito["Cognito User Pool"]
    PWA -->|"HTTPS API calls"| APIGW["API Gateway (HTTP API)"]
    APIGW --> Lambda["Lambda: FastAPI via Mangum"]
    Lambda -->|"VPC endpoint"| SecretsMgr["Secrets Manager"]
    Lambda --> RDS[("RDS Postgres (private subnet)")]

    PWA -->|"presigned PUT"| S3Audio["S3: audio uploads"]
    S3Audio -->|"S3 event"| LambdaStart["Lambda: start Transcribe job"]
    LambdaStart --> Transcribe["Amazon Transcribe"]
    Transcribe -->|"job-complete event"| EventBridge
    EventBridge --> LambdaExtract["Lambda: Bedrock extraction"]
    LambdaExtract --> Bedrock["Bedrock: Claude"]
    LambdaExtract --> RDS
  end
```

A rendered HTML copy of this diagram (via mermaid.js, no local toolchain needed) lives at `docs/architecture.html` — open it directly in a browser if GitHub's inline mermaid rendering isn't available.

## Flows

### Auth
The PWA uses Cognito's Hosted UI via the OAuth2 Authorization Code + PKCE flow (the standard, secure pattern for a public client like a browser app — no client secret lives in the frontend). The resulting JWT is sent as a bearer token on every API Gateway request; API Gateway/Lambda validate it against the Cognito User Pool.

### Logging (manual, text)
PWA → API Gateway → Lambda (FastAPI) → RDS. A `sessions` row (and, optionally, `workout_entries` rows) is written directly — no AI involved. This is the baseline path and works even before the AI pipeline exists (Phase 1).

### Logging (voice memo, AI-assisted)
This is asynchronous — a Transcribe job takes real wall-clock time, so this is not a single request/response:

1. PWA asks the API for a presigned S3 PUT URL, then uploads the audio file directly to S3 (keeps large files off the Lambda request path).
2. The S3 upload event triggers a Lambda that starts an Amazon Transcribe job and writes a `sessions` row with `ai_status = "transcribing"`.
3. Transcribe's job-completion event (via EventBridge) triggers a Lambda that fetches the transcript and calls **Bedrock Claude** with a tool-use/structured-output prompt, extracting session_type/duration/effort/pain/exercises into the `sessions`/`workout_entries` shape. Sets `ai_status = "ready_for_review"`.
4. The PWA's **Review** page shows the AI's draft next to the raw transcript. Nothing is treated as ground truth until confirmed/edited there — training data accuracy matters more than saving a tap.
5. A typed (non-audio) note skips straight to step 3 — no Transcribe needed, just the Bedrock extraction call.

## Why these choices

See `docs/decisions/` for the individual ADRs. Short version: PWA over native (reuses existing web skills, Capacitor is the escape hatch if app-store distribution is ever wanted), Terraform over CDK (deliberate upskilling, even though CDK is the more familiar tool), Python backend (plays to existing strength), RDS Postgres in a VPC with interface endpoints over Aurora Serverless (predictable cost/mental model over NAT Gateway or Aurora's newer pricing), and a schema kept free of the originating spreadsheet's column-shaped workarounds (JSONB where the data is genuinely variable-shaped, e.g. `workout_entries.metrics` and `block_template_weeks.prescription`).
