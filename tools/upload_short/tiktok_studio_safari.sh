#!/usr/bin/env bash
# TikTok Studio upload via Safari + cliclick (no API video.publish, no proxy changes).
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
open -g -a Safari "https://www.tiktok.com/tiktokstudio/upload"
sleep 5

# Centre of main content; tune if Studio layout shifts.
"${CLICLICK}" c:640,400
sleep 1
osascript <<APPLE
tell application "System Events"
  keystroke "g" using {command down, shift down}
  delay 0.8
end tell
APPLE
sleep 0.6
printf '%s' "$VIDEO" | pbcopy
osascript <<APPLE
tell application "System Events"
  keystroke "v" using command down
  delay 0.3
  keystroke return
  delay 0.3
  keystroke return
end tell
APPLE
sleep 25

"${CLICLICK}" c:640,580
sleep 0.5
"${CLICLICK}" kd:cmd kd:v ku:v ku:cmd
sleep 1
# Post
"${CLICLICK}" c:900,780
echo "studio-sequence-sent"