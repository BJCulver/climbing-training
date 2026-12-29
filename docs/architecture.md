# Architecture

A web app on Cloudflare talks to an API on AWS Lambda, which stores everything in DynamoDB. Voice notes go through a separate background pipeline. The container diagram ([C4](https://c4model.com) level 2) is in the [README](../README.md#how-it-works). There's no private network (VPC), because nothing needs one ([0009](decisions/0009-dynamodb-over-rds-postgres.md)).

## Signing in

The app uses Cognito's hosted sign-in page (OAuth2 authorization code with PKCE), so it holds no client secret. API Gateway checks the resulting token on every request. The API then finds the user from the token's verified claims and creates their record on first use; no route accepts a user ID from the client.

Accounts are created by hand. A user marked `read_only` (the public guest account) is refused anything but reads, in `api/app/auth.py`.

## Logging by form

The app sends the session to the API, which writes it to DynamoDB. No AI is involved.

## Logging by typed note

The backend saves the text, calls Claude while the app waits, then fills in the draft and returns it. If Claude fails or takes too long, the text is still there for the user to fill in.

## Logging by voice note

Transcription can outlast an API request, so this runs in the background:

```mermaid
sequenceDiagram
  actor User as Climber
  participant App as Web app
  participant API as Backend
  participant S3 as File storage (S3)
  participant Start as Start function
  participant T as Transcribe
  participant Extract as Extract function
  participant C as Claude
  participant DB as Database (DynamoDB)

  User->>App: record a voice note
  App->>API: ask for an upload link
  API-->>App: presigned URL
  App->>S3: upload audio
  S3--)Start: audio uploaded
  Start->>DB: save session (transcribing)
  Start->>T: start job
  T->>S3: save transcript
  T--)Extract: job finished (via EventBridge)
  Extract->>S3: read transcript
  Extract->>C: transcript + the user's session types
  C-->>Extract: structured session
  Extract->>DB: save draft (ready_for_review)
  User->>App: open the Review page
  App->>API: load drafts
  User->>App: check and confirm
```

Dashed arrows with open heads are events; the others are requests and their replies.

- The audio goes straight to S3, so it avoids the API's size limits and doesn't tie up the backend.
- S3 starts the next step, so nothing is lost if the app closes right after uploading. Only files under `uploads/` count; transcripts share the bucket and would otherwise start a new job each.
- Transcribe reports failures as well as successes, so a failed job becomes a draft to fill in by hand. So does a job that can't start. If a step crashes instead, the draft can still be filled in while it says "transcribing".
- Events can arrive twice, and Lambda retries failures. The session's id comes from the upload's name, so a repeat finds the same draft and job. Results are saved only if the draft is still "transcribing", in one transaction with its measurements, so a repeat can't undo what the user confirmed.
- The transcription job is named after the session, so the second Lambda knows which draft to fill in.
- Claude's answer must match a fixed schema and use only the user's own session types. If it doesn't, or Claude can't be reached, the draft becomes `extraction_failed`: the text is kept and the user fills in the rest.
- Drafts don't count toward the plan until confirmed on the Review page. A logged session can be corrected or deleted from History.
- The Log screen stays loaded behind the other tabs, so switching tabs doesn't stop a recording or lose what's typed.

## Calling Claude

Only `api/app/services/claude.py` calls Claude. The Lambdas hold no API key: AWS signs a short-lived token naming the function's role, and Anthropic exchanges it for temporary access ([0011](decisions/0011-anthropic-api-over-bedrock.md)).

## When something fails

Everything is logged to CloudWatch, and `infra/modules/alerts` turns failures into emails ([runbook](runbook.md#alerts)).

```mermaid
flowchart LR
  app["<b>Web app</b><br/>Browser"]
  backend["<b>Backend</b><br/>FastAPI on Lambda"]
  functions["<b>Start and Extract</b><br/>Background functions"]
  gateway["<b>API Gateway</b>"]
  logs[("<b>Logs</b><br/>CloudWatch, 90 days")]
  alarms["<b>Alarms</b><br/>CloudWatch"]
  email["<b>Email</b><br/>SNS"]

  app -->|"reports bugs"| backend
  backend -->|"logs errors"| logs
  functions -->|"log errors"| logs
  logs -->|"counts bugs and failed drafts"| alarms
  functions -->|"counts crashes and timeouts"| alarms
  gateway -->|"counts server errors"| alarms
  check["<b>Guest check</b><br/>Signs in every 6 hours"]
  check -->|"visits"| app
  check -->|"reports pass or fail"| alarms
  alarms -->|"notify"| email
```

Several sources feed the alarms because none sees everything: the backend turns a crash into an error response, so Lambda doesn't count it, and a failure that's caught shows up only in the logs.

- **API and background functions** write to their own logs. A failure that's caught, such as Claude being down, still logs a phrase an alarm counts.
- **Web app:** `web/src/lib/report.ts` sends bugs to `POST /client-errors`, which writes them to the API's log. That covers errors nothing caught and screens that couldn't be drawn. It leaves out being offline, refusals the API explained, and server errors, which have their own alarm.

Reports need a sign-in, so an error before that is saved in the browser and sent after the next one. Guests can send them, so API Gateway limits them to about one a second. [Decision 0012](decisions/0012-own-error-endpoint-over-cloudwatch-rum.md) says why this isn't CloudWatch's own browser monitoring.

Someone who never gets in never reports it. So every six hours CloudWatch Synthetics signs in as the guest, and an alarm goes off if it can't ([runbook](runbook.md#guest-check)).

## Limits on cost

API Gateway limits request rates, accounts are invite-only, and nothing runs when idle.
