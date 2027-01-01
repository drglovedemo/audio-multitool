# Gotchas and lessons learned (section 16)

> "GitHub's Mac" and "GitHub's Windows" below are machines that ran the tests until 30 December 2026. Today nothing runs there
> ([packaging.md](packaging.md), 5.1).

> Moved out of ARCHITECTURE.md on 10 December 2026 to keep that file short. Section numbers are the old ones;
> the map of which file holds which section is at the end of ARCHITECTURE.md.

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
- **A fingerprint is only as good as what it leaves out** (v.8.10.0): skipping "the tag" by the size the tag claims hid sound
  that was written over. What is left out must be proven to be a tag (`core/soundbytes.py`).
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
- **Packaging** was declined at first, then done in V7.15 (`docs/packaging.md`): PyInstaller **one-folder** (one-file
  would unpack on every start and undo the start-up speed); Run tests can't work in a packaged build (no Python or test
  files), so each build is started once with a start-up check instead (`packager/check.py`). Tools are found by name at run time, so PyInstaller
  must be told about every module (`packager/recipe.app_modules`), or a tool silently goes missing from the build.
- **A Qt signal handler must not hold the last reference to the object that owns the sender** (V7.2). `Incoming`'s
  lambdas on each hand-over connection captured `self`; when a test's `Incoming` was otherwise gone, `deleteLater` on a
  closed connection released those lambdas → freed `Incoming` → deleted its server → deleted that same connection a
  second time, mid-destruction: a segmentation fault, seen once on GitHub's Mac (looked random), reproduced every time
  on Windows with a small script. Use `single.weakly(method)` (a weak reference) for handlers on objects the receiver
  owns, and test such crashes in a separate process so a returning bug fails one test, not the whole run.
- **Every widget gets a parent at once, also one that is not shown yet** (v.8.21.0). A widget only Python knows is deleted whenever
  Python's memory clean-up comes by. If that happens while Qt walks through all widgets (a new style sheet), Qt goes on with the
  deleted one: a segmentation fault, seen once on GitHub's Mac. The Player's side line had no parent in four of its five layouts since
  v.8.17.0. A small script crashes every time with such a widget and never with a parent. The app has one Player page for as long as it
  runs, so there it could not happen; `test_no_part_of_the_page_is_without_a_parent` looks after it.
- **Never delete a `Job` (or its window) while its thread may still send signals** (v.8.9.0). `Job.state` becomes Done a moment
  before `changed` and `finished` are emitted. A script that deletes the job manager at once crashes every time; waiting for
  the thread first never does. `conftest.py` now waits for these threads before the windows go. The app itself has the
  same moment only when it is closed while a job is just ending. This was **not** the cause of the Windows test run
  that died without a message on GitHub: that was the next point.
- **Never let Windows start a damaged `.exe`** (v.8.10.0). Given an `.exe` that is no Windows program (a cut-off download, a web
  page, a test's stand-in file), `CreateProcess` takes it for a 16-bit program and reports that to Microsoft first
  (`kernel32!Upload16BitUTCData`). That code is not safe on two threads: two such starts at the same moment, and Windows ends
  the whole process with `0xC0000409`, no traceback, no message. Settings checks ffmpeg, ffprobe and yt-dlp at once, so
  the app itself could vanish too. `core.proc` now looks at the file's "MZ"/"PE" marks and refuses it
  (`is_damaged_exe`). `SetErrorMode` only stops the "Unsupported 16-Bit Application" box, not the crash. Start programs through
  `core.proc`, never with `subprocess` directly.
- **A silent end is a clue, not a mystery**: Python's faulthandler (always on in pytest) reports ordinary crashes, so silence means
  a Windows "fail fast" (`0xC0000409`, also Qt's fatal messages under pytest-qt). Ask Windows for a crash dump and read it
  with `cdb`. A GitHub workflow shows every such code as "exit code 1", Git Bash as 127.
- **Announce a job before starting it** (v.8.10.0): `Installs.start` started the job and then emitted `changed`. A job that
  ended in between was never seen running, so Settings kept showing the old path (about 1 in 120 test runs).
- **Python versions differ in start-up speed** (V7.15, a Windows PC, fresh environments in the same folder): the source
  version opened its window ~0.25 s faster on 3.15 than on 3.14; that decided the pin (`.python-version`). Measure with
  `packager/check.py --times 5` before changing it.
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
  The same happens in every new window (the mini player's Previous button, V7.55) and when a window comes back after
  another of the app's windows had the focus (the main window after the mini player gave a page button a Tab-style
  focus): give the window itself the focus there too (`setFocus(Qt.FocusReason.OtherFocusReason)`).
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
- **Style-sheet properties must not reuse a Qt property's name** (v.8.1.0, redesign step 4): `setProperty('pos', 'first')`
  on a widget does nothing, because `pos` is the widget's own position (a `QPoint`), so a `[pos="first"]` rule never
  matched and the Settings rows lost their lines. The rows use `place` instead. Avoid `pos`, `size`, `width`, `height`,
  `visible`, `enabled`, `font`, `geometry`, `windowTitle` and other `QWidget` property names.
- **A list or table re-shows the widgets placed in its rows** (`setItemWidget` / `setIndexWidget`) every time it lays out its
  rows, so `setVisible(False)` on such a widget does not last (v.8.1.0: finished jobs in Activity kept their Cancel). Put
  the widget in a holder and hide the widget inside it (`ActivityPanel.cancel_button`, like the progress bar's holder).
- **An application-wide Python event filter costs a Python call for every event of every widget** (v.8.6.1, Windows:
  ~17,500 events while the window was built, ~150 ms per filter, and every paint and mouse move after). Watch only the
  window or widget concerned (`_KeyGuard.watch`: the windows plus the focused control); the Mac's open-file filter is
  installed on a Mac only.
- **`style().unpolish()` + `polish()` does not resize a frame whose style-sheet border changed**; only a `StyleChange`
  event makes a `QFrame` take the new border width into its size (`widgets._set_property` sends one). Pages used to be
  styled a second time when moved into the window, which hid this; since pages are built in place (v.8.6.1) a style
  property set after a widget was first styled needs that event.
- **Hidden screenshots still make sounds on Windows** (17 December 2026, speed round): `design/shots_qt.py` draws on the
  normal Windows platform (for real fonts), and there Qt's Windows plugin plays the Windows alert sound for every warning
  or information box a scene shows (`PlaySoundW` "SystemExclamation"/"SystemAsterisk") and for `QApplication.beep()`
  (`MessageBeep`). Taking many pictures made the PC ding every few seconds.
  `design/silent.py` `mute()` swallows those two calls in that process only (`tests/test_silent_shots.py`). Any new tool
  that shows widgets on the real platform must call it before `QApplication`; tests use `offscreen`, which is silent.
- **What makes the app itself ding on Windows, and what stops it** (v.8.22.0, `tests/test_no_alert_sounds.py`): `QAccessible.Event.Alert`
  (use `QAccessibleAnnouncementEvent`: `core.widgets.tell_reader`); a `QMessageBox` with a kind of icon other than Question
  (`core.style.hush` sets its sign as a plain picture); a click on a disabled window (`core/blocked.py`).
- **`QMessageBox.setCheckBox` does not keep the box alive for Python** (v.8.22.0): give it a parent and keep a name for it, else the
  first look at it crashes the app.
- **An opening list looked restless on Windows (v.8.35.1, v.8.35.2):** the offscreen platform never shows Windows' own effects (`Qt.UIEffect`), so a trace there missed
  the cause. Record such things with `perf/hidden_desktop.py`: the real Windows drawing on a desktop nobody sees.
- **Console windows on the screen while tests ran (1 January 2027):** the tests of the update and of the move started a stand-in for the app with the project's `python.exe`, a
  console program, the way the app is started: `DETACHED_PROCESS`, or `Start-Process` in a PowerShell script. Each start opened a window. An invisible desktop
  (`perf/hidden_desktop.py`) does not help: Windows hands new consoles to Windows Terminal, which opens on the real one. So: `CREATE_NO_WINDOW` for every start,
  never `DETACHED_PROCESS`, and `pythonw.exe` for what stands in for the app. `tests/test_windowless.py` checks every Python file for it.
- **A crash once in seventy runs (1 January 2027):** the tests on the Mac ended with a segmentation fault, and sixty runs after that did not. What found it: the crash report's list of loaded libraries
  (it is in the order of loading, so it says between which two tests the crash was), then a pytest plugin that made Python tidy up all the time and on a second thread, and the C stack that
  Python 3.15 prints on a Mac. Cause: Python starts its collector on whatever thread makes the next object. On a job's thread it deleted an event filter while Qt's event loop was calling it. It was
  as old as the app, on both systems. Since then `core/tidying.py` collects on the window's thread only, and `conftest.py` does the same after each test. Don't run a rare crash again until it is green:
  make it frequent.
