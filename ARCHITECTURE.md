# Audio Multitool: Architecture

This file explains how the app is organized and how every part works, so that a new chat, a
new AI session or a new computer can pick up the work without re-reading all the code.

**Keep it current.** Whenever a change affects anything described here (a new module, a new
rule, a new setting, a changed flow), update this file in the same commit.

Last updated: V6.8 (7 December 2026, no alert sound for the start-up Ready message; V6.75 added the Start here summary; V6.7 fixed a flaky Windows test; last app code change V6.45, no Play button on downloaded artwork).

---

## Start here (short version)

Read this first; read the numbered sections only for the part you are changing.

- **What:** a PySide6 desktop app with five tools (Download, Library & Tags, Convert, BPM & Key, Player) and Settings.
  One codebase for Windows and macOS.
- **Layout:** `app/` is the window shell; `core/` is shared code; `tools/<name>/` is one tool each (`logic.py` does the
  work, `ui.py` is the screen, `cli.py` the command line, `tests/` its tests). Tools import only from `core`, never from
  each other; they talk through `core/bus.py`.
- **Ground rules (section 4):** source files are never changed; every file the app writes goes through `OutputGuard`
  (`core/safety.py`) and never overwrites; slow work runs in background jobs; start-up stays fast.
- **Run and test:** use the project's `.venv` (`.\.venv\Scripts\python.exe` on Windows, `.venv/bin/python` on Mac).
  `python -m pytest -q`; GitHub runs the offline tests on Windows and macOS.
- **Making a change:** bump `core/__init__.py` `__version__`, add a CHANGELOG entry, update this file in the same
  commit, and use a new `codex/` branch (section 13; recipes in section 14; Windows/Mac differences in section 15).
- **History:** the test results (section 12) and lessons (section 16) are long; search them rather than reading top
  to bottom.

## Contents

1. [What the app is](#1-what-the-app-is)
2. [Running it](#2-running-it)
3. [Folder layout (every file)](#3-folder-layout-every-file)
4. [The ground rules](#4-the-ground-rules)
5. [How the app starts](#5-how-the-app-starts)
6. [The window shell (`app/`)](#6-the-window-shell-app)
7. [Shared code (`core/`)](#7-shared-code-core)
8. [The tools (`tools/`)](#8-the-tools-tools)
9. [Threads and background jobs](#9-threads-and-background-jobs)
10. [Data on disk](#10-data-on-disk)
11. [Look and feel (theme)](#11-look-and-feel-theme)
12. [Tests](#12-tests)
13. [Versions, changelog and git](#13-versions-changelog-and-git)
14. [Recipes: how to add or change things](#14-recipes-how-to-add-or-change-things)
15. [Windows and macOS: what differs](#15-windows-and-macos-what-differs)
16. [Gotchas and lessons learned](#16-gotchas-and-lessons-learned)

---

## 1. What the app is

A desktop app (Python + Qt, using **PySide6**) with five tools and a Settings page:

| Sidebar | Package | What it does |
|---|---|---|
| **Download** | `tools/downloader` | Downloads audio/video with **yt-dlp** from YouTube, SoundCloud and 1,000+ sites. Also *Download as album* and *SoundCloud artwork*. |
| **Library & Tags** | `tools/library` | Reads and edits tags (title, artist, album, track, cover, explicit, etc.) with **mutagen**, sorts/renumbers tracks, and exports for **Apple Music** (AAC 256k .m4a) or **Spotify** (MP3 320k). |
| **Convert** | `tools/converter` | Converts between audio formats with **ffmpeg** (presets or any encoder/container). |
| **BPM & Key** | `tools/analyzer` | Finds each song's tempo (BPM), key and Camelot code, **fully offline** (ffmpeg decodes, **numpy** does the math). |
| **Player** | `tools/player` | Plays songs (and the sound of videos) from a list: play/pause, previous/next, seek, volume, shuffle, repeat, cover and tags of the current song, **Edit tags** (sends it to Library & Tags). Only reads files. A live **equalizer** (3 to 20 bands at typed frequencies, presets, on/off, limiter switch) shapes the sound (see 8.5). |
| **Settings** | `app/settings_page.py` | Output folder, program paths, sign-in for downloads, speed, animations, opening audio files with the app, list of created files, *Advanced → Run tests*. |

It replaced four older separate tools (YouTube Downloader, SoundCloud Downloader, Audio
Converter `audio-converter-codex`, Audio Tagger `audio-tagger-codex`). Some code says
"ported from" or "like the old tagger" because of this.

The owner is not a programmer. They use the app themselves, on Windows and on a MacBook (one
codebase for both, see section 15). Write user-facing text, changelog entries and explanations in
plain language.

**External programs** (not Python packages; found on PATH or set in Settings):
- `ffmpeg` and `ffprobe`: reading, converting and exporting audio.
- `yt-dlp`: downloading. The Windows standalone build unpacks itself at each start, taking
  about 1 s or more when cold; pip and Homebrew installations differ. Never run it on the GUI
  thread or at startup.
- `deno`: yt-dlp needs it for YouTube. The app only checks that it exists.

**Python packages** (`requirements.txt`): `PySide6>=6.12`, `mutagen>=1.48`, `numpy>=2.0` (BPM & Key and the
Player, imported lazily, see 8.4), `scipy>=1.18` (the Player's EQ filters, `tools/player/eq.py`; must be imported only when the
Player plays, never at start-up); for tests
`pytest>=9.2`, `pytest-qt>=4.5`. Developed on Python 3.15 (Windows) and 3.14 (Mac).
Use a project-local `.venv` on both systems. GitHub checks Python 3.14; the installed numpy
and scipy packages require at least Python 3.12, and installed PySide6 supports Python below 3.16.
Versions in `requirements.txt` are minimums,
not a locked environment; package and external-program updates can change behaviour.

---

## 2. Running it

| How | Command / file |
|---|---|
| Normal use, Windows (no console window) | Double-click `Audio Multitool.lnk`, created using `.\.venv\Scripts\python.exe -m app.shortcut --desktop`. Directly opening `run.pyw` uses Windows' Python file association and may miss `.venv` |
| Normal use, Mac | Double-click `Audio Multitool.app` (messages go to `~/Library/Logs/Audio Multitool.log`) |
| Make shortcuts / the Mac app | `python -m app.shortcut` (project folder) or `python -m app.shortcut --desktop`; use the `.venv` Python below. Both launchers store fixed paths: recreate them after moving the project or recreating `.venv` |
| With a console (to see errors) | `python -m app.main` |
| Open files | `python run.pyw file1.mp3 file2.flac`: since V5.1 audio files play in the Player (the first at once, the rest queued, in name order); other existing paths (videos, folders) go to Library & Tags. If the app is already running, they go to that window (`app/single.py`) |
| Open audio files from Explorer/Finder | Settings → Open audio files with Audio Multitool → Set up, then choose the app once in Open with (README; `app/fileassoc.py`) |
| Command line, no window | `python -m tools.downloader --help`, `python -m tools.library --help`, `python -m tools.converter --help`, `python -m tools.analyzer --help`. The Player has no CLI |
| Tests | `python -m pytest -q` (add `--online` to include real downloads; `--online -m online` runs only online tests); or Settings → Advanced → Run tests. GitHub runs the offline tests on Windows and macOS for every push and pull request (`.github/workflows/tests.yml`) |

In this file, `python` in commands means the project's interpreter: `.venv/bin/python` on
Mac, `.\.venv\Scripts\python.exe` in Windows PowerShell. Run commands from the project root;
activation is not needed. Full setup steps are in README.md.

`run.pyw` only adds the project folder to `sys.path` and calls `app.main.main()`.

---

## 3. Folder layout (every file)

```
audio-multitool/
├── run.pyw                  Starts the app without a console window
├── requirements.txt         Python packages (+ notes on the external programs)
├── pytest.ini               Test settings: pythonpath=., testpaths=tests tools, importlib mode, markers
├── conftest.py              Shared test fixtures (isolated settings, generated audio files)
├── README.md                User-facing overview and setup
├── CHANGELOG.md             Update log, newest first; also explains the version-number rules
├── ARCHITECTURE.md          This file
├── CLAUDE.md                Short instructions for AI sessions (points here)
├── AGENTS.md                The same project instructions for Codex; keep aligned with CLAUDE.md
├── PLAYER_ROADMAP.md        Completed Player/EQ plan and findings (phases 0-6 merged; retain as history; phase 7 optional)
├── PERFORMANCE_AUDIT.md     Speed measurements (V5.75), the ranked speed-ups P1-P7 and what each gave (V5.95-V6.25)
├── perf/                    Measuring tools for that audit (not part of the app, not run by the tests)
│   ├── bench.py             Start-up, every tool's work, EQ CPU, window freezes, memory; writes perf/results-<system>.json
│   ├── memory.py            Peak memory of the process (Mac and Windows)
│   ├── results-darwin.json  The Mac baseline (V6.25; V5.75's is in git history)
│   └── open_timing/         drive.py (open → first sound, app closed/open), verify.py (several songs: no interruption,
│                            order), probe/sitecustomize.py (the timing probe, loaded only through PYTHONPATH)
├── .gitattributes           All text files LF (except .bat/.ps1 CRLF)
├── .gitignore               No caches, .venv, settings, shortcuts (.lnk, .app), icons, or any audio/video/image files
├── .github/workflows/tests.yml  Runs the tests on windows-latest and macos-latest (Python 3.14, ffmpeg + yt-dlp)
├── .venv/                   The project's own Python environment on both systems; not in git
├── Audio Multitool.lnk      (Windows) generated shortcut to the .venv Python; not in git
├── Audio Multitool.app/     (Mac) generated by app/shortcut.py; not in git
├── assets/                  Audio Multitool.ico (generated by app/shortcut.py; not in git)
│
├── app/                     The window: shell, sidebar, Activity, Settings
│   ├── __init__.py          Makes app a package
│   ├── main.py              main(): QApplication, theme, MainWindow, event loop
│   ├── window.py            MainWindow, Navigator (sidebar + pages), ToolError page, LogSink, excepthook
│   ├── registry.py          Finds tools/<name>/tool.py files; imports tool widgets
│   ├── activity.py          BottomBar, ActivityDrawer, ActivityPanel (job list), LogView
│   ├── settings_page.py     Settings page (output folder, programs, speed, Advanced/tests, created files)
│   ├── selftest.py          Runs pytest in a subprocess for Settings → Advanced → Run tests
│   ├── handover.py          V5.95: hands files to the running copy with Python's own socket/pipe before Qt loads; server_name()
│   ├── single.py            One running copy: claim() (lock file + local socket), Incoming (files from argv/other copies/Mac events, in order)
│   ├── fileassoc.py         "Open with" for audio files: Windows registry values (HKCU) and removal, Mac document types + lsregister
│   └── shortcut.py          Creates the Windows .lnk shortcut + .ico, or the Mac .app + .icns (with the audio document types)
│
├── core/                    Shared by every tool. Tools only import from here, never from each other
│   ├── __init__.py          __version__ (shown in the window title)
│   ├── errors.py            MultitoolError and its subclasses (messages are for the user)
│   ├── system.py            Windows/Mac differences: IS_MAC, settings folder, PATH folders, "Finder"/"Option" names, Mac app name, browsers for sign-in, deno install hint
│   ├── settings.py          settings.json: load/save, per-tool sections, change listeners
│   ├── safety.py            OutputGuard: the only way files get written; manifest of created files
│   ├── proc.py              Running ffmpeg/ffprobe/yt-dlp: find exe, run, stream, cancel (kill tree)
│   ├── jobs.py              Job / JobManager: background work with progress, log and cancel
│   ├── parallel.py          run_all (many items at once, order kept), Progress, NameOrder
│   ├── media.py             ffprobe reading; audio fingerprints proving audio didn't change
│   ├── folders.py           Groups songs by their added folder and formats folder labels (no Qt)
│   ├── foldertree.py        Expandable folder and song rows for Convert, BPM & Key and Player
│   ├── encode.py            FFmpeg conversion engine (encoders, presets, validation, convert)
│   ├── tags.py              mutagen read/write for ID3, MP4, Vorbis, ASF (+ WAV/AIFF legacy chunks)
│   ├── bus.py               "Send to" and "Play" between tools (Qt signals), play_note texts
│   ├── toolkit.py           ToolSpec (what a tool declares) and Context (what a tool receives)
│   ├── theme.py             Palette, the Qt style sheet (QSS), app icon drawing, .ico and .icns writers
│   ├── icons.py             Sidebar icons drawn in code (used when the Windows icon font is missing, i.e. on a Mac)
│   ├── widgets.py           Small UI helpers: label, button, confirm, EmptyHint, Segmented, CellProgress, open_folder/show_file…
│   ├── details.py           The shared Details window (full message, Copy details, one fix button) and its ⌘I/Ctrl+I key
│   ├── album_form.py        CoverPicker (shared by the album and export popups)
│   ├── flow.py              FlowRow: a row of buttons that wraps onto another line instead of cutting words off (V4.7)
│   ├── motion.py            Animations (V5.2): durations, ease-out curve, enabled() (setting, reduce motion, tests), tween, fade_in
│   └── columns.py           Columns: resizable columns, show/hide menu (remembered), identifying columns get the room (V4.7)
│
├── tools/
│   ├── __init__.py          (makes tools a package; registry scans it)
│   ├── downloader/
│   │   ├── tool.py          TOOL = ToolSpec(id='downloader', title='Download', order=10, …)
│   │   ├── logic.py         yt-dlp command, output parsing, download, album, SoundCloud artwork (no Qt)
│   │   ├── ui.py            DownloaderTab
│   │   ├── album_ui.py      AlbumDialog ("Download as album" popup)
│   │   ├── cli.py / __main__.py   python -m tools.downloader
│   │   └── tests/           test_downloader.py, test_album.py, test_play_buttons.py, test_results.py (run summary, Details),
│   │                        test_again.py (Download again, Retry failed, Download skipped again),
│   │                        test_parts.py (YouTube playlists in parts, Downloads at once cap)
│   ├── library/
│   │   ├── tool.py          TOOL = ToolSpec(id='library', title='Library & Tags', order=20, …)
│   │   ├── logic.py         Track model, load, edit, sort, renumber, save, Apple/Spotify export (no Qt)
│   │   ├── ui.py            LibraryTab, TrackModel/TrackView (folder tree), editor panel
│   │   ├── export_ui.py     ExportDialog (name, cover, Explicit, which tracks)
│   │   ├── cli.py / __main__.py   python -m tools.library
│   │   └── tests/           test_library.py, test_library_ui.py, test_editor_clarity.py (mixed values, export preview, covers)
│   ├── converter/
│   │   ├── tool.py          TOOL = ToolSpec(id='converter', title='Convert', order=30, …)
│   │   ├── logic.py         Options, presets → EncodeSettings, inspect, convert_many (no Qt)
│   │   ├── ui.py            ConverterTab
│   │   ├── cli.py / __main__.py   python -m tools.converter
│   │   └── tests/           test_converter.py, test_converter_ui.py, test_converter_results.py (Send/Play scope, Cancel)
│   ├── analyzer/            "BPM & Key"
│   │   ├── tool.py          TOOL = ToolSpec(id='analyzer', title='BPM & Key', order=40, …)
│   │   ├── dsp.py           The math: tempo and key from samples (numpy only; no files, no Qt)
│   │   ├── logic.py         Decode with ffmpeg, Result, Camelot, BPM ranges, analyze_many, CSV (no Qt)
│   │   ├── ui.py            AnalyzerTab
│   │   ├── cli.py / __main__.py   python -m tools.analyzer
│   │   └── tests/           conftest.py (made-up music with known BPM/key), test_dsp.py,
│   │                        test_analyzer.py, test_analyzer_ui.py
│   └── player/              The Player (see 8.5)
│       ├── tool.py          TOOL = ToolSpec(id='player', title='Player', order=50, …)
│       ├── ui.py            PlayerTab (queue tree, now playing, transport, seek bar, volume), SeekSlider
│       ├── logic.py         PlayerTrack, load_track, Queue (play order, shuffle, repeat) (no Qt)
│       ├── stream.py        ffmpeg command and Decoder: song → raw float32 stereo on a thread (no Qt)
│       ├── output.py        Feeder (playing logic, no Qt), QtBackend/QtSink (QAudioSink), AudioOutput (sound thread)
│       ├── eq.py            The EQ maths: 3-20 peaking filters in slots, preamp, limiter blend (numpy/scipy; no Qt, no files)
│       ├── eq_presets.py    Standard bands, limits, presets, typed-frequency parsing, preset curves (no numpy/scipy: read at start-up)
│       ├── eq_ui.py         EqPanel (BandColumns: slider + frequency box; presets, on/off, Reset, bands, limiter); Qt only, no sound
│       ├── nowplaying.py    CoverView (cover scaled from the full-size picture) and LinesLabel (wraps, then "…") for the big view
│       └── tests/           conftest.py (fake sound card, fake decoder), test_logic.py, test_stream.py,
│                            test_output.py, test_ui.py, test_eq.py, test_eq_ui.py, test_eq_bands.py, test_big_view.py
│
└── tests/                   Tests for app/ and core/
    ├── test_app.py          Window, jobs, broken-tool isolation, speed settings
    ├── test_folders.py      Folder origins, the disclosure arrows on all four pages, Player recent folders
    ├── test_play_buttons.py Bus.play_files, play_note, the window routing Play requests to the Player
    ├── test_encode.py, test_parallel.py, test_safety.py, test_tags.py
    ├── test_platform.py     Windows/Mac differences: settings folder, PATH, Finder, cancel kills the process tree, icons, Mac app
    ├── test_reliability.py  Disk-full/permission errors, temp-folder clean-up, damaged-manifest backup, hash check
    ├── test_polish.py       Keyboard shortcuts, screen-reader names, window size, header widths, per-system texts
    ├── test_access.py       V4.0: palette contrast, pictures of focus rings/colours, which control keeps a key, Activity focus, Settings/dialog/job names, announcements
    ├── test_details.py      V4.1: Show in Finder/Explorer never creates anything, the Details window, job log lines, Activity and Settings Details
    ├── test_handoffs.py     V4.2: busy tools refuse Send/drops in words, no file picker while busy, intake messages
    ├── test_cross_tool.py   V4.6: Pause/Play from every page, Edit tags selects the song, Send to Convert and unsaved edits
    ├── test_layout.py       V4.7: every button whole at 960×600 (also with 30% wider text), Download rows, editor reflow, Activity, columns
    ├── test_tool_clarity.py V4.8: Convert shows only what applies, field errors, output folder checks, Open folder follows results
    ├── test_motion.py       V5.2: the motion helpers and the six animations (middle, end, interrupted, switched off)
    ├── test_open_files.py   V5.1: one running copy (real separate processes), order, Mac open events, audio→Player, registry (fake; real on Windows), Mac types, Settings
    ├── test_selftest.py     The Run-tests command builder and output parser
    └── test_proc_stream_bytes.py  core.proc.stream_bytes (raw output, cancel kills the program)
```

Every tool package also has `__init__.py`, which makes it a Python package.

**The split inside every tool:** `logic.py` does the work and contains **no Qt/window code**,
so it can be tested directly. The first four tools also expose it through `cli.py`; the Player
uses separate stream, output and EQ modules described in 8.5. `ui.py` builds the page and
coordinates background work through these modules and shared code. Keep that separation.

---

## 4. The ground rules

These are deliberate design decisions. Don't break them without the owner agreeing.

1. **Source files are never changed.** Files the user loads (their music library) are only
   ever *read*. Edits are written to a copy in the output folder.
2. **Every media, artwork and report write goes through `core.safety.OutputGuard`.** These
   outputs stay inside the output folder (`OutputGuard.check` raises `UnsafePath`). Settings,
   download history and generated launchers/icons use their own locations (sections 6 and 10);
   they are not media outputs and do not use the guard. The one media writer that isn't the app's
   own code is **yt-dlp**: it writes download files itself, but only into folders the guard
   gave it (`-P home:<guard folder> -P temp:<guard workspace>`, `--no-overwrites`), and the app
   records them afterwards (rule 4).
3. **Nothing is overwritten.** A taken file name becomes `name (1).ext`, `name (2).ext`…
   (`finalize`). The only exception: a file the **app itself created** (it's in the manifest)
   may be replaced (`replace_own`), e.g. saving tags again on a file in `Tagged`. Saving tags
   first checks that the file still has the SHA-256 the manifest recorded; a file another program
   changed since is treated as not the app's, and a new copy goes into `Tagged` (V3.1).
4. **Every published media, artwork or report file is recorded** in `<output>/.multitool-manifest.json` with its SHA-256,
   source and kind. Settings → "Files created by the app" shows this list. Files the app
   publishes are recorded by `finalize`/`replace_own`; downloads are recorded **after** yt-dlp
   reports them (`MT_FILE`), also when the download is cancelled or fails (V3.1).
5. **Build in a temp folder, then publish.** Work happens in `guard.workspace(...)` (a hidden
   `.multitool-xxxx` temp folder inside the target folder, deleted afterwards). The finished
   file is then published with `finalize` (hard link, or exclusive copy) or `replace_own`.
   Downloads are the exception: yt-dlp builds in the workspace (`-P temp:`) and moves the
   finished file into the folder itself (never replacing one: `--no-overwrites`). An "again" download (V4.3) is not:
   yt-dlp finishes it in the workspace and the app publishes it with `finalize` ("name (1)" if the name is taken).
   Temp folders a crash or force-quit left behind are deleted later by a background sweep
   (`OutputGuard.sweep_workspaces`, see section 5).
6. **Verify after writing.** Saving tags checks that the tags read back as asked, the cover is
   right, and **the audio fingerprint is unchanged** (`media.audio_fingerprint`). Exports check
   the output length. Album downloads check tags and cover. If a check fails, nothing is saved.
7. **Tools never import each other.** They talk through `core.bus.Bus` ("Send to") and only use
   `core`. A tool that fails to load or start shows an error page and the others keep working.
8. **Errors the user should read are `MultitoolError`** (or a subclass). Their text is shown
   in the UI, so it's written for a non-technical person. Expected file problems (disk full,
   access denied, file in use, name too long, read-only drive) are turned into a `FileProblem`
   (a `MultitoolError`) by `errors.file_problem`, in `parallel.run_all` (only that item fails) and in
   `Job` (V3.1). Any other exception is a bug: it's logged with a traceback and the app keeps running.
9. **Slow work never runs on the GUI thread.** It runs as a `Job` (see section 9). Program
   checks, ffprobe, ffmpeg, yt-dlp, saving and exporting are all background work.
10. **Parallel, but the same result as one-at-a-time.** Batches run several items at once
    (`core.parallel.run_all`), but results keep their order, file naming is the same as a
    plain loop (`NameOrder`), one failure doesn't stop the rest, and every check still runs.
11. **Start-up must stay fast.** Nothing slow happens before the window appears (see section 5).

---

## 5. How the app starts

`run.pyw` → `app.main.main()`:

0. **V5.95 (PERFORMANCE_AUDIT P1):** `handover.send(files)` (files = existing paths on the command line), before anything
   else and **before Qt is imported**: Python's own Unix socket (Mac) or named pipe (Windows, `_winapi`) carrying the same
   JSON line as `single.send`. If the running copy took it, this copy returns 0 (Mac: the copy exits ~47 ms after it
   started, was ~180 ms). Any failure (nobody listening, a crashed copy's socket, a pipe busy for over 1 s, no `TMPDIR` on a
   Mac) returns False within a few ms and the start goes on to step 2, whose `single.claim` tries again the Qt way.
1. On Windows, set the AppUserModelID (so the taskbar shows the app's icon, not Python's). On a
   Mac, `system.add_program_dirs()` adds Homebrew's folders to PATH (an app opened from Finder
   has a bare PATH; yt-dlp also needs deno on it) and `system.set_mac_app_name()` makes the menu
   bar and Dock say "Audio Multitool" instead of "Python" (changes the name in memory only).
2. Import PySide6 and create `QApplication`. **V5.1:** `single.claim(files)` (files = existing paths on the command line): under a
   lock file it tries to hand them to a copy already running (local socket); if that works this copy returns 0 at once (about
   0.1-0.2 s, before the window code is even imported). Otherwise this copy listens and builds `single.Incoming(server)`, installed
   as an application event filter (the Mac's open-file events). Cost: ~9 ms (QtNetwork 8 ms, the check under 1 ms). Then set the name, icon (`theme.app_icon()`, drawn
   once and cached), the `Fusion` style and the style sheet `theme.QSS`.
3. `MainWindow()`:
   - Creates the log sink, `settings.current()`, `Bus`, `JobManager`, and the `Context`.
   - Builds the sidebar, header, page stack, Activity drawer and bottom bar.
   - `load_tools()`: `registry.discover()` imports every `tools/<name>/tool.py`, sorts by
     `order`, imports each tool's widget class and constructs it with the `Context`.
   - Adds the Settings page last (pinned to the bottom of the sidebar).
   - `QTimer.singleShot(200, check_programs)`: after the window is up, check that
     ffmpeg/ffprobe/yt-dlp **can be found** (a PATH lookup only, fast) and show "Ready" or
     "Missing: …" in the bottom bar.
   - `QTimer.singleShot(1500, sweep_temp_folders)`: once the event loop runs (the window is up),
     a background thread deletes leftover `.multitool-*` temp folders (see `sweep_workspaces`) and
     logs what it removed. `safety.set_log(sink.write)` sends the guard's notes to the log.
4. `install_excepthook(window)`: unexpected exceptions go to the log + bottom bar.
4b. **V6.05 (PERFORMANCE_AUDIT P2): `window.warm_up()`** asks each tool page with a `warm_up()` to get ready for its first
   use (only the Player has one: it creates its sound engine). Called right away when files were on the command line (the
   sound thread then gets ready while the window is shown), by `incoming.ready` before `open_paths` (a Mac's Finder sends
   songs as events, not on the command line), and by `QTimer.singleShot(WARM_UP_MS = 1000)`; only the first call does
   anything. Not called in tests (it would start a real sound thread). A failure is only logged.
5. `window.show()`; `incoming.ready` → `window.open_paths`, `incoming.wake` → `window.bring_forward`; the command-line files go into
   `incoming` like any others; `app.exec()`.

**Timing (V2.7, warm start on the owner's PC):** imports ~0.3 s, window ready ~0.35 s,
first paint ~0.48 s; whole launch ~0.9 s. About 128 ms of that is `show()` itself (native
window + style sheet), which is unavoidable.
**Re-measured V6.1 (Mac, real display, 6 runs, median; PERFORMANCE_AUDIT P3):** Qt + QApplication 120 ms, imports 27 ms,
build 142 ms, show + first paint 74 ms, **total ~363 ms** (V6.05: 380 ms). Inside the build: Settings 6.5 ms (was 53: a
stray window, below), Player 15, Convert 11, Download 10, Library 7, BPM & Key 3, Activity 8; tool imports 26.
Measured and dropped: (1) a lazy technical log: the first `QPlainTextEdit` costs ~25 ms, but that is Qt's text engine
starting, which the next text field then pays (~5 ms net); (2) importing `tools.downloader.logic` later: its 12 ms is
`core.tags`/mutagen, which Library and Player import next anyway. Not done (owner's decision, see PERFORMANCE_AUDIT P3):
building only the first page before `show()` would show the window at ~270 ms (upper bound), but the other pages (~80 ms)
would then be built while a song opened with the app starts (risk of a dropout) and the sidebar needs placeholders.
**Re-measured V3.7 (Mac, warm, offscreen, 4 runs, with all five tools):** window ready 0.23-0.24 s, first event-loop tick
0.24-0.26 s; `scipy`, `numpy`, `PySide6.QtMultimedia` and `tools.player.output` are not loaded by then.

**What was made lazy for speed (V2.6), don't undo:**
- The Settings page **does not** run `ffmpeg -version` / `yt-dlp --version` while being built.
  It checks the first time the page is shown (`SettingsPage.showEvent`), in a background
  thread, all three programs at once (`program_report()`), showing "Checking…" meanwhile.
  Before this, start-up took 1.5 s warm and 4–5 s cold, mostly waiting for yt-dlp.
- The Settings file list (`refresh()`) is also only filled when the page is shown.
- `urllib.request` is imported inside `downloader.logic.fetch()`, not at the top (~30 ms).
- `theme.app_icon()` is `@functools.cache`d (it was drawn 3 times).
- Building the other tool pages lazily was measured: only ~40 ms gain, not worth the risk.

The Convert tab starts a quick background job at start-up ("Check FFmpeg encoders"). It's
marked `ask_before_close=False` so closing the window right away doesn't ask about it.

---

## 6. The window shell (`app/`)

### `app/window.py`
- **`MainWindow`** (QMainWindow, accepts drops). Size: `default_size()` = 1440×900 or smaller to fit
  the screen's free area (`availableGeometry` minus 16×40 for the frame); minimum `MINIMUM_SIZE`
  960×600, so it fits a 1366×768 screen (V3.3; was 1440×900 / min 1100×700).
  - Layout: left **sidebar** (`QFrame#Sidebar`, 210 px: logo + name, tool buttons at the
    top, Settings at the bottom) | right column: page **title**, `QStackedWidget#Pages`, the
    **Activity drawer** (hidden by default) and the **bottom bar**. Since V4.7 the pages and the drawer share the height
    through a vertical `QSplitter` (`self.split`): drag the line (it shows on hover) to make Activity taller. It opens at
    `ActivityDrawer.HEIGHT` (240 px), or less when the page needs the room (never below `MIN_HEIGHT`, 120).
  - `tool_widgets: dict[tool_id, widget]`: used by "Send to" routing and closing.
  - `show_tool(id)` / `route_files(target, paths)`: connected to the Bus (`route_files` is `bus.receiver`, V4.2).
    `route_files` calls the target widget's `accept_files(paths)` and returns its answer: None = taken, or the tool's
    plain reason (busy). `show_tool('settings')` shows the Settings page (`self.settings_page`; it is
    not in `tool_widgets`), used by the **Open Settings** fix buttons of Details windows (V4.1).
  - **Drag and drop:** web links → Download; local files → the current page's `accept_files`
    if it has one, else Library & Tags. A refusal (a busy page) is shown in the bottom bar in the error colour (V4.2).
  - `check_programs()`: PATH lookup only → bottom bar message.
  - **Shortcuts** (`_add_shortcuts`, V3.3; Player added V3.45): Ctrl+1…Ctrl+5 the tools in sidebar order, Ctrl+6
    Settings (it is always the number after the last tool). Written as `Ctrl+…`; Qt makes Ctrl the Cmd key on a Mac. Shown in the sidebar
    buttons' tooltips (`widgets.add_shortcut(..., shown_on=)`). Page shortcuts belong to the pages.
  - **Keyboard focus (V4.0):** the window gives itself the opening focus (`setFocus` at the end of `__init__`), otherwise Qt
    hands it to the first button it finds (Activity) and its focus ring would show before anyone used the keyboard.
    `toggle_drawer` moves the focus into Activity and back **only for keyboard users** (the window has
    `WA_KeyboardFocusChange`, which Qt sets for Tab focus, or a screen reader is active, `QAccessible.isActive()`), so a
    mouse click never moves it; **Esc** (a `WidgetWithChildrenShortcut` on the drawer) closes it from inside. Sidebar
    buttons have the tool's name as their accessible name (the text starts with spaces for the icon).
  - `closeEvent`: asks each tool's optional `can_close()` (e.g. unsaved tag edits), then if
    jobs with `ask_before_close=True` are running asks "cancel them and close?", then cancels all, then calls each
    tool's optional `shutdown()` (the Player stops its sound and ffmpeg).
- **`Navigator`**: sidebar buttons + stacked pages. Mimics the few `QTabWidget` calls the app
  uses (`addTab`, `count`, `widget`, `tabText`, `setCurrentIndex`, `setCurrentWidget`…).
  Icons come from `widgets.glyph_icon(theme.ICONS[tool_id])`.
  A page with `sidebar_menu()` gets an arrow at the right of its sidebar button. The menu asks the
  page for its entries on every opening. Picking an entry switches to that page and runs the entry's action.
- **`ToolError`**: page shown instead of a tool that failed to import or construct.
- **`LogSink`**: thread-safe log; `write()` from any thread emits a signal shown in `LogView`.
- **`install_excepthook`**: uncaught exceptions → log + red bottom-bar message, app keeps running.

### `app/registry.py`
- `discover()` → `list[LoadedTool(name, spec, error)]`. Scans `tools/` packages, imports
  `tools.<name>.tool`, requires `TOOL = ToolSpec(...)`. Failures are captured as tracebacks.
  A tool that is not finished yet writes `TOOL = None` and is skipped (no sidebar entry, no
  error page). Nothing uses it at the moment (the Player used it until V3.45).
- `widget_class(spec)` imports `'package.module:ClassName'` from `spec.widget`.

### `app/activity.py`
- **`BottomBar`**: one line: the running job's message/progress, or the last message
  (`show_message(text, error=)`), plus the Activity toggle button. **V4.6 (UX-18):** while the Player has a song playing or
  paused, a small control shows its title (`_ShrinkingLabel`, ends in "…" when narrow), **Pause/Play** and **Open Player**, on
  every page except the Player's own (`show_playing`, `set_on_player_page`; signals `play_pause`, `open_player`). The
  window connects it to `PlayerTab.now_playing` in `_connect_player` (only if the Player loaded). The job text gives way first
  when the window is narrow (size policy Ignored), so the buttons are never cut off at 960 px.
- **`ActivityDrawer`**: tabs with **`ActivityPanel`** (every job, newest first: title,
  status, progress bar, Cancel) and **`LogView`** (`QPlainTextEdit#Log`, the technical log).
- `ActivityPanel.update_job` ignores rows whose Qt item was already deleted (a job finishing
  after its window closed).
- V4.0 names: each job row's Cancel is "Cancel job: <title>" and its bar "Progress of <title>"; the list is "Jobs", the log
  "Technical log"; the bottom bar's Activity button says "Activity, N running, shown/hidden" instead of the ▾ sign.
  `ActivityDrawer.focus_content()` focuses the open tab. V4.1: **double-click, Enter, ⌘I/Ctrl+I or right-click → Details…** on a
  job opens `ActivityPanel.show_details`: the job's title and state, its whole error (`job.error`, not only the first line the
  Status column shows) and its last log lines (`job.lines()`); a `ToolMissing` failure offers **Open Settings** (the window
  passes `open_settings` to `ActivityDrawer`). `BottomBar._announce(key)` sends a screen-reader **Alert** event
  once per finished job or new message (`_message_serial` makes the same words twice count twice); it is only reached when
  no job is running, so progress is never announced. `show_message(..., announce=False)` skips the alert: the start-up "Ready" uses it (V6.8), because Windows plays its alert sound for every Alert event whenever any program on the PC listens for accessibility (`QAccessible.isActive()` is true on the owner's PC). Real screen-reader behaviour is not verified.

### `app/settings_page.py` (`SettingsPage`)
V4.0: every field has an accessible name ("ffmpeg program path", "Browse for ffmpeg", "Files at once", "Which tests to run",
"Files created by the app") and its visible label is its `setBuddy`; the program status labels are renamed with their result
("ffmpeg: found, …", "yt-dlp: problem: …") because a label's accessible name replaces its text.
The groups sit in a frameless `QScrollArea` (V3.3): the page needs about 1000 px of height, so on a
smaller window it scrolls instead of squeezing the groups on top of each other.
Group boxes, top to bottom:
1. **Output folder**: line edit + Choose… + Open. Saves `output_root`. V4.8 (UX-17): a typed or chosen folder is checked first
   (`safety.check_output_folder`: a whole path, not a file, somewhere the app may write; it may not exist yet) and normalised;
   a refused one gets a red note and the old folder stays; an accepted one gets the note "New jobs will use this folder. Files
   already made stay where they are (nothing is moved), and jobs already running finish in the old folder."
2. **Programs**: path box per program (`tool_paths`; empty = find on PATH), Browse…, status
   label; deno status (the install hint is `system.DENO_INSTALL`: `brew install deno` on a Mac,
   `winget install DenoLand.Deno` on Windows); "Check again". Checks run in the background (see section 5):
   `check_programs()` bumps a check number, starts a thread running `program_report()`, which
   emits `programs_checked(number, report)`; `show_programs` ignores outdated results.
3. **Sign-in for downloads** (V3.2): *Use sign-in from browser* combo: None, then
   `system.COOKIE_BROWSERS` (Chrome, Firefox, Edge, Brave; Safari on a Mac only). Saves
   `cookies_browser` (only the browser's yt-dlp name). One dim sentence says yt-dlp reads that
   browser's sign-in only while downloading and the app stores nothing but the name.
4. **Speed**: *Files at once* (`parallel_files`, 0 = Automatic) and *Downloads at once*
   (`parallel_downloads`, 1–8).
5. **Animations** (V5.2): *Use animations* (setting `animations`, default on); a dim line "Your computer asks for less motion,
   so nothing moves." shows when the system's reduce-motion setting is on (`motion.system_reduces_motion`).
6. **Open audio files with Audio Multitool** (V5.1; Windows and Mac only): **Set up** runs `fileassoc.set_up_windows` /
   `set_up_mac` as a Job; on Windows it then opens the Default apps page (`default_apps_link`). The note under the buttons says
   what to do next (Open with → … → Always / Get Info → Change All…), or the state on Windows (set up, or set up for another
   folder: press Set up again), or the plain reason it failed. **Remove** (Windows only) runs `remove_windows`. A failed job
   also emits `finished(None)`: `_open_with_set_up` ignores `None`, or the "Set up" text would replace the error.
7. **Advanced**: test set (combo from `selftest.SUITES`), *Include online tests*, **Run
   tests** button, result line. Runs `selftest.run` as a Job (tool `'settings'`). After a failure a **Details…** button
   (`show_test_details`, V4.1) shows the failed tests and pytest's short reasons from the job's log lines.
8. **Files created in this output folder** (was "Files created by the app"; it lists the current folder's manifest): table from `guard.entries()` (manifest), double-click
   shows the file in Explorer or Finder (`show_file`: a file deleted since gets a message, nothing is created).
   The Output folder's **Open** button uses `open_folder(guard.folder())` (the guard makes the root if needed).

### `app/selftest.py`
- `SUITES`: label → test folders (`All tools`, `Download`, `Library & Tags`, `Convert`,
  `BPM & Key`, `Player`, `App and shared parts`).
- `command(suite, online)` → `[python, -m, pytest, <folders>, -v, --tb=short, --color=no, -p no:cacheprovider, (--online)]`.
  `python()` swaps `pythonw.exe` for `python.exe`.
- `run(job, suite, online)`: runs pytest via `proc.stream(..., cwd=ROOT)`, parses
  `collected N items`, each `-v` result line (`parse_line`) and the final summary
  (`parse_summary`), reports progress, logs failures and their short tracebacks. Exit code
  0 → returns `Outcome`; 1 → raises `MultitoolError` listing failed tests; 5 → "No tests";
  other → "could not run". Missing pytest → install hint.
- Only works when running from source (needs Python + the test files).

### `app/handover.py` (V5.95): the hand-over without Qt
- `server_name()`: `AudioMultitool-<user>` (`AUDIO_MULTITOOL_INSTANCE` replaces it in tests and test copies of the app);
  `single` re-exports it and `NAME_ENV`.
- `send(paths, name=None) -> bool`: Mac/Linux connect an `AF_UNIX` socket to `socket_path(name)` = `$TMPDIR/<name>`, which
  is where `QLocalServer` listens (Qt's `QDir.tempPath()`; a test checks they match). Without `TMPDIR` a Mac asks the
  system for Qt's folder, which Python cannot, so it returns False. Windows opens `\\.\pipe\<name>` with
  `_winapi.CreateFile` (waits up to 1 s with `WaitNamedPipe` when every pipe instance is busy), writes, then polls
  `PeekNamedPipe` for the "ok" (a blocking read could hang, and closing a handle during a read blocks on Windows).
- **True once the message is written**, even without the "ok", so nothing is ever sent twice; False only before that.
- Why not Qt's `QLocalSocket` without an application: importing QtCore alone is ~47 ms, and a `QLocalServer` made before
  the `QApplication` has no event dispatcher ("QSocketNotifier: current thread's event dispatcher…"), so listening stays
  in `single.claim`, after the `QApplication`.

### `app/single.py` (V5.1): one running copy
- `server_name()`: from `app/handover.py` (V5.95).
- `claim(paths)`: takes a `QLockFile` in the temp folder (copies starting together take turns; stale after 10 s), tries
  `send(name, paths)` (a `QLocalSocket`: Unix socket on a Mac, named pipe on Windows; one JSON line carrying `files` and the sender’s `started` timestamp, then
  waits up to 3 s for "ok"); if nobody answers it removes a crashed copy's socket and listens (`QLocalServer`, user-only
  access). Returns `(handed_over, server)`. Explorer starts one copy per selected file (MultiSelectModel Player, see
  `fileassoc`); they all hand over to the first.
- `Incoming`: gathers files from the command line, the server (an empty list = `wake`, "bring the window forward") and
  `QEvent.FileOpen` (Finder; one event per file, also on a cold start, before the window exists). **V5.75: no waiting before
  the first song.** The first file(s) of a new selection are emitted at once as `ready(paths, False)`; the rest of the selection
  is gathered until nothing new has come for `BATCH_MS` (500 ms) and emitted as `ready(in_order(rest), True)` (joins the queue,
  never interrupts). A file belongs to the selection when it arrives while the selection is still coming in (timer active),
  or comes from a copy started before the selection was handed on, or within `SPREAD_S` (1 s) of its first copy's start.
  Side effects: the song that plays is the one that arrived first, not necessarily the first by name (the rest still
  queue in name order); a separate open less than `BATCH_MS` after a selection queues instead of playing. `main.py` builds
  it with `held=True` and calls `release()` after connecting the window, so Finder events that arrive before the window
  exists wait and go as one selection. On Windows, `core.system.process_started` reads the process creation time with
  GetProcessTimes; otherwise (or on a Mac) it uses the time core.system was first imported. Measured on the Mac (V5.75): a
  song opened while the app runs starts sounding about 0.2 s after the open (0.73 s with V5.6's wait); a cold start about
  0.65 s after launch (about 1.1 s). V5.95 (hand-over before Qt): about 0.085 s while the app runs. Copies started 0-300 ms apart never interrupted in either case.
- Checked on this Mac with a test copy of the `.app` (own bundle id, temporary settings, silent files): `open -a` on a cold start
  and while running delivered the files as open events (not command-line arguments), to one process, in name order. A shell
  script launcher that `exec`s Python is enough: no AppleScript applet needed.
- `MainWindow.open_paths(paths, more)`: audio files (`core.media.AUDIO_EXTENSIONS`, existing files) → the Player's
  `open_files(paths, more)` (V5.3; the window calls the page directly, as `route_play` does) and the Player page shown. A new
  selection plays its first song and queues the rest (`load(play_now=True)`), remembering its songs (`_opened`); `more` loads
  the late songs and calls `logic.Queue.add_to_group(selection, new, key)`: they go after the selection's last song, then the
  selection's songs after the current one are put back in name order in their own places; the current song and every other
  song stay where they are. The Player reads successive open requests one at a time on background jobs, so an earlier
  read finishing slowly cannot take playback back from a newer request. A failed or cancelled read releases the next request;
  anything else → `bus.send('library', …)` (as before V5.1); then `bring_forward()`. It writes
  "Asked to open N item(s): …" to the log and to standard output (the Mac launcher's log file).

### `app/fileassoc.py` (V5.1): "Open with" for audio files
No windows; Settings calls it. It never changes a default: it only makes the app a choice the owner confirms.
- **Windows** (`HKEY_CURRENT_USER` only): `windows_values(pythonw, script, icon, extensions, names)` lists every value: the ProgID
  `AudioMultitool.AudioFile.1` (FriendlyTypeName, `AllowSilentDefaultTakeOver`, DefaultIcon, `Application` subkey with
  ApplicationName/Icon/Description, `shell\open` with `MultiSelectModel = Player` (up to 100 selected files; Document would
  stop at 15), `command` = `"<pythonw.exe>" "<run.pyw>" "%1"`), the ProgID under every audio extension's `OpenWithProgids`,
  `Software\AudioMultitool\Capabilities` (+ `FileAssociations`) and `Software\RegisteredApplications`. An extension's own
  default value and `UserChoice` are never written. `windows_removal` deletes only the app's own keys and its single values in
  shared keys. `WindowsRegistry` wraps `winreg`; tests use a dict (`FakeRegistry`), and on Windows a real round trip under
  `test_names()` and a made-up extension. `notify_shell()` = `SHChangeNotify(SHCNE_ASSOCCHANGED)`. `windows_state()`:
  off / on / moved (the command points elsewhere: set up again). `default_apps_link()` =
  `ms-settings:defaultapps?registeredAppUser=Audio%20Multitool` (the app's own page on Windows 11 with the 2023 updates; Windows
  10 shows the general page).
- **Name in Open with (not verified on Windows):** Microsoft names an app by its program file (`Applications\<exe>\FriendlyAppName`,
  else the file's description: "Python" for `pythonw.exe`); setting that for `pythonw.exe` would rename every Python program, so
  it is not done. The ProgID's `Application\ApplicationName` (what browsers register; described by third-party guides, not
  Microsoft's pages) and `Capabilities\ApplicationName` (documented, Default apps) carry "Audio Multitool".
- **Mac:** `document_types()` → `CFBundleDocumentTypes` in the `.app` (`app/shortcut.py`): `public.audio` plus the audio
  extensions themselves (types like .wv/.ape/.mka are only named on a Mac with VLC installed), role Viewer, rank Alternate.
  `set_up_mac()` makes the `.app` again in the project folder and runs `lsregister -f` (`system.LSREGISTER`); a refusal is a plain
  `MultitoolError`.
- Sources checked (December 2026): Microsoft Learn "Default Programs", "Application Registration", "Programmatic Identifiers",
  "Verbs and File Associations", "How to Employ the Verb Selection Model", "Launch the Default Apps settings page"; Apple's
  "Core Foundation Keys" (CFBundleDocumentTypes, LSHandlerRank, CFBundleTypeRole).

### `app/shortcut.py`
Writes `assets/Audio Multitool.ico` (`theme.save_ico`) and a `.lnk` (via PowerShell/WScript)
pointing at `pythonw.exe run.pyw`, in the project folder and optionally on the real Desktop
(handles renamed/OneDrive desktops). On a Mac it builds `Audio Multitool.app` instead: a
`Contents/MacOS/AudioMultitool` shell script (cd to the project, `exec` the Python that ran the
command with `run.pyw`, messages appended to `~/Library/Logs/Audio Multitool.log`), `Info.plist`
and `AppIcon.icns` (`theme.save_icns`, via the macOS `iconutil` program). Since V5.1 its `Info.plist` has
`CFBundleDocumentTypes` (`fileassoc.document_types()`), so Finder offers it for audio files.

---

## 7. Shared code (`core/`)

### `core/toolkit.py`
- `ToolSpec(id, title, order, widget, description)`: frozen dataclass a tool declares in
  `tool.py`. `widget` is `'module:Class'`, imported lazily by the registry.
- `Context(settings, jobs, bus, log, guard)`: handed to every tool widget. `guard` is a
  function (`safety.current_guard`) so it always follows the current output folder.

### `core/errors.py`
`MultitoolError` → `Cancelled`, `ToolMissing`, `ProcessFailed`, `UnsafePath`, `MediaError`,
`TagError`, `ConversionError`, `FileProblem`.
- `file_problem(oserror)` → a `FileProblem` with a plain message naming the file (a file inside a
  `.multitool-*` temp folder is described as "a temporary file in <folder>"), or `None` for an
  OSError that isn't an expected disk/permission problem (a bug). Windows codes (`winerror` 112/39
  disk full, 5 access denied, 32/33 file in use, 206 name too long, 19 read-only) are checked
  before `errno` (ENOSPC/EDQUOT, EACCES/EPERM, EBUSY/ETXTBSY, ENAMETOOLONG, EROFS), because
  Windows reports a file in use as errno EACCES. `getattr(error, 'winerror', None)` keeps it
  working on a Mac.
- `explain(error)` → the error itself if it's a `MultitoolError`, its `FileProblem` if it's an
  expected OSError, else `None`. Used by per-file handlers (Convert, BPM & Key, Download rows).

### `core/settings.py`
- File: `%APPDATA%\Audio Multitool\settings.json` on Windows, `~/Library/Application Support/Audio
  Multitool/settings.json` on a Mac (`system.app_data_dir`; env `AUDIO_MULTITOOL_CONFIG` overrides;
  tests use this). Missing/broken file → defaults.
- `DEFAULTS`: `output_root` (`~/Music/Audio Multitool`), `tool_paths` {ffmpeg, ffprobe, yt-dlp},
  `parallel_files` (0), `parallel_downloads` (3), `cookies_browser` ('' = none; V3.2), `animations` (true; V5.2). Older
  settings files without a key simply get its default (`_merge`).
- `Settings`: thread-safe (`RLock`); `get` / `set` (saves immediately, atomic via temp file +
  `os.replace`), `section(name, defaults)` / `update_section(name, **values)` for a tool's own
  block, `on_change(listener)`.
- `current()`: cached singleton (re-created if the config path changes); `reset()` for tests.

### `core/safety.py`
- Output subfolders: `Downloads`, `Videos`, `Tagged`, `Converted`, `Apple Export`,
  `Spotify Export`, `Edited`, `Reports`, `Artwork`, `Albums`. (`Edited` is defined but unused;
  export reports go into the export's own folder; `Reports` holds BPM & Key CSV lists.)
- `safe_filename(name)`: valid Windows file name (bad characters, reserved names like `CON`,
  trailing dots/spaces, length). Valid names are returned unchanged.
- `resolve(path)`: `Path.resolve()` but never the `\\?\C:\…` long form (Windows sometimes
  returns it for busy folders, which broke `is_relative_to`).
- **`OutputGuard(root)`**:
  - `check(path)` → resolved path inside root, else `UnsafePath`. `contains(path)` → bool.
  - `folder(*parts)` → existing/created folder in root. `new_folder(*parts)` → always a new
    empty folder (`name (1)`…). `free_name(parent, name)`.
  - `workspace(*parts)`: context manager, temp folder `.multitool-*` inside that folder. While it
    exists it is listed in `_busy_workspaces` (this process only), so the sweep never touches it.
  - `sweep_workspaces(max_age=STALE_AFTER)`: deletes folders named `.multitool-*` **directly inside
    the standard subfolders** (`SUBFOLDERS`), never a symlink, never one in `_busy_workspaces`, and
    never one where the folder or anything in it changed in the last 24 h (another copy of the app
    may be working in it). Returns the deleted folders. Run once in the background after start-up.
  - `finalize(temp, folder, filename, source=, kind=, cancel=)`: publish without replacing
    (hard link `os.link`, fall back to exclusive `'xb'` copy), then `record`.
  - `replace_own(temp, target)`: `os.replace` only if `is_own(target)`.
  - `rename_own(path, filename)`, `copy_in(source, workspace)` (read-only copy of a source).
  - Manifest: `record(path, source, kind)` (path, sha256, source, kind, time), `is_own`,
    `entries()` (newest first). Cached and only re-read when the file's mtime/size changes.
  - `unchanged_since_recorded(path)`: the file's SHA-256 still equals the recorded one. Only
    hashed for files that `is_own` (save_track uses it before `replace_own`).
  - **Damaged manifest** (not JSON, or not a dict): before anything can overwrite it, it is copied
    to `.multitool-manifest.broken-<YYYY-MM-DD HH-MM-SS>.json` (exclusive create, never replacing)
    and a plain note goes to the log (`set_log`); the app then starts a new list. If the copy
    fails, `_save` refuses to write (`MultitoolError`) so the damaged file is never lost.
    A missing or unreadable (OSError) manifest still counts as empty, as before.
- `current_guard()`: one guard per output folder (cached by normalized path).

### `core/proc.py`
- `TOOLS = ('ffmpeg', 'ffprobe', 'yt-dlp')`.
- `exe(name)`: Settings path if set (must exist), else `shutil.which` (cached per PATH;
  re-checked if the file disappeared). Raises `ToolMissing` with a helpful message.
- `run(args, cancel=, timeout=, check=, text=True)`: run to completion; UTF-8 decode
  (`text=False`: stdout stays bytes, e.g. raw PCM from ffmpeg); `ProcessFailed` with the last
  lines of stderr.
- `stream(args, on_stdout=, on_stderr=, cancel=, cwd=)`: line-by-line callbacks (stderr on a
  helper thread); returns exit code; `Cancelled` if cancelled.
- `stream_bytes(args, on_chunk, on_stderr=, cancel=, chunk_size=65536)`: the same for raw binary
  stdout (the Player's decoded audio): `on_chunk(bytes)` with chunks of any length (not aligned to
  audio frames; `read1`). `on_chunk` may block (the program then waits on the full pipe); if it
  raises, the program is killed and the exception passes on.
- Always: no shell, `PYTHONUTF8=1`, stdin closed, and `_POPEN_EXTRA`: `CREATE_NO_WINDOW` on
  Windows, `start_new_session=True` on Mac (the program leads its own process group).
- `CancelToken`: shared by a job and its processes; `cancel()` kills every attached process
  tree (`taskkill /T /F` on Windows, `os.killpg(SIGKILL)` on Mac), `check()` raises `Cancelled`.
- `version(name)`: first line of `-version`/`--version` (shortened for ffmpeg).

### `core/jobs.py`
See section 9. `Job(title, tool, fn, ask_before_close=True)`, states
`Queued/Running/Done/Failed/Cancelled`; `JobManager.submit(...)`, `active(tool)`,
`cancel_all()`, `clear_finished()`. V4.1: a job keeps its last `KEPT_LINES` (500) log lines (`job.lines()`, thread-safe) and
`job.problem`, the `MultitoolError` it failed with, for its Details window.

### `core/parallel.py`
- `auto_files()` = half the CPU threads, 2–8. `file_workers()` / `download_workers()` read
  Settings (0 = automatic). `MAX_WORKERS = 32`.
- `run_all(fn, items, workers, cancel)`: thread pool, at most `workers` at a time; returns
  one outcome per item **in order**: the result, the `MultitoolError` it raised, a `FileProblem`
  for an expected OSError (disk full, access denied…; V3.1), or `NOT_RUN` (cancelled before
  starting). Any other exception is re-raised after the running items finish. `workers == 1` is
  a plain loop.
- `Progress(total, report)`: overall % from per-item %.
- `NameOrder(names)`: same-named outputs are published in list order (`song.flac`,
  `song (1).flac`) no matter which finishes first: `with order.turn(i): ...`, `order.finish(i)`.

### `core/media.py` (ffprobe, read-only)
`MEDIA_EXTENSIONS`, `VIDEO_CONTAINERS` and `AUDIO_EXTENSIONS` (V5.1: media minus video containers; what "Open with" offers) and `collect(paths)` (files as given + media files inside folders,
recursively, no duplicates, used by Convert, BPM & Key and Player).
`probe`, `audio_streams`, `first_audio`, `cover_streams`, `duration`,
`stated_length(path, stream_index)` (the length the file *says* it has; `None` when ffprobe only
estimated it from the bitrate, as for raw ADTS AAC or an MP3 without a length header),
`decoded_samples` (sums only the first CSV value per frame: ffprobe appends side data such as
`AVReplayGain`, which made every file with ReplayGain tags fail before V3.2),
`packet_fingerprint` (SHA-256 of all compressed audio packets), `audio_fingerprint` (for MP3:
hash of the exact bytes between ID3v2 and ID3v1; otherwise packet fingerprint). Used to
**prove tag edits didn't touch the audio**.

### `core/folders.py` and `core/foldertree.py`

The media and Library collectors can record the added directory that supplied each resolved file
in `folder_of`. This records the first input that supplied the file, including files reached through
a link. `group_by_folder` uses those records to group songs for display. Convert, BPM & Key and Player
use `FolderTree`, a `QTreeWidget` with collapsed folder rows and child song rows. Each song row carries
its page's corresponding object, so selecting a folder can act on all its songs and sorting can move
rows without changing which song a row represents. In the Player, each run of tracks from an imported root has its own directory tree. PlayerTab builds the rows from the track paths, restores expanded directories on redraw, and marks every ancestor of the playing song. Since V6.2 (PERFORMANCE_AUDIT P4) songs added at the end of the queue (`Queue.add`) get their rows from `_append_rows` instead of a full `_refill`: both use `_add_rows`, which carries on from `_tail` (the folder of the last song shown and that run's folder rows), so the rows are exactly those a redraw makes (a test compares them). Play-now, late songs of an opened selection, removing and clearing still redraw. Adding 10 songs to 2,000: 4 ms (was 60); to 5,000: 9 ms (was 149). Folder counts and selection include all descendant songs. The queue remains the source of playback order. Library & Tags uses its own model for sorting and reordering.

### `core/encode.py` (FFmpeg engine)
- `PRESETS` (MP3, AAC/M4A, FLAC, WAV/PCM, ALAC/M4A, Ogg, Opus, AIFF, WavPack…:
  encoder, muxer, extension), `QUALITY` ranges, `BITRATE` encoders, `LOSSLESS`, `UNSAFE`
  muxers (never offered), `COVER_MUXERS`.
- `Engine(ffmpeg, ffprobe)`: `discover()` lists encoders/muxers/decoders from ffmpeg;
  `presets()`, `encoder_help()`, `validate(settings)`, `convert(...)` (workspace → ffmpeg →
  checks → `finalize`, with `publish()` for `NameOrder`).
- `convert` callbacks: `notice(text)` for things worth knowing (cover dropped, sample-rate change,
  a real **bit-depth** change of lossless/PCM audio via `bit_depth`; the old "Sample format: s16 →
  fltp" note is gone, it was only how lossy encoders work internally) and `warning(text)` for a
  result that may be wrong but is kept. After converting, the output's decoded length is compared
  with the source's `media.stated_length`; if it is more than `SHORTER_TOLERANCE` (0.5 s) shorter:
  "Output is X s shorter than the original; the source file may be damaged." (V3.1)
- `EncodeSettings` dataclass; `run_ffmpeg(args, duration, progress, log, cancel)` parses
  `-progress` output into percentages.

### `core/tags.py` (mutagen)
- One field table for all formats: `FIELDS` = title, artist, album, album_artist, track,
  disc, date, genre, comment, explicit (+ cover handled separately).
- Format families: **ID3** (MP3, WAV, AIFF, ADTS AAC), **MP4** atoms (M4A/MP4/M4B),
  **Vorbis comments** (FLAC, Ogg, Opus), **ASF** (WMA). Plus old WAV `LIST/INFO` and AIFF
  `NAME/AUTH/ANNO` text chunks (`read_legacy_text`, `strip_legacy_text`).
- `KEEP`: sentinel meaning "leave unchanged" (survives copy/deepcopy/pickle as the same object).
- `read_tags(path) → TagInfo` (fields, cover count, format, `can_explicit`…), `read_cover`.
- `write_tags(path, guard, changes, cover=KEEP|None|bytes, clear_all=)`: only allowed on files
  inside the output folder (`guard.check`). Empty value = remove that tag.
- `expected_fields` / `same_fields`: used to verify a write (track numbers compared as numbers).
- `other_tags(path)` (V3.2): friendly names of the tags in a file **outside** `FIELDS` and the
  cover (lyrics, composer, ReplayGain, BPM, ISRC, sort order, TXXX descriptions…), alphabetical,
  each once. `_OTHER_NAMES` maps common keys of every format to one name; `_TECHNICAL` (encoder,
  gapless info, store IDs…) is never listed. Used by the exports' "Not carried over" note.
- Explicit: iTunes advisory: the `rtng` atom in MP4, `TXXX:ITUNESADVISORY` in ID3, `ITUNESADVISORY` in
  Vorbis/ASF (1 = explicit, 2 = clean). `EXPLICIT_VALUES =
  ('', 'Explicit', 'Clean')`.

### `core/bus.py`
`Bus.files(target, paths)` and `Bus.show_tool(target)` signals; `send(target, paths, show=True)`.
**V4.2 (UX-20): a send can be refused.** `bus.receiver` (the window's `route_files`) hands the files over and returns None
or the target's reason; `send` returns that reason (and then neither emits `files` nor switches pages), and every sender
shows it in its own status line (Library → Convert, Convert/Download → Library, Player → Edit tags). Nothing is queued for
later. Without a receiver (tool tests with a bare Bus) every send is taken. `busy_note(tool, what)` = "Convert is busy. No
files were added; try again when it finishes."; `intake_note(added, already, skipped, what=)` is the line after adding
files and tells apart added / already in the list / nothing usable / nothing found (Convert, Library, BPM & Key).
V3.55: `Bus.play(paths, now)` signal and `play_files(paths, now=True)`: a tool's Play (`now=True`) or Add to queue
button. It drops paths that no longer exist and **returns them**, so the tool can say so; `play_note(paths, missing,
now=)` builds the plain sentence every tool shows ("Sent 2 songs to the Player to play." / "… could not be found
(moved or deleted)."). `window.route_play` hands the request to the Player's `play_files(paths, now)` without
switching pages. Tools never import the Player; only the Bus connects them.

### `core/widgets.py`
`label(text, role, wrap)`, `heading`, `button(text, slot, role, tip)`, `panel`, `page(widget)`
(marks a page for the background), `set_role` (change style role at runtime and re-polish),
`confirm` / `info` / `error` message boxes,
`style_table` (also styles trees with `RowDelegate`), `EmptyHint` (grey text over an empty table), `Segmented` (joined toggle
buttons, e.g. Audio | Video), `glyph_icon` (icon from the Windows icon font, else drawn by `core.icons`), `CellProgress`.
V3.3: `add_shortcut(parent, 'Ctrl+…', slot, shown_on=button)` (a `QShortcut` that only works while
`parent` is visible, so every page can own the same key; adds "Shortcut: ⌘O"/"Ctrl+O" to the
button's tooltip), `shortcut_text(keys)` (native spelling), `header_width(header, column)` (header
text width + `HEADER_ROOM`, used so fixed Library columns never cut their header off).
V4.0 (keyboard): `tab_focus(widget)` (focus policy `TabFocus`: reachable with Tab, not by a mouse click; `button()`,
`Segmented`, the sidebar and Activity's Cancel buttons use it, so the focus ring in the style sheet only ever shows for
keyboard users) and **`keeps_key(widget, key)` + `_KeyGuard`**. Qt offers a key to the window's shortcuts *before* the
focused control sees it, so a plain-key shortcut (Space, Left, Right, as in the Player) used to take those keys from
buttons, sliders, tab bars and folder rows. `add_shortcut` with an unmodified key creates one application-wide `_KeyGuard`
filter (about 0.3 µs per event) that answers Qt's "shortcut override" question with `keeps_key`: Space for a button or
drop-down, Left/Right for a slider, tab bar, button (they move the focus), or a tree's folder row (has children). A
button/drop-down only keeps keys when the window has `WA_KeyboardFocusChange` (focus by Tab); a button focused by a mouse
click or by the window opening does not, so Space still plays and pauses. Qt never clears that flag when the mouse is used
instead of the focus moving, so the same filter clears it on every mouse press. Text boxes already keep their keys through Qt's own rule. Add new controls to `keeps_key` if a plain-key
shortcut would take a key they use.

V4.1 (UX-05): **`open_folder(path, parent)`** opens an existing folder; **`show_file(path, parent)`** shows a file selected
(a folder is opened). Neither ever creates anything (before, `show_in_explorer` made any missing path as a folder, so a
deleted `song.mp3` became an empty folder of that name). A missing path gets `_say_missing`: a message box that does not
wait, "“song.mp3” was moved or deleted…", with **Open containing folder** only when that folder exists (`missing_text`). A
tool that wants a standard output folder opened even while it is empty asks for `guard.folder(...)`, which the guard makes
inside the output root. `_launch` / `_file_manager` hold the Explorer/Finder commands (`explorer /select,` / `os.startfile`;
`open -R` / `open`). `keep_until_closed(window)` keeps a window opened with `open()` alive when it has no parent.

### `core/details.py` (V4.1, UX-09)
`DetailsDialog(parent, title, summary, details, action)`: a one-line summary, the full text in a read-only box that can be
selected with the mouse **and keyboard** (focused when it opens), **Copy details** (copies summary + text; the button then
says "Copied"), an optional fix button `action = ('Open Settings', callable)` that closes the window and runs it, and Close.
`show_details(...)` opens one without waiting (`open()`, deleted when closed). `KEYS` = `Ctrl+I` (⌘I, as Finder's Get Info);
`add_details_key(view, slot)` adds it to a list (`WidgetWithChildrenShortcut`), `add_details_action(menu, slot)` adds
"Details…" (showing the key) to a right-click menu. `tree_item_text(item, headers)` / `table_row_text(table, row)` turn a row
into "Column: text" lines, each cell in full (its tooltip when that is longer than the cut-off text). `job_text(job)` →
(summary, text) of a job: the whole error, then its log lines. Used by Activity, Settings (tests), Download (rows, album
window), Convert and BPM & Key.

### `core/album_form.py`
`CoverPicker`: preview + Choose/Remove; holds image bytes or None. Used by the album and
export popups. V4.5 (UX-19): a file that cannot be read or is not an image is refused with a message under the buttons
("… is not an image this app can use. The previous cover is still selected.") and the preview keeps showing the cover that is
really chosen. `square=True` (Spotify export) previews the centred square crop and says so ("Cropped to the centred square
(30 × 30 of 40 × 30)."; over `SQUARE_MAX` 1000 px also "made 1000 × 1000"). V4.0: the preview's accessible name follows the state ("<title>: no cover chosen", "cover chosen, 40 by 30
pixels", "that file is not an image"); the buttons say which cover they belong to.

### `core/theme.py`
See section 11.

---

## 8. The tools (`tools/`)

Every tool package has `tool.py` (the `ToolSpec`), `logic.py` (work, no Qt), `ui.py` (the page
widget, constructed with `Context`) and `tests/`. Download, Library & Tags, Convert and BPM & Key
also have `cli.py` + `__main__.py`; the Player is GUI-only and has extra sound/EQ modules.

A tool page can implement:
- `accept_files(paths) -> str | None`: receives "Send to" and drag-and-drop; returns None when it takes the files, or
  `busy_note(...)` while busy (V4.2). Library, Convert and BPM & Key also grey out Add files…/Add folder… while busy, and
  Ctrl+O then says so instead of opening a file picker.
- `can_close() -> bool`: asked before the window closes.
- `warm_up()` (V6.05): get ready for the first use once the window is up (`MainWindow.warm_up`, section 5). Must return at
  once: slow work goes to a thread. Only the Player has one.

### 8.1 Download (`tools/downloader`)

**Settings section `downloader`:** `mode` (audio/video), `format` (audio rule),
`playlist` (ask / just the video / whole playlist), `archives_imported`.

**Download history (archives):** `download-archive.txt` and `video-archive.txt` next to
settings.json. yt-dlp skips anything listed (`--download-archive`). On first run the old
YouTube/SoundCloud downloaders' archives are merged in (read-only). A normal Download skips songs in the history and
songs whose file is already in the folder (yt-dlp's `--no-overwrites`; since V4.3 both count as `Result.skipped`).

**The "again" buttons (V4.3, UX-10; the owner's rule: an "again" download never skips).** The page keeps each link's
`Request` (`requests[index]`) and `Result` (`results[index]`), so these reuse exactly what was first asked for (audio or
video, format, whole playlist or one video), whatever the controls say now:
- Right-click → **Download again (even if downloaded before)** = `logic.again(request)`: the whole link again.
- **Retry failed (N)** (links in `failed_links`) and **Download skipped again (N)** (links in `skipped_links`; was "Force
  download" until V4.2) = `logic.retry(request, result)`: the same, but leaving out the songs that run finished
  (`Request.done`, yt-dlp archive names "youtube <id>" taken from `Item.archive_id`). Right-click → **Retry failed songs**
  does it for one link. The buttons show only while there is something to do, greyed out while downloads run
  (`_update_force_button`).
- An "again" request has `use_history=False` and **`new_copy=True`**: `download` gives yt-dlp an empty folder of its own
  (`<workspace>/finished`), so it never finds the song "already downloaded", then `_publish_copies` publishes each finished
  file into the real folder (playlist subfolders kept) with `guard.finalize`: a taken name becomes "name (1).ext", nothing is
  replaced, the file is recorded, and the row and `Result.files` point at the published file. This runs in a `finally` inside
  the workspace, so Cancel keeps finished songs. A retry's `done` list is written to `<workspace>/finished-before.txt` and
  passed as `--download-archive` (never the long-term history); its archive lines are counted as `Result.already` ("done in
  the earlier run"), not as skipped (`OutputParser(retry=True)`). Albums do not use `new_copy`: an album folder that is reused
  keeps its existing songs and only adds new ones, as its window says.

**`logic.py`:**
- `parse_urls(text)`: one link per line/space, order kept, duplicates and non-links dropped.
- `is_video_in_playlist(url)`: `watch?v=X&list=Y` links → the UI asks "just this video or the
  whole playlist?".
- `Request` (url, mode, audio_rule, playlist, thumbnail, use_history, folder, template, `new_copy`, `done`; V4.3).
  `again(request, done=)`, `retry(request, result)`, `finished_songs(result)`: see "The again buttons" above.
- `build_command(request, home, temp)`: yt-dlp args. Key choices:
  - `AUDIO_RULES['m4a_else_mp3']`: best M4A audio if available, else MP3 V0.
  - `VIDEO_ARGS`: MP4 video + M4A audio.
  - Output template `%(playlist_title|.)s/%(artist,uploader)s - %(title)s.%(ext)s` (playlists
    get a subfolder).
  - `--no-overwrites --no-post-overwrites`, `-P home:<Downloads> -P temp:<workspace>`,
    `--concurrent-fragments 4`, `--embed-metadata`, thumbnail embedded as JPG,
    `--ffmpeg-location`. (Measured V6.4: `--concurrent-fragments` changes nothing for YouTube audio, 28 s with 1 or 4.)
  - `items=` (V6.4): `--playlist-items <part>` for one part of a playlist (below).
  - Machine-readable output via `--print` / `--progress-template` with prefixes:
    `MT_ITEM` (an item starts), `MT_PROGRESS`, `MT_PP` (post-processing), `MT_FILE` (final path).
  - `--cookies-from-browser <name>` only when Settings has a browser (`cookies_browser()`, which
    ignores names not in `system.COOKIE_BROWSERS`). yt-dlp reads the cookies itself.
- `OutputParser`: turns those lines into `Item` updates (title, status, %, speed, ETA, file),
  recognizes "already in archive" / "already downloaded" messages, and maps known errors
  (private, members-only, bot check, age-restricted, DRM, geo-blocked, 403/404…) to friendly text (`ERRORS`).
  `friendly_error` turns typographic apostrophes (’ ‘ ʼ) into `'` before matching. Sign-in
  problems (`COOKIE_ERRORS`: browser data not found, database locked, Safari needing Full Disk
  Access on macOS, encrypted data) are checked first, also on non-`ERROR:` lines (Safari's
  PermissionError). Every logged line passes `hide_cookies` (a `Cookie:`/`Set-Cookie:` value
  becomes `[hidden]`), so sign-in data never reaches the log.
  V3.85: repeated browser errors with the same friendly message and no current track create
  only one failed row/error; raw lines are still logged. Errors on separate current tracks
  still count separately. The locked-data message leads with closing the browser, mentions
  Windows background processes, and offers None for public links or Firefox for sign-in.
  This does not unlock the database or silently retry without the chosen sign-in.
- **A playlist in parts at the same time (V6.4).** `download` first asks `_split_plan`: only when `split_candidate`
  (a YouTube link with one `list=` starting with `SPLIT_LISTS` = `PL` (playlists) or `OLAK5uy_` (albums); a song link
  inside one only with `PLAYLIST_ALL`; never `PLAYLIST_VIDEO`, Mixes `RD…` (they change each time), channels, SoundCloud
  or other sites) and "Downloads at once" is 2 or more, it lists the playlist (`list_tracks`, ~1 s) and `split_parts`
  makes W = min(Downloads at once, songs) parts `k::W` (part k: songs k, k+W, k+2W…; yt-dlp's own `--playlist-items`
  slices, so every song is in exactly one part whatever the count). No split (one go, exactly as before) for fewer
  than 2 songs, any listing error (logged), or two songs with the same title (casefolded): in parallel they could get
  the same file name. Each part is one `_download_part` (the old body of `download`: its own temp workspace, own
  `OutputParser` and `Result`, own retry archive copy, `_publish_copies`/`_record_files` in `finally`); `download`
  runs them with `run_all`, merges the Results (items, files, errors, skipped, already, first non-zero exit code) and
  raises `Cancelled` (or the first other error) after all parts stopped. **Every part sees the whole playlist**, so
  yt-dlp itself names the playlist folder, and tags and numbers are the same as in one go (checked on a real 16-song
  album: identical names, tags, covers and audio fingerprints; 31.1 s → 15.6 s with 3 parts). `ITEM_PRINT` carries
  `playlist_count` and `Item.n_entries` prefers it: with `--playlist-items`, yt-dlp's `n_entries` counts only the part.
  Several yt-dlp share `download-archive.txt` (yt-dlp locks it for each line it adds).
- **`SLOTS` (V6.4):** at most `download_workers()` yt-dlp downloads (and listings for a split) run at once in the whole
  app (`_Slots.use(cancel)`, a condition variable; the limit is read at every start; Cancel while waiting raises
  `Cancelled`). Needed because links already run `download_workers()` at a time on the page and each can now have
  parts. Only a running yt-dlp holds a slot (never a thread waiting for its parts), so it cannot deadlock. Tests:
  `tools/downloader/tests/test_parts.py` (removing the cap fails them: 4 ran at once with a limit of 2).
- If yt-dlp exits 0 but there is no `MT_FILE`, no recognised skip and no error, `download` adds
  `UNREADABLE` ("yt-dlp finished but the app could not understand its output. Try Update yt-dlp."):
  yt-dlp's output format has probably changed.
- `download(request, guard, on_update, log, cancel) → Result`: runs yt-dlp via `proc.stream`
  in a workspace, then `guard.record`s every finished file (yt-dlp writes them itself). The
  recording is in a `finally` (`_record_files`), so files yt-dlp reported with `MT_FILE` are
  recorded even when the download is cancelled or fails (V3.1); albums use `download` per track,
  so the same holds for them.
- `update_ytdlp()`: `yt-dlp -U`, with a pip-update fallback when the executable's shebang
  identifies its Python; otherwise a plain message gives the manual update command (see section 15).
- **SoundCloud artwork** (`artwork`, `best_artwork`, `artwork_candidates`, `fetch`): reads
  track/set/profile info with yt-dlp (works even for DRM tracks), downloads the largest
  cover (`original` first), up to 6 at once, saved in order into `Artwork`. A cover shared by a
  set is named after the set. `fetch` only opens `http`/`https` links (`ValueError` otherwise);
  `best_artwork` skips a link that raises `OSError` or `ValueError` and tries the next one.
- **Download as album** (`list_tracks`, `list_album`, `album_tracks`, `Album`, `AlbumTrack`,
  `download_album`, `tag_album_file`, `album_cover`): lists the tracks behind one or more
  links without downloading, then (after the user picks tracks, order, name and cover in
  `AlbumDialog`) downloads them into `Albums/<name>` (an **existing folder of that name is reused**, as the
  album window says: new songs are added, nothing already there is replaced) as
  `01 - Artist - Title.ext`, several at a time, ignoring the history, then tags each song
  (album, track n/total, album artist = the shared artist or "Various Artists", cover)
  on a copy, verifies, and swaps it in.

**Run summary and Details (V4.1, UX-09):** `logic.run_summary(saved, skipped, failed, artwork=, unfinished=)` is the line
shown when a run ends ("8 downloaded, 2 failed, 3 skipped (downloaded before)."; "Nothing downloaded: 2 failed." when nothing
was saved, then drawn in the error colour by `_say`; cancelled links are counted as "not finished"). The tab counts per run
(`run_links`, `run_done`, `run_counts`, filled in `_on_url_done`). Right-click → **Details…** or ⌘I/Ctrl+I on a row
(`show_row_details`) shows every cell in full, the link and the saved file; when the text names `BROWSER_SETTING`
(`logic.is_sign_in_problem`) it offers **Open Settings** (`bus.show_tool('settings')`). Sign-in data is already hidden
from the log lines a job keeps (`hide_cookies` runs before `job.log`). The album window shows a failed listing's error
itself (not "see Activity", which is behind it) and has a **Details…** button (`show_problem_details`) listing every
problem and the reading job's log lines; a Details window opened from it is its child, so it appears on top.

**Open folder (V4.8, UX-17)** opens the folder of the newest download in the list (where it really went), else the current
Downloads/Videos folder.

**`ui.py` (`DownloaderTab`):** link box (paste); V4.7 (UX-11) two rows under it: the options (Audio|Video segmented switch,
format combo, playlist combo; a `FlowRow`) and the actions (Paste, **More ▾** holding Update yt-dlp, then Cancel, Download as
album, Download); the bottom buttons are a `FlowRow` too, with the summary line under them. Buttons (Paste, Clear list,
Download, Download as album, Get artwork, Cancel, Update yt-dlp, Open folder, Open
Albums folder, Send to Library, Retry failed and Download skipped again (hidden until needed)), and a table (`COLUMNS`: Title/link, Status, Progress, Speed,
ETA, File, and an unlabelled Play-button column) where each link is a bold row and playlist items appear under it. `_run(...)`
submits **one Job** that downloads the links `download_workers()` at a time; updates reach
the table through `_Relay` signals (`item`, `url_done`). Rows are keyed by the `Item` object
(`id(item)`), so code feeding the table must keep its items alive (a `Result` does).
**Send to Library (V4.2, UX-02)** uses only rows shown in the list: `result_paths()` = the selected rows' files (a link's row:
every file its download made, `link_files[index]`; a song's row: its File cell), else every link's files; still on disk,
each once; never artwork. The button says "Send selected to Library (N)" / "Send all to Library (N)" and is greyed out with
nothing to send; Clear list empties `link_files` (Clear list is greyed out while downloads run).
After **Cancel**, `_mark_cancelled` sets every row still waiting or mid-way (any status not in
`FINISHED`: Done, Downloaded, Skipped…, Failed, Same cover, Cancelled) to "Cancelled" and stops
its busy bar (V3.3). An album's File cell shows `Albums/<name>` with the system's own separator.

### 8.2 Library & Tags (`tools/library`)

**`logic.py`:**
- `Track`: path, `original` fields, `current` fields, cover (`KEEP` / None / bytes),
  `clear_all`, `can_explicit`, format; `changed`, `changes()`, `revert()`, `snapshot()` (an
  independent copy for a background job).
- Loading: `collect(paths)` (files + folders recursively, supported extensions only),
  `load_track(path)`. The UI loads in a Job. Within each added folder, tracks start in
  `album_order` (album artist, album, disc, track, path).
- Editing helpers: `shared_value` (returns the `KEEP_TEXT` sentinel when selected tracks differ; since V4.5 the editor never
  shows it as text), `apply_edit` (the sentinel restores each track's own value from the snapshot), `clear_metadata`, `set_cover`,
  `remove_cover`, `renumber` / `number_tracks` (1, 2, 3… keeping `/12` totals), `move_block`,
  sort keys (`column_key`, `track_order` also reads leading numbers in file names). `GENRES`
  presets.
- **Saving** (`save_track`, `save_many`, `apply_saved`): copy the file into a `Tagged`
  workspace → read tags + audio fingerprint → `tags.write_tags` → verify fields, cover and
  fingerprint → publish. A file the app made (`guard.is_own`) and that is unchanged since
  (`guard.unchanged_since_recorded`) is replaced in place; anything else, including an own file
  another program changed, becomes a new copy in `Tagged\` (with a log line). Afterwards the track points at the saved copy, so
  further edits update that copy instead of making another.
- **Export** (`ExportTarget`, `APPLE`, `SPOTIFY`, `export_track`, `export_many`,
  `write_report`, `prepare_cover`, `output_rate`, `default_export_name`):
  - Apple: AAC 256 kbps `.m4a` (`ipod` muxer); audio already AAC → copied, not re-encoded.
  - Spotify: MP3 320 kbps, ID3v2.3, no ID3v1, one square JPEG cover ≤ 1000 px; already-MP3
    files are byte-copied.
  - Sample rate kept where allowed (hi-res → 44.1/48 kHz), >2 channels → stereo, lossy
    source noted. Tags written fresh from the track's current (even unsaved) values; optional
    album name, cover for every song and Explicit.
  - Tags outside the ten fields (lyrics, composer, ReplayGain…) are **not** copied across formats;
    `tags.other_tags` lists them per file as the note "Not carried over: …" (in `Exported.notes`
    and the report). Not listed after *Clear all metadata*.
  - Each export goes into a **new** folder `Apple Export/<name>` or `Spotify Export/<name>`
    (even a single song), plus a text report `<Target> export report <date>.txt` in the
    export subfolder. Length is checked against the source (`LENGTH_TOLERANCE` 0.1 s).
  - **Preview (V4.5, UX-14):** `export_facts(track)` (ffprobe codec + `tags.other_tags`; slow, so the export window runs it on
    a helper thread) and `export_preview(target, facts)`: "1 of 3 are already MP3: they are copied as they are and keep their
    current quality. The other 2 become MP3 320 kbps." and "Not carried over (no place for them in the export): Lyrics (1
    song), ReplayGain (2 songs)." The window shows it for the ticked tracks before anything is written.

**`ui.py`:**
- **Layout (V4.7, UX-11/12):** the page sits in a frameless `QScrollArea` (`self.scroll`), so on a small window or with
  Activity open it scrolls instead of squeezing the list (at least 150 px) or overlapping the editor. The top buttons are a
  `FlowRow` (counts at the right). The editor's fields go three to a row when the page has at least `EDITOR_WIDE` (860 px)
  for it, else two (`_place_fields`, run when the scroll area's viewport resizes; deciding by the editor's own width failed on
  Windows, where its three-per-row minimum was already over the limit); its buttons sit under the fields and the cover in two
  `FlowRow`s. **Columns…** (and right-clicking the header) shows/hides columns (`core.columns.Columns`, remembered in
  `library.hidden_columns`); every column can be dragged; Title, Artist, Album and Album Artist share the spare width; Track,
  Disc and Year are right-aligned.
- `TrackModel` (QAbstractItemModel over folders and tracks) and `TrackView` (QTreeView). `COLUMNS` are File,
  Title, Artist, Album, Album Artist, Track, Disc, Year, Genre, Comment (hidden), Explicit, Cover, Format and Status.
  Folder rows show track counts and summaries of unsaved changes and failures. Sorting and reordering keep tracks
  within their folders. Reorder mode supports dragging and Alt+Up/Down. `ChangedRowDelegate` marks unsaved rows amber, and
  (V4.5, UX-13) their Status cell says **Unsaved**, so the state is not told by colour alone.
- Shortcuts (V3.3): **Ctrl+O** = Add files…, **Ctrl+S** = Save all changes. Fixed-width columns are
  at least `header_width` wide ("Track" used to be cut off). Editor fields carry accessible names.
- `LibraryTab`: add files/folder, editor panel (`EDITOR_ROWS` grid of fields + genre presets +
  explicit combo), cover preview with Set/Remove, Number tracks, Sort by album, Reorder,
  Revert selected edits (was "Undo changes"; every unsaved edit of the selected tracks), Clear all metadata, Save selected /
  Save all changes, Export for Apple Music / Spotify, Send to Convert, context menu. **Send to Convert (V4.6, UX-18)**: Convert
  reads files on disk, so when a track to send has unsaved edits `ask_unsaved_for_convert` offers **Save edits and send**
  (saved first, then the saved copies are sent), **Send saved files** (sent as on disk; the status line says how many edits
  were not included) or Cancel.
  **Mixed values (V4.5, UX-13):** where the selected tracks differ the box is empty with the placeholder "Multiple values —
  unchanged" (`MIXED_TEXT`; the old literal `<keep>` is gone; the Explicit menu shows the same words). Focusing or leaving a
  box changes nothing; typing sets that one field on every selected track; emptying it removes the tag. Once a mixed field
  was typed in, an undo icon in the box (**Keep individual values**, `keep_actions`) puts each track's own value back. A
  field with unsaved edits on a selected track gets " •" after its name in the warning colour, and "edited, not saved" in
  its accessible name (`_mark_edited`).
  **Cover preview (V4.5, UX-19):** `update_cover` reads the file's cover on a helper thread (`_CoverRelay`), shows "Reading
  the cover…" meanwhile, and drops any answer that is not for the newest request (`_cover_request`), so fast clicking never
  shows another track's cover. A pending cover in memory is shown at once. `can_close()` warns about unsaved edits. `explicit_choice` remembers "Mark as
  Explicit" for the next export (in memory only).
- **Export flow (V4.4, UX-01):** click Export → `ExportDialog` **first** (name suggested by `default_export_name`,
  `CoverPicker`, tick/untick tracks, Mark as Explicit; while a ticked track has unsaved edits a warning-coloured note says
  so and the button reads **Save edits and export**) → only after it is confirmed, the **ticked** tracks with edits are
  saved (`save(changed, then=_export_saved)`; a file that cannot be saved is named and the person chooses whether to export
  the rest) → `export_many` as a Job with the tracks that are saved. Cancel saves nothing and keeps every edit; unticked
  tracks are never saved by an export. (Before V4.4 every edit was saved before the window even opened.) **Cancel (V4.2, UX-03):** `export_many` still returns the finished files, but a
  cancelled Job hands `None` to `on_done`; `_exported` then takes `job.result` and says "Spotify export cancelled: 1
  exported…, 0 failed, 2 not exported" (a whole-job failure says "failed: <reason>", not "see Activity").

### 8.3 Convert (`tools/converter`)

**Settings section `converter`:** preset, encoder, muxer, extension, rate, channels, bits,
mode, value… (`DEFAULTS`: FLAC).

**`logic.py`:** `get_engine()` (cached `encode.Engine`, rediscovered when program paths change),
`Choice` (form values) → `build_settings` → `EncodeSettings` (messages a person can act on),
`preset_format` (WAV/AIFF follow bit depth), `modes_for` (bitrate/quality/default),
`note_for` (hint text), `Item`/`inspect`/`inspect_many` (ffprobe each file, pick audio stream),
`collect`, `convert_many` (parallel, `NameOrder`, failures don't stop others, outputs in
order; V4.2 `on_output(index, path)` reports each file as soon as it is published, so a later Cancel cannot hide it),
`capabilities_text`. `Item.made_with` = the `EncodeSettings` its `output` was made with.

`convert_many` passes `warning` separately: such a row says `Done, with a warning → name: …`
(`WARNING_STATUS`) and the UI draws it in the amber `WARNING` text colour (V4.0; `CHANGED` is only a row tint); failures stay red.

**Form (V4.8, UX-15):** each label sits with its control in a `FlowRow` (nothing cut off on a small window). Shown are only the
controls that apply (`_set_enabled`): Preset, Sample rate, Channels always; Rate control when the encoder has more than one; the
number when it is not "Encoder default", labelled by `logic.amount_label` ("Bitrate (kbps)" or "Quality (0 to 9, lower is
better)", not "Value"); PCM bit depth for WAV/AIFF; Audio encoder, Container and Extension under **Advanced options** only with
the Advanced preset. A setting that cannot be used raises `logic.FieldProblem` (with `.field`): the message appears under the
form in the error colour and the field gets the focus (other problems still open a message box). **Check FFmpeg again** appears
when FFmpeg could not be checked. **Open folder** opens the folder of the newest converted file in the list (where it really
went, also after the output folder changed, UX-17), else the current Converted folder. The top and action rows wrap.

**`ui.py` (`ConverterTab`):** file tree (Source, Audio stream, Status/output), preset combo or
**Advanced** (any encoder + container), rate control, sample rate/channels/bit depth, Convert,
Cancel, Open folder, Send to Library, plus Add files…/Add folder…/Remove/Clear for the list, and
**Capabilities** (a window listing what this ffmpeg can encode, with a **Check FFmpeg again** button). On construction it starts the "Check FFmpeg encoders"
job (`ask_before_close=False`). **Ctrl+O** = Add files…. Right-click → **Details…** / ⌘I/Ctrl+I on a file's row
(`show_row_details`, V4.1) shows its whole status (a long ffmpeg error or warning), where the output went and its notes.
**V4.2:** each finished file reaches the page at once (`_Relay.output` → `_output_made`), so after **Cancel** its row keeps Play,
Send and Show, and `_stopped` says "Cancelled: 3 saved, 1 failed, 6 not converted." (rows never started say "Not converted
(cancelled)"). **Convert** with nothing selected skips files already converted with exactly these settings
(`_already_made`); a selected file is always converted again. Play/Send use only rows in the list (`result_paths`: the
selected rows' outputs, else all; Clear and Remove take their results with them); Send reads "Send selected to Library (N)"
or "Send all to Library (N)". Form columns have a 160 px minimum (was
220, which made the page too wide for a 1366×768 screen); every form control has an accessible name.

### 8.4 BPM & Key (`tools/analyzer`)

Finds tempo, key and Camelot code. **Fully offline**: ffmpeg decodes, numpy computes, nothing
goes over the network. Sources are only read; the only file written is an optional CSV.

**Settings section `analyzer`:** `bpm_range` (`Automatic` or `'70–140'` etc., en dash; `RANGES`).

**`dsp.py`** (numpy only, mono float32 at `RATE` = 22050 Hz):
- **Tempo** (`estimate_tempo → Tempo(bpm, strength, alternative)`):
  1. `onset_curve`: STFT 1024/hop 256 (86 frames/s) → 36 log-spaced bands, `log1p(100·E)`,
     positive frame-to-frame increase. Summed separately for **low (<200 Hz), middle
     (200–2500) and high (>2500)** regions, each normalized so they get an equal say
     (otherwise hi-hats outvote the kick and slow songs come out doubled). `MIN_FLUX`: a
     steady tone has no onsets → no BPM.
  2. Coarse score on a 0.25-BPM grid, 50–220: `sqrt(repeat × fourier) × prior`. `repeat` =
     autocorrelation at the beat length (also high at half tempo); `fourier` = average
     12-s-window Fourier tempogram (also high at double tempo); both high only at the beat.
     `prior` = log-Gaussian around 120 BPM (1 octave). `strength` = repeat at the winner;
     below `NO_BEAT` (0.1) → no BPM.
  3. Refine ±1.5 BPM in 0.01 steps with `_pulse`: one zero-padded 2²⁰-point FFT of the whole
     onset curve, magnitudes at the tempo and its 2nd–4th multiples. Within 0.05 of a whole
     number → snapped (most produced music is at whole BPMs).
  4. `alternative`: half or double tempo whose score is ≥ `ALSO_RATIO` (0.4) of the winner's
     and inside 70–180 → shown as "Could also be …".
- **Key** (`estimate_key → Key(tonic, minor, score, margin, runner_up, tuning_cents)`):
  STFT 16384/hop 4096 (1.35 Hz bins), 52–2000 Hz. `estimate_tuning`: weighted circular mean of
  the 60 strongest spectral peaks' offset from equal temperament (A = 440 Hz). `chroma`: bins
  folded into 12 pitch classes with a triangular weight (0 at a quarter-tone), √magnitude.
  `key_scores`: Pearson correlation with the 24 rotated **Sha'ath (KeyFinder) profiles**
  (`MAJOR_PROFILE`, `MINOR_PROFILE`). `margin` = best − second best.
- Speed: ~1 s for a 10-minute song (all FFTs; profiled).

**`logic.py`:** `check_ready`/`_dsp` (import `dsp` lazily; a missing numpy becomes a
`MultitoolError` with the install command), `decode` (ffmpeg → `-map 0:a:0 -ac 1 -ar 22050
-f f32le -t 600` via `proc.run(text=False)`; "no audio" / unreadable → `MediaError`),
`analyze_samples` (too short < 4 s, silent RMS < 1e-4 → `MediaError`), `analyze`,
`analyze_many` (`parallel.run_all`, `on_result` per file as it finishes), `Result` (raw BPM as
found; `bpm_sure`, `key_sure` from `SURE_*` thresholds; `notes()` / `status()` in plain
language), `fold` / **`in_range`** (applies the BPM range at display time, so changing the
range needs no new analysis), `key_name` (DJ spellings: Db major, C# minor…), `camelot`
(C major = 8B, A minor = 8A: `(7·tonic + 8 or 5) mod 12`), `camelot_order`, `bpm_text`
(128 / 127.5), `as_text` (tab-separated for the clipboard), `save_csv` (UTF-8 with BOM for
Excel, via `guard.workspace(REPORTS)` → `finalize`, `BPM and key <date>.csv`).

**Scope (V4.8, UX-16):** the empty list says "Add songs to analyze them automatically". The main button says what it will do:
**Analyze selected (N)** or **Analyze remaining (N)** (songs without a result), greyed out when there is nothing to do. **Copy
results (N)** / **Save as CSV (N)** count the results they hold, and a dim line above the buttons (`logic.scope_note`) says what
they leave out ("Copy and CSV include the 12 songs with a result; 2 that could not be analyzed are left out."); the status
after Copy/Save says it again. Copy and CSV use the BPM range shown and include the uncertainty notes. **Open folder** opens
where the last list was saved (`last_report`), else the current Reports folder. The top and action rows wrap.

**`ui.py` (`AnalyzerTab`):** Add files/folder, Remove, Clear, **BPM range** combo, and a sortable
tree (`COLUMNS`: File, BPM, Key, Camelot, Notes). The tree uses `SORT_ROLE` to sort BPM as numbers
and keys in Camelot order. The page uses the entry on each song row to read and update it.
Added order is kept until a header is clicked. The page also has Open folder (Reports), Copy results, Save as
CSV, Cancel, Analyze (**Ctrl+O** = Add files…). **Added songs are analyzed automatically**; Analyze re-runs the selected
songs, or every song without a result. Unsure values are drawn in the dim colour, errors in the
error colour. Results arrive per song through `_Relay.result`. Right-click → **Details…** / ⌘I/Ctrl+I on a song's row
(`show_row_details`, V4.1) shows the whole result and reason.

### 8.5 Player (`tools/player`): page, engine, live equalizer and hardening (phases 1-6 of PLAYER_ROADMAP.md)

Plays songs, through a live 10-band equalizer (maths in `eq.py` phase 4, connected to playback and given a panel in phase 5, V3.65). **Playing only reads files**, so nothing here uses `OutputGuard`.
Phase 1 built the engine, phase 2 (V3.45) the page and the sidebar entry (decisions made with the owner: after
BPM & Key, Settings moved to Ctrl+6, videos play as sound only). The plan and the measured numbers are in
`PLAYER_ROADMAP.md` ("Findings").

**Sound path:** `ffmpeg` decodes to raw float32 stereo on stdout (`stream.Decoder`, on a thread of its
own) → `output.Feeder` on the **sound thread** writes it into a `QAudioSink` in push mode
(`output.QtSink`) → the speakers. The EQ (`eq.Equalizer`, only while it is on) sits between the Decoder and the sink: `Feeder._equalize` turns each chunk of bytes into `(frames, 2)` floats, runs them through the equalizer and back to bytes, then the existing 16-bit conversion if the output needs it.

**`logic.py`** (no Qt):
- `PlayerTrack(path, title, artist, album, length, has_cover, folder)`, compared by identity (`eq=False`), so the
  same file can be in the list twice. `load_track(path)`: tags via `tags.read_tags`; files mutagen
  cannot read (videos, `.mka`…) get the file name as title and their length from `media.probe`; an
  unreadable file raises `MediaError`. `load_many` records each track's added folder in `folder`.
- `Queue`: the shown list (`tracks`) and the current song. `add`, `play_next` (right after the current
  song), `remove(indexes)` (returns True if the current song went: nothing is current then, and
  `next()`/`previous()` carry on from where it was), `move(indexes, to)`, `clear`, `select(index)`.
  `next()` / `previous()` return the new list position, or `None` at the end/start (the current song
  stays current). `song_ended()` = `next()`, except **repeat one** replays the same song (the Next
  button still moves on). **Shuffle** keeps a separate random play order (`play_order()`) in which every
  song comes once per round; the shown list never moves; turning it on or picking a song starts a new
  round from the current song; with **repeat all** a new round is shuffled at the end, never starting
  with the song that just played. A `random.Random` can be passed in (tests).

**`eq_presets.py`** (plain data, no numpy/scipy): `BANDS` (the standard ten), `MAX_GAIN`, `MIN_BANDS`/`MAX_BANDS` (3/20), `MIN_FREQ`/`MAX_FREQ` (20 Hz/20 kHz), `MAX_BAND_SHARE`, `PRESETS`, `CUSTOM`. V5.0 helpers: `parse_frequency(text)` (whole Hz from `62`, `62 Hz`, `1.5k`, `1500`, `1.5 kHz`, `1,5k`; a `ValueError` with a plain sentence otherwise, `FREQUENCY_HELP`), `frequency_short` (`1.5k`, the box) / `frequency_name` (`1.5 kHz`), `interpolate(freqs, gains, at)` (straight lines on a log-frequency scale, ends held), `preset_gains(name, freqs)` (exactly the preset on the standard ten, else its curve at those frequencies, rounded), `preset_for(gains, freqs)`, `free_frequency(freqs)` (the log-middle of the widest gap, two significant figures), `usable_on(rate, freqs)`. `eq.py` re-exports `BANDS`, `MAX_GAIN`, `PRESETS`, `MAX_BAND_SHARE`. It exists so the page can read them when the window opens without loading scipy (a test checks that `eq_presets` and `eq_ui` load neither numpy nor scipy).

**`eq.py`** (numpy + scipy, no Qt, no files; phase 4, used by playback since phase 5):
- `BANDS` 31, 62, 125, 250, 500, 1k, 2k, 4k, 8k, 16k Hz, ±`MAX_GAIN` (12 dB). Each band is an "Audio EQ Cookbook"
  **peaking filter** (`peaking(freqs, gains, rate)` → second-order sections), one octave wide (`Q` = 1.41); the
  bands run as one cascade in one `scipy.signal.sosfilt` call. Coefficients depend on the sample rate, so a new rate
  (another output device) needs a new `Equalizer`.
- `Equalizer(rate, channels=2, gains=None, *, freqs=BANDS, limiter=True)`: `process(samples)` takes `(frames, channels)` (or `(frames,)` mono)
  float and returns float32 of the same shape; `set_gains(values)` / `set_gain(band, dB)` (clamped); `set_bands(freqs, gains)`
  and `set_limiter(on)` (V5.0); `gains`, `freqs`, `limiter`, `preamp`, `bands_in_use()`, `idle`, `passes_through` (idle and the
  limiter fully out: an exact copy; what the Feeder's EQ-off bypass waits for). One per stream, used from one thread (the sound thread; phase 5 posts slider changes
  to it like the other Feeder commands).
- **Filter memory is kept between calls** (per band, per channel), so chunk size never changes the sound.
- **Slots (V5.0):** each band lives in a slot (frequency, target/start gain, filter memory, in use). `set_bands` keeps the
  slot of a frequency still asked for, adds a slot at 0 dB for a new frequency (it rises over the ramp), and sets slots no longer
  asked for to 0 dB (they fall over the ramp and are removed in `_drop_settled` once quiet). A retuned band is both at once (the
  old frequency fades out while the new one fades in): no click, because a 0 dB peaking filter with empty memory is exact.
  `_order` maps the bands (in the order asked for) to slots. Measured: adding, removing or retuning a ±12 dB band on a sine at
  its frequency leaves a burst 62-93 dB below the sound (the slider changes: 51-86 dB).
- **Limiter switch (V5.0):** `set_limiter(on)` blends between the limited and the unlimited sound per sample over `RAMP_SECONDS`
  (`_limit_mix`, counted in frames from the switch, so chunk sizes do not matter). Off = `soft_limit` skipped; the preamp still
  works. Measured on loud sines (1.05-1.2): the switch adds no high-frequency burst beyond the limiter's own steady bending; an
  instant switch jumps 20-40 dB above it.
- **A band at 0 dB is not computed:** it joins the cascade when it leaves 0 dB (with empty memory, which is exact
  because a 0 dB peaking filter's memory is zero) and leaves once it is back at 0 dB and its memory is below
  `SETTLED` (dropping it earlier would click).
- **No clicks:** a change is spread over `RAMP_SECONDS` (50 ms) in steps of `STEP` (32) frames, counted from the
  start of the change (not the chunk). The preamp moves sample by sample in dB over the same time. A new change
  during a change starts from where the old one had got to (dragging a slider). Measured: 51-86 dB below the
  sound; 64-frame steps or 30 ms left a faint zipper at 1 kHz (about -51 dB), an instant change clicks (up to +3 dB).
- **No clipping:** the automatic **preamp** (`preamp_db`) = minus the highest point of the combined curve
  (`response_db`, checked on a 400-point grid plus the band centres; overlapping bands go higher than any one
  band: every band at +12 gives a -18.4 dB preamp), 0 when nothing is boosted. Then `soft_limit`: samples up to
  `KNEE` (0.89, -1 dBFS) are untouched, louder ones bend smoothly (tanh) towards `CEILING` (0.99). The limiter is
  always on, also when flat (loud MP3/M4A files decode slightly above full scale).
- Bands above `MAX_BAND_SHARE` (0.9) of half the sample rate are switched off (the 16 kHz band at 32 kHz and
  below); their setting is kept.
- `PRESETS` (data, in `eq_presets.py`): Flat, Bass boost, Bass cut, Vocal, Treble boost, Loudness. Checked by ear on both computers in phase 5 and fixed.
- Speed (Mac): ~1 ms per second of 48 kHz stereo with every band on; a flat EQ is ~0.07 ms (only the limiter). V5.0, measured with
  the gains changing on every call: 10 bands ~2.7 ms, **20 bands ~3.4 ms** per second of sound (about 0.3% of one core).
- Tests (`tests/test_eq.py`, 145): see section 12.

**`stream.py`** (no Qt): `ffmpeg_command(ffmpeg, path, rate, start)` →
`-ss <start> -i <file> -map 0:a:0 -vn -f f32le -ac 2 -ar <rate> -` (`-ss` before `-i` is a fast seek;
left out at 0). Always float32 stereo; ffmpeg resamples to the output's own rate.
`Decoder(path, rate, start)`: `start()` runs ffmpeg through `proc.stream_bytes` on a thread and keeps up
to `BUFFER_SECONDS` (1 s) ready (ffmpeg waits while it is full). `read(max_bytes)` never waits and
returns whole frames (`FRAME_BYTES` = 8). `finished` once ffmpeg ended and everything was read; `error`
then holds a `MediaError` ("“x.mp3” could not be played. ffmpeg said: …") or `ToolMissing`. `stop()` kills
ffmpeg (process tree) and drops the buffer. **Seeking = a new Decoder at the new position.**
**Plain messages (V3.7):** `explain(name, lines)` turns ffmpeg's error lines into what the owner reads, by `PROBLEMS`
("No such file or directory" → “x” could not be found (moved or deleted); "Permission denied" → not allowed to read it;
"Invalid data found" (also an empty file) → damaged or not a sound file; "matches no streams" → has no sound in it;
"Input/output error" → could not be read any more); anything else keeps "ffmpeg said: …". ffmpeg's own last lines stay in
`Decoder.details`, which the Feeder writes to the log. There is no "file exists?" check before ffmpeg: a missing ffmpeg
must win (it affects every song), and ffmpeg's "No such file" says the same thing.

**`output.py`:**
- `Feeder` (no Qt) is the playing logic. Commands arrive from any thread through `post(command, *args)`
  (`play(path, start)`, `pause`, `resume`, `seek`, `volume` 0–1, `eq(gains, on)`, `stop`, `devices_changed`,
  `close(done_event)`); `tick()` (every `TICK_MS` = 5 ms on the sound thread) carries them out, looks at the outputs if a
  change is due (see below) and tops the sink up. A `MultitoolError` from any of these stops playback with its message (`_safely`). Events go out through `notify(kind, value)`: `state` (`stopped`, `connecting`,
  `playing`, `paused`), `position` (every `POSITION_EVERY` = 0.1 s, and at every start, seek and end),
  `ended` (path), `error` (a message for the user), `device` (name of the output being opened), `format`.
- **V5.0:** the `eq` command is `eq(gains, on, freqs=None, limiter=True)` (None = the standard ten); the Feeder keeps `_eq_freqs`
  and `_eq_limiter` too and calls `set_bands` + `set_limiter(on and limiter)` on the running equalizer. Turning the EQ on mid-song
  starts the bands flat and ramps toward the selected gains and limiter setting; turning it off ramps the bands to 0 and the limiter out, and the
  chunks skip the equalizer once it `passes_through` (before V5.0 the limiter stopped at once, which could click on a loud song).
  The `format` event becomes `AudioOutput.rate_changed(rate)`; the page passes it to `EqPanel.set_output_rate`.
- The Feeder remembers one gain per frequency (3–20 bands in the Player). Starting a song, seeking or moving to another
  output gives the filters fresh memory at the output's sample rate. The limiter defaults to on. Switching it off blends
  out limiting over 50 ms while the automatic preamp stays active. Samples already in the output buffer finish playing
  with their original settings.
- The equalizer module is imported by
  `_load_eq`; `AudioOutput.preload_eq()` starts that import once on a plain thread (`_preload_eq`): the page calls it at
  every Play (only the first does anything) and, since V6.05, in `warm_up` when the EQ is on. `AudioOutput(preload_eq=True)`
  still preloads at creation for other callers; the page passes False and decides itself. Preloaded because importing scipy
  takes ~0.3 s warm (several seconds the very first time after installing) and must not freeze a playing song. If it is
  missing, `MultitoolError(NO_SCIPY)`: a plain message and playback stops.
- **Position** = where the decoder started + (bytes written to the sink − bytes still in the sink) ÷
  bytes per second, never below the start. A seek keeps the sink: up to `BUFFER_MS` of the old position
  still plays out first and is not counted.
- **Opening the output** (`_ensure_sink`, on the sound thread; a Bluetooth output can take ~2 s, which
  the `connecting` state covers): always the system's **default output**. `_formats` tries, best first: stereo before mono;
  the device's **own sample rate** (AirPods 48 kHz, MacBook speakers 44.1 kHz), then `RATES` (48 and 44.1 kHz); **float32**
  before **16-bit** (V3.7 added the other rates and mono). ffmpeg always resamples to the rate the sink accepted, so nothing
  plays at the wrong speed; `to_output` mixes the two channels for a mono output and converts to 16-bit (`to_int16`, numpy)
  when needed; float stereo passes untouched. Every open writes one log line (`Sound output: <name>, float stereo at 44100 Hz.`;
  the name is in the system's language, e.g. "Altavoces del MacBook Pro"), and each refused format one more. Sink buffer
  `BUFFER_MS` = 40 ms. No output, or one that refuses every format → `NoSoundOutput` (a `MultitoolError`) with a plain message
  (`NO_OUTPUT`). The next song reuses the open sink; `stop` closes it.
- **Following the system output:** `devices_changed` (from `QMediaDevices.audioOutputsChanged`) only schedules a look at
  the outputs `DEVICE_SETTLE` (0.15 s) later; more changes in that time push it back, so a burst (a Bluetooth output
  connecting) is handled once, on the final default (`_check_device`). It acts only when the default output is now another
  device (macOS reports a reconnecting device in two steps: it appears, then becomes the default). Playing or paused: the
  sink is reopened on the new default and decoding restarts at the current position (paused stays paused; `_reopen`). Not
  playing: the sink is closed and the next Play opens the new default. **No default at all:** if our output is still
  connected (`backend.has_output`) nothing happens; if it is gone, playback is **held** (`DISCONNECTED`).
- **Held (V3.7):** when no output can be opened (ours vanished with no replacement, the new default refuses to open, or the
  output keeps failing) the Feeder `_hold`s: it kills ffmpeg, closes the sink, keeps the song and the position, goes to
  `paused` and sends the message as an `error` event. Nothing then runs. `resume` (the Play button) opens whatever is the
  default by then and starts decoding at the kept position; if there is still nothing, it stays held with `NO_OUTPUT`.
  `seek` while held only moves the kept position. A new device appearing does **not** start playback by itself.
- **Recovering a broken or stuck output (V3.7):** `sink.state()` / `sink.error()` are polled in `tick` (PySide6 6.12 cannot
  deliver `QAudioSink.stateChanged`). A fatal error (`OpenError`, `IOError`, `FatalError`), or sound waiting in the sink
  with none played for `STALL_SECONDS` (1.5 s), makes `_recover` reopen the default output at the same place and log why.
  After `MAX_RECOVERIES` (3) reopenings in a row, playback is held with `NOT_RESPONDING`; `RECOVERED_AFTER` (2 s) of sound
  played after a reopening gives the count back, so a rare hiccup on a busy computer never stops the music. The stall timer
  only runs while something is waiting in the sink: a slow decoder (nothing to give) is a logged **dropout**, not a stuck
  output (the sink going idle while sound is still to come is logged as `Sound dropout N`).
- **Empty songs (V3.7):** a song that ends having given no sound at all, from its start, is an error (`EMPTY`: “x” could not
  be played: it has no sound in it), so the page skips it like a broken one instead of looping through it with repeat.
  A seek past the real end (tags say longer) just ends the song.
- `QtBackend` (created on the sound thread; it imports QtMultimedia, so that loads only on first play):
  `default_output()` → `Device(id, name, rate)`, `has_output(device)` (still in `QMediaDevices.audioOutputs()`),
  `open(device, SinkFormat, buffer_bytes)` → `QtSink`.
  `QtSink` maps Qt's calls to `free`, `buffered`, `write`, `state`, `error`, `suspend`, `resume`,
  `set_volume`, `close` (stopped and freed on the sound thread). Tests use a fake with the same methods
  (`tools/player/tests/conftest.py`), driven by a clock the test moves.
- `AudioOutput(QObject)` (`log=`: where the Feeder's notes go; the page passes `PlayerTab._engine_log`, which writes
  `Player: …` to the app's log, thread-safe): owns the sound `QThread` (a `QTimer` there calls `tick`). `play`, `pause`,
  `resume`, `seek`, `set_volume`, `set_eq(gains, on)`, `stop` return at once; the signals `state_changed`, `position_changed`,
  `ended`, `error`, `device_changed` arrive on the GUI thread. **`close()`** (waits) stops the timer, kills
  ffmpeg and frees the sink on the sound thread, then ends the thread. The page calls it
  in `shutdown()` (window close) and imports `output` only in `warm_up` or on the first Play, never before the window is
  up (start-up rule).

**The page (`ui.py`, `PlayerTab`, V3.45).** Since V4.7 inside a frameless `QScrollArea`: when the equalizer and the list do not
both fit, the page scrolls and the list keeps `LIST_MIN_HEIGHT` (170 px, about five songs) instead of shrinking to its header.
Columns via `core.columns.Columns` (Album fills the rest; Length right-aligned; hidden ones remembered). Top to bottom: Add files… (**Ctrl+O**) / Add folder… / Remove / Clear;
*now playing* (cover 96 px, title, "artist · album", **Edit tags**); the transport row (shuffle, previous, play/pause,
next, repeat, then the volume slider); the seek bar (elapsed, `SeekSlider`, total); the song tree (`COLUMNS`: Title,
Artist, Album, Length). The playing song is bold with a teal play mark, which also appears on its folder row. A song that failed is red with
the reason as a tooltip. The page ends with a status line. Play/pause is the only teal-filled
button. Icons are drawn in `core/icons.py` (`play`, `pause`, `previous`, `next`, `shuffle`, `repeat`, `repeat_one`,
`speaker`, plus `player` for the sidebar); shuffle and repeat are dim when off and teal when on.

**The equalizer panel (`eq_ui.py`, `EqPanel`, V3.65)** sits between the seek bar and the list; no sound or scipy in it (the page builds it
when the window opens). One header row that is always visible: **Show equalizer / Hide equalizer** (a ghost button; the equalizer
works either way), **EQ off | EQ on** (`Segmented`), the preset menu and **Reset**. The ten `BandSlider`s (hidden at first, not
remembered between runs) are in a block at most 900 px wide: the dB value above (`+3`, `0`, `−3`; dim at 0) and the frequency below
(`31 … 500, 1k … 16k`). A `BandSlider` is a `QSlider` drawn by hand (`paintEvent`, own mouse handling: a click jumps there, dragging
follows; Up/Down 1 dB, Page Up/Down 3 dB, Home/End −12/+12; since V4.0 Left/Right also move a focused band 1 dB, see `keeps_key`): a faint line at 0 dB
across the whole column (the ten columns touch, so it reads as one line), a grey track, a teal bar from 0 dB to the handle, a white
handle and a teal focus ring. With EQ off the sliders are drawn in `border`/`faint`/`muted` but stay usable. Whole dB, ±12.
- **V5.0 bands and limiter.** The header is a `core.flow.FlowRow` (it wraps): Show equalizer, EQ off|on, preset, Reset, **Add band**,
  **Remove …**, **Standard bands** (these three show only while the sliders are shown: they act on them, and hiding them keeps the
  row on one line at 960×600), the **Limiter** check box (ticked = on; a check box because a two-part switch made the row wrap and
  the page scroll at 960×600) and, while the EQ is on and the limiter off, the warning-coloured note "Limiter off: loud parts can
  distort". The bands are `BandColumn`s (value, `BandSlider`, a `QLineEdit[role="band"]` frequency box), made as needed and reused
  (column *i* always shows band *i*, low to high), inside `bands_scroll`, a `QScrollArea` that scrolls sideways when the columns
  (`BAND_MIN_WIDTH` 52, `BAND_MAX_WIDTH` 90 px) do not fit; its height is set to the columns plus the scroll bar only when needed.
  Under it `band_note` (error colour: a refused frequency) and `rate_note` (warning colour: bands above `MAX_BAND_SHARE` of the
  output's rate are off there). A typed frequency (`editingFinished`: Enter or leaving the box) is parsed; wrong or taken = note +
  old text back, nothing sent; else the bands are sorted again and the box keeps the focus if it had it. **Remove** acts on the
  band last clicked or focused (`_picked`, via an event filter on press and focus-in) and names it ("Remove 1.5 kHz"); Add/Remove
  are greyed at 20/3 bands with a tooltip saying why (`ADD_FULL`, `REMOVE_FEW`, `REMOVE_PICK`). **Standard bands** reads the
  current curve at the ten standard frequencies (`interpolate`). Unticking the limiter keeps it on and calls `ask_limiter_off(yes)`:
  a `QMessageBox` opened with `open()` (never `exec()`), "Turn limiter off" / "Keep it on" (default, escape and focused); `yes()`
  runs only on "Turn limiter off". Ticking it asks nothing, nor does `set_state` (remembered settings). The limiter box is greyed
  while the EQ is off. `freqs()`, `limiter()`, `set_state(gains, on, freqs=, limiter=)`; the page sends
  `set_eq(gains, on, freqs, limiter)`.
- `EqPanel.changed(gains, on)` is emitted for every change the user makes (slider, preset, Reset, on/off), never for `set_state`
  (which loads remembered values). The **preset menu** shows the preset the sliders match exactly, else **Custom** (an entry that
  exists only while it applies), so Reset or moving a slider back onto a preset shows its name again; choosing a preset sets the
  sliders. Accessible names follow the value (`62 Hz, plus 3 dB`, `250 Hz, minus 5 dB`, `1 kHz, 0 dB`); the menu is
  `Equalizer preset`, the switch `Equalizer on or off`.
- The page forwards `changed` to `AudioOutput.set_eq` and starts a 0.4 s timer that saves the settings; on the first Play it
  sends the current state before the `play` command, so the first song already has it.
- **Size:** the sliders like 96 px of height but shrink to 56 px. Since V4.7 the list keeps `LIST_MIN_HEIGHT` and the page scrolls
  when that and the sliders do not fit (a 960×600 window leaves 504 px; a test checks that the list keeps its height and the
  page scrolls with the sliders shown, and does not with them hidden).
- **Play buttons elsewhere (V3.55):** `play_files(paths, now)` (called by `window.route_play`) loads the songs like
  `load`; with `now` they go right after the playing song (`Queue.play_next`) and the first one starts, otherwise they
  join the end (`Queue.add`) and nothing is interrupted. The other tools' buttons: Download has a narrow last column
  (`PLAY_COLUMN`) with a Play button per row (only while the file or album folder exists; a playlist's own row plays
  its songs; never on rows of a Get artwork run, V6.45; `_playable(row)`), Library `play_selected` (plays the saved file, warns about unsaved edits), Convert
  `play_outputs` (converted files only, button greyed until something is converted), BPM & Key `play_selected`.
  Each has a right-click Play / Add to queue. Messages go in each page's own status line (no dialogs).
- **Adding songs** (`accept_files`, drag and drop, the buttons): `logic.load_many` runs as a `Job` (title "Add N
  item(s) to the Player", `ask_before_close=False`): `media.collect` for folders, `load_track` per file in parallel; what
  cannot be played (a picture, a missing file) is named in the status line, not in a dialog. Videos are accepted: their
  sound plays. The same file may be added twice. Songs are added at the end; the old list is **not** reopened at start-up.
- **Recent folders (V3.8):** `player.recent_folders` in settings holds the five most recently added folders,
  newest first. The arrow on the Player sidebar button lists them. Choosing one adds it to the queue, while
  choosing a folder that has moved or gone away removes it from the list and shows a message.
- **Playing:** `_ensure_output()` creates the `AudioOutput` in `warm_up()` (V6.05) or on the first Play
  (`_create_output` is the one place tests replace with a fake sound card) and connects its signals. **`warm_up()`**
  creates it early: the sound thread loads Qt Multimedia and makes the backend in the background (~70 ms of the first
  Play before), and the EQ maths start loading if the EQ is on. It never opens the output device (that waits for a song:
  opening it early can wake Bluetooth headphones and keeps the output busy; the first open still costs ~40 ms on the Mac).
  Measured (Mac, `perf/open_timing/drive.py`): app open, first song 132 ms EQ off (was 201) and 135 ms EQ on (was 501);
  cold open 532-549 ms EQ off (was 585-613), 911-932 ms EQ on (was 964-990). Window stall around the warm-up 13-16 ms
  (EQ off) / ~21 ms (EQ on), 6-9 ms without. Memory: ~+10 MB (Qt Multimedia) early; with the EQ on ~+100 MB peak (numpy,
  scipy) at ~1 s instead of at the first song. Tried and dropped: importing the EQ maths at the very start of a cold open
  (window shown 0.35 s later for 30 ms earlier sound: one Python thread runs at a time). Double-click a row = play it. `toggle_play` (button and
  **Space**): pause / resume / start the current song / start the first. **Left / Right** = 5 s back / forward
  (`skip`, only while the page is shown) **unless the focused control keeps the key** (`core.widgets.keeps_key`, V4.0: a
  button reached with Tab keeps Space and the arrows, a slider or folder row keeps Left/Right). **Enter** (and the keypad's)
  plays the focused song or opens/closes a focused folder row (`_play_current`, a `WidgetShortcut` on the list: Qt on a Mac
  treats Enter in a list as "rename", so the list's own `activated` signal cannot be used). The seek bar (`SeekSlider`) has
  `TabFocus` (Tab only, so a click leaves no outline) and its own keys: Left/Right/Down/Up ±5 s, Page Up/Down ±30 s, Home =
  start, End ignored; each emits `sought` like a mouse release. Its accessible description is "1:05 of 3:40", updated once a
  second. Previous
  restarts the song if it has played more than 3 s (`RESTART_AFTER`), else goes to the song before. Seeking past the end
  is held 0.5 s before it. A song that ends starts the next (`Queue.song_ended`, so repeat modes work); the last one stops
  and the bar returns to 0:00.
- **Errors:** the engine's message is shown in the status line (red) and written to the log. If it names **the current** song
  (it starts with `“<current file name>”`, as the decoder's messages do) that song is marked, and the next one starts; if
  **every** song in a row fails (`_failures` reaches the list length; only a song that plays to its end resets it) it stops
  instead of looping. Other problems (no sound output, the output gone or held, ffmpeg missing) do not skip, since the next
  song would fail the same way; a held output shows as **paused** (Play carries on).
- **Stale events (V3.7):** events come from the sound thread through queued signals, so one about the previous song can arrive
  just after Next was pressed. `_song_ended(path)` ignores a path that is not the current song's, and `_error` only blames the
  current song if the message names it. Without this, a song ending as Next was pressed skipped one song too many.
- **Connecting:** `device_changed` → `_device_changed(name)`: while connecting the status line names the output
  ("Connecting to “AirPods Pro”…"); it is cleared once the song plays.
- **Cover:** read with `tags.read_cover` on a small thread and shown when it arrives (only if that song is still the current one).
- **Edit tags:** `ctx.bus.send('library', [path])`; a plain message if the file is gone, or Library's busy message. Library
  then **selects that song** (also when it was already in the list; `LibraryTab.accept_files` remembers the files given and
  `select_paths` selects them after loading, opening a closed folder row). The Player has no tag editor of its own.
- **Removing songs (V4.6, UX-04):** removing a song that is not the current one leaves the now-playing title, cover, length,
  seek bar and sound alone (before, it showed "Nothing playing" while the song kept playing). Removing the current song stops
  it as before. `now_playing(title, playing)` tells the window what plays (emitted from `_update_buttons` when it changes).
- **Big view (V4.9):** **Big view / List view** (a ghost button after Edit tags, **Ctrl+B**, ⌘B; tooltip and accessible name
  follow the state) switches `big_view`. `_apply_view` hides the small cover and its words, the EQ panel and the list, and shows
  `big_panel`: a `nowplaying.CoverView` (stretch 1: the largest square its room allows, at the bottom centre; scaled each time
  from the full-size `QImage`, cached per size, never from a shrunk copy; without a cover a `surface` square with a `line` edge,
  no text), then `LinesLabel`s for title (`big_title` role, 22 pt), artist (`big`, 14 pt) and album (`big_dim`, 12 pt), centred,
  at most two lines each, the last ending in "…" (the whole text in the tooltip and the accessible name, "Song playing: …").
  The add row (`add_row`) is hidden only while the list has songs, so an empty big view still offers Add files…/Add folder…;
  drops and Ctrl+O work in both views. Transport, seek bar, volume, Edit tags and the status line stay. Remembered as
  `player.big_view`. `nowplaying.COVER_MIN` (120 px) keeps the 960×600 window from scrolling (a test checks 960×600 and
  1440×900, also with 30% wider text). The same song starting again (repeat one, Previous) keeps its cover instead of
  reading it again. The normal view's title and "artist · album" are one-line `LinesLabel`s too (V4.9 fix: a long name made
  the page 118 px wider than a 960×600 window). A `LinesLabel` that is not on screen holds its whole text (no width yet).
- **Closing:** `shutdown()` (called by `MainWindow.closeEvent`, also on the page's own `closeEvent` and `aboutToQuit`) saves
  the volume and calls `AudioOutput.close()`.
- **Settings section `player`:** `volume` (0-100, default 80), `shuffle`, `repeat` (`off`/`all`/`one`), `recent_folders`
  (up to five paths, newest first; V3.8), `big_view` (V4.9, default false), and since V3.65 `eq_on`
  (default true) and `eq_gains` (ten whole dB values, default all 0); since V5.0 `eq_bands` ([[Hz, dB], …], 3-20 pairs) and
  `eq_limiter` (default true). `eq_options()` returns `{'on', 'gains', 'freqs', 'limiter'}`: `eq_bands` when valid (sorted; whole Hz
  20-20,000, all different; gains whole within ±12), else the old `eq_gains` on the standard ten (migration), else flat.
  `save_eq` writes `eq_bands` and, while the bands are the standard ten, `eq_gains` too (an older version still reads it).
  `logic.options()` and `logic.eq_options()` always return
  valid values (anything damaged falls back; gains are rounded and kept within ±12). The preset is **not** stored: it is worked
  out from the gains (`eq_presets.preset_for`), so the menu can never disagree with the sliders. Volume and EQ are saved 0.4 s
  after the slider stops, and at once when the window closes.
- **Start-up cost:** none measurable (Mac, warm, offscreen: window ready 0.24-0.25 s with the Player, 0.27 s without; the
  difference is noise). A test starts the whole window in a fresh Python and checks that `PySide6.QtMultimedia`, `scipy`
  and `tools.player.output` are not loaded.

---

## 9. Threads and background jobs

- **The GUI thread** builds and updates widgets. Never block it (no subprocess, no ffprobe,
  no big file reads).
- **A `Job`** (`core/jobs.py`) runs `fn(job)` on a daemon thread. Inside `fn`:
  - `job.report(progress, message)`: progress 0–100 or `None` for "busy".
  - `job.log(text)`: goes to the technical log (prefixed with the job title).
  - `job.token`: a `CancelToken`; pass it as `cancel=` to `proc`/`encode`/`safety` calls and call
    `job.token.check()` between steps.
  - Return a result (→ `finished(result)` signal), or raise `MultitoolError` (→ Failed with
    that message), `Cancelled` (→ Cancelled); an expected OSError (disk full…) → Failed with the
    `FileProblem` message; any other exception → Failed + traceback logged.
- `JobManager.submit(title, tool, fn, on_done=, on_failed=, start=True, ask_before_close=True)`.
  Use `start=False`, connect signals, then `job.start()` if a fast job might finish before you
  connect.
- **Getting data back to widgets:** Qt signals emitted from the worker thread are delivered on
  the GUI thread automatically (queued connection). Tools use a small `_Relay(QObject)` with
  signals for row updates. `SettingsPage` uses its own `programs_checked` signal.
- **Inside a job, batches** use `parallel.run_all` with `file_workers()` / `download_workers()`.
- **The Player is not a Job:** playback runs on its own long-lived sound `QThread` (`output.AudioOutput`)
  plus one decoder thread per song (`stream.Decoder`), see 8.5. Nothing about it shows in Activity.
- Signals emitted after a widget was deleted raise `RuntimeError` in PySide6: catch it when a
  background thread may outlive the window (see `SettingsPage.check_programs`,
  `ActivityPanel.update_job`).

---

## 10. Data on disk

| What | Where |
|---|---|
| Settings | `%APPDATA%\Audio Multitool\settings.json` (Windows) or `~/Library/Application Support/Audio Multitool/settings.json` (Mac); top-level keys + `downloader`, `converter`, `analyzer`, `player` sections. `cookies_browser` holds only a browser name, never sign-in data |
| Download history | `download-archive.txt`, `video-archive.txt` in the same folder as settings.json |
| Output folder | Default `~/Music/Audio Multitool` (Settings → Output folder) |
| Manifest of created files | `<output>\.multitool-manifest.json` (a damaged one is kept as `.multitool-manifest.broken-<time>.json`) |
| Temp work folders | `<output>\<subfolder>\.multitool-*` (deleted after each job; leftovers older than 24 h are swept after start-up) |
| App icon | `assets\Audio Multitool.ico` (Windows, generated); Mac: inside `Audio Multitool.app` |
| Double-click launcher | `Audio Multitool.lnk` (Windows) or `Audio Multitool.app` (Mac) in the project folder; `--desktop` also creates one on the Desktop |
| Mac launcher log | `~/Library/Logs/Audio Multitool.log` (messages appended by the generated `.app`) |
| "Open with" registration (V5.1) | Windows: `HKEY_CURRENT_USER\Software\Classes\AudioMultitool.AudioFile.1`, the `OpenWithProgids` value of each audio extension, `HKCU\Software\AudioMultitool`, a `HKCU\Software\RegisteredApplications` value (Settings → Remove deletes them). Mac: Launch Services' record of `Audio Multitool.app` |
| One running copy (V5.1) | a lock file and a local socket named `AudioMultitool-<user>` in the system's temp folder |

Output subfolders in use: `Downloads` (audio, playlists in subfolders), `Videos`, `Albums`,
`Artwork`, `Tagged`, `Converted`, `Apple Export\<name>`, `Spotify Export\<name>` (+ reports),
`Reports` (BPM & Key CSV lists).

Settings/history live outside the repository by default, and generated music, shortcuts,
icons and `.venv` are excluded by `.gitignore`. Never commit the user's files or secrets.

---

## 11. Look and feel (theme)

- **One palette** in `core/theme.py`: `palette_from(text, background, primary, secondary,
  accent)` mixes every other shade (surface, raised, hover, border, line, muted, faint,
  selection, nav_active, danger, changed…). Current: dark `#0f1319` background, teal
  `#5fd3bc` primary. To restyle, change the five colours at `PALETTE = palette_from(...)`.
- Short names used across tools: `BACK, PANEL, INPUT, BORDER, TEXT, DIM, SELECT, TEAL,
  PRIMARY, CHANGED, CHANGED_SELECT, ERROR, WARNING, OK`. **`CHANGED` is a dark background tint for edited rows: never use
  it as a text colour** (it was, for Convert's "Done, with a warning", at 1.5:1). Warning *text* is `WARNING`
  (`palette['warning']`, amber `#e0a526`, `QLabel[role="warning"]`). V4.0 also added `control_border` (outline of text boxes
  and drop-down lists, 3.2:1) and `bar_fill` (progress bars that print a number inside, text 4.6:1; the thin bars keep teal).
- **One style sheet** `QSS = build_qss(PALETTE)`, applied to the whole app. Widgets are styled
  by **role properties** rather than per-widget CSS (V4.9 added `big_title`, `big`, `big_dim` for the Player's big view): `label(..., 'title'|'brand'|'section'|
  'heading'|'dim'|'error'|'ok'|'empty')`, `button(..., role='primary'|'ghost'|'danger'|
  'segment')` (ghost buttons: a faint `line` outline at rest and the `hover` shade + `border` on
  hover, V3.3, so they don't read as plain text), `QFrame[role="card"|"panel"]`, `QProgressBar[role="thin"]`, `QPushButton[role="icon"]` (flat icon-only buttons, V3.45), `QSlider` (grey track, teal filled part, text-coloured handle; the Player's seek and volume bars), sidebar buttons
  `[nav="true"]`. Object names: `Sidebar`, `Pages`, `Page`, `BottomBar`, `Drawer`, `Log`.
  Change a role at runtime with `widgets.set_role`.
- Font `'Segoe UI Variable Text', 'Segoe UI'` 10pt on Windows. On a Mac no font family is set
  (system font) and every `NNpt` in the style sheet is multiplied by 4/3 (`theme.FONT_SCALE`,
  `scale_points`): Qt counts 1 pt as 1/72 inch on a Mac but 1/96 inch on Windows, so plain
  10pt looks far too small. The log uses `Menlo` on a Mac (a missing font makes Qt slow down at start-up).
  Sidebar icons are glyphs from the Windows icon fonts `Segoe Fluent Icons` / `Segoe MDL2
  Assets` (`ICONS` map); when those fonts are missing (a Mac) `core/icons.py` draws simple line
  icons for downloader, library, converter, analyzer, player and settings (add a drawing function when adding a tool; the Player's transport icons are drawn there too). Player sidebar glyph: Play, U+E768.
  BPM & Key uses the stopwatch glyph (U+E916). New pages reuse the existing roles and palette
  (e.g. "unsure" values in `DIM`, errors in `ERROR`); no new colours.
- App icon drawn in code (`_draw_icon`: dark disc, teal ring, white note), `app_icon()`
  (cached QIcon), `save_ico()` (multi-size .ico for the shortcut).

### Design research and direction (written 6 December 2026)

**Research 1: signs of AI-made design** (community lists, so treat them as rules of thumb):
[Anti AI slop ban list](https://github.com/Laith0003/ux-skill/wiki/Anti-AI-slop-ban-list),
[Spot the slop](https://world.hey.com/kostac/spot-the-slop-a-ui-designer-s-guide-to-fixing-ai-defaults-4c448c9c),
[How to fix the AI-generated look](https://dev.to/alanwest/how-to-fix-the-ai-generated-look-in-your-frontend-1ahh),
[AI design isn't ugly, it's fluent](https://uxdesign.cc/ai-design-isnt-ugly-it-s-fluent-and-that-s-the-problem-131b2f4eb78c).
The tells they agree on: purple-to-blue gradients, neon or cyan-on-dark accents, glassy
blurred cards with glowing borders, everything in rounded cards (cards inside cards, three
equal feature cards under a centred hero), emoji or stock icons, the default Inter font,
made-up numbers and names, and filler text. Their fix: decide real content, a type scale,
spacing and radius *before* designing, instead of accepting defaults.

**Research 2: good design for a dark desktop audio tool:**
[Sound On Sound on audio-software design](https://www.soundonsound.com/node/4906709),
[Toptal on dark UI](https://www.toptal.com/designers/ui/dark-ui-design),
[8 tips for dark theme design](https://uxplanet.org/8-tips-for-dark-theme-design-8dfc2f8f7ab6).
Audio work needs a lot of information visible at once, readable at a glance; style must not
cost clarity. Use dark grey, not pure black, and off-white text, not pure white; keep text at
4.5:1 contrast or better (WCAG); use few accent colours; shadows don't work on dark, so
separate layers by shade; dark backgrounds expose weak spacing and type hierarchy, so
hierarchy has to come from size, weight and brightness.

**Reference check (6 December 2026):** the Sound On Sound URL above could not be retrieved
by the web checker; retained as a historical reference, not freshly verified evidence. The other
research links were retrieved; the Impeccable, TechRadar and Spotify URLs below were refreshed.

**The direction the app follows (don't drift from it):**
- **One dark-grey palette with one accent** (teal `#5fd3bc`), all shades mixed from five
  colours in `core/theme.py`. No gradients, no glow, no glass, no shadows: layers are told apart
  by a slightly lighter shade and a thin line.
- **Contrast, measured (V2.9):** main text 15.5:1, dim text 5.8:1 (5.4:1 on the sidebar), teal
  on the background 10.2:1, button text on teal 10.2:1, errors 6.2:1. Only disabled text is
  lower (3.2:1), on purpose. Re-measure after changing the palette.
  **Re-measured V4.0:** warning text 8.5:1 on the page, 8.2:1 on alternating rows, 5.3:1 on a selected row; empty-list hints
  (now the dim colour) 5.8:1 (they were `faint`, 3.2:1); text-box outlines 3.2:1 (were 1.4:1); progress number on its fill
  4.6:1 (was 1.5:1). In a *selected* row Qt draws all text in the selection colour (9.7:1), whatever colour the item has,
  so a selected row loses its error/warning colour but never its readability (checked on a rendered tree).
- **Keyboard focus ring (V4.0):** buttons get a 2 px outline in the text colour (teal on the sidebar), with the padding
  reduced by 1 px so nothing moves; check boxes a 1 px outline; text boxes, drop-downs, spin boxes, tables and lists a teal
  border (as text boxes already had). Qt style sheets cannot tell a mouse click from the keyboard, so buttons use the `TabFocus`
  policy (`widgets.tab_focus`) and only ever get focus from Tab. Verified on rendered pictures (`tests/test_access.py`).
- **Dense, table-first pages:** the work happens in tables and short button rows, with no hero
  area and no intro text. Hierarchy comes from the page title, bold row/heading text, and dim
  versus normal text (`label` roles), not from decoration.
- **Text only where it helps:** labels, hints where something isn't obvious, real status
  messages. No slogans, welcome text, or invented numbers.
- **Platform-native text:** Segoe UI on Windows and the system font on a Mac, never a trendy
  default font. Sizes are scaled on a Mac so both look alike (see above).
- **Icons:** simple line icons in the text colour (Windows icon font, or drawn in
  `core/icons.py` on a Mac), no emoji, no colour.
- **Known borderline spots (left as they are):** the Settings page groups its sections in
  rounded boxes and the Download tab has a rounded artwork panel. They are single-level, they
  group things that belong together, and they carry labels, so they are functional rather than
  decorative; don't add more nesting. The error tab title uses a "⚠" character.

### Player and EQ: design research and direction (phase 0, December 2026)

**Research 1 (signs of AI-made design), re-checked for the Player:** the tells listed above still
match current lists ([How to detect AI slop](https://github.com/Laith0003/ux-skill/wiki/How-to-detect-AI-slop-in-your-design),
[7 signs a UI has been vibe coded](https://www.thefountaininstitute.com/blog/signs-vibe-coded-ui),
[Impeccable anti-patterns](https://impeccable.style/slop/)). New for
a player: gradient or glowing "now playing" panels, blurred album art behind everything, bouncy
animations, and a spectrum or curve graphic that is only decoration.

**Research 2 (well-made players and EQs):**
[MacStories on Doppler for Mac](https://www.macstories.net/reviews/doppler-for-mac-offers-an-excellent-album-and-artist-focused-listening-experience-for-your-owned-music-collection/)
(praised for an uncluttered, album-first layout with a plain queue),
[MusicBee review](https://www.ghacks.net/2015/04/21/musicbee-review-the-ultimate-music-player/?amp)
(its seek bar shows the time you would jump to while hovering),
[foobar2000 review](https://www.techradar.com/reviews/pc-mac/software/audio-software/foobar2000-review-1326087/review)
(powerful but its default look divides people: density without hierarchy),
[EQ preset UX](https://screensdesign.com/articles/mobile-audio-equalizer-preset-controls-ux/)
(an explicit EQ on/off next to a Flat preset),
a [Spotify community request](https://community.spotify.com/forum/en/discussion/7477735/equalizer-with-numeric-values-and-reference-lines)
(users want dB numbers and reference lines on EQ sliders), and
[WCAG 1.4.11 non-text contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast)
(slider tracks, handles and focus rings need 3:1 against what is next to them).

**Direction for the Player page (same palette and roles as the rest of the app, no new colours):**
- **Now playing** at the top: cover (about 96 px, square, no shadow), title in bold, artist and
  album in dim text, **Edit tags** as a ghost button. No blurred art background.
- **Transport row** under it: previous, play/pause, next. Play/pause is the only teal-filled
  button on the page. Shuffle and repeat are line icons that turn teal when on. Volume is a short
  slider at the right end.
- **Seek bar** full width, elapsed time left and total right in fixed-width digits; hovering shows
  the time you would jump to (as MusicBee does).
- **Queue** below, in the same table style as the other pages. The playing row is marked with a
  small drawn play icon and bold text, not a coloured background (selection already uses one).
- **EQ panel:** Each of the 3–20 bands has a vertical slider, a gain readout above it and an editable frequency below it.
  The sliders share a 0 dB reference line. Teal fill between that line and each handle shows the size and direction of
  the adjustment. The band area scrolls sideways when needed. The header controls wrap to fit the page. Collapsing
  the sliders keeps the preset and EQ on/off controls available (see section 8.5).
- Left out on purpose: spectrum analysers, curve graphs, glow, gradients, knobs and LED-style
  meters.

### Motion (V5.2)

**Research (December 2026, five sources):** [NN/g, "Executing UX Animations: Duration and Motion"](https://www.nngroup.com/articles/animation-duration/)
(100-500 ms, shortest that is not jarring; ~100 ms for small feedback, 200-300 ms for larger changes; long animations are the
common mistake); [Apple HIG, Motion](https://developer.apple.com/design/human-interface-guidelines/motion) (motion only with a
purpose; avoid it on frequent interactions; never the only signal; honour Reduce Motion) and Apple's
[Reduced Motion criteria](https://developer.apple.com/help/app-store-connect/manage-app-accessibility/reduced-motion-evaluation-criteria/);
[Microsoft, Motion in Windows](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/motion) (decelerating
curves for entrances, 167-333 ms; exits pair movement with a fade) and the older
[Win32 animation guidelines](https://learn.microsoft.com/en-us/windows/win32/uxguide/vis-animations) (100-300 ms, ideally 167 or
250 ms, starting within 50 ms). A bouncy animation is also on the AI-design tell list above.

**Rules (`core/motion.py`):** only to remove a visible jump (something appearing, disappearing or moving); `QUICK` 150 /
`NORMAL` 200 / `LONG` 250 ms; `OutCubic` (fast start, gentle stop, never past the end); nothing loops or moves while idle; no
glow, pulse or shimmer; never what the person is dragging; never at start-up (every first state is set without animation);
`tween(owner, key, …)` allows one animation per owner and key, a new one stops the old one where it is (its end step is
skipped) and starts from there, so rapid toggling always ends in the right state; `fade_in` removes its opacity effect at the
end. `enabled()`: the setting `animations`, Qt's `QAccessibilityHints.motionPreference()` (macOS and Windows reduce-motion,
Qt 6.12), and `AUDIO_MULTITOOL_MOTION` for tests. Switched off, every helper jumps to the end state, so callers have one code
path. Entries for animations whose widget was deleted are removed (`destroyed`), so a later lookup never finds a dead one.

**Animated (6):**
1. Cover cross-fade on song change (`nowplaying.CoverView.set_image(animate=True)`, both the 96 px and the big cover, now the same
   widget): before, the cover blanked and the new one popped in when read; the old one now stays until the new one arrives.
2. Big view / List view: what appears fades in (`PlayerTab._apply_view`).
3. Show / Hide equalizer: the band block's maximum height moves (`EqPanel.toggle_sliders`, key `reveal`), so the list slides.
4. Sliders glide to a preset, Reset or Standard bands (`BandSlider.glide_from`: only the drawn handle, `drawn`; the value and the
   sound change at once). A mouse press stops it.
5. Activity slides open and closed (`MainWindow.toggle_drawer`: the splitter sizes; the drawer's `MIN_HEIGHT` is lifted while it
   slides and restored at the end; a height the person dragged is remembered for the next opening).
6. The bottom bar's Pause/Play control fades in when a song starts while another page is shown (not on page switches: frequent).

**Rejected:** EQ bands appearing/disappearing (adding a band re-sorts every column; only sliding all columns would remove the jump,
which is motion for its own sake and layout work per frame); the limiter note fading in (it appears as the question closes,
which is already the transition); animating the song list itself (not needed: the list only fades as part of List view).

**Smoothness, measured** (Mac, offscreen raster at real text size, 2,000 songs in the list, each animation stepped every 16 ms
of its time with a full window repaint per step): average 0.6-2.8 ms per frame, the slowest single frame 10.1 ms (the
2,000-song list fading in at 1440×900; its first frame sets up the effect), against 16.7 ms for 60 fps. None was dropped.
A real screen adds the system's compositing; the owner's Windows PC (i9-12900K) is faster than this Mac. Not measured on
real screens or Windows.

---

## 12. Tests

- V6.7 flaky Windows test (local Windows, `tools/library` only: 94 passed, 1 skipped): on GitHub's Windows runner
  `test_play_sends_the_saved_file_and_mentions_unsaved_edits` sometimes failed with "file in use by another process" when
  the test deleted `tone.mp3` (a scanner or indexer holds a new file briefly). The test now deletes it through
  `remove_when_free` (retries for up to 10 s, then fails with the real error). Test-only change; the app is unchanged.
  If another test fails the same way on Windows, use the same helper instead of a bare `unlink()`.
- V6.5 documentation check (local Mac): **979 passed, 9 skipped** in 49 s (V6.45 added one test in
  `tools/downloader/tests/test_play_buttons.py`: rows of a Get artwork run have no Play button).
- V6.4 playlists in parts (local Mac): **978 passed, 9 skipped** in 48 s. New `tools/downloader/tests/test_parts.py` (23):
  which links split, the parts, `--playlist-items` in the command, "n/16" from `playlist_count`, every song once and
  recorded with each part in its own temp folder, the cap across two playlists, Downloads at once 1 = no parts, same
  title twice and a failed listing fall back to one go, single songs are never listed, Cancel keeps finished songs.
  `test_again.py`'s fake yt-dlp now lists and honours `--playlist-items`, so Retry failed is checked with parts.
  Real download (Mac, a 16-song YouTube album, temp folders): 31.1 s in one go, 15.6 s in 3 parts, identical files.
  **Not checked:** a real download through the page (rows and the playlist row's progress; the page code is
  unchanged), Windows, other playlist sizes, and how YouTube reacts to long runs of downloads at once.
- V6.2 Player rows appended (local Mac): **955 passed, 9 skipped** in 46 s; the new test (appended rows equal a full redraw:
  nested folders, a new run of the same folder, a loose file, an open folder, the play mark) fails without the change.
  Known, also on V5.85: `tests/test_folders.py::test_add_folder_button_and_disclosure_arrow[converter]` times out when run
  right after `tools/player` and `tests/test_open_files.py` in one pytest call; the normal full run passes.
- V6.1 Settings stray window (local Mac): **954 passed, 9 skipped** in 47 s; the new stray-window test fails without the fix.
- V6.05 sound engine ready early (local Mac): **953 passed, 9 skipped** in 47 s. New: `test_app.py` warm-up runs once and a
  failing tool is only logged; `tools/player/tests/test_ui.py` warm-up opens no output and loads the EQ maths only when the
  EQ is on (else at the first Play, once), `AudioOutput.preload_eq` runs once. `verify.py`: one song played and four queued
  in name order in all 10 cases (3 runs). App closed with five copies at the same instant, the last copy can arrive
  ~1.7 s after the start, as a second late group: also on V5.85 (the copies take turns on the lock while the first copy
  builds its window, and `QLockFile` waits longer each try). Correct, but a possible later improvement.
- V5.95 hand-over before Qt (local Mac): **949 passed, 9 skipped** in 47 s. New in `tests/test_open_files.py`: a copy
  hands over the fast way (prints SENT; the test copies now start exactly as `app.main` does), the fast way gives up at once
  when nobody runs and on a crashed copy's socket, and Python's socket path equals Qt's. `perf/open_timing/verify.py`: one
  song played and four queued in name order in all 10 cases. **Not run locally:** the Windows pipe; GitHub's Windows run covers it.
- V5.75 first song at once (local Mac): see CHANGELOG for the measured times; open-files tests updated for the new rule.
- V5.6 nested Player folders (local Mac): **943 passed, 9 skipped**. The folder import test covers two artists with identically named albums, a song directly in the root, expansion after redraw, and removing one artist from the queue.
- V5.4 Explorer handover (local Mac): **942 passed, 9 skipped** in 47.4 s. A five-process test exercises
  simultaneous launches. A separate process waits until the first batch is delivered before sending its file.
  Discarding the timestamp made that test fail. Mixed old/new arrivals in both orders and overlapping Player
  reads also failed on the unfinished patch. The tests cover a failed first read, the Windows time conversion
  and fallback, and (on Windows) the creation time of a real child process. Mac offscreen first-window timing,
  alternating three warm runs per version: median **0.373 s** for both V5.3 and V5.4. On merged V5.4
  (a6d92cc), Windows passed 939 tests with 8 skipped and macOS passed 942 with 9 skipped.
  [GitHub test run](https://github.com/drglovedemo/audio-multitool/actions/runs/47756436079).
- V5.3 late-arriving selection (Mac, 7 December 2026): full offline suite **937 passed, 8 skipped** (934 before; 3 new: the
  `more` timing in `tests/test_open_files.py`, `Queue.add_to_group` in `test_logic.py`, late songs on the page in `test_ui.py`;
  the five-copies test now accepts the parts a slow computer makes, but checks each part is in order and every later part is
  marked as the same selection). Found by GitHub's Windows run on `main` after the V5.2 merge. Breaking it 3 ways (never "same
  selection", late songs not sorted, late songs interrupting) failed a test each time.
- V5.2 animations (Mac, 7 December 2026): full offline suite **934 passed, 8 skipped** in 47 s (922 before; 12 new in
  `tests/test_motion.py`). The root `conftest.py` sets `AUDIO_MULTITOOL_MOTION=off`, so every other test runs without animation
  (unchanged results); `test_motion.py` switches them on and drives each animation with `setCurrentTime` (middle and end, no
  waiting). Breaking the code on purpose 8 ways (a bouncing curve, the fade's effect left behind, no cover cross-fade, the
  equalizer jumping open, a dragged slider gliding, Activity's minimum height not restored, a fade on every page switch, the
  computer's reduce-motion ignored) failed tests every time. Smoothness: see section 11, "Motion". Start-up unchanged (alternating
  runs: `main` 0.33-0.40 s, V5.2 0.31-0.34 s to the first tick).
- V5.1 opening audio files (Mac, 7 December 2026): full offline suite **922 passed, 8 skipped** in 48 s (904 before; 18 new in
  `tests/test_open_files.py`, plus one that runs only on Windows: the real registry under test-only names). The hand-over test
  starts five real separate copies at once. Breaking the code on purpose 7 ways (no ordering, never handing over, audio sent to
  Library, writing an extension's default, removing other apps' Open-with entries, rank Owner on the Mac, ignoring Finder's open
  events) failed tests every time. Checked by hand on this Mac with a test copy of the `.app` (then unregistered and deleted):
  `open -a` cold and while running; the default apps for MP3/WAV/M4A/FLAC/OGG were the same afterwards. **Not run:** anything on
  Windows (Explorer, Settings → Default apps, the name shown in Open with); GitHub's Windows run covers the registry code and
  the named-pipe hand-over.
- V5.0 equalizer bands and limiter (Mac, 7 December 2026): full offline suite **904 passed, 7 skipped** in 46 s (812 before; 92
  new: `test_eq.py` +26 (typed bands, 3 and 20 bands, ±12 dB at 20 bands, add/remove/retune clicks, limiter off/on, limiter
  clicks, chunk sizes, 20-band cost), `test_eq_bands.py` 41 (parsing, texts, preset curves, free frequency, no numpy at start-up,
  migration, damaged settings), `test_eq_ui.py` +14 (add/remove limits, typed frequency and focus, refused entries, presets on other
  bands, Standard bands, the limiter question, note, rate note, sideways scroll, engine and settings), `test_output.py` +8 (bands
  and limiter through the fake sound card, no jumps), the 20-band layout test ×2, and the page-height test below). Four older tests that compare whole
  settings dictionaries now also expect `freqs`/`limiter`. Breaking the code on purpose 12 ways (a new band jumping in, the limiter
  switching at once or never off, no range check, presets ignoring the bands, saved bands ignored, no re-sorting, no question,
  duplicates allowed, Add never greyed, the limiter not sent to the engine, the band block widening the page) failed tests every
  time; "Add never greyed" first made a test loop forever, so the loops adding bands are now bounded. Start-up (Mac, offscreen):
  first tick 0.30-0.33 s, against 0.33-0.36 s for a fresh copy of `main` timed alternately: no measurable change.
  **GitHub's Windows run failed once** (the sliders-hidden page scrolled by 2 px at 960×600): with a row that can wrap on the
  page, the scroll area sized the page by the list's preferred height, not its minimum. `ui._Content.heightForWidth` now
  returns the layout's `totalMinimumHeightForWidth`; a new test reproduces it on any computer (fails without the fix).
- V4.9 big "now playing" view (Mac, 7 December 2026): full offline suite **812 passed, 7 skipped** in 42 s (797 before; 15
  new: `tools/player/tests/test_big_view.py` 11, the big-view layout test in `tests/test_layout.py` ×4 (960×600 and 1440×900,
  normal and 30% wider text); two settings tests now also expect `big_view`). Breaking the code on purpose (the list not hidden;
  the add row hidden on an empty list; the cover scaled from the last small copy; text never ending in "…"; the choice not
  saved; the normal view's plain label back) failed a test each time. Pictures at 960×600 and 1440×900 were looked at (with
  and without a cover, a two-line title, an empty list). Start-up (Mac, offscreen, 5 runs): first tick 0.29 s (0.28 s before).
- V4.8 UI audit batch 9 (Mac, 7 December 2026): full offline suite **797 passed, 7 skipped** in 41 s (785 before; 12 new:
  `tests/test_tool_clarity.py` 8, a BPM & Key UI test, the wider-text layout test ×2, Convert in the whole-button test). Breaking
  the code on purpose (encoder fields always shown; a relative output folder accepted; Open folder ignoring results; the scope
  line hidden) failed a test each. **Batch 8 alone fails GitHub's Windows check** (3 layout tests, the wider Windows text); batch
  9 fixes it, so merge batch 9 (it contains batch 8), not batch 8 on its own.
- V4.7 UI audit batch 8 (Mac, 7 December 2026): full offline suite **785 passed, 7 skipped** in 38 s (773 before); 12 new in `tests/test_layout.py` and
  the Player height test rewritten. Every page was also looked at as pictures at 960×600 and 1920×1040. Breaking the code on
  purpose (no editor reflow; fitting over a dragged width; the Player list squashed; Activity fixed at 240 px) failed a test
  each; the old one-row Download page fails the whole-button test.
- V4.6 UI audit batch 7 (Mac, 7 December 2026): full offline suite **773 passed, 7 skipped** in 37 s (768 before; 5 new:
  `tests/test_cross_tool.py` 3, two Player tests). The old removal test removed another song but never checked the now-playing
  text, which is how UX-04 went unnoticed. Breaking the code on purpose (the old removal bug; Edit tags not selecting;
  unsaved edits sent silently) failed a test each time. The bottom bar was checked as a picture at 960 and 1440 px wide.
- V4.5 UI audit batch 6 (Mac, 7 December 2026): full offline suite **768 passed, 7 skipped** in 37 s (761 before; 7 new in
  `tools/library/tests/test_editor_clarity.py`). Breaking the code on purpose (a late cover shown; `<keep>` back in the box; a
  refused image clearing the preview; the preview ignoring copies) failed 1, 1, 1 and 2 tests. The editor and export window
  were also looked at as rendered pictures (the Status column was too narrow for "Edited, not saved", hence "Unsaved").
- V4.4 UI audit batch 5 (Mac, 6 December 2026): full offline suite **761 passed, 7 skipped** in 37 s (759 before); two old export tests that described
  the old order (save first) were rewritten, plus tests for unticked tracks and the window's button text. Saving every shown
  track instead of the ticked ones made a test fail.
- V4.3 UI audit batch 4 (Mac, 6 December 2026): full offline suite **759 passed, 7 skipped** in 36 s (752 before; 7 new in
  `tools/downloader/tests/test_again.py`, with a fake yt-dlp that writes real files). Breaking the code on purpose ("again"
  downloading straight into the folder; a retry forgetting the songs that worked; a retry built from the current controls;
  publishing after the temp folder is gone) failed 1, 2, 1 and 1 tests. A batch 3 test that picked "the last row" was flaky
  (links run in parallel) and now finds the row by its file. **Not run:** real yt-dlp downloads (`--online`), Windows locally.
- V4.2 UI audit batch 3 (Mac, 6 December 2026): full offline suite **752 passed, 7 skipped** in 36 s (739 before; 13 new:
  `tests/test_handoffs.py` 6, `tools/converter/tests/test_converter_results.py` 4 (one with real ffmpeg), 2 Download and 1
  Library export-cancel test). Breaking the code on purpose (no early report of finished files; the Bus ignoring a refusal;
  Convert redoing finished files; a cancelled export called a failure) failed 1, 2, 2 and 1 tests. Leaving old results in
  Download's `link_files` after Clear made no test fail: Clear also restarts the link numbering, so they are overwritten anyway.
  **Not run:** real drag and drop from Finder/Explorer, Windows locally (GitHub's check runs on push).
- V4.1 UI audit batch 2 (Mac, 6 December 2026): full offline suite **739 passed, 7 skipped** in 37 s (715 before; 24 new:
  `tests/test_details.py` 13, `tools/downloader/tests/test_results.py` 8, a Windows Explorer command test in `test_platform.py`,
  one Details test each in the Convert and BPM & Key UI tests). Each new group was checked by breaking the code on purpose
  (a missing file made as a folder again; failures left out of the run summary; jobs not keeping their lines; no Open Settings for
  sign-in problems; Details using the cut-off cell text): 5, 3, 6, 3 and 2 tests failed. **Not run:** a real Finder/Explorer
  window (the tests record the command), real screen readers, Windows locally (GitHub's check runs on push).
- V4.0 UI audit batch 1 (Mac, 6 December 2026): full offline suite **715 passed, 7 skipped** in 35 s (676 before; 39 new:
  `tests/test_access.py` 30, Player keyboard tests in `tools/player/tests/test_ui.py` 8, a Convert warning-colour test, name
  checks added to the export/album window tests). Each new group was checked by breaking the code on purpose (the key guard
  always saying no; the focus rings removed; warning text back to the dark tint and hints back to `faint`): 7, 7 and 6 tests
  failed. **Not run:** Windows (GitHub's check runs on push), real screen readers (VoiceOver, NVDA, Narrator), Windows
  125/150/200% scaling. The two historical Windows failures below were not reproduced (Mac only). Start-up re-measured
  (Mac, offscreen, 3 runs): window ready 0.16 s, first event-loop tick 0.18 s, no numpy, scipy or QtMultimedia loaded.
- V3.9 documentation audit (Mac, 6 December 2026): full offline suite **676 passed,
  7 skipped** in 35.23 s, using `.venv/bin/python -m pytest -q` outside the sandbox.
  The initial restricted run had one failure, `tests/test_platform.py::test_mac_app_is_built`
  (`iconutil` could not create the app icon); that test passed outside the sandbox, both
  alone and in the full suite. No application fix was needed. No real downloads or listening
  checks were run. Windows was not run locally; the push starts GitHub's Windows/macOS checks.
- Documentation checks: all six Markdown files checked for local links/anchors, balanced
  code fences and LF endings; project instruction files match; version references agree.
  The four tool CLIs and `app.shortcut` all returned `--help` successfully. Setup instructions
  were compared with the launcher code; a fresh install on either system was not attempted.
- Historical V3.85 Windows check: downloader parser tests **54 passed, 2 skipped**; full suite
  **674 passed, 7 skipped, 2 failed**. Both failures also reproduce with the unchanged V3.8
  downloader: `test_album_cover_in_another_image_format` and `test_spotify_export`.
  The installed ffmpeg reads temporary `.img` covers as GEM and fails conversion; unresolved,
  separate from browser sign-in. Neither test failed in this audit's Mac run; a fresh Windows
  run is needed to establish whether that ffmpeg-specific problem remains there.
- Run: `python -m pytest -q` (allow roughly a minute on the Mac; timing varies), `--online` for real downloads,
  or a subset: `python -m pytest -q tools/library/tests`. Or the app's Settings → Advanced.
- `pytest.ini`: `pythonpath = .`, `testpaths = tests tools`, `--import-mode=importlib`, no
  cache, `qt_api = pyside6`, markers `online` (skipped unless `--online`) and `gui`.
- `conftest.py`:
  - `QT_QPA_PLATFORM=offscreen`: windows are never shown; Qt tests simulate input without
    taking over the user's real mouse or keyboard.
  - **`isolated_settings` (autouse)**: every test gets its own settings file and output folder
    in `tmp_path`. Tests never touch the real settings or music.
  - `fixture_dir` (session; the `.ogg` falls back to ffmpeg's own `vorbis` encoder when `libvorbis` is missing, as on a Mac): tones in every format (mp3, m4a, flac, wav, ogg, opus, wma, aiff,
    aac) with tags, plus red.jpg / blue.png, generated with ffmpeg. `sources`: a private copy.
  - `samples`: copies of the owner's real samples from `../audio-tagger-codex/test-samples`
    (skipped if that folder doesn't exist).
  - `snapshot(folder)`: hashes, used to prove sources were not changed.
  - `guard`: `current_guard()` for the isolated output folder.
- Tests need ffmpeg/ffprobe **and yt-dlp** on PATH (the download tests fake yt-dlp's output, but
  `build_command` still looks the program up). GUI tests use `qtbot` (pytest-qt).
- **The EQ's tests** (`tools/player/tests/test_eq.py`, phase 4) are pure numbers (made-up sine waves and noise, no
  sound card), at 44.1 and 48 kHz, mono and stereo: flat in = flat out (bit for bit); every band at ±6/±12 dB moves a
  sine at its frequency by exactly that (±0.2 dB) and leaves one four octaves away alone; chunked = whole (also across
  a slider change); a slider change makes no click (the high-frequency burst stays 45 dB under the sound; the same
  change made at once is shown to click, so the measure works); every band at +12 keeps a full-scale sine under
  0 dBFS; the limiter bends without a corner and leaves normal sound alone; bands too high for the sample rate are
  off; presets are valid; one second of sound takes under 0.1 s. Each was checked by breaking `eq.py` on purpose
  (no filter memory, wrong gain formula, no smoothing, a too-small preamp, no limiter…): a test failed every time.
- **The live EQ's tests** (V3.65): `tests/test_output.py` runs the Feeder with the fake sound card and checks the sound that reaches
  it: EQ off is a byte-for-byte copy (and leaves a too-loud song alone), on changes it (a 440 Hz tone is cut ~10 dB), a slider move
  is heard within 150 ms and makes no jump, turning it off returns to an exact copy, seek/new song/new device rate get a fresh
  equalizer, it works on a 16-bit output, a missing scipy is a plain message. `tests/test_eq_ui.py` checks the panel (presets,
  Custom, Reset, on/off, mouse and keys, screen-reader names, dimming), the remembered and damaged settings, what reaches the sound
  engine, and the page's minimum height. Each engine test was checked by breaking `output.py` on purpose (no equalizing, no bypass,
  no equalizer at a start): a test failed every time.
- **Phase 6's tests** (V3.7): `tests/test_output.py` (fake sound card, see its `FakeBackend` options `allow`, `gone`, `sinks`,
  and `FakeSink.stuck`): a burst of output changes opens only the last default; an unplugged output with nothing else pauses
  and keeps the place, Play carries on (also on a new device, at its rate), still nothing stays paused; no default for a
  moment while ours is still there keeps playing; a new output that will not open pauses; seeking while held; a broken or
  stuck output is reopened at the same place, one that keeps failing pauses, one that recovers for a while gets its tries
  back; a slow decoder is a dropout, not a stuck output; mono, 16-bit mono, an odd preferred rate (and the order formats are
  tried in); 88.2 and 96 kHz files through real ffmpeg on a 44.1 kHz output have the right length **and pitch** (FFT peak);
  an empty song; seeking past the end; a song deleted while playing; **memory** over 4 minutes of sound with the EQ on
  (tracemalloc, less than 256 KB growth, an endless decoder and a sink that only counts); **ffmpeg and decoder threads end**
  when songs end or are skipped (real ffmpeg). `tests/test_stream.py`: the plain ffmpeg messages, a missing, empty and
  soundless file, a fast seek three hours in. `tests/test_ui.py`: unplugged output on the page, the output's name while
  connecting, Next pressed twice, stale end/error events, a three-hour mix's length, the engine's notes reaching the app's
  log. The memory, stall, held-output, mono/rate, empty-song and slow-decoder tests were each checked by breaking `output.py`
  on purpose: a test failed every time.
- **GitHub Actions** (`.github/workflows/tests.yml`): on pushes, pull requests or a manual run,
  `python -m pytest -q` on `windows-latest` and
  `macos-latest`, Python 3.14, ffmpeg + yt-dlp from Chocolatey / Homebrew, `QT_QPA_PLATFORM=offscreen`.
  It is the only place the Windows code paths are tested while the owner works on the Mac.
- A test that presses `Ctrl+…` must release Ctrl afterwards (`qtbot.keyRelease(window, Key_Control)`),
  or Qt keeps Ctrl "held" and later tests that select table rows toggle instead (see `test_polish.press`).
- **A modal dialog in a test hangs forever** (nobody can click it offscreen). If a test
  hangs, look for `QMessageBox`/`confirm` being reached (e.g. in `closeEvent`).

---

## 13. Versions, changelog and git

- Version in `core/__init__.py` (`__version__`), shown in the window title.
- **Number rules** (also at the top of `CHANGELOG.md`): **+0.05** tiny fix, **+0.1** a
  noticeable change or feature in one part, **+1** big change to major parts.
- Every change gets a `CHANGELOG.md` entry, newest first, written for the owner (plain
  language, what they'll notice). Commit messages start with the version: `V2.7: …`.
- Every push runs the tests on Windows and macOS on GitHub (see section 12).
- Branches: `main` (what the owner uses on Windows and Mac). Each change goes on its own new
  `codex/` branch, is committed and pushed to GitHub (`drglovedemo/audio-multitool`). Once
  GitHub's Windows and macOS tests pass on the branch, it is merged into `main` (`--no-ff`) and
  pushed without asking (the owner's standing instruction, 7 December 2026); never merge a red run. A branch can be deleted after its merge;
  use git/GitHub to check current branches rather than keeping a changing inventory here.
- Line endings: **LF** (`.gitattributes`). On Windows, Python's `write_text` writes CRLF:
  write bytes or fix line endings before committing.
- Don't commit audio, video, images, settings or shortcuts (`.gitignore`).

---

## 14. Recipes: how to add or change things

**Add a new tool**
1. Create `tools/<name>/` with `__init__.py`, `tool.py`
   (`TOOL = ToolSpec(id='<name>', title='…', order=40, widget='tools.<name>.ui:<Class>', description='…')`),
   `logic.py` (no Qt), `ui.py` (a `QWidget` taking `ctx: Context`; call `widgets.page(self)`),
   optionally `cli.py` + `__main__.py`, and `tests/`.
2. Add a sidebar glyph in `theme.ICONS['<name>']`.
3. Write files only through `ctx.guard()` (add a subfolder constant in `safety.py` if needed).
4. Run slow work with `ctx.jobs.submit(...)`; accept "Send to" with `accept_files`.
5. Add the tests folder to `selftest.SUITES` and update this file + README + CHANGELOG.

**Add a setting:** global → `settings.DEFAULTS` + a control in `SettingsPage`; tool-only →
the tool's `DEFAULTS` + `settings.current().section/update_section('<tool>')`.

**Add a tag field:** `tags.FIELDS` + the per-format key maps (`ID3_FRAMES`, `MP4_KEYS`,
`VORBIS_KEYS`, `ASF_KEYS`, maybe `RIFF_INFO`) + read/apply functions + library `COLUMNS` /
`EDITOR_ROWS` + tests in `tests/test_tags.py`.

**Change the colours:** the five colours in `theme.PALETTE = palette_from(...)`.

**Measure start-up:** time `QApplication` → `MainWindow()` → `show()` → first event-loop tick
(a throwaway script with `time.perf_counter()` marks and `QTimer.singleShot(0, app.quit)`), and
`python -X importtime -c "import app.window, tools.downloader.ui, …"`.

---

## 15. Windows and macOS: what differs

One codebase for both (done in V2.9). Differences are kept in `core/system.py` (`IS_MAC`,
`IS_WINDOWS`, `FILE_MANAGER`, `ALT_KEY`, `COOKIE_BROWSERS`, `DENO_INSTALL`, `app_data_dir`, `add_program_dirs`,
`set_mac_app_name`, `LSREGISTER`) or guarded by `os.name`.

| Spot | Windows | macOS |
|---|---|---|
| Start | `run.pyw` / `.lnk` (`app/shortcut.py`) | `Audio Multitool.app` made by `app/shortcut.py` (needs `iconutil`) |
| `app/main.py` | AppUserModelID for the taskbar icon | `add_program_dirs()` + `set_mac_app_name()` |
| Opening audio files (V5.1, `app/fileassoc.py`) | ProgID + OpenWithProgids + Capabilities + RegisteredApplications under HKCU; Explorer starts one copy per file, which hand over through a named pipe | `CFBundleDocumentTypes` in the `.app` + `lsregister`; Finder sends open events (`QFileOpenEvent`) to the running app |
| `core/widgets.show_file` / `open_folder` | `explorer /select,` / `os.startfile` | `open -R <file>` / `open <folder>` |
| `core/proc` cancel | `taskkill /T /F` | own process group (`start_new_session`) + `os.killpg` |
| Finding programs | PATH | PATH plus `/opt/homebrew/bin`, `/usr/local/bin`, `~/.local/bin`, the running Python's `bin` (added to `os.environ['PATH']` at start, so yt-dlp finds deno too) |
| `core/settings.config_path` | `%APPDATA%` | `~/Library/Application Support` |
| `core/theme` | Segoe UI, pt sizes as written, icon font | system font, pt x 4/3, drawn icons (`core/icons.py`) |
| `downloader.logic.update_ytdlp` | `yt-dlp -U` | same, but if yt-dlp says it came from pip, runs `<its Python> -m pip install -U yt-dlp` (Python read from the script's first line); otherwise shows the command |
| Folder scans (`core/media.collect`, `library.logic.collect`) | | skip `._*` AppleDouble files |
| Settings → program Browse filter | `*.exe` first | All files |
| Hint text | Alt, Explorer | Option, Finder |
| Shortcuts (`Ctrl+…` in code) | Ctrl+1…6, Ctrl+O, Ctrl+S, Ctrl+I (Details), Ctrl+B (Player big view); Space, Left, Right, Enter in the Player; Enter and Esc in Activity | Qt maps Ctrl to Cmd: ⌘1…6, ⌘O, ⌘S, ⌘I, ⌘B (tooltips use the native spelling); the others are plain keys |
| Enter in a list (Player) | Qt emits `activated` | Qt starts *renaming* instead: the Player uses its own Enter shortcut on the list |
| https downloads (`system.ssl_context`, used by artwork `fetch`) | Python's own certificates | if Python has none (python.org Python before "Install Certificates"), macOS's `/etc/ssl/cert.pem`; checking stays on |
| Missing-deno hint (`system.DENO_INSTALL`) | `winget install DenoLand.Deno` | `brew install deno` |
| GitHub tests (`.github/workflows/tests.yml`) | `windows-latest`, `choco install ffmpeg yt-dlp` | `macos-latest`, `brew install ffmpeg yt-dlp` |
| Settings → Use sign-in from browser (`system.COOKIE_BROWSERS`) | Chrome, Firefox, Edge, Brave | the same + Safari (needs Full Disk Access for the program running the app) |
| `core/errors.file_problem` | `winerror` codes checked first | `errno` only (`getattr(error, 'winerror', None)` is `None`) |
| `core/safety.safe_filename`, `LONG_PREFIX` | Windows rules, `\\?\` handling | unchanged (stricter rules keep files portable; prefix code only runs on Windows) |
| Tests | Windows-only tests for the long-path form | `test_mac_app_is_built` (Mac only); cancel test is skipped on Windows |
| Player sound output (`tools/player/output.py`, `QtBackend`) | Qt Multimedia over WASAPI. Owner's outputs: DT 900 PRO X headphones and a Behringer UMC202HD interface (phase 0 moved between them by ear). Whether unplugging headphones is an output change depends on the socket: a jack with plug detection can switch outputs, an audio interface's headphone socket does not (the interface stays the output). Expected, not yet checked: Explorer may refuse to delete a song while ffmpeg has it open | Qt Multimedia over CoreAudio. AirPods 48 kHz, built-in speakers 44.1 kHz, both float stereo; output names are in the system's language ("Altavoces del MacBook Pro"). A file deleted while it plays keeps playing to its end (the open file stays readable); the next Play or seek of it says it could not be found |

**Mac setup:** `brew install python ffmpeg yt-dlp deno`, `python3 -m venv .venv`,
`.venv/bin/python -m pip install -r requirements.txt`, `.venv/bin/python -m app.shortcut --desktop`,
then Settings → Advanced → Run tests (steps are in README.md).

**Mac notes**
- Homebrew's ffmpeg has **no `libvorbis`**. Convert hides the Ogg Vorbis preset when the encoder
  is missing (`Engine.presets` filters by what ffmpeg has). `conftest.py` makes the test `.ogg`
  with ffmpeg's own `vorbis` encoder (`-strict -2`) in that case.
- The Dock/menu bar name is fixed in memory (`set_mac_app_name` edits the main bundle's
  `CFBundleName` through the Objective-C runtime with ctypes). It runs inside Python's own
  `Python.app`, so macOS knows it by Python's bundle id; the name and icon are the only things changed.
- The `.app` is not signed or notarized; it is made on the machine it runs on, so macOS opens it.
  The Python path inside it is fixed when it is made.
- Opening files from Finder (Open with, or dropped on the app icon) works since V5.1 (`app/single.py`). Not done: a
  packaged, standalone Mac app.

---

## 16. Gotchas and lessons learned

- **Never show a widget before it has a parent** (`setVisible(True)` on a widget not yet in a layout): Qt makes it a
  window of its own for a moment. The Settings page did this with its "Open audio files" group (~30 ms of every start on a
  Mac) and, on Windows, its Remove button (V6.1). Call `setVisible` after `addWidget`. `tests/test_app.py` fails if any
  widget is shown as its own window while `MainWindow` is built. Hiding (`setVisible(False)`) is safe at any time.

- **yt-dlp is slow to start** (~1 s warm, several s cold). Never call it at start-up or on the
  GUI thread. It was the main cause of the old 4–5 s start-up.
- **Making start-up faster exposed a race:** the Convert tab's encoder check used to always
  finish before the window could close (the old Settings page blocked for ~1 s). With a fast
  start, closing immediately asked "1 job still running?", which hung the tests.
  Fixed with `ask_before_close=False` and the deleted-row guard in `ActivityPanel`.
- **Windows sometimes returns `\\?\C:\…` paths** from `resolve()` for busy folders: always use
  `safety.resolve`.
- **SoundCloud sets list tracks without titles**: `title_from_link` derives a temporary title;
  the real one appears once the track downloads.
- **Links download in parallel**, so rows and results arrive in any order: a test must find a row by its link or file,
  never by "the last row" (a batch 3 test did, and failed now and then).
- **yt-dlp "already downloaded"/archive messages** must be recognized (`_ARCHIVE_SKIP`,
  `_EXISTS`), or rows look like "100%, 0 downloaded" with no explanation.
- **MP3 fingerprints** hash the bytes between ID3v2 and ID3v1 rather than ffprobe packets,
  because a cut-off last frame can overlap the ID3v1 tag.
- **Spotify doesn't show an Explicit badge for local files**, even though the tag is written
  (the export report says so).
- **pythonw has no console**: anything that needs output (pytest from Run tests) uses
  `python.exe`.
- **BPM: half/double tempo is the classic mistake.** Hi-hats on every 8th note make a 90 BPM
  song look like 180. The fixes that worked: give low/middle/high sounds an equal say in the
  onset curve, combine autocorrelation (biased slow) with the Fourier tempogram (biased fast),
  a prior around 120 BPM, and say "Could also be …" plus the BPM range setting for the rest.
  A ±1-frame tolerance on the autocorrelation made the coarse guess land several BPM off;
  the whole-song `_pulse` FFT is what gives 0.01 BPM precision. Made-up test grooves with
  white-noise hi-hats as loud as the kick are unrealistic (even people hear double time).
- **numpy is imported only inside the analysis job** (`logic._dsp`), never at start-up
  (start-up rule) and so the rest of the app works without it.
- **Packaging as an .exe was considered and declined** (owner only uses it themselves). If
  ever needed: PyInstaller **one-folder** (one-file would unpack on every start and undo the
  start-up speed); Run tests won't work in a packaged build.
- **Qt text sizes differ between Windows and Mac** (1 pt = 1/96 inch vs 1/72): the same style sheet
  looks about 25% smaller on a Mac. See `theme.scale_points`.
- **A damaged file decodes short in every program.** A cut-off FLAC decodes to ~6 s in both the
  source and the converted file, so comparing decoded lengths (as Export does) finds nothing. Only
  the length the file's header states shows the damage, hence `media.stated_length`. Raw ADTS AAC
  and MP3s without a length header only have a bitrate *estimate* (ffprobe warns "Estimating
  duration from bitrate"), which was 1.4 s off for a test file, so those are not compared.
- **Disk-full and permission errors are OSErrors, not MultitoolErrors.** Before V3.1 one full disk
  made `run_all` re-raise as a "bug", so the whole batch stopped and finished results never reached
  the window. `errors.file_problem` now turns the expected ones into plain messages.
- **Offscreen screenshots on a Mac show text a third too big.** Qt's offscreen platform uses 96 dpi,
  but the Mac style sheet is scaled by 4/3 for the Mac's 72 dpi. To judge layout from an offscreen
  `grab()`, rebuild the style sheet with `theme.scale_points(theme.build_qss(theme.PALETTE), 1.0)`:
  that matches both a real Mac and Windows at 100 %. (An audit made from inflated pictures can report
  clipping that a real window at 1440×900 doesn't have; it appears only when the window is narrower.)
- **Page widths (V3.3, real size):** Download needed ~1150 px for its control row, Convert ~975,
  Library ~970, Settings ~1000 px of *height* (hence its scroll area). A 960×600 window leaves about 694 × 504 px for a
  page. V4.7: Download's controls are two rows, button rows that can grow use `core.flow.FlowRow` (they wrap), Library
  and the Player scroll, and `tests/test_layout.py` checks that every button on every page is drawn whole at 960×600 (it
  measures with the style sheet at real scale). V4.8: GitHub's Windows check found that Windows text is wider: Convert's and BPM &
  Key's button rows kept the window from shrinking below ~1000 px there. Their rows wrap now, and a test repeats the check with
  the text 30% wider (`scale_points(..., 1.3)`), which the batch 8 pages fail.
- **A `QStackedWidget` is as tall as its tallest page**, so the Activity splitter can only take what every page can spare.
- **python.org Python on a Mac has no trusted certificates** until its "Install Certificates" step is
  run, so `urllib` https requests fail with CERTIFICATE_VERIFY_FAILED (artwork broke, Windows fine).
  `system.ssl_context()` falls back to macOS's own `/etc/ssl/cert.pem`. Never turn verification off.
- **PySide6 6.12 audio quirks:** `QAudioSink.stateChanged` cannot be connected (poll `state()` instead),
  and `sink.error()` is not the same enum type as `QAudio.Error`, so `sink.error() != QAudio.Error.NoError`
  is always True: compare `sink.error().name`. Both found while building the Player (phases 0 and 1).
- **Sound outputs fail quietly (Player, V3.7).** Qt keeps "playing" to an output that went away, with no error (phase 0), so
  the app follows the system's default itself, checks `has_output` when there is no default, and treats sound sitting in the
  output for 1.5 s as a stuck output. Only count that time while sound is actually waiting: the first version also counted the
  time the decoder had nothing to give, so the first refill after a slow moment looked "stuck" and reopened the output (a test
  caught it).
- **Events from the sound thread can be about the previous song.** They arrive through queued signals, so an "ended" or an
  error sent just before Next was pressed reaches the page after it. Check that the event is about the current song before
  acting on it (`PlayerTab._song_ended`, `_error`).
- **A song with no sound "ends" at once.** Without a check, repeat-all through such files would loop forever, so a song that
  gives no sound from its start is an error (`output.EMPTY`) and goes through the page's "every song failed" stop.
- **Importing scipy freezes whatever thread does it** (~0.3 s warm, seconds the first time after an install). The Player's
  equalizer is therefore imported on a plain thread when the sound output is created, never on the GUI thread and never
  mid-song; and the page reads the bands and presets from `eq_presets.py` (no scipy) so the window opens without it.
- **A window shortcut on a plain key takes it from the focused control** (Qt asks the shortcut first): Space from a button, arrows from a slider or folder row. Use `widgets.add_shortcut` (it installs the guard) and teach `keeps_key` about new control types; send test keys to the focused widget, not the window (`QTest.keyClick(window, …)` skips the focus widget and hides this bug).
- **Qt gives the opening focus to the first button it finds** (it was Activity); with the focus ring that showed at start-up. The window now takes the focus itself.
- **A test that adds a job to a window must pass `ask_before_close=False`** (or finish the job), else closing the test window opens "cancel running jobs?" and the test hangs.
- **A list of "everything this page ever made" outlives the list on screen.** Download's `finished_files` and Convert's
  `outputs` survived Clear, so Send to Library sent files from runs no longer shown. Keep results on the rows themselves.
- **A cancelled Job hands `None` to `on_done`** even when its function returned (export_many does after Cancel): read
  `job.result` when the state is Cancelled.
- **A window opened with `open()` and no parent is deleted at once** (Python holds the only reference, and the function returns):
  nothing appears. `widgets.keep_until_closed` keeps it until it closes. `open()` rather than `exec()` also keeps tests from hanging.
- **Never "fix" a missing path by creating it.** `show_in_explorer` used to `mkdir` any path that was not a file so its button
  "always worked"; a deleted song then became an empty folder of the same name. Create only standard output folders, through the guard.
- **A `QLabel`'s accessible name replaces its text** for screen readers: only set one when it carries the whole message (the program check results do), never on a label whose text changes.
- **Apps opened from Finder don't get Homebrew's PATH**, and neither do the programs they start
  (yt-dlp needs deno): fix PATH in the app itself (`system.add_program_dirs`).
- **A path with spaces can't be a script's `#!` line**, so `_pip_python` only follows shebangs it can
  split on spaces; otherwise the update message gives the terminal command.
- **A failed Job emits `finished(None)` as well as `failed(message)`** (V5.1): an `on_done` that does not check for `None`
  overwrites the error the `on_failed` just showed (Settings → Open audio files did, a test caught it).
- **Library & Tags shows a "Skipped files" message box** (`QMessageBox.information`, it waits) when it is handed something it
  cannot read; a test that sends it such a file must replace that box, or it hangs.
- **Explorer starts the app once per selected file** for a command-line verb (V5.1), all at the same moment: anything done at
  start-up before the window (the hand-over) must be quick and safe to run 100 times at once (`app/single.py`, a lock file).
- **A scroll area sizes its page by the *preferred* height once anything on the page wraps** (V5.0, found by GitHub's Windows run):
  `QScrollArea` with `widgetResizable` asks the page's `heightForWidth`, which a box layout answers with its parts' preferred
  heights, so a list that could shrink to its minimum made the page scroll instead. The Player's page (`ui._Content`) answers
  with `totalMinimumHeightForWidth`. Other pages that get a wrapping row inside a scroll area may need the same.
- **Copies of the app that Explorer starts together do not arrive together** on a slow or busy computer (V5.3–5.4, GitHub's Windows
  machine): never assume one batch per selection. Later parts must join the queue, not interrupt (`Incoming` `more`).
