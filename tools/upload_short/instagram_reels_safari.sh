#!/usr/bin/env bash
# Instagram Reel upload via Safari + cliclick (no Graph API token, no localhost OAuth).
set -euo pipefail
VIDEO="${1:?mp4 path}"
CAPTION="${2:?caption text}"
CLICLICK="${HOME}/.local/bin/cliclick"

if [[ ! -f "$VIDEO" ]]; then
  echo "missing video: $VIDEO" >&2
  exit 2
fi
if [[ ! -x "$CLICLICK" ]]; then
  echo "install cliclick to ~/.local/bin/cliclick" >&2
  exit 2
fi

printf '%s' "$CAPTION" | pbcopy
open -g -a Safari "https://www.instagram.com/create/select/"
sleep 6

# Open file picker via "Select from computer" hot area (centre-left of create dialog).
"${CLICLICK}" c:520,420
sleep 1.2
osascript <<'APPLE'
tell application "System Events"
  keystroke "g" using {command down, shift down}
  delay 0.9
end tell
APPLE
sleep 0.5
printf '%s' "$VIDEO" | pbcopy
osascript <<'APPLE'
tell application "System Events"
  keystroke "v" using command down
  delay 0.35
  keystroke return
  delay 0.35
  keystroke return
end tell
APPLE
sleep 35

# Next through trim/cover if shown (centre primary).
"${CLICLICK}" c:640,720
sleep 2
"${CLICLICK}" c:640,720
sleep 2

# Caption field (right column).
"${CLICLICK}" c:900,360
sleep 0.6
"${CLICLICK}" kd:cmd kd:a ku:a ku:cmd
sleep 0.3
"${CLICLICK}" kd:cmd kd:v ku:v ku:cmd
sleep 1.5

# Share / Поделиться
"${CLICLICK}" c:920,780
sleep 12
echo "instagram-reel-sequence-sent"