# Audio Multitool: notes for AI sessions

- **Read `ARCHITECTURE.md` first.** It explains how the whole app is organized and works.
  Update it in the same commit whenever a change affects anything it describes.
- The owner is not a programmer: explain things in plain language, and write changelog
  entries and UI text for a non-technical reader.
- Every change: bump `core/__init__.py` `__version__` by the rules at the top of
  `CHANGELOG.md` (+0.05 tiny fix, +0.1 feature, +1 big change), add a CHANGELOG entry, and
  start the commit message with the version (`V2.7: ...`).
- The Player and live EQ are built (roadmap phases 0–6 complete). Keep `PLAYER_ROADMAP.md`
  as the decision and measurement history; phase 7 extras require an owner request.
- Keep the ground rules in ARCHITECTURE.md section 4 (sources never changed, media/report
  writes through `OutputGuard`, no overwrites, slow work in background jobs, fast start-up).
- Files use LF line endings. Python's `write_text` on Windows writes CRLF: write bytes instead.
- Always use the project's `.venv`: Mac `.venv/bin/python -m pytest -q`; Windows
  `.\.venv\Scripts\python.exe -m pytest -q`. Allow roughly a minute on the Mac; timing varies.
  GitHub runs the offline tests on Windows and macOS for every push and pull request.
  Known results and limitations are in ARCHITECTURE.md section 12. A hanging test usually
  means a modal dialog opened in the hidden window.
- Windows/Mac differences live in `core/system.py` (see ARCHITECTURE.md section 15);
  don't break Windows when changing them.
- Commit and push each finished change on its own new `codex/` branch. Start the commit
  message with the version. Once GitHub's Windows and macOS tests pass on the branch, merge it into `main` (`--no-ff`)
  and push without asking (the owner's standing instruction, 7 December 2026). If they fail, fix them; never merge a red run.
