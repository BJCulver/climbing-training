# 0002 — Terraform over AWS CDK

**Context:** Ben is a Python CDK expert and also uses Terraform at work. Either tool would work for this project's infra.

**Decision:** Terraform, deliberately, over the tool he's already stronger in.

**Why:** Explicit upskilling goal — this is a personal project with room to practice a tool he's less fluent in, rather than optimizing purely for velocity. Tradeoff accepted: Terraform manages its own remote state (an S3 bucket, created by infra/bootstrap) rather than CDK/CloudFormation managing it automatically, and HCL is a second language in the repo alongside Python/TypeScript.
