# Audio Multitool: notes for AI sessions

- **Read `ARCHITECTURE.md` first.** It explains how the whole app is organized and works.
  Update it in the same commit whenever a change affects anything it describes.
- The owner is not a programmer: explain things in plain language, and write changelog
  entries and UI text for a non-technical reader.
- Every change: bump `core/__init__.py` `__version__` by the rules at the top of
  `CHANGELOG.md` (+0.05 tiny fix, +0.1 feature, +1 big change), add a CHANGELOG entry, and
  start the commit message with the version (`V2.7: ...`).
- Planned work on a Player and live EQ: follow `PLAYER_ROADMAP.md` (one phase per chat).
- Keep the ground rules in ARCHITECTURE.md section 4 (sources never changed, every write
  through `OutputGuard`, no overwrites, slow work in background jobs, fast start-up).
- Files use LF line endings. Python's `write_text` on Windows writes CRLF: write bytes instead.
- Test with `python -m pytest -q` (about 25 s on the Mac). GitHub also runs them on Windows and macOS for every push. A test that hangs usually means a modal dialog
  was opened in the hidden test window.
- On the Mac, use the project's own Python: `.venv/bin/python -m pytest -q`. Windows/Mac differences live in `core/system.py` (see ARCHITECTURE.md section 15); don't break Windows when changing them.
