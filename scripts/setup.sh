#!/usr/bin/env bash
# Sets up a new computer (macOS or Linux/WSL): run it once after cloning, and
# again whenever dependencies change. Everything goes inside this repo
# (.tools/, api/.venv, web/node_modules); nothing is installed globally.
set -euo pipefail

UV_VERSION=0.14.0
NODE_VERSION=22.24.0
TERRAFORM_VERSION=1.17.3 # keep in step with .github/workflows/deploy.yml

cd "$(dirname "$0")/.."
source scripts/env.sh
mkdir -p "$TOOLS/bin"

case "$(uname -s)-$(uname -m)" in
  Darwin-arm64)              uv=aarch64-apple-darwin      node=darwin-arm64 tf=darwin_arm64 ;;
  Darwin-x86_64)             uv=x86_64-apple-darwin       node=darwin-x64   tf=darwin_amd64 ;;
  Linux-x86_64)              uv=x86_64-unknown-linux-gnu  node=linux-x64    tf=linux_amd64 ;;
  Linux-aarch64|Linux-arm64) uv=aarch64-unknown-linux-gnu node=linux-arm64  tf=linux_arm64 ;;
  *) echo "Unsupported computer: $(uname -sm). On Windows, use WSL." >&2; exit 1 ;;
esac

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

sha256() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }

# fetch <file url> <checksums url> -> $tmp/<file>, or stop if the checksum is wrong
fetch() {
  local name=${1##*/} want
  curl -fsSL --retry 3 "$1" -o "$tmp/$name"
  want=$(curl -fsSL --retry 3 "$2" | awk -v f="$name" '$2 == f || $2 == "*" f { print $1 }')
  if [ -z "$want" ] || [ "$(sha256 "$tmp/$name")" != "$want" ]; then
    echo "Checksum mismatch for $name" >&2
    exit 1
  fi
}

if [ "$("$TOOLS/bin/uv" --version 2>/dev/null | cut -d' ' -f2)" != "$UV_VERSION" ]; then
  echo "Installing uv $UV_VERSION"
  url=https://github.com/astral-sh/uv/releases/download/$UV_VERSION/uv-$uv.tar.gz
  fetch "$url" "$url.sha256"
  tar xzf "$tmp/uv-$uv.tar.gz" -C "$TOOLS/bin" --strip-components 1
fi

if [ "$("$TOOLS/node/bin/node" --version 2>/dev/null)" != "v$NODE_VERSION" ]; then
  echo "Installing Node $NODE_VERSION"
  url=https://nodejs.org/dist/v$NODE_VERSION
  fetch "$url/node-v$NODE_VERSION-$node.tar.gz" "$url/SHASUMS256.txt"
  rm -rf "$TOOLS/node" && mkdir "$TOOLS/node"
  tar xzf "$tmp/node-v$NODE_VERSION-$node.tar.gz" -C "$TOOLS/node" --strip-components 1
fi

if ! "$TOOLS/bin/terraform" version 2>/dev/null | grep -q "v$TERRAFORM_VERSION\$"; then
  echo "Installing Terraform $TERRAFORM_VERSION"
  url=https://releases.hashicorp.com/terraform/$TERRAFORM_VERSION
  fetch "$url/terraform_${TERRAFORM_VERSION}_$tf.zip" "$url/terraform_${TERRAFORM_VERSION}_SHA256SUMS"
  uv run --no-project --python 3.12 python -m zipfile -e "$tmp/terraform_${TERRAFORM_VERSION}_$tf.zip" "$tmp/tf"
  install -m 755 "$tmp/tf/terraform" "$TOOLS/bin/terraform"
fi

echo "Installing API dependencies"
(cd api && { [ -x .venv/bin/python ] || uv venv -q .venv --python 3.12; } &&
  uv pip install -q -r requirements-dev.txt --python .venv/bin/python)

echo "Installing web dependencies"
(cd web && npm ci --no-audit --no-fund --loglevel=error)

cat <<'DONE'

Ready. In each new terminal, first run:

  source scripts/env.sh

Then, for example:
  cd web && npm run dev                      the app, using the live API
  cd web && npm test                         web tests
  cd web && npm run e2e                      browser tests (needs Chrome)
  cd api && .venv/bin/python -m pytest       API tests

Deploying doesn't need a computer at all: see docs/runbook.md.
DONE
