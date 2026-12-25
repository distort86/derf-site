#!/usr/bin/env bash
# Meta business login → OAuth for instagram-mcp-ai (run while login listens on :8723).
set -euo pipefail
STATE="${1:-}"
if [[ -z "$STATE" ]]; then
  echo "Usage: derf-ig-oauth-safari-steps.sh <state from login log> [scope]"
  echo "Start login first: npx -y instagram-mcp-ai@0.8.0 login --path fb"
  exit 1
fi
SCOPE="${2:-instagram_basic,instagram_content_publish,instagram_manage_comments,instagram_manage_insights,pages_show_list,pages_read_engagement,business_management}"
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
# shellcheck disable=SC1091
if [[ -f "${IG_ENV_FILE:-$HOME/.config/instagram-mcp-ai/.env}" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "${IG_ENV_FILE:-$HOME/.config/instagram-mcp-ai/.env}"
  set +a
fi
CLIENT_ID="${IG_APP_ID:-}"
CONFIG_ID="${META_FB_LOGIN_CONFIG_ID:-}"
if [[ -z "$CLIENT_ID" || -z "$CONFIG_ID" ]]; then
  echo "Set IG_APP_ID and META_FB_LOGIN_CONFIG_ID in ${IG_ENV_FILE:-$HOME/.config/instagram-mcp-ai/.env}" >&2
  exit 1
fi
NEXT=$(STATE="$STATE" SCOPE="$SCOPE" CLIENT_ID="$CLIENT_ID" CONFIG_ID="$CONFIG_ID" python3 -c "
import os, urllib.parse
state = os.environ['STATE']
scope = os.environ['SCOPE']
cid = os.environ['CLIENT_ID']
cfg = os.environ['CONFIG_ID']
url = (
    f'https://business.facebook.com/dialog/oauth?client_id={cid}'
    f'&config_id={cfg}&redirect_uri=http://127.0.0.1:8723/callback'
    f'&response_type=code&state={state}&scope={scope}&display=popup'
)
print(urllib.parse.quote(url, safe=''))
")
open -g "https://business.facebook.com/business/loginpage/?next=${NEXT}&login_options[0]=FB&login_options[1]=IG" || true
echo "In Safari (background): Instagram → @derf.band → permissions → must land on http://127.0.0.1:8723/callback"