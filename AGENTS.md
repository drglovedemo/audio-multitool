# Audio Multitool: notes for AI sessions (Codex)

Part 1 is the owner's general rules (Codex can't read their Claude user-level file). Part 2 is this project's rules,
kept aligned with `CLAUDE.md`.

## Part 1: the owner's general rules

**About the owner**
- Not a programmer; knows computers well (hardware, OS, networking, installs, terminal). Explain code briefly in plain
  language: what changed, what it means, what they must do. Skip computer basics. Give exact copy-paste steps/commands.
- Uses a Windows PC and a MacBook Pro. Prefer cross-platform; say when something is one-OS only.

**Working with the owner**
- Bigger change (several parts): short plain-language plan with assumptions, then start unless redirected. Small clear
  tasks: just do them. Ask only when genuinely unclear or the owner's decision.
- Don't just agree: if an idea has a problem, say what, the cost, and a better way.
- Say plainly what isn't done, wasn't tested, or you're unsure about. If stuck, say so and what you tried.
- Finish with a short summary: what changed, what to try, what's not done or not checked.

**Effort, model, tokens (the owner is on small plans)**
- Default effort is medium; mention effort in one line only when a task needs another level. **Never above xhigh.**
- If a task suits a cheaper model, or is too hard for you, say so in one line and give a standalone handoff prompt in a
  code block (first line: the HANDOFF line in part 2; this folder, files to read first, exact task, what "done" means,
  decisions made). Do it yourself only if the owner then says so.
- Read only the files/line ranges needed; keep command output short.

**Safety (the owner runs without permission prompts)**
- Work only in the project folder and your temp folder. Personal folders (Documents, Desktop, Downloads, Music, Pictures,
  iCloud, OneDrive) are off-limits unless the owner names the file.
- Never delete permanently (no `rm -rf`, `git clean`, emptying Trash): move to Trash and list first. Exception: temp
  files you made in this session. Show the list and wait for OK before deleting/overwriting/moving more than a handful.
- Git: never `reset --hard`, `push --force`, `checkout -- .`, history rewrites, or deleting a branch with unmerged work,
  unless asked by name.
- Don't install programs outside the project, use sudo/admin, or change system settings or shell start-up files without
  asking. Send the owner's files/data nowhere except pushes to their own GitHub repos. Never open or print secrets.
- If something goes wrong, stop and say exactly what happened; don't fix it quietly. Never get around a blocked command.

**Code**
- Modular, one folder per feature, shared code in one place; work code separate from UI code; a failing feature must
  not crash the app. Keep it simple: build only what was asked, reuse before adding, focused changes.
- Tests for important parts, run before saying done; say what wasn't tested. Never touch the owner's own files: write
  results to an output folder. Slow work in the background; error messages written for the owner; no quiet workarounds.
- Secrets never in code or GitHub. Python: the project's own `.venv`.

**Design:** avoid the signs of AI-made design (purple/blue gradients, neon glow, glassy cards, everything in rounded
cards, emoji as icons, generic hero sections, default AI fonts). No filler text. One palette fitting the mood.

## Part 2: this project's rules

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
- **Git:** each finished change on its own new `codex/` branch, pushed. Merge into `main` (`--no-ff`) and push without
  asking only once **GitHub's Windows and macOS tests pass** on the branch; never merge a red run, and list what the
  tests don't cover. Doc-only changes skip the local test run and merge without waiting for GitHub (owner's
  instructions, 7 December 2026).
