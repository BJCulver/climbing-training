# Runbook

The dev stack runs in one AWS account (us-east-1). GitHub deploys it, so no particular computer is needed.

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

**Claude.** The Lambdas call Anthropic's API without an API key.

1. In the [Claude Console](https://platform.claude.com), add a little credit and leave auto-reload off.
2. Let this AWS account issue identity tokens, and get its issuer URL:
   ```
   aws iam enable-outbound-web-identity-federation
   aws iam get-outbound-web-identity-federation-info
   ```
3. On the Console's [Workload identity](https://platform.claude.com/keys/workload-identity) page, choose Connect workload > AWS. Use that issuer URL, audience `https://api.anthropic.com`, and only the default workspace. Make one rule per role, since a rule takes one exact role: `arn:aws:iam::<account id>:role/climbing-dev-api-lambda` (typed notes) and `.../climbing-dev-extract-lambda` (voice memos). Both can share a service account. The wizard's test command only works from inside the Lambdas, so skip it.
4. Put the IDs in `infra/envs/dev/claude.auto.tfvars`, merge, and deploy from a computer (this changes permissions, so GitHub's deploy can't do it the first time).

If drafts come back "couldn't read this automatically", the reason is in the function's log; for sign-in problems, see the History tab on the Workload identity page.

**Cloudflare.**

1. Create a free account, open Workers & Pages once, and note your `workers.dev` subdomain and account ID.
2. Create an API token from the "Edit Cloudflare Workers" template.
3. Add `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` as repository secrets on GitHub.
4. Set `web_origin` in `infra/envs/dev/web.auto.tfvars` to `https://climbing-training.<subdomain>.workers.dev`, merge, and deploy.

## Writing to the live tables from a computer

The scripts below use the live tables by default. First sign in to AWS and export credentials (the first two commands under [Deploying](#deploying)), and make sure `api/.env` doesn't set `AWS_ENDPOINT_URL_DYNAMODB`.

**Plan data for a user:** `cd api && .venv/bin/python -m scripts.seed_cycle_1 <user_id>`. Safe to run again.

**Guest account.** `guest@example.com` has a public password (in the README), and its `users` item has `read_only: true`. Its data doesn't move with the calendar, so refresh it now and then. Set the password last: until the data script has run, the account isn't read-only.

1. Delete the `guest@example.com` sign-in account in Cognito. Its old data stays in the tables, unused.
2. Create it again without a permanent password: `aws cognito-idp admin-create-user --message-action SUPPRESS ...`, and note its `sub`.
3. Fill it and make it read-only: `cd api && .venv/bin/python -m scripts.seed_demo <sub>`
4. Set the README's password: `aws cognito-idp admin-set-user-password --permanent ...`

## Rolling back

Revert the commit on `main` and deploy again.

## Logs

Each function logs to CloudWatch in us-east-1:

```
aws logs tail /aws/lambda/climbing-dev-api --since 1h               # the API, and typed notes
aws logs tail /aws/lambda/climbing-dev-api --since 1h --filter-pattern '"Client error"'   # the web app
aws logs tail /aws/lambda/climbing-dev-start-transcribe --since 1h  # a voice memo arriving
aws logs tail /aws/lambda/climbing-dev-extract --since 1h           # its transcript being read
```

Logs are kept for 90 days.

## Alerts

`infra/modules/alerts` sends an email when:

- `api-failing`: the API answered with a server error.
- `start-transcribe-failing`, `extract-failing`: a voice note's background step crashed or timed out.
- `web-app-failing`: something broke in the web app, in someone's browser.
- `guest-check-failing`: a scheduled visit as the guest failed, or stopped running (below).
- `drafts-failing`: a note couldn't be turned into a draft. The note is saved, but Claude, Transcribe or the sign-in to Claude needs a look.

Each email says which log to read. Several failures within a few minutes send one email.

To get the emails, subscribe an address once, then click the link AWS sends. It's done by hand to keep the address out of this public repo:

```
aws sns subscribe --region us-east-1 --protocol email --notification-endpoint <address> \
  --topic-arn "$(cd infra/envs/dev && terraform output -raw alerts_topic_arn)"
```

To test it: `aws cloudwatch set-alarm-state --region us-east-1 --alarm-name climbing-dev-drafts-failing --state-value ALARM --state-reason test`

- **Don't click the unsubscribe link** at the bottom of an alert email: one click turns the alerts off, with no warning here.
- **To check who's signed up:** `aws sns list-subscriptions --region us-east-1`. A `SubscriptionArn` of `PendingConfirmation` means the link hasn't been clicked. The topic's own count can lag by a minute or so.

## Spending alert

`infra/account` emails the same address when this month's AWS cost passes $2.50, passes $5, or is on course to pass $5. It's a warning, not a cap, and AWS's cost figures run up to a day behind. It doesn't cover Claude, which Anthropic bills separately: set a spend limit in the [Claude Console](https://platform.claude.com).

To change it, edit `infra/account/main.tf`, then from a computer: `infra/configure.sh account && cd infra/account && terraform init -backend-config=backend.hcl && terraform apply`

## Guest check

Every six hours, CloudWatch Synthetics opens the live site in a real browser, signs in as the guest, reads the history, and checks that saving a session is refused (`infra/modules/guest-check`). It notices what the other alarms can't: nobody being able to get in.

- **When it fails:** CloudWatch > Synthetics canaries > `climbing-dev-guest` shows which step, the error and a screenshot (kept 30 days). `npm run check:live` in `web/` runs the same steps from a computer.
- **When the sign-in page, the guest password, or the History and Log screens change:** run `npm run check:live` after deploying, and update `canary/check.mjs` if it needs it. Changes to the check are applied from a computer, not by the `deploy` workflow.
- **AWS retires old runtimes.** When it emails about `runtime_version`, move to the newest one listed by `aws synthetics describe-runtime-versions`.

## Restoring data

Every table can be restored to any second in the last 35 days, starting from when backups were turned on. A restore makes a **new** table and leaves the original alone:

```
aws dynamodb restore-table-to-point-in-time --region us-east-1 \
  --source-table-name climbing-dev-sessions --target-table-name climbing-dev-sessions-restored \
  --restore-date-time 2027-01-15T18:00:00Z
```

Check the restored table, copy the items you need back into the original, then delete the restored one.
