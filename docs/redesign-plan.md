# Redesign plan (written at V7.7, 11 December 2026)

Follows [refresh-plan.md](refresh-plan.md), section 3. **The mock-up is the target:** open
[mockups/redesign.html](mockups/redesign.html) in a browser. Every page is drawn and clickable, with the animations, a
"What changes on this page" note above the window, and a Reduce motion switch.

**Status (11 December 2026):** the owner chose **palette A, Studio amber** and approved the **icon direction** (level
bars in a rounded square). Mock-up of every page done. **Steps 1–7 built (v.8.1.0), with the
animations listed under "Animations" below: the redesign is complete.** Step 7 (the app icon) was the last.

## What the owner said (11 December 2026, with screenshots of every page)

- **Likes:** the sidebar. Library & Tags, Convert and BPM & Key look "good enough", but something is missing or
  doesn't quite click.
- **Dislikes:** inconsistency between parts. The EQ buttons are big and square and barely stand out. Hovering doesn't
  outline anything. Check boxes are solid boxes with no check mark and no animation. Settings needs serious work. The
  colours look dull, with no personality. The app icon isn't good. The Download page is convoluted.
- **Wants:** the current song shown in the empty space above Settings in the sidebar, with the mini player's controls
  (next, play/pause, volume…). Shown only when a page other than the Player is open.

## Diagnosis: why it "doesn't click"

Measured against `core/theme.py` and the screenshots:
1. **Teal on near-black is the generic AI look.** The shared design notes list "cyan-on-dark accents" as a tell, and
   `#5fd3bc` on `#0f1319` is exactly that. Blue-black backgrounds plus teal read as "default", hence no personality.
2. **The accent means five things:** the main button, the selected nav item, the selected row, ticked boxes and
   on-segments. When everything is teal, nothing stands out.
3. **Five button looks** (raised, ghost, segment, icon, danger), and the **ghost buttons look disabled.** "Remove" and
   "Clear" next to a really disabled "Send to Library" are almost the same: dim text, faint outline.
4. **Hover is a 5 % shade change** (`raised` → `hover`) with no outline change: invisible on most screens.
5. **Check boxes:** Qt style sheets can't draw a check mark without a picture, and can't animate. The current box
   is just filled teal.
6. **On/off settings use the wrong control:** "EQ off / EQ on" is a two-segment control and "Limiter" a check box.
   Design systems agree that a single on/off setting that applies at once is a switch, and segments are for picking
   between options ([Toyota](https://dx-playbook-prev.toyota-europe.com/cds/components/forms/segmented-control-pages/design/),
   [Innovaccer](https://design.innovaccer.com/components/segmentedControl/usage/),
   [NN/g toggle guidelines](https://www.nngroup.com/articles/toggle-switch-guidelines/)).
7. **Settings is "everything in cards":** each one-line setting sits in its own box, with its label outside the box.
   That's another AI tell, and it makes the page long and flat.
8. **Download shows everything at once:** four rows of controls before the list, two "Open folder" buttons, a
   separate artwork tool in the middle, and two competing "Download" buttons.

## Research used (December 2026)

- **Settings pages:** Microsoft's app-settings guidance: one scrollable column of about 1000 px at most, settings
  grouped under short bold headings, each setting a row with title, short description and the control on the right,
  and rarely used settings folded into an expander
  ([Guidelines for app settings](https://learn.microsoft.com/en-us/windows/apps/design/app-settings/guidelines-for-app-settings),
  [SettingsCard](https://learn.microsoft.com/en-us/dotnet/communitytoolkit/windows/settingscontrols/settingscard)).
- **Switch or check box:** a switch for an on/off that applies at once; a check box for picking items or when a
  Save button confirms ([NN/g](https://www.nngroup.com/videos/checkboxes-vs-switches-forms/),
  [Apple HIG toggles](https://developer.apple.com/design/human-interface-guidelines/toggles)).
- **Button hierarchy:** one main action per group, the rest all normal or all quiet; every button needs rest, hover,
  focus, pressed and disabled looks ([Carbon](https://www.carbondesignsystem.com/components/button/style),
  [UK ICDS](https://design.sis.gov.uk/components/inputs/button), [Clay](https://clay.global/blog/buttons-web-design)).
- **Small animations:** about 100 ms for a check box, 150–200 ms for a switch thumb, ease-out, off with Reduce Motion
  ([NN/g animation duration](https://nngroup.com/articles/animation-duration)). The project already avoids bounce.
- **Progressive disclosure** for Download: the most used options first and the rest behind one clearly labelled
  control, never more than two levels ([NN/g](https://nngroup.com/articles/progressive-disclosure/)).
- **Now-playing in a music app:** Spotify's desktop puts the library in a sidebar with the playing song visible at all
  times; Apple Music's mini player keeps volume and up-next in very little space
  ([Spotify](https://newsroom.spotify.com/?p=23515), [Apple](https://support.apple.com/en-euro/guide/music/mus71d7dcfce/mac)).
  Ideas only; nothing is copied.
- **App icons:** Windows 11: one simple metaphor, no lettering, flat layers, corners matching the icon grid, check on
  light and dark ([Microsoft](https://learn.microsoft.com/windows/apps/design/iconography/app-icon-design)). macOS 26
  puts any icon that isn't a rounded square inside a grey box ("squircle jail"), so a round icon like today's looks
  shrunk in the Dock ([9to5Mac](https://9to5mac.com/2025/08/08/macos-tahoe-fix-gray-box-icons/),
  [heise](https://heise.de/-11075561)).

## Decisions to make

**Palette: A chosen (11 December 2026).** The options were: All three are warm or neutral greys instead of blue-black, with one
accent kept for main actions, playing state, switches that are on, and progress.
- **A · Studio amber:** warm graphite `#131211` and amber `#f2a93b`, like the glow of a VU meter on studio hardware.
  The most personality. *Trade-off:* warnings are amber today, so they move to a pale yellow `#e6d36a` with an icon.
- **B · Display lime:** neutral `#111312` and soft lime `#c5e86c`, like a device's LCD. Distinctive. "OK" messages
  use the accent.
- **C · Current teal, toned down:** `#12161b` and a calmer `#4fbfa8`. Least change, least personality.

Defaults for everything else (change if the owner disagrees):
- The sidebar panel shows whenever a song is loaded (playing or paused), on every page except the Player. It hides
  when the queue is empty or stopped.
- The bottom bar's song name, Pause and Open Player go away: the sidebar panel replaces them.

## The steps (each its own version and CHANGELOG entry; release when the owner says)

**Branch and tests (owner's instructions, 11 December 2026): all steps go on the one branch `codex/redesign`, each
continuing from the previous step there, pushed with `[skip ci]` in the commit message (GitHub runs nothing; each step's
local full test run is its check). Nothing is merged into `main` until the owner says the whole redesign is done; then
one normal push runs GitHub's Windows and macOS tests once, before the merge.**

Every step keeps all functions and texts that work today, changes only what the step names, and ends with
screenshots of the changed pages for the owner (Windows; Mac by GitHub's tests only, unless the owner checks).

- [x] **1. Palette and controls (the foundation).** `core/theme.py` and `core/widgets.py`:
  - The chosen palette at `PALETTE = palette_from(...)`. Re-measure every contrast in `docs/design.md` (text 4.5:1,
    controls and focus 3:1) and update `tests/test_access.py`.
  - Accent used only for: the main button, playing state, switches that are on, progress, and the nav item's thin
    left marker. Selected rows and active nav use a quiet tint.
  - Three button kinds: **main** (filled, one per page), **normal** (outlined; on hover the outline brightens to the
    muted text colour and the fill lightens), **quiet** (no outline until hover). Map today's roles: `primary` →
    main, plain → normal, `ghost` and `icon` → quiet, `danger` keeps its red hover. **Disabled:** dim text and a
    dashed faint outline, so it never looks like a quiet button.
  - One control height (32 px), an 8 px spacing step, one corner radius for controls (6 px).
  - **`Switch` widget** (new, `core/widgets.py`): QAbstractButton painted with QPainter; thumb slides in 150 ms
    ease-out through `core/motion.py`, no movement with Reduce Motion; keyboard focus ring; accessible name.
  - **Check boxes with a check mark:** a painted `CheckBox` (100 ms fill + mark) or, at least, a QSS `image:` with an
    SVG check mark made at start-up (also for `QListView::indicator`). Choose the painted one if it's under ~100 lines.
  - **Drop-down lists** (`QComboBox`): the open list gets rounded corners, the raised shade, a thin border, the
    hover shade on items and a small accent check mark beside the current item (owner's request, 11 December 2026:
    the square native lists looked out of place). Qt: style `QComboBox QAbstractItemView`, and make the popup frameless
    with a translucent background so the corners are really round; check on Windows and the Mac.
  - Check: every page still opens; the self-test passes; start-up time not worse (`perf/`).
  - **Built (v.8.1.0), and how it differs from the text above:**
    - Palette: `palette_from(text, background, primary, secondary, accent)` now takes the dim text as `secondary` and
      the main colour's hover shade as `accent`; danger `#ef6b6b`, warning `#e6d36a`, a new `ok` green `#8fcf7a`.
      Selected rows are a neutral tint (`#292726`) so they stay distinct from edited rows (warm `#292115`).
    - Check boxes: neither a `CheckBox` class nor a picture file. A small Qt style (`core/style.py`, `AppStyle`, Fusion
      underneath, set in `app/main.py`) paints every check box: each `QCheckBox` (box fills, mark draws in, 100 ms) and
      those inside lists. So no page had to swap its check boxes, and list check boxes get the mark too. The same style
      rounds the drop-down lists (frameless see-through popup, `ComboItems` draws the check; done at a list's first
      opening, and the list widens to its longest item).
    - Start-up: a Python `pixelMetric` in that style cost ~25 ms (Qt asks thousands of times), so the 18 px box size is
      in the style sheet instead; window built in 0.316 s against 0.315 s before (median of 7, Windows, offscreen).
    - Not done in step 1: hover colours don't fade (style sheets can't animate; 100 ms planned under "Animations");
      the sidebar marker is a full-height 3 px bar with small rounded corners, not the mock-up's shorter bar (style
      sheets can't inset it; step 3 rebuilds the sidebar). Layout spacing (8 px step) is unchanged inside pages: steps
      2-6 set it page by page. The `Switch` is not used yet (steps 2 and 4).
- [x] **2. Player header and equalizer row** (`tools/player/ui.py`, `eq_ui.py`): one **Equalizer** switch, the
  preset list, and a quiet **Adjust bands ›** button that opens the sliders, where Reset, Add/Remove band and a
  **Limiter** switch go. "Edit tags", "Big view" and "Mini player" become quiet buttons aligned with the song title.
  Remember the switch and the open/closed sliders as today.
  - **Built (v.8.1.0), and how it differs from the text above:**
    - The switch's on/off is remembered as before; the sliders start folded at every start, as before (they never were
      remembered). Standard bands also moved into the fold-out (it acts on the bands). The limiter note ("Limiter off:
      loud parts can distort") stays on the header row so it shows with the sliders folded. "Reset" keeps its name
      (the mock-up says "Reset to 0 dB"; its tooltip says so).
    - The fold-out is a framed panel (the `panel` role) with the tools in a column right of the bands behind a thin
      divider. When the ten bands and that column don't both fit (960×600 window), the tools go in a row under the bands
      instead of the bands scrolling sideways. The sliders grow to the tools column's height.
    - New shared pieces: `widgets.FoldButton` (quiet button whose › turns 90° in 200 ms; reused by step 4 and 5's
      fold-outs) and `Switch.checkStateSet` (the thumb follows a change made with signals blocked).
    - The three buttons sit at the top of the now-playing row, level with the title; the title and artist now start at
      the top beside the cover instead of being centred on it.
- [x] **3. Now-playing panel in the sidebar** (new `tools/player/dock.py`, wiring in `app/window.py`):
  - Small cover, title and artist (one line each, cut with "…"), a thin seek bar (hover: thicker and shows the time
    you'd jump to), previous / play-pause (main style) / next, and a volume slider sharing the Player's volume.
  - Click on cover or title → opens the Player page. Hidden on the Player page; slides up and fades in (200 ms
    ease-out) on other pages; no motion with Reduce Motion.
  - Reuse the mini player's control code (`tools/player/mini.py`): move what both need into one shared module so
    nothing is copied. The window asks the Player tool for the panel (`getattr(player, 'sidebar_panel', None)`, like
    `mini_player_entry`), so the app still works if the Player fails to load.
  - **Version beside Settings** (owner's request): the Settings item in the sidebar shows the version on its right in
    dim small text, e.g. `Settings · v.8.0.0` (whatever the version is when built: `v.8.0.0` style once semver is in).
  - Remove the bottom bar's song name, Pause and Open Player (`app/activity.py`). Status messages in the bottom bar
    get a small accent dot that fades out after 4 s (mock-up: "Saved 1 song").
  - Tests: shown/hidden by page and by queue state; buttons call the Player; volume stays in step both ways.
- [x] **4. Settings page** (`app/settings_page.py`, plus a small `SettingRow` helper in `core/widgets.py`):
  - One column (max ~860 px), groups with short headings: **Files** (output folder, created files), **Programs**
    (one summary row "All four found" or what's missing, folding out to each program, Check again, Run setup
    again), **Downloads** (sign-in from browser, downloads at once), **App** (updates, animations, files at once,
    start and close, "Open with"), **Advanced** (folded: Run tests and the rest).
  - Each row: title, one short note in dim text, control on the right. On/off settings become switches. One frame
    per group with thin lines between rows, not one box per setting.
  - New setting **Status bar** (owner's request, on by default): off hides the bottom bar with its messages and
    Activity button. Messages then pop up for 4 s in the bottom-right corner with an Activity button, and Activity
    also opens with Ctrl+J (Cmd+J on a Mac). Remembered between starts.
  - Keep every setting, text and behaviour; only the layout and control types change.
  - **Built (v.8.1.0), and how it differs from the text above:**
    - Shared pieces in `core/widgets.py`: `SettingRow` (title, dim notes, controls right, `add_below` for full-width
      parts), `FoldRow` (click the row or its ›; the body opens by height over 200 ms; reuses step 2's `FoldButton`),
      `SettingGroup` (heading + one frame; `line_up()` draws the lines between the rows shown). Updates became a row
      (`UpdatesBox` is now a `SettingRow`; release notes and Update / Restart now go under it).
    - Texts: tooltips that only explained a setting became its note (same words); the line edits, Browse…, Install and
      the path boxes stay (the mock-up's "Change…" and "Choose file…" keep today's "Choose…" and "Browse…"). New texts:
      the group headings, "Setup" (the Run setup again row), the Programs summary ("All four found" / "Missing or not
      working: …", which also folds the row out by itself so Install shows), the created-files count ("N files made by
      the app, newest first", "None yet") and the Status bar note. "Include online tests" is a switch, as in the mock-up.
      Run tests is a normal button (the mock-up's), Update and Restart now stay main.
    - Fold-outs open by height only, not also by fade (as step 2's Adjust bands); all three start closed at every start.
    - Status bar off: messages pop up (`app/activity.py`, `MessagePopup`) for every new message or finished job the bar
      would have announced, and once for a new update note; not for running jobs' progress (Ctrl+J shows Activity). The
      pop-up stays while the mouse is over it and covers the page's bottom-right corner for those 4 s, as in the mock-up.
- [x] **5. Download page** (`tools/downloader/ui.py`, `album_ui.py`):
  - Link box with **Paste** inside its corner. One row: Audio/Video, quality list, quiet **More options ›**, and on the
    right the main **Download** with a small arrow menu holding **Download as album**.
  - **More options** folds out (remembered): Playlist links, **Get SoundCloud artwork…** (opens the artwork tool as a
    small dialog), Update yt-dlp and the rest of today's More menu.
  - Under the list: one **Open folder ▾** (Output / Albums), Send to Library; Clear list on the right. Retry failed and
    Download skipped again only when there is something to retry or skip.
  - **Built (v.8.1.0), and how it differs from the text above:**
    - `album_ui.py` needed no change; the artwork window is a new `tools/downloader/artwork_ui.py` (`ArtworkDialog`,
      built the first time it opens; it closes when the artwork job starts, or shows the reason under the link box).
      The link box's tooltip became the window's dim note (same words, shown once).
    - New shared pieces: `widgets.MenuButton` (a button with a drawn ▾ that opens its menu under it, or over it for rows
      at the bottom of a page) and `widgets.SplitButton` (main button + its ▾ as one shape); `FoldButton`'s chevron is
      now `widgets.chevron_icon`. `FlowRow.add_stretch()` keeps the items after it against the right edge, so the main
      row and the bottom row still wrap in a narrow window (the test font is wide enough to need it) with Download and
      Clear list on the right.
    - More options is a framed panel opening by height (200 ms, no fade, like Adjust bands), remembered as `more_open`.
      The playlist list keeps its "Playlist links: …" texts, so it has no separate label. The mock-up's "Download again
      (even if downloaded before)" is not in More options: it is a per-row action and stays in the row's right-click
      menu (today's More menu held only Update yt-dlp).
    - Texts: menu items "Output folder" and "Albums folder" (the mock-up's), keeping the old buttons' tooltips; new
      tooltip "Open the folder of a download." on Open folder ▾ and "Other ways to download" on the ▾. Send to Library,
      Retry failed and Download skipped again keep their kinds (normal); the mock-up draws them quiet (step 6 sets the
      toolbars' kinds for every page).
- [x] **6. Library & Tags, Convert, BPM & Key polish** (match the mock-up):
  - Library: Number tracks, Revert selected edits and Clear all metadata… move onto the tag editor's header line; the
    editor header says "Editing N songs · N not saved yet"; edited rows get an accent edge and a warm tint; Save
    selected / Save all changes are dimmed until there is something to save; the two Export buttons become one
    **Export for ▾** menu (Apple Music / Spotify) beside Play and Send to Convert.
  - Convert: the output choices become one labelled strip ("Convert to", Sample rate, Channels) instead of a box in a
    box; the main button names the count ("Convert 3 files"); each row shows its own thin progress bar.
  - BPM & Key: BPM range on the right of the toolbar; Camelot codes as small outlined tags; unsure tempos in the
    warning colour; Copy results / Save as CSV dimmed until there are results; "Analyze 4 songs".
  - Common: the same toolbar pattern on all three (Add files…, Add
  folder… normal; Remove, Clear quiet; page tools such as Sort by album, Reorder, Columns…, Capabilities quiet,
  grouped on the right). The page's main action (Save all changes, Convert, Analyze) stays bottom right as main.
  Library: tag editor labels aligned in two columns, Presets… as a small list button next to Genre, columns fitting
  without a sideways scroll at the default window size.
  - **Added by the owner during step 6 (11 December 2026):** menus with clearly rounded corners and a visible highlight
    on the item under the mouse; and the mock-up's animations (page change, sidebar highlight, menus and drop-downs
    opening, hover).
  - **Built (v.8.1.0), and how it differs from the text above:**
    - Library: the counts ("4 tracks · 1 selected · 2 unsaved") stay at the far right of the toolbar, after the tools.
      The header's hint is the mock-up's: "· N not saved yet" counts every unsaved song in the list, "· changes are kept
      until you save" while nothing is unsaved. Texts "Editing N tracks" / "Select tracks to edit" became "songs".
      Clear all metadata… keeps its red-on-hover (danger) kind; Number tracks, Revert, Set… are quiet. The status line
      moved under the bottom row. Ctrl+S still saves (and says "Nothing to save.") while Save all is dimmed.
    - Two columns: Title | Artist, Album | Album Artist, Track + Disc + Year | Genre, Comment | Explicit (four rows, as
      before); the old switch between two and three per row (`EDITOR_WIDE`, `_place_fields`) is gone. Presets… is a
      small ▾ `MenuButton` beside the Genre box (tooltip "Presets…: pick a common genre.").
    - Edited rows: the accent edge is a 3 px bar at the row's far left (`TrackView.drawRow`, also on folder rows with
      unsaved tracks) on the existing warm tint. Export for ▾ is a normal `MenuButton` opening upwards; its items
      "Apple Music" / "Spotify" keep the old buttons' tooltips (Qt menus can't show the mock-up's small second line).
    - Columns: Format now starts hidden as well as Comment (the mock-up has no Format column), File 150, Year 64,
      Genre 96 px, and the name columns start at 110 px (`Columns(min_identity=…)`): on Windows they fill 1172 px at
      1440×900 with no sideways scroll. Someone whose hidden columns were already saved keeps their own choice.
    - Convert: the strip is a `panel` frame (accessible name still "Output format"): "Convert to" in bold, the other
      names dim, Advanced options under them. "Check the setting marked under “Output format”" now says "under “Convert
      to”". The count follows the selection, or the files not yet converted with these settings; "Convert" alone when
      there is nothing. Each row's bar is painted in the Status column (`widgets.ProgressCellDelegate`, data role
      `PROGRESS_ROLE`) beside "Converting 40%", or along the cell's bottom when the column is narrow; no bar before
      a run or once a file is done, failed or cancelled (the mock-up keeps a full bar in a fourth column).
    - BPM & Key: "Analyze 4 songs" / "Analyze 1 selected song" replace "Analyze remaining (4)" / "Analyze selected
      (1)". An unsure tempo is pale yellow, and so is its row's note; an unsure key stays dim. Camelot tags:
      `widgets.TagDelegate`. Copy results / Save as CSV were already dimmed until there are results.
    - Menus (`core/style.py`, `round_menu`): every `QMenu` gets a frameless, see-through window and 10 px corners;
      menu and drop-down list items under the mouse use a new, stronger `menu_hover` shade (contrast tested).
    - Animations, all through `core/motion.py` and off with Reduce Motion or the Animations setting: page change
      (`motion.page_in`, 160 ms, with the page title; switching again first finishes the page before), the sidebar
      marker (`QFrame#NavMarker` behind the buttons, slides 200 ms; the checked button itself is now see-through),
      menus and drop-down lists (`motion.popup_in`, 120 ms, up or down depending on where they open), hover colours
      of every button kind (100 ms in two in-between steps: `theme.hover_steps` writes `hin`/`hout` rules, a shared
      event filter in `core/style.py` steps them; skipped on checked, pressed and disabled buttons).
- [x] **7. App icon (direction approved):** the mock-up's icon: amber level bars and a light dot on a dark rounded
  square, three bars without the dot at 24 px and below. Make it in `core/theme.py` (`_draw_icon`, `save_ico`,
  `save_icns`) with a simplified 16–24 px version. Check on light and dark taskbars and in the Mac Dock.
  - **Built (v.8.1.0), and how it differs from the text above:** `_draw_icon` paints on the mock-up's 128-unit grid, so
    every size comes from one drawing; the colours are palette shades (`raised` square, `border` outline, `primary`
    bars, `text` dot), nothing new. Three looks: 64 px and up has the thin outline, 11-unit bars and a 10-unit dot;
    25-63 px has no outline, thicker bars (13) and a bigger dot (11); 24 px and below (`SMALL_ICON`) has three bars
    of width 16 and no dot (the mock-up's own small drawing). The outline is left out below 64 px because it would be
    about one pixel and blur. The mock-up's 32 px picture used bars of 14; the build uses 13 to match the 48 px one.
    `save_ico` / `save_icns` are unchanged (they call `_draw_icon`); `app_icon()` still holds 16-256 px.
    Checked by eye on Windows at 16, 24, 32, 48 and 256 px on a light and a dark background (small ones enlarged). On
    a dark background the small squares nearly vanish (the square is darker than a dark taskbar), so the bars carry the
    icon; that is why they are bright amber. **Not checked: the icon in the Mac Dock** (and the .icns itself on a Mac).

**Animations (all steps; every one off with Reduce Motion or the Animations setting, none longer than 200 ms, no
bounce). Built by step 6: page change, sidebar highlight, sidebar panel, menus and drop-downs, fold-outs, Activity,
switch thumb, check mark, button hover. Built in v.8.2.0: text boxes' hover (also drop-down and number boxes), new
list rows fading in (fade only, without the mock-up's 4 px drop), the playing song's level marks. Left out on purpose:
menu items' own hover fade (the style sheet draws menu items; it would need too much custom painting for 100 ms):** page change: fade in and rise 6 px, 160 ms. Sidebar: the highlight slides to the new page, 200 ms.
Sidebar now-playing panel: slides up and fades, 200 ms. Menus: fade and move 4 px, 120 ms. Fold-outs (More options,
Adjust bands, Settings groups): open by height and fade, 200 ms; the › turns 90°. Activity drawer: slides up, 200 ms.
Switch thumb: 150 ms; check mark draws in 100 ms. Button hover colours: 100 ms. New list rows: fade in, 200 ms.
Playing song in the queue: three small level marks that move while playing and stop when paused. Qt notes: style
sheets can't animate, so these use `QPropertyAnimation`/`QVariantAnimation` through `core/motion.py`; page fades can use
a `QGraphicsOpacityEffect` only while animating (remove it afterwards: it slows tables).

After step 7: record the chosen direction in ARCHITECTURE.md section 11 and `docs/design.md`, and add new general
findings to `~/.claude/design-notes.md`.

## Handoff

Build each step in a **new Opus session at high effort** (code across several connected parts; nothing touches
`OutputGuard`). One step per session (steps 6 and 7 may share one). Paste this, with the step number:

```
HANDOFF: do this task yourself; do not hand it off again.
Project: C:\Users\gersh\Documents\Claude Code Projects\audio-multitool (Mac: the same repo on the MacBook).
Read first: CLAUDE.md, ARCHITECTURE.md, docs/redesign-plan.md (whole), docs/design.md; open
docs/mockups/redesign.html to see the target look. Read other files only as the step needs them.
Task: build step <N> of docs/redesign-plan.md, exactly as written there, with palette A, Studio amber (step 1 sets it).
Keep every existing function and text; change only what the step names.
Done means: the full test suite passes locally (it is the only test run until the redesign is done); screenshots of every changed page shown to me; the step ticked [x] in
docs/redesign-plan.md; version raised and a CHANGELOG entry written (project rules); ARCHITECTURE.md updated in
the same commit; committed on branch codex/redesign (continue from the previous step there) with [skip ci] in the
commit message, and pushed: GitHub's tests run only once, when the whole redesign is done. Do NOT merge into main: that
waits until I say the whole redesign is done. No release unless I say so.
Tell me plainly what wasn't checked (for example the look on a Mac).
```
