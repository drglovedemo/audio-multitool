# Refresh plan (written at V7.7, 11 December 2026)

The owner asked whether to rebuild the app from scratch because the look, the version scheme and the slow trip from a
finished change to a GitHub release no longer fit their preferences. **Decision: no rebuild.** Fix the three things
separately, in the order below, each as its own change.

## Why not a rebuild

- About 28,000 lines: `tools/` ~18,000 (download, library and tags, convert, BPM and key, player and EQ), `core/`
  ~4,500, `app/` ~5,300, tests ~5,500. The tools and `core/` work and are tested; none of the complaints are about them.
- A rebuild would mean finding again every bug fixed in 178 commits (Windows and Mac quirks, updates, setup, playback)
  and weeks without a usable app.
- The complaints live in the parts that can be swapped out: the screens (`app/`, `core/theme.py`), the rules files
  and the release steps.
- A rebuild would only make sense for a different kind of app (for example web-based instead of a desktop window)
  or if a code review found the inside tangled. Neither is known. The code was measured, not reviewed.

## 1. Versioning: switch to semver (small, do first)

**Done (11 December 2026):** bridge release V7.75, then v.8.0.0.

**Now:** the project's own scheme (+0.05 / +0.1 / +1, version 7.7), an exception to the owner's semver rule.

**Change:** move to `MAJOR.MINOR.PATCH` like the owner's other projects. The first semver version is **8.0.0**, so it
is clearly newer than every 7.x.

**Catch (checked):** the built-in updater in copies already installed reads versions with
`releases.version_key` (`app/update/releases.py`). It accepts `V7.7` or `V7.75` but **not** `V8.0.0`, so those copies
would never see a semver release. A bridge is needed:
1. Release **V7.75**, whose updater understands both formats (old `X.YY` and new `X.Y.Z`). Old `X.YY` must still
   compare correctly: 7.1 means 7.10, below 7.35.
2. Then switch to semver and release **8.0.0**. Copies on 7.7 or older update to 7.75 first and then to 8.0.0.

**Also change:** the rules at the top of `CHANGELOG.md`, ARCHITECTURE.md section 13, the "Versions" line in
`CLAUDE.md` and `AGENTS.md`, `packager/release.py` (tag `V8.0.0`, zip names), the version in the window title, and
commit messages (`v.8.0.0: …`, the owner's usual style, instead of `V7.7: …`).

## 2. Faster path from a finished change to GitHub (small to medium)

**Now, for every code change** (`docs/packaging.md` section 5.1): branch and push → GitHub runs **Tests** (Windows and
Mac, about 4–12 minutes), **Build apps** (about 3 minutes) and sometimes **Setup downloads** (up to about 12 minutes) →
merge into `main` → the same runs again on `main` → `packager/release.py` downloads both builds and publishes a
release. Each small fix pays for the whole chain, and so does the session's time spent waiting.

**Options, from most to least time saved:**
- **Release on request, not on every merge.** Changes still go to `main` after green tests, but a release only happens
  when the owner says "release" (or at the end of a working session). Several fixes share one wait for builds and one
  release. *Recommended.*
- **Don't build the apps on every branch push.** Build apps only on `main` or on request. Saves about 3 minutes of
  runner time per push and the download step for branches that never get released.
- **Don't run everything again on `main`** after a merge of a branch that was already green with the same files
  (the merge holds exactly the branch's files when `main` did not move). Keep it when `main` did move.
- **Lighter path for tiny changes** (a text, a colour): run only the affected test locally, push, merge once GitHub's
  Windows test is green without waiting for the Mac. *Trade-off:* a Mac-only break shows up one change later. Only
  worth it if the waiting is still too long after the first option.

**Done (11 December 2026):** release on request, with one shared upcoming version between releases (the
first option). The others stay open in case it is still too slow. **Was to decide:** which of these the owner wants. Then update `CLAUDE.md`, `AGENTS.md`, `docs/packaging.md` section 5.1
and the workflows to match.

## 3. The look (the real work, medium to large)

**Planned (11 December 2026):** the owner's notes, research and seven steps are in [redesign-plan.md](redesign-plan.md).

**Now:** PySide6 desktop window with a sidebar (Download, Library & Tags, Convert, BPM & Key, Player, Settings), one
dark-grey palette with a teal accent, all colours and styles in `core/theme.py` (`docs/design.md`).

**Approach:** a re-skin plus re-layout on its own branch, swapped in when ready. The tools and `core/` stay as they
are. Largest screen files: `app/window.py` (~650 lines), `app/settings_page.py` (~590), plus each tool's own page in
`tools/<tool>/`.

**Still needed from the owner first** (the app can't be redesigned well without this):
- What exactly bothers you when you use it? Examples: too dense or too empty, hard-to-find buttons, colours, fonts,
  the sidebar, too many clicks for a common job, the Settings page, the Player.
- Which screens do you use most, and which hardly ever?
- Any app whose look you like (doesn't need to be an audio app)?

**Then:** fresh design research (per the owner's design rules, reusing `~/.claude/design-notes.md`), one or two
mock-ups to choose from before any code, then one screen at a time, starting with the most used one.

## Other annoyances (to fill in)

The owner mentioned "things that add up" when actually working with the app. Write each here as it comes up, one line
each: what happens, where, how often. Each one then gets sorted into keep / small fix / part of the redesign.

-
