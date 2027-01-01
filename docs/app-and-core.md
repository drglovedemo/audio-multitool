# Start-up, window shell and shared code (sections 5-7)

> Moved out of ARCHITECTURE.md on 10 December 2026 to keep that file short. Section numbers are the old ones;
> the map of which file holds which section is at the end of ARCHITECTURE.md.

## 5. How the app starts

`run.pyw` → `app.startfail.run(app.main.main)`: a start that fails (a missing package, a damaged copy) writes
`start-error.log` next to settings.json and shows the system's own message box with the likely fix (v.8.10.0,
`app/startfail.py`, Python's own modules only; no box in the start-up check or off-screen). `app.main.main()`:

0. **V5.95:** `handover.send(files)` (files = existing paths on the command line), before anything
   else and **before Qt is imported**: Python's own Unix socket (Mac) or named pipe (Windows, `_winapi`) carrying the same
   JSON line as `single.send`. If the running copy took it, this copy returns 0 (Mac: the copy exits ~47 ms after it
   started, was ~180 ms). Any failure (nobody listening, a crashed copy's socket, a pipe busy for over 1 s, no `TMPDIR` on a
   Mac) returns False within a few ms and the start goes on to step 2, whose `single.claim` tries again the Qt way.
   The packaged Windows program already tried `handover.first` before all this (v.8.13.4, `docs/packaging.md` section 4.1).
0b. **V6.9, started with songs only:** `startlog.begin()` (each later step is noted: Qt loaded, window built, window shown,
   FFmpeg ready, sound output open, first sound; V6.95: also window code loaded, style set, window frame, each page; one line goes to `startup-times.log` next to settings.json at the first
   sound, or after 60 s) and `wake_ffmpeg()`: `ffmpeg -version` on a background thread, before Qt is imported. On a
   cold PC the first ffmpeg start waits for the virus scanner (~0.7 s measured for a fresh copy of a 190 MB build);
   this moves that wait into the window build instead of before the first sound.
0c. **v.8.13.4, Windows:** `wake_graphics()` calls `Direct3DCreate9` once on a side thread. Qt does the same inside its
   first window (its OpenGL check; no attribute or environment variable skips it) and the first time in a program costs
   ~0.25 s on a PC with a modern screen (Windows lists every screen mode); after this, Qt's own costs ~0.15 s.
1. On Windows, set the AppUserModelID (so the taskbar shows the app's icon, not Python's). On a
   Mac, `system.add_program_dirs()` adds Homebrew's folders to PATH (an app opened from Finder
   has a bare PATH; yt-dlp also needs deno on it) and `system.set_mac_app_name()` makes the menu
   bar and Dock say "Audio Multitool" instead of "Python" (changes the name in memory only).
2. Import PySide6 and create `QApplication`. **V5.1:** `single.claim(files)` (files = existing paths on the command line): under a
   lock file it tries to hand them to a copy already running (local socket); if that works this copy returns 0 at once (about
   0.1-0.2 s, before the window code is even imported). Otherwise this copy listens and builds `single.Incoming(server)`;
   `single.watch_file_open` installs it as an application event filter **on a Mac only** (the Mac's open-file events;
   v.8.6.1: on Windows that filter put every event of every widget through Python for nothing, ~150 ms of the build).
   Cost: ~9 ms (QtNetwork 8 ms, the check under 1 ms).
   **v.8.4.0:** `use_language(app)` puts in the language before any widget is built: the saved `language`, else the
   computer's (`QLocale.system().uiLanguages()` → `core.language.from_system`); in Spanish it also loads Qt's own
   `qtbase_es.qm`. English imports nothing more (the `texts_es_mx.py` modules load only in Spanish). Then set the name, icon (`theme.app_icon()`, drawn
   once and cached), the `Fusion` style and the style sheet `theme.QSS`.
3. `MainWindow()`:
   - Creates the log sink, `settings.current()`, `Bus`, `JobManager`, and the `Context`.
   - Builds the sidebar, header, page stack, Activity drawer and bottom bar.
   - `load_tools()`: `registry.discover()` imports every `tools/<name>/tool.py`, sorts by
     `order`, imports each tool's widget class and constructs it with the `Context`.
     **v.8.6.1:** `_build_page` builds a page straight inside the page stack when its `__init__` takes `parent`
     (every page since v.8.10.0: Download 61 → 42 ms, the Player 152 → 85 ms, measured when they joined). A page moved in after it was built had its whole look worked out twice (~20-30 ms per page on Windows).
     A page that fails halfway is hidden and deleted, and the error page takes its place.
     **v.8.6.2 (lazy pages):** `app.main` builds `MainWindow(lazy=True, first=...)`: only the first page (the Player
     when songs were opened, else the page open last time, on the very first start the Player) is built; every other tool gets an empty page and its sidebar
     button, and its code is imported only when it is built. `build_rest()` builds them one per event-loop turn (the
     Player first, so its sidebar panel and ▾ menu arrive at once); with songs it waits for `startlog.when_finished`
     (first sound) or `BUILD_AFTER_SONG_MS` (3 s), so building never competes with starting playback (40 ms buffer).
     `Navigator.before_open` builds a page that is clicked before its turn; `tool_widget(id)` builds one that is sent
     files or songs. `tool_widgets` holds only the pages built so far (closing and `warm_up` touch only those; a page
     built after `warm_up` gets ready as it is built). A tool whose code fails shows the error page when it is built.
     `MainWindow()` without `lazy` (tests, `design/shots_qt.py`) builds everything at once; `build_all()` finishes a
     lazy window (the packaged start-up check calls it).
   - Adds the Settings page last (pinned to the bottom of the sidebar). **v.8.13.4:** in a lazy start it waits too and is
     built after the tools' pages, or when something asks for `window.settings_page` (a property). The program installs
     and the self-update live in that page: `_build_settings` connects them, and `start_updates()` (called by `app.main`)
     confirms a finished update as soon as it is there.
   - `QTimer.singleShot(200, check_programs_in_background)`: after the window is up, check that
     ffmpeg/ffprobe/yt-dlp **can be found** (a PATH lookup only) and show "Ready" or
     "Missing: …" in the bottom bar. **v.8.6.1:** the search runs on a thread and only the answer comes back
     (`programs_checked` → `_programs_known`): on the window's thread it waited for the tag-reading threads of songs
     opened with the app and froze the window 100-300 ms (bench "player: longest window freeze while adding":
     ~130 → ~16 ms). The answer then shows any settings problem (after "Ready", was a 400 ms timer) and, when
     `app.main`'s `offer_setup_when_checked` (250 ms) came first, opens the setup window. `check_programs()` and
     `offer_setup()` themselves still answer at once (Settings installs, tests). First of all, `programs.put_back_unfinished`
     returns an old copy that an update cut off left aside.
   - `app.main`, 3 s after the window: `try_programs()` (v.8.10.0) starts, on a thread, each program whose file changed since
     it last worked (`programs.seen_version` is None); usually none. One that does not start is named in the bottom bar and
     opens the setup window (Reinstall); one that is only slow (`TooSlow`) is asked again at the next start.
   - `QTimer.singleShot(1500, sweep_temp_folders)`: once the event loop runs (the window is up),
     a background thread deletes leftover `.multitool-*` temp folders (see `sweep_workspaces`) and
     logs what it removed; then `lostsongs.find` looks for a song without a file in its place (`app/lostsongs.py`).
     `safety.set_log(sink.write)` sends the guard's notes to the log.
4. `install_excepthook(window)`: unexpected exceptions go to the log + bottom bar.
4b. **V6.05: `window.warm_up()`** asks each tool page with a `warm_up()` to get ready for its first
   use (only the Player has one: it creates its sound engine). Called right away when files were on the command line (the
   sound thread then gets ready while the window is shown), by `incoming.ready` before `open_paths` (a Mac's Finder sends
   songs as events, not on the command line), and by `QTimer.singleShot(WARM_UP_MS = 1000)`; only the first call does
   anything. Not called in tests (it would start a real sound thread). A failure is only logged.
5. `window.show()`; `incoming.ready` → `window.open_paths`, `incoming.wake` → `window.bring_forward`; the command-line files go into
   `incoming` like any others; `app.exec()`.

**v.8.6.1 speed round (Windows, offscreen, median of 7, before → after):** window build 522 → 380 ms,
show + first paint 77 → 60 ms, start to first paint 876 → 691 ms; page switch 10-13 → 4-6 ms. What changed: the two
application-wide Python event filters are gone (the key guard watches only windows and the focused control, see
`core/widgets.py` below; the open-file filter is Mac only), pages are built inside the page stack, `FlowRow` remembers
its height per width, Activity's status text is restyled only when its look changes, and `update_section` writes
nothing when no value changed (every start wrote settings.json twice). The start-up program check
runs on a thread (see step 3). Not done: `icons.icon` still draws each greyed-out variant up front (~10 ms).

**Timing (V2.7, warm start on Windows):** imports ~0.3 s, window ready ~0.35 s,
first paint ~0.48 s; whole launch ~0.9 s. About 128 ms of that is `show()` itself (native
window + style sheet), which is unavoidable.
**Re-measured V6.1 (Mac, real display, 6 runs, median):** Qt + QApplication 120 ms, imports 27 ms,
build 142 ms, show + first paint 74 ms, **total ~363 ms** (V6.05: 380 ms). Inside the build: Settings 6.5 ms (was 53: a
stray window, below), Player 15, Convert 11, Download 10, Library 7, BPM & Key 3, Activity 8; tool imports 26.
Measured and dropped: (1) a lazy technical log: the first `QPlainTextEdit` costs ~25 ms, but that is Qt's text engine
starting, which the next text field then pays (~5 ms net); (2) importing `tools.downloader.logic` later: its 12 ms is
`core.tags`/mutagen, which Library and Player import next anyway. Not done:
building only the first page before `show()` would show the window at ~270 ms (upper bound), but the other pages (~80 ms)
would then be built while a song opened with the app starts (risk of a dropout) and the sidebar needs placeholders.
**Re-measured V3.7 (Mac, warm, offscreen, 4 runs, with all five tools):** window ready 0.23-0.24 s, first event-loop tick
0.24-0.26 s; `scipy`, `numpy`, `PySide6.QtMultimedia` and `tools.player.output` are not loaded by then.

**V6.9, Windows cold opens (10-15 s seen once with the app closed):** not reproducible on a warm PC (0.85 s to first
sound, `perf/open_timing/drive.py`, with `.venv` and with the system Python). Found: "Open with" ran
`C:\Python315\pythonw.exe`, whose PySide6 (in the user's AppData) is a second 655 MB copy that the shortcut never
loads, so it is rarely cached. `shortcut.pythonw()` now prefers `.venv\Scripts\pythonw.exe`; re-register "Open with"
after moving to a new interpreter. A fresh copy of Qt loaded no slower (Qt's files are signed); a fresh copy of
ffmpeg took 710 ms vs 55 ms. Next step if still slow: read `startup-times.log` after a cold double-click.

**What was made lazy for speed (V2.6), don't undo:**
- The Settings page **does not** run `ffmpeg -version` / `yt-dlp --version` while being built.
  It checks the first time the page is shown (`SettingsPage.showEvent`), in a background
  thread, all three programs at once (`program_report()`), showing "Checking…" meanwhile.
  Before this, start-up took 1.5 s warm and 4–5 s cold, mostly waiting for yt-dlp.
- The Settings file list (`refresh()`) is also only filled when the page is shown.
- `core.net` (it brings `urllib.request`, ~30 ms) is imported inside `downloader.logic.fetch()` and by the installer, never at the top
  of a file that the start loads.
- `theme.app_icon()` is `@functools.cache`d (it was drawn 3 times).
- Building the other tool pages lazily was measured: only ~40 ms gain, not worth the risk.
  **Re-measured v.8.6.1 (Windows, offscreen, 7 runs each):** building only the first page before `show()`
  (Settings still built) would make the build 380 → 197 ms and the first paint ~250 ms sooner (Settings later as
  well: ~300 ms). **Done in v.8.6.2** (see `MainWindow()` above): build 507-561 → 267-300 ms, first
  paint 51 → 29-44 ms (`perf/bench.py` start-up rows, Windows offscreen, a busy machine, 2×3 runs).

The Convert tab starts a quick background job at start-up ("Check FFmpeg encoders"). It's
marked `ask_before_close=False` so closing the window right away doesn't ask about it.

---

## 6. The window shell (`app/`)

### `app/window.py`
- **`MainWindow`** (QMainWindow, accepts drops). Size: `default_size()` = 1440×900 or smaller to fit
  the screen's free area (`availableGeometry` minus 16×40 for the frame); minimum `MINIMUM_SIZE`
  960×600, so it fits a 1366×768 screen (V3.3; was 1440×900 / min 1100×700). **v.8.10.0 (`app/placement.py`):** that is only
  the first start; afterwards the window opens at the size and place it had, maximized or not, on the tool page it showed
  (setting `window`; saved in `hideEvent`, so on closing and on hiding in the tray; fullscreen is never saved). `fit()`
  moves and shrinks a saved place into the screen that shows most of its title strip; when no screen shows 120 px of it, the
  first start's size is used. A window nobody moved keeps the place saved before, so an unplugged monitor gets it back.
  Settings is never the start page (showing it starts every program for its version): the last tool page is.
  - Layout: left **sidebar** (`QFrame#Sidebar`, 210 px, more in a skin with wide letters: logo + name, tool buttons at the
    top, Settings at the bottom) | right column: page **title**, `QStackedWidget#Pages`, the
    **Activity drawer** (hidden by default) and the **bottom bar**. Since V4.7 the pages and the drawer share the height
    through a vertical `QSplitter` (`self.split`): drag the line (it shows on hover) to make Activity taller (kept for the next start, v.8.10.0: `placement.activity`). It opens at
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
    **v.8.10.0:** F1 (and Settings → General → Keyboard shortcuts) opens `app/keys_window.py`, the list of them all: read from
    the window's `QShortcut`s, grouped by the page each sits on, then Activity and the windows a tool offers with
    `shortcut_windows()` (the Player's mini player, built for it but not shown). Keys in the computer's own spelling.
  - **Keyboard focus (V4.0):** the window gives itself the opening focus (`setFocus` at the end of `__init__`), otherwise Qt
    hands it to the first button it finds (Activity).
    `toggle_drawer` moves the focus into Activity and back **only for keyboard users** (the window has
    `WA_KeyboardFocusChange`, which Qt sets for Tab focus, or a screen reader is active, `QAccessible.isActive()`), so a
    mouse click never moves it; **Esc** (a `WidgetWithChildrenShortcut` on the drawer) closes it from inside. Sidebar
    buttons have the tool's name as their accessible name (the text starts with spaces for the icon).
  - `closeEvent`: asks each tool's optional `can_close()` (e.g. unsaved tag edits), then if
    jobs with `ask_before_close=True` are running asks "cancel them and close?", then hides the window, calls each
    tool's optional `shutdown()` (the Player stops its sound and ffmpeg) and `finish_work()`. Each step runs through `_anyway`: a failing one is logged and
    the rest still happens (v.8.10.0), so the app never stays open with its window hidden.
  - `finish_work()` (v.8.10.0): stops listening for other copies (a new start opens its own copy meanwhile), then
    `JobManager.stop`: cancels every job and waits for the job threads, so a song that "Save to original" is just
    replacing is never left between its old and new version. At most `CLOSE_WAIT_S` (15 s), or `SWAP_WAIT_S` (45 s; an
    update's helper waits 60 s for the app) while `safety.swap_running()`. `app.main.leave` calls it again after the event
    loop (sign-out or Cmd+Q with the window hidden in the tray closes no window) and ends the program with `os._exit` if a
    job still hangs, because Python would wait for its pool threads for ever.
- **Narrow side menu (v.8.25.0; `app/sidemenu.py`, `SideMenu`):** the button in the name's row, or Ctrl+Shift+B; setting `side_menu_narrow`.
  64 px, so the icons keep their places (80 on a Mac: the coloured window buttons). `Navigator.set_narrow` takes the names off (they go
  into the tooltips) and hides the ▾ arrows (a right-click opens their menu too); `SidebarPanel.set_narrow` leaves cover and Play.
- **`Navigator`**: sidebar buttons + stacked pages. Mimics the few `QTabWidget` calls the app
  uses (`addTab`, `count`, `widget`, `tabText`, `setCurrentIndex`, `setCurrentWidget`…).
  Icons come from `widgets.glyph_icon(theme.ICONS[tool_id])`.
  A page with `sidebar_menu()` gets an arrow at the right of its sidebar button. The menu asks the
  page for its entries on every opening. Picking an entry switches to that page and runs the entry's action.
- **`ToolError`**: page shown instead of a tool that failed to import or construct.
- **`LogSink`**: thread-safe log; `write()` from any thread goes into the log file (`core/applog.py`) and emits a signal
  shown in `LogView`; `show()` only shows (jobs write their lines into the file themselves).
- **`install_excepthook`**: uncaught exceptions → log + red bottom-bar message, app keeps running; errors in plain
  background threads (`threading.excepthook`, v.8.10.0) → log.

### `app/lostsongs.py` (v.8.10.0): a song the app was replacing when it was stopped
- `OutputGuard.lost_originals()` lists the "started" lines of the list of changes with no end, whose file is missing while its
  folder is there and the new version still has its hidden name. `find(guard)` (background thread, after the sweep) waits up
  to `SETTLE_S` when one began just now: another copy of the app may still be closing. `show` opens a Details window with
  the song's name, its folder and where both versions are (also written to the log), at every start until the song is back.
  Hidden in the tray, it waits until the window is shown (`MainWindow.tell_lost_songs`). It never moves a file.

### `app/registry.py`
- `discover()` → `list[LoadedTool(name, spec, error)]`. Scans `tools/` packages, imports
  `tools.<name>.tool`, requires `TOOL = ToolSpec(...)`. Failures are captured as tracebacks.
  A tool that is not finished yet writes `TOOL = None` and is skipped (no sidebar entry, no
  error page). Nothing uses it at the moment (the Player used it until V3.45).
- `widget_class(spec)` imports `'package.module:ClassName'` from `spec.widget`.

### `app/activity.py`
- **`BottomBar`**: one line: the running job's message/progress, or the last message
  (`show_message(text, error=)`), the note of an update, and the Activity toggle button. The words give way first when the window is
  narrow, so the buttons are never cut off at 960 px. (What the Player plays stood here once; since then it is in the sidebar: 5.1.)
  **v.8.10.0:** the words are a `StatusText`: too long for the room, they are painted with "…" (`text()`, screen readers and
  the tooltip have the whole message; the tooltip is made when asked for), a click opens Activity on the job they are about
  (`message_clicked` → `MainWindow.show_message_in_activity`), a right-click copies them. A running job is shown before one
  that waits, and the button counts them apart ("1 of 2 running"). The update note is short; its tooltip says where to go.
- **`MessagePopup`** (redesign step 4): while Settings → Look → *Status bar at the bottom* is off, `MainWindow` hides the bottom bar and
  shows each `announced` message here instead: a small framed box in the window's bottom-right corner (dot, words, an
  Activity button that only opens Activity) for `SHOWN_MS` (4 s). It rises 6 px and fades in, fades out at the end (no
  movement with motion off), stays while the mouse is over it, closes when its words are clicked. A new update note pops up
  once too. `ACTIVITY_KEYS` (`Ctrl+J`, ⌘J on a Mac) opens and closes Activity in both modes.
- **`ActivityDrawer`**: tabs with **`ActivityPanel`** (every job, newest first: title,
  status, progress bar, Cancel) and **`LogView`** (`QPlainTextEdit#Log`, the technical log; each entry
  starts with its time). v.8.10.0: while the Log tab is open the corner also has **Copy** and **Open file**.
- `ActivityPanel.update_job` ignores rows whose Qt item was already deleted (a job finishing
  after its window closed). v.8.1.0: each row's Cancel sits in a holder widget (`cancel_button(job)` finds it), because the list
  re-shows row widgets whenever it lays out its rows: a Cancel hidden directly came back on finished jobs.
- V4.0 names: each job row's Cancel is "Cancel job: <title>" and its bar "Progress of <title>"; the list is "Jobs", the log
  "Technical log"; the bottom bar's Activity button says "Activity, N running, shown/hidden" instead of the ▾ sign.
  `ActivityDrawer.focus_content()` focuses the open tab. V4.1: **double-click, Enter, ⌘I/Ctrl+I or right-click → Details…** on a
  job opens `ActivityPanel.show_details`: the job's title and state, its whole error (`job.error`, not only the first line the
  Status column shows) and its last log lines (`job.lines()`); a `ToolMissing` failure offers **Open Settings** (the window
  passes `open_settings` to `ActivityDrawer`). `BottomBar._announce(key)` sends a screen-reader **announcement** (`tell_reader`; never an Alert: Windows plays its error sound for each)
  once per finished job or new message (`_message_serial` makes the same words twice count twice); it is only reached when
  no job is running, so progress is never announced. Each announcement is also emitted as `announced(text, role)`
  (redesign step 4). `show_message(..., announce=False)` says nothing to it: the start-up "Ready" uses it (V6.8). `QAccessible.isActive()` can be true without a screen reader. Real screen-reader behaviour is not verified.

### `app/settings_overview.py` (`Overview`, v.8.29.0) and `app/settings_page.py` (`SettingsPage`)
Why: the page had become one long list with 17 settings under "App". Microsoft's guidelines ask for a few settings per group and folded extras,
Android's for sub-pages from about 15 settings on and a line that says how a setting stands, not what it is; the owner chose the overview with a
search out of three directions (tabs, an index beside the long page).
- `page.overview.add_section(key, title, icon, now, *headings)` gives the empty `SettingGroup`s that the page's `_make_…` methods fill; `now()` returns
  the words and role under the section's name (`_general_now` …). `refresh()` runs when the page shows, a setting changes, the programs were
  checked or an update's state changes. An 'error' role tints the row (a missing program).
- `open(key)`, `home()`, `go_to(widget)` (opens its section and scrolls: the update note, the scenes, the tests). Esc, "All settings" and a
  second click on Settings in the sidebar (`Navigator.again`) go home. Another page and back keeps the open section.
- The search shows the real rows, not copies: every word typed must begin a word of the row's name, notes, folded rows' names, headings or
  `texts.FIND_WORDS` (other words people use). Accents and capitals do not matter. Rows this computer does not have (`_offered`) never show.
- A new setting: put its row into a group in the right `_make_…` method; it is found by its own words at once.

What follows describes the rows; the groups they stood in before v.8.29.0 are in brackets where the text still names them.
V4.0: every field has an accessible name ("ffmpeg program path", "Browse for ffmpeg", "Files processed at the same time", "Which tests to run",
"Files created by the app") and its visible label is its `setBuddy`; the program status labels are renamed with their result
("ffmpeg: found, …", "yt-dlp: problem: …") because a label's accessible name replaces its text.
The page sits in a frameless `QScrollArea` (V3.3), so on a small window it scrolls instead of squeezing.
**Redesign step 4 (v.8.1.0):** one column of at most `COLUMN_WIDTH` (860 px), `SettingGroup`s (a
short heading and one frame, a thin line between rows), each setting a `SettingRow` (title, dim note, control on the
right); on/off settings are `Switch`es; Files created, Programs and Run tests are `FoldRow`s (closed at every start).
Every control, attribute name and text of before is kept (tooltips that only explained a setting became its note).
1. **Files.** *Output folder*: Open, Choose…, the path box under the row. Saves `output_root`. V4.8 (UX-17): a typed or
   chosen folder is checked first (`safety.check_output_folder`: a whole path, not a file, somewhere the app may write; it
   may not exist yet) and normalised; a refused one gets a red note and the old folder stays; an accepted one gets the note
   "New jobs will use this folder. Files already made stay where they are (nothing is moved), and jobs already running
   finish in the old folder." *Files created in this output folder* (`created_row`, note `created_count`: "N files made by
   the app, newest first"): folds out the table from `guard.entries()` (manifest; filled when it opens, and again only when the list
   changed: ~120 ms or more at 5,000 files) and Refresh; double-click shows the file
   in Explorer or Finder (`show_file`: a file deleted since gets a message, nothing is created). **Open** uses
   `open_folder(guard.folder())` (the guard makes the root if needed).
2. **Programs** (under Advanced since v.8.29.0; *Setup* under General). One summary row (`programs_row`, note `programs_summary`: "All four found" in green, or "Missing or not
   working: …" in red, which also folds the row out by itself, or yt-dlp's age in the warning colour) with **Check again**. Folded out: a row per program with its
   status label (`self.status[name]`, `self.deno`), path box (`tool_paths`; empty = the app's programs folder, then PATH),
   Browse… and V7.3's **Install** (`install_buttons`, shown when it is missing and this computer has a download for it,
   "Cancel" while its group installs; ffmpeg and ffprobe share one install), and *Setup* with **Run setup again**
   (`open_setup`: one `SetupWindow`, made on first use, shown again). **v.8.10.0:** the same button says **Reinstall** next to
   a copy of the app's own that is there but does not start, and **Update** next to one that works (ffmpeg and ffprobe: one
   Update; for yt-dlp also when the computer's own copy is used: the newest goes into the app's folder and is used from
   then on; never for a path set in Settings). yt-dlp's version is a date, so its row says "2026.08.01 · 4 months old"
   (`_with_age`), in the warning colour from `programs.OLD_DAYS` (60) on, unless this run of the app found it to be the
   newest. deno is started for its version like the others. `self.installs` (`app/setup/runner.Installs`) is
   shared with the setup window; after an install ends, the path boxes are re-read and the programs checked again. Where
   nothing can be downloaded (Intel Mac, Linux) the deno hint is `system.DENO_INSTALL` (`brew install deno` on a Mac).
   Checks run in the background (see section 5): `check_programs()` bumps a check number, starts a thread running
   `program_report()`, which emits `programs_checked(number, report)`; `show_programs` ignores outdated results.
3. **Downloads.** *Use sign-in from browser* (V3.2): None, then `system.COOKIE_BROWSERS` (Chrome, Firefox, Edge, Brave;
   Safari on a Mac only); saves `cookies_browser` (only the browser's yt-dlp name); yt-dlp reads that
   browser's sign-in only while downloading. *Downloads at the same time* (`parallel_downloads`, 1–8).
4. **App.** *Updates* (V7.45): `self.updates` (`app/update/runner.Updates`) and `self.updates_box`
   (`app/update/panel.UpdatesBox`, a `SettingRow`): version and status as notes, Check for updates; release notes and
   Update / Cancel, progress, Restart now, Open the releases page under the row. The source version shows only "updated
   with git". `show_updates()` scrolls to it (the bottom bar's note). *Files processed at the same time* (`parallel_files`, 0 = Automatic).
   *Status bar at the bottom* (`status_bar`, setting `status_bar`, default on; see `MainWindow.apply_status_bar`). *Reopen the Player's last list* (v.8.10.0,
   `core.settings.REOPEN_LIST`, default on; the Player reads it, docs/tools.md). *Use the keyboard's media keys* (v.8.10.0,
   `MEDIA_KEYS`, default on; the row is hidden on a Mac). *Cover on the Player page*
   (v.8.15.0: left, center, right; writes `cover_place` in the section `player`, as dragging the cover there does).
   *Visualizer* (v.8.37.0, `app/visualizer_settings.py`: a drop-down with Off and the shapes, a moving preview, rows for color and
   movement, disabled while it is off; the color window is Qt's own, followed live, Cancel puts the color back).
   *Animations* (V5.2,
   `animations`; a note "Your computer asks for less motion, so nothing moves." when the system's reduce-motion is on).
   *Keep running in the tray when I close the window* (`close_to_tray`) and *Start with Windows, hidden in the tray* (Windows only; `start_note`
   says why it can't be used). *Open audio files with Audio Multitool* (V5.1; Windows and Mac only, `open_with_box`):
   **Set up** (`set_up_open_with`) registers the types as a Job (`fileassoc.set_up_windows`; on a Mac `make_standard_mac`), then on Windows
   `choose_in_windows` opens the Default apps page and `openwith/beside.py`. The note says how things really are (`openwith.standard.sentence`), that it is
   set up for another folder, or why it failed. **Remove** (Windows only) runs `remove_windows`. A failed job also emits `finished(None)`: ignored. In
   setup it is a switch, and Windows' page waits until setup, and a tour, is over (`choose_wanted`).
5. **Advanced** (folded, `tests_row`): *Test* (combo from `selftest.SUITES`), *Include online tests* (a switch), result
   line, **Run tests**. Runs `selftest.run` as a Job (tool `'settings'`). After a failure a **Details…** button
   (`show_test_details`, V4.1) shows the failed tests and pytest's short reasons from the job's log lines.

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
- Only works when running from source (needs Python + the test files). V7.15: `unavailable()` says so in a packaged
  build; Settings then turns the controls off and shows that text, and `run` refuses.

### `app/handover.py` (V5.95): the hand-over without Qt
- **Nothing slow at the top** of this module, `app/focus.py` and `core/system.py` (v.8.13.4): json, re, getpass, socket,
  pathlib and logging are imported only where used (or replaced by the one call needed; tests compare the results with
  json's and getpass's own). A test fails when the packaged program's first step loads one of them.
- `first(args) -> bool`: `send` for a command line; only `packager/hooks/first_hand_over.py` calls it.
- `server_name()`: `AudioMultitool-<user>` (`AUDIO_MULTITOOL_INSTANCE` replaces it in tests and test copies of the app);
  `single` re-exports it and `NAME_ENV`.
- `send(paths, name=None) -> bool`: Mac/Linux connect an `AF_UNIX` socket to `socket_path(name)` = `$TMPDIR/<name>`, which
  is where `QLocalServer` listens (Qt's `QDir.tempPath()`; a test checks they match). Without `TMPDIR` a Mac asks the
  system for Qt's folder, which Python cannot, so it returns False. Windows opens `\\.\pipe\<name>` with
  `_winapi.CreateFile` (waits up to 1 s with `WaitNamedPipe` when every pipe instance is busy), writes, then polls
  `PeekNamedPipe` for the "ok" (a blocking read could hang, and closing a handle during a read blocks on Windows).
- **True once the message is written**, even without the "ok", so nothing is ever sent twice; False only before that.
- **Windows: only to a copy in the same sign-in** (`of_others`, 1 January 2027; `single.send` asks it too). A pipe's name belongs to whoever takes it first on
  the whole computer, so another account or a service could stand there and learn which files are opened. Then nothing is sent and this copy starts by
  itself. The pipe is opened so that its other end may not act as the sender (`ONLY_WHO`).
- Why not Qt's `QLocalSocket` without an application: importing QtCore alone is ~47 ms, and a `QLocalServer` made before
  the `QApplication` has no event dispatcher ("QSocketNotifier: current thread's event dispatcher…"), so listening stays
  in `single.claim`, after the `QApplication`.

### `app/single.py` (V5.1): one running copy
- `server_name()`: from `app/handover.py` (V5.95).
- V7.2: a connection's `readyRead`/`disconnected` handlers reach `Incoming` through `weakly(...)` (a weak reference), never
  `self`: holding `Incoming` there made deleting a closed connection free `Incoming` → its server → the same connection
  again (crash). `tests/test_open_files.py` repeats that in its own process.
- `claim(paths)`: takes a `QLockFile` in the temp folder (copies starting together take turns; stale after 10 s), tries
  `send(name, paths)` (a `QLocalSocket`: Unix socket on a Mac, named pipe on Windows; one JSON line carrying `files` and the sender’s `started` timestamp, then
  waits up to 3 s for "ok"); if nobody answers it removes a crashed copy's socket and listens (`QLocalServer`, user-only
  access). Returns `(handed_over, server)`. Explorer starts one copy per selected file (MultiSelectModel Player, see
  `fileassoc`); they all hand over to the first.
- `Incoming`: gathers files from the command line, the server (an empty list = `wake`, "bring the window forward") and
  `QEvent.FileOpen` (Finder; one event per file, also on a cold start, before the window exists). **V5.75: no waiting before
  the first song.** The first file(s) of a new selection are emitted at once as `ready(paths, False)`; the rest of the selection
  is gathered until nothing new has come for `BATCH_MS` (500 ms) and emitted as `ready(in_order(rest), True)` (joins the queue,
  never interrupts). A file without a start time (Finder, command line) belongs when it arrives while the selection is still coming in
  (timer active). A file from another copy belongs when that copy started within `GAP_S` (0.8 s) of the copies already in
  the selection (v.8.7.1: a second double-click 1-2 s after the first is its own selection and plays at once; before, it
  queued if it started before the first song was handed on or within 1 s of the first copy).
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
  anything else → `bus.send('library', …)` (as before V5.1); then `bring_forward()` when Settings → Windows → *Bring the window to the front when I open a song* is on (default; `app/focus.py`, v.8.7.1: the copy Explorer started calls `AllowSetForegroundWindow` before the hand-over, the running copy restores and raises its window with Win32 calls). It writes
  "Asked to open N item(s): …" to the log and to standard output (the Mac launcher's log file).

### `app/tray.py` and `app/autostart.py` (V7.05): tray and Start with Windows

- **Tray:** `MainWindow.update_tray()` shows a `tray.Tray` while `close_to_tray` is on or after `start_hidden()`, and only
  where `tray.available()`. While it exists `setQuitOnLastWindowClosed(False)` (closing a dialog with the window hidden
  must not end the app). `closeEvent` hides instead of closing only when `hides_on_close(event.spontaneous())`: the
  close button / Alt+F4 with the setting on; Quit from the tray (`quit_app`, sets `_quitting`) and system quits
  (Cmd+Q, sign-out: not spontaneous) really close, with the usual running-jobs question, then `QApplication.quit()`.
  `quit_app()` returns False when the user answered No (v.8.10.0): Restart now and the update's restart must go by that
  answer, since a window in the tray is never visible. It comes forward first when a question is due (running jobs, or a
  tool whose optional `has_unsaved()` says so).
- **Start with Windows:** `autostart.turn_on()` writes one HKCU Run value, `"<.venv pythonw>" "<run.pyw>" --background`;
  `state()` is on/off/moved (another folder or Python). `main()` with `--background` calls `window.start_hidden()` and
  shows the window only if there is no tray. Tests never touch the real registry: conftest's `fake_run_registry`
  replaces `autostart.default_registry` in every test. When Windows itself has it switched off (Task Manager → Startup
  apps: an odd first byte in `…\Explorer\StartupApproved\Run`), `switched_off_in_windows()` says so and the note by the
  switch shows it; that value is only read, never written (v.8.10.0). A hidden start while a copy already runs just brings that copy's
  window forward (the normal hand-over); not expected at sign-in.
- **Mini player (V7.55):** the menu also has the Player's mini player entry: `Tray` asks `window.mini_player_entry()`
  (text and toggle from the Player page, or None when the Player did not load), so `app/` never imports the Player.
  `MainWindow.show_player_window()` answers the mini player's `full_window_wanted` (bring forward + Player page).
- **Not tested on a Mac** (the tray is the menu bar there; Start with Windows is hidden).
- V7.15: the command comes from `app/launch.py`; a packaged build writes `"<Audio Multitool.exe>" --background`.

### `app/launch.py` and `app/startcheck.py` (V7.15): packaged builds
- `launch.packaged()` (PyInstaller's `sys.frozen`), `program()` → `(pythonw, run.pyw)` or `(the app's program, None)`,
  `command_line(program, script, *args)` (quoted Windows command, used by `autostart` and `fileassoc`), `mac_bundle()`
  (the packaged `.app` around `sys.executable`, else None). `on_its_own(args)` starts a program that goes on after this one ends (a new copy of the app), on
  Windows with `CREATE_NO_WINDOW`.
- `startcheck`: only when `AUDIO_MULTITOOL_CHECK` names a file (`main()` checks the variable; the module is not imported
  otherwise): once the window is up it records the time, imports every app module (`pkgutil.walk_packages`, tests and
  `__main__` left out) plus numpy, scipy.signal and Qt Multimedia, runs one scipy filter, counts sound outputs, writes
  JSON and ends the event loop. `packager/check.py` compares it with `packager/recipe.app_modules()`. Details:
  `docs/packaging.md`. V7.3: it also builds the setup window and counts the trusted web certificates
  (`https_certificates`; 0 is a problem: the setup could not download).

### `app/setup/` (V7.3): installing missing programs
- `texts.py`: every text of the setup (window, Settings buttons, messages, log lines, `PUBLISHERS` as shown); Spanish
  in `texts_es_mx.py` (v.8.4.0, `docs/translation.md`).
- `sources.py` (no Qt): `UNITS` (ffmpeg + ffprobe are one group), `Recipe`/`Download` per system (`WINDOWS`,
  `MAC_APPLE_SILICON`; others none; a `Recipe.mirror` is used only when the first site cannot be reached: Windows
  ffmpeg comes from Gyan's GitHub releases first (gyan.dev is the mirror), a `Download.asset` looked up through the GitHub API with GitHub's SHA-256),
  `recipe(unit)`, `unit_of(program)`, `manual(unit)` (by-hand command), `shown(publisher)` (in the language in use),
  `VERSION_CHECK`, `RIEDL_TEAM`.
- `install.py` (no Qt): `install(unit, only=, replace=, newest=, cancel=, report=, log=, web=, folder=)` → paths placed, or `SetupFailed`
  / `Cancelled` with nothing left behind; `Web` (`pin`, `text`, `save`: https only, certificates checked, 400 MB cap);
  `published_sha256(text, file)`; `_release_file` (GitHub API listing); `check_runs(path, program)`; `_check_signature` (Mac `codesign`); `_place` (never
  replaces a file); `_Aside` (v.8.10.0, `replace=True`: the app's own old copy waits in `.setup-old-…` while the checked new
  one moves in; put back on failure); `_is_version` (`newest=True`: skip the download when the copy already is the offered
  version); `_sweep` (leftover `.setup-*` folders over 24 h). Steps: `docs/packaging.md` section 3.1.
- `runner.py`: `Installs` (QObject): `offer(program)` = what can be done for a program (`INSTALL`, `REINSTALL`, `UPDATE` or
  ''), `needed(unit)`, `broken` (set by Settings' check and `MainWindow.try_programs`, signal `checked`), `update(program, ended)` (= `Context.update_program`), `newest`; `start(unit, update=False)` submits a Job (tool "Setup", asks before closing), `cancel`,
  `running`, `job`; signals `progress` (a job moved on) and `changed` (one started or ended). After an install it clears
  a Settings path that no longer exists (logged). `missing_programs(unit)`, `can_install(unit)`, `broken_path(name)`.
- `layoutstep.py` (v.8.24.0): `LayoutStep`, the setup's third step: a `LayoutCard` (`app/layoutcards.py`, shared with Settings) per layout of `ALL_LAYOUTS`, chosen for all pages at once. A click sets Settings' own
  control, so it is seen behind the window at once; no card is marked while the pages differ, and Continue alone changes nothing.
- `options.py` (v.8.18.0): `OptionsStep`, the setup's fourth step. Each switch is a copy of the one in Settings (`SetupWindow(page=)`);
  Continue sets that one, which does the work, so both places always agree and closing the window changes nothing. What fails is said
  in its row (`SettingsPage.option_problem`), once; the next Continue goes on. The Start menu's switch starts on until the step was
  passed once (`start_menu_offered`). The visualizer's switch (v.8.39.0) sets `VisualizerSettings.set_on`; the shape stays. The i beside it (`VISUALIZER_WHERE`) says where it shows, on hover and on a click. `app/startmenu.py` makes the shortcut (`QFile.link`; from source a copy of the project's own).
- `window.py`: `SetupWindow` (QDialog, shown with `show()`: it does not block the app): a row per group (name,
  purpose and publisher; status; thin progress bar; Install / Cancel / Try again), Install all (2+ groups missing),
  "All programs are ready.", Continue. `refresh()` looks everything up again; `show_progress()` only updates running rows.
  v.8.4.0: `begin(language_step)`: the **language step** first (two `Segmented` choices, each in its own language, the
  saved or computer's language picked; Continue saves `language`, `language.use`s it and shows the programs step,
  made again in that language), or straight to the programs. When the chosen language differs from the main window's
  (`built_language`), the programs step says so with Restart now (`restart_wanted` → `MainWindow.restart_app`). Only with Run setup again: on the first
  start `firstlanguage.ask` asks before the main window is built (v.8.42.0, `app.main.first_language`), and `begin(look_step=True)` goes on from there.

### `app/tour/` (v.8.41.0): the guided tours

Two tours: **Show me around** (`'app'`, nine steps) and a tool's own (**How DJ sets work**, key `'analyzer'`). `Context.tours` is the window's
`Tours`, or None: `window.guided_tours` looks for the folder, so deleting it only takes the buttons away. Buttons call `ctx.tours.start(key)`;
nothing else starts one. Starting the app loads only `tours.py` and the texts (a test watches that).

- **Steps** are `core.tour.Step`: title, text, `spots()` (what to point at, asked 25 times a second, so holes follow windows, panels and
  layouts), `show()` (puts the page as this step needs it, from any other step: Back works like Next), `page`, `offer` (another tour's key).
  The engine knows no tool: `ToolSpec.tour` names a module with `steps(page)`, `tour(page)` and `first_action(page)`, each optional except
  `steps`; `ToolSpec.tour_name` offers its own tour. Buttons: `ButtonLayout.spots(...)` gives the button, or in Minimal the "…" that has it, and
  the card then says so. Rows and columns of a list: `core.tour.cells`.
- **`guide.py`**: a step whose page or control fails is logged and shown without light. **`veil.py`**: `Shade` paints, `Blocker` takes the mouse,
  wheel and drops (not on the title strip: minimize, maximize and close work). `place_card` tries under, over and beside the light, then
  anywhere free; never over it. **`card.py`** has the keyboard: it answers "shortcut override", so the window's shortcuts wait; Tab goes
  round inside it; `tell_reader` says the words. The note ("Example songs") gets its own line where a skin's letters leave no room.
- **`tours.py`**: remembers the page, Activity and the keyboard, and puts them back. A page opened from outside (a song from Explorer) ends the
  tour there; so does closing the window. A tour offered on a card runs while the first waits: finished, the first goes on; closed, both end.
- **A new language** (`language.current()` is not `MainWindow.built_language`): `restart_app(tour=key)` starts the new copy with `--tour=<key>`
  (`launch.TOUR`, one word, so it is never taken for a file). Nothing is stored. Setup's button does it at once, its step says so; elsewhere
  it is asked, because open lists are lost. That copy asks about missing programs only after the tour (`start_with_tour`).
- Pictures of every step: `python design/shots_qt.py --only tour-app-1,tour-dj-1` … (`design/scenes_tour.py`). Tests: `tests/test_tour.py`,
  `tools/analyzer/tests/test_tour.py`.

### `app/update/` (V7.45): self-update of the packaged app
- `texts.py`: every text (group, bottom-bar notes, restart question, reasons, helper results `RESULTS`, log lines,
  `WHEN`/`MONTHS` for "checked 11 December, 14:02"); Spanish in `texts_es_mx.py` (v.8.4.0).
- `releases.py` (no Qt): `RELEASES_API` (list, pre-releases included), `version_key`/`newer` (hundredths), `this_system()`
  ('windows', 'mac' on Apple silicon, else None), `asset_name`, `Release`, `parse`/`newest` (drafts, odd tags, missing
  zip or `digest` skipped), `due(last, now)` (a day unless told otherwise; a check "in the future" counts as due).
- `where.py` (small, no Qt): which folder or `.app` an update replaces, and what starts it.
- `prepare.py` (no Qt): `cannot_write`,
  `GitHub` (list + downloads from the app's release addresses only, through `app.setup.install.Web`), `Folder` (testing:
  `AUDIO_MULTITOOL_UPDATE_SOURCE`), `check`, `prepare` (temporary `.Audio Multitool-update-…` next to the app, SHA-256,
  `unpack_zip` / `unpack_mac` + `check_signature`, `start_check` with `child_env`), `remember` / `find_ready` (an update made ready earlier; only the
  very folder `update-ready.json` names), `sweep`, `remove_tree`.
- `swap.py` (no Qt): `Plan`, `WINDOWS_SCRIPT` (PowerShell) / `MAC_SCRIPT` (`/bin/sh`) filled by `script_text`,
  `start_helper` (writes `update-running.json` and the script, starts it without a window, so that it outlives the app), `confirm_started(version)` (the new
  copy's marker), `take_result()` (reads and deletes `update-result.txt`), `busy()`.
- `runner.py`: `Updates` (QObject): `startup` (confirm + result, then `quiet_check` after 5 s), `check_now`,
  `start_update` (Job, tool "Updates"), `cancel`, `restart_now` → `restart_wanted`, `finish`/`abort_finish`; state
  `idle/checking/current/available/failed/running/ready`; `note` for the bottom bar. Settings keys `update_checked`,
  `update_found`, `update_every`, `update_then`, `update_under_way` (v.8.34.0: `get_ready` in the background, `ready_quietly`).
- `panel.py`: `UpdatesBox`, `setting_rows` (the two drop-downs under it), `RestartStrip`, `ask_restart` (a QMessageBox opened with `open()`: it does not wait).
- `MainWindow`: `show_update_note` (BottomBar `show_note`/`note_clicked`), `show_updates`, `ask_restart_for_update`,
  `restart_for_update` (start the helper, close like Quit; if the close is refused, stop the helper). Flow and helper
  steps: `docs/packaging.md` section 3.2.

### `app/rightclick.py` and `app/rightclick_row.py` (v.8.7.0, v.8.42.0): Explorer's right-click menu

Taken over from Video Multitool. A tool offers lines in `ToolSpec.explorer` (`core.toolkit.Line`: id, words in the submenu and on its own, a function that
gives the file types, folders or not); no list is kept in `app`. The Player has two (`queue`, `play`; audio files only, on a video they would only play
the sound), Library & Tags the types it can write tags in, Convert and BPM & Key every type they read, videos too.
- **Written** per user, below `SystemFileAssociations\<ext>\shell` and `Directory\shell`: lines of their own (`AudioMultitool.Queue` as in v.8.7.0, so an old
  switch stays on; `AudioMultitool.To.03.library`), or one `AudioMultitool.Menu` with all of them. The number is the place in the sidebar. More than two stand
  together until the person chooses (`right_click_group`).
- **Cut short at any moment** (closed, power gone) nothing is left that nobody knows: `Entries` names old and new lines first, `Going` those being taken
  away, and `keep_up` (3 s after a start, on a thread) finishes it. It also follows a new language. Lines of another copy of the app are never touched;
  Settings then offers **Put right**.
- **Sent files:** `--to=<page>` is one word, so it is never taken for a file. A busy page says so in the bottom bar.
- Tests: `tests/test_right_click.py` (every combination, a stop after any write), on a fake registry. Not tested: Explorer itself.

### `app/fileassoc.py` (V5.1): "Open with" for audio files
No windows; Settings calls it. It never changes a default: it only makes the app a choice the user confirms.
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
- **`app/openwith/` (v.8.42.0, as in Video Multitool):** which types open with the app *now*, and getting the others there. `windows.py` asks Windows with
  the call it documents (`QueryCurrentDefault`; only read) and finds where its Settings window stands; `mac.py` asks and sets with `NSWorkspace` through
  `core/objc.py`, one type after another, those without an app first, until the person says no; `standard.py` puts it in words; `beside.py` is the small
  window that asks once a second, takes no focus and closes itself when all are done. Windows' protection of default apps is never got around.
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
- `ToolSpec(id, title, order, widget, description, tour, tour_name, explorer, under)`: frozen dataclass a tool declares in
  `tool.py`. `widget` is `'module:Class'`, imported lazily by the registry; `tour` names the module with its steps of the guided tours;
  `explorer` its lines in Explorer's right-click menu (`Line`); `under` smaller pages of its own (`Under`: DJ sets).
- `Context(settings, jobs, bus, log, guard, update_program=None, tours=None)`: handed to every tool widget. `guard` is a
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
  tests use this). Missing/broken file → defaults; a single value of the wrong kind → that setting's default
  (v.8.10.0, `problem` kind `values`).
- `DEFAULTS` has every global setting with a comment beside it (output folder, program paths, how many at once, look, skin, updates…). Older
  settings files without a key simply get its default (`_merge`), but one from before there were skins keeps Hi-fi silver. A value of the wrong kind, also
  inside a setting that holds several (`_usable`), counts as its default; what a newer version saved is left as it is.
- `Settings`: thread-safe (`RLock`); `get` / `set` (saves immediately, in one step through `core/smallfile.py`), `section(name, defaults)` / `update_section(name, **values)` for a tool's own
  block (v.8.6.1: writes and notifies nothing when every value is already the same, compared as saved, so `True`
  and `1` differ), `on_change(listener)`.
- Saving never raises for a file that is busy (v.8.10.0): the value stays in use and the listeners are told; 3 quick tries,
  then a `save-settings` thread for `RETRY_S` (5 s), then `save_failed(error)` once (the window says so in the bottom bar).
  The next change tries again, and closing calls `flush()`.
- `current()`: cached singleton (re-created if the config path changes); `reset()` for tests.

### `core/smallfile.py` (no Qt): the app's own small files
Settings, lists and remembered results, never songs or reports (those go through `OutputGuard`).
- `write(path, data, patience=, to_disk=)`: a new file with a name of its own, then `os.replace`: the file is always the old one or the new one, never
  half. `patience`: how long to try again while another program holds it; `to_disk`: on the drive before it returns (about 4 ms, now and then 100: not on
  the window's thread). After a failure nothing is left beside it; new files an ended app left behind go after 24 hours.
- `to_json(data)`: readable UTF-8. Windows allows half a character (half an emoji) in a file name, which UTF-8 cannot write; then the same data is written
  with `\ud83d` and the like, and reads back alike. (v.9.1.2 and older read that too, but cannot save such a name themselves.)
- `ListFile(path, usable, thread_name)`: a list kept for the next start, in a file that is there only while the list has something in it. The newest call
  wins, also over a write still on its way; entries that make no sense are left out; a file that is there but cannot be read right now raises `OSError`, so
  nothing is written over it.
- Used by: settings, Download's unfinished links, Library's unsaved edits, the Player's list, BPM & Key's results, DJ sets and their songs, the note of a move.

### `core/safety.py`
- Output subfolders (`SUBFOLDERS`): `Downloads`, `Videos`, `Tagged`, `Converted`, `Apple Export`,
  `Spotify Export`, `Playlists`, `DJ Sets`, `Edited`, `Reports`, `Artwork`, `Albums`, and `Originals backup` (old versions that could not go to the Recycle
  Bin). (`Edited` is defined but unused; export reports go into the export's own folder; `Reports` holds BPM & Key CSV lists.)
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
  - `replace_own(temp, target, loaded=)`: `os.replace` only if `is_own(target)` and, looked at right before (v.8.10.0), the
    file still holds what the manifest says and what `temp` was made from (`loaded`: the SHA-256 in the stamp of
    `copy_original_in`). Otherwise `ChangedMeanwhile` (a `FileProblem`) and nothing changes: `tagsave.save_song` then saves a
    new copy in Tagged, album tagging reports it.
  - Replacing a file in its place happens in one copy of the app at a time (`_swap_turn`, `.multitool-swap.lock`), and every
    file is flushed to the drive before it gets its name (`_file_to_disk`): a power cut leaves no empty song.
  - `rename_own(path, filename)`, `copy_in(source, workspace)` (read-only copy of a source).
  - Manifest: `record(path, source, kind)` (path, sha256, source, kind, time), `is_own`,
    `entries()` (newest first). Cached and only re-read when the file's mtime/size changes.
  - `unchanged_since_recorded(path)`: the file's SHA-256 still equals the recorded one. Only
    hashed for files that `is_own` (`tagsave.save_song` uses it to choose between in place and a new copy).
  - **Damaged manifest** (not JSON, or not a dict): before anything can overwrite it, it is copied
    to `.multitool-manifest.broken-<YYYY-MM-DD HH-MM-SS>.json` (exclusive create, never replacing)
    and a plain note goes to the log (`set_log`); the app then starts a new list. If the copy
    fails, `_save` refuses to write (`MultitoolError`) so the damaged file is never lost.
  - **A list that cannot be read** (locked, a drive hiccup; v.8.10.0) is tried again for `LIST_WAIT` (1.5 s), then it is a
    `FileProblem`: never taken for empty, never cached, never saved over. Only a missing file is an empty list.
    `entries()` (Settings) does not wait or fail: it shows what was last read and says so in the log.
  - **Changing the list** (`_change_list` → `_save_list`, v.8.10.0): one copy of the app at a time (`.multitool-manifest.lock`,
    a system lock that ends with the program), read again, changed, written to a temp file with its own name, flushed to the
    drive and swapped in with one `os.replace`; if an older copy without the lock saved meanwhile, it starts over. The file it
    is about is already in place by then, so this never fails: a change that cannot be saved (list locked, drive full) counts
    at once, goes into `.multitool-manifest.waiting-<id>.json` and joins the list with the next save, by any copy. After one
    wait in vain the next ones are short (`LIST_TROUBLE`). A newer entry in the list is never replaced by a set-aside one,
    and a file is only taken off the list when it is gone. `finalize` and `replace_own` hash the temp file before publishing.
  - Only a **damaged list that cannot be backed up** still stops a save, and before the file is published.
  - **`replace_original`** ("Save to original"; steps in its docstring): the change log gets `staging` (the hidden file's name,
    before it exists; `changes()` leaves it out), `started` (backup, new version, both SHA-256), then `done` or `undone`. The
    backup, the new version and the log are flushed to the drive before the original is touched, and on Windows the last
    step is a single rename. If the app stops in between, `changes()` shows the `started` entry; the song can be missing
    only between "in the Recycle Bin" and "renamed". `sweep_workspaces` (v.8.10.0) removes the hidden file and closes the
    entry a day later, only where the original is in place with the old or the new contents. It never puts a file back by
    itself. The original is looked at once more after `started` is written, and again in the bin: if another program saved it
    in that moment, that version goes back and nothing is replaced. If a put-back fails too, the hidden new version stays, so
    `lost_originals` tells the user at every start. Entries whose `path` is missing are the ones to tell the user about.
- `current_guard()`: one guard per output folder (cached by normalized path).

### `core/programs.py` (V7.3)
- `NEEDED = ('ffmpeg', 'ffprobe', 'yt-dlp', 'deno')`; `folder()` = `programs` next to settings.json (follows
  `AUDIO_MULTITOOL_CONFIG`, so tests use their own); `file_name(name)` (`.exe` on Windows); `installed(name)` (the app's
  copy, if it may be started); `find(name)` (`proc.exe` without raising); `missing(names=NEEDED)`. Fast, no Qt.
- v.8.10.0, yt-dlp's age: `age_days('2026.08.01')` (None for a version that is no date), `age_text(days)` ("4 months old"),
  `OLD_DAYS`; `note_version(name, version)` / `seen_version(name)`: the version last seen for the copy in use (setting
  `program_versions`, with the file's path, time and size, so it is forgotten when the file changes). A page can ask
  `age_days(seen_version('yt-dlp'))` on the window's thread: nothing is started.

### `core/proc.py`
- `TOOLS = ('ffmpeg', 'ffprobe', 'yt-dlp')` (the ones with a path box in Settings).
- `exe(name)`: Settings path if set (must exist), else the app's programs folder (`programs.installed`, V7.3), else
  `shutil.which` (cached per PATH; re-checked if the file disappeared). Raises `ToolMissing` with a helpful message.
  `_env()` puts the programs folder first on the PATH of every program the app starts (yt-dlp finds deno there).
- `run(args, cancel=, timeout=, check=, text=True)`: run to completion; UTF-8 decode
  (`text=False`: stdout stays bytes, e.g. raw PCM from ffmpeg); `ProcessFailed` with the last
  lines of stderr.
- `stream(args, on_stdout=, on_stderr=, cancel=, cwd=)`: line-by-line callbacks (stderr on a
  helper thread); returns exit code; `Cancelled` if cancelled.
- `stream_bytes(args, on_chunk, on_stderr=, cancel=, chunk_size=65536)`: the same for raw binary
  stdout (the Player's decoded audio): `on_chunk(bytes)` with chunks of any length (not aligned to
  audio frames; `read1`). `on_chunk` may block (the program then waits on the full pipe); if it
  raises, the program is killed and the exception passes on.
- `feed(args, chunks, on_stderr=, cancel=)` (v.9.1.0): the other way round, writes pieces of bytes to a program's stdin (a DJ set into FFmpeg); the program
  sets the pace. A source that is a generator is closed before this returns or raises, so nothing it opened (the songs' decoders) goes on.
- Always: no shell, `PYTHONUTF8=1`, stdin closed, and `_POPEN_EXTRA`: `CREATE_NO_WINDOW` on
  Windows, `start_new_session=True` on Mac (the program leads its own process group).
- **Windows job objects** (`core/winjob.py`, v.8.10.0): each program started by `run`/`stream`/`stream_bytes` gets a job of its
  own with "kill on close" (started paused, put in the job, then resumed, so nothing it starts can be outside). Windows ends it
  and what it started when the app goes away for any reason. When a program ends normally the limit is lifted first, so what
  it left running on purpose (yt-dlp's update leaves a command that deletes the old copy) is not touched. The app itself is in
  no job: the update helper and a restarted copy (`app/launch.py`, `app/update/swap.py`, their own `Popen`) outlive it. If Windows
  refuses a job, programs run without one. On the Mac programs still run on after a force-quit.
- `CancelToken`: shared by a job and its processes; `cancel()` kills every attached process
  tree (the job object on Windows, `taskkill /T /F` for a program without one, `os.killpg(SIGKILL)` on Mac),
  `check()` raises `Cancelled`. `cancel()` never waits (v.8.10.0; the window's thread calls it): `taskkill`, ~0.3 s a program,
  runs on non-daemon threads, so the app ends only when they are done. A program that starts meanwhile is ended by `attach`.
- `version(name)`: first line of `-version`/`--version` (shortened for ffmpeg).

### `core/applog.py` (v.8.10.0): the log on disk
- `activity.log` next to settings.json: every log line with date and time; at 1 MB it becomes `activity.old.log`. Started
  only by `app.main` (`start_log`), so tests and the command line write nothing. `write()` returns at once; a thread writes,
  and a locked file is tried again later. `file()` flushes and gives the path (Open file); `stop()` ends it (`app.main.leave`).
- `crash.log` beside it: `faulthandler`'s file (hard crashes); normally empty, its content is copied into the log at the
  next start.

### `core/jobs.py`
See section 9. `Job(title, tool, fn, ask_before_close=True)`, states
`Queued/Running/Done/Failed/Cancelled`; `JobManager.submit(...)`, `active(tool)`,
`cancel_all()`, `clear_finished()`, `stop(seconds, longer, busy)` (closing: cancel, wait, start nothing new; the jobs'
signals are off from then on, so no late answer opens a box). v.8.10.0: once every `finished` handler has run, a job's `fn`
and `result` are dropped (read `job.result` in the handler, not later; v.8.13.3: asked for by the signal `told`, sent after
`finished`, so it always comes last), and only the newest `KEPT_JOBS` (200) finished
jobs stay in the list (`removed` tells Activity). V4.1: a job keeps its last `KEPT_LINES` (500) log lines (`job.lines()`, thread-safe) and
`job.problem`, the `MultitoolError` it failed with, for its Details window.

### `core/playlist.py` (v.8.10.0)
Playlist files, no Qt, for any page with a list of songs. `read(path)` → `Found(files, missing, web)` + `notes(name)`: `.m3u8` /
`.m3u`, relative or full paths, `file://`, UTF-8 (with or without a BOM), UTF-16, else the computer's old letter set; accents
in two parts and `%20` are tried when the name as written is not there. Web addresses and network folders on a server
outside the home network (a name with a dot, a public number) are counted and **never looked up**: Windows would send
that server the sign-in name. `save(guard, name, songs)` writes `Playlists\<name>.m3u8` through `OutputGuard` (full paths,
UTF-8, LF, "name (1)" when taken).

### `core/parallel.py`
- `auto_files()` = half the CPU threads, 2–8. `file_workers()` / `download_workers()` read
  Settings (0 = automatic). `MAX_WORKERS = 32`.
- `run_all(fn, items, workers, cancel)`: thread pool, at most `workers` at a time; returns
  one outcome per item **in order**: the result, the `MultitoolError` it raised, a `FileProblem`
  for any OSError (disk full, access denied, drive unplugged…; one without its own words is also logged in full,
  v.8.10.0), or `NOT_RUN` (cancelled before starting). Any other exception is re-raised after the running items finish. `workers == 1` is
  a plain loop.
- `Progress(total, report)`: overall % from per-item %.
- `NameOrder(names)`: same-named outputs are published in list order (`song.flac`,
  `song (1).flac`) no matter which finishes first: `with order.turn(i): ...`, `order.finish(i)`.

### `core/links.py` (v.8.10.0)
`find(text)` takes the web links out of pasted or dropped text (chats, Markdown, quotes, known sites without `https://`) and names
the lines without one; `same(link)` is equal for links to the same thing (`youtu.be/X` and `watch?v=X`). Used by Download and
by text dropped on the window.

### `core/media.py` (ffprobe, read-only)
`MEDIA_EXTENSIONS`, `VIDEO_CONTAINERS` and `AUDIO_EXTENSIONS` (V5.1: media minus video containers; what "Open with" offers) and `collect(paths)` (files as given + media files inside folders,
recursively, no duplicates, used by Convert, BPM & Key and Player). `folder_files(path, suffixes)` (v.8.6.1, used by
both collectors) walks a folder with `os.scandir` from the folder resolved once and joins the names (resolving every file
was ~70 % of the time on Windows: 2,000 files 716 → 50 ms); only a file that is itself a link is resolved on its own,
linked folders are not entered (as `rglob`).
`probe`, `audio_streams`, `first_audio`, `cover_streams`, `duration`,
`stated_length(path, stream_index)` (the length the file *says* it has; `None` when ffprobe only
estimated it from the bitrate, as for raw ADTS AAC or an MP3 without a length header),
`probe_source(path) → SourceProbe` (v.8.6.1: `probe` at `-v warning`, so `SourceProbe.stated_length` gives the same answer
as `stated_length` without another run; `current(path)` = size and change time unchanged since it was read),
`decoded_samples` (sums only the first CSV value per frame: ffprobe appends side data such as
`AVReplayGain`, which made every file with ReplayGain tags fail before V3.2),
`decoded_audio(path) → (samples, stream)` (v.8.6.1: the full decode and the first audio stream's codec, rate and channels in
one ffprobe run; fails like `probe` + `decoded_samples` would),
`packet_fingerprint` (SHA-256 of the compressed packets of every audio track), `audio_fingerprint` (for MP3: hash of every
byte that is not proven to be a tag; otherwise the packet fingerprint, for AAC, FLAC, WAV, AIFF and WavPack together with
that hash; the contents decide which, not the file name, v.8.10.0). Used to **prove tag edits didn't touch the audio**.
`Places` (v.8.10.0): files found again by their place ("Maße.mp3" and "Masse.mp3" are two; other capitals are the same file
where the drive says so). Every "already in the list" uses it.
`container(path)` (v.8.10.0): what a file really is from its first bytes ('mp3', 'aac', 'flac', 'wav', 'aiff', 'ogg',
'mp4', 'wma'; None = the name decides). `ape_region(path)`: where an MP3's APEv2 tag is.

### `core/soundbytes.py` (v.8.10.0, no Qt)
Which bytes of a file are tags. A damaged or odd tag can claim a size that reaches into the sound; mutagen then writes over
it, and a check that skips "the tag" sees nothing. So: `layout(path) → Layout(sound, ape, ape_readable, doubts)`. A region is
left out of the sound only when it is **proven** to be a tag (its frames, items or blocks fill it exactly, the rest is zeros,
no run of MPEG frames in it); everything else is sound. `doubts` names the tags that could not be proven, and
`tags.write_tags` refuses such a file before it opens it (`TAGS_MAY_BE_SOUND`). An ID3v1 tag with a few control characters
in its text is proven by what is before it: frames, or an APEv2 tag, that end exactly there. Leftovers of an older tag after the last
frame are accepted only if the sound goes on right behind the tag and no frame in them leads there. `digest` is the hash,
`stored_id3` the ID3 frames as stored (also those mutagen drops silently), `iff_chunks` the chunks of WAV and AIFF.
**A new format or a new tag must be added here first.**

### `core/folders.py` and `core/foldertree.py`

The media and Library collectors can record the added directory that supplied each resolved file
in `folder_of`. This records the first input that supplied the file, including files reached through
a link. `group_by_folder` uses those records to group songs for display. Convert, BPM & Key and Player
use `FolderTree`, a `QTreeWidget` with collapsed folder rows and child song rows. Each song row carries
its page's corresponding object, so selecting a folder can act on all its songs and sorting can move
rows without changing which song a row represents. In the Player, each run of tracks from an imported root has its own directory tree. PlayerTab builds the rows from the track paths, restores expanded directories on redraw, and marks every ancestor of the playing song. Since V6.2 songs added at the end of the queue (`Queue.add`) get their rows from `_append_rows` instead of a full `_refill`: both use `_add_rows`, which carries on from `_tail` (the folder of the last song shown and that run's folder rows), so the rows are exactly those a redraw makes (a test compares them). Since v.8.6.1 (speed round) `_show_added` compares the queue before and after: songs that went in at the end (also play-now and late songs of an opened selection, when they land there) are appended; songs put anywhere else, removing and clearing redraw. Adding 10 songs to 2,000: 4 ms (was 60); to 5,000: 9 ms (was 149). **`FolderTree.adding()`** (v.8.6.1, a context manager): rows made inside it are built off the list and go in with one `addChildren` per folder row (or the top) they join, and each folder row's title is written once at the end; the rows, order and titles are those made one by one (`tests/test_folders.py`). `GroupItem` works out its folder title once. The Player's `_add_rows` uses it and finds a song's folder row once per directory (`by_directory` in `_tail`); together a 2,000-song redraw went from ~450 ms to ~115 ms on Windows. Folder counts and selection include all descendant songs. The queue remains the source of playback order. Library & Tags uses its own model for sorting and reordering.

### `core/encode.py` (FFmpeg engine)
- `PRESETS` (MP3, AAC/M4A, FLAC, WAV/PCM, ALAC/M4A, Ogg, Opus, AIFF, WavPack…:
  encoder, muxer, extension), `QUALITY` ranges, `BITRATE` encoders, `LOSSLESS`, `UNSAFE`
  muxers (never offered), `COVER_MUXERS`, `MUXER_ARGS` (AIFF needs `-write_id3v2 1` for its tags and cover).
- `file_tags_from`: Ogg/Opus keep their tags on the audio stream, everything else on the file.
- `Engine(ffmpeg, ffprobe)`: `discover()` lists encoders/muxers/decoders from ffmpeg;
  `presets()`, `encoder_help()`, `validate(settings)`, `convert(...)` (workspace → ffmpeg →
  checks → `finalize`, with `publish()` for `NameOrder`).
- `convert` callbacks: `notice(text)` for things worth knowing (cover dropped, sample-rate change,
  a real **bit-depth** change of lossless/PCM audio via `bit_depth`; the old "Sample format: s16 →
  fltp" note is gone, it was only how lossy encoders work internally) and `warning(text)` for a
  result that may be wrong but is kept. After converting, the output's decoded length is compared
  with the source's stated length; if it is more than `SHORTER_TOLERANCE` (0.5 s) shorter:
  "Output is X s shorter than the original; the source file may be damaged." (V3.1)
- **Program runs per file (v.8.6.1):** 4 instead of 7. The source probe (`media.probe_source`) also gives the stated length;
  `convert(probed=…)` reuses the probe Convert made when the file was added while `SourceProbe.current` holds (else it reads
  the file again); the result is read back and decoded whole in one run (`media.decoded_audio`; with no stated length it is
  only probed, as before). The trial encode
  is gone since v.8.6.2: every check is made on the finished file.
- **Limits (v.8.10.0):** `pcm_bytes` works out a WAV/AIFF's size before the work: over ~4 GB a WAV is written as RF64
  (`-rf64 auto`, only then: it leaves a placeholder in smaller files) with a note, an AIFF is refused. `drive_problem` turns
  FFmpeg's "No space left on device" / "Permission denied" into the app's own texts, before any retry without the cover.
  Chapters are kept in MP3, M4A, AIFF and Opus; elsewhere there is a note (`CHAPTER_MUXERS`, `tagcopy.keeps_chapters`).
- `EncodeSettings` dataclass (`keep_depth`: WAV/AIFF in the source's own bit depth, chosen per file); `run_ffmpeg(args, duration, progress, log, cancel)` parses
  `-progress` output into percentages.

### `core/tagcopy.py` (tags across file types, v.8.10.0)
- `read(path, info, stream) → Tags`: the source's tags under neutral names (`fields` = `tags.FIELDS`, `more` = the table
  `MORE`: composer, label, ISRC, remixer, lyrics, sort names…, `custom` = free-text tags by their own name, `pictures`,
  `other` = what only that family holds, by friendly name). Files mutagen can't open (videos) or whose tag is damaged:
  ffprobe's list, through the same names. Never raises for a bad tag. **Text that cannot be read** (not Unicode, a frame in
  the wrong encoding) goes into no field: `odd` names it and `raw` keeps its bytes (`tags.StoredText` for FLAC, Ogg, Opus).
  The same family gets the bytes as they are, and so do a WAV's and AIFF's old text chunks; elsewhere it counts as not kept,
  and FFmpeg may not copy it either (`Engine.convert`: `-map_metadata -1`).
- `write(path, tags, muxer) → names not kept`: over what FFmpeg wrote into the finished temporary file. **Same family**
  (ID3: MP3, WAV, AIFF; MP4; Vorbis: FLAC, Ogg, Opus; APE: WavPack; ASF): every tag as it is (POPM, Serato's GEOB…), except
  what describes the old encoding (`_FRAMES_OF_THE_FILE`, iTunSMPB). **Other family:** written under that family's own names.
  New ID3 tags are v2.3; a copied one keeps its version, frames as stored and unknown frames too. Uses the functions of
  `core/tags.py` (`_open`, `_raw_id3`, `_convert_id3`, `_contents`, `_lost`). The result is read back and compared, unknown
  tags included; what is missing or different is returned.
- `Engine.convert` reads before and writes after the encode, fingerprints the audio before and after, then runs its usual
  checks on the tagged file. Losses are a note ("Not kept: rating, Serato data…"). "Convert next to originals" then does
  **not replace the original**: the new file goes beside it as "name (1)" and one warning says what it lacks
  (`ENCODE_NOT_REPLACED`). That also counts what an original holds beside sound and tags: a video, more audio tracks,
  subtitles (`other_tracks`), a WAV's or AIFF's loop points, cue points, recorder's notes and other programs' chunks
  (`lost_chunks`, from `soundbytes.extra_chunks`; also in RF64 files, empty ones do not count), a FLAC's application block,
  and what only a second tag says (APE in an MP3, ID3 around a FLAC: `SECOND_TAG`). In a new file elsewhere only lost loop and cue
  points are worth a note. A result that is too short, or FFmpeg saying it could not read a part (`_UNREADABLE`), keeps the
  original in its place too. FFmpeg's own copy (`-map_metadata`, first cover) is the fallback for containers `write` doesn't handle.
- A tagged file costs two more short ffprobe runs than before; an untagged one none.

### `core/tags.py` (mutagen)
- One field table for all formats: `FIELDS` = title, artist, album, album_artist, track,
  disc, date, genre, comment, bpm, key, explicit (+ cover handled separately).
- **BPM and key (v.8.10.0):** ID3 `TBPM`/`TKEY`, MP4 `tmpo` (whole numbers only: 127.5 → 128) and
  `----:com.apple.iTunes:initialkey`, Vorbis `BPM`/`INITIALKEY`, ASF `WM/BeatsPerMinute`/`WM/InitialKey`. Also read (never
  written) from `TXXX:BPM`, `TXXX:INITIALKEY` and Vorbis `TBPM`, `TKEY`, `KEY`, which older conversions left. `bpm_text`
  is the one way a tempo is written ("127.5", never "127.50"); `bpm_number` / `whole_bpm` for comparing and rounding.
- Format families: **ID3** (MP3, WAV, AIFF, ADTS AAC), **MP4** atoms (M4A/MP4/M4B),
  **Vorbis comments** (FLAC, Ogg, Opus), **ASF** (WMA), **APEv2** (WavPack, v.8.10.0). Plus old WAV `LIST/INFO` and AIFF
  `NAME/AUTH/ANNO` text chunks (`read_legacy_text`, `strip_legacy_text`).
- `KEEP`: sentinel meaning "leave unchanged" (survives copy/deepcopy/pickle as the same object).
- `read_tags(path) → TagInfo` (fields, cover count, format, `can_explicit`…), `read_cover`.
- `write_tags(path, guard, changes, cover=KEEP|None|FrontCover|bytes, clear_all=)`: only allowed on files
  inside the output folder (`guard.check`). Empty value = remove that tag. A `FrontCover` (every new or cropped cover in
  Library) replaces the front cover only (`_old_front`), so a back cover and booklet pages stay; plain bytes (exports,
  downloads: new files with one cover) replace all pictures.
- `expected_fields` / `same_fields`: used to verify a write (track numbers and tempos compared as numbers, a tempo rounded by
  M4A counts as the same; several artists one by one).
- **Nothing the user didn't edit disappears (v.8.10.0).** ID3 tags are edited with their frames exactly as stored
  (`_raw_id3`, mutagen's `translate=False`): v2.3 stays v2.3 with its sort orders, mood, RVA2, release dates… (mutagen's own
  `update_to_v23` deletes those). Only v2.2 and brand-new tags are converted (`_convert_id3`, to v2.3; frames v2.3 has no
  name for become PRIV frames). After every write, in every format, `_refuse_losses` reads the file again and compares
  **all** its tags, also unknown ones, with what should be there; a difference is a `TagError` and nothing is saved.
  **Text that cannot be read stays (v.8.10.0):** ID3 frames mutagen drops are carried over byte for byte
  (`_unreadable_frames`), and go only when that field is edited or with Clear all. FLAC/Ogg/Opus text that is not Unicode
  cannot be kept by mutagen, so such a file is refused (`_refuse_odd_text`) unless Clear all is on.
- **Several values (v.8.10.0):** shown as `A; B`. ID3v2.3 is saved with `v23_sep=None`, so they stay separate. When artist,
  album artist or genre held several values, an edit is split at `;` again (`_values`); one value stays one text.
- **The contents decide, not the name (v.8.10.0):** `_open` picks the reader by `media.container`, so an M4A named .mp3 can
  be tagged. Any error mutagen raises on a damaged file becomes a `TagError` naming it (`_damage_explained`).
- **Comment:** COMM with no description, English first; without one, ffmpeg's `TXXX:comment` (what yt-dlp's MP3s have). In
  FLAC/Ogg/Opus a DESCRIPTION beside a COMMENT is a tag of its own and is kept.
- **WAV/AIFF text chunks:** folded into ID3 on the first edit. Entries ID3 cannot hold (year "unknown", genre "12"), that
  say something else than ID3, that are in another alphabet than Unicode or Western (only guessed at), or that the app does
  not know (copyright, engineer) stay in the chunk; an edited field takes away only the text that was shown for it. A WAV cut off while
  recording first gets correct sizes in its headers (`_mend_cut_off`; only in the copy, the sound is not touched).
- **APEv2** (`APE_KEYS`): WavPack's own tags, edited like any other. In an MP3 it is a second tag, used for fields ID3 leaves empty; an edit also changes the APE items that exist, and copies
  its other fields into ID3; ReplayGain/mp3gain items stay; Clear all removes the whole tag.
- `other_tags(path)` (V3.2): friendly names of the tags in a file **outside** `FIELDS` and the
  cover (lyrics, composer, ReplayGain, ISRC, sort order, TXXX descriptions…), alphabetical,
  each once. `_OTHER_NAMES` maps common keys of every format to one name; `_TECHNICAL` (encoder,
  gapless info, store IDs…) is never listed. Used by the exports' "Not carried over" note.
- Explicit: iTunes advisory: the `rtng` atom in MP4, `TXXX:ITUNESADVISORY` in ID3, `ITUNESADVISORY` in
  Vorbis/ASF (1 = explicit, 2 = clean). `EXPLICIT_VALUES =
  ('', 'Explicit', 'Clean')`.

### `core/intake.py` (v.8.10.0): around adding files
`not_added(job)` (cancelled, or failed with the reason) for the status line; `show_skipped(page, skipped)` names the files left
out (40 at most, then "…and N more") in a box that nothing waits for. Library & Tags, Convert and BPM & Key.

### `core/tagsave.py` (v.8.10.0): one song's edited tags saved with every check
`save_song(path, changes, guard, …) → Saved`: works on a copy, compares the tags, covers and sound of that copy before and
after, then publishes it: a new file in Tagged, the app's own file in place, or (`to_original=True`) the original through
`OutputGuard.replace_original`. A song saved before stands for its copy in Tagged, so "Save to original" writes that copy;
`Saved.own` says so, and both pages name it before (the question) and after (status, row). `check(before)` gets the tags as they are now and may raise to refuse the song. Used by
Library & Tags (`logic.save_track`) and BPM & Key (`tagging.save_one`).

### `core/net.py` (v.8.26.0)
`opener(context).open(Request(url, agent=, cancel=), timeout=)`: urllib with its own way to connect. Python tries a site's
addresses one after another, each for the whole time limit (IPv6 that leads nowhere: a minute per connection, six connections
for ffmpeg). Here they race as in RFC 8305: the next address starts 250 ms after the last, or at once when that one failed, the
two kinds in turn, first one that connects wins. `timeout` is the limit for the look-up and all addresses together, then for a
silence. `cancel.check()` is asked every 0.1 s in every phase; the name look-up cannot be stopped, so it runs on a thread that
nobody waits for any more. The certificate is checked against the name, as always. Used by `app.setup.install.Web` (also the
app's own updates) and the cover pictures of Download. yt-dlp and ffmpeg are programs of their own and connect their own way.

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
switching pages. Tools never import the Player; only the Bus connects them. v.8.26.0: `play_in_order(paths)` / `Bus.play_set` for a DJ
set (`window.route_set` → the Player's `play_set`): exactly this order, also with shuffle on.
v.8.44.0: `playing` / `say_playing` (the Player's song, for lists elsewhere) and `set_deck` (the player of a DJ set while one plays: the media keys
then work it, `tools/player/mediakeys.py`).

### `core/sendto.py` (v.8.10.0): "Send to ▸" in the lists' right-click menus
`add_send_menu(menu, bus, here, send)` adds the submenu (BPM & Key, Convert, Library & Tags, without the page's own tool `here`
and without a tool that did not load: `bus.offers` = `window.takes_files`, which builds no waiting page) and calls
`send(target)`. The page picks its files and answers with `send_files(bus, target, paths)`: the sentence for its status line
(sent, the busy tool's answer, files not found, then the page's own `note`). In Library & Tags, BPM & Key and the Player: the
selected songs; in Download and Convert: the finished files of the selected rows.

### `core/widgets.py`
`label(text, role, wrap)`, `heading`, `button(text, slot, role, tip)`, `panel`, `page(widget)`
(marks a page for the background), `set_role` (change style role at runtime and re-polish),
`confirm` / `info` / `error` message boxes,
`style_table` (also styles trees with `RowDelegate`; gives the list a new header, so call it before setting up columns),
v.8.10.0: **`ListHeader`** (that header: its words stand on the right over columns of right-aligned numbers, named by
`Columns(right=…)` or noticed at the first row), `CELL_PAD` (`core/style.py` draws every list cell's words 8 px in from
both sides, under the header's; a delegate that places something by itself must count it in, as `tools/player/levels.py`
does), `status_width(view, words)` (a Status column's width for the longest of its words), `BOX_SIGNS` (the app's signs on
every `QMessageBox`, also handed out by `core/style.py`) and `box_icon`, `confirm(…, yes='Change 2 files', no='')` (a key
named after what it does), `ICON_GAP` (room between a button's icon and its words); `EmptyHint` (grey text over an empty table), `Segmented` (joined toggle
buttons, e.g. Audio | Video), `glyph_icon` (icon from the Windows icon font, else drawn by `core.icons`), `CellProgress`.
v.8.2.0: **`fade_new_rows(view)`** (one `RowFadeIn` per list, found by its object name): on the model's `rowsInserted`
it follows up to `ROW_FADE_MAX` (60) new rows as `QPersistentModelIndex`es and runs `motion.tween(fade, 'rows', …,
200 ms)`; a `_RowVeil` child of the viewport (mouse goes through) paints each new row's band in the list's background
colour with alpha 1 − shown, kept on top of cell widgets made during the fade (a `ChildAdded` filter). Rows arriving
mid-fade restart it, the earlier rows carrying on from where they were. Skipped while the list is hidden, with motion
off and for `ROW_FADE_QUIET` (2 s) after `core.widgets` was imported (start-up); the layer is deleted at the end.
v.8.1.0: **`Switch(text, checked, parent, tip)`**, an on/off switch (`QAbstractButton`, checkable) painted with
`QPainter`: 38 × 20 track, 12 px thumb that slides in 150 ms through `motion.tween(self, 'thumb', …)` (jumps while hidden
or with motion off), hover brightens it, no focus outline, optional text to its
right that is also its accessible name; `thumb_position()` for tests.
v.8.1.0 (redesign step 4): **`SettingRow(title, note, *controls, buddy=, sub=)`**: title, dim notes (`add_note`; an
existing label keeps its role), controls on the right (`add`), full-width widgets under it (`add_below`); `sub=True`
indents it inside a fold-out. **`FoldRow`**: a row whose `body` (rows in `body_layout`) opens by height over 200 ms
(`motion.tween(self, 'reveal', …)`) when the row is clicked anywhere or its › (`FoldButton`) is pressed; closed at the
start. **`SettingGroup(title)`**: heading + one frame (`QFrame#SettingGroup`); `line_up()` sets each shown row's `place`
property (first/mid/last/only: the thin line above and the rounded hover corners). Not `pos`: that is Qt's own position
property and silently ignores a text value.
V3.3: `add_shortcut(parent, 'Ctrl+…', slot, shown_on=button, what='')` (`what`, v.8.10.0: its words in F1's list, kept as
the shortcut's `whatsThis`; without it the button's name; `tests/test_keys_window.py` fails for a shortcut with neither;
a `QShortcut` that only works while
`parent` is visible, so every page can own the same key; adds "Shortcut: ⌘O"/"Ctrl+O" to the
button's tooltip), `shortcut_text(keys)` (native spelling), `header_width(header, column)` (header
text width + `HEADER_ROOM`, used so fixed Library columns never cut their header off).
V4.0 (keyboard): `tab_focus(widget)` (focus policy `TabFocus`: reachable with Tab, not by a mouse click; `button()`,
`Segmented`, the sidebar and Activity's Cancel buttons use it, so a click leaves the keyboard where it was; no focus outline is drawn since v.8.35.3) and **`keeps_key(widget, key)` + `_KeyGuard`**. Qt offers a key to the window's shortcuts *before* the
focused control sees it, so a plain-key shortcut (Space, Left, Right, as in the Player) used to take those keys from
buttons, sliders, tab bars and folder rows. `add_shortcut` with an unmodified key creates one `_KeyGuard`
filter (v.8.6.1: no longer application-wide; `watch` puts it on every window that gets the focus and on the control that
has the keyboard focus, moving with it, because an application filter put every paint and mouse move of every widget
through Python) that answers Qt's "shortcut override" question with `keeps_key`: Space for a button or
drop-down, Left/Right for a slider, tab bar, button (they move the focus), or a tree's folder row (has children). A
button/drop-down only keeps keys when the window has `WA_KeyboardFocusChange` (focus by Tab); a button focused by a mouse
click or by the window opening does not, so Space still plays and pauses. Qt never clears that flag when the mouse is used
instead of the focus moving, so the same filter clears it on every mouse press. Text boxes already keep their keys through Qt's own rule. The same filter also runs `DoubleClickFilter` on the window's own mouse events (v.8.4.1): on some Windows computers every click arrived twice (two presses ~2 ms apart with a constant 2 px offset, two releases; found with a trace of `QEvent.MouseButtonPress` at the application level), and a press while the button is down, or a release while it is up, within 50 ms is dropped. The two copies carry times from two different clocks, so Qt no longer saw double-clicks (double-clicking a song did nothing): on a computer where an echo was dropped in the last 10 s, a press near the previous one within the system's double-click time is sent on as a `MouseButtonDblClick` instead. Only over a list, a text or a widget with the property `takes_double_click` (`_takes_double`, v.8.14.0): Qt does not pass on the release after a double-click press made this way, so on a button every second quick click was lost. Add new controls to `keeps_key` if a plain-key
shortcut would take a key they use.

V4.1 (UX-05): **`open_folder(path, parent)`** opens an existing folder; **`show_file(path, parent)`** shows a file selected
(a folder is opened). Neither ever creates anything (before, `show_in_explorer` made any missing path as a folder, so a
deleted `song.mp3` became an empty folder of that name). A missing path gets `_say_missing`: a message box that does not
wait, "“song.mp3” was moved or deleted…", with **Open containing folder** only when that folder exists (`missing_text`). A
tool that wants a standard output folder opened even while it is empty asks for `guard.folder(...)`, which the guard makes
inside the output root. `_launch` / `_file_manager` hold the Explorer/Finder commands (`explorer /select,` / `os.startfile`;
`open -R` / `open`). `keep_until_closed(window)` keeps a window opened with `open()` alive when it has no parent.

### `core/buttonlayout.py` (v.8.16.0): where a list page puts its buttons

Settings → Look → Button layout (`app/layout_rows.py`) offers each page of `core.settings.BUTTON_LAYOUTS` its layouts; the choice is in
the section `button_layout` (page → `classic`, `top`, `side`, `minimal`, for the Player also `bottom`; anything else means Classic). A page makes its buttons
without placing them, says what each is for (`Groups`: add, edit, results, own, finish with the main button last, `needed` =
those that show only when needed, like Cancel) and makes one `ButtonLayout`, which fills the page's rows and changes them as
soon as the setting does.

- Buttons are **moved, never made twice**: enabled, hidden and words are the page's business and count in every layout.
  Minimal's hidden ones wait in `drawer`; a line of the "…" menu, or of the right-click menu (`add_lines`), clicks its button.
- **Top bar:** `FlowRow.fill(..., together=[Cancel])` sends the whole right part to a second line when one is too narrow, and
  counts Cancel while it is hidden, so nothing jumps when it shows. `OneLine` shortens words first. New words for a button go
  through `ButtonLayout.say`, then `fit`.
- **Side column** needs `PAGE_ROOM` px beside it and its full height; else Classic shows and the choice stays saved. Room is
  measured on the page, never on something inside a scroll area (its scroll bar would change the answer, for ever).
- **What need not be a button:** a drop-down with its name (BPM range) stands in `own` and in `choices` (widget → its box); Minimal
  shows it as a submenu with a mark at the choice in use. A `MenuButton` is a submenu with the same lines; a button that makes its
  menu anew each time (Library's Columns…) says how in `menus`. A button that stays down (Reorder) is a line with a mark.
- **`fixed`** (Download's format and options, v.8.17.0) is what to make: it always stays over the list. Such a page has no Add button; in
  Classic its main button is in that same row, and in Top bar the actions keep together on the right (three lines otherwise).
- **Emptying a layout:** always `core.widgets.empty_layout`, never `takeAt` in a loop: PySide keeps the old item alive, and the
  widget's next place then works with its old size (parts cut off, gaps).
- **`help`** (BPM & Key's *How DJ sets work*, v.8.41.0) stands before `own` and is the first to give up its words. It never costs the side column: in a
  window too low for one more button it stands over the list. `spots(...)`: where a button is now, for the guided tours.
- **`one_line`** (DJ sets, v.8.42.0): the status stands beside the lower buttons in every layout, with `STATUS_ROOM` px before they keep their words.
- **`aside`** (Library's *Keep folders in Tagged*) stands beside the status, in `status_row`, and is a line of the menu in Minimal.
- **A Classic page with many buttons** (Library) says what gives way in a narrow window in `narrow_top` and `narrow_foot`; the
  layout then owns those `OneLine`s (`buttons.narrow`), because the buttons leave their rows in the other layouts. `scrolls=True`:
  the upper row is in a scroll area, whose bar always has its room kept free (`core.narrow.SCROLL_BAR`).
- A page that fits itself to its width measures what the column leaves (Library: its scroll area), not the page.
- **Nothing jumps when songs are selected:** `longest` is the main button's longest words; the column's width and the Top bar's
  shortening always count with them (`FlowRow.spare`: only on the main button's side). In a narrow Top bar `plain` (buttons whose
  icon says enough) lose their words first, then `short` gives others shorter ones, and only then do icons stand alone.
- The status label's size policy is changed, never saved and put back: an empty label does not say "higher when narrower" yet.
- Moving a widget hides it, so `arrange` shows it again before anything is measured; `put_away` tells "hidden by the page"
  from "only just moved". The Tab key's order is the same in every layout.
- **The four cards** (`app/layoutcards.py`, v.8.30.0; until then a drop-down "Use for all pages") write every page's own choice (`everywhere`:
  Classic where the layout is not offered); nothing else is saved. While the pages differ (also with the Player on Bottom bar, which has no
  card) none is marked. `paint_layout` draws the pictures from tables of places in a page of 160 x 100: `LIST_PAGE`, and `DOWNLOAD` and
  `PLAYER` for the two pages that look different. A layout that changes there changes its row in the table too.
- A new page: add it to `BUTTON_LAYOUTS` and `LAYOUT_PAGES` (both languages); a sentence of its own under a layout in Settings:
  `LAYOUT_NOTES_OWN` (`page.layout`). Tests:
  `tools/converter/tests/test_button_layouts.py` (what all pages share), and the files of the same name in the other tools.
- The Player's page is built differently and has `tools/player/layouts.py`: `docs/tools.md` 8.5.

### `core/columns.py`
`Columns(view, names, …)` sets up every list's columns (the five tools' lists and Activity's): which are shown, their start
widths, and who gets the spare width. v.8.10.0: `weights={column: share}` divides the spare width unevenly (`share()`, no
Qt; a column never gets less than its width in `widths`, an identifying one never less than `min_identity`), again at every
change of the list's width or look; a width may be a function (`status_width(…)`, a Play button's size) when it depends on
the skin's letters. A width the person drags is theirs (`own`) while the other columns go on sharing. `aside={column: px}`:
hidden while the list is narrower, unless asked for in the menu. `sorts=True`: the sorted column is remembered; the page
sorts rows it adds itself (`LibraryTab._loaded`). `added`: columns new in a version stay hidden for someone who chose
before. Remembered in the tool's settings section: `hidden_columns`, `column_widths` (`{name: px}`), `kept_columns`,
`sorted_by` (`{column, down}`); damaged values are ignored; "Reset columns" forgets all four.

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

### `core/tidynames.py` (v.8.10.0)
The rules for names from the internet, without files or windows, shared by Download (`tools/downloader/tidy.py`) and
Library & Tags (Tidy names…): `clean_title`, `split_title`, `main_artist`, `without_topic`, `plain` (for comparing names), and
`WIDE` (yt-dlp's stand-ins for characters Windows does not allow). Tests: `tests/test_tidynames.py`.

### `core/album_form.py`
`CoverPicker`: preview + Choose/Remove; holds image bytes or None. Used by the album and
export popups. V4.5 (UX-19): a file that cannot be read or is not an image is refused with a message under the buttons
("… is not an image this app can use. The previous cover is still selected.") and the preview keeps showing the cover that is
really chosen. `square=True` (Spotify export) previews the centred square crop and says so ("Cropped to the centred square
(30 × 30 of 40 × 30)."; over `SQUARE_MAX` 1000 px also "made 1000 × 1000"). v.8.10.0: `set_square(on, limit)` changes that while the window is open (`limit` None: any size),
`size` is the preview's side in pixels. V4.0: the preview's accessible name follows the state ("<title>: no cover chosen", "cover chosen, 40 by 30
pixels", "that file is not an image"); the buttons say which cover they belong to.

### `core/theme.py`
See section 11.

### `core/style.py` (v.8.1.0, redesign step 1)
`AppStyle(QProxyStyle)` on top of Fusion, set once in `app/main.py`; the style sheet sits on top of it. It paints
`PE_IndicatorCheckBox` and `PE_IndicatorItemViewItemCheck` (`paint_check`: an 18 px outlined box that fills with the
main colour, `draw_mark` for the check mark, a short line for "some"). A `QCheckBox` animates: its state is kept in the
dynamic properties `check_target` / `check_shown`, and a change starts `motion.tween(box, 'check', …, 100 ms)`; the first
drawing, a hidden box or motion off jump to the end. The style sheet's `::indicator` rules give only the size, so Qt
leaves the drawing to this style (a colour there would take it back). `polish` marks each `QComboBox` and adds one
shared `_Opener` filter; at the list's first opening (mouse press or key) `round_popup` sets `ComboItems` (draws a check
beside the current item), makes Qt's popup window frameless, without the system shadow and see-through (so the style
sheet's 8 px corners are really round). **v.8.30.0:** `combobox-popup: 0` in the style sheet and `drop_from` put the list under its box, or
over it without room below, as wide as its longest item; `LIST_ROWS` rows before it scrolls. The shared `_Wheel` filter makes every
drop-down leave the wheel to the page (a number box follows it only with the focus, and the wheel no longer gives it that). Menus out
of a button open with `widgets.drop_menu`, which keeps them off the button the same way. Kept out on
purpose: `pixelMetric` (Python there cost ~25 ms at start-up: Qt asks thousands of times). Tests: `tests/test_controls.py`.
v.8.2.0: the shared `_HoverFade` filter also goes on every `QLineEdit`, `QComboBox` and `QAbstractSpinBox`
(`HOVER_FADES`; not the text box inside an editable drop-down or a number box), stepping `hin`/`hout` for their outline
(`theme.hover_steps`); it skips a box with its list open and ends at a press or `FocusIn`.
`round_tip`: Qt's tooltip window (`QTipLabel`, made new for each tooltip and polished in its constructor) gets
`WA_TranslucentBackground` and `NoDropShadowWindowHint`, so the style sheet's 6 px corners are really round.

---

## 5.1 More main flows (moved out of ARCHITECTURE.md section 5 on 15 December 2026, text unchanged)

- **Self-update (V7.45, packaged app only):** Settings → General → Updates → Check (GitHub's release list) → Update (a Job:
  download next to the app, SHA-256 from GitHub, unpack, test start of the new copy) → "Restart to finish?" → the app
  starts a helper script and quits; the helper swaps the folders, starts the new copy, waits for its confirmation and
  deletes the old copy, or puts it back. Details: `docs/packaging.md` section 3.2.
- **Sidebar playback:** `app/window.py` asks the Player for its optional `sidebar_panel()`. The sidebar and floating
  mini player share transport, seek, artwork and volume in `tools/player/compact.py`. The sidebar panel appears above
  Settings on other pages while playing or paused. The version is on the Settings button even if the Player fails.
  The bottom bar shows jobs, messages with a four-second accent dot, updates and Activity.
- **Status bar setting (redesign step 4):** `status_bar` in settings.json (default on). Off: `MainWindow.apply_status_bar`
  hides the bottom bar; each message the bar would announce (`BottomBar.announced`) pops up for 4 s in the window's
  bottom-right corner (`activity.MessagePopup`, with an Activity button). Ctrl+J (⌘J) opens and closes Activity either way.
- **Main window frame (v.8.3.0, v.8.3.2):** the page extends into the title area (`app/titlebar.py`); Windows draws its own
  caption buttons, F11 is fullscreen. Details: `docs/look-and-feel.md`.
- **Language (v.8.4.0):** setup's language step or Settings → General → Language saves `language`; widgets keep their
  texts, so a change needs a restart: **Restart now** (`MainWindow.restart_app`) closes as Quit does, stops the
  single-copy socket, starts a new copy (`launch.start_new_copy`) and quits. Details: `docs/translation.md`.
- **Mini player (V7.55; frameless with rounded corners since V7.65):** a parentless, always-on-top tool window (`tools/player/mini.py`) built at its first opening
  (Player button, Ctrl+Shift+M, tray menu). It only calls the page's methods and redraws from the page's `shown` /
  `position_shown` signals; `full_window_wanted` asks the window to come back on the Player page.

## 10.1 More data on disk (moved out of ARCHITECTURE.md section 10, text unchanged)

| What | Where |
|---|---|
| Launchers and icon | `Audio Multitool.lnk` + `assets\*.ico` (Windows) or `Audio Multitool.app` (Mac) in the project folder; `--desktop` adds one on the Desktop |
| Self-update | settings.json `update_checked` (last check, seconds since 1970) and `update_found` (newer release found); `update-running.json` (while the helper works) and `update-result.txt` (its report, deleted once shown) next to settings.json; `.Audio Multitool-update-…` next to the packaged app while updating (new copy, helper script, then the old copy; leftovers deleted after 10 min) |
| Log | `activity.log`, `activity.old.log` (1 MB each at most), `crash.log` and `start-error.log` (a start that failed) next to settings.json. They hold file names and folders and never leave the computer |
| Start with Windows | HKCU `Software\Microsoft\Windows\CurrentVersion\Run`, value `Audio Multitool` (Settings → Windows; off deletes it). `close_to_tray` in settings.json |
| "Open with" | Windows: HKCU `Software\Classes\AudioMultitool.AudioFile.1`, each extension's `OpenWithProgids`, `Software\AudioMultitool`, `RegisteredApplications` (Settings → Remove deletes them). Mac: Launch Services |
| One running copy | lock file + local socket `AudioMultitool-<user>` in the system temp folder |
