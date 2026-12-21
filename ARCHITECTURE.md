# Audio Multitool: Architecture

How the app is organized, so a new chat, AI session or computer can pick up the work without re-reading all the code.
**Keep it current and short (about 300 lines):** update it in the same commit as any change it describes; put long
material (details, research, test history, lessons) in `docs/` and link it. The map of `docs/` is in section 17.

Last updated: v.8.6.1 (17 December 2026; speed round: no application-wide event filters, pages built in place).

---

## Start here (short version)

- **What:** a PySide6 desktop app with five tools (Download, Library & Tags, Convert, BPM & Key, Player) and Settings.
  One codebase for Windows and macOS.
- **Layout:** `app/` is the window shell; `core/` is shared code; `tools/<name>/` is one tool each (`logic.py` does the
  work, `ui.py` is the screen, `cli.py` the command line, `tests/` its tests). Tools import only from `core`, never from
  each other; they talk through `core/bus.py`.
- **Ground rules (section 4):** source files are never changed (except by the owner's explicit "to original" buttons,
  rule 1); every file the app writes goes through `OutputGuard`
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
| **Library & Tags** | `tools/library` | Reads/edits tags with **mutagen**, sorts/renumbers, exports for **Apple Music** (AAC 256k) or **Spotify** (MP3 320k); *Save to original* (v.8.8.0) writes edits into the files themselves (ground rule 1). |
| **Convert** | `tools/converter` | Converts between audio formats with **ffmpeg** (presets or any encoder/container); *Convert next to originals* (v.8.8.0) writes into each source's folder (ground rule 1). |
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

**External programs:** `ffmpeg`/`ffprobe`; `yt-dlp` (since v.8.6.2 setup installs the Windows folder build into `programs\yt-dlp\`,
~0.65 s per start against ~2.2 s for the one-file exe, which is still found if already there; never run it on the GUI
thread or at start-up); `deno` (yt-dlp needs it for YouTube; the app only checks it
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
│   │                        settings_page.py, selftest.py (Run tests), single.py/handover.py (one running copy), focus.py (bring the window forward when songs are opened; setting `bring_forward_on_open`),
│   │                        tray.py, autostart.py, fileassoc.py, rightclick.py (Explorer "Add to queue"), launch.py, startcheck.py, shortcut.py, texts*.py,
│   │                        parts.py (shared look parts: status lines with icons, error block, questions)
│   ├── setup/               Language step + installs missing programs (no Qt in sources.py, install.py)
│   └── update/              Self-update of the packaged app (releases.py, prepare.py, swap.py, where.py: no Qt)
├── core/                    Shared by every tool; tools import only from here: settings, safety (OutputGuard), proc,
│                            programs, jobs, media, encode, tags, bus, toolkit, theme/style/widgets/motion, fonts,
│                            skins/ (one file per skin) + skinpicker (its cards),
│                            icons/lucide (Lucide icons), language, texts*
├── tools/                   One folder per tool: downloader, library, converter, analyzer, player. Each has
│                            tool.py (TOOL = ToolSpec), logic.py (no Qt), ui.py, cli.py + __main__.py (not the Player),
│                            texts*.py, tests/. The Player has more files (stream, output, eq, mini, dock...)
├── tests/                   Tests for app/ and core/ (window, jobs, safety, tags, setup, update, language, layout...)
├── packager/                The packaged app: recipe.py, audio_multitool.spec, build.py, check.py, release.py
├── assets/fonts/, icons/,   The app's own fonts (OFL, licences beside them; the skins' in fonts/skins), the drop-down arrow
│          skins/           images and the Jukebox skin's metal; packaged
├── design/                  Style tile, hidden screenshots (shots_qt.py, scenes.py + scenes_<area>.py), font/icon
│                            generators (not the app)
├── perf/                    Speed-measuring tools (not the app, not run by tests)
├── docs/                    Long material, read only when relevant (map in section 17)
├── .github/workflows/       tests.yml (Windows + Mac), build.yml (packaged app), setup-online.yml (real installs); all read-only (`permissions: contents: read`)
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
   **One exception, asked for file by file (v.8.8.0):** Library's "Save to original" (after a question) goes through
   `OutputGuard.copy_original_in` + `replace_original` only: refused if the file changed since it was loaded (size,
   time, SHA-256) or is read-only; a backup copy goes into `Originals backup` first; the new version is staged as a
   hidden file beside the original and checked; the original goes to the Recycle Bin / Trash (`move_to_trash`, Qt),
   then the new version is renamed into its place; any failure puts the old version back. The backup copy is removed
   only when the old version is found byte for byte in the Recycle Bin (on a Mac the Trash usually cannot be read, so
   it stays).
   Convert's "next to originals" uses `publish_beside` (rule 3 still holds), and for a file already in the target
   format `stamp_original` + `replace_original`. Both are logged in `.multitool-changes.jsonl`.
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
    (list in `docs/app-and-core.md`, section 5). No application-wide Python event filter (`app.installEventFilter`):
    it puts every event of every widget through Python (v.8.6.1 removed two; ~0.15 s each on Windows). Watch only
    the window or widget concerned, and build a page with its final `parent`.

---

## 5. Main flows

- **Add to queue (v.8.7.0, Windows):** `rightclick` writes per-user verbs (audio extensions' `SystemFileAssociations`,
  `Directory`) that run `run.pyw --queue "%1"`; the copy hands the item over with `"queue": true`, `single.Incoming`
  gathers a selection (`queued` signal) and `MainWindow.queue_paths` → Player `queue_files` appends without playing.
- **Start:** `run.pyw` → `app.main.main()`: hand files to a running copy before Qt loads (`handover`), else create
  `QApplication`, claim the single copy (`single`), choose the language (`use_language`: saved, else the computer's),
  build `MainWindow` (tools found by `registry`, Settings last), show it. **v.8.6.2:** only the page shown first is built
  before `show()` (the Player when songs were opened); the other tool pages wait as empty pages and are built one per
  event-loop turn right after (`build_rest`; after the first sound when songs were opened), or at once when clicked or
  sent files (`tool_widget`). Tests and screenshots build every page at once (`MainWindow()`; `build_all()`).
  After the window is up: check programs (200 ms, on a thread), open the setup window if no language was chosen yet (language step
  first) or a program is missing (250 ms; a hidden start asks for the language once the window is first shown),
  sweep temp folders (1.5 s), warm up the Player's sound thread; self-update (packaged app): confirm a
  just-finished update at once, then the quiet once-a-day check 5 s later on a thread.
  Started with songs: `ffmpeg -version` runs in the background before Qt loads (wakes a cold FFmpeg early), and
  `core/startlog.py` writes each step's time to `startup-times.log` once the first sound plays.
  Whole start ~0.36 s on the Mac; on Windows (v.8.6.1, offscreen) ~0.69 s to the first paint. Step-by-step and timings: `docs/app-and-core.md`.
- **A tool's work:** the page collects files → `ctx.jobs.submit(...)` runs `logic` in the background → writes through
  `ctx.guard()` → rows update through Qt signals → Activity shows progress and the log.
- **Between tools:** "Send to" / "Play" / "Edit tags" go through `core.bus.Bus`.
- **Self-update (V7.45, packaged app only):** Settings → Updates → Check → Update (download, SHA-256 check, test start of
  the new copy) → "Restart to finish?" → a helper script swaps the folders and puts the old copy back if it fails: `docs/packaging.md` 3.2.
- **Sidebar playback, status bar setting, main window frame, language switch, mini player:** the Player's sidebar panel and
  floating mini player share `tools/player/compact.py`; `status_bar` off turns messages into 4 s pop-ups; the page extends into
  the title area (`app/titlebar.py`); a language change needs **Restart now**. Full text: `docs/app-and-core.md` 5.1.
- **Playback:** the Player decodes with ffmpeg on a decoder thread per song and plays on its own long-lived sound thread
  (not a Job); the EQ runs in that path. The sound thread ticks every 5 ms only while something plays and sleeps when
  stopped or paused; an old song's ffmpeg is stopped on a helper thread, and closing waits for it (V8.6.1). It plays on
  the system default output, or on one the owner chose with the output key at the end of the equalizer row (v.8.8.0, labelled since v.8.8.1; a missing one falls back
  to the default until it returns; the list is read on the sound thread). Details: `docs/tools.md` section 8.5 and
  `docs/player-roadmap.md`.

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
- Frequent progress (yt-dlp prints a line per step) is calmed before it reaches widgets: the Download page shows a
  downloading song's newest report at most 10 times a second, results at once (`docs/tools.md` 8.1). Long lists paint
  their progress bars with a delegate instead of a widget per row (Download, v.8.6.1; Convert's status bars likewise).

---

## 10. Data on disk

| What | Where |
|---|---|
| Settings | `%APPDATA%\Audio Multitool\settings.json` (Windows), `~/Library/Application Support/Audio Multitool/settings.json` (Mac). `cookies_browser` holds only a browser name, never sign-in data; `language`: `en`, `es-MX`, or `null` until chosen (v.8.4.0); `skin`: a key of `core/skins` (v.8.9.0) |
| (settings problems) | A damaged `settings.json` is moved to `settings.broken-<date>.json` beside it and the standard settings are used; the window says so once (`Settings.problem`, `MainWindow.report_settings_problem`). A file that cannot be read right now is left alone and not written over during that run |
| Download history | `download-archive.txt`, `video-archive.txt` next to settings.json |
| Start-up times | `startup-times.log` next to settings.json: one line per start with songs (each step's seconds), last 30 |
| Installed programs | `programs\` next to settings.json (`core/programs.py`): ffmpeg, ffprobe, yt-dlp (Windows: a `yt-dlp` folder, v.8.6.2), deno installed by the setup window; `.setup-*` temporary folders while installing (leftovers over 24 h deleted by the next install). Tests use their own (it follows `AUDIO_MULTITOOL_CONFIG`) |
| Output folder | Default `~/Music/Audio Multitool`; subfolders `Downloads`, `Videos`, `Albums`, `Artwork`, `Tagged`, `Converted`, `Apple Export\<name>`, `Spotify Export\<name>`, `Reports` |
| Manifest | `<output>\.multitool-manifest.json` (a damaged one is kept as `.multitool-manifest.broken-<time>.json`) |
| Changes to the owner's files | `<output>\.multitool-changes.jsonl` (one line per replaced original or file made beside one, v.8.8.0; `OutputGuard.changes()` reads it, skipping damaged lines); old versions that could not go to the Recycle Bin: `<output>\Originals backup` |
| Temp work folders | `<output>\<subfolder>\.multitool-*` (deleted after each job; leftovers over 24 h swept after start-up) |
| Packaged app | Wherever the owner puts it (README: `%LOCALAPPDATA%\Programs\Audio Multitool`, `/Applications`); stores nothing there: same settings and files as the source version |
| More | Launchers and icon, packaged-app location, self-update files, Start with Windows (registry), "Open with", the one-copy lock: `docs/app-and-core.md` 10.1 |

The app has no secrets (no API keys or passwords); never commit the owner's files, settings or shortcuts.

---

## 11. Look and feel (chosen direction)

- **"Hi-fi silver" (v.8.5.0):** light aluminium greys, ink-black main keys, ONE dark display look (status bar and the Player's
  sidebar panel). **Read `DESIGN.md` before any UI work**; the approved style tile is `design/style-tile.html`.
- **Skins (v.8.9.0):** six looks in `core/skins`, one file each (palettes for light and dark, fonts, corners, extra style rules);
  "Hi-fi silver" is the default. `theme.apply(mode, skin=key)` switches live. Fonts and corner sizes come from the skin: write
  `theme.RADIUS`, never import the value; words in list rows use `theme.LIST_TEXT` / `LIST_DIM`. How to add one, sources and
  rules: `docs/skins.md`. Tests: `tests/test_skins.py`.
- **Light and dark (v.8.6.0):** `core/theme.py` holds both palettes (`LIGHT`, `DARK`, same role names, tested) and one live
  `PALETTE` dict that `theme.apply(mode)` refills in place (`system`/`light`/`dark`; Settings → App → Appearance, setting
  `appearance`, default `system`; Qt's `colorSchemeChanged` is followed while it is `system`). `apply` sets the body font
  (`theme.app_font()`, the application's font, not a sheet rule) and Qt's palette, takes the app style sheet off and sets the
  rebuilt one (twice as cheap as changing it in place: Qt restyles each widget twice instead of ~10 times; visible windows
  stop drawing meanwhile), maps palette colours stored in list items to the new palette, calls `retheme()` on every widget
  that has one, and emits `theme.signals.changed`. Every sheet change gives menus, lists and tooltips the platform's fonts
  again; `core/style.py` calls `theme.hold_font()` when Qt installs the style, before widgets are restyled (v.8.6.1). Rule: never copy a colour at import; read `PALETTE[...]` (or
  `theme.TEXT` etc., looked up live) when you build or paint, and for anything made from colours that a style sheet cannot
  reach (icons, a widget's own sheet) use `theme.bind(widget, build)`, which runs `build` now and on every switch. The app
  icon always uses the light palette. `design/shots_qt.py --skin mono --mode dark --lang es` takes the hidden pictures.
- Every colour is in `PALETTE` (`core/theme.py`), and so are the Player's sizes and font names (v.8.5.1); one style sheet
  (`theme.QSS`); widgets styled by **role properties** (`label(..., 'dim')`, `button(..., role='ghost', icon='add_file')`).
  Fonts ship in `assets/fonts` (`core/fonts.py`); Lucide icons (`core/lucide.py`, `core/icons.py`).
- **Number boxes (v.8.5.4):** never a bare `QSpinBox`; use `core/stepper.py` `Stepper` (round − / + buttons around the number,
  same calls as a QSpinBox; looks in `theme.py`, role "stepper"; `tests/test_stepper.py`).
- **Every button (owner's rule, 11 December 2026):** rounded corners, a 100 ms hover fade, pressed, focus and disabled looks;
  a new kind of button gets its hover steps in the same change (`tests/test_controls.py`). Text contrast 4.5:1 (`tests/test_access.py`).
- **Hidden screenshots:** `python design/shots_qt.py` (`design/scenes*.py`). Full notes: `docs/look-and-feel.md`; research: `docs/design.md`.

---

## 12. Tests

- `python -m pytest -q` (about 3 minutes on Windows); Settings → Advanced → Run tests runs the same suites with plain-language
  results (`app/selftest.py`). GitHub runs the offline tests on Windows and macOS for every push and pull request.
- Latest full local run: top of `docs/tests.md`. Newer tests: `tests/test_small_fixes.py`, `tools/player/tests/test_look.py`
  (the Player's style sheet has no raw `px`/`pt` or font names), `tools/downloader/tests/test_paste_errors.py`, and in
  `tests/test_packaging.py` the licence checks. A hanging test usually means a modal dialog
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
  `packager/recipe.py` `licence_datas()`, and each library's own licence text by `library_licence_datas()`; the build
  stops if one is missing). **A library added to `requirements.txt` must also go into `recipe.LICENCE_LIBRARIES`**
  (a test enforces it). mutagen is GPL-2.0-or-later, which is why the app is GPL.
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
| [docs/skins.md](docs/skins.md) | The six skins: sources, how switching works, adding or removing one |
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
