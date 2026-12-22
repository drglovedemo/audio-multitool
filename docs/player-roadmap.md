# Player and live EQ: roadmap

Completed plan for adding a **Player** tool (with a live equalizer) to Audio Multitool.
Written 6 December 2026 at V3.35; phases 0–6 shipped by V3.7. Retained as the history of the
decisions, measurements and listening checks. ARCHITECTURE.md describes the current implementation.

**For the AI session working from this file.** Do one phase per session, the one you were asked
for, and nothing from later phases. Read ARCHITECTURE.md and CLAUDE.md first. In the same commit as
the phase's work, tick its boxes here, update the status line below, and write anything learned
(a measured number, a surprise) under "Findings" at the bottom. You cannot hear sound: for every
listening check, tell the owner exactly what to try and wait for the result before calling the
phase done.

**Status:** phases 0–6 complete and merged into `main` (phase 6: **V3.7**, 6 December 2026).
The owner's checks passed on the Mac and Windows PC. No phase is waiting for implementation or
listening approval. Phase 7 extras are optional and begin only if the owner asks; each new change
still requires the owner's approval before merging. Findings below describe checks at each phase,
not the latest test run (see ARCHITECTURE.md section 12).

---

## 1. What we are building

- A **Player** page in the sidebar: a queue of songs, play/pause, previous/next, a seek bar,
  volume, shuffle and repeat, with the current song's cover and tags shown.
- A **play button on songs** in Download (once a song is downloaded), Library & Tags, Convert and
  BPM & Key. It adds the song to the Player and plays it.
- An **Edit tags** button in the Player that sends the song to Library & Tags. The Player does not
  get its own tag or artwork editor (Library already does it safely; a second one would drift).
- A **live 10-band equalizer** with presets, an EQ off/on switch, and settings remembered between runs.

**Not in this roadmap** (possible later, see phase 7): saved playlists, gapless or crossfade,
visual meters, loudness matching, media keys, video playback.

## 2. Design decisions already made

1. **Playing only reads files.** The ground rules in ARCHITECTURE.md section 4 still hold: the
   Player never writes media files, so it does not touch `OutputGuard`. Its preferences and
   recent folder names are saved through the shared settings code.
2. **The Player is its own tool** in `tools/player/` and never imports another tool. Other tools
   ask it to play through `core/bus.py` (a new "play these files" signal).
3. **Sound path:** `ffmpeg` decodes to raw audio (stdout) → the app's EQ (numpy/scipy) → Qt's
   `QAudioSink` (Qt Multimedia, already inside the PySide6 packages). Qt's ready-made player
   (`QMediaPlayer`) is not used because it has no EQ.
4. **Live EQ from the start**, not "restart playback on every change": most of the work (decode
   stream and sound output) is the same either way, and live is what was asked for.
5. **scipy** is the planned filter engine (`sosfilt` keeps its state between chunks). It is imported
   only when the Player first plays, like numpy (start-up rule, ARCHITECTURE section 4 rule 11).
   **Confirmed in phase 0:** scipy works on both computers; the numpy-only fallback is not needed.
6. **All sound code that can be separated from Qt is.** Same split as every tool: pure, testable
   code (`eq.py`, `logic.py`) and Qt code (`output.py`, `ui.py`). The sound output is replaceable in
   tests by a fake one, because the GitHub test computers have no sound card.
7. **No new colours, no emoji icons.** Transport icons (play, pause, next…) are drawn in
   `core/icons.py` and glyphs for Windows follow `theme.ICONS`.

## 3. Decisions to settle with the owner

Ask before starting the phase that needs the answer. If the owner has no preference, use the
suggested answer.

| Question | Needed by | Suggested answer |
|---|---|---|
| Where does Player go in the sidebar? | phase 2 | After BPM & Key, before Settings (`order=50`). **Decided 6 Dec: yes.** |
| Shortcuts: Ctrl+1…Ctrl+4 are tools, Ctrl+5 is Settings. Adding a fifth tool means Ctrl+1…5 tools and **Ctrl+6 Settings**. OK? | phase 2 | **Decided 6 Dec: yes.** Update `window._add_shortcuts`, `tests/test_polish.py`, README table. |
| Play videos from the `Videos` folder (sound only)? | phase 2 | **Decided 6 Dec: yes.** ffmpeg decodes their sound anyway. |
| Should the EQ apply to the **whole app** or just the Player? | phase 5 (moved from 4: the maths is the same either way) | Just the Player (only thing that plays sound). **Not asked; the suggested answer was used** (the Player is the only part of the app that makes sound, so "whole app" has nothing else to apply to). |

---

## 4. Phases

Each phase is one branch (`player-0-prototype`, `player-1-engine`, …), tested, pushed, and merged
into `main` only when the owner says yes (project rule). Every phase that changes the app bumps the
version, adds a CHANGELOG entry, and updates ARCHITECTURE.md and README.md in the same commit.

### Phase 0: Prove the risky parts (no app changes)  ·  no version bump

**Why first:** three things could change the plan, and they are cheap to check now and expensive to
find out later: whether scipy installs, how sound behaves on each computer, and how long the
delay between a slider and what you hear is.

- [x] **scipy check:** does `scipy` install and import on the Windows PC (Python 3.15), the Mac
      (3.14) and the GitHub test machines (3.14)? If not on one of them, switch to the numpy-only
      fallback and say so in Findings.
- [x] **Throwaway prototype** (in the scratchpad, **not committed**): ffmpeg decodes a song to raw
      32-bit float stereo → apply one EQ band with `scipy.signal.sosfilt` → `QAudioSink` in push
      mode. Run it on the **Mac and the Windows PC**.
- [x] **Measure and write down:** the buffer size that plays without crackle; the delay from
      changing a band to hearing it; CPU use while playing (Activity Monitor / Task Manager); what
      the sink's preferred sample rate and format are on each computer.
- [x] **Check device changes:** unplug headphones or switch the output while playing. What does Qt
      do? (Plan phase 6 around the answer.)
- [x] **Design research** (the owner's design rule): look up the current tell-tale signs of
      AI-made design, and what good design looks like for a music player and an EQ panel. Write a
      few lines and the chosen direction into ARCHITECTURE.md section 11 ("Design research and
      direction"). Check at least: how well-made players lay out the queue, the seek bar and EQ
      sliders; that sliders are readable at a glance in a dark theme.
- [x] Write the results into "Findings" below and confirm or change decisions 3 and 5.

**Done when:** the owner has heard a song through the prototype's EQ on both computers, the numbers
are in Findings, and the plan below still stands (or is corrected).

### Phase 1: Sound engine (no window yet)  ·  no version of its own; ships with phase 2

Everything the Player needs that is not a widget. All of it testable without sound.

- [x] `tools/player/__init__.py`, `tool.py` (not registered until phase 2), `logic.py`:
      `PlayerTrack` (path, title, artist, album, length, cover available), queue model
      (`Queue`: add, play next, remove, move, shuffle, repeat modes, current index), reading
      display tags through `core/tags.read_tags` and length through `core/media`. No Qt.
- [x] `core/proc.py`: add a **binary streaming reader** (`stream_bytes(args, on_chunk, cancel)`,
      or similar) next to `stream`. `stream` reads text lines; audio needs raw bytes. Same rules:
      no shell, kill the whole process tree on cancel, no console window on Windows.
- [x] `tools/player/stream.py`: build the ffmpeg command (`-ss <start> -i file -vn -f f32le -ac 2
      -ar <rate> -`), start/stop/seek (seek = restart ffmpeg at the new position). No Qt.
- [x] `tools/player/output.py` (Qt): `AudioOutput` wraps `QAudioSink` in push mode, runs a feeder
      thread (never the GUI thread), reports **played position** (bytes written minus what is still
      buffered), volume, pause/resume, and "stopped" when the song ends. It takes the sound source
      as a plain object so tests can replace the real sink with a fake one.
- [x] **Open the sink in the device's own format** every time: ask the device for its preferred
      sample rate (the AirPods want 48 kHz, the MacBook speakers 44.1 kHz), use stereo float32,
      fall back to 16-bit if float is refused, and have ffmpeg resample to that rate (`-ar`).
- [x] **Follow the system output** (moved here from phase 6; phase 0 showed it is needed and
      cheap): Qt keeps playing on the device it opened even after the system switches (AirPods
      put in the case kept "playing" there, silently, with no error). Listen to
      `QMediaDevices.audioOutputsChanged`; when the system default is no longer the device we
      play on, restart the sink on the new default at the current position (the same restart as
      a seek). Only act when the default really changed: macOS sends the change in two steps
      (device appears, then becomes the default).
- [x] **Poll the sink's state** in the feeder loop (`sink.state()`, `sink.error()`) instead of
      connecting to `stateChanged`: PySide6 6.12 cannot deliver that signal's argument
      ("Cannot call meta function … QAudio::State").
- [x] Opening a Bluetooth output can take about 2 s: it happens on the sound thread, never the
      GUI thread, and the page can say "Connecting…" meanwhile.
- [x] A **plain "No sound output found" error** (`MultitoolError`) when the computer has no usable
      output.
- [x] Tests: queue behaviour (shuffle keeps every song once, repeat modes, removing the current
      song), the ffmpeg command line for start and seek, the stream reader with a fake program,
      the output with a fake sink (position maths, pause, end of song, cancel kills ffmpeg),
      following a changed default device (fake device list), the format fallback.

**Done when:** the tests can play a generated tone through the fake sink and get the right
position and length. The first real listening check waits for phase 2.

### Phase 2: The Player page  ·  **V3.45**

- [x] Register the tool: `tool.py` (`order=50`), sidebar icon (`theme.ICONS['player']`, plus a
      drawn icon in `core/icons.py` for the Mac), `selftest.SUITES` gets a "Player" set.
- [x] **Shortcuts renumbered** (see open questions): `window._add_shortcuts`, tooltips,
      `tests/test_polish.py`, README shortcut table.
- [x] `tools/player/ui.py` (`PlayerTab`, `widgets.page(self)`): queue table (title, artist, album,
      length, playing marker), transport buttons drawn in the app's own icon style, seek bar with
      elapsed / total time, volume, shuffle, repeat. Now-playing area with the cover and tags.
      **Edit tags** button (sends the song to Library & Tags through the Bus). Empty state hint.
      Add files…/Add folder…/Remove/Clear, **Ctrl+O** = Add files…, drag and drop (`accept_files`).
- [x] **Keyboard:** Space = play/pause, Left/Right = back/forward 5 s (when the page is shown).
      V4.0 (UI audit UX-07): a control that has the focus keeps the keys it uses itself (Space on a button reached with
      Tab, Left/Right on a slider or a folder row). The seek bar is now reachable with Tab and has its own keys (5 s /
      30 s / Home), and Enter plays the focused song.
- [x] Remember volume, shuffle and repeat in the settings section `player`. Do **not** reopen
      the old queue at start-up (nothing slow at start-up, and files may have moved).
  (Changed in v.8.10.0: the list comes back, paused, read in the background after the window is up; docs/tools.md 8.5.)
- [x] **Never blocks the window:** all decoding and output on background threads. Closing the
      window stops playback and kills ffmpeg (`closeEvent`, `can_close` not needed).
- [x] **Start-up stays fast:** `scipy`, `QtMultimedia` and the sound code are imported on the first
      Play, not when the window opens. Re-measure start-up (ARCHITECTURE section 5) and write the
      new number down.
- [x] Accessible names on every control (screen readers), as the other pages have.
- [x] Tests (hidden window, fake output): adding files, play/next/previous, seek updates the
      position, a song that fails to decode shows a plain message and moves on, accept_files,
      shortcuts, accessible names, remembered settings.
- [x] Docs: ARCHITECTURE.md (section 1 table, section 3 layout, new section 8.5, section 15
      differences table, the design direction), README tool table and shortcuts, CHANGELOG.

**Listening check (ask the owner to run it on both computers and report back):** play an MP3, an M4A and a FLAC; seek around; pause;
change volume; let a song end and see the next one start; close the window while playing (no stray
`ffmpeg` left running; Task Manager / Activity Monitor).

### Phase 3: Play buttons on the other tools  ·  **V3.55**

- [x] `core/bus.py`: add `play(paths)` (a new signal) and route it in `window.py` to the Player
      (`accept_files`-style, with "start playing now"). Tools only call the Bus; they never import
      the Player.
- [x] **Download:** a **Play** button on each finished song's row (the File cell area) and a
      right-click **Play** entry. Appears only once the file exists. Playlist and album rows too.
- [x] **Library & Tags:** **Play** for the selected songs (button + right-click). Plays the file as
      it is on disk, so it says so if the song has unsaved edits (the tags shown are the saved ones).
- [x] **Convert** (finished outputs) and **BPM & Key** (the analyzed song): Play in the right-click
      menu and as a small button.
- [x] **Add to queue** next to **Play** (same menus), so a list can be built without interrupting.
- [x] Tests for each tool (the Bus signal is emitted with the right paths; a missing file is a
      plain message, not a crash).
- [x] Docs as in phase 2.

**Check (ask the owner to run it and report back):** download a song, press Play on its row, hear it; send three songs from Library;
check Add to queue; check that nothing else in those pages moved or got wider (a 1366×768 screen
leaves about 1080 × 560 px for a page, ARCHITECTURE section 16).

### Phase 4: The EQ maths (no window)  ·  no version of its own; ships with phase 5

- [x] `tools/player/eq.py` (numpy/scipy only, no Qt, no files, like `analyzer/dsp.py`):
  - 10 bands at 31, 62, 125, 250, 500, 1k, 2k, 4k, 8k, 16k Hz, ±12 dB each (**peaking filters**,
    the standard "audio EQ cookbook" formulas), cascaded; a band that is at 0 dB costs nothing.
  - Works at any sample rate (coefficients depend on it), stereo, float32.
  - **State carried between chunks**, so chunk size never changes the sound.
  - **Smooth changes:** a slider move ramps the gain over a few tens of milliseconds, so there is
    no click.
  - **No clipping:** an automatic preamp lowers the level by the peak of the combined filter curve; a soft limiter is
    the safety net. (Boost bass +12 dB on a loud song would otherwise crackle.) Keep the limiter
    on even when the EQ is flat: phase 0 found that loud MP3/M4A songs already decode slightly
    above full scale (a few hundred samples per song).
  - Bands above 90% of the Nyquist frequency (half the sample rate) are switched off, not computed.
- [x] Presets as data: **Flat, Bass boost, Bass cut, Vocal, Treble boost, Loudness**. Values are
      tuned by ear on both computers in phase 5, then fixed.
- [x] Tests (all automatic, the heart of this phase):
  - Flat in = flat out (within rounding).
  - A sine wave at a band's frequency comes out louder or quieter by that band's setting (±0.2 dB),
    and a frequency far away is unchanged.
  - **Chunked == whole:** processing in many small chunks gives the same result as one big call.
  - Changing a band mid-stream has no jump bigger than a small limit (no click).
  - The anti-clipping preamp keeps a full-scale sine under 0 dBFS with every band at +12 dB.
  - 44.1 kHz and 48 kHz, mono and stereo.
  - Speed: one second of audio processes in a small fraction of a second (a generous bound so it
        does not fail on slow test computers).

**Done when:** the tests pass on Windows and macOS in GitHub.

### Phase 5: Live EQ in the Player  ·  **V3.65**

- [x] `output.py`/feeder: run each decoded chunk through the EQ before it goes to the sink. Keep the
      sink buffer small so a slider is heard quickly: **40 ms** (phase 0: 20 ms was clean on both
      computers; 40 ms doubles the margin for a busier computer and still feels instant).
- [x] **EQ panel** in the Player page (collapsible, so it does not crowd a small window): ten
      vertical sliders with the dB value and frequency, a preset menu, **EQ on/off**, **Reset**.
      Sliders react while dragging. Screen-reader names ("62 Hz, plus 3 dB").
- [x] Settings section `player` remembers the EQ on/off state, the slider values and the last
      preset (the preset is worked out from the sliders instead of stored, so it cannot disagree with them). The preset menu
      shows "Custom" as soon as a slider is moved by hand.
- [x] Tests: the panel reads and writes the EQ settings, presets set the sliders, "off" bypasses the
      EQ (exact copy of the input), remembered settings load, accessible names.
- [x] Docs as in phase 2.

**Listening check (ask the owner to run it on both computers, with headphones and speakers, and report back) — PASSED on both computers (owner's report, 6 December 2026):**
1. Play a song and drag the 62 Hz slider up and down: bass changes within a fraction of a second,
   with no click or crackle.
2. Drag fast, and drag with the window being resized.
3. Try each preset, and EQ on/off while playing.
4. A loud song with every band at +12: it should not crackle.
5. Seek while the EQ is on.

### Phase 6: Hardening and polish  ·  **V3.7**

- [x] **Sound device changes, the edge cases** (following the system output itself is built in
      phase 1): the device disappears with no replacement, a device that fails to open, two
      changes in quick succession (Bluetooth connecting), a device that only takes 16-bit or
      mono. Each gives a plain message and a way to continue.
- [x] **Sample rate or format mismatch** with the device: check the phase 1 behaviour (ffmpeg
      resamples to what the sink wants) with odd rates (88.2/96 kHz files, a 44.1 kHz-only
      device); never play at the wrong speed.
- [x] **Bad files:** missing, damaged, unsupported, zero length, a very long file (a 3-hour mix),
      a song deleted while playing. Each gives a plain message and playback moves on.
- [x] **Seek edge cases:** seeking past the end, seeking while paused, double-clicking Next.
- [x] **Resource use:** no growth in memory over a long play; threads end when a song ends;
      `ffmpeg` is never left running (tests with the fake program; manual check on both computers: Mac by script, Windows in
      the owner's check).
- [x] **Underrun handling:** if the sink runs dry (a busy computer), the log says so and playback
      recovers instead of freezing.
- [x] **Re-measure start-up** with the Player present; nothing slow before the window appears.
- [x] Settings → Advanced → Run tests includes the Player set and works.
- [x] **Full docs pass:** ARCHITECTURE.md (new "Gotchas" for sound, the Windows/Mac table, the
      Findings that matter), README, CHANGELOG, this file's status.
- [x] A full end-to-end owner check on both computers: download → play → EQ → Edit tags → play the
      saved copy. **Passed on both computers** (owner's report, 6 December 2026), with the output and bad-file checks.

### Phase 7: Optional extras (only if the owner asks)

Each is its own small branch. Order of usefulness: saved playlists (a small file next to
settings.json, never in the output folder); media keys / Now Playing on Mac; loudness matching
(equal volume between songs); a level meter; crossfade.

**Done:** **gapless playback** (v.8.10.0, `docs/tools.md` 8.5 "Songs without a gap"; the output buffer stays 40 ms). The
**mini player** (V7.55, asked for by the owner on 11 December 2026): `mini.py`, texts in `mini_texts.py`,
design in `docs/design.md` ("Mini player"), details in `docs/tools.md` section 8.5.

---

## 5. Risks and what we do about them

| Risk | What we do |
|---|---|
| Crackling or gaps on one computer | Phase 0 measures buffer sizes on both; phase 6 handles underruns; the feeder never runs on the GUI thread. |
| scipy does not install somewhere | Checked in phase 0 on both computers; scipy is required. If missing, playback stops with an install message; no fallback was built. |
| Sound code can't be tested on GitHub (no sound card) | Pure code tested for real; the sink is replaced by a fake in tests; listening checks the owner must run are listed per phase. |
| Start-up gets slower | Lazy imports on first Play; start-up re-measured in phases 2 and 6. |
| The Mac and Windows differ | Differences go in `core/system.py` and the table in ARCHITECTURE section 15; nothing breaks the other system. |
| Page gets too crowded for a small screen | The EQ panel collapses; widths checked against the 1366×768 budget. |
| A test that opens a dialog hangs | Player errors are shown in the bottom bar and the page, not in a modal box, and the tests use the fake sink. |

## 6. Findings

*(Filled in as the work goes.)*

**Phase 0 (6 December 2026).** The prototype (ffmpeg → one `sosfilt` peaking band → `QAudioSink`
in push mode, fed by a `QTimer` on its own `QThread`, sink created in that thread) was run by the
owner on the Mac (M5 Pro, AirPods Pro 3 and the built-in speakers) and the Windows PC (Beyerdynamic
DT 900 PRO X headphones and a Behringer UMC202HD interface). It was not committed.

- **scipy:** 1.18.1 has ready-made wheels for Windows Python 3.15, Mac Python 3.14 and the GitHub
  machines (3.14). Installed and used on the Mac (`.venv`) and the Windows PC. GitHub will first
  install it in phase 1 (add `scipy` to `requirements.txt` there). Import time on the Mac:
  `scipy.signal` ~0.29 s warm (5.4 s the very first time, while Python compiles it), so it must
  stay a lazy import on the first Play. Decision 5 confirmed.
- **Buffer size:** 20 ms played clean on both computers (the owner's ears). Smaller was not
  judged. Qt gave exactly the size asked for on the Mac
  (10–300 ms). Use 40 ms in the Player (see phase 5).
- **Slider-to-sound delay:** "feels instant" on both, at 20 ms, even through AirPods (Bluetooth adds
  its own delay but it was not noticeable). EQ on/off (the E key) likewise.
- **Own thread:** freezing the window for 1 s did not interrupt the sound on either computer.
  Freezing the sound thread itself gave an audible gap that the prototype counted as a dropout
  (the sink goes to Idle), so dropouts can be detected. Decision 3 confirmed.
- **Formats the devices want (Mac):** AirPods 48 kHz stereo float, MacBook speakers 44.1 kHz stereo
  float. So the rate changes with the device: ask every time the sink is opened. Windows: not
  measured (no results text), but it played correctly on both devices.
- **CPU (Mac):** the whole prototype, window included, ~11 % of one core at 20–80 ms; the one EQ
  band about 1 % (8–12 ms of work per second of music, most of it per-call overhead, so ten bands
  in one `sosfilt` call should cost far less than ten times that). Windows: not measured. ffmpeg's
  own use was not measured on either.
- **Clipping:** a few hundred samples per song came out above full scale even with the boost's
  preamp: the songs themselves decode slightly above 0 dBFS (normal for loud lossy files). The
  phase 4 limiter must work with the EQ flat too.
- **Device changes:** Qt does **not** move playback by itself. With the AirPods put in their case
  the sink kept "playing" to them, silently, with no error, until Stop and Play opened the new
  default. Following the system's default in the app (listen to
  `QMediaDevices.audioOutputsChanged`, restart the sink on the new default at the current
  position) worked on both computers: AirPods ↔ speakers on the Mac, DT 900 PRO X ↔ UMC202HD on
  Windows, "instant" by ear. macOS reports a reconnecting device in two steps (it appears, then
  becomes the default), and opening the AirPods took ~2 s (Bluetooth). Moved into phase 1.
- **PySide6 6.12 quirk:** connecting to `QAudioSink.stateChanged` fails ("Cannot call meta function
  … because parameter 0 of type QAudio::State cannot be converted"). Poll `sink.state()` and
  `sink.error()` in the feeder loop instead.
- **Clean-up:** stopping kills ffmpeg, and closing while playing left no ffmpeg running (checked
  automatically on the Mac; not checked on Windows). The sink and its timer must be stopped and freed on the sound thread (a blocking call
  into that thread before `quit()`), or Qt warns "Timers cannot be stopped from another thread".
- **Seek by restarting ffmpeg:** the first decoded sound arrives 25–50 ms after starting ffmpeg
  (Mac), so seeking and device moves by restarting ffmpeg are fast enough.

**Phase 1 (6 December 2026).** Built `tools/player/` (`logic.py`, `stream.py`, `output.py`, `tool.py` with
`TOOL = None`, which the registry now skips) and `proc.stream_bytes`. 73 new tests; the whole suite
passes on the Mac (391 passed, 7 skipped). Also played through the **real** Mac output, at volume 0
(nothing to hear, so the owner's listening check still waits for phase 2):
- A 1.5 s MP3 ended 1.53 s after "playing" began; position events came about every 0.1 s and the last
  one said 1.5 s. Opening the MacBook speakers took ~40 ms.
- Pause, seek to 2.0 s while paused, and resume all behaved: the position held while paused, read 2.0
  right after the seek and 2.48 half a second after resuming; a 48 kHz FLAC was resampled for the
  44.1 kHz speakers and ended on time.
- Closing while a song played left no ffmpeg running (checked by process name).
- **New PySide6 quirk:** `QAudioSink.error()` is not the same enum type as `QAudio.Error`, so
  `sink.error() != QAudio.Error.NoError` is always True and every sink looked broken. Compare
  `.name` instead (`output.QtBackend.open`).
- Design choices made here: ffmpeg always decodes to float32 (16-bit outputs get a numpy conversion in
  the feeder), so the EQ in phase 4 always works on floats. A seek keeps the sink instead of resetting
  it: up to 40 ms of the old position plays out first (not counted in the position). Commands reach the
  sound thread through a queue that `tick()` empties every 5 ms, so the playing logic (`Feeder`) has no
  Qt in it and is tested without threads.
- Not checked: Windows (GitHub runs the tests there on push, but nothing played through a real Windows
  output in this phase); following a real device change (only with fakes; phase 0 proved the method by
  ear); a real 16-bit-only output.

**Phase 2 (6 December 2026).** Built the page (`tools/player/ui.py`), registered the tool, moved Settings to Ctrl+6.
Tests: 413 passed, 7 skipped on the Mac (22 new for the page and its logic). Looked at an offscreen picture of the page
(layout fine at 1080 px wide). Nothing played through a real sound output in this phase: the owner's listening check
(phase 2 section) was run afterwards: **both computers passed** (owner's report, 6 December 2026).
- **Start-up (Mac, warm, offscreen, 3 runs each):** window ready 0.24-0.25 s with the Player, 0.27 s on `main` without it: no
  measurable cost (the page imports no sound code). Windows not measured.
- **Bug the tests caught:** resetting the "songs that failed in a row" counter when a song *starts* made a list of unplayable
  songs loop forever with repeat all. It now resets only when a song plays to its end or the user presses a button.
- **Not done on purpose (not in the phase):** drag-to-reorder in the list (the engine's `Queue.move` is ready), saving the list,
  a right-click menu, showing the output device's name.

**Phase 3 (6 December 2026).** Play buttons built; 429 tests pass on the Mac (16 new). The owner's check (phase 3 section) was run afterwards:
**both computers passed** (owner's report, 6 December 2026).
- **Choices made:** Play does not switch to the Player page (you stay where you are; the page's status line confirms).
  Library and BPM & Key get one **Play** button, and **Add to queue** lives in the right-click menu, to keep their bottom
  rows from getting wider (the pages' minimum widths are exactly the same as before). Download gets a narrow extra column.
- **Pre-existing, not touched:** the Download page's minimum width is about 1386 px (more than the 1080 px budget in section
  16); it was like that before this phase.

**Phase 4 (6 December 2026).** Built `tools/player/eq.py` and `tools/player/tests/test_eq.py` (145 tests); the whole suite
passes on the Mac (574 passed, 7 skipped). Nothing is connected to playback, so there was nothing to listen to.
- **Smoothing a change:** first tried 30 ms in 64-frame steps; a 1 kHz sine moved from +12 to -12 dB left a faint "zipper"
  about 51 dB under the sound. 50 ms in 32-frame steps brings every tested case to 61-86 dB under (31, 62, 250 Hz, 1 kHz;
  0→±12 and ±12→∓12). The same change made at once clicks (up to 3 dB *above* the sound). Phase 5's slider-to-sound delay
  is then 40 ms (sink) + up to 50 ms (the change), still under 0.1 s.
- **Preamp:** overlapping bands add up: every band at +12 dB is a curve that peaks at +18.4 dB, so the preamp is taken from
  the combined curve, not from the biggest single slider. With one band boosted it is exactly minus that boost.
- **Limiter:** soft (tanh) above -1 dBFS, never above 0.99. It changes only samples louder than -1 dBFS, so with a flat EQ
  most songs pass bit for bit. (v.8.10.0: only while the bands boost; a flat EQ now passes every song bit for bit.)
- **Speed (Mac):** ~1 ms per second of 48 kHz stereo with every band on (~1.3 ms with a change in it); flat: ~0.07 ms.
  Far below the phase 0 one-band prototype's 8-12 ms per second (one `sosfilt` call for all bands, as predicted).
- **For phase 5:** the EQ takes `(frames, 2)` float arrays; the Feeder has bytes, so `np.frombuffer(data, '<f4').reshape(-1, 2)`
  before and `.tobytes()` after, then the existing 16-bit conversion. Make a new `Equalizer` when the output's sample rate
  changes (device change). The roadmap's phase 5 test "off = exact copy of the input" means EQ off skips the limiter too,
  so loud songs reach the sink slightly above full scale as they do today (V3.55); decide there whether "off" should keep
  the limiter.
- **Open question moved to phase 5:** whole app or just the Player (section 3) does not change the maths, so it was not asked.
- Not checked: GitHub's Windows and macOS runs (they start with the push of this branch).

**The Player's own sound output (v.8.8.0, 20 December 2026, owner's request).** The speaker by the volume chooses an
output for the Player alone (or follows the system default as before). All sink work stays on the sound thread (phase
0/6 rules): the list is read there, a choice is a Feeder command, a missing output falls back to the default and the
Player returns when it is back. Details: docs/tools.md, "The Player's own output".

**Custom EQ presets (v.8.8.0, 20 December 2026, owner's request).** Save as preset… / Rename / Delete in the preset
menu; each preset keeps its own bands. Details: docs/tools.md, "The owner's own EQ presets".

**Phase 5 (6 December 2026).** Built `eq_presets.py`, `eq_ui.py`, the EQ path in `output.Feeder`, and the panel in the page. The
whole suite passes on the Mac (608 passed, 7 skipped; 34 new tests for phase 5). Played a real MP3 through the **real** Mac output at
volume 0 (nothing to hear) while changing the sliders and switching the EQ on and off: it ended on time, the last position read
1.5 s for a 1.5 s song, no dropout was logged, and no ffmpeg was left running. The owner's listening check was then run on both
computers, with headphones and speakers, and **every step passed** (owner's report, 6 December 2026).
- **Choices made (all changeable):** EQ is **on** by default (flat), so the first preset or slider the owner touches is heard at once;
  the limiter is on whenever the EQ is on. **EQ off = bypass**: the sliders ramp to flat (no click), and once flat the sound skips the
  equalizer entirely, so it is an exact copy (this answers the question phase 4 left: "off" does not keep the limiter, which is how the
  app sounded before V3.65). Moving a slider or choosing a preset while the EQ is off does **not** switch it on (the sliders are
  dimmed to show it). The panel's header row (Show equalizer, EQ off/on, preset menu, Reset) stays visible; only the ten sliders
  fold away. The sliders-open state is not remembered.
- **Presets are the phase 4 starting values, unchanged.** The owner heard all six and reported nothing wrong, so they are now fixed.
- **Slider-to-sound delay, in the tests (fake clock):** the first 10 ms block 15 % quieter arrives within 150 ms of the change
  (40 ms sink + 50 ms ramp, so about 90 ms expected).
- **First Play with the EQ on starts about 0.4 s later** (real Mac run: "connecting" at 0.10 s, "playing" at 0.55 s) because the sound
  thread waits for numpy and scipy to finish loading, which `AudioOutput` starts as soon as it is created. Later songs are not delayed.
  A very first run after installing (scipy compiling, ~5 s) will be slower once. Not heard or timed on Windows.
- **Risk that did not happen:** every seek, new song and device move starts the equalizer with empty filter memory. A seek
  is already a jump in the waveform, but with +12 dB of bass a small thump might have been heard right after a seek. The owner
  heard none (check 6), so no fix is needed; if it ever shows up, run a few milliseconds of the new sound through the equalizer first.
- **Not done on purpose:** double-click a slider to reset it, a curve graphic, remembering that the sliders were open, a per-band Q.

**Phase 6 (6 December 2026).** Built on branch `player-6-hardening` (V3.7). The whole suite passes on the Mac (647 passed, 7 skipped;
39 new tests for phase 6). The owner then ran the whole phase 6 check (unplugging and reconnecting outputs while playing and while
paused, Bluetooth, a missing and a deleted song, Next twice, a hi-res file, the download → EQ → Edit tags → play round trip, no
ffmpeg left after closing, Run tests → Player) on the Mac and the Windows PC: **everything passed** (owner's report, 6 December 2026).
The owner did not ask to change "unplugged headphones move the music to the speakers", so it stays.
- **Choices made (all changeable):** when no output can be opened (ours unplugged with nothing else, the new one refuses to open,
  or it keeps failing) playback is **held**: paused, place kept, ffmpeg killed, a plain message; Play carries on, on whatever
  output exists then. A device appearing later does not start the music by itself. Unplugging headphones while another output
  exists still **moves** the music there (phase 1's decision; many phone players pause instead: ask the owner). A broken or stuck
  output is reopened by itself up to 3 times in a row (1.5 s of sound waiting in it with none played = stuck). Output changes
  wait 0.15 s to settle, so a Bluetooth burst opens only the final output. Output formats: stereo before mono, the device's
  own rate then 48/44.1 kHz, float before 16-bit.
- **Bug found by a new test:** the stuck-output timer also counted time when the decoder had nothing to give, so the first refill
  after a slow moment would have reopened a healthy output. It now only counts while sound waits in the output.
- **Bug found while reading the code:** the page never passed a log to the sound engine, so its notes (output changes, dropouts)
  were thrown away since V3.45. Fixed (`PlayerTab._engine_log`).
- **Stale events:** pressing Next as a song ended could skip one song too many, and a previous song's error could be pinned on
  the new song. The page now checks that an event is about the current song.
- **Real Mac output, volume 0 (nothing to hear):** a 1.5 s, 96 kHz FLAC with the EQ on played at the speakers' 44.1 kHz rate,
  "playing" 0.46 s after the request (first Play: scipy loading) and ended 1.53 s later with the position at 1.5 s; the log said
  "Sound output: Altavoces del MacBook Pro, float stereo at 44100 Hz." (names are in the system's language); `has_output` found the
  speakers and not a made-up device; no ffmpeg left running.
- **Start-up (Mac, warm, offscreen, 4 runs):** window ready 0.23-0.24 s (phase 2: 0.24-0.25 s); no sound code loaded before it.
- **Run tests:** `selftest.run(job, 'Player')` ran the Player set (307 passed) as the Settings button does.
- **Memory:** 4 minutes of sound with the EQ on grew traced memory by less than 256 KB (the test's limit) after a 20 s warm-up.
- **Not checked by me:** anything audible; a real output vanishing, failing or getting stuck (only with the fake sound card: Qt's
  real behaviour then, especially on Windows, is what the owner's check shows); a real mono or 16-bit-only output; Windows at all
  (GitHub runs the tests there on push).
