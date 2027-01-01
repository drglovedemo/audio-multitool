# Look and feel: theme, design research and direction (section 11)

> Moved out of ARCHITECTURE.md on 10 December 2026 to keep that file short. Section numbers are the old ones;
> the map of which file holds which section is at the end of ARCHITECTURE.md.

**Which of this is still so:** the look is "Hi-fi silver" since v.8.5.0 (`DESIGN.md`), and there are eight skins since v.8.9.0. The colours and
measured contrasts below belong to the looks before it ("Studio amber", and a teal one before that): they are kept for their reasons. Today's
colours are `LIGHT` and `DARK` in `core/theme.py` and one file per skin in `core/skins`; `tests/test_skins.py` and `tests/test_access.py`
measure their contrast. The rules on controls, rows, pages and motion still hold.

## 11. Look and feel (theme)

- **One palette** in `core/theme.py` (until v.8.4.2): `palette_from(text, background, primary, secondary,
  accent)` mixed every other shade (surface, raised, hover, border, line, faint, selection,
  nav_active, changed…); `secondary` is the dim text, `accent` the main colour's hover shade.
  **v.8.1.0 to v.8.4.2: "Studio amber"**, warm graphite `#131211`, text `#ece7df`, amber
  `#f2a93b` (hover `#f6bf6b`), dim text `#a39b90`; danger `#ef6b6b`, warning `#e6d36a`, ok
  `#8fcf7a`. Until v.8.0.0 it was teal `#5fd3bc` on `#0f1319` (the measurements further down
  are from then).
- **Studio amber, measured (v.8.1.0; `tests/test_controls.py` checks each):** text 15.2:1 on the page, 14.2 on the
  sidebar, 12.1 on a selected row, 12.4 on the open page's tint, 9.3 on a selected edited row; dim text 6.8 (6.4 on the
  sidebar, 6.6 on alternating rows); amber on the page 9.4, button text on amber 9.4; errors 6.2, "ok" green 10.1,
  warnings 12.4 (9.8 on a selected row); progress number on its fill 4.8; text-box outlines 3.5 (3.3 on the sidebar);
  disabled text 3.3 (on purpose). Normal buttons' outline (`border`) is only 1.6:1: the button is recognised by its fill
  and text, and the hover outline is the dim text colour (6.8). Focus rings are the text colour (15.2).
- **Controls (v.8.1.0):** three button kinds (main `primary`, normal, quiet `ghost`/`icon`; `danger` normal with a red
  hover), disabled = dim text and a dashed outline. One control height, 32 px on Windows (buttons `min-height`, inputs
  and spin boxes their own padding), radius 6 px, open lists 8 px. Check boxes and rounded drop-down lists are painted by
  `core/style.py`; on/off settings use `widgets.Switch`. Segmented controls: the chosen one darker with a light outline,
  not amber. Tab bars and the sidebar's focus ring use the text colour (amber is not a focus colour).
- **Every button (11 December 2026):** rounded corners (6 px; square only where two buttons join, the
  segments and the split button, and on the Windows window buttons, which look like Windows' own), a hover look that
  fades over 100 ms (`theme.hover_steps` + `style._HoverFade`; the Switch fades its own colours), and pressed, focus
  and disabled looks. A new kind of button gets its hover steps, focus rule and fade in the same change;
  `tests/test_controls.py` walks every button in the window and fails on one without the fade, and checks that only the
  joined and window buttons lose their corners. v.8.4.0 gave the fade to the sidebar's ▾, the Switch and a tab bar's
  arrows, and replaced the Library's in-box "Keep individual values" icon, which Qt draws with no hover look, with
  `widgets.add_box_button` (a real round button inside the text box).
- **Settings page (v.8.1.0, redesign step 4):** one column of at most 860 px; groups with a short heading (`heading`
  role) over one frame (`surface`, 1 px `line`, radius 8); rows 16 px in, 10 px top and bottom, a 1 px `line` between
  them; fold-outs on the page's own shade (`background`) with their rows 32 px in; a fold row's hover is `raised`. The
  status-bar-off pop-up is a `raised` box with a `border` outline (radius 8) and the amber dot, like the mock-up.
- Short names used across tools: `BACK, PANEL, INPUT, BORDER, TEXT, DIM, SELECT, TEAL,
  PRIMARY, CHANGED, CHANGED_SELECT, ERROR, WARNING, OK`. **`CHANGED` is a dark background tint for edited rows: never use
  it as a text colour** (it was, for Convert's "Done, with a warning", at 1.5:1). Warning *text* is `WARNING`
  (`palette['warning']`, amber `#e0a526`, `QLabel[role="warning"]`). V4.0 also added `control_border` (outline of text boxes
  and drop-down lists, 3.2:1) and `bar_fill` (progress bars that print a number inside, text 4.6:1; the thin bars keep teal).
- **One style sheet** `QSS = build_qss(PALETTE)`, applied to the whole app. Widgets are styled
  by **role properties** rather than per-widget CSS (V4.9 added `big_title`, `big`, `big_dim` for the Player's big view): `label(..., 'title'|'brand'|'section'|
  'heading'|'dim'|'error'|'ok'|'empty')`, `button(..., role='primary'|'ghost'|'danger'|
  'segment')` (ghost buttons: a faint `line` outline at rest and the `hover` shade + `border` on
  hover, V3.3, so they don't read as plain text), `QFrame[role="card"|"panel"]`, `QProgressBar[role="thin"]`, `QPushButton[role="icon"]` (flat icon-only buttons, V3.45), `QSlider` (grey track, teal filled part, text-coloured handle; the Player's seek and volume bars), sidebar buttons
  `[nav="true"]`. Object names: `Sidebar`, `Pages`, `Page`, `BottomBar`, `Drawer`, `Log`.
  Change a role at runtime with `widgets.set_role`.
- Font `'Segoe UI Variable Text', 'Segoe UI'` 10pt on Windows. On a Mac no font family is set
  (system font) and every `NNpt` in the style sheet is multiplied by 4/3 (`theme.FONT_SCALE`,
  `scale_points`): Qt counts 1 pt as 1/72 inch on a Mac but 1/96 inch on Windows, so plain
  10pt looks far too small. The log uses `Menlo` on a Mac (a missing font makes Qt slow down at start-up).
  Sidebar icons are glyphs from the Windows icon fonts `Segoe Fluent Icons` / `Segoe MDL2
  Assets` (`ICONS` map); when those fonts are missing (a Mac) `core/icons.py` draws simple line
  icons for downloader, library, converter, analyzer, player and settings (add a drawing function when adding a tool; the Player's transport icons are drawn there too). Player sidebar glyph: Play, U+E768.
  BPM & Key uses the stopwatch glyph (U+E916). New pages reuse the existing roles and palette
  (e.g. "unsure" values in `DIM`, errors in `ERROR`); no new colours.
- **App icon (v.8.1.0; since v.8.11.1 white bars and a grey dot on black, no outline: `docs/look-and-feel.md`):** drawn in code (`_draw_icon`) on a 128-unit grid: dark rounded square (`raised`), amber level
  bars (`primary`) and a light dot (`text`); from 64 px a thin `border` outline too. At 24 px and below: three thicker
  bars, no dot, no outline. Chosen because a level meter is one simple metaphor for an audio tool, ties to the amber
  palette, has no text, and a rounded square is shown as it is by macOS 26 (squircle-less icons get a grey box). On a
  dark taskbar the small square is barely visible, so the bars are the bright part. `app_icon()` (cached QIcon,
  16-256 px), `save_ico()` (multi-size .ico for the shortcut and the packaged .exe), `save_icns()` (Mac app).
  Until v.8.0.0 it was a dark disc with a teal ring and a note.

### Design research and direction (written 6 December 2026)

**Research 1: signs of AI-made design** (community lists, so treat them as rules of thumb):
[Anti AI slop ban list](https://github.com/Laith0003/ux-skill/wiki/Anti-AI-slop-ban-list),
[Spot the slop](https://world.hey.com/kostac/spot-the-slop-a-ui-designer-s-guide-to-fixing-ai-defaults-4c448c9c),
[How to fix the AI-generated look](https://dev.to/alanwest/how-to-fix-the-ai-generated-look-in-your-frontend-1ahh),
[AI design isn't ugly, it's fluent](https://uxdesign.cc/ai-design-isnt-ugly-it-s-fluent-and-that-s-the-problem-131b2f4eb78c).
The tells they agree on: purple-to-blue gradients, neon or cyan-on-dark accents, glassy
blurred cards with glowing borders, everything in rounded cards (cards inside cards, three
equal feature cards under a centred hero), emoji or stock icons, the default Inter font,
made-up numbers and names, and filler text. Their fix: decide real content, a type scale,
spacing and radius *before* designing, instead of accepting defaults.

**Research 2: good design for a dark desktop audio tool:**
[Sound On Sound on audio-software design](https://www.soundonsound.com/node/4906709),
[Toptal on dark UI](https://www.toptal.com/designers/ui/dark-ui-design),
[8 tips for dark theme design](https://uxplanet.org/8-tips-for-dark-theme-design-8dfc2f8f7ab6).
Audio work needs a lot of information visible at once, readable at a glance; style must not
cost clarity. Use dark grey, not pure black, and off-white text, not pure white; keep text at
4.5:1 contrast or better (WCAG); use few accent colours; shadows don't work on dark, so
separate layers by shade; dark backgrounds expose weak spacing and type hierarchy, so
hierarchy has to come from size, weight and brightness.

**Reference check (6 December 2026):** the Sound On Sound URL above could not be retrieved
by the web checker; retained as a historical reference, not freshly verified evidence. The other
research links were retrieved; the Impeccable, TechRadar and Spotify URLs below were refreshed.

**The direction the app follows (don't drift from it):**
- **One dark-grey palette with one accent** (teal `#5fd3bc`), all shades mixed from five
  colours in `core/theme.py`. No gradients, no glow, no glass, no shadows: layers are told apart
  by a slightly lighter shade and a thin line.
- **Contrast, measured (V2.9):** main text 15.5:1, dim text 5.8:1 (5.4:1 on the sidebar), teal
  on the background 10.2:1, button text on teal 10.2:1, errors 6.2:1. Only disabled text is
  lower (3.2:1), on purpose. Re-measure after changing the palette.
  **Re-measured V4.0:** warning text 8.5:1 on the page, 8.2:1 on alternating rows, 5.3:1 on a selected row; empty-list hints
  (now the dim colour) 5.8:1 (they were `faint`, 3.2:1); text-box outlines 3.2:1 (were 1.4:1); progress number on its fill
  4.6:1 (was 1.5:1). In a *selected* row Qt draws all text in the selection colour (9.7:1), whatever colour the item has,
  so a selected row loses its error/warning colour but never its readability (checked on a rendered tree).
- **Keyboard focus ring (V4.0; removed everywhere in v.8.35.3, `theme.py` has no `:focus` rule):** buttons get a 2 px outline in the text colour (teal on the sidebar), with the padding
  reduced by 1 px so nothing moves; check boxes a 1 px outline; text boxes, drop-downs, spin boxes, tables and lists a teal
  border (as text boxes already had). Qt style sheets cannot tell a mouse click from the keyboard, so buttons use the `TabFocus`
  policy (`widgets.tab_focus`) and only ever get focus from Tab. Verified on rendered pictures (`tests/test_access.py`).
- **Dense, table-first pages:** the work happens in tables and short button rows, with no hero
  area and no intro text. Hierarchy comes from the page title, bold row/heading text, and dim
  versus normal text (`label` roles), not from decoration.
- **Text only where it helps:** labels, hints where something isn't obvious, real status
  messages. No slogans, welcome text, or invented numbers.
- **Platform-native text:** Segoe UI on Windows and the system font on a Mac, never a trendy
  default font. Sizes are scaled on a Mac so both look alike (see above).
- **Icons:** simple line icons in the text colour (Windows icon font, or drawn in
  `core/icons.py` on a Mac), no emoji, no colour.
- **Known borderline spots (left as they are):** the Settings page groups its sections in
  rounded boxes and the Download tab has a rounded artwork panel. They are single-level, they
  group things that belong together, and they carry labels, so they are functional rather than
  decorative; don't add more nesting. The error tab title uses a "⚠" character.

### Player and EQ: design research and direction (phase 0, December 2026)

**Research 1 (signs of AI-made design), re-checked for the Player:** the tells listed above still
match current lists ([How to detect AI slop](https://github.com/Laith0003/ux-skill/wiki/How-to-detect-AI-slop-in-your-design),
[7 signs a UI has been vibe coded](https://www.thefountaininstitute.com/blog/signs-vibe-coded-ui),
[Impeccable anti-patterns](https://impeccable.style/slop/)). New for
a player: gradient or glowing "now playing" panels, blurred album art behind everything, bouncy
animations, and a spectrum or curve graphic that is only decoration.

**Research 2 (well-made players and EQs):**
[MacStories on Doppler for Mac](https://www.macstories.net/reviews/doppler-for-mac-offers-an-excellent-album-and-artist-focused-listening-experience-for-your-owned-music-collection/)
(praised for an uncluttered, album-first layout with a plain queue),
[MusicBee review](https://www.ghacks.net/2015/04/21/musicbee-review-the-ultimate-music-player/?amp)
(its seek bar shows the time you would jump to while hovering),
[foobar2000 review](https://www.techradar.com/reviews/pc-mac/software/audio-software/foobar2000-review-1326087/review)
(powerful but its default look divides people: density without hierarchy),
[EQ preset UX](https://screensdesign.com/articles/mobile-audio-equalizer-preset-controls-ux/)
(an explicit EQ on/off next to a Flat preset),
a [Spotify community request](https://community.spotify.com/forum/en/discussion/7477735/equalizer-with-numeric-values-and-reference-lines)
(users want dB numbers and reference lines on EQ sliders), and
[WCAG 1.4.11 non-text contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast)
(slider tracks, handles and focus rings need 3:1 against what is next to them).

**Direction for the Player page (same palette and roles as the rest of the app, no new colours):**
- **Now playing** at the top: cover (140 px, resizable by its corner since v.8.14.0, square, no shadow), title in bold, artist and
  album in dim text. v.8.15.0: all in the middle, straight above the play buttons; the cover can also go left or right (dragged,
  or in Settings), with the title beside it. **Edit tags**, Big view and Mini player are ghost buttons at the right of the add
  row. No blurred art background.
- **Transport row** under it: previous, play/pause, next. Play/pause is the only teal-filled
  button on the page. Shuffle and repeat are line icons that turn teal when on. Volume is a short
  slider at the right end.
- **Seek bar** full width, elapsed time left and total right in fixed-width digits; hovering shows
  the time you would jump to (as MusicBee does).
- **Queue** below, in the same table style as the other pages. The playing row is marked with a
  small drawn play icon and bold text, not a coloured background (selection already uses one).
- **EQ panel:** Each of the 3–20 bands has a vertical slider, a gain readout above it and an editable frequency below it.
  The sliders share a 0 dB reference line. Teal fill between that line and each handle shows the size and direction of
  the adjustment. The band area scrolls sideways when needed. The header controls wrap to fit the page. Collapsing
  the sliders keeps the preset and EQ on/off controls available (see section 8.5).
- Left out on purpose: spectrum analysers, curve graphs, glow, gradients, knobs and LED-style
  meters.

**Mini player (V7.55; research 11 December 2026).** Looked at: the Windows 11 Media Player (Ctrl+M, a small always-on-top
window, controls shown over the cover), Apple Music's MiniPlayer (⇧⌘M "Switch to MiniPlayer"; keep-on-top is a setting;
it remembers its place), Spotify's desktop miniplayer (a floating always-on-top window); foobar2000 and MusicBee leave
it to layouts and skins. Chosen: one fixed size (380 px wide, about 120 tall), always on top (a mini player that can
fall behind is only a small window), its place remembered, off the taskbar and Dock (part of the app, not a second
app). V7.55 used the system's own title bar; **V7.65:** no title bar ("it's redundant") and
**rounded corners** (10 px, "they're not always bad"): a frameless, see-through window that paints one rounded panel
(`surface`, a 1 px `border` line, no shadow), moved by dragging any empty spot (the system's own move, so snapping
works), closed with its own × (a drawn line icon, top-right next to the title) or Esc. Same palette and
roles as the page: a 72 px cover, the title in the `strong` role (600 weight), the artist dim, teal Play/Pause as the
only filled button, the drawn line icons, the page's seek bar. Left out: shuffle/repeat and the EQ (the full window
has them), controls shown only on hover (harder to find and to use with the keys).

### Motion (V5.2)

**Research (December 2026, five sources):** [NN/g, "Executing UX Animations: Duration and Motion"](https://www.nngroup.com/articles/animation-duration/)
(100-500 ms, shortest that is not jarring; ~100 ms for small feedback, 200-300 ms for larger changes; long animations are the
common mistake); [Apple HIG, Motion](https://developer.apple.com/design/human-interface-guidelines/motion) (motion only with a
purpose; avoid it on frequent interactions; never the only signal; honour Reduce Motion) and Apple's
[Reduced Motion criteria](https://developer.apple.com/help/app-store-connect/manage-app-accessibility/reduced-motion-evaluation-criteria/);
[Microsoft, Motion in Windows](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/motion) (decelerating
curves for entrances, 167-333 ms; exits pair movement with a fade) and the older
[Win32 animation guidelines](https://learn.microsoft.com/en-us/windows/win32/uxguide/vis-animations) (100-300 ms, ideally 167 or
250 ms, starting within 50 ms). A bouncy animation is also on the AI-design tell list above.

**Rules (`core/motion.py`):** only to remove a visible jump (something appearing, disappearing or moving); `QUICK` 150 /
`NORMAL` 200 / `LONG` 250 ms; `OutCubic` (fast start, gentle stop, never past the end); nothing loops or moves while idle; no
glow, pulse or shimmer; never what the person is dragging; never at start-up (every first state is set without animation);
`tween(owner, key, …)` allows one animation per owner and key, a new one stops the old one where it is (its end step is
skipped) and starts from there, so rapid toggling always ends in the right state; `fade_in` removes its opacity effect at the
end. `enabled()`: the setting `animations`, Qt's `QAccessibilityHints.motionPreference()` (macOS and Windows reduce-motion,
Qt 6.12), and `AUDIO_MULTITOOL_MOTION` for tests. Switched off, every helper jumps to the end state, so callers have one code
path. Entries for animations whose widget was deleted are removed (`destroyed`), so a later lookup never finds a dead one.
One exception to "nothing loops" (redesign mock-up, v.8.2.0): the playing song's level marks in the Player's list move
while it plays, to show that sound is playing; they stand still when paused, without motion, and whenever the list is
not on screen (`tools/player/levels.py`, ~30 frames a second, redrawing one cell).

**Opening and closing in place (v.8.25.1):** Qt lets each layout tell the next one of a new size in a later round, and may
paint between two rounds. A fold-out whose height was animated so was painted with the rows around it half-way: they
sprang back and forth up to 22 times in 200 ms. So `core/unfold.py` lays the part out once at its full height, switches its
layout off while it moves, and after every step has the whole page find its place first (`motion.settle(area)`: as many
rounds as the part lies deep; the settings page needs more than the three of a page change). A new fold-out uses `unfold`, with
`folded` when the page has a space above it. Folder rows (`core/rowfold.py`) use two pictures of the list instead: only a click,
a double click or a key animates; what the app opens itself does not. A list that gets its scroll bar meanwhile takes a new picture and
slides on (v.8.25.2), and the arrow takes every press itself, a double click too, up to 8 px beside it. Left as it is: in the Player's layouts other than
Classic the space above the equalizer's bands (12 px) still goes in one step at the very end of closing.

**Rows that join, leave or move (v.8.28.0):** `core/rowshift.py`, in every `FolderTree`. `with table.shifting():` (or `@shifts` on a
method) around a change: the list changes at once, and for 250 ms two pictures of it lie on top, cut into rows. Each row is followed by
what it stands for (`FolderTree.row_key`: the song; a folder by any song it had), because the Player often draws its whole list again.
Only rows in sight are looked at. Using the list ends it. Convert, BPM & Key, Download and Library keep `RowFadeIn` for added rows.
The cover (`nowplaying.CoverView`): 350 ms at an even speed (`motion.EVEN`), the new look over what was seen, which stays whole under
it; both half transparent let the grey square through. The side menu's small one keeps the old cover while the next is read (`cover_coming`).

**Added in v.8.2.0 (the redesign's last ones):** text, drop-down and number boxes fade their hover outline in two steps
over 100 ms (`theme.hover_steps`, `style._HoverFade`, as buttons since v.8.1.0; skipped while the box has the keyboard
focus or its list open, whose amber outline wins at once). New list rows fade in over 200 ms
(`widgets.RowFadeIn`, Library, Convert, BPM & Key, Download): a see-through layer covers each new row with the list's
background colour, less and less, which looks exactly like the row's opacity rising, works with every page's own
delegates and covers cell widgets too; at most 60 rows (hundreds arriving together cost nothing), only while the list
shows and not in the first 2 s after start-up; the layer is deleted at the end. The mock-up's 4 px drop is left out
(a moving row would need every delegate to draw it moved). Not done: menu items' own highlight fade.

**Changed in v.8.13.1: no empty moment.** A new page used to fade in from opacity 0, so every change showed a bare page first:
a black flash in the dark skins. `motion.blend(area)` is a `with` block around the change: it takes a picture of the old look,
the change is made at once, and a sheet over the area draws the old picture going over into the new one (`PAGE`, 160 ms).
- A change during a change starts from what is seen then. A click, the wheel, a key or a new size ends it at once.
- The sheet is opaque, so the page under it is not drawn for each step: 2-3 ms a step instead of 6-10 (offscreen, 1440×900).
- Traps: a page stack lifts the page it shows over the sheet (so the sheets are raised after the change); a page seen for the
  first time needs its layouts done before the picture; at 125 % and 150 % a widget can begin between two pixels.
- The fade after switching to and from fullscreen went: it started from an empty window.

**Fullscreen (v.8.13.3, Windows, `app/fullscreen.py`):** the change is made at once while the window is as good as see-through; a
click-through sheet over the screen draws both looks in a frame that moves from the old place to the new one (`LONG`, 250 ms).
- Windows gives the window its last few pixels a moment after the change, so the picture is taken again then.
- With our own top strip, Qt's place for the window is up to 2 px beside the real one: `titlebar.contents_place` asks Windows.
- F11 again goes on from what is seen; using the window ends it; after 1.2 s the window is seen whatever happened.
- Minimising and maximising stay Windows' own movements.

**Animated (6):**
0. The mini player opening (v.8.14.1, `mini.open`): fades in while it rises 16 px to its place, 200 ms (`motion.popup_in`, as
   the menus). A press on it ends the movement; closed on its way up, it remembers the place it was going to.
1. Cover cross-fade on song change (`nowplaying.CoverView.set_image(animate=True)`, both the 96 px and the big cover, now the same
   widget): before, the cover blanked and the new one popped in when read; the old one now stays until the new one arrives.
2. Big view / List view: the one goes over into the other (`PlayerTab.set_big_view`, `motion.blend`), while the cover grows from its place
   into the other, 350 ms (v.8.36.0, `tools/player/coverflight.py`).
3. Adjust bands (Show / Hide equalizer before v.8.1.0): the fold-out's maximum height moves (`EqPanel.toggle_sliders`, key
   `reveal`), so the list slides; the button's › turns 90° over 200 ms (`widgets.FoldButton`, key `chevron`).
4. Sliders glide to a preset, Reset or Standard bands (`BandSlider.glide_from`: only the drawn handle, `drawn`; the value and the
   sound change at once). A mouse press stops it.
5. Activity slides open and closed (`MainWindow.toggle_drawer`: the splitter sizes; the drawer's `MIN_HEIGHT` is lifted while it
   slides and restored at the end; a height the person dragged is remembered for the next opening).
6. The bottom bar's Pause/Play control fades in when a song starts while another page is shown (not on page switches: frequent).

**Rejected:** EQ bands appearing/disappearing (adding a band re-sorts every column; only sliding all columns would remove the jump,
which is motion for its own sake and layout work per frame); the limiter note fading in (it appears as the question closes,
which is already the transition); animating the song list itself (not needed: the list only fades as part of List view).

**Smoothness, measured** (Mac, offscreen raster at real text size, 2,000 songs in the list, each animation stepped every 16 ms
of its time with a full window repaint per step): average 0.6-2.8 ms per frame, the slowest single frame 10.1 ms (the
2,000-song list fading in at 1440×900; its first frame sets up the effect), against 16.7 ms for 60 fps. None was dropped.
A real screen adds the system's compositing; not measured on
real screens or Windows.
