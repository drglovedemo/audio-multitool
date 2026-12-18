# Performance and optimization headroom audit

Written 7 December 2026 at V5.75 (after "opened songs start without waiting"). Measured on the owner's MacBook Pro
(Apple M5 Pro, 15 CPUs, macOS, Python 3.14.6). **Windows was not measured** (see "Not covered").

This file is the work order for a later session. Read `ARCHITECTURE.md` first. Every number below can be measured again
with the tools in `perf/`, so each change can be checked before and after.

**Status after the first round (V5.95-V6.25, 7 December 2026, Mac only):** P1, P2 and P4 done; P3 partly (the Settings
stray window); P5 and P6 profiled, with the changes that would help waiting for the owner (they touch safety checks);
P7 measured and dropped. Each item below says what was found. Windows is still not measured. `perf/results-darwin.json`
is now the V6.25 baseline (the V5.75 one is in git history).

Back to back on the Mac (`drive.py`; ms from opening a song to the first sound handed to the output):

| | V5.85 | V6.25 |
|---|---|---|
| App open, first song after start, EQ off / on | 353 / 649 | 132 / 135 |
| App open, later songs | 196-213 | 79-86 |
| App closed, opened with a song, EQ off / on | 613-660 / 992-1005 | 498-511 / 877-883 |

---

## 1. How the audit was done

| Area | What was measured | Tool |
|---|---|---|
| Opening songs | Time from "open this song" to the first sound sent to the output, with the app closed (cold) and open (warm), split into every step | `perf/open_timing/drive.py` |
| Opening several songs | Five copies started 0-300 ms apart: does anything interrupt, is the queue in order | `perf/open_timing/verify.py` |
| Start-up | Qt import, app code import, building the window, first paint, slowest imports, memory | `perf/bench.py` + a real-display run |
| Work code of each tool | Folder scan, tag reading, ffprobe, Player and Library loading, BPM & Key, Convert, saving tags | `perf/bench.py` |
| Equalizer | Import cost, CPU per second of sound with 10 and 20 bands | `perf/bench.py` |
| Window responsiveness | Longest freeze of the window (event-loop gap, sampled every 5 ms) while adding 300 and 2,000 songs; page switching; list redraws | `perf/bench.py` + a 2,000-song run |
| Running costs | CPU while idle and while playing (EQ off and on), memory | `ps` on the real app, `perf/memory.py` |

How to run them (from the project folder):

```
.venv/bin/python perf/bench.py                       # Windows: .venv\Scripts\python.exe perf\bench.py
.venv/bin/python perf/open_timing/drive.py 500 out.json
.venv/bin/python perf/open_timing/verify.py 500
```

- `bench.py` makes its own test songs in a temporary folder, uses temporary settings, deletes everything at the end, and writes
  `perf/results-<system>.json`. `BENCH_SONGS=2000` changes the collection size.
- `drive.py` and `verify.py` start the real app with a timing probe (`perf/open_timing/probe/sitecustomize.py`, loaded only
  through `PYTHONPATH`). Volume is 0, settings and the single-copy socket name are temporary, so a running copy of the app is
  not disturbed. The probe wraps functions by name: if a later change renames `Incoming.add`, `PlayerTab._start`,
  `Feeder._do_play`/`_ensure_sink`/`_begin`, `QtSink.write`, `Decoder._add`, `logic.load_many` or `MainWindow.show`, update
  the probe.
- A window does open briefly during `drive.py` and `verify.py`.

---

## 2. Results

### 2.1 Opening a song (the owner's main complaint)

V5.6 → V5.75 (the change already made in this round):

| | V5.6 | V5.75 |
|---|---|---|
| App open, song opened | 0.71-0.78 s | **0.21 s** (0.38 s for the first song after the app started) |
| App closed, song opened | 1.1-1.55 s | **0.62-0.66 s** |
| Five songs, copies 0-300 ms apart | no interruptions, ordered | no interruptions; the first to arrive plays, the rest in name order |

Where the remaining time goes (milliseconds after the open; app open, EQ off):

| Step | ms |
|---|---|
| The second copy of the app starts, imports Qt, finds the running one and hands over | ~170 (copy exits at ~182) |
| Player reads the song's tags | ~3-15 |
| Play requested → sound thread starts the song | ~2 (first song of a session: **~80**, the sound thread and Qt Multimedia are created) |
| Output opened | ~0 (first song of a session: **~50-70**) |
| ffmpeg delivers the first decoded sound | ~25-35 |
| Equalizer, only if it is on: first song of a session waits for numpy and scipy to load | **~260-400** (later songs: 0) |

App closed: Python starts in ~20 ms, the window is shown at ~410-470 ms, then the steps above, including all the
"first song of a session" costs.

### 2.2 Start-up (real Mac display, app code already in the disk cache)

| Step | ms |
|---|---|
| Import Qt and create the application | 115-130 |
| Import the window and all tool code | 32 |
| Build the window with all five pages | 136-150 |
| Show and first paint | 70-80 |
| **Total** | **~370** |

- The most expensive single piece of the window build is the Activity drawer (`app/activity.py`, ~25 ms on the real display).
  The 70 ms seen there in offscreen tests is a font loading artefact of the hidden test display, not real.
- The Download page builds in ~18 ms. Layout placement (`core/flow.py` `_place`) costs ~15 ms in total.
- The slowest top-level imports are PySide6.QtWidgets (58 ms), app.window (31 ms) and tools.downloader.logic (14 ms).
- numpy, scipy and Qt Multimedia are not loaded at start-up (good, keep it that way).
- Memory at first paint: ~121 MB. 287 modules are loaded.
- Convert's "Check FFmpeg encoders" job runs ffmpeg twice in the background at start-up (~83 ms, not on the window's thread).

### 2.3 The tools' work (300 test songs, 30 s each; 1 in 10 FLAC, the rest MP3 with a cover)

| Work | Time |
|---|---|
| Find 300 songs in nested folders (`media.collect`) | 6 ms |
| Read one file's tags (mutagen) | 0.1 ms |
| ffprobe one file | 21 ms |
| Player: read 300 songs (`load_many`, 7 workers) | 66 ms |
| Player: add 300 songs until they are shown | 112 ms; longest window freeze 71 ms |
| Player: add 2,000 songs until they are shown | 826 ms; longest window freeze 67 ms |
| Player: redraw the list (`_refill`) | 10 ms at 300 songs, 62 ms at 2,000 |
| Library: add 300 songs until the table is filled | 51 ms; longest freeze 8 ms |
| Library: add 2,000 songs | 553 ms; longest freeze 10 ms |
| Library: save tags on 20 files (copy into Tagged + write + check): one after the other / as the app does it (7 at once) | 523 ms / 289 ms |
| BPM & Key: one 30 s song | 74 ms (43 ms of it is decoding) |
| BPM & Key: 16 songs at once | 520 ms |
| Convert: one 30 s song to MP3 192k / FLAC | 344 ms / 375 ms |
| Convert: 16 songs to MP3 at once | 1.12 s |
| Switching pages | 0.1-11 ms (Convert is the slowest at ~11 ms) |

### 2.4 Running costs

| | CPU (share of one core) |
|---|---|
| Idle, window open | ~0 % |
| Playing, EQ off | ~3.6 % |
| Playing, EQ on | ~4.9 % |
| Equalizer maths alone | 3.2 ms per second of 48 kHz stereo (10 bands), 3.4 ms with 20 bands |
| Peak memory: start-up / 2,000 songs in Player and Library | ~121 MB / ~142 MB |

---

## 3. Headroom: what to change, in order of value

Each item says what to do, what it should save and the risk. Do them **one per branch**, measure before and after with
the tool named, and keep ARCHITECTURE.md section 4's ground rules (no blocking work on the window's thread, sources never
changed, fast start-up).

### P1. Hand over to the running copy before loading the window toolkit (opening a song, app open)
- **Done in V5.95** (`app/handover.py`, Python's own socket/pipe, no Qt at all). Mac, `drive.py` warm: second copy exits
  at 46-48 ms (was 175-196), first sound handed to the output at 82-87 ms (was 201-219; first song of a session 201, was
  350). Cold start unchanged. `verify.py`: no interruptions, name order kept. Windows not measured.
- **Now:** a copy started by Finder/Explorer imports PySide6.QtWidgets and creates a `QApplication` before `single.claim()`
  (`app/main.py`). Handing over takes ~170-180 ms on the Mac. Of that, ~20 ms is Python itself.
- **Do:** in `main()`, try the hand-over first, using only what it needs: QtNetwork's `QLocalSocket` works without an
  application object, or use Python's own socket (`AF_UNIX` on a Mac; a named pipe on Windows, which is what `QLocalSocket`
  uses, so the server side stays the same). Import QtWidgets and create `QApplication` only when this copy is the one that
  stays. Keep the lock file and the `started` timestamp exactly as they are.
- **Expected:** ~80-140 ms off every open while the app runs. More on Windows, where Python and Qt start more slowly.
  Measure with `drive.py` (warm `arrived` and `second_copy_exit`).
- **Risk:** low to medium. `test_open_files.py` covers the hand-over. On Windows, a `QLocalSocket` without an event loop
  must still be usable for blocking calls: check on GitHub's Windows run.

### P2. Get the sound system ready before the first song (first song of every session)
- **Done in V6.05** (`MainWindow.warm_up` → `PlayerTab.warm_up`; device not opened early; EQ maths early only when on).
  Mac, app open, first song: 132 ms EQ off (was 201), 135 ms EQ on (was 501). Cold: 532-549 ms EQ off (was 585-613),
  911-932 ms EQ on (was 964-990). Starting the EQ import at the very start of a cold open was tried and dropped (window
  0.35 s later). Windows not measured.
- **Now:** the Player creates its `AudioOutput` (sound thread, Qt Multimedia) on the first Play (~80 ms). The output device
  opens on the first song (~50-70 ms). The equalizer's numpy/scipy import (`output._preload_eq`) only starts when
  `AudioOutput` is created, so with the EQ on the first song waits ~260-400 ms for it. **New users have the EQ on by
  default** (`logic.EQ_DEFAULTS['eq_on'] = True`); the owner currently has it off.
- **Do:** shortly after the window is up (for example a `QTimer.singleShot` of ~1 s, or immediately when the app was started
  to open songs), create the Player's `AudioOutput` and start the EQ import in the background. Opening the device itself
  early is optional: measure first, because it can wake Bluetooth headphones. Never do it on the window's thread.
- **Expected:** the first song after start-up starts like the others: ~130-150 ms less with the EQ off, ~400-550 ms less
  with it on. Cold open ~0.62 s → ~0.45 s or better.
- **Risk:** medium. Memory goes up by ~40-60 MB earlier (numpy/scipy). That may be wrong for someone who never uses the
  Player: preload the EQ only when it is on. Start-up must not get slower: re-measure the window timing.

### P3. Show the window sooner on a cold start
- **V6.1, partly.** Found on the real display: the Settings page took 53 ms because it showed a widget before it had a
  parent (a stray window). Fixed: first paint ~363 ms (was ~380), cold open first sound ~15 ms sooner. Step 1 (lazy
  Activity log) gained ~5 ms only (the 25 ms is Qt's text engine starting, paid by the next text field): dropped.
  Step 3 (`tools.downloader.logic` later): its cost is mutagen, imported next by other tools anyway: dropped. Step 2
  (other pages after `show()`): upper bound ~93 ms sooner window (270 ms), not done: the ~80 ms of page building would then
  run while a song opened with the app starts (dropout risk with a 40 ms buffer), the sidebar needs placeholder pages, and
  tests reach into pages right after `MainWindow()`. Owner's decision.
- **v.8.6.2, step 2 done** (owner approved): only the first page is built before `show()`, the others one per event-loop
  turn after it (after the first sound when songs were opened, so no dropout risk), and a tool's code is imported only
  when its page is built. Windows, offscreen, busy machine, `bench.py` 2×3 runs: window build 507-561 → 267-300 ms,
  show + first paint 51 → 29-44 ms: the window appears ~250 ms sooner. Tests keep `MainWindow()` (all pages at once).
- **Now:** ~370 ms from Python start to first paint. Window build ~140 ms, show ~75 ms.
- **Do, in order of safety:**
  1. Create the Activity drawer's contents (the job list and the log view) when it is first opened. Buffer log lines until
     then (~25 ms).
  2. Build the pages that are not shown first after the window is visible (the Player first when songs were opened). In
     V2.6 this was measured at only ~40 ms gain and judged not worth the risk; with five pages now, measure again.
  3. Check whether `tools.downloader.logic` (14 ms to import) can be imported when the Download page first needs it.
- **Expected:** 30-80 ms off every start. Measure with `bench.py`'s start-up rows and with a real display (see 2.2).
- **Risk:** medium. Tests that reach into pages right after `MainWindow()` will need the pages built.

### P4. Player: cheaper list updates for very large queues
- **Done in V6.2** (`_append_rows`). Adding 10 songs: 300 → 11 ms to 1.5; 2,000 → 60 ms to 4; 5,000 → 149 ms to 9.
  Filling an empty list is unchanged (67 ms at 2,000). Note: bench.py's "longest window freeze while adding" (~70 ms) is
  the same at 300 and 2,000 songs, so it is not the list: most likely the 7 tag-reading threads holding Python's lock
  while the window waits. Not investigated further.
- **Now:** every add or remove redraws the whole list (`_refill`): 62 ms at 2,000 songs, on the window's thread. Adding
  2,000 songs freezes the window for at most ~67 ms.
- **Do:** only if the owner uses queues in the thousands: add new rows instead of redrawing everything when songs are
  appended at the end (the common case), and keep `_refill` for reordering.
- **Expected:** removes the freeze at 2,000+ songs. Hardly noticeable below 1,000.
- **Risk:** medium (nested folder rows from V5.6, play marks, expanded state).

### P5. Library: find out why saving in parallel gains so little
- **Profiled at V6.2, nothing changed (owner's decision).** 20 files (18 MP3, 2 FLAC), per-step sums:
  `audio_fingerprint` (run twice per file, before and after writing) is ~92% of the time: 441 of 481 ms one at a time.
  It is ~0.3 ms for an MP3 (bytes hashed in Python) but runs ffprobe for every other format: ~108 ms for a 30 s FLAC,
  94-112 ms for a typical 4-minute FLAC (16 or 24 bit), ~730 ms for a 4-minute FLAC made from an MP3 (ffmpeg's FLAC
  reader is slow on it; `ffmpeg -f streamhash` is just as slow), ~63 ms for a 4-minute M4A. The 2 FLAC files' four
  ffprobe runs are the critical path, which is why 7 workers gain only ~1.8x.
- The manifest is **not** the main cause: ~0.6 ms per file with an empty list; with 5,000 entries ~3 ms per file (the
  whole JSON is rewritten under the lock each time), 54 ms of lock waits for 20 files at 7 workers. Writing it once per
  batch would save ~60 ms per 20 files: small, and it touches the manifest's crash safety. Not recommended.
- **Proposed, needs the owner's OK (ground rule 6):** fingerprint FLAC by hashing the bytes after its metadata blocks (as
  MP3 already does between ID3v2 and ID3v1): ~30 ms for a 32 MB file instead of 94-730 ms, and byte identity is a
  stronger proof than packet hashes. Needs care with an ID3v2 tag in front and ID3v1 at the end. A file whose check
  would wrongly differ is refused (an error), never silently saved, so a mistake would be safe but annoying.
- **Now:** the Library already saves several files at once (`logic.save_many`, `file_workers()` = 7 here). Even so, 20
  files took 289 ms against 523 ms one after the other, only ~1.8× faster with 7 workers.
- **Do:** profile `save_many`. Possible causes: the `NameOrder` publish step waiting in name order, the `OutputGuard`
  manifest lock (`core/safety.py`: one lock and one manifest file write per file), or mutagen work holding the GIL. If it
  is the manifest, write it once per batch or less often, keeping its crash safety.
- **Expected:** up to ~3× faster saving of big batches, if the cause is the lock.
- **Risk:** medium: the manifest protects against overwriting the owner's files (ground rule). Do not weaken its checks.

### P6. Convert: measure the app's overhead against plain ffmpeg
- **Profiled at V6.2, nothing changed (owner's decision).** Extra work around the real encode (pink-noise MP3 source with
  a cover): 30 s → MP3 ~147 ms (whole 299 ms), 30 s → FLAC ~202 ms (365), 4 min → MP3 ~268 ms (1.33 s), 4 min → FLAC
  ~704 ms (1.87 s). Fixed part ~130 ms: three ffprobe runs (source, trial, result) 64 ms, the 0.25 s trial encode 24 ms,
  `stated_length` of the source 21 ms. The part that grows: `media.decoded_samples(result)` (the "output is shorter than
  the original" check, V3.1) decodes the whole result: 37 ms (30 s MP3) to 578 ms (4-minute FLAC).
- Options: (low risk, ~21 ms per file) take the source's stated length from the first probe instead of a second ffprobe
  run, or run it while ffmpeg encodes; (needs the owner's OK, a verification change) take the result's length from
  ffmpeg's own final `-progress` report instead of decoding the result again (saves 37-578 ms per file).
- **Now:** ~344 ms for a 30 s song to MP3. How much of that is the app (ffprobe before, checks after) and how much is
  ffmpeg was not separated.
- **Do:** time the bare ffmpeg command that `Engine.convert` builds against the full call. If the extra checks cost more than
  ~50 ms per file, see whether one ffprobe can be skipped or reused (for example the one done when the file was added).
- **Risk:** low.

### P7. Small items (do only if time allows; low value)
- **Measured at V6.2, all dropped.** `TICK_MS` 10 instead of 5: CPU while playing 2.3-3.9 % instead of 2.6-4.0 % of one
  core (noise-level, not the expected halving), so not worth the dropout risk. BPM & Key already decodes at
  `dsp.RATE` (22,050 Hz mono, ffmpeg resamples): nothing to gain. Memory: one 10-minute file peaks the process at ~350 MB,
  four at once ~780 MB (~150-300 MB per worker): fine with today's 7-8 workers on the owner's machines; do not raise it.
- The sound thread wakes every 5 ms (`output.TICK_MS`) while playing (~3.6 % of one core). 10 ms with the same 40 ms
  buffer would roughly halve that. Risk: dropouts on a busy Windows PC: test on the owner's PC.
- BPM & Key decodes at full rate (43 ms of 74 ms per 30 s song). Decoding at the lower rate the analysis needs (if it
  resamples anyway) would speed up large batches. Check `tools/analyzer/logic.decode` and `dsp`.
- Analyzing 16 files at once made the benchmark process peak at ~500 MB. Check memory per worker for 10-minute files
  (`MAX_SECONDS = 600`) before raising the number of workers.

### Not worth doing (measured, already fast)
Tag reading, folder scanning, the Library's table, page switching, the equalizer's maths, idle CPU, memory at start-up.

---

## 4. Not covered (do these first on the next round if possible)

- **Windows.** Nothing here was measured on the owner's Windows PC (i9-12900K). Run `perf/bench.py` and
  `perf/open_timing/drive.py` there (Python start-up and process creation are slower on Windows, so P1 and P3 may matter
  more there). `verify.py` with real Explorer timing is the open question from V5.3-V5.75: how far apart Explorer really
  starts the copies.
- **A real Finder double-click.** The tools start the app from the command line, which skips ~0.1 s of macOS launching the
  `.app`. The launcher (`Audio Multitool.app/Contents/MacOS/AudioMultitool`, a shell script) adds a `sh` start.
- **Downloads** (network bound; yt-dlp's own start-up ~0.5-1 s was not measured). **V6.4:** a YouTube playlist
  downloads in parts at the same time (16-song album 31 s → 16 s on the Mac); `--concurrent-fragments` measured as
  no gain for YouTube audio. See ARCHITECTURE.md 8.1.
- **Bluetooth outputs** (opening can take ~2 s per ARCHITECTURE; P2's early opening would matter most there).
- Very long files (DJ mixes) in the Player and BPM & Key.

---

## 5. Rules for the session doing the work

- One item per `codex/` branch. Version bump by the rules in CHANGELOG.md, a plain-language CHANGELOG entry with the
  before and after times, ARCHITECTURE.md updated in the same commit, then push. The owner has said to merge into `main`
  once GitHub's Windows and macOS tests pass.
- Run `perf/bench.py` (and `drive.py`/`verify.py` for P1 and P2) before and after, and put both numbers in the commit
  message or the changelog. Keep a change only if the measurement shows the gain. Remove it if it does not.
- Never trade correctness for speed: opening several songs must still play one song and queue the rest without
  interrupting (`verify.py`), and nothing may block the window's thread.

---

## Round 2 (v.8.6.1, 17 December 2026, Windows)

First Windows measurement. Four read-only audits (start-up, GUI thread, Player, work code), then six fix sessions.
Baseline `perf/results-windows.json` (v.8.6.0, quiet machine). `perf/bench.py`, before → after, quiet machine:

| | v.8.6.0 | v.8.6.1 |
|---|---|---|
| Show + first paint | 133 ms | 44 ms |
| Page switch | 18-46 ms | 3-10 ms |
| `media.collect` 300 songs | 82 ms | 7 ms |
| Convert 30 s → MP3 / 16 at once | 935 ms / 3.1 s | 793 ms / 2.6 s |
| EQ import before the first song (flat EQ) | 1,031 ms | 4 ms (scipy only when a band moves) |
| Player: add 300 / `_refill` 300 | 554 / 77 ms | ~310 / 17 ms |
| Library: add 300 | 375 ms | ~245 ms |
| Player: longest freeze while adding 300 | 74 ms | ~130 ms (`check_programs` on the GUI thread now overlaps tag reading; fix in progress) |

From the sessions' own A/B (busy machine): Next/seek pause in the sound engine ~300 → ~1 ms (Windows `taskkill` now on a
helper thread); idle wake-ups 200/s → 0; light↔dark ~0.95 → 0.35 s; Download 1,250 rows 29 → 0.4 s; Convert 7 → 4
program runs per file (all checks kept); play command at 2,000 songs ~500 → <1 ms; covers decoded off the GUI thread.
Details per area: CHANGELOG v.8.6.1.

**Lessons:** a Windows program start costs ~45-60 ms (~120 ms with 8 at once), so program counts matter more than
work; ffmpeg from Chocolatey/Scoop is a launcher, so killing only the PID leaves the real ffmpeg running (keep `/T`);
`design/shots_qt.py` on the real platform played alert sounds (now `design/silent.py`).

**Waiting for the owner's decision:** drop Convert's trial encode (~90-155 ms/file); build pages other than the first
after `show()` (~250-300 ms sooner window); yt-dlp folder build instead of the one-file exe (1.4-2 s per start, not
measured); merge rapid seeks (holding an arrow key sends ~30 seeks/s). Not measured: Mac, real screen, sound by ear.

**Owner's decisions, done in v.8.6.2 (Windows, offscreen, 30 s FLAC, median of 5):** Convert's trial encode dropped;
every check is made on the finished file instead, and a cover the format rejects costs one full encode before the retry
without it. MP3 645 → 507 ms, FLAC 390 → 280 ms per file. Rapid seeks merged (`SEEK_EVERY` 80 ms, newest wins): 30 seeks
in 1 s started 20 ffmpegs before (some already merged within one tick), 13 after.

## Round 3: yt-dlp folder build (v.8.6.2, 17 December 2026, Windows)

Official builds of yt-dlp 2026.12.12 (SHA-256 checked against `SHA2-256SUMS`), `yt-dlp --version`, 5 runs each,
seconds. Cold = a fresh copy in a new folder each run (includes the virus scanner's first look).

| Build | Cold | Warm |
|---|---|---|
| one-file `yt-dlp.exe` | 2.67, 2.79, 2.84, 2.84, 2.97 | 2.18, 2.36, 2.19, 2.17, 2.22 |
| folder `yt-dlp_win.zip` | 2.05, 2.09, 1.93, 2.02, 2.12 | 0.63, 0.67, 0.63, 0.64, 0.69 |

About 1.5 s saved per start once warm, so setup now installs the folder build. `yt-dlp -U` on the folder build was
tried (down to 2025.12.08 and back): it replaces the whole folder and leaves a `yt-dlp.exe.old` it removes later.
