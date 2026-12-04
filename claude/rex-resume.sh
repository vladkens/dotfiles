#!/bin/sh
# SessionStart hook: records which Claude session runs in this Rex pane, so the pane resumes it
# after Rex restores it (dotfiles/fish/conf.d/claude-resume.fish). Rex keeps a pane's folder,
# not the program in it. A claude that an agent starts has no terminal and is skipped.

[ -n "$REX_BLOCK" ] || exit 0
case $(ps -o tty= -p "${CLAUDE_PID:-$PPID}" | tr -d ' ') in
  '' | '?' | '??') exit 0 ;;
esac

dir="$HOME/.local/state/claude-rex"
file="$dir/${REX_BLOCK#block:}"
input=$(cat)
id=$(printf '%s' "$input" | jq -r '.session_id')
folder=$CLAUDE_PROJECT_DIR

# Compact and /clear run in the same claude, but CLAUDE_PROJECT_DIR has by then followed the agent
# into a worktree that may be deleted before Rex restarts: keep the folder claude started in.
case $(printf '%s' "$input" | jq -r '.source') in
  compact | clear) [ -f "$file" ] && folder=$(sed -n 2p "$file") ;;
esac

mkdir -p "$dir"
printf '%s\n%s\n' "$id" "$folder" > "$file"
exit 0
