#!/usr/bin/env bash
# Graph API Explorer (Safari cookies) → long-lived token in IG_ENV_FILE and upload-short.env.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
export IG_ENV_FILE="${IG_ENV_FILE:-$HOME/.config/instagram-mcp-ai/.env}"
VENV_PY="${ROOT}/brand/short-clips/.venv/bin/python"
SCRIPT="${ROOT}/brand/promo/scripts/derf-ig-pull-explorer-token.py"
if [[ -x "${VENV_PY}" ]]; then
  exec "${VENV_PY}" "${SCRIPT}" "$@"
fi
exec python3 "${SCRIPT}" "$@"