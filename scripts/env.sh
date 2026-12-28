# Puts this repo's own tools (from scripts/setup.sh) first on PATH.
# Use it with: source scripts/env.sh
REPO="$(cd "$(dirname "${BASH_SOURCE[0]:-${(%):-%x}}")/.." && pwd)"
export TOOLS="$REPO/.tools"
export PATH="$TOOLS/bin:$TOOLS/node/bin:$PATH"
export UV_PYTHON_INSTALL_DIR="$TOOLS/python" UV_PYTHON_INSTALL_BIN=0 UV_CACHE_DIR="$TOOLS/cache/uv"
export npm_config_cache="$TOOLS/cache/npm" npm_config_update_notifier=false
export TF_PLUGIN_CACHE_DIR="$TOOLS/cache/terraform"
mkdir -p "$TF_PLUGIN_CACHE_DIR"
