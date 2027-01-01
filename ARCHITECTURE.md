# Audio Multitool: Architecture

How the app is organized, so anyone can pick up the work without re-reading all the code.
**Keep it current and short (about 300 lines):** update it in the same commit as any change it describes; put long
material (details, research, test history, lessons) in `docs/` and link it. The map of `docs/` is in section 17.

It has no "last updated" line, because such a line goes stale: the newest version stands at the top of `CHANGELOG.md`, and a
"(v.8.42.0)" behind a fact says since when it is so.

## Start here (short version)

- **What:** a PySide6 desktop app with five tools (Download, Library & Tags, Convert, BPM & Key, Player) and Settings.
  One codebase for Windows and macOS.
- **Layout:** `app/` is the window shell; `core/` is shared code; `tools/<name>/` is one tool each (`logic.py` does the
  work, `ui.py` is the screen, `cli.py` the command line, `tests/` its tests). Tools import only from `core`, never from
  each other; they talk through `core/bus.py`.
- **Ground rules (section 4):** source files are never changed (except by the user's explicit "to original" buttons,
  rule 1); every file the app writes goes through `OutputGuard`
  (`core/safety.py`) and never overwrites; slow work runs in background jobs; start-up stays fast.
- **Run and test:** use the project's `.venv` (`.\.venv\Scripts\python.exe` on Windows, `.venv/bin/python` on Mac),
  Python 3.15 (`.python-version`), packages from `requirements-lock.txt`. `python -m pytest -q`; `python packager/quality.py` looks
  for mistakes before a merge. Before a release all tests run on the maintainer's Windows PC and on a rented Mac (GetMac), started
  by hand. Nothing runs on GitHub's own machines, and nothing by itself (section 12, `docs/packaging.md` 5.1).
- **Making a change:** section 13. Details of any part: read the matching `docs/` file (section 17) only when needed.

## 1. What the app is

| Sidebar | Package | What it does |
|---|---|---|
| **Download** | `tools/downloader` | Downloads audio/video with **yt-dlp** (YouTube, SoundCloud, 1,000+ sites); *Download as album*, *SoundCloud artwork*. |
| **Library & Tags** | `tools/library` | Reads/edits tags with **mutagen**, sorts/renumbers, exports for **Apple Music** (AAC 256k) or **Spotify** (MP3 320k); *Save to original* (v.8.8.0) writes edits into the files themselves (ground rule 1). |
| **Convert** | `tools/converter` | Converts between audio formats with **ffmpeg** (presets or any encoder/container); *Convert next to originals* (v.8.8.0) writes into each source's folder (ground rule 1). |
| **BPM & Key** | `tools/analyzer` | Tempo, key and Camelot code, **fully offline** (ffmpeg decodes, **numpy** does the maths); **DJ sets**: songs in a good mixing order, changed by hand, played as one live mix (`live/`, v.8.44.0), saved as a numbered folder (v.8.27.0) or as one file with chapters (`mixfile.py`, v.9.1.0). |
| **Player** | `tools/player` | Plays songs (and videos' sound) from a queue, with a live **equalizer** (3-20 bands, presets, limiter). Only reads files. |
| **Settings** | `app/settings_page.py`, `app/settings_overview.py` | An overview with a search (v.8.29.0) over six sections: General (language, updates, shortcuts, setup, tours), Look (appearance, button layout, animations, status bar, skin), Player, Files (output folder, originals, created files, downloading), Windows/Mac ("Open with", right-click, tray, start), Advanced (programs, files at once, *Run tests*). |

It replaced four older separate tools, so some code says "ported from" or "like the old tagger". Many users are
not programmers: write UI text, changelog entries and explanations in plain language.

**Languages:** English and Spanish (Mexico). User-facing texts live in `texts.py` modules (English, the source and fallback)
with a `texts_es_mx.py` beside each; `core/language.py` puts the chosen one in before any widget is built. Log lines and
anything for development stay English. How-to and glossary: `docs/translation.md`.

**External programs:** `ffmpeg`/`ffprobe`, `yt-dlp` (never run it on the GUI thread or during start-up) and `deno` (yt-dlp needs
it for YouTube). Found in this order (`core/proc.exe`): a path set in Settings, the app's own `programs` folder (section 10),
PATH. None is bundled: the **setup window** (`app/setup/`) installs a missing one from its publisher, and Settings reinstalls
or updates them (`docs/packaging.md` 3.1). **Python packages:** `requirements.txt` says what and why, `requirements-lock.txt`
pins the exact versions: PySide6, mutagen, numpy (imported lazily), scipy (the equalizer and the DJ sets' player); tests: pytest, pytest-qt.
**One Python version** on Windows and the Mac: `.python-version` (3.15). Each computer has its own project `.venv`.
**Systems:** Windows 10 (1809) or 11, 64-bit; macOS 14.4 or newer on Apple silicon. What was tried where: `docs/platforms.md`.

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
| Tests | `python -m pytest -q` (`--online` adds real downloads); all of them in parts: `python packager/run_tests.py`; or Settings → Advanced → Run tests |
| Checks before a merge | `python packager/quality.py` (`--online`: also known security holes of the packages) |
| Packaged app (no Python) | the release page; test copies: `packager/windows_build.py --anyway`, `gh workflow run Mac -f what=build` |
| Build or check it yourself | `python packager/build.py`; `python packager/check.py [program] --times 5` (start check + timing) |

`python` means the project's interpreter (`.venv/bin/python` or `.\.venv\Scripts\python.exe`), run from the project
root. Full setup steps are in `docs/from-source.md`. `run.pyw` only adds the project folder to `sys.path` and calls `app.main.main()`.

## 3. Folder layout

Every file with its purpose: [docs/layout.md](docs/layout.md). The short map:

```
audio-multitool/
├── run.pyw                  Starts the app (adds the project folder to sys.path, calls app.main.main())
├── app/                     The window: main.py, window.py, titlebar.py, dialogbar.py (the title bar of every window that opens), fullscreen.py (F11 as a movement), registry.py (finds tools), activity.py,
│   │                        settings_page.py, settings_overview.py (its overview and search), visualizer_settings.py, selftest.py (Run tests), single.py/handover.py (one running copy), focus.py (bring the window forward when songs are opened; setting `bring_forward_on_open`),
│   │                        tray.py, autostart.py, fileassoc.py ("Open with"), rightclick.py + rightclick_row.py (Explorer's right-click menu, its row in Settings), startmenu.py (Start menu shortcut), launch.py, startcheck.py, shortcut.py, texts*.py,
│   │                        parts.py (shared look parts), layout_rows.py (Settings → Look → Button layout), layoutcards.py (its pictures), placement.py (window size and last page),
│   │                        keys_window.py (F1), sidemenu.py (only icons), underpages.py (DJ sets under BPM & Key), headingmenu.py (menu behind the set's name), lostsongs.py (interrupted swaps), startfail.py (says why a start failed)
│   ├── setup/               Language, skin and options steps + installs missing programs (no Qt in sources.py, install.py)
│   ├── moving/              The packaged app moves itself to Programs / Applications (v.8.42.0): `docs/packaging.md` 3.3
│   ├── openwith/            Opening every audio type with the app (v.8.42.0): what opens them now, the window beside Windows' page
│   ├── tour/                Guided tours: dimming, card, steps about the window (v.8.41.0). Can be deleted: the app then offers none
│   └── update/              Self-update of the packaged app (releases.py, prepare.py, swap.py, where.py: no Qt)
├── core/                    Shared by every tool; tools import only from here: settings, smallfile (the app's own small files, always whole), safety (OutputGuard), soundbytes
│                            (what in a file is sound), tags, tagsave (saving tags with every check), tagcopy (tags across
│                            file types), tidynames, media, encode, proc, winjob, programs, jobs, applog, bus, sound/ (the sound engine: decoding, output, equalizer, limiter; Player and DJ sets), sendto,
│                            blocked (a click on a window behind a question), net (web addresses: IPv6/IPv4 race, Cancel), rowdrag (dragging list rows), intake (adding files), links, playlist, toolkit, columns, stepper (number boxes), theme/style/widgets/motion, fonts,
│                            skins/ (one file per skin) + skinpicker, picturecard, buttonlayout (where a page's buttons stand), tour (what a tour's step is), icons/lucide (Lucide icons), language, texts*
├── tools/                   One folder per tool: downloader, library, converter, analyzer, player. Each has
│                            tool.py (TOOL = ToolSpec), logic.py (no Qt), ui.py, cli.py + __main__.py (not the Player),
│                            texts*.py, tour.py (its steps of the guided tours), tests/, and a file per larger part (list: docs/layout.md)
├── tests/                   Tests for app/ and core/ (window, jobs, safety, tags, setup, update, language, layout...)
├── packager/                The packaged app: recipe.py, audio_multitool.spec, build.py, check.py, windows_build.py, mac_build.py, release.py;
│                            run_tests.py (all tests), quality.py (checks of the code; its rules: ruff.toml, pyrightconfig.json)
├── assets/fonts/, icons/,   The app's own fonts (OFL, licences beside them; the skins' in fonts/skins), the drop-down arrow
│          skins/           images and the skins' textures; packaged
├── design/                  Style tile, hidden screenshots (shots_qt.py, scenes.py + scenes_<area>.py), preview.py (README's
│                            pictures → docs/screenshots/), font/icon generators (not the app)
├── perf/                    Speed-measuring tools (not the app, not run by tests)
├── docs/                    Long material, read only when relevant (map in section 17)
├── .github/                 workflows/mac.yml: Mac tests and app on GetMac, only by hand (mac-icon.yml: the Mac's icon); forms for issues and pull requests
├── README.md, CHANGELOG.md, ARCHITECTURE.md, DESIGN.md, CONTRIBUTING.md, SECURITY.md, CLAUDE.md, AGENTS.md, LICENSE (GPL-3.0), THIRD-PARTY-NOTICES.md
├── requirements.txt, requirements-lock.txt, .python-version, ruff.toml, pyrightconfig.json, pytest.ini, conftest.py, .gitignore, .gitattributes
└── Generated locally, not in git: .venv/, Audio Multitool.lnk/.app, assets/*.ico, build/, dist/
```

**The split inside every tool:** `logic.py` does the work with **no Qt**, so it can be tested and used from `cli.py`;
`ui.py` builds the page and runs the work in background jobs. Keep that separation.

## 4. The ground rules

Deliberate design decisions. Don't break them.

1. **Source files are never changed.** Loaded files are only read; edits go to a copy in the output folder.
   **One exception, asked for file by file (v.8.8.0):** Library's "Save to original" (after a question, until
   "Don't ask again"; v.8.22.0: also its main button, if chosen in Settings → Files, off as standard) goes through
   `OutputGuard.copy_original_in` + `replace_original` only: refused if the file changed since it was loaded or is
   read-only; backup copy first; the new version is staged beside the original and checked; the original goes to the
   Recycle Bin / Trash, then the new version takes its place; any failure, also a crash at any step, puts the old version
   back or is finished at the next start. BPM & Key's "Save to original" uses the same path (`core/tagsave.py`).
   Convert's "next to originals" uses `publish_beside` (rule 3 still holds), and for a file already in the target
   format `stamp_original` + `replace_original`, only when nothing would be lost (`ENCODE_NOT_REPLACED`). Both are logged in `.multitool-changes.jsonl`.
2. **Every media, artwork and report write goes through `core.safety.OutputGuard`**, inside the output folder
   (`OutputGuard.check` raises `UnsafePath`). Settings, history, launchers and installed programs use their own
   locations (section 10); its small files there are written by `core/smallfile.py`, in one step, so each is always whole.
   yt-dlp writes only into a temp folder of the guard (`-P`); `tools/downloader/publish.py` publishes the songs.
3. **Nothing is overwritten.** A taken name becomes `name (1).ext` (`finalize`). Only a file the app itself created (in
   the manifest, SHA-256 unchanged) may be replaced (`replace_own`) or renamed (`rename_own`); it is checked again right
   before the swap, and two running copies of the app take turns. yt-dlp's results go through `finalize` too.
4. **Every published file is recorded** in `<output>/.multitool-manifest.json` (SHA-256, source, kind); Settings → Files → "Files
   created by the app" shows it. When the list is busy or the drive is full, the entry waits in a small file beside it and joins the list later.
5. **Build in a temp folder, then publish** (`guard.workspace(...)`, hidden `.multitool-xxxx`, deleted afterwards;
   leftovers swept after start-up).
6. **Verify after writing.** Tags read back as asked, every other tag still there, cover right, **audio fingerprint
   unchanged** (only bytes proven to be a tag are left out of it: `core/soundbytes.py`); exports check length; a DJ set as one
   file is looked at when FFmpeg is done: it opens, has the full length, every song and its chapters (`mixfile._wrong`). If a check fails, or the app
   cannot be sure, nothing is saved and the user is told why.
7. **Tools never import each other** (they use `core.bus.Bus`). A tool that fails to load shows an error page; the
   others keep working.
8. **Errors the user reads are `MultitoolError`**, written in plain language. Expected file problems (disk full, access
   denied, in use…) become `FileProblem`; anything else is a bug: logged with a traceback, the app keeps running.
9. **Slow work never runs on the GUI thread** (section 9).
10. **Parallel, but the same result as one-at-a-time** (`parallel.run_all`: order kept, same naming, one failure
    doesn't stop the rest, every check still runs).
11. **Start-up must stay fast.** Nothing slow before the window appears; things made lazy for speed stay lazy
    (list in `docs/app-and-core.md`, section 5). No application-wide Python event filter (`app.installEventFilter`):
    it puts every event of every widget through Python (v.8.6.1 removed two; ~0.15 s each on Windows). Watch only
    the window or widget concerned, and build a page with its final `parent`.

## 5. Main flows

- **Explorer's right-click menu (v.8.7.0, a line per page v.8.42.0; Windows):** a tool says in `ToolSpec.explorer` which lines it has and on which files;
  `rightclick` writes them per user (`SystemFileAssociations`, `Directory`), each on its own or in one submenu. They run `run.pyw --queue "%1"` or
  `--to=<page> "%1"` ("Play" on a file is the same as opening it); the copy hands the item over, `single.Incoming` gathers a selection (`queued`,
  `sent`), and `MainWindow.queue_paths` / `send_paths` give it to the page.
- **Start:** `run.pyw` → `app.main.main()`: hand files to a running copy before Qt loads (`handover`; the packaged
  Windows program does that even earlier, `packager/hooks/first_hand_over.py`, v.8.13.4), else create
  `QApplication`, claim the single copy (`single`), choose the language, build `MainWindow` (tools found by `registry`), show
  it. Only the page shown first is built before `show()`; the others are built one per event-loop turn right after, or at once
  when clicked or sent files (`tool_widget`); tests build every page at once (`build_all()`). After the window is up: check
  programs (one whose file changed is also tried, 3 s later), the setup window if needed, sweep temp folders, warm up the Player's sound thread, the quiet update
  check (as often as Settings says; what it finds is made ready in the background). ~0.36 s on the Mac, ~0.7 s on Windows. Step by step and timings: `docs/app-and-core.md` 5.
- **A tool's work:** the page collects files → `ctx.jobs.submit(...)` runs `logic` in the background → writes through
  `ctx.guard()` → rows update through Qt signals → Activity shows progress and the log.
- **Between tools:** "Send to" / "Play" / "Edit tags" go through `core.bus.Bus`.
- **Self-update (V7.45, packaged app only):** Settings → General → Updates → Check → Update (download, SHA-256 check, test start of
  the new copy) → "Restart to finish?" → a helper script swaps the folders and puts the old copy back if it fails: `docs/packaging.md` 3.2.
  One made ready earlier is only used when `update-ready.json` beside the settings says that this account's app made it.
- **DJ sets:** each song is listened to once (`live/chain.py` `Ears`: how it is built, where there is a voice; kept in `dj-songs.json` with the file's size
  and time). `Planner` tries the good places and presets of two songs (`choose.py`); the player, the card, Listen, "Order again" and the export all ask it.
  An answer belongs to those two recordings: when a file is replaced, it is heard and worked out again. `docs/tools.md` 8.4.
- **Sidebar playback, status bar setting, main window frame, language switch, mini player:** the Player's sidebar panel and
  floating mini player share `tools/player/compact.py`; `status_bar` off turns messages into 4 s pop-ups; the page extends into
  the title area (`app/titlebar.py`); a language change needs **Restart now** (not on the first start: asked before the window is built). Full text: `docs/app-and-core.md` 5.1.
- **Guided tours (v.8.41.0):** a button → `ctx.tours.start(key)` (`app/tour/tours.py`) → the steps from `app/tour/general.py` and each tool's
  `tour.py` (`core/tour.py`: `Step`, `Spot`, `Tour`) → `guide.py` opens the page, dims the rest and puts the card beside the control; at
  the end the page, Activity and the keyboard are put back. The tour of DJ sets shows a second BPM & Key page with invented songs that can
  save nothing (`tools/analyzer/tour_example.py`). In a new language the app restarts with `--tour=<key>`. `docs/app-and-core.md` 6.
- **Playback:** the Player decodes with ffmpeg on a decoder thread per song and plays on its own long-lived sound thread
  (not a Job); the EQ runs in that path (flat EQ: the samples pass untouched). The next song is decoded ahead and joined without
  a gap. The sound thread ticks only while something plays; the output is closed 1 s after the last song. It plays on the
  system default output or the one chosen (a missing one falls back until it returns). `tools/player/remember.py` keeps the
  list for the next start. The list can be dragged into order, says what is next and follows the playing song (`dragging.py`,
  `listhead.py`, `follow.py`), its size grip is `rowsize.py`, the bars beside the cover are `visualizer.py`; File info is `fileinfo.py`. Details: `docs/tools.md` 8.5.
- **Closing:** `MainWindow.quit_app`/`close_again`: pages may refuse (unsaved edits: save, forget, stay), a song being swapped
  is waited for; ffmpeg and yt-dlp end with the app, also after a crash (`core/winjob.py`, Windows).

## 9. Threads and background jobs

- **The GUI thread** builds and updates widgets. Never block it (no subprocess, ffprobe or big file reads).
- **A `Job`** (`core/jobs.py`) runs `fn(job)` on a thread: `job.report(progress, message)`, `job.log(text)`,
  `job.token` (pass as `cancel=`, call `job.token.check()` between steps). Return a result, or raise `MultitoolError` →
  Failed with that message, `Cancelled` → Cancelled; an expected OSError → Failed with the `FileProblem` text.
- `JobManager.submit(title, tool, fn, on_done=, on_failed=, start=True, ask_before_close=True)`; use `start=False` and
  `job.start()` if a fast job might finish before signals are connected.
- **Python's collector of unused objects runs on the GUI thread only** (`core/tidying.py`, v.9.2.0): on a job's thread it could delete a Qt object in use, and the
  app ended without a word. Never call `gc.enable()` or `gc.collect()` on another thread.
- Signals emitted from a worker reach widgets on the GUI thread. Catch `RuntimeError` when a thread may outlive a widget.
- Batches inside a job use `parallel.run_all` with `file_workers()` / `download_workers()`.
- Frequent progress (yt-dlp prints a line per step) is calmed before it reaches widgets: the Download page shows a
  downloading song's newest report at most 10 times a second, results at once (`docs/tools.md` 8.1). Long lists paint
  their progress bars with a delegate instead of a widget per row (Download, v.8.6.1; Convert's status bars likewise).

## 10. Data on disk

| What | Where |
|---|---|
| Settings | `%APPDATA%\Audio Multitool\settings.json` (Windows), `~/Library/Application Support/Audio Multitool/settings.json` (Mac). `cookies_browser` holds only a browser name, never sign-in data; `language`: `en`, `es-MX`, or `null` until chosen (v.8.4.0); `skin`: a key of `core/skins` (v.8.9.0) |
| (settings problems) | A damaged `settings.json` is moved to `settings.broken-<date>.json` beside it and the standard settings are used; the window says so once (`Settings.problem`, `MainWindow.report_settings_problem`). A file that cannot be read right now is left alone and not written over during that run |
| Download history | `download-archive.txt`, `video-archive.txt` next to settings.json |
| Beside settings.json | `startup-times.log`; `update-ready.json` (which prepared update is this app's own); `activity.log` (+ `.old`), `crash.log`, `start-error.log`; `unfinished-downloads.json` (links and choices not finished); `library-unsaved.json` (edits not saved, for after a crash); `player-list.json` (+ `-earlier`); `bpm-key-results.json`, `bpm-key-chosen.json` (BPM and key put right by hand), `app-move.json` (while the app moves); `dj-sets.json` (the DJ set and the saved ones), `dj-songs.json` (what was heard in the songs of DJ sets) |
| Installed programs | `programs\` next to settings.json (`core/programs.py`): ffmpeg, ffprobe, yt-dlp (Windows: a `yt-dlp` folder, v.8.6.2), deno installed by the setup window; `.setup-*` temporary folders while installing (leftovers over 24 h deleted by the next install). Tests use their own (it follows `AUDIO_MULTITOOL_CONFIG`) |
| Output folder | Default `~/Music/Audio Multitool`; subfolders `Downloads`, `Videos`, `Albums`, `Artwork`, `Tagged`, `Converted`, `Apple Export\<name>`, `Spotify Export\<name>`, `Reports`, `Playlists`, `DJ Sets\<name>` |
| Manifest | `<output>\.multitool-manifest.json` (a damaged one is kept as `.multitool-manifest.broken-<time>.json`) |
| Changes to the user's files | `<output>\.multitool-changes.jsonl` (one line per replaced original or file made beside one, v.8.8.0; `OutputGuard.changes()` reads it, skipping damaged lines); old versions that could not go to the Recycle Bin: `<output>\Originals backup` |
| Temp work folders | `<output>\<subfolder>\.multitool-*` (deleted after each job; leftovers over 24 h swept after start-up) |
| Packaged app | Wherever the user puts it (README: `%LOCALAPPDATA%\Programs\Audio Multitool`, `/Applications`); stores nothing there: same settings and files as the source version |
| More | Launchers and icon, packaged-app location, self-update files, Start with Windows (registry), "Open with", the one-copy lock: `docs/app-and-core.md` 10.1 |

The app has no secrets (no API keys or passwords); never commit anyone's own files, settings or shortcuts.

## 11. Look and feel (chosen direction)

- **"Hi-fi silver" (v.8.5.0):** light aluminium greys, ink-black main keys, ONE dark display look (status bar and the Player's
  sidebar panel). **Read `DESIGN.md` before any UI work**; the approved style tile is `design/style-tile.html`.
- **Skins (v.8.9.0):** eight looks in `core/skins`, one file each (palettes for light and dark, fonts, corners, extra style rules). A new copy
  begins with Monochrome (v.8.42.0); "Hi-fi silver" is what the others are made from. `theme.apply(mode, skin=key)` switches live. Fonts and corner sizes come from the skin: write
  `theme.RADIUS`, never import the value; words in list rows use `theme.LIST_TEXT` / `LIST_DIM`. How to add one:
  `docs/look-and-feel.md`; pictures of all: `docs/skins.md`. Tests: `tests/test_skins.py`.
- **Light and dark (v.8.6.0):** one live `PALETTE` dict (`core/theme.py`) that `theme.apply(mode)` refills in place (setting
  `appearance`: system, light, dark) and that restyles the open window. Rule: never copy a colour at import; read `PALETTE[...]`
  (or `theme.TEXT` etc.) when you build or paint; for anything a style sheet cannot reach (icons, a widget's own sheet) use
  `theme.bind(widget, build)`, which runs `build` now and on every switch. How a switch works, and why the sheet is taken
  off first: `docs/look-and-feel.md`. `design/shots_qt.py --skin mono --mode dark --lang es` takes the hidden pictures.
- **Lists:** column widths, header alignment and remembering them come from `core/columns.py`; never set them by hand.
- Every colour is in `PALETTE` (`core/theme.py`), and so are the Player's sizes and font names (v.8.5.1); one style sheet
  (`theme.QSS`); widgets styled by **role properties** (`label(..., 'dim')`, `button(..., role='ghost', icon='add_file')`).
  Fonts ship in `assets/fonts` (`core/fonts.py`); Lucide icons (`core/lucide.py`, `core/icons.py`).
- **Button layouts (v.8.16.0):** a list page never places its own buttons; it hands them to `core/buttonlayout.py`, which puts
  them where Settings → Look → Button layout says. The Player has its own, `tools/player/layouts.py` (v.8.17.0, one more: Bottom bar).
  Rules and how to add a page: `docs/app-and-core.md` 7.
- **Number boxes:** never a bare `QSpinBox`; use `core/stepper.py` `Stepper` (`tests/test_stepper.py`).
- **Every button (11 December 2026):** rounded corners, a 100 ms hover fade, pressed and disabled looks (no focus outline on anything, v.8.35.3);
  a new kind of button gets its hover steps in the same change (`tests/test_controls.py`). Text contrast 4.5:1 (`tests/test_access.py`).
- **Hidden screenshots:** `python design/shots_qt.py` (`design/scenes*.py`). Full notes: `docs/look-and-feel.md`; research: `docs/design.md`.

## 12. Tests

- `python -m pytest -q` (`packager/run_tests.py`: the same in parts beside each other, a few minutes); Settings → Advanced → Run tests runs the same
  suites with plain-language results (`app/selftest.py`).
- **Where:** before each release on the maintainer's Windows PC, and on GetMac (`.github/workflows/mac.yml`, started by hand). GitHub's own machines
  run nothing, and nothing starts by itself on a push or a pull request.
- **No window, no sound:** tests, builds and measuring scripts never open a window, a console window included: every program start has
  `CREATE_NO_WINDOW`, and what stands in for the app runs with `tests/windowless.py` `PYTHON`. `tests/test_windowless.py` checks every Python file.
- **Checks of the code:** `python packager/quality.py` before a merge: ruff (`ruff.toml`: mistakes and security, not taste), pyright
  (`pyrightconfig.json`: names that do not exist), private data and secrets. What could not be checked never counts as fine.
- A hanging test usually means a modal dialog opened in the hidden window. On Windows, delete test files with `remove_when_free`, not a bare `unlink()`.
- Not covered by automatic tests: real sound output by ear, real downloads through the page (online tests only with
  `--online`), the look of the app (checked by eye), a real double-click start of the packaged app (each build
  is only started off-screen; `docs/packaging.md` section 7). A short list for a person: `docs/release-checks.md`. How the tests work: `docs/tests.md`.

## 13. Versions, changelog and git

- Version in `core/__init__.py` (`__version__`), **semver since 8.0.0** (PATCH fix, MINOR feature, MAJOR breaking),
  shown as `v.8.0.0` in the window title (`core.shown_version`). 7.75 and earlier counted in hundredths; the updater
  (`releases.version_key`) reads both. **Only code changes bump the version**; doc-only changes keep it.
- Each version gets a `CHANGELOG.md` entry, newest first, in plain language (what a user will notice).
- Commit messages start with the version (`v.8.0.1: …`). Each change goes on its own new branch, pushed to GitHub
  (`drglovedemo/audio-multitool`). Once the affected tests and `packager/quality.py` pass locally, merge into
  `main` (`--no-ff`) and push. A release needs all tests on Windows and on the Mac (`docs/packaging.md` section 5.1).
- **The repository is public: never commit secrets or personal data** (no
  email, user names or home paths in files or commit messages; commits use the GitHub no-reply address). Licence:
  **GPL-3.0-or-later** (`LICENSE`, `THIRD-PARTY-NOTICES.md`, both shipped inside the packaged app; mutagen requires it). **A
  library added to `requirements.txt` must also go into `recipe.LICENCE_LIBRARIES`** (a test enforces it).
- **Releases** are made by hand: `packager/release.py` publishes `V<version>` from `main`'s newest
  green Mac run with the same files; the Windows app is built on the PC. Changes merged between releases share one upcoming version and one
  CHANGELOG entry: `docs/packaging.md` section 5.1.
- Line endings **LF** (`.gitattributes`); Python's `write_text` on Windows writes CRLF, so write bytes.
- **Package versions** and reports of security holes: `docs/packaging.md` section 1. `requirements-lock.txt` (and `packager/requirements-build.txt`)
  change together with requirements.txt; tests and builds must pass on both systems.

## 14. Recipes

How to add a tool, user-facing text, a setting or a tag field, change the colours or measure speed: [docs/recipes.md](docs/recipes.md).
Short version: new text always goes in the area's `texts.py` and `texts_es_mx.py`; files are written only through `ctx.guard()`.

## 15. Windows and macOS

One codebase. Differences live in `core/system.py` or behind `os.name`: start-up (AppUserModelID vs Mac app name and
Homebrew PATH), "Open with" (registry vs document types), cancel (`taskkill /T` vs process groups), settings folder,
fonts and icons, key names (Ctrl vs ⌘), sign-in browsers (+ Safari on Mac), the packaged app (folder + .exe vs .app),
setup downloads (`app/setup/sources.py`; Mac: Apple silicon only, ffmpeg signature checked), the update helper
(PowerShell vs `/bin/sh`; Mac zip unpacked with `ditto`). Homebrew's ffmpeg has no `libvorbis`
(the Ogg Vorbis preset hides itself). Supported systems, full table and Mac notes: `docs/platforms.md`. Don't break Windows when changing it.

## 16. Lessons learned

Qt and Windows/Mac traps hit before (widgets shown before they have a parent, Explorer starting copies that arrive at
different times, …): `docs/lessons.md`. Search it before changing start-up, the window, or file opening.

## 17. Map of `docs/` (read only when relevant)

| File | What's in it (old section numbers kept) |
|---|---|
| [docs/guide.md](docs/guide.md), [docs/from-source.md](docs/from-source.md) | For users: every tool, shortcuts, problems; setup from source, command line, tests |
| [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) | Reporting a problem or an idea, changing the code; reporting a security hole, what the app protects |
| [docs/app-and-core.md](docs/app-and-core.md) | 5 start-up step by step and timings, 6 every `app/` file, 7 every `core/` file |
| [docs/tools.md](docs/tools.md) | 8 each tool in detail (8.1 Download … 8.5 Player and EQ) |
| [docs/recipes.md](docs/recipes.md) | 14 recipes: add a tool, text, setting, tag field; change colours |
| [docs/layout.md](docs/layout.md) | 3 every file and folder with its purpose |
| [docs/look-and-feel.md](docs/look-and-feel.md) | 11 full look-and-feel notes: colours, buttons, icon, motion, main window frame, how skins work, adding one |
| [docs/skins.md](docs/skins.md) | For users: pictures of every page in all eight skins |
| [docs/design.md](docs/design.md) | 11 theme, style roles, design research, Player/EQ direction, motion |
| [docs/tests.md](docs/tests.md) | 12 how the tests work: fixtures, what each group covers, traps |
| [docs/release-checks.md](docs/release-checks.md) | What a person tries by hand before a release, 10 to 15 minutes |
| [docs/platforms.md](docs/platforms.md) | 15 supported systems and what was tried on them, full Windows/macOS table, Mac notes |
| [docs/lessons.md](docs/lessons.md) | 16 gotchas and lessons learned |
| [docs/translation.md](docs/translation.md) | English/Spanish (Mexico): approach, how the language is chosen, what is translated, how-to for one more tool, glossary |
| [docs/packaging.md](docs/packaging.md) | Packaged app (PyInstaller): choice, what differs inside it, the lock and its upkeep, security holes (1), first-time setup and program sources (3.1), self-update (3.2), releases (5.1), Mac signing |
