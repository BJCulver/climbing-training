# Runbook

The dev stack runs in one AWS account (us-east-1). GitHub deploys it, so no particular computer is needed. Sections marked TODO cover pieces not live yet.

## Working from a new computer

macOS, Linux, or Windows with WSL. Needs only git, curl and bash; Chrome too for the browser tests.

```
git clone https://github.com/BJCulver/climbing-training.git && cd climbing-training
scripts/setup.sh
source scripts/env.sh      # in each new terminal
```

Everything installs inside the repo folder. `cd web && npm run dev` then runs the app at http://localhost:5173 **against the live API and your real data**; to use a local API instead, see `web/.env.example`.

## Deploying

On GitHub, from any device: **Actions > deploy > Run workflow** (on `main`).

1. `plan` works out what would change and lists it in the run's summary. It stops if a table, bucket or the sign-in accounts would be deleted.
2. `api` waits for you to approve it, then applies exactly that plan and checks the API starts.
3. `web` publishes the web app to Cloudflare.

It can update the app but not create or delete AWS resources, or change permissions. When a change needs that, the run fails with `AccessDenied`; do that one deploy from a computer:

```
aws login                          # AWS CLI v2: https://aws.amazon.com/cli/
eval "$(aws configure export-credentials --format env)"   # Terraform can't read `aws login` itself
api/build.sh                       # always first, or a stale build gets deployed
infra/configure.sh dev             # rebuilds Terraform's settings files
cd infra/envs/dev
terraform init -backend-config=backend.hcl
terraform plan                     # review before every apply
terraform apply
```

## One-time setup

Already done for this account unless noted.

**State bucket.** `infra/bootstrap` created `climbing-app-tfstate-<account id>`. Its own state wasn't kept, so don't re-apply it.

**GitHub's access to AWS.** From a computer signed in with admin rights:

```
infra/configure.sh github-deploy
cd infra/github-deploy && terraform init -backend-config=backend.hcl && terraform apply
```

Then in the GitHub repo's settings: add the secret `AWS_ACCOUNT_ID`, and create the environments `production` (you as required reviewer) and `web`, both limited to the `main` branch.

**Cloudflare.**

1. Create a free account, open Workers & Pages once, and note your `workers.dev` subdomain and account ID.
2. Create an API token from the "Edit Cloudflare Workers" template.
3. Add `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` as secrets of the `web` environment on GitHub.
4. Set `web_origin` in `infra/envs/dev/web.auto.tfvars` to `https://climbing-training.<subdomain>.workers.dev`, merge, and deploy.

## Seeding plan data

After the first apply, once you have a user id: `cd api && .venv/bin/python -m scripts.seed_cycle_1 <user_id>` (see `api/README.md`).

## Rolling back

- Infra: `terraform plan` against a previous commit's `.tf` files, or `terraform state` surgery for one-off fixes — document specific recipes here as they come up.
- API/web: revert the commit on `main` and deploy again.

## Logs / alarms

TODO once there's anything running — CloudWatch log group names, any alarms worth setting up (Lambda errors, DynamoDB throttles, Transcribe/Bedrock failures in the AI pipeline).
