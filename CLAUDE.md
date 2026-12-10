# Audio Multitool: notes for AI sessions

The owner's user-level rules (`~/.claude/CLAUDE.md`) apply; this file only adds project specifics.
`AGENTS.md` holds the same project rules for Codex plus the general rules it can't read elsewhere: keep the project
rules in both files aligned.

- **Read `ARCHITECTURE.md` first; read `docs/` only when relevant** (its section 17 says which file holds what).
  Update ARCHITECTURE.md in the same commit as any change it describes; keep it about 300 lines, long material in `docs/`.
- **Effort in this project:** features and fixes are high; work touching safety checks, `OutputGuard`, the owner's
  files or many parts, or hard bugs, is xhigh. Mention effort only when a task needs a level other than medium.
- **Handoff prompts** start with this line: "HANDOFF: do this task yourself; do not hand it off again." A task that
  arrives with that line is never handed off again; if it truly goes beyond you, do what you safely can and say plainly
  what is left.
- **Versions:** code changes bump `core/__init__.py` `__version__` by the rules at the top of `CHANGELOG.md`, with a
  CHANGELOG entry. Doc-only changes keep the version and need no entry. Commit messages start with the current version.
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
