# Audio Multitool: notes for AI sessions

- **Read `ARCHITECTURE.md` first.** It explains how the whole app is organized and works.
  Update it in the same commit whenever a change affects anything it describes.
- **Effort level:** before each task the owner gives, weigh which effort level fits it (low, medium, high, xhigh),
  say in one line which you picked and why, and set it if the session allows (otherwise tell the owner which to
  pick). Questions and small edits: low/medium; features and fixes: high; work touching safety checks, `OutputGuard`,
  the owner's files or many parts, or hard bugs: xhigh. Never use max: the owner is on small plans
  and it only uses up their limits. Re-weigh if the task grows or shrinks.
- **Right-sized model, both ways:** after weighing a task, if it is easy (a question, a small clear edit, a
  simple docs change) and you are a big model (Opus), don't do it: suggest Haiku (very easy) or Sonnet (easy to
  normal). If you are a cheaper model and the task is too hard for you (tricky bugs, safety checks, `OutputGuard`,
  the owner's files, many parts), don't attempt it: suggest Opus. Either way give the owner a ready-to-copy
  handoff prompt (first line: the HANDOFF line below) in a code block that stands on its own (this folder, read CLAUDE.md and ARCHITECTURE.md first,
  exactly what to do, what done looks like, decisions already made). Do it here only if the owner then says so.
  A task that arrives with the line "HANDOFF: do this task yourself; do not hand it off again." is never
  handed off again; if it truly goes beyond you, do what you safely can and say plainly what is left.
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
- **Changes that don't touch code** (only docs such as the `.md` files, plus the version number in
  `core/__init__.py`) need no testing: skip the local test run and merge without waiting for GitHub's run
  (the owner's instruction, 7 December 2026).
