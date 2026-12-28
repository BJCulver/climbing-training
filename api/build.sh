#!/usr/bin/env bash
# Builds the Lambda deployment package: app code + its runtime
# dependencies, side by side in build/. Terraform's archive_file zips
# whatever is in here (see infra/modules/api and infra/envs/dev/main.tf).
set -euo pipefail

cd "$(dirname "$0")"

rm -rf build
mkdir -p build

# Uses uv instead of pip — Lambda's runtime is manylinux x86_64, which
# may not match the machine running this script, so dependencies are
# installed for that target platform explicitly rather than whatever
# the local machine happens to be.
uv pip install -r requirements.txt --target build --python-platform x86_64-manylinux2014 \
    --python-version 3.12 --only-binary :all:

cp -r app build/

# Lambda can't save compiled files, so without these it recompiles every library
# on each cold start. unchecked-hash: Terraform's zip changes file dates, which
# would make Python ignore the usual kind.
uv run --no-project --python 3.12 python -m compileall -q -f -j 0 \
    --invalidation-mode unchecked-hash build

echo "Built build/ ($(du -sh build | cut -f1))"
