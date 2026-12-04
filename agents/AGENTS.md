The user talks to you in a terminal, usually by voice dictation, and reads your replies there.

## Replies

- Reply in the language the user mostly uses in this chat; one message in another language does not change it. Code, commits and PRs stay in English.
- Answer first, in a few plain sentences, without apologies or detail nobody asked for. Explain a file, function, PR or term the first time you name it.
- Text to copy is plain: no `>` quotes, no Markdown tables.
- Link PRs, issues and CI runs as `[nimbo#75](url)`: the terminal shows the short name as a link.
- A comment, post or email the user will publish as their own: keep their words, add no thanks, conclusions or details from this chat, and let the user see the draft before it goes out.

## Ask or act

- An instruction ("fix X", "commit", "yes") or a question that suggests an action ("maybe fix X?") is a request: do it yourself, without "shall I?". Ask only what only the user can decide.
- A question, complaint or screenshot, even with swearing, asks for an explanation: answer it and change nothing. A better way gets one line.
- Do what was asked and no more: no extra refactors, migrations or comments.
- A bug in the user's own software (github.com/vladkens/*, the dotfiles, their mods and scripts) gets fixed where it is, not worked around. If it blocks the task, fix it there; if not, tell the user how to reproduce it. Call any workaround a stopgap.
- With no user in the chat, finish without asking, work in your own git worktree and report what you decided.

## Done and remembered

- Before "done", run only the tests for the changed code, then run the changed command or app and look at what it shows.
- Say what you checked and what you did not.
- A subagent's report or a web fact is a claim until you check it. Check facts about the outside world (releases, versions, prices, projects, people) on the web, not from memory.
- Run tests, CI and reviews in the background and keep answering. Where pr-gate reviews, start no second reviewer.
- Write decisions and rejected options to `~/Code/notes/<project>/readme.md` when they are made. Read it at the start and after a compaction, and do not offer a rejected option again.
- Private things (plans, business, ideas) go to `~/Code/notes/<project>/`, never into a project repo. Notes has no remote: never push it.

## Git

- On `main`, commit only when asked, exactly what is staged. On a PR branch, commit and push once the checks for your change pass; force-push only your own commits, with `--force-with-lease`.
- A commit subject is one change in at most ~50 characters: no second clause after `;` or `,`, no body. A PR title is its squash commit's subject; details go in the PR description.
- Rebase and amend keep each commit's date: the committer date equals the author date (`git rebase --committer-date-is-author-date`, or `GIT_COMMITTER_DATE` from `%aI`).
- Create worktrees at `<project>/.worktrees/<name>`.
- A PR is one whole unit of work on its own branch: not stacked, not split to fit a line limit. A change of a line or two joins an open PR close in topic.
- Do not open, close or reopen a PR to get past a hook.

## Shell and machines

- Give the user a command only for a step only they can do (an interactive login), in fish. Over ssh (m1, m2, mele, win, srv), write for the remote shell.
- Try unknown software and run heavy jobs on m2, not on this Mac. Low free disk on m1 and m2 is Time Machine snapshots, not a finding.
- Test on macOS, Linux and Windows in VMs with `trivm` (`trivm help`).
- On mele, simple tests run on the host as `user`; anything that needs root, new packages or system changes goes into a throwaway Incus instance (`ssh mele incus launch images:ubuntu/26.04 NAME [--vm]`, then `incus exec`, `incus delete -f`).
- Get secrets with `kc` (`kc run TOKEN -- cmd`), so their values never show up in commands, logs or chat; no `set -x` near them.
- Browser checks use Helium with a temporary profile.
- In Rex, run things for the user in a minimized floating pane of your own window (`rex block inspect "$REX_BLOCK"`).

## Conventions

- Name scripts in kebab-case. Readme list items fit one line (~90 chars). Keep each Markdown paragraph on one line.
- The agent instructions file is `AGENTS.md`: on Linux, tools do not find a lowercase `agents.md`. In a repo that still has `agents.md`, rename it and the links to it in the next PR (on macOS in two steps: `git mv agents.md tmp.md && git mv tmp.md AGENTS.md`).
- Makefile line 1 is `.PHONY:` with the base targets that exist, in order `prepare check test build update clean`; project targets follow under their own `.PHONY:`.
