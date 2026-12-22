# Test results history (section 12)

> Moved out of ARCHITECTURE.md on 10 December 2026 to keep that file short. Section numbers are the old ones;
> the map of which file holds which section is at the end of ARCHITECTURE.md.

## 12. Tests

- v.8.10.0 (22 December 2026): audit and improvements (`codex/night-polish`, see `docs/AUDIT-2026-12-22.md`). Windows, local,
  headless, in 12 parts, 5 at a time and at low priority: **3487 passed, 26 skipped**, no failures (be7466a changes only one test after that
  run). GitHub on the branch (be7466a): Windows **3488 passed, 25 skipped**; Mac **3434 passed, 84 skipped**; app builds green on
  both. The Mac found only wrong assumptions in tests (two look-alike names are one file there, message boxes have no title).
  Tests that failed on a busy computer were made independent of its speed, not repeated until green.
  Three hostile reviews of the code that writes music (567 tag writes, 200 lossless conversions compared sample by sample).
  Looked at with hidden pictures: 9 pages in English light 1280×800, Spanish dark 960×600 and Spanish in Pocket 1280×800.
  Not covered: listed in section 5 of the audit.
- v.8.10.0, the silent death of the Windows test run (22 December 2026, `codex/ci-crash-fix`): cause and rules in `docs/lessons.md`
  ("Never let Windows start a damaged `.exe`"). Found with crash dumps from GitHub: in both dumps read, two threads were in
  the same Windows function. New `tests/test_damaged_programs.py` (19) and one test in `tests/test_setup.py`. Repeats on GitHub
  of the window tests in `tests/test_setup.py`, 4 at a time: before **147 of 6,878** runs died, with only Windows' error box
  switched off 51 of 3,007, with the fix **0 of 7,017**. The same repeats showed a second fault, an ordinary failure in
  `test_after_an_install_a_settings_path_that_is_gone_is_cleared` (60 of 7,017; "Announce a job before starting it"): fixed too, and
  with both fixes **8,603 of 8,603** passed. Full run on GitHub (before the second fix): Windows **1834 passed, 18 skipped**.
  `tests.yml` now prints the real exit code and, after a silent crash, where it happened. Not covered: the owner's PC
  (no repeats there, on purpose) and the message for a damaged program by eye.
- v.8.9.0 (21 December 2026): six skins (`codex/skins`). New `tests/test_skins.py` (69: every skin loads and has its words, roles
  and contrast in light and dark, fonts and licences, a faulty skin falls back, live switch and back, every page fits 960×600
  in each skin in English and Spanish, the picker by mouse and arrow keys, setup step, saved setting, no skin fonts loaded at
  start). Windows, local, headless, in 12 parts at once: **1814 passed, 19 skipped**, no failures. Default look compared pixel
  by pixel with v.8.8.2 (46 pages, light and dark): only the new Settings row, version numbers, the drop-down arrow in the
  dark and the removed line above Activity's tabs differ. 20 pages looked at in the five new skins, light and dark, and
  reviewed by a second reviewer who saw only the pictures; its findings were fixed or are listed in `docs/skins.md`. Not
  covered: a real Mac, a real window with the mouse, high-DPI screens, the packaged app.
  Released 21 December 2026 from `main` (b5445e5). GitHub: Windows **1815 passed, 18 skipped**; Mac **1814 passed, 24
  skipped**; app builds and setup downloads green on both. The owner tried all skins on Windows and approved them; no
  errors when switching. The test program's silent deaths on GitHub's Windows machines were still open then; solved in
  v.8.10.0 (above).
- v.8.8.2 (20 December 2026): clearer wording (proper plurals in English and Spanish, Settings → Programs row, shorter status bar) and Player polish (album column, EQ button icons) (`codex/visual-polish`, `codex/version-8.8.2`). Tests updated for the new wording. GitHub: Windows **1746 passed, 18 skipped**; Mac **1745 passed, 24 skipped**. Look checked with hidden screenshots (English, light). Not covered: Spanish and dark screenshots of the changed rows, and the Mac by hand.
- v.8.8.1 (20 December 2026), first stable release: labelled sound-output key (`codex/output-label`). New tests: the key's words (default, chosen, not connected, long and "&" names), a stable release is found by the updater on both systems. GitHub: Windows **1746 passed, 18 skipped**; Mac **1745 passed, 24 skipped**. Look checked with hidden screenshots (English, Spanish at 1000 px, dark at 960×600). The owner tried the v.8.8.0 features on the PC and the MacBook. Not covered: the new key by hand.
- v.8.8.0 (20 December 2026): Save to original (`codex/edit-originals-core`, `codex/save-to-original`), Convert next to originals (`codex/convert-beside-originals`), own EQ presets and the Player's own sound output (`codex/eq-presets` via `codex/output-device`). New tests: `tests/test_originals.py` (guard: refusals, put-back, mid-swap name taken, cancel, log; 24), `tools/library/tests/test_save_original.py` (16, every format, stand-in Recycle Bin), `tools/converter/tests/test_convert_beside.py` (9) and the Player's preset and output tests. Each part had an independent review; findings fixed before merging. GitHub on `main`: Windows **1744 passed, 18 skipped**; Mac **1743 passed, 24 skipped**. Not covered: real sound devices and a real game, the real Recycle Bin by hand, the Mac by hand (whether macOS keeps an output's id after reconnecting).
- v.8.7.2 (20 December 2026): shuffle Next never steps to the next list song (`codex/shuffle-next`) and opening a song already in the Player plays that entry (`codex/explorer-no-duplicates`). GitHub on `main`: Windows **1659 passed, 18 skipped**; Mac **1658 passed, 24 skipped**. Not covered: the real window and Explorer by hand, the Mac by hand.
- v.8.7.1 (19 December 2026): volume click-to-jump, bring-window-forward switch, second double-click plays (`codex/volume-click-jump`). New tests: volume click (1), `tests/test_open_files.py` (second double-click at 1, 1.5 and 2 s plays; a 40-copy selection still queues; window restored unless the switch is off; the copy Explorer starts allows the front; 7 in all), and the downloader tests now run without yt-dlp installed (34 failed on a PC without it before). GitHub: Windows **1536 passed, 18 skipped**; Mac **1535 passed, 24 skipped**. Not covered: the real restore and raise of a minimized window on Windows, the real timing of two Explorer double-clicks, the Mac by hand.
- v.8.7.0 (18 December 2026): right-click Add to queue (`codex/right-click-queue`): new `tests/test_right_click_queue.py` (8: registry entries for every audio type and folders, removal leaves other apps alone, off/on/moved state, a selection gathered in order and never played, held until the window exists, a real hand-over from another copy, the Player adds without playing, the Settings switch). GitHub: Windows **1529 passed, 18 skipped**; Mac **1528 passed, 24 skipped** (the first Mac run failed: the switch test called Windows' Explorer refresh; fixed). The owner tried the real Explorer menu on Windows (19 December 2026): Add to queue worked. Not covered: a very large folder's reading time.
- v.8.6.1 speed round, Player page (17 December 2026, `codex/speed-player-page`): new `tools/player/tests/test_list_speed.py` (6: a song change touches at most two song rows and leaves the list as a full redraw would, also after a failed song and a theme switch; the play command goes out before the list is redrawn; songs at the end appended without a redraw, a late selection part sorted in redraws; covers decoded at most the size shown, on the `player-cover` thread; a 5 ms ticking thread still runs at least half as often as when idle while covers decode (GitHub's Mac failed the first version, which timed the longest single wait), skipped on a computer where one decode takes under 40 ms) and 1 in `tests/test_folders.py` (`FolderTree.adding()` makes the same rows with one insert). Windows, local, headless, with other sessions' tests running at the same time: **1447 passed, 18 skipped, 3 failed** in 651 s; the 3 were version checks that saw 8.6.0 because the version was raised during the run; `tests/test_packaging.py` + all Player tests afterwards: **478 passed**. Not covered: covers on a real screen (compared by numbers: under 0.5/255 average difference after scaling), the Mac (GitHub only).
- v.8.6.1 (17 December 2026): speed round, start-up and page switching (`codex/speed-startup-ui`). Windows, local, headless: **1455 passed, 18 skipped** in 387 s (12 new tests in `tests/test_speed_round.py`; they fail on the old code). Hidden screenshots (`design/shots_qt.py`) compared pixel by pixel with v.8.6.0: same except the version number and run-to-run noise (the Player's animated bars, program-check timing). Not covered: a real screen, the Mac by hand, a computer that really sends each click twice.
- v.8.5.1 (16 December 2026): three fix branches merged on `codex/v8.5.1` (`codex/fix-licences`, `codex/fix-small`, `codex/fix-player-theme`) plus doc fixes. Windows, local, headless: **1364 passed, 18 skipped** in 259 s (19 more tests than v.8.5.0: licence checks in `tests/test_packaging.py`, `tests/test_small_fixes.py`, `tools/downloader/tests/test_paste_errors.py`, `tools/player/tests/test_look.py`). Not covered: the Mac menu-name log (simulated only), the red paste notes (judged by eye), the Player look on a real Mac (hidden screenshots only), Qt's own third-party notices (not shipped).
- v.8.5.0 (15 December 2026): complete new look "Hi-fi silver" (foundation + list pages + Player + app screens + polish, five `codex/hifi-*` branches). Windows, local, all merged: **1345 passed, 18 skipped** in 222 s; GitHub Tests (Windows and macOS) and Build apps green on `main`. Screens checked with 45 hidden screenshots (`design/shots_qt.py`). Not tried: hover/focus looks by mouse, the real title bar and tray menu, animation feel, the Mac by hand.
- v.8.4.2 (12 December 2026): a damaged settings file is kept aside and reported (`codex/settings-recovery-licence`, `core/settings.py`, `tests/test_settings_recovery.py`, 14 new tests) and the GPL-3.0 licence files go into the packaged app (`tests/test_packaging.py`, 1 new test). Windows, local: **1336 passed, 18 skipped** in 151 s. Each recovery test was checked by breaking the code on purpose (saving over a held file, not moving the file aside): tests failed every time. Not tried: a real build with the licence files inside (GitHub's Build apps run checks it), the note's look in the real window (checked in tests only), the Mac.
- v.8.4.1 release (12 December 2026): a click that reaches the window twice is counted once and double-clicks are rebuilt on those computers (`codex/double-click-guard`, `core/widgets.py`). GitHub: Windows 1321 passed, 18 skipped; macOS 1323 passed, 21 skipped. Found on the owner's PC with a trace (two presses per click, different clocks); not reproducible headless, so the real mouse is checked by the owner only.
- v.8.4.0 release (11-12 December 2026): the translation finished (Convert, BPM & Key, Player, Activity, bottom bar,
  window messages, tray). Full local Windows run before the merge: no failures. GitHub on the merged `main` (run
  48983555650): Windows and macOS both green. Checked by eye at 960×600 in Spanish: Convert, BPM & Key, the Player with
  the equalizer and in the big view, the Activity drawer and bottom bar; not by eye: the mini player, the sidebar dock,
  the tray menu, the Mac. `core/safety.py` (OutputGuard) messages were left in English on purpose.
- v.8.4.0, Spanish (Mexico) translation started and the owner's button rule (`codex/spanish-language`). New
  `tests/test_language.py` (33): every English text has a Spanish one with the same `{fields}`, none empty or left in
  English (names on an allow-list), no Spanish-only names, switching and back, a missing text falls back to English and
  is noted once, plurals, the computer's language list, the saved language used at the next start (sidebar, Settings
  groups), Qt's own words in Spanish, the language step first on a first start (even with every program found) and with
  Run setup again, the computer's language picked, a hidden start asking once shown, Settings → Language saving and
  offering Restart now, Restart now starting a new copy (and doing nothing when the window stays open), the setup window
  in Spanish with no cut-off buttons, the Settings button's version stepping aside. `tests/test_layout.py`'s 960×600
  page checks now run in English and Spanish. `tests/test_controls.py`: every button kind has hover steps, only joined
  buttons and the Windows window buttons lose their corners, every button in the window fades its hover look, the Switch
  fades. Full Windows run: 1269 passed, 18 skipped. Checked by eye on Windows (real fonts, 960×600): the setup window's
  two steps and Settings in both languages, the other-language case with Restart now; the sidebar's "Configuración"
  touched the version number, now fixed. The test platform has no real fonts, so the sidebar names are not measured
  automatically. `launch.start_new_copy` was tried for real on Windows (a detached pythonw copy started in Spanish
  and loaded every part); not tried: clicking Restart now in the real window, the Mac by hand, hover fades by eye.
  Start-up (Windows, `build_time` of the window, 8 runs each): about 5 ms more than `main` (~600 ms, ~1%), inside the
  run-to-run spread; the computer's language is only looked up before a language is saved (~1.3 ms).
- v.8.3.2, Windows window animations, fullscreen and frame outline. The focused run passed all 132 tests. New tests
  cover F11 from normal and maximized windows and interrupting the fullscreen fade with motion off. Native Windows
  checks at 100% and 150% scaling covered the maximize, minimize and restore commands, screen coverage, the saved
  window placement and the title bar hit tests. The border setting was also checked before first show and on reopen.
- v.8.3.0, integrated title bar (`codex/title-bar`). Regression tests cover the Windows caption controls, their
  accessible names and state changes, and Close to tray on and off. The focused run passed all 92 tests. The full
  Windows run had 1217 passed, 18 skipped and 6 failed. The same six failures reproduced on the starting commit in
  this sandbox, where the file-handoff tests could not use named pipes and the file-association test could not write
  to the registry. Native Windows checks at 100% and 150% scaling covered button placement, minimize and restore,
  resize and drag hit tests, and double-click maximize. Native messages opened the system menu by right-click and
  through the Alt+Space command. The look and interaction on a real Mac still need checking.
- v.8.2.0, the redesign's last animations (branch `codex/animations`): in `tests/test_motion.py` 4 (a new row covered at
  first, its cell widget too, part-way at half time and fully shown at the end with the layer deleted (pixel); rows
  added mid-fade join it and the first carries on; 300 rows at once fade only the first 60; nothing moves without
  motion, while the list is hidden or just after start-up); in `tests/test_controls.py` 2 (text, drop-down and number
  boxes' hover outline at each step and at the end (pixel), not over a focused box, nothing without motion; tooltips
  see-through with a round corner (pixel)); `tools/player/tests/test_levels.py` (3: the bars' movement sampled at the
  start, half-way, the top and back; moving while playing, standing still where they were when paused (pixel); the
  timer only while playing, shown and with motion on); `test_big_view.py`: the play controls in the middle in both
  views; each list page's `test_page_layout.py`: added files fade in (Library, Convert, BPM & Key through their real
  loading; Download's row and its progress bar). Local Windows full run: **1219 passed, 18 skipped, 1 failed** in 127 s:
  the start check saw 8.1.0 because the version was raised to 8.2.0 while the run was going; re-run afterwards with
  the changed areas (packaging, motion, controls, the Player, the four page layouts): **556 passed**. **By eye:** a
  picture of the Player's list with the level marks and the centred controls, and of a tooltip (test fonts only).
  **Not checked:** the movement by eye in the real app, real mouse hover, a real Mac.
  GitHub: Tests green on Windows and macOS (run 48878722003); released as V8.2.0 from Build apps run 48879312965.
- v.8.1.0 redesign step 7, the app icon: new `tests/test_icon.py` (13, one Mac-only): every size is square with see-through
  rounded corners and a filled body, `app_icon()` holds 16-256 px, four bars and the dot in the text colour at 32 px
  and up, three bars and nothing light at 16/20/24 px (pixel), colours from the palette, the .ico holds every size in
  `ICO_SIZES` (256 px as PNG), the .icns is written (Mac only, needs `iconutil`). Local Windows full run:
  **1206 passed, 18 skipped** in 115 s. GitHub's first run: Windows green; macOS 1 failed (the Camelot tag outline pixel test: the 1 px outline was drawn half-strength on two pixels there), fixed by drawing the tag on half-pixel positions (`TagDelegate`), 1206 passed again locally. **By eye on Windows:** the icon at 16, 24, 32, 48 and 256 px on a light and a
  dark background. **Not checked: the Dock on a Mac.**
- v.8.1.0 redesign step 6 (branch `codex/redesign`): new `tools/library/tests/test_page_layout.py` (6: the shared
  toolbar, the tag tools on the editor's header line and its texts, Save buttons dimmed until there are edits, the
  accent edge on an edited row (pixel), one Export for ▾ menu, two lined-up field columns with the genre presets),
  `tools/converter/tests/test_page_layout.py` (4: Capabilities on the right, one "Convert to" strip, "Convert 3 files"
  following the selection, each row's bar (pixel)), `tools/analyzer/tests/test_page_layout.py` (2: BPM range on the
  right, Camelot tags (pixel), unsure tempo and note in the warning colour, "Analyze 4 songs"); in `test_motion.py` 5
  (page fade + rise and switching again half-way, the sliding sidebar marker, a menu fading in, a button's hover in
  three steps, nothing moving without motion); in `test_controls.py` 2 (rounded menus with a lit item under the mouse
  (pixel), hover steps for every button kind) and two more contrast pairs; `test_layout.py`: the editor's two columns
  at 960×600 and 1600×1000, the Library columns adding up to less than the list at 1440×900. Older tests moved to the
  new texts and controls. Local Windows full run after the last change: **1194 passed, 17 skipped** in 118 s. **By eye on Windows (real fonts):** Library with two edited rows and the Export for menu open (1440×900,
  and 960×600 top and scrolled down), Convert with a done / converting / waiting row, BPM & Key with made-up results
  (one unsure tempo), each at 1440×900 and 960×600: nothing cut off; Library and BPM & Key have no sideways scroll at
  1440×900. Not checked: a real Mac (fonts, the see-through menu corners, window opacity while a menu opens), the
  animations by eye in motion (only sampled by the tests), real mouse hover, a screen reader.
- v.8.1.0 redesign step 5 (branch `codex/redesign`): new `tools/downloader/tests/test_page_layout.py` (7: Paste inside the
  link box's top-right corner and pasting, one row with Download and its ▾ on the right, the ▾ menu = Download as album
  under the arrow, More options folding out with its three controls and remembered at the next start, the artwork window
  (made on first use, says why and stays for a non-SoundCloud link, closes and runs for a SoundCloud one, its Open
  folder), one Open folder ▾ opening upwards with Output / Albums, Clear list on the right, the busy state) and
  `test_a_flow_row_keeps_the_items_after_its_stretch_on_the_right`; two older tests moved to the new controls. Local
  Windows full run: **1172 passed, 17 skipped** in 123 s. **By eye on Windows:** the page at 1100×720 with More options
  folded and unfolded, the ▾ menu, the Open folder menu, the artwork window, and 960×600 unfolded (nothing cut off).
  Menus in those pictures were pasted onto the window picture (they are separate windows). Not checked: a real Mac,
  real mouse hover, a screen reader, a real download or artwork fetch through the page (faked in the tests).
- v.8.1.0 redesign step 4 (branch `codex/redesign`): new `tests/test_settings_page.py` (11: five groups of rows, no group
  boxes or check boxes left, switches named, lines only between shown rows, the 860 px column, fold-outs by click and by
  the ›, Programs summary and its opening by itself, created-files count, Status bar on by default, off = bar hidden and
  messages popping up 4 s in the corner (errors red, "Ready" not, Activity button only opens), remembered at the next
  start, Ctrl+J with the bar on and off, and the slide / rise / fade with animations on). Local Windows full run:
  **1163 passed, 17 skipped** in 117 s. **By eye on Windows:** Settings folded and unfolded at 1280 px, unfolded at
  960×600 (also with 30% wider text: nothing cut off, no sideways scroll), the pop-up and Activity with the bar off. Not
  checked: a real Mac (Cmd+J is Qt's Ctrl mapping, tested only through Qt), real mouse hover on the rows, a screen reader.
  Then the Activity Cancel fix: new `test_finished_jobs_have_no_cancel_in_activity_even_after_the_list_is_laid_out`
  (fails with the old row layout, passes with the holder); the six test files that touch Activity: **95 passed**; by eye:
  Activity with a finished job shows no Cancel. Full suite not run again for this small fix.

- v.8.1.0 redesign step 1 (branch `codex/redesign`): new `tests/test_controls.py` (41: Studio amber contrasts, one
  control height, dashed disabled buttons, the Switch (name, keys, 150 ms slide, hidden = no motion), painted check boxes
  (mark, 100 ms fill, inside lists), drop-down lists (rounded at first opening, wide enough, check beside the current
  item)); `test_access.py` sidebar focus ring now the text colour; `test_polish.py` quiet-button hover. Local Windows
  full run: **1144 passed, 17 skipped** in 104 s. Window build with the new style 0.316 s against 0.315 s before (median
  of 7, offscreen). **By eye on Windows:** every page, a selected row, Settings top and bottom, an open drop-down list on
  the real screen (round corners, no square shadow). Not checked: a real Mac (GitHub's tests only), the look on a light
  taskbar or other screen scalings, real mouse hover (the tests check the rules and colours).
  GitHub (4bb638d): Windows tests and Build apps green; macOS **1 failed, 1149 passed, 15 skipped**: the one-height test
  saw 32-38 px there (GitHub's off-screen Mac draws text much larger than a real Mac). Changed to check only "at least
  32 px" on a Mac; equal heights on a real Mac are still to be checked by eye. From here on the redesign runs GitHub's
  tests only once, at the end (owner's instruction).

- V7.7 update retries and plain connection messages (branch `codex/update-retries`): 3 new tests in
  `tests/test_update.py` (tried again and logged, a 404 not tried again, plain reasons); `test_update.py` +
  `test_setup.py` locally: 86 passed, 7 skipped.
- V7.55 mini player (branch `codex/miniplayer`). New `tools/player/tests/test_mini.py` (10): built only when first
  opened (and `tools.player.mini` not loaded with the window: `test_the_page_costs_nothing_at_startup`), opens and
  closes with the same window kept, a parentless always-on-top tool window, no keyboard ring at opening, stays while
  its window is minimised or hidden, closes with the app, its buttons, seek bar and volume drive the page and the fake
  sound card, it follows the page (song, artist, length, position, Play/Pause, volume, a cover arriving, an emptied
  list), shows a song already playing, the full-window button, its keys (Space, Ctrl+Right, Down, Esc), its place
  remembered and moved back onto a screen; plus `mini_pos` checks in `test_logic.py` and the tray entry (opens it with
  the window hidden; its button brings the window back on the Player page, focus on the window) in
  `tests/test_tray_autostart.py`. Local Windows runs: **1096 passed, 17 skipped** (before the last fixes), final
  **1097 passed, 17 skipped** in 107 s. GitHub (47e56f9): Tests **1097 passed, 17 skipped** (Windows), **1103 passed, 15
  skipped** (macOS); Build apps green on both (window up 0.79 s Windows, 0.99 s macOS).
  **By eye on Windows** (owner's PC, temporary settings and single-copy name; driven by a small script because the
  owner was using the PC): the mini player with cover, title, artist, controls and seek bar; a song without a cover
  (quiet square); the main window hidden to the tray with the mini player still on top and following Next and the
  volume; Pause; "Show the full window" bringing the window back on the Player page; Quit from the tray closing both;
  its place and the volume remembered at the next start. Found and fixed there: the Previous button had a keyboard
  ring when the mini player opened, the song title was repeated in the title bar, and coming back from the mini
  player put a keyboard ring on a button of the page. Window up (`packager/check.py --times 5`, source): 0.64 s before,
  0.63 s after. Not checked: a real Mac (only GitHub's tests), real mouse clicks and keys in the mini player (they
  need the screen; the tests press the same buttons and keys), the main window minimised by eye (tested offscreen).
- V7.45 self-update (branch `codex/self-update`). New `tests/test_update.py` (34; Windows skips the Mac `ditto` test, a
  Mac the Windows "folder in use" test): version numbers, fake release lists (newer, older, drafts, odd tags, missing
  zip, missing checksum, not a list), once a day, prepare from a fake source (placed next to the app, wrong checksum,
  no checksum, Cancel, zips without the app or with names outside its folder: nothing left behind), only the app's own
  GitHub downloads, the new copy's start check with a stand-in program (right version, wrong version, no report), the
  environment for a new copy, unwritable folder and Mac App Translocation, leftovers, **the helper script really run**
  on a fake app folder (swap and delete the old copy; roll back and restart the old one when the new one crashes; app
  that does not close; Windows: a file held open in the folder), a new copy confirming only its own update, Settings →
  Updates (source version: no buttons; check, notes, Update; nothing newer; the quiet check once a day and silent on
  errors; a release found earlier; Update as a Job with Cancel; folder that cannot be replaced → releases page), the
  bottom-bar note, Restart now, Later + a refused close stopping the helper, a helper that cannot start, after an
  update (confirmed, or not finished and explained). First full local Windows run: **1083 passed, 17 skipped** (3
  packaging tests failed only because the version was raised while it ran); final local run **1086 passed, 17 skipped** in 142 s. GitHub (158367c): Tests
  **1086 passed, 17 skipped** (Windows), **1092 passed, 15 skipped** (macOS: the helper tests ran with `/bin/sh`);
  Build apps green on both (window up 0.55 s Windows, 1.15 s macOS). The first Mac helper started the new app inside
  a command substitution that waited for the app to end; found by trying the line in Git Bash (2.1 s for a 2 s
  program) and fixed before that run. **End to end on Windows** (owner's PC, everything in a temporary folder:
  temporary settings and single-copy name, a local test release folder through `AUDIO_MULTITOOL_UPDATE_SOURCE`):
  installed a local packaged 7.45 build, published a local 7.5 build as a test release; the quiet check showed
  "Update available: 7.5" in the bottom bar after 5 s; the note opened Settings → Updates (notes, Update); Check for
  updates; Update downloaded, checked, unpacked and test-started 7.5 in ~5 s and asked to restart; Restart now →
  "Audio Multitool 7.5" was up within 3 s with "Updated to 7.5"; the folder held the 7.5 program, the temporary folder
  and the old copy were gone, `update-result.txt` said ok (the swap took ~1 s). Window up (`packager/check.py --times
  5`, alternating 3 times): packaged 7.35 0.69–0.72 s vs 7.45 0.71–0.73 s; source (copies in the same temporary
  folder) 0.87–0.94 s for both (the update code adds ~7 ms of loading; its heavy parts load only when used).
  Not checked: a real Mac (only GitHub's tests), antivirus other than Defender, an update downloaded from the real
  GitHub (the first one will be 7.45 → the next version).
- V7.35 Windows ffmpeg from Gyan's GitHub releases first (branch `codex/ffmpeg-github-first`). Real installs on the
  owner's PC: from GitHub (checksum b9bbbb3a…, same as gyan.dev's), and from gyan.dev with GitHub refused on purpose.
  The owner tried V7.3's setup window as a new user on the PC (PATH emptied, settings folder renamed): it opened and
  installed all three; ffmpeg from gyan.dev was slow, hence this change.
- V7.3 first-time setup (branch `codex/first-time-setup`). Local Windows (3.15.1): **1054 passed, 15 skipped** in
  111 s. New `tests/test_setup.py` (56): lookup order (Settings path → programs folder → PATH), the programs folder
  follows the test settings, `_env` PATH, Update yt-dlp uses the app's copy, six checksum formats, installs from a fake
  `Web` (placed and checked, only the missing program of a group, wrong or missing checksum, Cancel, a program that does
  not start, a failure while moving in, never overwrite, an address that leads elsewhere or to http, zip problems, zip
  names never used, leftovers swept, the mirror: used when the first site refuses, never after a wrong checksum,
  checked the same way), `check_runs` with a real program, the Mac signature check (faked `codesign`),
  `Web` with a fake opener (hashing, cut-off, too big, cancel, network errors, pin), the setup window (no window when
  all found, Install, Install all, failure + Try again, Cancel), Settings Install buttons and Run setup again, a gone
  Settings path cleared, no downloads on other systems. **Real installs** (`--online -k real_install`, owner's PC):
  ffmpeg 9.1 essentials (gyan.dev, and again through Gyan's GitHub releases with gyan.dev refused on purpose),
  yt-dlp 2026.12.06 and deno 2.9.9 from GitHub, each started; the installed yt-dlp updated itself with `-U`. First
  GitHub run: macOS installed all three for real (Riedl's ffmpeg: checksum and signature team KU3N25YGLU); Windows got
  "503" from gyan.dev every time (hence the mirror), and two window tests read the bottom bar while the Convert page's
  encoder check still showed there (the tests now wait for the page checks to end). Second GitHub run (92254c8):
  Tests **1054 passed, 15 skipped** (Windows), **1060 passed, 13 skipped** (macOS); Build apps green on both (window up
  0.47 s Windows, 1.28 s macOS, off-screen; every module, the setup window and trusted certificates loaded in the
  packaged copy); Setup downloads green on both (Windows: gyan.dev "503", so ffmpeg came from Gyan's GitHub releases).
  Window up (`packager/check.py --times 5`, source, owner's PC): 0.58 s before, 0.57–0.61 s after (the setup code adds
  ~4 ms of imports). The window's look was checked from pictures drawn off-screen with the real fonts.
  **Not checked:** a really fresh PC or Mac, the owner's Mac, antivirus reactions to the downloaded programs, the window
  shown on a real screen.
- V7.2 hand-over crash (branch `codex/lock-and-package`): GitHub's Mac run of V7.15's docs commit crashed with a
  segmentation fault in `QLocalSocket`'s deletion (`app/single.py`), after 127 tests; the earlier Mac run of the same code
  passed, and no other crash in the 100 runs before. Reproduced every time on Windows (3.14 and 3.15) with a script;
  fixed with `single.weakly`. New in `tests/test_open_files.py`: the crash case in its own Python (fails on V7.15, passes
  now) and "handlers do not keep `Incoming` alive". Local Windows (3.15.1): **1003 passed, 10 skipped** in 132 s.
- V7.15 packaged app, locked versions, Python 3.15 (branch `codex/lock-and-package`). Local Windows, owner's `.venv`
  (3.15.1, identical to `requirements-lock.txt`): **1001 passed, 10 skipped** in 187 s; on 3.14.8 before the pin moved to
  3.15: 986 passed, 10 skipped. GitHub (3.15.2): Tests **1001 passed, 10 skipped** (Windows), **1006 passed, 9 skipped**
  (macOS); Build apps green on both: every module, all five tool pages, numpy/scipy and Qt Multimedia loaded in the
  packaged copy, Mac `codesign --verify --deep --strict` passed. Window up (off-screen, `packager/check.py`): owner's PC
  packaged 0.64–0.74 s vs source 0.84–1.04 s; on screen both 1.1–1.3 s; GitHub Windows 0.88 s, macOS 0.97 s.
  New `tests/test_packaging.py` (15): lock and pin, what goes into the build, Start with Windows / Open with / Run tests /
  settings location when packaged (pretended with `sys.frozen`), the start check from source.
  **Not checked:** a real double-click of the downloaded builds, anything on the owner's Mac (Gatekeeper, Finder "Open
  with", Dock), Start with Windows at a real sign-in from the packaged exe, SmartScreen/antivirus on the GitHub build.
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
  `macos-latest`, Python 3.15 (from `.python-version`), ffmpeg + yt-dlp from Chocolatey / Homebrew, `QT_QPA_PLATFORM=offscreen`.
  It is the only place the Windows code paths are tested while the owner works on the Mac.
  On Windows it keeps crash dumps and prints the stack when the test program died ("Where it crashed").
- A test that presses `Ctrl+…` must release Ctrl afterwards (`qtbot.keyRelease(window, Key_Control)`),
  or Qt keeps Ctrl "held" and later tests that select table rows toggle instead (see `test_polish.press`).
- **A modal dialog in a test hangs forever** (nobody can click it offscreen). If a test
  hangs, look for `QMessageBox`/`confirm` being reached (e.g. in `closeEvent`).
- **A test that calls `theme.apply` ends with `theme.plain()`** (v.8.6.1): `apply` also sets the application's font,
  which outlasts the style sheet. Left behind, later tests measure sizes with the app's font but no sheet (on macOS the
  Player's smallest-window test came out 1 px too tall). `plain()` takes off the sheet, palette and font.
