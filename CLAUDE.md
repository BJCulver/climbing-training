# Working in this repo

A personal climbing log and training plan: React PWA (`web/`), FastAPI on Lambda with DynamoDB (`api/`), Terraform (`infra/`). Start with `README.md`, `docs/architecture.md` and the decision records in `docs/decisions/`.

## Setup and checks

- `scripts/setup.sh` installs everything inside the repo; `source scripts/env.sh` puts it on PATH. Don't install Python packages globally.
- API, from `api/`: `.venv/bin/python -m pytest`, `.venv/bin/ruff check app tests scripts`, `.venv/bin/ruff format --check app tests scripts`.
- Web, from `web/`: `npm test`, `npm run lint`, `npm run build`, `npm run e2e`.
- Terraform: `terraform fmt -check -recursive infra`, and `terraform validate` in `infra/envs/dev`. CI doesn't run these.

## Making changes

- It was built fast (see the README), so check docs against the code and fix whichever is wrong.
- Update docs in the same pull request as the change: system or data flow in `README.md` (diagram) and `docs/architecture.md`; tables and fields in `docs/data-model.md`; setup, deploys and operations in `docs/runbook.md`; commands and layout in `api/README.md` and `web/README.md`.
- Keep `README.md` short; put detail in `docs/` and link to it.
- Work on a branch and open a small pull request that says what was verified and what wasn't.
- Record a decision that's costly to reverse as a new file in `docs/decisions/`; mark the one it replaces.
- Colors come from the variables in `web/src/index.css`, so light and dark mode both stay readable.
- Deploys go through the `deploy` workflow and wait for approval. New AWS resources and permission changes are applied from a computer instead. See `docs/runbook.md`.

## This repo is public

Never commit personal notes, planning conversations, health details, credentials or AWS account IDs. Real training data belongs in the app; `api/scripts/seed_demo.py` makes example data.
