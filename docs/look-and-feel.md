# Look and feel: history and details

**Superseded (v.8.5.0):** the look is now "Hi-fi silver" (`DESIGN.md`). The palette, fonts and icons below are
the v.8.1.0-8.4.2 "Studio amber" history; the structure rules (button kinds, setting groups, list-page toolbar,
motion) still apply.

Moved out of ARCHITECTURE.md section 11 on 12 December 2026 to keep that file short. Research and measurements: `design.md`.

- **"Studio amber" (v.8.1.0):** warm graphite `#131211` with one amber accent `#f2a93b`, like a VU
  meter's glow on studio hardware; all shades were mixed from five colours in
  `core/theme.py`. Reason: a tool for long listening/editing sessions; calm and readable, with some personality. Amber
  only for the main button, playing state, switches that are on, progress; selected rows and
  the open page use quiet tints. No gradients, glow, glass or shadows; layers differ by shade and a thin line.
- One style sheet (`theme.QSS`); widgets styled by **role properties** (`label(..., 'dim')`, `button(..., role='ghost')`).
  Three button kinds: main (`primary`), normal (no role), quiet (`ghost`, `icon`); disabled = dashed outline. One
  control height (32 px), control radius 6 px. `core/style.py` (`AppStyle`, set in `app/main.py`) paints what a style
  sheet can't: check boxes with a check mark and rounded drop-down lists. On/off settings get `widgets.Switch`;
  fold-outs open from a quiet `widgets.FoldButton` ("Adjust bands ›", the › turns while open). Settings-style pages use
  `SettingGroup` (heading + one frame, thin lines between rows) of `SettingRow`s (title, dim note, control on the right;
  `FoldRow` folds out more rows), never one box per setting. A button with a menu is a `MenuButton` (drawn ▾); a main
  button with other ways to do it is a `SplitButton` (Download + ▾ "Download as album").
- **Every button (11 December 2026):** rounded corners and a 100 ms hover fade, plus pressed, focus and
  disabled looks; square corners only where two buttons join and on the Windows window buttons. A new kind of button
  gets its hover steps and fade in the same change (`docs/design.md`; checked by `tests/test_controls.py`).
- Text contrast 4.5:1 or better (measured). Dense, table-first pages; no hero, intro or filler text.
- **The Mac's icon (v.8.32.0):** its own, layered: white bars and a grey dot on black, as Monochrome (v.9.1.1; before, silver, black and teal). Design and how it is made:
  `packager/mac_icon.py` (Icon Composer document → `Assets.car` for macOS 26 and newer, `AppIcon.icns` for older), ready made in
  `assets/mac-icon/`; to change it, edit the numbers there, run it, push, run the workflow *Mac icon*, look at its pictures, commit both files.
  macOS makes glass, edge light and shadow itself: never draw them. The packaged app never calls `setWindowIcon` (`theme.window_icon`),
  which would put a flat picture into the Dock. What follows is the Windows icon and the logo inside the app on both.
- **App icon (v.8.11.1):** a white waveform and a grey dot on a black rounded square (`theme.LOGO`; while the app runs, `Skin.logo`, `core/skins/base.py`); three
  thicker bars and no dot at 24 px and below (`theme._draw_icon`, `SMALL_ICON`). One drawing for every size, written to
  `.ico` (`save_ico`) and `.icns` (`save_icns`); on a Mac it is drawn with `MAC_ICON_MARGIN` (10 % empty on every side,
  as macOS expects) in the Dock and the `.icns`. Reason: one simple metaphor (a waveform), flat
  layers, a rounded square so macOS 26 shows it unboxed; the bars stay readable on a dark taskbar.
- Native fonts (Segoe UI on Windows, system font on a Mac, pt × 4/3 there); simple line icons, no emoji.
- Motion only to remove a visible jump, short ease-out, off with Reduce Motion (`core/motion.py`). Pages go over
  straight into each other (`motion.blend`, v.8.13.1; before, they faded in from an empty page, a flash in the dark), the window grows
  to fullscreen and back (`app/fullscreen.py`, v.8.13.3), the sidebar marker (`QFrame#NavMarker`) fades over (v.9.1.1; it slid before), menus and drop-down lists fade in, buttons fade
  their hover colours (two in-between looks per kind, `theme.hover_steps`, stepped by `core/style.py`). Since v.8.2.0:
  text, drop-down and number boxes fade their hover outline the same way; new rows of the four list pages fade in
  (`widgets.fade_new_rows`: a short-lived layer in the list's colour over each new row, so every page's own delegates
  stay as they are; at most 60 rows, never just after start-up); the Player's playing song has three amber level marks
  that move while it plays (`tools/player/levels.py`, timer only while playing and the list shows). Menu items' own
  highlight does not fade (the style sheet draws it). Tooltips are see-through windows with 6 px corners (`round_tip`).
- List pages (Library, Convert, BPM & Key) share one toolbar: Add files…/Add folder… normal, Remove/Clear quiet, then
  `FlowRow.add_stretch()` and the page's tools quiet on the right; the main action bottom right says what it does
  ("Convert 3 files"). Menus have 10 px corners (`style.round_menu`) and a `menu_hover` shade under the mouse.
- **Redesign** (v.8.1.0: palette and controls; the Player's
  header and equalizer row, an Equalizer switch, preset and "Adjust bands ›" folding out the sliders with Limiter, Reset
  and the band buttons; the sidebar panel; the Settings page and the Status bar setting; the Download page, one row with
  Download ▾, "More options ›" folding out (remembered), one Open folder ▾; Library & Tags, Convert and BPM & Key with
  the shared toolbar, Export for ▾, per-row progress, Camelot tags; rounded menus and the animations; the app icon).
- Full research, measured contrasts, Player/EQ direction and motion rules: `docs/design.md`.

## Skins: how they work, and adding one

- `core/skins/<key>.py` holds one `SKIN = Skin(...)`; `base.py` explains every field, `__init__.py` lists the keys (`NAMES`) in the order the pickers
  show them. No Qt in these files. A skin that is missing or has a fault is logged and left out; "Hi-fi silver" (`DEFAULT`) is used instead.
- `theme.apply(mode, skin=key)` refills the one `PALETTE`, loads the skin's fonts (only then), builds the style sheet and restyles the app, as a
  switch between light and dark does. What is seen changes first, hidden pages a moment later (`core/latestyle.py`, v.9.1.1).
- `theme.RADIUS`, `FONT_FAMILY`, `MONO`, `DISPLAY` and the like are looked up in the skin each time. Write `theme.RADIUS`;
  `from core.theme import RADIUS` would freeze the first skin's value.
- A skin's `sheet(palette, dark)` returns style-sheet rules put after the app's own. Roles that only some skins set apart (`base.FOLLOWS`) take the
  colour of the role they came from: words in list rows use `theme.LIST_TEXT` / `LIST_DIM`, never `TEXT` / `DIM` (Playlist 98's lists are green).
- Thin marks have roles of their own (v.9.2.1): `mark` for what is chosen (a card's edge and check mark, a line's handle) follows `primary`, `track` for the quiet part
  of a knob's ring, a wave or a line follows `line_strong`. A skin whose main colour is too pale for a thin line sets them apart; `tests/test_skins.py` wants 3:1.
- `own_keys=True` (bevels, glass): keys change at once under the mouse, without the 100 ms colour steps.
- The cards of the picker (`core/skinpicker.py`) paint a small app from the skin's own values, so they can never be out of date.
- Names are our own; no logo, artwork, skin file or picture of another program is used. Textures are drawn by `design/make_textures.py`.

**Adding one:** copy the nearest file in `core/skins`, change its values and add its key to `NAMES`; its name and note to `SKIN_NAMES` / `SKIN_NOTES`
in `core/texts.py` and `core/texts_es_mx.py`; its fonts (`.ttf` and `OFL-<family>.txt`) to `assets/fonts/skins` and `THIRD-PARTY-NOTICES.md`.
`tests/test_skins.py` checks colours, contrast, fonts, the switch and that every page fits. Look at it with
`python design/shots_qt.py --skin <key> --mode light` and `--mode dark`, and make its pictures for [skins.md](skins.md)
(`python design/preview.py --skins`). **Removing one:** delete its file and its key in `NAMES`.

## Main window frame (moved from ARCHITECTURE.md section 5)

- **Main window title bar (v.8.3.0):** `app/titlebar.py` extends the page into the title area on Windows and macOS.
  Windows keeps its native frame. The app draws its caption buttons and returns native hit-test results for the top
  resize edge and the drag areas. Windows 11 suppresses the frame outline through DWM. The native size adjustment
  runs only with the Windows Qt plugin. macOS keeps its system buttons and uses the top strip and sidebar name for
  dragging and double-click zoom. Linux uses its system bar.
- **Clicks (v.8.19.0):** `titlebar.native_event` answers every WM_NCHITTEST itself, for each window with
  `ExpandedClientAreaHint`. Never let Qt 6.12 answer (`QWindowsWindow::handleNonClientHitTest`): it makes the outer 8 px a resize
  edge over the buttons, and at each hit test it compares `GetAsyncKeyState` with the last one and sends a mouse press or
  release of its own, beside the real one. Those were the "doubled clicks" of v.8.4.1 (`DoubleClickFilter` stays as a safety net).
  `core.widgets.opens_menu`: a menu button acts on the press. `_KeyGuard._quick_click`: a quick release up to 12 px beside a
  button still clicks it.
- **Windows that open from the app (v.8.19.0):** `core.style.AppStyle.polish` hands every `QDialog` (not file choosers) to
  `app/dialogbar.py` before it first shows: a strip with title and Close, contents 32 px lower. Property `own_heading`: no title in
  the strip (the setup). Windows only.
- **Windows window transitions (v.8.3.2):** keep the native caption style in windowed mode and send system commands
  from the minimize and maximize/restore buttons. F11 switches fullscreen, hides the strip, and restores the prior
  window state on exit. The page fades through `core.motion`.

## Section 11 of ARCHITECTURE.md in full (moved out on 15 December 2026, text unchanged)

- **"Hi-fi silver" (v.8.5.0, 15 December 2026):** light aluminium greys, ink-black keys for each
  page's one main button, and ONE dark display language (vacuum-fluorescent display: dark glass, phosphor text,
  dot-matrix font) used only in the status bar and the Player's sidebar panel. **Read `DESIGN.md` before any UI
  work**; the approved style tile is `design/style-tile.html`.
- Every colour is in `PALETTE` (`core/theme.py`); one style sheet (`theme.QSS`); widgets styled by **role
  properties** (`label(..., 'dim')`, `button(..., role='ghost', icon='add_file')`). Three button kinds: main
  (`primary`, black), normal (panel), quiet (`ghost`, `icon`); disabled = flat grey, never dashed. Controls 28 px,
  radius 4 px (2 px small parts), 1 px lines, no focus outline (v.8.35.3); no shadows, gradients or glow.
- **Fonts** ship with the app (`assets/fonts`, loaded by `core/fonts.py` before the style sheet): Schibsted Grotesk,
  Doto (display strips only), Red Hat Mono (times). Letters they lack (Japanese, Chinese, Korean, Arabic, Hebrew, Thai,
  Greek, Cyrillic, emoji) come from the system fonts listed in `core/fonts.py` `FALLBACKS` (v.8.10.0): name a font through
  `fonts.families()` or `fonts.css()`, never alone, or Windows draws them with a jagged old one. **Icons:** Lucide (`core/lucide.py`, drawn by `core/icons.py`),
  the same on Windows and macOS.
- **Every button (11 December 2026):** rounded corners and a 100 ms hover fade, plus pressed, focus and
  disabled looks; a new kind of button gets its hover steps in the same change (checked by `tests/test_controls.py`).
- Text contrast 4.5:1 or better (`tests/test_access.py`). Dense, table-first pages; no hero, intro or filler text.
  Motion only to remove a visible jump, off with Reduce Motion (`core/motion.py`).
- **Hidden screenshots:** `python design/shots_qt.py` saves every page and a controls gallery to `design/shots/`
  without showing a window (`design/scenes.py`). Generators for the fonts and icons are in `design/` too.
- Older detail (v.8.1.0 "Studio amber" history, motion rules, list-page toolbar): [docs/look-and-feel.md](look-and-feel.md);
  research and measured contrasts: `docs/design.md`.

## Light and dark (v.8.6.0)

The look has two palettes with the same role names ("Hi-fi silver" light, "Hi-fi graphite" dark), both in `core/theme.py`
(`LIGHT`, `DARK`); `theme.PALETTE` is the live one and `theme.apply(mode)` switches it. The choice (System, Light, Dark) is
the setting `appearance` (Settings → Look → Appearance); System follows Qt's `colorSchemeChanged`. How a part stays live:
the app style sheet is rebuilt (`theme._restyle`, v.8.6.1: the old sheet is taken off before the new one is set, because
changing a running app's sheet makes Qt restyle every widget once per level of boxes above it, ~10 times here, while
off-then-on restyles it twice; 0.95 s → 0.35 s on the Windows PC; v.8.13.4: `theme._Aside` leaves out two kinds of work Qt
did for nothing: telling every widget of the plain look between the two sheets, and restyling the inside of a widget with
its own sheet (the Player's page) once per level of boxes; `theme._lay_out` then lays the visible page out from the inside
to the outside, so once; 0.5 s → 0.2 s, on the Settings page 0.75 s → 0.32 s. A part placed by hand in `resizeEvent` must also be placed in a
`theme.bind`, like Paste in the link box: a switch no longer resizes its box on the way); painted parts read `PALETTE` when they paint; icons and a widget's own style sheet are
built inside `theme.bind(widget, build)` (or a `retheme()` method) so a switch rebuilds them; palette colours stored in
list rows are mapped to the new palette. The body font (Schibsted Grotesk 10 pt) is the application's font
(`theme.app_font`, v.8.6.1), not a rule of the sheet: a `*` font rule made Qt set every widget's font again at each
restyle; `theme.hold_font` (called from `core/style.py`) keeps the platform's own fonts off menus and lists. since v.9.1.1 hidden pages and closed sections wait (`core/latestyle.py`): what is seen is restyled first (about 200 → 50-80 ms), they follow one at a time, or at once when opened. Not themed by us: native file choosers and the tray menu follow the system; on
Windows the app draws its own title bar (themed), on a Mac Qt tells the system the chosen scheme. The pictures:
`python design/shots_qt.py --mode dark --lang es --out <folder>` and `python design/contact_sheet.py <folder>`.
The dark tile and its draft palette: `design/dark-tile/`.
