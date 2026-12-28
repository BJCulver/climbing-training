# 0011 — Anthropic's own API over Bedrock (supersedes 0005)

**Context:** Bedrock refused every call from this AWS account ("Error 002: Access to Bedrock models is not allowed for this account"), with a quota of zero, for reasons only AWS could clear. The AI drafts never worked in the deployed app.

**Decision:** Call Claude through Anthropic's API. The Lambdas sign in with Workload Identity Federation: AWS signs a short-lived token naming the function's IAM role, and Anthropic exchanges it for a pass lasting minutes.

**Why:** 0005 chose Bedrock mainly to avoid keeping a long-lived API key. Federation removes that objection, since no key exists. It also drops the dependency on AWS's per-account model access and quotas.

**Cost accepted:** A second vendor and bill (prepaid credit, about $0.001 a note). Notes and transcripts are processed by Anthropic rather than staying within AWS. Transcription is still Amazon Transcribe.
