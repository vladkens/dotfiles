#!/bin/sh
# CwdChanged and PostToolUse (Bash) hook: tells the terminal the agent's folder (OSC 7), so a new
# pane opens there. When a cd leaves the project, Claude Code moves the agent back and fires no
# CwdChanged; the Bash result then says "Shell cwd was reset to", and the hook reports the folder.
# A hook has no terminal of its own, so this writes to the tty of the nearest ancestor that has one.

input=$(cat)
event=$(printf '%s' "$input" | jq -r '.hook_event_name')
dir=$(printf '%s' "$input" | jq -r '
  if .hook_event_name == "PostToolUse" then
    if (.tool_response | tostring | contains("Shell cwd was reset to")) then .cwd else empty end
  else .new_cwd end
  | @uri | gsub("%2F"; "/")')
[ -n "$dir" ] || exit 0

# The CwdChanged for the folder left behind fires at the same moment: report the reset after it.
[ "$event" = PostToolUse ] && sleep 0.5

pid=$PPID
while [ "${pid:-0}" -gt 1 ]; do
  tty=$(ps -o tty= -p "$pid" | tr -d ' ')
  case $tty in
    '' | '?' | '??') pid=$(ps -o ppid= -p "$pid" | tr -d ' ') ;;
    *) printf '\033]7;file://%s%s\033\\' "$(hostname)" "$dir" > "/dev/$tty" 2>/dev/null; break ;;
  esac
done
exit 0
