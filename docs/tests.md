# Tests (section 12)

> How the automatic tests work. Section numbers are the old ones from ARCHITECTURE.md. They run on the maintainer's computers before each release
> ("Where they run", below), never by themselves. What no test can judge: [release-checks.md](release-checks.md).

## 12. Tests

- Run: `python packager/run_tests.py` (all of them, in parts beside each other: a few minutes), `python -m pytest -q` (one after
  another), a subset: `python -m pytest -q tools/library/tests`, `--online` for real downloads. Or the app's Settings → Advanced.
- `pytest.ini`: `pythonpath = .`, `testpaths = tests tools`, `--import-mode=importlib`, no
  cache, `qt_api = pyside6`, markers `online` (skipped unless `--online`) and `gui`.
- `conftest.py`:
  - `QT_QPA_PLATFORM=offscreen`: windows are never shown; Qt tests simulate input without
    taking over the user's real mouse or keyboard.
  - **`isolated_settings` (autouse)**: every test gets its own settings file and output folder
    in `tmp_path`. Tests never touch the real settings or music.
  - `fixture_dir` (session; the `.ogg` falls back to ffmpeg's own `vorbis` encoder when `libvorbis` is missing, as on a Mac): tones in every format (mp3, m4a, flac, wav, ogg, opus, wma, aiff,
    aac) with tags, plus red.jpg / blue.png, generated with ffmpeg. `sources`: a private copy.
  - `samples`: copies of your own songs from a folder `audio-multitool-samples` next to the project folder
    (tests that need it are skipped if that folder doesn't exist).
  - `AUDIO_MULTITOOL_MOTION=off`: no animations, unless a test switches them on.
  - `snapshot(folder)`: hashes, used to prove sources were not changed.
  - `guard`: `current_guard()` for the isolated output folder.
- Tests need ffmpeg/ffprobe **and yt-dlp** on PATH (the download tests fake yt-dlp's output, but
  `build_command` still looks the program up). GUI tests use `qtbot` (pytest-qt).
- **The EQ's tests** (`tools/player/tests/test_eq.py`, phase 4) are pure numbers (made-up sine waves and noise, no
  sound card), at 44.1 and 48 kHz, mono and stereo: flat in = flat out (bit for bit); every band at ±6/±12 dB moves a
  sine at its frequency by exactly that (±0.2 dB) and leaves one four octaves away alone; chunked = whole (also across
  a slider change); a slider change makes no click (the high-frequency burst stays 45 dB under the sound; the same
  change made at once is shown to click, so the measure works); every band at +12 keeps a full-scale sine under
  0 dBFS; volume and cut never leave the room (`level_db`); normal sound is not limited (`tests/test_limiter.py`: ceiling, clean bass); bands too high for the sample rate are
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
- **The DJ sets' player** (v.8.44.0): `tools/analyzer/tests/test_live.py` (songs with known beats: found where they are, laid bar on bar in the finished stream, stretching
  within 16 ms, the EQ in dB, no clicks) and `test_live_deck.py` (the player with a pretend sound card, `live_sounds.py`: 80 random key presses, a set that changes while it
  plays, broken songs, the panel). `test_transitions.py` (v.9.0.0): every preset as numbers and in the stream, lengths, suggestions, the card and the way between its sizes. No test of the tool can reach the speakers (`no_real_sound`). What it sounds like only ears can say.
- **The guided tours** (v.8.41.0): `tests/test_tour.py` goes through every step in all button layouts, both languages, the usual and the smallest
  window: something is lit, the card covers none of it, no words are cut off; also keys, clicks, endings, the restart in a new language and the app without
  `app/tour`. `tools/analyzer/tests/test_tour.py` compares the person's page and every saved file before and after the tour of DJ sets.
- **No window may ever open** (`tests/test_windowless.py`, 1 January 2027): on Windows a console program (python.exe, ffmpeg, git) gets a window of its own
  when it is started without `CREATE_NO_WINDOW`. So every `subprocess` call, in the app, a test or a script, has `creationflags`; `DETACHED_PROCESS` and
  PowerShell's `Start-Process` are not used; and what a test starts in the app's place runs with `tests/windowless.py` `PYTHON` (pythonw.exe, which has no
  console, so it must not print). The test reads every Python file. Why an invisible desktop does not help: `docs/lessons.md`.
- **Odd files and older versions:** `tests/test_odd_media.py` takes empty, cut-off, misnamed, silent and very large files through every page;
  `tests/test_older_settings.py` and `tools/analyzer/tests/test_older_files.py` read settings and sets as older and newer versions wrote them;
  `tools/analyzer/tests/test_voice_model.py` holds the voice detector to what was measured (`docs/tools.md` 8.4).
- **Checks that are no tests:** `python packager/quality.py` (ruff, pyright, private data; `--online`: known security holes; `docs/packaging.md` 1 and 5).
- **Where they run:** all of them before each release, on the maintainer's Windows PC (`python packager/run_tests.py`: in parts beside each other; a
  test that fails is tried once more on its own, and that is said) and on a rented Mac (GetMac, `.github/workflows/mac.yml`:
  `gh workflow run Mac --ref <branch> -f what=tests`). Nothing runs on GitHub's own machines, nor by itself on a push or a pull request.
- **What a run says:** how many passed, whether each did on the first try or which ones only on the second (with what went wrong the first time), and every skipped test with its reason.
  `--recycle-bin` also runs the one test that leaves a small file in the computer's real Recycle Bin.
- **Which lines do the tests reach?** `python packager/run_tests.py --coverage` lists, for the code that guards files and programs (`packager/covered.py` names it), the lines no test goes
  through. There is no number to reach; it shows where a test is missing. Slower, and such a run does not count for a release.
- **Keys and mouse buttons** a test pressed are let go after it (`conftest.let_go`): Qt took Ctrl for held in later tests too, and choosing a row in a list then took it out of the selection.
- **Wait for a state, not for a time:** `qtbot.waitUntil(…)` instead of `qtbot.wait(50)`. On a busy computer a fixed time is too short.
- **How right is the analysis?** `test_accuracy.py` is the quick part of `perf/accuracy.py`: made-up music whose tempo, key, beats and voices are known. It notices a loss; it is no promise about real songs.
- **Keyboard and screen readers:** `tests/test_access_walk.py` walks through every control of the window (a name, a role, reachable with Tab), `tools/analyzer/tests/test_set_access.py` through the DJ sets page.
- **A modal dialog in a test hangs forever** (nobody can click it offscreen). If a test
  hangs, look for `QMessageBox`/`confirm` being reached (e.g. in `closeEvent`).
- **A test that calls `theme.apply` ends with `theme.plain()`** (v.8.6.1): `apply` also sets the application's font,
  which outlasts the style sheet. Left behind, later tests measure sizes with the app's font but no sheet (on macOS the
  Player's smallest-window test came out 1 px too tall). `plain()` takes off the sheet, palette and font.
