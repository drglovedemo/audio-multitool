# Skins (v.8.9.0)

Eight complete looks, each with a light and a dark version. Same layout, same controls, same words: only colours, fonts,
corners, line widths, row heights and textures change. Chosen in the setup window (after the language) and in Settings →
App → Skin; saved as `skin` in the settings; changes at once. A new copy of the app begins with Monochrome (v.8.42.0; Hi-fi silver before, and people
  who used the app already keep the look they have). "Hi-fi silver" is what all others are made from and what shows when a skin has a fault.

| Key | Name (English / Spanish) | Taken from | What makes it itself |
|---|---|---|---|
| `silver` | Hi-fi silver / Hi-fi plata | the app's own look (`DESIGN.md`) | aluminium greys, black keys, green dot-matrix display |
| `mono` | Monochrome / Monocromo | cobalt.tools | black and white only, the open page simply inverted, lower-case typewriter labels (IBM Plex Mono) |
| `tagger` | Tag desk / Escritorio | Mp3tag, classic Windows utilities | XP-era warm grey window, blue outlines, orange under the mouse, green progress, low rows (24 px: more songs on screen), coloured icons (Selawik) |
| `playlist` | Playlist 98 / Playlist 98 | Winamp 2's classic skin | bevelled steel keys, gold rules in the title bar, green on black lists, orange sliders (Arimo, Silkscreen in the display) |
| `jukebox` | Jukebox / Rocola | iTunes 4 | brushed metal, blue-striped lists, glossy keys and scroll bars, olive display (Noto Sans) |
| `pocket` | Pocket synth / Sinte de bolsillo | Teenage Engineering's OP-1 | warm white, round keys, thin letters and icons, one colour per tool, black display (Hanken Grotesk) |
| `twoink` | Two-ink print / Dos tintas | risograph posters | fluorescent pink and blue ink on cream paper (dark: on blue paper), heavy outlines, printed dots up the sidebar (Bricolage Grotesque) |
| `tracker` | Tracker 87 / Tracker 87 | the Amiga's desktop: 2.0 (light), 1.3 (dark) | raised square keys, a drag bar along the top, pixel letters; dark has a white sidebar (Workbench) |

Names are our own; no logo, artwork, skin file or picture of those programs is used. The metal, paper,
printed dots and drag bars are drawn by `design/make_textures.py`. Fonts are free (OFL) with their licences beside them in `assets/fonts/skins`.

## How it works
- `core/skins/<key>.py` holds one `SKIN = Skin(...)` (`base.py` explains every field). `core/skins/__init__.py` lists the
  keys. A skin that is missing or has a fault is logged and left out; the default is used. No Qt in these files.
- `theme.apply(mode, skin=key)` refills the one `PALETTE`, loads the skin's fonts (only then), builds the style sheet and
  restyles the app, exactly like a light/dark switch (same time: about 0.2 s, v.8.13.4).
- `theme.RADIUS`, `RADIUS_PANEL`, `RADIUS_SMALL`, `RADIUS_SWITCH`, `FONT_FAMILY`, `MONO`, `DISPLAY`… are looked up in the skin each time.
  Write `theme.RADIUS`; `from core.theme import RADIUS` would freeze the first skin's value.
- A skin's `sheet(palette, dark)` returns style-sheet rules put after the app's own.
- Roles that only some skins set apart (`base.FOLLOWS`: `list_text`, `list_dim`, `list_ground`, `playing`, `key_face`,
  `key_arrow`, `nav_arrow`, and the sidebar's `nav_ground`, `nav_text`, `nav_quiet`, `nav_hover`, `nav_spot`: the ground of the small arrow under the mouse, may be see-through as `#AARRGGBB`) take the colour of the role they came from. Use `theme.LIST_TEXT` / `LIST_DIM` for words in list
  rows, never `TEXT` / `DIM` (Playlist 98's lists are green).
- `own_keys=True` (bevels, glass): keys change at once under the mouse, without the 100 ms colour steps.
- `logo=(ground, bars, dot)` (v.8.12.0): the app's logo in the window, sidebar, tray, taskbar and Dock while the skin is in
  use, the same in light and dark. `theme.bind` redraws it on a switch. The `.ico` / `.icns` files always have `base.LOGO`.
- `text_step=12` (v.8.13.0, Tracker 87): every text size becomes a multiple of 12 pt, the only sizes in which its pixel
  letters are sharp. Its one weight is shipped as 400, 500, 600 and 700, or Qt would smear a false bold.
- `sidebar_grows=True` (Tracker 87): the sidebar gets as wide as the longest page name needs (Spanish: 250 px, not 210).
- `core/skinpicker.py` (a card's frame, words and keys: `core/picturecard.py`): the cards, four in a row (`COLUMNS`), so the setup window stays low enough for small screens. Each paints a small app from the skin's own values, so it can never be out of date.

## Adding or removing a skin
1. Copy the nearest file in `core/skins`, change its values, add its key to `NAMES`.
2. Add its name and note to `SKIN_NAMES` / `SKIN_NOTES` in `core/texts.py` and `core/texts_es_mx.py`.
3. Fonts (in a `sheet` write `font-family: {css('Name')}`, `core/fonts.py`, so other scripts keep good letters): `.ttf` + `OFL-<family>.txt` in `assets/fonts/skins`; add them to `THIRD-PARTY-NOTICES.md`.
4. `python -m pytest tests/test_skins.py` checks colours, contrast, fonts, the switch and that every page fits.
5. Look at it: `python design/shots_qt.py --skin <key> --mode light` and `--mode dark`.

Removing one: delete its file and its key in `NAMES`.

## Known and on purpose
- `theme.finish` holds small repairs that only the new skins get; Hi-fi silver was left as it was. In silver the
  Audio | Video and − / + buttons are square although its rules ask for rounded ones (`pos` is a name Qt uses itself, so the
  rules never matched), the seek handle misses its top and bottom line, and hint words in empty boxes are paler than 4.5:1.
- Tracker 87's letters are wide: at 1280 px some Library buttons show only their icon, and in Spanish in the smallest
  window (960 x 600) the Library page scrolls sideways.
- In Monochrome, "biblioteca y etiquetas" is cut off in the sidebar (Spanish).
- Silkscreen (Playlist 98's display) has no arrow sign and an unusual "&"; the arrow comes from another font.
