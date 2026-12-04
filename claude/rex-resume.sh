#!/bin/sh
# SessionStart hook: records which Claude session runs in this Rex pane, so the pane resumes it
# after Rex restores it (dotfiles/fish/conf.d/claude-resume.fish). Rex keeps a pane's folder,
# not the program in it. A claude that an agent starts has no terminal and is skipped.

[ -n "$REX_BLOCK" ] || exit 0
case $(ps -o tty= -p "${CLAUDE_PID:-$PPID}" | tr -d ' ') in
  '' | '?' | '??') exit 0 ;;
esac

dir="$HOME/.local/state/claude-rex"
mkdir -p "$dir"
id=$(jq -r '.session_id')
printf '%s\n%s\n' "$id" "$CLAUDE_PROJECT_DIR" > "$dir/${REX_BLOCK#block:}"
exit 0
