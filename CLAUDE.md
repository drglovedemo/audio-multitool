# Audio Multitool: notes for AI sessions

The owner's user-level rules (`~/.claude/CLAUDE.md`) apply; this file only adds project specifics.
`AGENTS.md` holds the same project rules for Codex plus the general rules it can't read elsewhere: keep the project
rules in both files aligned.

- **Read `ARCHITECTURE.md` first; read `docs/` only when relevant** (its section 17 says which file holds what).
- **Effort:** the user-level levels apply; in this project anything touching `OutputGuard` or the owner's files is xhigh.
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
- **Design:** follow ARCHITECTURE.md section 11 (details in `docs/design.md`).
- **Line endings LF.** Python's `write_text` on Windows writes CRLF: write bytes instead.
- **Tests:** Mac `.venv/bin/python -m pytest -q`; Windows `.\.venv\Scripts\python.exe -m pytest -q` (about a minute).
  Known results and limitations: `docs/tests.md`. A hanging test usually means a modal dialog opened in the hidden window.
- **Windows/Mac differences** live in `core/system.py` (ARCHITECTURE.md section 15, `docs/platforms.md`); don't break
  Windows when changing them.
- **Git (intentionally stricter than the user-level rule):** each finished change on its own new `codex/` branch,
  pushed. Merge into `main` (`--no-ff`) and push without asking only once **GitHub's Windows and macOS tests pass** on
  the branch (they also cover the Mac); never merge a red run. Doc-only changes skip the local test run and merge
  without waiting for GitHub (owner's instructions, 7 December 2026).
- **Redesign (owner's instructions, 11 December 2026):** every step of `docs/redesign-plan.md` goes on the one branch
  `codex/redesign` (each step adds its commits there and is pushed with `[skip ci]` in the commit message, so GitHub runs
  nothing; the local full test run is the check per step). **Nothing of it is merged into `main` until the owner says the
  whole redesign is done**; then one normal push runs GitHub's Windows and macOS tests once, and the merge waits for them.
- **Releases (owner's instructions, 11 December 2026, changed the same day):** merging into `main` makes **no** release.
  Release only when the owner says "release", with `python packager/release.py <build-run-id>` using `main`'s newest
  green Build apps run (steps and rules: `docs/packaging.md`, "Releases"; read it before releasing). Between releases
  all changes share **one upcoming version**: the first code change after a release raises the version and starts its
  CHANGELOG entry, later ones add lines to that entry (and raise the number only for a bigger step). When `main` holds
  an unreleased version at the end of a turn, offer "Release now" as the next step. Wait for CI with one background
  `gh run watch`; small changes: only the affected tests + a look. Doc-only changes never need a release.
- **Release hold for the translation (owner's decision, 11 December 2026):** no release, and no "Release now" offer,
  until every translation session in `docs/translation.md` section 6 is done (all pages in Spanish). Until then each
  session adds its lines to the unreleased v.8.4.0 CHANGELOG entry and keeps the version at 8.4.0.
- **Translation branch (owner's instructions, 12 December 2026; sessions 1 and 2 are already green, merged and unreleased):**
  the remaining translation sessions (3 to 6 in `docs/translation.md` section 6) all go on the one branch
  `codex/translation`; each session adds its commits there, pushed with `[skip ci]` in the commit message, so GitHub runs
  nothing; the local test run is the check per session. **Nothing of it is merged into `main` until every session is
  done**; then one normal push runs GitHub's Windows and macOS tests once, and the merge waits for them (never merge a
  red run). This replaces "merges as usual once GitHub's tests pass" for each session.
  Sessions 3 to 6 were all finished on 12 December 2026: this branch gets its one normal push; once it is merged
  (GitHub green), this rule and the release hold above are over.
