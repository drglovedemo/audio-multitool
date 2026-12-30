# Tests (section 12)

> How the automatic tests work. Section numbers are the old ones from ARCHITECTURE.md. Results of the latest runs: the
> repository's **Actions** tab on GitHub.

## 12. Tests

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
  - `samples`: copies of your own songs from a folder `audio-multitool-samples` next to the project folder
    (tests that need it are skipped if that folder doesn't exist).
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
- **GitHub Actions** (`.github/workflows/tests.yml`): on pull requests or a manual run (until 30 December 2026 on every push; now `packager/run_tests.py` on the owner's computers),
  `python -m pytest -q` on `windows-latest` and
  `macos-latest`, Python 3.15 (from `.python-version`), ffmpeg + yt-dlp from Chocolatey / Homebrew, `QT_QPA_PLATFORM=offscreen`.
  It tests the Windows code paths when you work on a Mac, and the other way round.
  On Windows it keeps crash dumps and prints the stack when the test program died ("Where it crashed").
- **Cancelled Mac jobs restart by themselves:** GitHub cancels a job after 15 minutes when it has no machine free.
  `.github/workflows/restart-lost-jobs.yml` then runs `.github/restart_lost_jobs.py`, which starts only those jobs again, at most
  three times, and only while the commit is the newest of its branch. A run with a real failure is left alone. So a red run
  whose Mac job has 0 steps may turn green later: look at the newest try. What it decides about a run:
  `python .github/restart_lost_jobs.py <owner/repo> <run id> --dry-run`.
- A test that presses `Ctrl+…` must release Ctrl afterwards (`qtbot.keyRelease(window, Key_Control)`),
  or Qt keeps Ctrl "held" and later tests that select table rows toggle instead (see `test_polish.press`).
- **A modal dialog in a test hangs forever** (nobody can click it offscreen). If a test
  hangs, look for `QMessageBox`/`confirm` being reached (e.g. in `closeEvent`).
- **A test that calls `theme.apply` ends with `theme.plain()`** (v.8.6.1): `apply` also sets the application's font,
  which outlasts the style sheet. Left behind, later tests measure sizes with the app's font but no sheet (on macOS the
  Player's smallest-window test came out 1 px too tall). `plain()` takes off the sheet, palette and font.
