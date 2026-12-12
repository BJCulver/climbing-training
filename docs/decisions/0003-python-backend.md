# 0003 — Python backend over TypeScript/Node

**Context:** The PWA frontend is necessarily TypeScript/React (the browser requires it). The backend (Lambda functions behind API Gateway) could be either Python or TypeScript/Node — TS would allow some type/schema sharing with the frontend.

**Decision:** Python for the backend (FastAPI + Mangum on Lambda).

**Why:** Matches Ben's strongest language and existing distributed-pipelines/cloud-microservices background — he's picking up a PWA, mobile logging patterns, Terraform, and an AI pipeline all at once already; the backend language didn't need to be new territory too. Python + TypeScript across the stack is one of the most common real-world combinations (FastAPI/Django + React), not an unusual choice. Cost accepted: API types are kept in sync manually rather than shared automatically — mitigated later if needed via FastAPI's OpenAPI schema + `openapi-typescript` to generate a typed client, not set up now.
