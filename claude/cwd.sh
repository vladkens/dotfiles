#!/bin/sh
# CwdChanged hook: tells the terminal the agent's new folder (OSC 7), so a new pane opens there.
# A hook has no terminal of its own, so this writes to the tty of the nearest ancestor that has one.

dir=$(jq -r '.new_cwd | @uri | gsub("%2F"; "/")')
pid=$PPID
while [ "${pid:-0}" -gt 1 ]; do
  tty=$(ps -o tty= -p "$pid" | tr -d ' ')
  case $tty in
    '' | '?' | '??') pid=$(ps -o ppid= -p "$pid" | tr -d ' ') ;;
    *) printf '\033]7;file://%s%s\033\\' "$(hostname)" "$dir" > "/dev/$tty" 2>/dev/null; break ;;
  esac
done
exit 0
