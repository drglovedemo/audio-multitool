# Audio Multitool: notes for AI sessions

- **Read `ARCHITECTURE.md` first; read `docs/` only when relevant** (its section 17 says which file holds what).
  Update ARCHITECTURE.md in the same commit whenever a change affects anything it describes. Keep it short (about
  300 lines): long material (details, research, test history, lessons) goes in `docs/`, linked from it.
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
  entries and UI text for a non-technical reader. End each task with a short summary: what changed, what to try,
  what isn't done or wasn't checked (for example, checked by eye only, or not tried on the Mac).
- **Versions:** only code changes bump `core/__init__.py` `__version__`, by the rules at the top of `CHANGELOG.md`
  (+0.05 tiny fix, +0.1 feature, +1 big change), with a CHANGELOG entry. Doc-only changes keep the version and need
  no CHANGELOG entry. Every commit message starts with the current version (`V2.7: ...`).
- The Player and live EQ are built (roadmap phases 0–6 complete). Keep `docs/player-roadmap.md`
  as the decision and measurement history; phase 7 extras require an owner request.
- Keep the ground rules in ARCHITECTURE.md section 4 (sources never changed, media/report
  writes through `OutputGuard`, no overwrites, slow work in background jobs, fast start-up).
- Design: follow the direction in ARCHITECTURE.md section 11 (details in `docs/design.md`); reuse
  `~/.claude/design-notes.md` for general design research and add new findings there.
- Files use LF line endings. Python's `write_text` on Windows writes CRLF: write bytes instead.
- Always use the project's `.venv`: Mac `.venv/bin/python -m pytest -q`; Windows
  `.\.venv\Scripts\python.exe -m pytest -q`. Allow roughly a minute on the Mac; timing varies.
  GitHub runs the offline tests on Windows and macOS for every push and pull request.
  Known results and limitations are in `docs/tests.md`. A hanging test usually
  means a modal dialog opened in the hidden window.
- Windows/Mac differences live in `core/system.py` (see ARCHITECTURE.md section 15 and `docs/platforms.md`);
  don't break Windows when changing them.
- Commit and push each finished change on its own new `codex/` branch. Start the commit
  message with the version. Once GitHub's Windows and macOS tests pass on the branch, merge it into `main` (`--no-ff`)
  and push without asking (the owner's standing instruction, 7 December 2026). If they fail, fix them; never merge a red run.
  When merging, list what the tests don't cover.
- **Changes that don't touch code** (only docs such as the `.md` files) need no testing: skip the local test run and
  merge without waiting for GitHub's run (the owner's instruction, 7 December 2026).
