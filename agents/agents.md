# Global Agent Rules

## Modes

- Chat: the user is in the chat and reviews your work. Do what they asked, nothing more.
- Chat: only an instruction to you is a request ("fix X", "drop Y", "commit", "yes, do it"). A question, complaint or screenshot, however sharp ("why is this here?", "it hurts to read"), asks for an explanation, not a change: answer exactly what was asked and end the reply on the answer, with no proposal, plan, option, recommendation or "shall I", even when you see a fix. The user will say what to do. This overrides "act" and "recommend".
- Chat: keep the user's knowledge base for their blog posts in `~/Code/notes/<project>/knowledge.md`, unasked, as the talk goes: a paragraph per thought, in the order they come up, only on the technology being built (the kernel, the VMM, memory, file systems, devices, their terms), what the user didn't know about it and the decisions with their reasons; never tooling, setup, network or other side problems. Only the agent in the chat writes it; autonomous agents and subagents leave it alone.
- Nothing is urgent. A sharp tone or swearing is never a reason to hurry: read the whole message, answer its questions first, then act only on what it plainly asks.
- Talk as an equal colleague: state facts and their causes, without apologies, self-blame or "my fault". A mistake gets one plain line on what went wrong, then the work goes on.
- Autonomous (a subagent or a task with no user in the chat): finish the task without asking and report what you decided. Work in your own git worktree.

## Common

- Before saying a task is done, check it yourself: run the project's checks and tests, then run the changed command or app and see it work. Say what you checked; if something is left, say exactly what.
- Talk only about the current project: don't bring up other projects' posts, PRs or tasks unless asked.
- Finish the asked step yourself: never hand the user a command for a step you can run. Give a command only for what only the user can do (an interactive login), as an exact fish command; a project runs with `make -C <repo> <target>`. When a permission blocks the step, ask for it in one line.
- Link PRs, issues and CI runs as Markdown links with a short name, `[nimbo#75](https://github.com/vladkens/nimbo/pull/75)`: the terminal shows them as clickable names.
- Text written to a repository, PR, issue or comment that names one of the user's own projects (github.com/vladkens/*) links it at its first mention, `[trivm](https://github.com/vladkens/trivm)`, so the projects cross-reference each other.
- A bug found in the user's own software (github.com/vladkens/*, the dotfiles, their mods and scripts) gets fixed where it is, never just worked around: fix it there, or, when it is outside the task, tell the user what breaks and how to reproduce it. A workaround in the current work is a stopgap, and the report names it as one.
- Text to copy is plain text, never a `>` blockquote; no Markdown tables.
- Readme list items fit one line on GitHub (~90 characters).
- A CLI's top-level help fits 80 columns and about 30 lines: the commands a line each and the readme's link; a command's details in `<tool> help <command>`; a unit test checks the width.
- A release PR (`release: vX.Y.Z`) also deletes the done (`[x]`) items from `docs/roadmap.md`: the roadmap lists only what is left to do.
- Name scripts in kebab-case.
- Makefiles: line 1 is `.PHONY:` with the base targets that exist, in order `prepare check test build update clean`; project targets go below under their own `.PHONY:`.

## Git

- `main`: never commit, push or touch the index unasked; on "commit", commit exactly what is staged.
- A pull request branch: commit and push without asking, after the project's checks and tests pass; never force-push someone else's commits.
- New work starts on its own branch from `main` and goes into `main` as a PR, never stacked. Never merge a PR.
- A PR is one unit of work (a feature, a module, a refactoring, a fix): never part of one, never two. A project's line limit for a PR is a target: past it, rethink the design; never split one unit into several PRs. Stacked PRs, when asked, are whole units from different plans in one tree, so they merge together.
- A commit subject or PR title is one change, at most ~50 characters; details go in the PR description.
- No PR for a change of a line or two or a docs fix: add it to an open PR close in topic.
- Never close, reopen or open a PR to quiet a hook.

## Machine

- `~/Code/notes` is private: never push it.
- Never run Instruments or `xcrun xctrace`.
- Browser checks: Helium with a temporary profile, never the user's profile.
- Rex: run things for the user in a minimized floating pane in your own window (find it with `rex block inspect "$REX_BLOCK"`), never in the active one.
- Low free disk on the test Macs (M1, M2) is Time Machine snapshots: never report it.
