# Audio Multitool: notes for contributors and coding tools

- **Read `ARCHITECTURE.md` first; read `docs/` only when relevant** (its section 17 says which file holds what). Update it
  in the same commit as any change it describes.
- **Maintainer's notes:** if a folder `audio-multitool-notes` stands beside the main project folder, read its `AGENTS.md` too.
- **Ground rules** (ARCHITECTURE.md section 4): source files never changed, media and report writes through `OutputGuard`,
  no overwrites, slow work in background jobs, fast start-up. Changes to `OutputGuard` need an extra careful review.
- **Versions:** semver. Code changes bump `core/__init__.py` `__version__` by the rules at the top of `CHANGELOG.md`, with an
  entry headed `## v.8.0.1 — date`. Doc-only changes keep the version. Commit messages start `v.8.0.1: …`; git tags stay
  `V8.0.1` (older updaters read only that form). Releases: `docs/packaging.md` section 5.1.
- **"Build the Mac app for the release"** (said on the MacBook, the backup): follow `docs/packaging.md` section 5.1, "On the owner's
  MacBook": pull `main`, run `packager/mac_build.py`, report what it says. If it refuses, say why; do not work around it.
- **Design:** read `DESIGN.md` before any UI work; values only from `core/theme.py`. Check with hidden screenshots
  (`python design/shots_qt.py`).
- **Pictures on the front page** (`docs/screenshots/`): a change that shows in one of them brings new ones in the same commit:
  `python design/preview.py [--only …]` (one skin: Monochrome), and `--skins [--only …]` for `docs/skins.md`; then look at each. How: `docs/packaging.md` section 5.2.
- **Line endings LF.** Python's `write_text` on Windows writes CRLF: write bytes instead.
- **Tests:** Mac `.venv/bin/python -m pytest -q`; Windows `.\.venv\Scripts\python.exe -m pytest -q`. How they work:
  `docs/tests.md`. A hanging test usually means a modal dialog opened in the hidden window.
- **No windows on the screen (Windows), ever:** the owner uses the computer while you work. Every program start, also in tests, build scripts and throwaway
  scripts, has `creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)`; never `DETACHED_PROCESS`, `CREATE_NEW_CONSOLE` or PowerShell's `Start-Process`
  with `python.exe`. What stands in for the app runs with `tests/windowless.py` `PYTHON`. `tests/test_windowless.py` checks all of it.
- **Windows/Mac differences** live in `core/system.py` (`docs/platforms.md`); don't break one while changing the other.
- **Git:** each change on its own branch; merge into `main` once the affected tests pass on your own computer.
- **Tests and builds:** never on GitHub's own machines. Windows on the owner's PC: `python packager/run_tests.py`, and
  `python packager/windows_build.py --anyway` for a test copy. The Mac on GetMac, whose minutes are limited: `gh workflow run Mac --ref <branch>`
  (`-f what=tests` or `-f what=build` for one of the two). Nothing runs by itself on a push.
- **A release** needs all tests green on both: `docs/packaging.md` section 5.1. Ask the owner before each one.
- **Public repository:** never commit secrets or personal data (names, email or IP addresses, home paths, computer names),
  also not in commit messages or release notes. Look at every picture before committing it.
- **Licence** GPL-3.0-or-later (`LICENSE`, `THIRD-PARTY-NOTICES.md`).
