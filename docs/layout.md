# Folder layout (every file)

Moved out of ARCHITECTURE.md section 3 on 12 December 2026 to keep that file short. A new file gets its line here in the same commit.

```
audio-multitool/
├── run.pyw, requirements.txt, pytest.ini, conftest.py (shared test fixtures: isolated settings, generated audio)
├── ruff.toml, pyrightconfig.json   The rules of packager/quality.py, each with its reason
├── requirements-lock.txt, .python-version   Exact package versions installed everywhere; the one Python version
├── packager/                The packaged app (docs/packaging.md): recipe.py (what goes in), audio_multitool.spec
│                            (PyInstaller), build.py, check.py (start check + timing), requirements-build.txt,
│                            run_tests.py (all tests, in parts), covered.py (which lines they reach), quality.py (mistakes, missing names, private data, security holes of
│                            packages; its programs: requirements-quality.txt), windows_build.py, mac_build.py (the MacBook, a backup), release.py,
│                            mac_icon.py (the Mac icon's design; results in assets/mac-icon), icon_picture.swift,
│                            hooks/first_hand_over.py (the Windows program's first step: song to the running copy)
├── README.md                The front page: what it does, pictures (docs/screenshots), install; docs/guide.md = every tool in
│                            detail, docs/from-source.md = setup for the source version, tests
├── CONTRIBUTING.md, SECURITY.md   How to report something or change the code; how to report a security hole, what the app protects
├── LICENSE, THIRD-PARTY-NOTICES.md   GPL-3.0 text; the libraries inside the app and their licences (both go into the packaged app)
├── CHANGELOG.md             Update log, newest first; version-number rules at the top
├── ARCHITECTURE.md          How the app is organized, in short
├── DESIGN.md                The look: why it is as it is, and the rules for anything that is seen
├── AGENTS.md / CLAUDE.md    Short rules for contributors and coding tools (CLAUDE.md just imports AGENTS.md)
├── docs/                    Long material, read only when relevant (map in section 17)
├── design/                  Development tools for the look, not part of the app (and not imported by it):
│                            style-tile.html (the approved Hi-fi silver style tile), shots_qt.py (hidden screenshots of
│                            every page: `python design/shots_qt.py [--only ...]`, saved in design/shots, ignored by git), preview.py (the pictures in README.md),
│                            scenes.py (the scene list + controls gallery; scenes_app.py, scenes_lists.py,
│                            scenes_player.py, scenes_tour.py hold each area's scenes, e.g. `download-paste-error`), gen_lucide.py (writes
│                            core/lucide.py from Lucide's SVGs), make_fonts.py (cuts assets/fonts from Google's variable fonts),
│                            doto_dots.py (plain dots for the display font), make_textures.py (the skins' textures), contact_sheet.py (many
│                            pictures on one), dark_tile_shots.py + dark_tile_sheet.py (the draft of the dark look, dark-tile/style-tile-dark.png),
│                            silent.py (mutes Windows alert sounds inside shots_qt.py's own process), clipboard.py (a clipboard of
│                            its own for the pictures: never the computer's)
├── perf/                    Measuring tools (not the app): accuracy.py with accuracy_measure.py, accuracy_sounds.py and accuracy-results.json (how right
│                            tempo, key, beats, voices, stretching and mixing are on made-up music; a quick part runs as a test), and speed:
│                            bench.py (start, pages, lists, songs, Player, DJ sets; against results-windows.json / results-darwin.json or another copy
│                            of the code), long_session.py (long use in short: leaks, how long the window stands still), memory.py (what the process
│                            uses now), no_sound.py (a sound output nobody hears, for all of these), open_timing/ (drive.py, verify.py, probe/ with
│                            sitecustomize.py: notes timings inside the app's own process); Windows, on an invisible desktop:
│                            hidden_desktop.py, cold_start.py and warm_open.py (a start with a song, app closed / open),
│                            in_use.py (skins, pages, lists)
├── .gitattributes (LF), .gitignore (caches, .venv, settings, shortcuts, icons, all audio/video/images)
├── .github/                 workflows/mac.yml: all Mac tests and the Mac app on GetMac, only on request (docs/packaging.md 5.1);
│                            workflows/mac-icon.yml: the Mac's icon; ISSUE_TEMPLATE/ (the forms for a problem and an idea), pull_request_template.md
├── .venv/, Audio Multitool.lnk, Audio Multitool.app/, assets/*.ico, build/, dist/   Generated locally; not in git
│
├── app/                     The window
│   ├── main.py              main(): hand-over, QApplication, language (use_language), theme, MainWindow, event loop
│   ├── texts.py             Texts of the window shell and the Settings page (+ texts_es_mx.py: Spanish, v.8.4.0)
│   ├── window.py            MainWindow, Navigator (sidebar + pages), ToolError page, LogSink, excepthook
│   ├── sidemenu.py          the narrow side menu: only icons (v.8.25.0)
│   ├── keys_window.py       F1: the list of every keyboard shortcut, page by page (v.8.10.0)
│   ├── placement.py         Where the window opens: size, place, maximized, last page (v.8.10.0)
│   ├── fullscreen.py        F11 seen as a movement: a sheet over the screen, both looks in a moving frame (Windows)
│   ├── dialogbar.py         The same strip for every window that opens from the app (Windows, v.8.19.0)
│   ├── titlebar.py          Main window's top strip, Windows window buttons and drag/resize hit tests, Mac drag
│   ├── registry.py          Finds tools/<name>/tool.py files; imports tool widgets
│   ├── parts.py             Shared look parts (v.8.5.0): status line with a Lucide icon, the red error block, problem
│   │                        rows, the window's questions with icons
│   ├── startfail.py         A start that fails: start-error.log and the system's message box (no Qt)
│   ├── activity.py          BottomBar, MessagePopup (messages while the status bar is off), ActivityDrawer,
│   │                        ActivityPanel (job list), LogView; ACTIVITY_KEYS (Ctrl/⌘+J)
│   ├── lostsongs.py         After a crash: names a song left without a file in its place, and where both versions are
│   ├── settings_page.py     Settings page: every setting's row and what it does, a method per section
│   ├── settings_overview.py Its overview (sections and how things stand in them), opening a section, the search (v.8.29.0)
│   ├── visualizer_settings.py  The visualizer's rows in Settings → Player, with the moving preview (v.8.37.0)
│   ├── layout_rows.py       Settings → Look → Button layout: a card per layout for all pages, folded under them a row per page
│   ├── layoutcards.py       The pictures of the layouts (also of the Player's and Download's own), the cards (setup too)
│   ├── selftest.py          Runs pytest in a subprocess for Settings → Advanced → Run tests
│   ├── handover.py          Hands files to the running copy before Qt loads (socket/pipe); server_name()
│   ├── focus.py             Brings the window forward when a song is opened from Explorer or Finder (v.8.7.1)
│   ├── single.py            One running copy: claim() (lock file + local socket), Incoming (files in order)
│   ├── fileassoc.py         "Open with" for audio files: Windows HKCU registry values; Mac document types + lsregister
│   ├── tray.py              Tray icon (Show / Mini player / Quit) while "close to tray" is on or after a hidden start
│   ├── autostart.py         Start with Windows: HKCU Run value starting run.pyw --background (or the packaged exe)
│   ├── launch.py            What starts this copy: .venv pythonw + run.pyw, or the packaged program (sys.frozen);
│   │                        start_new_copy (Restart now after a new language)
│   ├── startcheck.py        Only with AUDIO_MULTITOOL_CHECK: report what loaded once the window is up, then quit
│   ├── shortcut.py          Windows .lnk + .ico, or Mac .app + .icns
│   ├── startmenu.py         The app in the Start menu, and so in Windows' search (v.8.18.0)
│   ├── rightclick.py, rightclick_row.py   Explorer's right-click menu: a line per page (v.8.42.0), and its row in Settings → Windows
│   ├── moving/              The app moves itself to Programs / Applications (v.8.42.0): place, files, note, work, arrive, entries (no Qt), mover, panel
│   ├── trial.py             Testing only: a folder that stands in for Programs, the registry and the Recycle Bin
│   ├── openwith/            Which audio types open with the app (v.8.42.0): standard.py (in words), windows.py and mac.py (asking the
│   │                        system), beside.py (the small window beside Windows' page)
│   ├── headingmenu.py       The menu behind the page's heading: the DJ set's name (v.8.43.0)
│   ├── underpages.py        Smaller pages under a page in the sidebar (DJ sets), and the arrow that unfolds them (v.8.42.0)
│   ├── tour/                Guided tours (v.8.41.0): tours.py (which there are, start, end, putting the window back), guide.py (from step to
│   │                        step), veil.py (dim ground, holes, blocked clicks, the card's place), card.py, general.py (the tour of the app), texts
│   ├── setup/               Language step + installs missing programs (V7.3): texts.py (every text; Spanish in
│   │                        texts_es_mx.py),
│   │                        sources.py (publishers' addresses; no Qt), install.py (download, checksum, unpack,
│   │                        signature, test start, move in; no Qt), runner.py (install jobs), window.py (setup window),
│   │                        layoutstep.py (where the buttons stand), options.py (a few switches),
│   │                        firstlanguage.py (the first start's question, before the main window is built)
│   └── update/              Self-update of the packaged app (V7.45): texts.py (every text; + texts_es_mx.py), releases.py (GitHub's
│                            release list, versions, once a day; no Qt), where.py (where this copy of the app is: what an
│                            update replaces and what starts it; small, no Qt), prepare.py (can it be replaced, download,
│                            checksum, unpack, test start; no Qt), swap.py (helper script that swaps the app after it
│                            closes, its report; no Qt), runner.py (checks, update job, restart), panel.py (Settings →
│                            Updates, restart question)
│
├── core/                    Shared by every tool; tools import only from here
│   ├── __init__.py          __version__ (shown beside Settings and in the system window title)
│   ├── errors.py            MultitoolError and subclasses (messages are for the user)
│   ├── language.py          English / Spanish (Mexico): register, use, Plural, from_system (no Qt; v.8.4.0)
│   ├── texts.py             core's user-facing texts: errors, proc, widgets, Details window, cover picker, column menu,
│   │                        notes after adding files (bus), media and encode messages (+ texts_es_mx.py)
│   ├── objc.py              The few calls into macOS that Qt does not offer (Mac only)
│   ├── system.py            Windows/Mac differences (IS_MAC, settings folder, PATH, names, browsers, deno hint)
│   ├── settings.py          settings.json: load/save, per-tool sections, change listeners
│   ├── tidying.py           Python's collector of unused objects, on the window's thread only (else the app could end without a word)
│   ├── smallfile.py         The app's own small files (settings, lists, what it remembers): written whole or not at all (no Qt)
│   ├── safety.py            OutputGuard: the only way files get written; manifest of created files
│   ├── proc.py              Running ffmpeg/ffprobe/yt-dlp: find, run, stream, cancel (kill tree)
│   ├── winjob.py            Windows job objects: started programs end at once, and with the app (used by proc only)
│   ├── programs.py          The needed programs, the app's programs folder, which are missing (fast, no Qt)
│   ├── applog.py            The log on disk (activity.log, crash.log next to settings.json), written by its own thread
│   ├── jobs.py, parallel.py Background Job/JobManager; run_all (many at once, order kept), NameOrder
│   ├── links.py             Finding web links in pasted text; which links are the same thing
│   ├── media.py             ffprobe reading; audio fingerprints proving audio didn't change
│   ├── soundbytes.py        which bytes of a file are proven tags; everything else counts as sound
│   ├── folders.py, foldertree.py  Grouping songs by folder (no Qt); expandable folder/song rows
│   ├── encode.py            FFmpeg conversion engine (encoders, presets, validation, convert)
│   ├── tags.py              mutagen read/write for ID3, MP4, Vorbis, ASF, APE (+ WAV/AIFF chunks)
│   ├── tagcopy.py           Carries a song's tags over to its converted copy, between any two file types
│   ├── intake.py            Messages around adding files: cancelled, failed, files left out
│   ├── tagsave.py           One song's edited tags saved with every check (copy, own file, or the original)
│   ├── tidynames.py         Rules for cleaning names from the internet (Download and Library)
│   ├── playlist.py          Reading and saving .m3u8 / .m3u playlist files
│   ├── net.py               Opening web addresses: IPv6 and IPv4 race, Cancel works while connecting (setup, updates, covers)
│   ├── sound/               The sound engine: stream.py (ffmpeg decoder thread), output.py (sound thread, QAudioSink), eq.py (filters, volume), limiter.py, bands.py, texts
│   ├── coverart.py, volumeslider.py, timetip.py, latestyle.py  Covers as pictures; the volume line that can be clicked anywhere; the time above a playback bar; a new skin on hidden pages a moment later
│   ├── clip.py              Plays a short decoded piece of sound beside the Player (one change of a DJ set)
│   ├── bus.py               "Send to" and "Play" between tools (Qt signals)
│   ├── sendto.py            The "Send to ▸" submenu of the lists' right-click menus
│   ├── toolkit.py           ToolSpec (what a tool declares) and Context (what a tool receives)
│   ├── theme.py             Palette ("Hi-fi silver"), style sheet, app icon, .ico/.icns writers
│   ├── skins/               The eight skins: base.py (what a skin is) and mono.py, silver.py, tagger.py, playlist.py, jukebox.py, pocket.py,
│   │                        twoink.py, tracker.py (docs/look-and-feel.md)
│   ├── skinpicker.py, picturecard.py  The cards to choose a skin from (Settings and setup); a card with a picture, also for the layouts
│   ├── stepper.py           The app's one number box: −, the number, +
│   ├── fonts.py             Loads the app's own fonts from assets/fonts (before the style sheet)
│   ├── icons.py, lucide.py  Every icon: Lucide SVGs (lucide.py, generated) drawn in one colour (icons.py)
│   ├── visuals.py           The visualizer's looks: what was chosen, its colours, the drawing (v.8.37.0)
│   ├── covercolours.py      Up to three colours of a cover that can be seen on the page (v.8.37.0)
│   ├── style.py             AppStyle (Fusion + painted check boxes with a check mark, rounded drop-down lists,
│   │                        menus and tooltips, their opening animation, the hover fade of buttons and of text,
│   │                        drop-down and number boxes)
│   ├── widgets.py, flow.py, columns.py  UI helpers (incl. Switch, FoldButton, MenuButton, SplitButton,
│   │                        SettingRow/FoldRow/SettingGroup, ProgressCellDelegate, TagDelegate, RowFadeIn: new list
│   │                        rows fade in); wrapping button rows
│   │                        (add_stretch: right-hand part); resizable/hideable columns
│   ├── tour.py              What a guided tour is made of: Spot, Step, Tour (v.8.41.0); every tool describes its steps in its own tour.py
│   ├── buttonlayout.py      Classic, Top bar, Side column, Minimal: places a page's buttons (not the Player's; v.8.16.0)
│   ├── details.py, album_form.py        Shared Details window (Ctrl/⌘+I); CoverPicker
│   ├── unfold.py            A part of a page that opens and closes in place (fold-out rows, More options, EQ bands)
│   ├── rowfold.py           Folder rows that open and close smoothly, and their arrow (FoldingRows)
│   ├── rowshift.py          Rows that join, leave or move in a list fade and glide (ShiftingRows, `shifts`; v.8.28.0)
│   ├── rowdrag.py           Dragging list rows by hand: the line, the tag, scrolling (the Player's own rules: tools/player/dragging.py)
│   ├── motion.py            Animations: durations, ease-out, enabled() (setting, reduce motion, tests); blend
│   │                        (page change), popup_in (menus and drop-down lists opening)
│   └── startlog.py          Start-up timing log for starts with songs (startup-times.log, last 30)
│
├── tools/                   Each tool: __init__.py, tool.py (TOOL = ToolSpec), logic.py (no Qt), ui.py, cli.py +
│   │                        __main__.py (not the Player), tests/
│   ├── downloader/          + album_ui.py (Download as album popup), artwork_ui.py (SoundCloud artwork window), run.py (the
│   │                        links that download now, a list that can grow), unfinished.py (links kept for the next start),
│   │                        large.py (counts the songs of a playlist or channel before it starts),
│   │                        rows.py and columns.py (the list's rows and widths), progress.py (its bars, painted), notice.py (a quiet offer above the list),
│   │                        publish.py (songs into the output folder, never over a file), tidy.py (Tidy names and covers),
│   │                        texts.py (every text of the tool; Spanish in texts_es_mx.py)
│   ├── library/             + export_ui.py (Apple/Spotify export popup), history.py (undo and redo of unsaved edits),
│   │                        recovery.py (unsaved edits kept in case of a crash), tidy.py + tidy_ui.py (Tidy names…), rename.py +
│   │                        rename_ui.py (file names from tags), find.py (Find and the chooser), (core/narrow.py: button rows that stay on
│   │                        one line), pictures.py (pasted or dropped covers), texts.py (every text of the tool; Spanish in
│   │                        texts_es_mx.py; the export report file's lines stay English)
│   ├── converter/           texts.py (every text of the tool; Spanish in texts_es_mx.py)
│   ├── analyzer/            + tour.py, tour_example.py (the tour of DJ sets and its made-up songs), dsp.py (tempo/key maths, numpy only), memory.py (results remembered on disk), mixbar.py (only songs that mix), setorder.py + setlist.py (a DJ set's order; the set and its Undo; no Qt), setview.py + setrows.py + energyline.py + songpanel.py + swappanel.py + emptyset.py + savewindow.py (the DJ sets page: chain of songs, energy, panel for a song, songs that fit better, the page without a set, Save window), setstore.py (remembered sets), setsave.py (a set as a folder), mixfile.py (a set as one file), transition.py (one change to listen to), live/ (the set's own player: heard.py what a song is like, form.py how it is built, voice.py where somebody sings or raps, choose.py the best place and preset for two songs, chain.py that for a whole set, and what is remembered of songs, plan.py how one goes into the next, recipes.py the presets as curves, stretch.py speed without pitch, tone.py + knobs.py EQ and filter, mixer.py one stream of it all, deck.py plays it, panel.py + knob.py + wave.py + column.py + mixkey.py the player as it is seen, mixcard.py + mixplace.py + mixtiles.py + mixpicture.py + mixlength.py the card for one transition), shapebox.py (the box with the orders), tagging.py + tag_window.py (BPM and key in the songs' tags; Save to tags), texts.py (every text; Spanish in texts_es_mx.py)
│   └── player/              ui.py, logic.py (queue), eq_presets.py (the equalizer's names and own presets; no numpy: read at start-up),
│                            eq_ui.py (EQ row + fold-out panel), levels.py (a song's title cell: its cover, the playing song's moving level marks),
│                            covers.py (the list's small covers), coversize.py (the page's cover: its place and size),
│                            layouts.py (the page's button layouts), nowplaying.py (big view), coverflight.py (the cover's way into it and back), mini.py + mini_texts.py (the mini player; the words the page
│                            shares with it), texts.py (every other text; Spanish in texts_es_mx.py and mini_texts_es_mx.py,
│                            built when first opened), dock.py (sidebar), compact.py (shared controls), look.py (the
│                            Player's own style rules, from PALETTE), listmenu.py (right-click menu, Play next, moving, Undo), fileinfo.py (File info),
│                            dragging.py, find.py,
│                            listhead.py (search, times), follow.py (the list follows the playing song),
│                            rowlook.py (tint, row height), rowsize.py (the size grip in the list's header), visualizer.py + soundtap.py (the bars beside the cover and the sound they see; drawn by core/visuals.py), rowbuttons.py (Play next and Remove under the mouse),
│                            remember.py + reopen.py (the last list at the next start), mediakeys.py (Windows), sleep.py; tests/ has a fake sound card
│                            and decoder
│
└── tests/                   Tests for app/ and core/: window and jobs, folders, Play/Send between tools, encode,
                             parallel, safety, tags, Windows/Mac differences, reliability (disk full etc.), keyboard
                             and screen readers, Details, layout at 960×600, motion, open files / one copy, selftest,
                             connections (test_net.py: small servers on this computer, certificate in tests/certificates),
                             program setup (test_setup.py: fake downloads; real ones with --online), self-update
                             (test_update.py: fake releases; the helper script really runs on a fake app folder),
                             palette contrasts and controls (test_controls.py: buttons, Switch, FoldButton, check boxes, lists),
                             the app icon (test_icon.py: sizes, three bars and no dot when small, .ico/.icns),
                             Settings page and Status bar setting (test_settings_page.py: groups, fold-outs, pop-up, Ctrl+J;
                             test_settings_overview.py: overview, sections, search);
                             movement (test_motion.py, test_rowshift.py: lists and covers, test_unfold.py, test_nav_arrow.py),
                             drop-downs, menus and the wheel (test_drop_downs.py);
                             languages (test_language.py: every text in both, fallback, language step, Restart now;
                             test_layout.py's 960×600 page checks run in English and Spanish);
                             each redesigned page's layout is in tools/<tool>/tests/test_page_layout.py (Download,
                             Library, Convert, BPM & Key);
                             test_small_fixes.py (Mac menu-name failure is logged, workflows may only read),
                             test_speed_round.py (v.8.6.1 speed-ups keep the old behaviour: key guard, FlowRow, settings),
                             test_packaging.py also checks the library licence texts; Player look: tools/player/tests/test_look.py;
                             Download paste notes: tools/downloader/tests/test_paste_errors.py;
                             no window (test_windowless.py; windowless.py is the Python for stand-ins), the checks of the code
                             (test_quality.py), small files (test_smallfile.py), odd files and older settings (test_odd_media.py,
                             test_odd_names_kept.py, test_older_settings.py), files handed over (test_handover_pipe.py);
                             v.8.10.0: test_program_repair.py (Reinstall and Update of the app's own programs, yt-dlp's
                             age), test_bottom_bar.py (cut-off messages), test_placement.py (where the window opens),
                             test_keys_window.py (F1's list; every shortcut has words)
```

Per-file test lists and each tool's internals: `docs/tools.md` and `docs/app-and-core.md`.
**The split inside every tool:** `logic.py` does the work with **no Qt**, so it can be tested and used from `cli.py`;
`ui.py` builds the page and runs the work in background jobs. Keep that separation.
