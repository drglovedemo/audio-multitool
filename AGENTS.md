# Audio Multitool: notes for contributors and coding tools

- **Read `ARCHITECTURE.md` first; read `docs/` only when relevant** (its section 17 says which file holds what). Update it
  in the same commit as any change it describes.
- **Maintainer's notes:** if a folder `audio-multitool-notes` stands beside the main project folder, read its `AGENTS.md` too.
- **Ground rules** (ARCHITECTURE.md section 4): source files never changed, media and report writes through `OutputGuard`,
  no overwrites, slow work in background jobs, fast start-up. Changes to `OutputGuard` need an extra careful review.
- **Versions:** semver. Code changes bump `core/__init__.py` `__version__` by the rules at the top of `CHANGELOG.md`, with an
  entry headed `## v.8.0.1 — date`. Doc-only changes keep the version. Commit messages start `v.8.0.1: …`; git tags stay
  `V8.0.1` (older updaters read only that form). Releases: `docs/packaging.md` section 5.1.
- **"Build the Mac app for the release"** (said on the Mac): follow `docs/packaging.md` section 5.1, "On the owner's MacBook": pull `main`, run
  `packager/mac_build.py` (all tests, then the build), report what it says. It publishes nothing. If it refuses, say why; do not work around it.
- **Design:** read `DESIGN.md` before any UI work; values only from `core/theme.py`. Check with hidden screenshots
  (`python design/shots_qt.py`).
- **Pictures on the front page** (`docs/screenshots/`): a change that shows in one of them brings new ones in the same commit:
  `python design/preview.py [--only …]`, then look at each. How: `docs/packaging.md` section 5.2.
- **Line endings LF.** Python's `write_text` on Windows writes CRLF: write bytes instead.
- **Tests:** Mac `.venv/bin/python -m pytest -q`; Windows `.\.venv\Scripts\python.exe -m pytest -q`. How they work:
  `docs/tests.md`. A hanging test usually means a modal dialog opened in the hidden window.
- **Windows/Mac differences** live in `core/system.py` (`docs/platforms.md`); don't break one while changing the other.
- **Git:** each change on its own branch; merge into `main` once the affected tests pass on your own computer.
- **Tests and builds while you work:** GitHub builds both apps on each push, but tests only pull requests and on request:
  `gh workflow run Tests --ref <branch>` (Windows and Mac). On the owner's Windows PC: `python packager/run_tests.py`.
- **A release** needs all tests green on Windows and on a Mac. Its Mac app is built on a rented Mac (Namespace, paid per minute: only the one
  build that goes out, only when the owner wants the release); the MacBook is the backup (`docs/packaging.md` section 5.1).
- **Public repository:** never commit secrets or personal data (names, email or IP addresses, home paths, computer names),
  also not in commit messages or release notes. Look at every picture before committing it.
- **Licence** GPL-3.0-or-later (`LICENSE`, `THIRD-PARTY-NOTICES.md`).
