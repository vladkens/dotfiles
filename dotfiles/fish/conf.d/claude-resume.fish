# Rex restores a pane's layout and folder, not the program in it. ~/.claude/rex-resume.sh records
# the Claude session of each Rex pane; a pane whose shell starts while its record is left, which
# happens when Rex restores it, resumes that session. Claude exiting back to this shell drops it.

if not status is-interactive; or not set -q REX_BLOCK
    return
end

set -g __claude_rex_record ~/.local/state/claude-rex/(string replace -- block: '' $REX_BLOCK)

function claude --wraps claude --description 'Claude Code; drops the Rex pane record on exit'
    command claude $argv
    set -l code $status
    rm -f $__claude_rex_record
    return $code
end

function __claude_rex_resume --on-event fish_prompt
    functions -e __claude_rex_resume
    test -f $__claude_rex_record; or return
    set -l record (cat $__claude_rex_record)
    rm -f $__claude_rex_record
    # --resume finds a session from any folder; if the recorded one is gone, stay where Rex restored
    test -d $record[2]; and cd $record[2]
    claude --resume $record[1]
end
