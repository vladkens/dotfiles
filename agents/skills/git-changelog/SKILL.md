---
name: git-changelog
description: Write user-facing changelog.md entries from Git history and open the release PR for a v-prefixed release. Use when the user asks to prepare a release or its release PR, or to create, update or backfill a changelog or release notes.
---

# Changelog and release PR

CI builds each GitHub release's notes from `changelog.md` with awk, so the format below must be exact.

## Collect

Run the bundled script from the project root:

```bash
<skill-dir>/scripts/collect-git-info.py
```

It prints `REPO=owner/repo`, then one `=== vX.Y.Z | date | prev=vA.B.C ===` block for every tag that has no entry in `changelog.md`, and an `UNRELEASED` block for commits after the latest tag. Each line is `COMMIT | sha | github_username_or_empty | subject`; the usernames are already resolved, so make no extra `gh` or `git` calls for authors.

Write an entry for every block it prints. `UNRELEASED` is the new version: the one the user gave (add the `v`), else the manifest's (`Cargo.toml`, `package.json`, `pyproject.toml`) if newer than the latest tag, else ask; if `changelog.md` already has it, update that entry. With no `===` block, every tag has its entry: say so.

## Write the entry

An entry describes the net user-visible difference between the previous release and this one. Commits are evidence, not one item each.

- Describe only the final behavior. When a later commit in the range fixes, reverts or refines an earlier one, fold it into one item. A `### Fixes` item fixes a problem the previous release had.
- Check each item against the previous tag (`git show <prev_tag>:<path>`, its readme or help): "added" means it was not there before. Ask about a user-visible change you are unsure of; never drop it silently.

Include new features (commands, flags, options, UI, outputs, endpoints, install methods, platforms, public APIs, optional backends), user-facing bug fixes, breaking changes and removals, and performance a user would notice.

Leave out CI and build changes, refactoring, tests, formatting, internal tooling, dependency bumps without a visible effect, and readme wording, badges or sponsor links. Telemetry is not a feature: mention it only when users need to know, with the opt-out under Improvements or Docs. When a release has nothing else, its dependency, data or compatibility updates go under `### Maintenance`. `### Docs` is only for a substantial new document users need on its own, such as a migration guide. If nothing user-facing or release-worthy is found, say so and ask the user what to include.

Sections, in this order and only those with items: `### Breaking Changes`, `### Features`, `### Fixes`, `### Improvements`, `### Maintenance`, `### Docs`. Never a flat list without a section.

Items are plain English in the past tense ("Added", "Fixed", "Improved", "Removed"), with no implementation details. Append the `#NNN` from the commit subject: `- Added the --interval flag (#16)`. Credit a non-empty username that is not the repository owner from `REPO=` (case-insensitive): `(#12, by @someone)`. No Contributors section.

## Format

```markdown
## v0.7.0 – 2026-04-01

### Features

- Added the `--interval` flag to control the refresh rate (#16)
- Added GPU temperature display (#12, by @contributor1)

### Fixes

- Fixed wrong memory usage on M3 chips (#19)

**Full Changelog**: https://github.com/vladkens/macmon/compare/v0.6.1...v0.7.0

---

## v0.6.1 – 2025-06-02
```

- The file is `changelog.md`, in English, newest release first; backfilled versions go in their place by version.
- The header dash is an en dash (–). The date is the tag's date (`git log -1 --format=%as vX.Y.Z`); an untagged new version gets today's date, updated when its entry changes.
- The compare link uses three dots; with no previous tag it is `.../commits/vX.Y.Z`; with a non-GitHub remote there is none.
- One blank line around each `---` between releases, and no `---` after the last one.

## Release PR

- Branch `release/vX.Y.Z`, titled `release: vX.Y.Z` from its first push. It changes the version in the manifest (and its lock file), `changelog.md`, and deletes the done (`[x]`) items from `docs/roadmap.md`, which lists only what is left. No workflow changes: `GITHUB_TOKEN` can't tag a commit whose `.github/workflows` differs from main.
- Give the user the PR link once its CI passes; the user merges.
- When another PR merges while the release PR is open, rebase the release branch, add the change to the entry and tell the user, so the release does not ship without it.
