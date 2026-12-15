# Audio Multitool: notes for AI sessions

The owner's general rules apply (`~/.claude/CLAUDE.md` for Claude, `~/.codex/AGENTS.md` for Codex); this file only adds
project specifics. This is the **single** project rules file: Codex reads it directly and `CLAUDE.md` imports it, so edit
rules here only.

- **Read `ARCHITECTURE.md` first; read `docs/` only when relevant** (its section 17 says which file holds what).
- **Care level:** anything touching `OutputGuard` or the owner's files gets the most careful model available and an extra review before it is called done.
- **Handoff prompts** start with this line: "HANDOFF: do this task yourself; do not hand it off again." A task that
  arrives with that line is never handed off again; if it truly goes beyond you, do what you safely can and say plainly
  what is left.
- **Versions: semver since v.8.0.0** (owner's decision, 11 December 2026; 7.75 and earlier counted in hundredths).
  Code changes bump `core/__init__.py` `__version__` (`8.0.0` form) by the rules at the top of `CHANGELOG.md`, with a
  CHANGELOG entry headed `## v.8.0.1 — date`. Doc-only changes keep the version and need no entry. Commit messages
  start `v.8.0.1: …`. The app shows `v.8.0.1`; git tags stay `V8.0.1` (older updaters read only that form).
- **Ground rules** (ARCHITECTURE.md section 4): sources never changed, media/report writes through `OutputGuard`,
  no overwrites, slow work in background jobs, fast start-up.
- **Player and EQ** are built (roadmap phases 0–6). Keep `docs/player-roadmap.md` as the decision and measurement
  history; phase 7 extras only on the owner's request.
- **Design:** read `DESIGN.md` before any UI work ("Hi-fi silver", v.8.5.0; values only from `core/theme.py`).
  Check UI with hidden screenshots (`python design/shots_qt.py`), never a window on the owner's screen.
- **Line endings LF.** Python's `write_text` on Windows writes CRLF: write bytes instead.
- **Tests:** Mac `.venv/bin/python -m pytest -q`; Windows `.\.venv\Scripts\python.exe -m pytest -q` (about 3 minutes on Windows).
  Known results and limitations: `docs/tests.md`. A hanging test usually means a modal dialog opened in the hidden window.
- **Windows/Mac differences** live in `core/system.py` (ARCHITECTURE.md section 15, `docs/platforms.md`); don't break
  Windows when changing them.
- **Git (intentionally stricter than the user-level rule):** each finished change on its own new `codex/` branch,
  pushed. Merge into `main` (`--no-ff`) and push without asking only once **GitHub's Windows and macOS tests pass** on
  the branch (they also cover the Mac); never merge a red run, and list what the tests don't cover. Doc-only changes
  skip the local test run and merge without waiting for GitHub (owner's instructions, 7 December 2026).
- **Releases (owner's instructions, 11 December 2026, changed the same day):** merging into `main` makes **no** release.
  Release only when the owner says "release", with `python packager/release.py <build-run-id>` using `main`'s newest
  green Build apps run (steps and rules: `docs/packaging.md`, "Releases"; read it before releasing). Between releases
  all changes share **one upcoming version**: the first code change after a release raises the version and starts its
  CHANGELOG entry, later ones add lines to that entry (and raise the number only for a bigger step). When `main` holds
  an unreleased version at the end of a turn, offer "Release now" as the next step. Wait for CI with one background
  `gh run watch`; small changes: only the affected tests + a look. Doc-only changes never need a release.
- **Finished one-off orders (removed 12 December 2026):** the redesign branch, the translation branch and the translation
  release hold are all done, merged and released (v.8.4.0, v.8.4.1). Work now follows the normal Git and Releases rules above.
- **The repository is public on purpose** (owner's decision, 12 December 2026; GitHub's testing time is unlimited for public
  projects). Never commit secrets or personal data. Licence GPL-3.0-or-later (`LICENSE`, `THIRD-PARTY-NOTICES.md`).
- **Privacy (owner's decision, 12 December 2026, after cleaning personal data out of the history):** never write the
  owner's email address, Windows or Mac user name, full home paths (write `%USERPROFILE%\…` or `~/…` instead), computer
  or Wi-Fi names, real IP addresses, tokens or keys into tracked files, commit messages, tags or release notes. Commits
  use the GitHub no-reply address `225033606+drglovedemo@users.noreply.github.com` (set in this repo's git config):
  check `git config user.email` shows it before the first commit of a session.
