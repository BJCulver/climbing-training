# Runbook

Nothing is deployed yet. This fills in as each piece comes online; it's written now so the shape exists before it's needed.

## One-time setup (local machine)

1. `aws configure` or `aws configure sso` — AWS credentials for Terraform. Never commit these; they live in `~/.aws/`, not in this repo.
2. `cd infra/bootstrap && terraform init && terraform apply` — creates the S3 bucket + DynamoDB lock table that the main Terraform config uses as its remote state backend. One-time, run once per AWS account.

## Deploying infra

```
cd infra/envs/dev
terraform init
terraform plan   # review before every apply — infra changes aren't trivially reversible
terraform apply
```

## Deploying the API

TODO once `api/` has a working Lambda package — build step, how it gets zipped/pushed, how Terraform picks up the artifact.

## Deploying the web app

TODO once `web/` has a build — `vite build`, sync to the S3 frontend bucket, CloudFront invalidation.

## Rolling back

- Infra: `terraform plan` against a previous commit's `.tf` files, or `terraform state` surgery for one-off fixes — document specific recipes here as they come up.
- API/web: redeploy the previous build artifact. No automated rollback tooling yet.

## Logs / alarms

TODO once there's anything running — CloudWatch log group names, any alarms worth setting up (Lambda errors, RDS connections, Transcribe/Bedrock failures in the AI pipeline).
