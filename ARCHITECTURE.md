# Audio Multitool: Architecture

How the app is organized, so a new chat, AI session or computer can pick up the work without re-reading all the code.
**Keep it current and short (about 300 lines):** update it in the same commit as any change it describes; put long
material (details, research, test history, lessons) in `docs/` and link it. The map of `docs/` is in section 17.

Last updated: v.8.5.0 (15 December 2026; new look "Hi-fi silver": own fonts, Lucide icons, DESIGN.md, design/ tools).

---

## Start here (short version)

- **What:** a PySide6 desktop app with five tools (Download, Library & Tags, Convert, BPM & Key, Player) and Settings.
  One codebase for Windows and macOS.
- **Layout:** `app/` is the window shell; `core/` is shared code; `tools/<name>/` is one tool each (`logic.py` does the
  work, `ui.py` is the screen, `cli.py` the command line, `tests/` its tests). Tools import only from `core`, never from
  each other; they talk through `core/bus.py`.
- **Ground rules (section 4):** source files are never changed; every file the app writes goes through `OutputGuard`
  (`core/safety.py`) and never overwrites; slow work runs in background jobs; start-up stays fast.
- **Run and test:** use the project's `.venv` (`.\.venv\Scripts\python.exe` on Windows, `.venv/bin/python` on Mac),
  Python 3.15 (`.python-version`), packages from `requirements-lock.txt`. `python -m pytest -q`; GitHub runs the offline
  tests on Windows and macOS and builds the packaged app (`packager/`, `docs/packaging.md`).
- **Making a change:** section 13. Details of any part: read the matching `docs/` file (section 17) only when needed.

---

## 1. What the app is

| Sidebar | Package | What it does |
|---|---|---|
| **Download** | `tools/downloader` | Downloads audio/video with **yt-dlp** (YouTube, SoundCloud, 1,000+ sites); *Download as album*, *SoundCloud artwork*. |
| **Library & Tags** | `tools/library` | Reads/edits tags with **mutagen**, sorts/renumbers, exports for **Apple Music** (AAC 256k) or **Spotify** (MP3 320k). |
| **Convert** | `tools/converter` | Converts between audio formats with **ffmpeg** (presets or any encoder/container). |
| **BPM & Key** | `tools/analyzer` | Tempo, key and Camelot code, **fully offline** (ffmpeg decodes, **numpy** does the maths). |
| **Player** | `tools/player` | Plays songs (and videos' sound) from a queue, with a live **equalizer** (3-20 bands, presets, limiter). Only reads files. |
| **Settings** | `app/settings_page.py` | Groups Files (output folder, created files), Programs (paths, Install, Run setup again), Downloads (sign-in, downloads at once), App (language, updates, files at once, status bar, animations, tray, start with Windows, "Open with"), *Advanced → Run tests*. |

It replaced four older separate tools, so some code says "ported from" or "like the old tagger". The owner is not a
programmer and uses the app on Windows and a MacBook: write UI text, changelog entries and explanations in plain language.

**Languages (v.8.4.0):** English and Spanish (Mexico). Owner-facing texts live in `texts.py` modules (English, the
source and fallback) with a `texts_es_mx.py` beside each; `core/language.py` puts the chosen one in before any widget is
built. Every page is translated: setup window, Settings, updates, `core` messages, sidebar, window buttons, the five tools,
Activity, the bottom bar, the window's messages and the tray menu. Not translated on purpose: OutputGuard's messages (`core/safety.py`),
log lines and anything for development (stays English). Approach, how-to, glossary and the history of the sessions:
`docs/translation.md`.

**External programs:** `ffmpeg`/`ffprobe`; `yt-dlp` (the Windows standalone build unpacks itself at each start, ~1 s
cold: never run it on the GUI thread or at start-up); `deno` (yt-dlp needs it for YouTube; the app only checks it
exists). Found in this order (`core/proc.exe`): a path set in Settings, the app's own `programs` folder (section 10),
PATH. None is bundled; when one is missing the **setup window** (`app/setup/`, V7.3) installs it from its publisher into
that folder (`docs/packaging.md` section 3.1). **Python packages**
(`requirements.txt` says what and why; `requirements-lock.txt` pins the exact tested versions and is what gets installed):
PySide6, mutagen, numpy (imported lazily), scipy (Player EQ only, never at start-up); tests: pytest, pytest-qt.
**One Python version** for both computers and GitHub: `.python-version` (3.15). Each system uses its own project `.venv`.

---

## 2. Running it

| How | Command / file |
|---|---|
| Normal use, Windows | Double-click `Audio Multitool.lnk` (made by `python -m app.shortcut --desktop`) |
| Normal use, Mac | Double-click `Audio Multitool.app` (log: `~/Library/Logs/Audio Multitool.log`) |
| Make shortcuts / Mac app | `python -m app.shortcut [--desktop]`; recreate after moving the project or remaking `.venv` |
| With a console (see errors) | `python -m app.main` |
| Open files | `python run.pyw a.mp3 b.flac`: audio plays in the Player (rest queued); other paths go to Library & Tags; a running copy receives them (`app/single.py`) |
| Hidden in the tray | `python run.pyw --background` (what Start with Windows runs; shows the window if there is no tray) |
| Command line, no window | `python -m tools.downloader|library|converter|analyzer --help` (the Player has no CLI) |
| Tests | `python -m pytest -q` (`--online` adds real downloads); or Settings → Advanced → Run tests |
| Packaged app (no Python) | GitHub → Actions → Build apps → Artifacts; `Audio Multitool.exe` / `Audio Multitool.app` (README) |
| Build or check it yourself | `python packager/build.py`; `python packager/check.py [program] --times 5` (start check + timing) |

`python` means the project's interpreter (`.venv/bin/python` or `.\.venv\Scripts\python.exe`), run from the project
root. Full setup steps are in README.md. `run.pyw` only adds the project folder to `sys.path` and calls `app.main.main()`.

---

## 3. Folder layout

Every file with its purpose: [docs/layout.md](docs/layout.md). The short map:

```
audio-multitool/
├── run.pyw                  Starts the app (adds the project folder to sys.path, calls app.main.main())
├── app/                     The window: main.py, window.py, titlebar.py, registry.py (finds tools), activity.py,
│   │                        settings_page.py, selftest.py (Run tests), single.py/handover.py (one running copy),
│   │                        tray.py, autostart.py, fileassoc.py, launch.py, startcheck.py, shortcut.py, texts*.py,
│   │                        parts.py (shared look parts: status lines with icons, error block, questions)
│   ├── setup/               Language step + installs missing programs (no Qt in sources.py, install.py)
│   └── update/              Self-update of the packaged app (releases.py, prepare.py, swap.py, where.py: no Qt)
├── core/                    Shared by every tool; tools import only from here: settings, safety (OutputGuard), proc,
│                            programs, jobs, media, encode, tags, bus, toolkit, theme/style/widgets/motion, fonts,
│                            icons/lucide (Lucide icons), language, texts*
├── tools/                   One folder per tool: downloader, library, converter, analyzer, player. Each has
│                            tool.py (TOOL = ToolSpec), logic.py (no Qt), ui.py, cli.py + __main__.py (not the Player),
│                            texts*.py, tests/. The Player has more files (stream, output, eq, mini, dock...)
├── tests/                   Tests for app/ and core/ (window, jobs, safety, tags, setup, update, language, layout...)
├── packager/                The packaged app: recipe.py, audio_multitool.spec, build.py, check.py, release.py
├── assets/fonts/, icons/    The app's own fonts (OFL, licences beside them) and the drop-down arrow images; packaged
├── design/                  Style tile, hidden screenshots (shots_qt.py, scenes.py + scenes_<area>.py), font/icon
│                            generators (not the app)
├── perf/                    Speed-measuring tools (not the app, not run by tests)
├── docs/                    Long material, read only when relevant (map in section 17)
├── .github/workflows/       tests.yml (Windows + Mac), build.yml (packaged app), setup-online.yml (real installs)
├── README.md, CHANGELOG.md, ARCHITECTURE.md, DESIGN.md, CLAUDE.md, AGENTS.md, LICENSE (GPL-3.0), THIRD-PARTY-NOTICES.md
├── requirements.txt, requirements-lock.txt, .python-version, pytest.ini, conftest.py, .gitignore, .gitattributes
└── Generated locally, not in git: .venv/, Audio Multitool.lnk/.app, assets/*.ico, build/, dist/, cloud-setup-script.sh
```

**The split inside every tool:** `logic.py` does the work with **no Qt**, so it can be tested and used from `cli.py`;
`ui.py` builds the page and runs the work in background jobs. Keep that separation.

---

## 4. The ground rules

Deliberate design decisions. Don't break them without the owner agreeing.

1. **Source files are never changed.** Loaded files are only read; edits go to a copy in the output folder.
2. **Every media, artwork and report write goes through `core.safety.OutputGuard`**, inside the output folder
   (`OutputGuard.check` raises `UnsafePath`). Settings, history, launchers and installed programs use their own
   locations (section 10).
   yt-dlp writes downloads itself, but only into folders the guard gave it (`-P home:`/`-P temp:`, `--no-overwrites`).
3. **Nothing is overwritten.** A taken name becomes `name (1).ext` (`finalize`). Only a file the app itself created (in
   the manifest, SHA-256 unchanged) may be replaced (`replace_own`).
4. **Every published file is recorded** in `<output>/.multitool-manifest.json` (SHA-256, source, kind); Settings → "Files
   created by the app" shows it. Downloads are recorded after yt-dlp reports them, also when cancelled or failed.
5. **Build in a temp folder, then publish** (`guard.workspace(...)`, hidden `.multitool-xxxx`, deleted afterwards;
   leftovers swept after start-up).
6. **Verify after writing.** Tags read back as asked, cover right, **audio fingerprint unchanged**; exports check length.
   If a check fails, nothing is saved.
7. **Tools never import each other** (they use `core.bus.Bus`). A tool that fails to load shows an error page; the
   others keep working.
8. **Errors the owner reads are `MultitoolError`**, written in plain language. Expected file problems (disk full, access
   denied, in use…) become `FileProblem`; anything else is a bug: logged with a traceback, the app keeps running.
9. **Slow work never runs on the GUI thread** (section 9).
10. **Parallel, but the same result as one-at-a-time** (`parallel.run_all`: order kept, same naming, one failure
    doesn't stop the rest, every check still runs).
11. **Start-up must stay fast.** Nothing slow before the window appears; things made lazy for speed stay lazy
    (list in `docs/app-and-core.md`, section 5).

---

## 5. Main flows

- **Start:** `run.pyw` → `app.main.main()`: hand files to a running copy before Qt loads (`handover`), else create
  `QApplication`, claim the single copy (`single`), choose the language (`use_language`: saved, else the computer's),
  build `MainWindow` (tools found by `registry`, Settings last), show it.
  After the window is up: check programs (200 ms), open the setup window if no language was chosen yet (language step
  first) or a program is missing (250 ms; a hidden start asks for the language once the window is first shown),
  sweep temp folders (1.5 s), warm up the Player's sound thread; self-update (packaged app): confirm a
  just-finished update at once, then the quiet once-a-day check 5 s later on a thread.
  Started with songs: `ffmpeg -version` runs in the background before Qt loads (wakes a cold FFmpeg early), and
  `core/startlog.py` writes each step's time to `startup-times.log` once the first sound plays.
  Whole start ~0.36 s on the Mac. Step-by-step and timings: `docs/app-and-core.md`.
- **A tool's work:** the page collects files → `ctx.jobs.submit(...)` runs `logic` in the background → writes through
  `ctx.guard()` → rows update through Qt signals → Activity shows progress and the log.
- **Between tools:** "Send to" / "Play" / "Edit tags" go through `core.bus.Bus`.
- **Self-update (V7.45, packaged app only):** Settings → Updates → Check (GitHub's release list) → Update (a Job:
  download next to the app, SHA-256 from GitHub, unpack, test start of the new copy) → "Restart to finish?" → the app
  starts a helper script and quits; the helper swaps the folders, starts the new copy, waits for its confirmation and
  deletes the old copy, or puts it back. Details: `docs/packaging.md` section 3.2.
- **Playback:** the Player decodes with ffmpeg on a decoder thread per song and plays on its own long-lived sound thread
  (not a Job); the EQ runs in that path. Details: `docs/tools.md` section 8.5 and `docs/player-roadmap.md`.
- **Sidebar playback:** `app/window.py` asks the Player for its optional `sidebar_panel()`. The sidebar and floating
  mini player share transport, seek, artwork and volume in `tools/player/compact.py`. The sidebar panel appears above
  Settings on other pages while playing or paused. The version is on the Settings button even if the Player fails.
  The bottom bar shows jobs, messages with a four-second accent dot, updates and Activity.
- **Status bar setting (redesign step 4):** `status_bar` in settings.json (default on). Off: `MainWindow.apply_status_bar`
  hides the bottom bar; each message the bar would announce (`BottomBar.announced`) pops up for 4 s in the window's
  bottom-right corner (`activity.MessagePopup`, with an Activity button). Ctrl+J (⌘J) opens and closes Activity either way.
- **Main window frame (v.8.3.0, v.8.3.2):** the page extends into the title area (`app/titlebar.py`); Windows draws its own
  caption buttons, F11 is fullscreen. Details: `docs/look-and-feel.md`.
- **Language (v.8.4.0):** setup's language step or Settings → App → Language saves `language`; widgets keep their
  texts, so a change needs a restart: **Restart now** (`MainWindow.restart_app`) closes as Quit does, stops the
  single-copy socket, starts a new copy (`launch.start_new_copy`) and quits. Details: `docs/translation.md`.
- **Mini player (V7.55; frameless with rounded corners since V7.65):** a parentless, always-on-top tool window (`tools/player/mini.py`) built at its first opening
  (Player button, Ctrl+Shift+M, tray menu). It only calls the page's methods and redraws from the page's `shown` /
  `position_shown` signals; `full_window_wanted` asks the window to come back on the Player page.

---

## 9. Threads and background jobs

- **The GUI thread** builds and updates widgets. Never block it (no subprocess, ffprobe or big file reads).
- **A `Job`** (`core/jobs.py`) runs `fn(job)` on a thread: `job.report(progress, message)`, `job.log(text)`,
  `job.token` (pass as `cancel=`, call `job.token.check()` between steps). Return a result, or raise `MultitoolError` →
  Failed with that message, `Cancelled` → Cancelled; an expected OSError → Failed with the `FileProblem` text.
- `JobManager.submit(title, tool, fn, on_done=, on_failed=, start=True, ask_before_close=True)`; use `start=False` and
  `job.start()` if a fast job might finish before signals are connected.
- Signals emitted from a worker reach widgets on the GUI thread. Catch `RuntimeError` when a thread may outlive a widget.
- Batches inside a job use `parallel.run_all` with `file_workers()` / `download_workers()`.

---

## 10. Data on disk

| What | Where |
|---|---|
| Settings | `%APPDATA%\Audio Multitool\settings.json` (Windows), `~/Library/Application Support/Audio Multitool/settings.json` (Mac). `cookies_browser` holds only a browser name, never sign-in data; `language`: `en`, `es-MX`, or `null` until chosen (v.8.4.0) |
| (settings problems) | A damaged `settings.json` is moved to `settings.broken-<date>.json` beside it and the standard settings are used; the window says so once (`Settings.problem`, `MainWindow.report_settings_problem`). A file that cannot be read right now is left alone and not written over during that run |
| Download history | `download-archive.txt`, `video-archive.txt` next to settings.json |
| Start-up times | `startup-times.log` next to settings.json: one line per start with songs (each step's seconds), last 30 |
| Installed programs | `programs\` next to settings.json (`core/programs.py`): ffmpeg, ffprobe, yt-dlp, deno installed by the setup window; `.setup-*` temporary folders while installing (leftovers over 24 h deleted by the next install). Tests use their own (it follows `AUDIO_MULTITOOL_CONFIG`) |
| Output folder | Default `~/Music/Audio Multitool`; subfolders `Downloads`, `Videos`, `Albums`, `Artwork`, `Tagged`, `Converted`, `Apple Export\<name>`, `Spotify Export\<name>`, `Reports` |
| Manifest | `<output>\.multitool-manifest.json` (a damaged one is kept as `.multitool-manifest.broken-<time>.json`) |
| Temp work folders | `<output>\<subfolder>\.multitool-*` (deleted after each job; leftovers over 24 h swept after start-up) |
| Launchers and icon | `Audio Multitool.lnk` + `assets\*.ico` (Windows) or `Audio Multitool.app` (Mac) in the project folder; `--desktop` adds one on the Desktop |
| Packaged app | Wherever the owner puts it (README: `%LOCALAPPDATA%\Programs\Audio Multitool`, `/Applications`); stores nothing there: same settings and files as the source version |
| Self-update | settings.json `update_checked` (last check, seconds since 1970) and `update_found` (newer release found); `update-running.json` (while the helper works) and `update-result.txt` (its report, deleted once shown) next to settings.json; `.Audio Multitool-update-…` next to the packaged app while updating (new copy, helper script, then the old copy; leftovers deleted after 10 min) |
| Start with Windows | HKCU `Software\Microsoft\Windows\CurrentVersion\Run`, value `Audio Multitool` (Settings → Start and close; off deletes it). `close_to_tray` in settings.json |
| "Open with" | Windows: HKCU `Software\Classes\AudioMultitool.AudioFile.1`, each extension's `OpenWithProgids`, `Software\AudioMultitool`, `RegisteredApplications` (Settings → Remove deletes them). Mac: Launch Services |
| One running copy | lock file + local socket `AudioMultitool-<user>` in the system temp folder |

The app has no secrets (no API keys or passwords); never commit the owner's files, settings or shortcuts.

---

## 11. Look and feel (chosen direction)

- **"Hi-fi silver" (v.8.5.0, owner's choice, 15 December 2026):** light aluminium greys, ink-black keys for each
  page's one main button, and ONE dark display language (vacuum-fluorescent display: dark glass, phosphor text,
  dot-matrix font) used only in the status bar and the Player's sidebar panel. **Read `DESIGN.md` before any UI
  work**; the approved style tile is `design/style-tile.html`.
- Every colour is in `PALETTE` (`core/theme.py`); one style sheet (`theme.QSS`); widgets styled by **role
  properties** (`label(..., 'dim')`, `button(..., role='ghost', icon='add_file')`). Three button kinds: main
  (`primary`, black), normal (panel), quiet (`ghost`, `icon`); disabled = flat grey, never dashed. Controls 28 px,
  radius 4 px (2 px small parts), 1 px lines, 2 px teal focus ring; no shadows, gradients or glow.
- **Fonts** ship with the app (`assets/fonts`, loaded by `core/fonts.py` before the style sheet): Schibsted Grotesk,
  Doto (display strips only), Red Hat Mono (times). **Icons:** Lucide (`core/lucide.py`, drawn by `core/icons.py`),
  the same on Windows and macOS.
- **Every button (owner's rule, 11 December 2026):** rounded corners and a 100 ms hover fade, plus pressed, focus and
  disabled looks; a new kind of button gets its hover steps in the same change (checked by `tests/test_controls.py`).
- Text contrast 4.5:1 or better (`tests/test_access.py`). Dense, table-first pages; no hero, intro or filler text.
  Motion only to remove a visible jump, off with Reduce Motion (`core/motion.py`).
- **Hidden screenshots:** `python design/shots_qt.py` saves every page and a controls gallery to `design/shots/`
  without showing a window (`design/scenes.py`). Generators for the fonts and icons are in `design/` too.
- Older detail (v.8.1.0 "Studio amber" history, motion rules, list-page toolbar): [docs/look-and-feel.md](docs/look-and-feel.md);
  research and measured contrasts: `docs/design.md`.

---

## 12. Tests

- `python -m pytest -q` (about 3 minutes on Windows); Settings → Advanced → Run tests runs the same suites with plain-language
  results (`app/selftest.py`). GitHub runs the offline tests on Windows and macOS for every push and pull request.
- Latest full local run (V7.55, Windows, Python 3.15): see `docs/tests.md`. A hanging test usually means a modal dialog
  opened in the hidden window. On Windows, delete test files with `remove_when_free`, not a bare `unlink()`.
- Not covered by automatic tests: real sound output by ear, real downloads through the page (online tests only with
  `--online`), the look of the app (checked by eye), a real double-click start of the packaged app (GitHub only starts
  it off-screen; `docs/packaging.md` section 7). Full history and known flaky cases: `docs/tests.md`.

---

## 13. Versions, changelog and git

- Version in `core/__init__.py` (`__version__`), **semver since 8.0.0** (PATCH fix, MINOR feature, MAJOR breaking),
  shown as `v.8.0.0` in the window title (`core.shown_version`). 7.75 and earlier counted in hundredths; the updater
  (`releases.version_key`) reads both. **Only code changes bump the version**; doc-only changes keep it.
- Each version gets a `CHANGELOG.md` entry, newest first, in plain language (what the owner will notice).
- Commit messages start with the version (`v.8.0.1: …`). Each change goes on its own new `codex/` branch, pushed to GitHub
  (`drglovedemo/audio-multitool`). Once GitHub's Windows and macOS tests pass, merge into `main` (`--no-ff`) and push
  without asking; never merge a red run. Doc-only changes merge without waiting for the run.
- **The repository is public on purpose** (owner's decision, 12 December 2026): GitHub gives public projects unlimited
  Actions testing time, and a private one ran out of minutes after a big day's work. Self-update also reads the releases
  list without signing in. So: **never commit secrets or personal data** (`.gitignore` covers `.env`, `HANDOFF.md`;
  no email, user names or home paths in files or commit messages; commits use the GitHub no-reply address).
  Licence: **GPL-3.0-or-later** (`LICENSE`; `THIRD-PARTY-NOTICES.md`; both are shipped inside the packaged app by
  `packager/recipe.py` `licence_datas()`). mutagen is GPL-2.0-or-later, which is why the app is GPL.
- **Releases:** only when the owner says "release": `packager/release.py` publishes `V<version>` from `main`'s newest
  green Build apps run with the same files. Changes merged between releases share one upcoming version and one
  CHANGELOG entry: `docs/packaging.md` section 5.1.
- Line endings **LF** (`.gitattributes`); Python's `write_text` on Windows writes CRLF, so write bytes.
- **Package versions:** change `requirements-lock.txt` (and `packager/requirements-build.txt`) together with
  requirements.txt, as in `docs/packaging.md` section 1; GitHub's tests and builds must pass on both systems.

---

## 14. Recipes

How to add a tool, owner-facing text, a setting or a tag field, change the colours or measure speed: [docs/recipes.md](docs/recipes.md).
Short version: new text always goes in the area's `texts.py` and `texts_es_mx.py`; files are written only through `ctx.guard()`.

---

## 15. Windows and macOS

One codebase. Differences live in `core/system.py` or behind `os.name`: start-up (AppUserModelID vs Mac app name and
Homebrew PATH), "Open with" (registry vs document types), cancel (`taskkill /T` vs process groups), settings folder,
fonts and icons, key names (Ctrl vs ⌘), sign-in browsers (+ Safari on Mac), the packaged app (folder + .exe vs .app),
setup downloads (`app/setup/sources.py`; Mac: Apple silicon only, ffmpeg signature checked), the update helper
(PowerShell vs `/bin/sh`; Mac zip unpacked with `ditto`). Homebrew's ffmpeg has no `libvorbis`
(the Ogg Vorbis preset hides itself). Full table and Mac notes: `docs/platforms.md`. Don't break Windows when changing it.

---

## 16. Lessons learned

Qt and Windows/Mac traps hit before (widgets shown before they have a parent, Explorer starting copies that arrive at
different times, …): `docs/lessons.md`. Search it before changing start-up, the window, or file opening.

---

## 17. Map of `docs/` (read only when relevant)

| File | What's in it (old section numbers kept) |
|---|---|
| [docs/app-and-core.md](docs/app-and-core.md) | 5 start-up step by step and timings, 6 every `app/` file, 7 every `core/` file |
| [docs/tools.md](docs/tools.md) | 8 each tool in detail (8.1 Download … 8.5 Player and EQ) |
| [docs/recipes.md](docs/recipes.md) | 14 recipes: add a tool, text, setting, tag field; change colours |
| [docs/layout.md](docs/layout.md) | 3 every file and folder with its purpose |
| [docs/look-and-feel.md](docs/look-and-feel.md) | 11 full look-and-feel notes: colours, buttons, icon, motion, main window frame |
| [docs/design.md](docs/design.md) | 11 theme, style roles, design research, Player/EQ direction, motion |
| [docs/tests.md](docs/tests.md) | 12 every recorded test run, what was and wasn't checked |
| [docs/platforms.md](docs/platforms.md) | 15 full Windows/macOS table and Mac notes |
| [docs/lessons.md](docs/lessons.md) | 16 gotchas and lessons learned |
| [docs/player-roadmap.md](docs/player-roadmap.md) | Player/EQ plan, decisions and measurements (phases 0-6 done; phase 7 only on request) |
| [docs/performance-audit.md](docs/performance-audit.md) | Speed measurements and speed-ups P1-P7 |
| [docs/redesign-plan.md](docs/redesign-plan.md) | Redesign steps 1-7 (palette, controls, sidebar now-playing panel, Settings, Download, icon), research, handoff prompt; mock-up in `docs/mockups/` |
| [docs/translation.md](docs/translation.md) | English/Spanish (Mexico): approach, how the language is chosen, what is translated, how-to for one more tool, glossary, remaining sessions |
| [docs/refresh-plan.md](docs/refresh-plan.md) | Plan (V7.7): no rebuild; switch to semver via a bridge release, faster releases, redesign of the look |
| [docs/packaging.md](docs/packaging.md) | Packaged app (PyInstaller): choice, what differs inside it, first-time setup and program sources (3.1), self-update (3.2), Mac signing, the lock and Python version |
| [docs/OWNER-CHECKS.md](docs/OWNER-CHECKS.md) | One checklist of everything only the owner can check by hand (10-minute round first), with the open "not checked" items by version |
