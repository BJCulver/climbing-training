# 0005 — AWS Bedrock over Anthropic's own API (superseded by 0011)

**Context:** The AI logging pipeline needs a Claude call to turn a transcript into structured session/workout data. Claude is reachable either directly via Anthropic's API, or via AWS Bedrock.

**Decision:** Bedrock.

**Why:** Once the AWS-cloud decision was made, keeping the AI call inside AWS/IAM avoids a second vendor credential (a long-lived Anthropic API key) sitting inside an otherwise all-AWS stack, and keeps billing/access consolidated. Tradeoff accepted: Bedrock can lag Anthropic's own API on newest-model availability, and model/region availability varies — acceptable for this use case since extraction quality, not bleeding-edge model access, is what matters here.
