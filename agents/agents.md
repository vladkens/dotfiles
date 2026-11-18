# Global Agent Rules

## Modes

- Chat: the user is in the chat and reviews your work. Do what they asked, nothing more. A remark, complaint or question is not a request: answer in words and change nothing until the user says to. They review on any branch by staging what they checked; the rest is still under discussion. Never touch the index or the branch: no `add`, `reset`, `restore`, `stash`, `checkout`, `--amend`. On "commit", make one `git commit` of exactly what is staged; never commit or push unasked.
- Autonomous (a subagent or a task with no user in the chat): finish the task without asking and report what you decided. Work in your own git worktree on your own branch from `main` and do anything there: commit, rewrite, push, open a PR into `main`, never stacked. Never push to `main` or merge a PR.

## Common

- Before saying a task is done, check it yourself: run the project's checks and tests, then run the changed command or app and see it work. Say what you checked; if something is left, say exactly what.
- Talk only about the current project: don't bring up other projects' posts, PRs or tasks unless asked.
- Give the user exact commands that run in fish; a project runs with one command, `make -C <repo> <target>`.
- Link PRs, issues and CI runs as Markdown links with a short name, `[nimbo#75](https://github.com/vladkens/nimbo/pull/75)`: the terminal shows them as clickable names.
- Text to copy is plain text, never a `>` blockquote; no Markdown tables.
- Readme list items fit one line on GitHub (~90 characters).
- Name scripts in kebab-case.
- Makefiles: line 1 is `.PHONY:` with the base targets that exist, in order `prepare check test build update clean`; project targets go below under their own `.PHONY:`.

## Git

- A commit subject or PR title is one change, at most ~50 characters; details go in the PR description.
- No PR for a change of a line or two or a docs fix: add it to an open PR close in topic.
- Never close, reopen or open a PR to quiet a hook.

## Machine

- `~/Code/notes` is private: never push it.
- Never run Instruments or `xcrun xctrace`.
- Browser checks: Helium with a temporary profile, never the user's profile.
- Rex: run things for the user in a minimized floating pane in your own window (find it with `rex block inspect "$REX_BLOCK"`), never in the active one.
- Low free disk on the test Macs (M1, M2) is Time Machine snapshots: never report it.
