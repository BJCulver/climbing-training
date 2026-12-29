# Architecture

A web app on Cloudflare talks to an API on AWS Lambda, which stores everything in DynamoDB. Voice notes go through a separate background pipeline. The system diagram is in the [README](../README.md#how-it-works). There's no private network (VPC), because nothing needs one ([0009](decisions/0009-dynamodb-over-rds-postgres.md)).

## Signing in

The app uses Cognito's hosted sign-in page (OAuth2 authorization code with PKCE), so it holds no client secret. API Gateway checks the resulting token on every request. The API then finds the user from the token's verified claims and creates their record on first use; no route accepts a user ID from the client.

Accounts are created by hand. A user marked `read_only` (the public guest account) is refused anything but reads, in `api/app/auth.py`.

## Logging by form

The app sends the session to the API, which writes it to DynamoDB. No AI is involved.

## Logging by typed note

The API calls Claude while the app waits, then returns the draft.

## Logging by voice note

Transcription takes a while, so this runs in the background:

```mermaid
sequenceDiagram
  participant App as Web app
  participant API
  participant S3
  participant Start as Lambda: start
  participant T as Transcribe
  participant Extract as Lambda: extract
  participant C as Claude
  participant DB as DynamoDB

  App->>API: ask for an upload link
  API-->>App: presigned URL
  App->>S3: upload audio
  S3->>Start: upload event
  Start->>DB: save session (transcribing)
  Start->>T: start job
  T->>S3: save transcript
  T->>Extract: job finished (EventBridge)
  Extract->>S3: read transcript
  Extract->>C: transcript + the user's session types
  C-->>Extract: structured session
  Extract->>DB: save draft (ready_for_review)
  App->>API: load drafts on the Review page
```

- The transcription job is named after the session, so the second Lambda knows which draft to fill in.
- Claude's answer must match a fixed schema and use only the user's own session types. If it doesn't, or Claude can't be reached, the draft becomes `extraction_failed`: the text is kept and the user fills in the rest.
- Drafts don't count toward the plan until confirmed on the Review page.

## Calling Claude

Only `api/app/services/claude.py` calls Claude. The Lambdas hold no API key: AWS signs a short-lived token naming the function's role, and Anthropic exchanges it for temporary access ([0011](decisions/0011-anthropic-api-over-bedrock.md)).

## Limits on cost

API Gateway limits request rates, accounts are invite-only, and nothing runs when idle.
