# Runbook

The dev stack is deployed in account 746866293080 (us-east-1); CloudFront is off until AWS verifies the account (`enable_cdn` in tfvars). Sections still marked TODO cover pieces not live yet.

## One-time setup (local machine)

1. `aws configure` or `aws configure sso` — AWS credentials for Terraform. Never commit these; they live in `~/.aws/`, not in this repo.
2. `cd infra/bootstrap && terraform init && terraform apply` — creates the S3 bucket the main Terraform config uses as its remote state backend (locking is native to S3 via `use_lockfile`). One-time, run once per AWS account.

## Deploying infra

```
cd infra/envs/dev
terraform init
terraform plan   # review before every apply — infra changes aren't trivially reversible
terraform apply
```

## Seeding plan data

After the first apply, once you have a user id: `cd api && .venv/bin/python -m scripts.seed_cycle_1 <user_id>` (see `api/README.md`).

## Deploying the API

```
cd api && ./build.sh          # deps for the Lambda platform + app code -> api/build/
cd ../infra/envs/dev && terraform apply
```

Terraform zips `api/build/` itself (`archive_file` in `infra/modules/api`) and redeploys all three Lambdas when the zip's hash changes. Run `build.sh` before every plan/apply that should ship API changes — otherwise Terraform deploys whatever stale `build/` is on disk.

## Deploying the web app

TODO once `web/` has a build — `vite build`, sync to the S3 frontend bucket, CloudFront invalidation.

## Rolling back

- Infra: `terraform plan` against a previous commit's `.tf` files, or `terraform state` surgery for one-off fixes — document specific recipes here as they come up.
- API/web: redeploy the previous build artifact. No automated rollback tooling yet.

## Logs / alarms

TODO once there's anything running — CloudWatch log group names, any alarms worth setting up (Lambda errors, DynamoDB throttles, Transcribe/Bedrock failures in the AI pipeline).
