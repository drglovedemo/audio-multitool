# Audio Multitool: Architecture

How the app is organized, so a new chat, AI session or computer can pick up the work without re-reading all the code.
**Keep it current and short (about 300 lines):** update it in the same commit as any change it describes; put long
material (details, research, test history, lessons) in `docs/` and link it. The map of `docs/` is in section 17.

Last updated: v.8.4.0 (11 December 2026, English and Spanish (Mexico): language step, Settings → Language).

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

## 3. Folder layout (every file)

```
audio-multitool/
├── run.pyw, requirements.txt, pytest.ini, conftest.py (shared test fixtures: isolated settings, generated audio)
├── requirements-lock.txt, .python-version   Exact package versions installed everywhere; the one Python version
├── packager/                The packaged app (docs/packaging.md): recipe.py (what goes in), audio_multitool.spec
│                            (PyInstaller), build.py, check.py (start check + timing), requirements-build.txt
├── README.md                Owner-facing overview and setup (Windows and Mac)
├── CHANGELOG.md             Update log, newest first; version-number rules at the top
├── ARCHITECTURE.md          This file
├── CLAUDE.md / AGENTS.md    AI instructions: Claude (project rules only) / Codex (owner's general rules + same project rules)
├── cloud-setup-script.sh    Local only, not in git: writes the owner's global AI rules into a cloud session
├── docs/                    Long material, read only when relevant (map in section 17)
├── perf/                    Speed-measuring tools for docs/performance-audit.md (not the app, not run by tests):
│                            bench.py, memory.py, results-darwin.json, open_timing/ (drive.py, verify.py, probe/)
├── .gitattributes (LF), .gitignore (caches, .venv, settings, shortcuts, icons, all audio/video/images)
├── .github/workflows/      tests.yml: tests on windows-latest and macos-latest (ffmpeg + yt-dlp); build.yml: builds
│                            the packaged app on both, starts it with its check, offers it under Artifacts (30 days);
│                            setup-online.yml: real program installs on both when the setup code changes
├── .venv/, Audio Multitool.lnk, Audio Multitool.app/, assets/*.ico, build/, dist/   Generated locally; not in git
│
├── app/                     The window
│   ├── main.py              main(): hand-over, QApplication, language (use_language), theme, MainWindow, event loop
│   ├── texts.py             Texts of the window shell and the Settings page (+ texts_es_mx.py: Spanish, v.8.4.0)
│   ├── window.py            MainWindow, Navigator (sidebar + pages), ToolError page, LogSink, excepthook
│   ├── titlebar.py          Main window's top strip, Windows window buttons and drag/resize hit tests, Mac drag
│   ├── registry.py          Finds tools/<name>/tool.py files; imports tool widgets
│   ├── activity.py          BottomBar, MessagePopup (messages while the status bar is off), ActivityDrawer,
│   │                        ActivityPanel (job list), LogView; ACTIVITY_KEYS (Ctrl/⌘+J)
│   ├── settings_page.py     Settings page: grouped rows (Files, Programs, Downloads, App, Advanced), fold-outs
│   ├── selftest.py          Runs pytest in a subprocess for Settings → Advanced → Run tests
│   ├── handover.py          Hands files to the running copy before Qt loads (socket/pipe); server_name()
│   ├── single.py            One running copy: claim() (lock file + local socket), Incoming (files in order)
│   ├── fileassoc.py         "Open with" for audio files: Windows HKCU registry values; Mac document types + lsregister
│   ├── tray.py              Tray icon (Show / Mini player / Quit) while "close to tray" is on or after a hidden start
│   ├── autostart.py         Start with Windows: HKCU Run value starting run.pyw --background (or the packaged exe)
│   ├── launch.py            What starts this copy: .venv pythonw + run.pyw, or the packaged program (sys.frozen);
│   │                        start_new_copy (Restart now after a new language)
│   ├── startcheck.py        Only with AUDIO_MULTITOOL_CHECK: report what loaded once the window is up, then quit
│   ├── shortcut.py          Windows .lnk + .ico, or Mac .app + .icns
│   ├── setup/               Language step + installs missing programs (V7.3): texts.py (every text; Spanish in
│   │                        texts_es_mx.py),
│   │                        sources.py (publishers' addresses; no Qt), install.py (download, checksum, unpack,
│   │                        signature, test start, move in; no Qt), runner.py (install jobs), window.py (setup window)
│   └── update/              Self-update of the packaged app (V7.45): texts.py (every text; + texts_es_mx.py), releases.py (GitHub's
│                            release list, versions, once a day; no Qt), prepare.py (can it be replaced, download,
│                            checksum, unpack, test start; no Qt), swap.py (helper script that swaps the app after it
│                            closes, its report; no Qt), runner.py (checks, update job, restart), panel.py (Settings →
│                            Updates, restart question)
│
├── core/                    Shared by every tool; tools import only from here
│   ├── __init__.py          __version__ (shown beside Settings and in the system window title)
│   ├── errors.py            MultitoolError and subclasses (messages are for the owner)
│   ├── language.py          English / Spanish (Mexico): register, use, Plural, from_system (no Qt; v.8.4.0)
│   ├── texts.py             core's owner-facing texts: errors, proc, widgets, Details window, cover picker, column menu,
│   │                        notes after adding files (bus), media and encode messages (+ texts_es_mx.py)
│   ├── system.py            Windows/Mac differences (IS_MAC, settings folder, PATH, names, browsers, deno hint)
│   ├── settings.py          settings.json: load/save, per-tool sections, change listeners
│   ├── safety.py            OutputGuard: the only way files get written; manifest of created files
│   ├── proc.py              Running ffmpeg/ffprobe/yt-dlp: find, run, stream, cancel (kill tree)
│   ├── programs.py          The needed programs, the app's programs folder, which are missing (fast, no Qt)
│   ├── jobs.py, parallel.py Background Job/JobManager; run_all (many at once, order kept), NameOrder
│   ├── media.py             ffprobe reading; audio fingerprints proving audio didn't change
│   ├── folders.py, foldertree.py  Grouping songs by folder (no Qt); expandable folder/song rows
│   ├── encode.py            FFmpeg conversion engine (encoders, presets, validation, convert)
│   ├── tags.py              mutagen read/write for ID3, MP4, Vorbis, ASF (+ WAV/AIFF chunks)
│   ├── bus.py               "Send to" and "Play" between tools (Qt signals)
│   ├── toolkit.py           ToolSpec (what a tool declares) and Context (what a tool receives)
│   ├── theme.py, icons.py   Palette, style sheet, app icon, .ico/.icns writers; line icons drawn for Mac
│   ├── style.py             AppStyle (Fusion + painted check boxes with a check mark, rounded drop-down lists,
│   │                        menus and tooltips, their opening animation, the hover fade of buttons and of text,
│   │                        drop-down and number boxes)
│   ├── widgets.py, flow.py, columns.py  UI helpers (incl. Switch, FoldButton, MenuButton, SplitButton,
│   │                        SettingRow/FoldRow/SettingGroup, ProgressCellDelegate, TagDelegate, RowFadeIn: new list
│   │                        rows fade in); wrapping button rows
│   │                        (add_stretch: right-hand part); resizable/hideable columns
│   ├── details.py, album_form.py        Shared Details window (Ctrl/⌘+I); CoverPicker
│   ├── motion.py            Animations: durations, ease-out, enabled() (setting, reduce motion, tests); page_in
│   │                        (page change), popup_in (menus and drop-down lists opening)
│   └── startlog.py          Start-up timing log for starts with songs (startup-times.log, last 30)
│
├── tools/                   Each tool: __init__.py, tool.py (TOOL = ToolSpec), logic.py (no Qt), ui.py, cli.py +
│   │                        __main__.py (not the Player), tests/
│   ├── downloader/          + album_ui.py (Download as album popup), artwork_ui.py (SoundCloud artwork window),
│   │                        texts.py (every text of the tool; Spanish in texts_es_mx.py)
│   ├── library/             + export_ui.py (Apple/Spotify export popup), texts.py (every text of the tool; Spanish in
│   │                        texts_es_mx.py; the export report file's lines stay English)
│   ├── converter/           texts.py (every text of the tool; Spanish in texts_es_mx.py)
│   ├── analyzer/            + dsp.py (tempo/key maths, numpy only), texts.py (every text; Spanish in texts_es_mx.py)
│   └── player/              ui.py, logic.py (queue), stream.py (ffmpeg decoder thread), output.py (sound thread,
│                            QAudioSink), eq.py (filters, numpy/scipy), eq_presets.py (no numpy: read at start-up),
│                            eq_ui.py (EQ row + fold-out panel), levels.py (the playing song's moving level marks),
                            nowplaying.py (big view), mini.py + mini_texts.py (the mini player; the words the page
                            shares with it), texts.py (every other text; Spanish in texts_es_mx.py and mini_texts_es_mx.py,
│                            built when first opened), dock.py (sidebar), compact.py (shared controls); tests/ has a fake sound card
│                            and decoder
│
└── tests/                   Tests for app/ and core/: window and jobs, folders, Play/Send between tools, encode,
                             parallel, safety, tags, Windows/Mac differences, reliability (disk full etc.), keyboard
                             and screen readers, Details, layout at 960×600, motion, open files / one copy, selftest,
                             program setup (test_setup.py: fake downloads; real ones with --online), self-update
                             (test_update.py: fake releases; the helper script really runs on a fake app folder),
                             palette contrasts and controls (test_controls.py: buttons, Switch, FoldButton, check boxes, lists),
                             the app icon (test_icon.py: sizes, three bars and no dot when small, .ico/.icns),
                             Settings page and Status bar setting (test_settings_page.py: groups, fold-outs, pop-up, Ctrl+J);
                             languages (test_language.py: every text in both, fallback, language step, Restart now;
                             test_layout.py's 960×600 page checks run in English and Spanish);
                             each redesigned page's layout is in tools/<tool>/tests/test_page_layout.py (Download,
                             Library, Convert, BPM & Key)
```

Per-file test lists and each tool's internals: `docs/tools.md` and `docs/app-and-core.md`.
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
- **Main window title bar (v.8.3.0):** `app/titlebar.py` extends the page into the title area on Windows and macOS.
  Windows keeps its native frame. The app draws its caption buttons and returns native hit-test results for the top
  resize edge and the drag areas. Windows 11 suppresses the frame outline through DWM. The native size adjustment
  runs only with the Windows Qt plugin. macOS keeps its system buttons and uses the top strip and sidebar name for
  dragging and double-click zoom. Linux uses its system bar.
- **Windows window transitions (v.8.3.2):** keep the native caption style in windowed mode and send system commands
  from the minimize and maximize/restore buttons. F11 switches fullscreen, hides the strip, and restores the prior
  window state on exit. The page fades through `core.motion`.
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

- **"Studio amber" (v.8.1.0, owner's choice):** warm graphite `#131211` with one amber accent `#f2a93b`, like a VU
  meter's glow on studio hardware; all shades mixed from five colours at `PALETTE = palette_from(...)` in
  `core/theme.py`. Reason: a tool for long listening/editing sessions; calm and readable, with some personality. Amber
  only for the main button, playing state, switches that are on, progress and the sidebar's marker; selected rows and
  the open page use quiet tints. No gradients, glow, glass or shadows; layers differ by shade and a thin line.
- One style sheet (`theme.QSS`); widgets styled by **role properties** (`label(..., 'dim')`, `button(..., role='ghost')`).
  Three button kinds: main (`primary`), normal (no role), quiet (`ghost`, `icon`); disabled = dashed outline. One
  control height (32 px), control radius 6 px. `core/style.py` (`AppStyle`, set in `app/main.py`) paints what a style
  sheet can't: check boxes with a check mark and rounded drop-down lists. On/off settings get `widgets.Switch`;
  fold-outs open from a quiet `widgets.FoldButton` ("Adjust bands ›", the › turns while open). Settings-style pages use
  `SettingGroup` (heading + one frame, thin lines between rows) of `SettingRow`s (title, dim note, control on the right;
  `FoldRow` folds out more rows), never one box per setting. A button with a menu is a `MenuButton` (drawn ▾); a main
  button with other ways to do it is a `SplitButton` (Download + ▾ "Download as album").
- **Every button (owner's rule, 11 December 2026):** rounded corners and a 100 ms hover fade, plus pressed, focus and
  disabled looks; square corners only where two buttons join and on the Windows window buttons. A new kind of button
  gets its hover steps and fade in the same change (`docs/design.md`; checked by `tests/test_controls.py`).
- Text contrast 4.5:1 or better (measured). Dense, table-first pages; no hero, intro or filler text.
- **App icon (v.8.1.0):** amber level bars and a light dot on a dark rounded square, from palette shades only; three
  thicker bars and no dot at 24 px and below (`theme._draw_icon`, `SMALL_ICON`). One drawing for every size, written to
  `.ico` (`save_ico`) and `.icns` (`save_icns`); on a Mac it is drawn with `MAC_ICON_MARGIN` (10 % empty on every side,
  as macOS expects) in the Dock and the `.icns`. Reason: one simple metaphor (a level meter, like the amber glow), flat
  layers, a rounded square so macOS 26 shows it unboxed; the bars stay readable on a dark taskbar.
- Native fonts (Segoe UI on Windows, system font on a Mac, pt × 4/3 there); simple line icons, no emoji.
- Motion only to remove a visible jump, short ease-out, off with Reduce Motion (`core/motion.py`). Since step 6: pages
  fade in and rise 6 px, the sidebar marker (`QFrame#NavMarker`) slides, menus and drop-down lists fade in, buttons fade
  their hover colours (two in-between looks per kind, `theme.hover_steps`, stepped by `core/style.py`). Since v.8.2.0:
  text, drop-down and number boxes fade their hover outline the same way; new rows of the four list pages fade in
  (`widgets.fade_new_rows`: a short-lived layer in the list's colour over each new row, so every page's own delegates
  stay as they are; at most 60 rows, never just after start-up); the Player's playing song has three amber level marks
  that move while it plays (`tools/player/levels.py`, timer only while playing and the list shows). Menu items' own
  highlight does not fade (the style sheet draws it). Tooltips are see-through windows with 6 px corners (`round_tip`).
- List pages (Library, Convert, BPM & Key) share one toolbar: Add files…/Add folder… normal, Remove/Clear quiet, then
  `FlowRow.add_stretch()` and the page's tools quiet on the right; the main action bottom right says what it does
  ("Convert 3 files"). Menus have 10 px corners (`style.round_menu`) and a `menu_hover` shade under the mouse.
- **Redesign (all 7 steps built):** `docs/redesign-plan.md` (steps 1-7 built in v.8.1.0: palette and controls; the Player's
  header and equalizer row, an Equalizer switch, preset and "Adjust bands ›" folding out the sliders with Limiter, Reset
  and the band buttons; the sidebar panel; the Settings page and the Status bar setting; the Download page, one row with
  Download ▾, "More options ›" folding out (remembered), one Open folder ▾; Library & Tags, Convert and BPM & Key with
  the shared toolbar, Export for ▾, per-row progress, Camelot tags; rounded menus and the animations; the app icon: step 7, the last: complete);
  target look in `docs/mockups/redesign.html`.
- Full research, measured contrasts, Player/EQ direction and motion rules: `docs/design.md`. General findings shared by
  the owner's projects: `~/.claude/design-notes.md`.

---

## 12. Tests

- `python -m pytest -q` (about a minute); Settings → Advanced → Run tests runs the same suites with plain-language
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
  without asking; never merge a red run. Doc-only changes merge without waiting for the run. **Exception:** the
  redesign's steps stay on branch `codex/redesign`, pushed with `[skip ci]` and unmerged, until the owner says the
  whole redesign is done; then GitHub's tests run once before the merge (`docs/redesign-plan.md`).
- **Releases:** only when the owner says "release": `packager/release.py` publishes `V<version>` from `main`'s newest
  green Build apps run with the same files. Changes merged between releases share one upcoming version and one
  CHANGELOG entry: `docs/packaging.md` section 5.1.
- Line endings **LF** (`.gitattributes`); Python's `write_text` on Windows writes CRLF, so write bytes.
- **Package versions:** change `requirements-lock.txt` (and `packager/requirements-build.txt`) together with
  requirements.txt, as in `docs/packaging.md` section 1; GitHub's tests and builds must pass on both systems.

---

## 14. Recipes

- **Add a tool:** `tools/<name>/` with `__init__.py`, `tool.py` (`TOOL = ToolSpec(id=, title=, order=, widget=
  'tools.<name>.ui:<Class>', description=)`), `logic.py` (no Qt), `ui.py` (a `QWidget` taking `ctx`; call
  `widgets.page(self)`), optional `cli.py` + `__main__.py`, `tests/`. Add a sidebar glyph in `theme.ICONS` and a drawing
  in `core/icons.py`; write only through `ctx.guard()`; slow work with `ctx.jobs.submit`; add the tests folder to
  `selftest.SUITES`; update this file, README and CHANGELOG.
- **Add or translate owner-facing text:** a constant in the area's `texts.py` and its Spanish in `texts_es_mx.py`
  (same name and `{fields}`); never a bare string in the code. Translating a whole tool: `docs/translation.md`.
- **Add a setting:** global → `settings.DEFAULTS` + a control in `SettingsPage`; tool-only → the tool's `DEFAULTS` +
  `settings.current().section/update_section('<tool>')`.
- **Add a tag field:** `tags.FIELDS` + the per-format key maps + read/apply functions + library `COLUMNS`/`FIELD_ORDER`
  and a cell in `LibraryTab.editor_cells` +
  tests in `tests/test_tags.py`.
- **Change the colours:** the five colours in `theme.PALETTE`; re-measure contrast (`tests/test_access.py`,
  `tests/test_controls.py`) and update the measured values in `docs/design.md`.
- **Measure speed:** `perf/bench.py` and `perf/open_timing/` (see `docs/performance-audit.md`).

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
