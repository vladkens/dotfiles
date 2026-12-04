---
name: first-release
description: Prepare a project's first public release the way vladkens' other repos are set up - repo settings, About and topics, a logo, a product readme, a short help, the Homebrew tap, CI, the release PR and the checks after it. Use when the user asks to prepare, set up or ship a project's first release, or to make a new repo ready to publish, not for later releases.
---

# First release

Every new repo gets the same set of steps before and around its first release. Do all that apply
without being reminded, in this order. Check each step's current state against this skill first
(`gh repo view --json description,repositoryTopics`, the tap, `gh secret list`, crates.io): a step
already done is reported as done, not as a to-do. At the end, list all nine steps: done, skipped
(with why), or only the user can do.

Copy, don't invent: the standard is what the sibling repos already do. Before writing anything,
read the closest siblings (`lodka`, `macmon` for a CLI on Homebrew; `awake` for an app; `nimbo`,
`shipo`, `wavo` for crates) and match them; a difference needs a reason the project forces.

Text written to the repo, its PRs and issues links each of the user's own projects it names
(github.com/vladkens/*) at its first mention, `[lodka](https://github.com/vladkens/lodka)`, so the
projects cross-reference each other.

## 1. Repo settings

- Add the repo to `REPOS` in `~/Code/dotfiles/scripts/gh-repo-setup.py` with the CI jobs every PR
  runs (usually `["test"]`), then run it for the repo: a dry run, then `--apply`. It sets squash
  merges titled by the PR (a release commit must be titled `release: vX.Y.Z (#N)`), the rules on
  main and on release tags, Dependabot alerts and the rest.
- Edit only the working tree of dotfiles; commit there only when asked.

## 2. About and topics

- The description sells in one sentence: what the user gets and how, concrete, no emoji, about
  100–180 characters; the readme's first paragraph says the same. Compare wavo's and shipo's.
- Up to 20 topics: the platform, the category, the technology, the use cases and the alternatives'
  usual tags (see macmon's, wavo's, shipo's). Homepage: crates.io or docs.rs for a library, else
  empty.
- `gh repo edit vladkens/<repo> --description "..." --add-topic a,b,c`.

## 3. Logo

- Drawn by Codex as lodka's was: read `docs/plans/completed/20261130-logo.md` in lodka and
  `docs/brand/prompts.md` in nimbo. A brief naming the siblings as the family's style, six ideas
  with two variants each, each idea its own `codex exec --skip-git-repo-check -s workspace-write
  -C <folder> -i <ref> ...` with the prompt on stdin (`-i` takes every following value), the
  siblings' logos attached.
- Show the user sheets of all headers on white and on #0d1117 and the marks at 32 px, with your
  pick and why; the user chooses.
- The chosen one: `docs/brand/header.png` (1200 px wide) and `docs/brand/mark.png` (512×512),
  real transparency, `pngquant --quality 70-90`; the plan with the brief and the ideas in
  `docs/plans/completed/<date>-logo.md`; all drafts in `~/Code/notes/<project>/media/`.
- Codex out of usage: say when it resets; a mark can be cut from the chosen header meanwhile.

## 4. Product readme

The shape of lodka's readme, kept short: a person reads it in a minute.

- `<div align="center">`: the header image at `width="600"`, a bold tagline of one line (at most
  ~60 characters: what it is and for whom, as lodka's "A fast, open Docker Desktop alternative
  for Apple silicon Macs"), and the badges as the siblings have them (badges.ws: the release or
  crate version, the license, buy me a coffee or follow @uid127).
- Two or three lines of what it is and for whom, then a code block: the install and two commands.
- `## 🌟 Features`: emoji bullets, each one line on GitHub (~90 characters), the three or four
  most important phrases in bold (`**Buttons by name** on all three systems`), not more. Then a
  `Requires` line.
- `## 📥 Installation` (Homebrew first, then crates or the sources), `## 🚀 Usage` (one short code
  block and a line pointing at the help), sections the product needs (systems, speed, a library),
  `## ⚖️ Compared to <alternatives>` or `## 🔍 See also`.
- The fixed tail, word for word as the siblings: `## 🤝 Contributing` ("Pull requests are welcome,
  including ones made with agents: point yours at [AGENTS.md](AGENTS.md)."), `## 📝 License`
  ("Distributed under the [MIT License](LICENSE)."). No "How it's made" section.
- Details go to the help or `docs/`, not the readme. When a rewrite cuts a section (a comparison,
  a benchmark), move it to `docs/` and link it, so nothing is lost.

## 5. A short help

As lodka#21 and trivm#26: `<tool> help` prints the version line, the usage, the commands a line
each and the readme's link, within 80 columns and about 30 lines. A CLI that agents drive keeps
its details per command (`<tool> help <command>`). A unit test checks that every line of the help
fits 80 columns.

## 6. Homebrew (a CLI or an app)

- A placeholder in vladkens/homebrew-tap before the release: `<project>.rb` (or
  `Casks/<app>.rb`) at version 0.0.0 with a zero sha256, laid out as macmon.rb and lodka.rb,
  `brew style` clean but for the notes macmon.rb has too. PR titled `<project>: a formula, its
  archive set by the first release`; it must be merged before the release, as `homebrew-bump`
  only updates a formula that exists.
- The repo's `HOMEBREW_REPO_TOKEN` secret: only the user sets it, in their own terminal
  (`gh secret set HOMEBREW_REPO_TOKEN -R vladkens/<repo>`); a secret never passes through the chat.

## 7. CI

- The siblings' `main.yml` as it is: `test`, `build` (vladkens/actions `rust-build`) and `publish`
  (`rust-publish`, `homebrew-bump`). No crate wanted: `crates: false` in `rust-build` and
  `rust-publish`, as awake and clankr; a crate: its first version published by hand, then its
  Trusted Publisher set to `main.yml`.
- Any workflow change lands in its own PR before the release PR: `GITHUB_TOKEN` can't tag a
  commit whose `.github/workflows` differs from main.

## 8. The release PR

- Made by the git-changelog skill. The readme and the logo may ride in it. CI on the PR runs
  release-check and builds the archive.

## 9. After the merge

- The run's `publish` passed; the GitHub release has the archive and the notes; the tap's formula
  has the version and the archive's sha256; `brew install vladkens/tap/<project>` and
  `<project> --version` work on this Mac; the readme's version badge shows it.
- The social preview: make it with the gh-social-preview skill; only the user uploads it
  (Settings → General → Social preview, no API).
- `~/Code/notes/<project>/readme.md`: the state, what's next, the decisions. The announcement is
  planned with the promo skill; the user picks the channels.
