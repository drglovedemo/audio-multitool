# DESIGN.md: Audio Multitool ("Hi-fi silver", v.8.5.0)

Read this before touching any UI. Values live in one place: `PALETTE` and the scale in `core/theme.py` (the tokens);
fonts in `core/fonts.py`, icons in `core/icons.py`. This file explains the choices. The approved style tile:
`design/style-tile.html` (open it in a browser). Older research and measured contrasts: `docs/design.md`.

**Skins (v.8.9.0):** this file describes "Hi-fi silver", the look all others are made from (a new copy of the app begins with
Monochrome since v.8.42.0). Seven more looks live in `core/skins`; their sources,
reasons and rules are in `docs/look-and-feel.md` (pictures of each: `docs/skins.md`). Layout, controls, states and words below hold for all of them; the palette,
fonts, sizes of corners and the "Refuse" list on textures and bevels are silver's own. Check new UI in every skin.

## Brief
- **Mode:** Operate (a working tool: scanability and standard controls lead).
- **Who and when:** people who are not programmers, in long sessions on Windows and Mac: downloading music,
  cleaning tags, converting, prepping songs (BPM, Camelot keys), listening.
- **Primary action:** per page, one black key bottom right ("Save all changes", "Convert 3 files", "Analyze"),
  Download's at the top.
- **Uniquely true here:** a whole "music prep bench" in one window that never changes the original files, and speaks
  DJ (Camelot codes).
- **Real content and ranges:** song titles 1-120 characters (with accents, other scripts), file names up to ~200
  characters (elided in the middle), lists from 0 to thousands of rows, times 0:01-10:00:00, BPM 60-200.

## Direction
- **Concept:** the cool light aluminium of late-70s/80s hi-fi separates (Technics, Sony ES): crisp, precise, calm
  in daylight; ink-black keys for the main action.
- **Signature move:** ONE dark vacuum-fluorescent-display language (dark glass, phosphor text, dot-matrix font) used
  only where the app shows what is live: the status bar, the Player's sidebar panel and its floating twin, the mini
  player. Nowhere else.
- **References:** 1) Ableton Live session view (flat mid-grey density) 2) Rekordbox / Mixed In Key (Camelot colours)
  3) mixing desks with colour caps 4) 80s Technics/Sony hi-fi with VFD displays 5) Swinsian / foobar2000 (dense
  library tables). **Picked:** tile B, "Hi-fi silver" (references 4 + 5), 15 December 2026.
- **Mood and palette reason:** light because the bench is used in daylight for long sessions; aluminium greys keep
  it calm, black keys make the one action obvious, phosphor marks the "live" parts (status, now playing).
- **Refuse (project-specific):** the old "dark graphite + amber" look; dashed disabled outlines; amber anything;
  rounded soft cards; the dot-matrix font outside the two display strips; texture, bevels or brushed-metal images
  (it is a palette and a feel, not a costume).

## Tokens (values in `core/theme.py`)
- **Palette roles:** background `#e3e4e0` (ground), surface `#cfd1cc` (faceplate: sidebar, headers), panel
  `#f1f1ee` (lists, groups, normal buttons, menus), field `#f9f9f7` (text boxes), line `#d3d5d0`, border `#b8bab4`,
  control_border `#6d6f6a`, text `#1b1d1e`, muted `#464a4d`, faint `#5d6165` (disabled words), primary `#1b1d1e`
  (the black key), teal `#0b6e58` (playing, saved), selection `#cbeadf`, changed
  `#efe2c2` (unsaved, always with a word), danger `#b3330e`, warning `#7a4b00`, bar_fill `#9fd8c4` (progress with
  its words inside), display strips: vfd_glass `#0e1714`, vfd_text `#78f0cc`, vfd_dim `#4fae92`, vfd_track
  `#28423a`, vfd_alert (problems on the status bar, with a warning sign).
- **Dark look "Hi-fi graphite" (v.8.6.0, approved style tile `design/dark-tile/style-tile-dark.png`):** same roles, `DARK` in
  `core/theme.py`: background `#1c1e1f`, surface `#121415`, panel `#272a2b`, field `#151718`, border `#434749`, control_border
  `#8a8f93`, text `#e8e9e5`, muted `#b4b8ba`, faint `#8f9498`, primary = silver key `#dcdeda` with `on_primary` `#121415`,
  teal/ok `#4fd6b0`, danger `#ff8f78`, warning `#e6b84f`, selection `#1b3430`, changed `#4a3b14`; the display strips stay
  phosphor on near-black glass, with a dim `vfd_edge` line on top of the status bar. **Adding a colour:** add the role to
  BOTH `LIGHT` and `DARK` (a test fails if they differ), check its contrast pairs in `tests/test_dark_mode.py`, and read
  it live (`theme.PALETTE[...]`), never at import.
- **Type:** Schibsted Grotesk 400/500/600 (OFL) for everything; Doto 900 (OFL) only in the display strips; Red Hat
  Mono 500 (OFL) for times and numbers that must line up. Scale (Windows pt; ×4/3 on a Mac): title 15 pt (20 px),
  section 11 pt, body 10 pt (13 px), small 9 pt, display 12-14 pt. Sentence case everywhere; no all-caps labels.
- **On Windows** (v.8.25.3): vertical hinting, and plain text one step heavier (400 → 500; Tag desk stays 400, its
  font has no 500). In a skin's own rules write `{weight(400)}` / `{weight(500)}` (`core/skins/base.py`) for plain and slightly stronger words.
- **Lists:** a cell's words start and end 8 px inside their column, exactly under the header's; numbers line up on the
  right and so does their header. An icon in a button stands 6 px before its words.
- **A DJ set is a chain** (v.8.42.0, the owner's choice "B"): a card per song, and between two cards the way from one into the other, on one upright line. Always
  sign + word + reason (✓ Good, ≈ Possible, ⚠ Hard; Lucide icons). Hard = the line is broken, so it is seen without its colour. The card of the song that plays is filled, the clicked one has a 2 px outline (the owner's wish, v.9.0.1; both: the outline inside the fill).
- **The set's player** (v.8.44.0, the owner's choice "A"): a panel in the right column, under the song's: cover and name, the song's shape with the mix to come tinted,
  the keys, four round knobs, the volume, what comes next and how. Knobs: a 270° ring, lit from its middle in the playing colour, the pointer in the key's ink (`key_ink`), name and value under it.
- **The card for one transition** (v.9.0.0, the owner's choice: both sizes, a key on the card between them): a picture per preset, two bands of small squares, the song that goes (quiet)
  over the one that comes (playing colour), highs on top, bass at the bottom, bright = heard. The chosen tile is filled; a dot marks the suggested one, the words say why. Its size changes in 320 ms, every
  part gliding to its new place; nothing fades out and in again.
- **A smaller page in the sidebar** (v.8.42.0): 26 px further in, 9 pt, under the page it belongs to; the page's arrow unfolds it.
- **Moving rows by hand** (v.8.20.0): a 2 px teal line where they will go, starting at that folder's indent, and a small tag (panel,
  1 px border) beside the mouse with the song's name or "3 songs". The rows themselves stay put until let go.
- **The Player's list** (v.8.21.0): playing = the panel 10 % towards the playing colour, always lighter than a selected row. Songs that
  are past look like the others (dimmed until v.8.25.0: they seemed unplayable). A closed folder with the playing song in it has the same tint (v.8.23.0).
- **Its folder rows** (v.8.23.0): the first cover found inside. Compact: like a song's row. Roomy (every row, songs too, v.8.23.1): 46 px,
  cover 32 px, under a folder's name the number of songs (`ROOMY_*` in `core/theme.py`). Monochrome has no stripes there (`Skin.plain_queue`), only faint lines.
- **Its size grip** (v.8.33.0): in the header before "Title", 24 px, the two corner lines of the page cover's grip in the header's own colour
  (`Skin.header_ink`); under the mouse a panel with a line round it. Covers 20-96 px, corners never rounder than 10 px, letters as much bigger as the row from
  46 px on (v.8.39.0; pixel letters in whole steps), rows as high as compact and roomy ones at those sizes and 14 px more than the cover above that.
- **The bars beside the cover** (v.8.35.0; in the big view too, v.8.36.0): 9 px wide with round ends, one every 16 px (the only size since v.8.40.0), 18 px from the cover or the song's name; the first up to 92 % of the
  cover's height and 55 % opaque in the colour for what plays, the last 12 % and 5 %. Both sides alike. Still: a 2 px line. Never behind words or
  buttons, and quieter than the title and the Play key. Other looks by choice (v.8.37.0, `core/visuals.py`): wave or dots, thin or thick; with the person's
  or the cover's colours it is stronger (85-95 %), and a gradient keeps 45 % at the end, so its last colour is seen.
  Low beside the cover by choice (v.8.39.0): never over half the height, a quarter beside the cover.
- **Always round, in every skin** (v.8.11.0): the Player's search bar (a 34 px pill) and the small covers in its list (24 px,
  corners 7 px). `SEARCH_*` and `LIST_COVER*` in `core/theme.py`.
- **Sizes:** controls 28 px high, table rows 26-30 px; radius 4 px (2 px for small parts: chips, check boxes,
  menu items); 1 px lines; no focus outline on anything (v.8.35.3). Spacing 4/6/8/12/16/20/24. No shadows, no gradients, no glow.
  The Player's own sizes and text sizes are named in `core/theme.py` too (`SIZE_*`, `TRANSPORT_PAD`, `SEEK_*`, `TIP_PAD_*`,
  `LINE`); `tools/player/tests/test_look.py` fails if `look.py` types a raw `px`/`pt` size or a font name.
- **Tooltips** (v.8.37.0): words 5 px from the top and 7 px from the side. Qt adds the padding twice: set `TIP_PAD_*`, then measure.
- **The time over a playback bar** (`core/timetip.py`, v.9.1.1): at one height right above the bar, moves sideways only and without delay, stops at both ends. No tooltip.
- **Words** (v.8.36.0): a setting says what it does in its title; a line under it only for what the title cannot say (the person's own files, a
  condition, where to find it). A tooltip or hint is one short line, never the button's name again. A question says what happens to the files,
  then asks. What only helps the search in Settings goes into `FIND_WORDS` (`app/texts.py`), not on the page.
- **Motion** (`core/motion.py`): 100 ms hover fades, 150-200 ms slides of panels, ease-out, off with Reduce Motion. What changes as a
  whole (a page, the Player's big view, the side menu) goes over straight into the new look, never through an empty moment
  (v.8.13.1). What folds open is uncovered from the top (`core/unfold.py`), a folder's rows too (`core/rowfold.py`); nothing
  in it or around it is squeezed or moves back on the way (v.8.25.1). In the Player a folder opened near the bottom goes up as far as its songs need (v.8.31.0). A folder's arrow: › closed, down open, a light ground
  under the mouse. The sidebar's small arrow too: down while its menu is open (`widgets.MenuArrow`, v.8.26.0).
  Rows that join, leave or move in a list (`core/rowshift.py`, v.8.28.0): 250 ms, new ones fade in, gone ones fade out, the others
  glide. The playing song's cover: 350 ms, even speed, the new one over the old one, never through the empty square.
  The open page's outline in the sidebar fades out where it was and in where it is now, 200 ms. A highlight never travels
  from button to button (owner, v.9.1.1: distracting, and it looks AI-made).
- **Drop-downs and menus** (v.8.30.0): out of their own box or button, 2 px under it, over it when there is no room below, never on it
  (`core/style.py` `drop_from`, `widgets.drop_menu`). The wheel never changes a drop-down. A menu whose entries do not explain themselves
  begins with a small quiet line (`widgets.add_menu_heading`).
- **Icons:** Lucide (ISC), one stroke width 1.75, drawn in the kind's own colour (`core/icons.py`,
  `widgets.button(..., icon='add_file')`). No emoji, no unicode glyphs as icons.

## Screens and states
| Screen | Purpose | States to build |
|---|---|---|
| Shell (sidebar, title strip, status bar) | move between tools; see what runs | open page, hover, focus, Player panel playing/paused/hidden, status idle/busy/error |
| Download | links in, files out | empty, links pasted, downloading, failed row, done |
| Library & Tags | edit tags and covers | empty, rows, selection (1 / several), unsaved, saved, failed, long file name |
| Convert / BPM & Key | batch work on files | empty, queued, running %, done, failed, missing ffmpeg |
| DJ sets (under BPM & Key) | order songs for mixing | empty, one song, all fine, unsure, not placed, clash, 200+, long names, file gone, Swap open; its player: playing, mixing, paused, last song, low window; the card for a transition: small, big, half-way, no beat, being heard |
| Settings | change something, find it fast | overview, each section, search with hits, nothing found, a program missing, small window, Spanish |
| Player | listen | nothing playing, playing, paused, big view, mini player, EQ folded/unfolded |
| Settings, setup, dialogs | set up once | groups, fold-outs, program missing, error text |

## Components
Three button kinds (main black key, normal panel, quiet words) in default/hover/pressed/focus/disabled; text box
(default/hover/focus/error/disabled); drop-down; Switch (square toggle); check box (square, painted); segmented
choice (checked = black); table (panel, faceplate header, row lines, selection tint, unsaved tint + word, failed =
icon + word, `widgets.StatusDelegate`); file names elided in the middle (`ElideMiddleDelegate`); empty list
(`EmptyState`: quiet icon + hint); page footer strip (`widgets.footer()`, a line, buttons, the main key right);
Camelot/tag chip (2 px, outlined); progress (phosphor-teal fill with the words inside); display strip (status bar,
Player panel, mini player); status line with icon, red error block, problem row (`app/parts.py`). The title strip is
32 px with 46×32 window buttons. Library's list starts with eight columns (Album Artist, Disc, Explicit and Cover
hidden; all in the editor, Columns… shows them). New component or colour? Add it to `PALETTE` and here first.

**Guided tour (v.8.41.0):** everything is dimmed (`VEIL` in `core/theme.py`, 46 % over light, 62 % over dark) but the real control, 6 px of light round it
with a 2 px line; controls side by side share one field. The card is a panel, 344 px, no shadow or arrow: title, one or two sentences, the
step's number ("3 of 10"), Back quiet, Next as the main key, × at the top. Never over what it is about. No movement between steps.

**Button layouts (v.8.16.0, Settings → Look → Button layout; Download v.8.17.0):** Classic, Top bar, Side column, Minimal (`core/buttonlayout.py`). In every
one: the main key is in sight (in the column and in Minimal at the bottom right, as in Classic), Cancel stands beside it, the
kinds of buttons stay the same, thin lines part the groups; in the column icons and words line up on the left, the main key's
are centred. Check a new button on such a page in all four.
**The Player's (v.8.17.0, `tools/player/layouts.py`):** those four and Bottom bar. In every one the play key is in the middle of its row,
the seek bar is as wide as that part of the page, and the cover keeps to the place chosen for it. Cover to begin with: 140 px, 96 in Top bar, 220
in Side column. The equalizer's sliders always open over the list, never in a bar. The big view is Classic's in all five.

## Screenshot scenes
`python design/shots_qt.py [--skin mono] [--mode dark] [--only library,gallery]` saves pictures of every page and the controls gallery to
`design/shots/` without showing anything on screen. `design/scenes.py` has the base scenes; each area adds its own in
`design/scenes_<area>.py` (lists, player, app), with real content and every state.
