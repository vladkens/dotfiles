function c --description 'Start Claude Code in a ~/Code project: c [project] [claude args]'
    set -l query
    if set -q argv[1]; and not string match -q -- '-*' $argv[1]
        set query $argv[1]
        set -e argv[1]
    end

    # A path under ~/Code opens at once; a part of a name is picked, automatically when only one matches.
    set -l project $query
    if test -z "$query"; or not test -d ~/Code/$query
        set project (__c_projects | fzf --exact --height 40% --reverse --select-1 --query "$query")
        or return
    end

    cd ~/Code/$project; and claude $argv
end

# ~/Code itself as "." and its projects, the one with the latest Claude session first
function __c_projects
    for dir in ~/Code ~/Code/*/ ~/Code/work/*/
        set dir (path normalize -- $dir)
        # Claude Code keeps a folder's sessions under its path with every other character turned into "-"
        set -l sessions ~/.claude/projects/(string replace -ra '[^A-Za-z0-9]' - -- $dir)
        set -l name (string replace -- ~/Code/ '' $dir)
        test $dir = ~/Code; and set name .
        printf '%s\t%s\n' (path mtime -- $sessions; or echo 0) $name
    end | sort -rn | cut -f2
end
