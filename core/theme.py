"""Look of the whole app: one palette, one style sheet and the app icon. "Hi-fi silver" (v.8.5.0) is written here;
the other skins (v.8.9.0) are files in core/skins that bring their own colours, fonts, corners and a few extra rules.

Every colour in the app comes from PALETTE; every size of the style sheet from the scale written beside it. The
design rules and the approved style tile: DESIGN.md and design/style-tile.html. Icons: core/icons.py; fonts:
core/fonts.py.
"""
from __future__ import annotations

import re
import sys
from functools import cache
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QGuiApplication, QIcon, QImage, QPainter, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from . import fonts, latestyle, skins, system
from .skins.base import LOGO


# ---------- Palette ----------

def mix(a: str, b: str, amount: float) -> str:
    """Colour a moved ``amount`` (0–1) of the way towards colour b."""
    ca, cb = QColor(a), QColor(b)
    return QColor(round(ca.red() + (cb.red() - ca.red()) * amount),
                  round(ca.green() + (cb.green() - ca.green()) * amount),
                  round(ca.blue() + (cb.blue() - ca.blue()) * amount)).name()


# "Hi-fi silver" (v.8.5.0, owner's choice, 15 December 2026; style tile in design/style-tile.html): the cool light
# aluminium of late-70s/80s hi-fi separates, ink-black keys, and ONE dark display language (a vacuum-fluorescent
# display: dark glass, phosphor text, dot-matrix font) used only for the Player's sidebar panel and the status bar.
# Every colour of the app is here; widgets ask for these names, never for a literal. The older names (surface, raised,
# primary...) are kept so the tools keep working; their meaning in this palette is written beside each.
LIGHT = {
    # ground and layers: shade steps and 1 px lines, never shadows
    'background': '#e3e4e0',      # the window's ground: pages
    'surface': '#cfd1cc',         # the faceplate: sidebar, table headers, quiet panels
    'panel': '#f1f1ee',           # raised parts: lists, setting groups, normal buttons, menus
    'raised': '#f1f1ee',          # (older name) buttons and pop-ups: the same as panel
    'field': '#f9f9f7',           # text boxes, drop-down boxes, number boxes
    'line': '#d3d5d0',            # row lines and dividers
    'border': '#b8bab4',          # outline of panels and normal buttons
    'line_strong': '#8f918c',     # the window's own edge
    'control_border': '#6d6f6a',  # outline of text boxes: 3:1 against every ground
    # ink
    'text': '#1b1d1e',
    'muted': '#464a4d',           # secondary text, quiet buttons' words
    'secondary': '#464a4d',
    'faint': '#5d6165',           # disabled words: still 4.5:1, told apart by the flat fill and the lighter outline
    # the black key: the one main button per page, switches that are on, progress, the volume's filled part
    'primary': '#1b1d1e',
    'primary_hover': '#34383b',
    'primary_pressed': '#000000',
    'accent': '#34383b',
    'on_primary': '#f1f1ee',
    'key_disabled': '#c4c6c1',
    # interaction shades
    'hover': '#d5d7d2',           # quiet buttons, sidebar items and menu items under the mouse
    'pressed': '#c3c5c0',
    'panel_hover': '#f9f9f7',     # a normal button under the mouse gets lighter
    'menu_hover': '#d5d7d2',
    'nav_active': '#f1f1ee',      # the open page in the sidebar: a raised panel with an outline
    'selection': '#cbeadf',       # selected rows: a pale phosphor tint
    'changed': '#efe2c2',         # cells and rows with unsaved edits (always with the word "Unsaved" or an icon)
    'changed_selected': '#dde5c9',
    'bar_fill': '#9fd8c4',        # progress bars that print a number inside the filled part
    # meaning: never colour alone (an icon or a word goes with it)
    'teal': '#0b6e58',            # keyboard focus, the open page's light, playing, saved
    'ok': '#0b6e58',
    'danger': '#b3330e',
    'danger_tint': '#f4e0d7',
    'warning': '#7a4b00',         # warning WORDS (dark amber): CHANGED is a background tint, never text
    'caption_close': '#b3330e',   # the window's close button under the mouse
    # the display strips (vacuum-fluorescent display): dark glass, phosphor words
    'vfd_glass': '#0e1714',
    'vfd_edge': '#0e1714',        # the status strip's top line (a dim phosphor edge in the dark set)
    'vfd_hover': '#1a2924',
    'vfd_text': '#78f0cc',
    'vfd_dim': '#4fae92',
    'vfd_track': '#28423a',
    # the app's own screens (v.8.5.0): a problem on the display strip (always with the error sign; 8:1 on the glass)
    'vfd_alert': '#ff8f78',
}

# "Hi-fi graphite" (v.8.6.0, owner-approved style tile design/dark-tile/style-tile-dark.png): the same roles in a
# dark set. The key stays silver with dark words; the display strips keep their look (only a touch darker).
DARK = {
    'background': '#1c1e1f', 'surface': '#121415', 'panel': '#272a2b', 'raised': '#272a2b', 'field': '#151718',
    'line': '#323637', 'border': '#434749', 'line_strong': '#6e7377', 'control_border': '#8a8f93',
    'text': '#e8e9e5', 'muted': '#b4b8ba', 'secondary': '#b4b8ba', 'faint': '#8f9498',
    'primary': '#dcdeda', 'primary_hover': '#f1f2ee', 'primary_pressed': '#bfc2be', 'accent': '#b4b8ba',
    'on_primary': '#121415', 'key_disabled': '#2c2f30',
    'hover': '#303436', 'pressed': '#3b3f41', 'panel_hover': '#323638', 'menu_hover': '#303436',
    'nav_active': '#2a2d2e', 'selection': '#1b3430', 'changed': '#4a3b14', 'changed_selected': '#2f3b22',
    'bar_fill': '#1d6b57',
    'teal': '#4fd6b0', 'ok': '#4fd6b0', 'danger': '#ff8f78', 'danger_tint': '#41201a', 'warning': '#e6b84f',
    'caption_close': '#c4351a',
    'vfd_glass': '#060b09', 'vfd_edge': '#2c4d42', 'vfd_hover': '#13201b', 'vfd_text': '#78f0cc', 'vfd_dim': '#4fae92',
    'vfd_track': '#223a32', 'vfd_alert': '#ff8f78',
}

# Roles that only some skins set apart (core/skins); here they equal the role they came from.
for _p in (LIGHT, DARK):
    _p.update({'key_ink': _p['text'],           # a normal button's words
               'nav_ink': _p['primary'],        # the open page's icon in the sidebar
               'stripe': mix(_p['panel'], _p['background'], 0.35),      # every second list row
               'list_text': _p['text'],         # words in the lists' rows (Playlist 98: green)
               'list_dim': _p['muted'],
               'playing': _p['teal'],           # the playing song's row
               'nav_arrow': _p['muted'],        # the small arrow on the open page's button
               'list_ground': _p['panel'],      # behind the lists' rows
               'key_face': _p['panel'],         # a normal button
               'key_arrow': _p['muted'],        # the small arrow on a normal button that opens a menu
               'fader': _p['primary'],          # the equalizer's raised part
               'mark': _p['primary'],           # thin marks of what is chosen (a card's edge, a line's handle): 3:1 against every ground
               'track': _p['line_strong'],      # the quiet part of a knob's ring, a wave, a line with a handle: 3:1 on a panel
               'nav_ground': _p['surface'],     # the sidebar, for a skin that gives it a colour of its own: its ground,
               'nav_text': _p['text'],          # its words,
               'nav_quiet': _p['muted'],        # the icons of the pages that are not open,
               'nav_hover': _p['hover'],        # and a page's button under the mouse
               'nav_spot': _p['pressed']})      # the small arrow's ground under the mouse (may be see-through: #AARRGGBB)
LIGHT['track'] = '#898b86'          # (the window's edge is a little too light for it)

PALETTES = {'light': LIGHT, 'dark': DARK}       # the default skin's

# The ONE palette the app reads: a dict that ``apply`` refills in place, so every module that holds PALETTE (or P)
# sees the new colours at once. Never copy a value at import time: read PALETTE[...] when you draw or build a sheet.
PALETTE = dict(LIGHT)
P = PALETTE
_forced = [False]       # whether the platform was told an explicit scheme (and must be released for 'system')
_state = {'mode': 'light',      # the palette now in use ('light' or 'dark')
          'skin': skins.DEFAULT,        # the skin now in use (core/skins)
          'font': False}        # whether apply has made the body font the application's font (hold_font)

# Names used across the tools (kept short on purpose: theme.TEXT, theme.DIM ...). They are looked up in the live
# PALETTE every time (module __getattr__), so they follow a theme switch. TEAL and PRIMARY: focus/playing colour and
# the main key.
_ALIASES = {'BACK': 'background', 'PANEL': 'surface', 'INPUT': 'field', 'BORDER': 'border', 'TEXT': 'text',
            'LIST_TEXT': 'list_text', 'LIST_DIM': 'list_dim', 'DIM': 'muted',
            'SELECT': 'selection', 'TEAL': 'teal', 'PRIMARY': 'primary', 'CHANGED': 'changed',
            'CHANGED_SELECT': 'changed_selected', 'ERROR': 'danger', 'OK': 'ok',
            'WARNING': 'warning'}     # WARNING is text; CHANGED is a background tint: never use it for text


# Fonts and corner sizes come from the skin in use, looked up live like the colours: write theme.RADIUS where you draw,
# never ``from core.theme import RADIUS``.
_FROM_SKIN = {'RADIUS': lambda s: s.radius, 'RADIUS_SMALL': lambda s: s.radius_small,
              'RADIUS_PANEL': lambda s: s.radius_panel, 'RADIUS_SWITCH': lambda s: s.radius_switch,
              'FONT_FAMILY': lambda s: fonts.css(s.ui), 'FONT': lambda s: f"font-family: {fonts.css(s.ui)}; ",
              'MONO': lambda s: fonts.css(s.mono, 'Menlo', 'Consolas') + ', monospace',
              'DISPLAY': lambda s: fonts.css(s.display),
              'DISPLAY_WEIGHT': lambda s: s.display_weight}


def skin() -> 'skins.Skin':
    return skins.get(_state['skin'])


def __getattr__(name: str):
    if name in _ALIASES:
        return PALETTE[_ALIASES[name]]
    if name == 'QSS':
        return current_qss()
    if name in _FROM_SKIN:
        return _FROM_SKIN[name](skin())
    raise AttributeError(name)


# A guided tour dims everything but what it points at (app/tour/veil.py): the same in every skin, stronger over a dark look
VEIL, VEIL_LIGHT, VEIL_DARK = '#0e1011', 0.46, 0.62

# The app's own fonts (core/fonts.py; which one: the skin). Sizes are in points; a Mac counts a point as
# 1/72 inch and Windows as 1/96, so they are scaled there to look the same. The body font (BODY_SIZE) is the
# application's font (app_font), not a rule of the style sheet: see app_font.
FONT_SCALE = 4 / 3 if system.IS_MAC else 1.0
BODY_SIZE = '10pt'          # every word that no rule gives another size

# The drop-down boxes' arrow: a style sheet can only show an image FILE there, so the Lucide chevron is shipped as two
# small SVGs (assets/icons, made from core/lucide.py in the muted and disabled colours; packaged with the fonts).
ICON_FOLDER = (Path(__file__).resolve().parent.parent / 'assets' / 'icons').as_posix()

# Sizes (one scale): control height 28 px, 1 px lines, 2 px focus ring; corners: the skin (4 px, 2 px small parts).
LINE = 1                # px: a line

# Text sizes the Player's style sheet names (tools/player/look.py), with the 'pt' so scale_points still reaches them.
SIZE_NUMBER = '8.5pt'   # the equalizer's dB numbers
SIZE_SMALL = '9pt'      # small text, the times on the page, a dim line on the display
SIZE_BODY = '10pt'      # body text (a tooltip, a strong line on the display)
SIZE_SECTION = '11pt'   # the small display time
SIZE_DISPLAY = '14pt'   # the display's time

# Player sizes, px (the 32 px transport key is its 18 px icon + 2 x TRANSPORT_PAD + 2 x LINE).
TRANSPORT_PAD = 6               # a transport key's padding above and below (one less while it has the 2 px focus ring)
DISPLAY_PAD = 4                 # a display key's padding above and below
DISPLAY_CONTENT_HEIGHT = 18     # a display key's smallest content height
DISPLAY_SONG_HEIGHT = 42        # the display's "open the playing song" button
DISPLAY_SMALL_HEIGHT = 22       # a small display button (the mini player's close key)
SEEK_TRACK, SEEK_TRACK_HOVER = 2, 4     # the seek line's thickness, and under the pointer
SEEK_HANDLE = 8                 # its handle's width (shown on hover and focus)
VOLUME_HANDLE = 4               # the volume line's handle width
HANDLE_OVERHANG = 4             # how far a handle stands above and below its line
SEARCH_HEIGHT = 34              # the search bar above the list: a pill (its corners are half its height, in every skin)
SEARCH_PAD, SEARCH_PAD_END = 11, 4      # the room before its magnifying glass and after its clear button
SEARCH_CLEAR = 24               # the round clear button
LIST_COVER, LIST_COVER_RADIUS = 24, 7   # a song's small cover in the list (rounded in every skin); lower rows: smaller
ROOMY_COVER, ROOMY_ROW = 32, 46        # px: a cover and a row in the Player's roomy list (v.8.23.0)
LIST_COVER_ROOM = 4             # at least this much of the row's height stays free around it
LIST_COVER_ROUND = 10           # px: the corners of a cover in the list never get rounder than this, however big it is (v.8.33.0)
LIST_COVER_GAP = 5              # between it and the title (more than Qt's own 3)
COVER_VEIL, ON_COVER = '#99000000', '#ffffff'   # the playing song's cover is darkened, its level marks white on it
STEPPER_BUTTON = 28             # the round - and + buttons of a number box (core/stepper.py)
TIP_PAD_V, TIP_PAD_H = 0, 2     # a tooltip's padding, up and down, left and right. Qt adds the larger one again on every side, and 3 px:
                                # its words stand 5 px from the top and 7 px from the side (5 and 8 here made 16 and 20)


def _blend(a: str | None, b: str | None, amount: float) -> str:
    """A colour ``amount`` of the way from a to b, where None is "transparent" (the other colour, see-through; one that
    is see-through itself, #AARRGGBB, keeps its share)."""
    if a is None and b is None:
        return 'transparent'
    if a is None or b is None:
        colour = QColor(b if a is None else a)
        alpha = amount if a is None else 1 - amount
        return f'rgba({colour.red()}, {colour.green()}, {colour.blue()}, {round(alpha * colour.alpha())})'
    return mix(a, b, amount)


def hover_steps(p: dict, own_keys: bool = False) -> str:
    """The in-between looks of each button kind and of text, drop-down and number boxes while their hover colours
    fade (``core.style`` steps the ``hin`` property 1, 2 as the mouse comes, ``hout`` 2, 1 as it goes). Step k is k/3
    of the way from rest to hover. Each kind: (selector, {property: (resting colour, hover colour)}); None =
    transparent. ``own_keys``: the skin draws its keys itself (bevels, glass), so they change at once, without steps."""
    kinds = [
        ('QPushButton', {'background': (p['key_face'], p['panel_hover']), 'border-color': (p['border'], p['line_strong'])}),
        ('QPushButton[role="primary"]', {'background': (p['primary'], p['primary_hover']),
                                         'border-color': (p['primary'], p['primary_hover'])}),
        ('QPushButton[role="ghost"]', {'background': (None, p['hover']), 'border-color': (None, None)}),
        ('QPushButton[role="icon"]', {'background': (None, p['hover']), 'border-color': (None, None)}),
        ('QPushButton[role="stepper"]', {'background': (p['key_face'], p['panel_hover']),
                                         'border-color': (p['border'], p['line_strong'])}),
        ('QPushButton[role="danger"]', {'background': (p['key_face'], p['danger_tint']),
                                        'border-color': (p['border'], p['danger'])}),
        ('QPushButton[role="segment"]', {'background': (p['key_face'], p['panel_hover']), 'color': (p['muted'], p['text']),
                                         'border-color': (p['border'], p['border'])}),
        ('QPushButton[nav="true"]', {'background': (None, p['nav_hover']), 'color': (p['nav_text'], p['nav_text']),
                                     'border-color': (None, None)}),
        ('QPushButton[role="caption"]', {'background': (None, p['hover'])}),
        ('QPushButton[role="caption_close"]', {'background': (None, p['caption_close'])}),
        ('QToolButton[navmenu="true"]', {'background': (None, p['nav_spot'])}),
        ('QToolButton[fieldbutton="true"]', {'background': (None, p['hover'])}),
        ('QTabBar QToolButton', {'background': (p['panel'], p['panel_hover']), 'border-color': (p['border'], p['line_strong'])}),
        # text, drop-down and number boxes: only their outline darkens. These rules come before the boxes' own
        # :disabled rules, which win over the "hout" steps
        *((kind, {'border-color': (p['control_border'], p['text'])})
          for kind in ('QLineEdit', 'QComboBox', 'QSpinBox', 'QDoubleSpinBox')),
    ]
    rules = []
    for selector, colours in kinds:
        if own_keys and selector.startswith('QPushButton') and 'nav' not in selector and 'caption' not in selector:
            continue
        for step in (1, 2):
            body = ' '.join(f'{name}: {_blend(rest, hover, step / 3)};' for name, (rest, hover) in colours.items())
            rules.append(f'{selector}[hin="{step}"]:hover, {selector}[hout="{step}"] {{ {body} }}')
    return '\n'.join(rules) + '\n'


def finish(p: dict, r: int, inner: int, dark: bool) -> str:
    """What every skin gets except Hi-fi silver, which stays as the owner approved it: rounded outer corners for joined
    buttons and round - and + buttons (silver's own rules for these never took effect), table headers that follow the
    table's round corners, a seek handle that is neither cut off nor lost in the dark, and hint words at full contrast
    (Qt draws them half see-through)."""
    size = STEPPER_BUTTON - 2           # inside the 1 px outline
    small = min(r, STEPPER_BUTTON // 2)
    return f"""
QPushButton[role="segment"][place="first"] {{ border-top-left-radius: {r}px; border-bottom-left-radius: {r}px; }}
QPushButton[role="segment"][place="last"] {{ border-top-right-radius: {r}px; border-bottom-right-radius: {r}px;
    border-left: none; }}
QPushButton[role="stepper"] {{ min-width: {size}px; max-width: {size}px; border-radius: {small}px; }}
QHeaderView::section:first, QHeaderView::section:only-one {{ border-top-left-radius: {inner}px; }}
QHeaderView::section:last, QHeaderView::section:only-one {{ border-top-right-radius: {inner}px; }}
QSlider#SeekSlider {{ min-height: 22px; }}
QSlider::handle:horizontal {{ background: {p['text'] if dark else p['panel']}; }}
QLineEdit, QPlainTextEdit, QTextEdit {{ placeholder-text-color: {p['faint']}; }}
"""


def row_keys(row_trim: int) -> str:
    """Keys inside list rows (Download's Play) in a skin with lower rows: lower too, so they stay inside their row."""
    if not row_trim:
        return ''
    return 'QTableView QPushButton, QTableView QPushButton:hover { min-height: 14px; padding: 2px 12px; }\n'


def app_font() -> QFont:
    """The body font of every widget: Schibsted Grotesk, BODY_SIZE (scaled on a Mac like the sheet's sizes).

    Set on the application by ``apply`` (v.8.6.1), not in the style sheet: a font in the sheet's ``*`` rule made Qt set
    and announce the font of every widget again at each restyle (3,000 font changes while the window was built, and
    ~16,000 at a light/dark switch). The sheet's own font rules (titles, the display strips...) still start from it."""
    font = QFont(fonts.families(skin().ui))          # with the system's fonts for Japanese, Arabic, emoji...
    font.setPointSizeF(float(scale_points(BODY_SIZE)[:-2]))
    if system.IS_WINDOWS:
        # Low-density screens (v.8.25.3): most of the app's fonts carry no hints, so lines fell between two rows of pixels
        # and turned gray. This lays them on the rows; the fonts of the style sheet and of painted text take it over.
        font.setHintingPreference(QFont.HintingPreference.PreferVerticalHinting)
        font.setWeight(QFont.Weight(skin().windows_weight))
    return font


def hold_font() -> None:
    """Make the body font the application's font again, once ``apply`` has put the app's look on. Called by
    core.style each time Qt installs the app's style, which happens inside every change of the style sheet: Qt then
    hands menus, lists, tooltips, message boxes... the platform's own fonts again (Segoe UI on Windows, several system
    fonts and sizes on a Mac) and would give them to those widgets right after. Setting the application's font there,
    before the widgets are styled, takes those fonts away."""
    app = QApplication.instance()
    if _state.get('font') and app is not None:
        app.setFont(app_font())


def build_qss(p: dict) -> str:
    look = skin()
    font, mono, display = __getattr__('FONT'), __getattr__('MONO'), __getattr__('DISPLAY')
    r, panel, small = look.radius, look.radius_panel, look.radius_small
    inner = max(0, panel - 1)           # what lies inside a panel's 1 px outline
    dark = QColor(p['background']).lightness() < 128
    chevron = 'chevron-down' + ('-light' if QColor(p['field']).lightness() < 128 else '')
    return f"""
* {{ color: {p['text']}; }}   /* the body font is the application's font (app_font), not a rule here */
QMainWindow, QDialog, QWidget#Page, QStackedWidget#Pages {{ background: {p['background']}; }}
QWidget {{ background: transparent; }}
QDialog {{ background: {p['background']}; }}   /* after the QWidget rule, so popups aren't see-through */
QToolTip {{ {font}font-size: {BODY_SIZE}; background: {p['text']}; color: {p['on_primary']};
    border: 1px solid {p['text']}; padding: {TIP_PAD_V}px {TIP_PAD_H}px; border-radius: {panel}px; }}
    /* really round: core.style.round_tip makes the tooltip's window see-through. Its own window, so the body font is
       named here too, in case a platform gives tooltips a font of their own */

/* text: one scale (title 15 pt = 20 px, section 11 pt, body 10 pt = 13 px, small 9 pt = 12 px) */
QLabel[role="title"] {{ font-size: 15pt; font-weight: 600; }}
QLabel[role="big_title"] {{ font-size: 20pt; font-weight: 600; }}
QLabel[role="big"] {{ font-size: 13pt; font-weight: 500; }}
QLabel[role="big_dim"] {{ color: {p['muted']}; font-size: 11pt; }}
QLabel[role="brand"] {{ color: {p['nav_text']}; font-size: 10pt; font-weight: 600; }}
QLabel[role="section"] {{ color: {p['text']}; font-size: 11pt; font-weight: 600; }}
QLabel[role="strong"] {{ font-weight: 600; }}
QLabel[role="heading"] {{ color: {p['text']}; font-size: 11pt; font-weight: 600; }}
QLabel[role="version"] {{ color: {p['muted']}; font-size: 9pt; }}
QLabel[role="dim"] {{ color: {p['muted']}; }}
QLabel[role="window_title"] {{ color: {p['text']}; font-weight: 600; padding: 0px 6px; }}   /* app/dialogbar.py */
QLabel[role="error"] {{ color: {p['danger']}; }}
QLabel[role="ok"] {{ color: {p['ok']}; }}
QLabel[role="warning"] {{ color: {p['warning']}; }}
QLabel[role="empty"] {{ color: {p['muted']}; font-size: 10.5pt; }}

/* sidebar: the faceplate; the open page is a raised panel with an outline (QFrame#NavMarker fades in behind the
   buttons) */
QFrame#Sidebar {{ background: {p['nav_ground']}; border-right: 1px solid {p['border']}; }}
QPushButton[nav="true"] {{ background: transparent; border: 1px solid transparent; border-radius: {r}px;
    color: {p['nav_text']}; padding: 6px 1px 6px 10px; text-align: left; font-size: 10pt; font-weight: 500; }}
    /* little room on the right: a long name in the open page's bolder letters just fits */
QPushButton[nav="true"]:hover {{ background: {p['nav_hover']}; }}
QPushButton[nav="true"][under="true"] {{ font-size: 9pt; padding-top: 4px; padding-bottom: 4px; }}      /* DJ sets, under BPM & Key */
QPushButton[nav="true"]:checked, QPushButton[nav="true"]:checked:hover {{ background: transparent; color: {p['nav_text']};
    font-weight: 600; }}
    /* no outline of its own: it would stand there before the marker arrives */
QPushButton[nav="true"]:checked {{ border-color: transparent; }}
QFrame#NavMarker {{ background: {p['nav_active']}; border: 1px solid {p['border']}; border-radius: {r}px; }}
QTreeWidget[chain="true"], QTreeWidget[chain="true"]:focus {{ background: transparent; border: none; }}     /* a DJ set: cards on the page */
QToolButton[navmenu="true"] {{ background: transparent; border: none; border-radius: {small}px; padding: 3px; }}
QToolButton[navmenu="true"]:hover {{ background: {p['nav_spot']}; }}
QToolButton[fieldbutton="true"] {{ background: transparent; border: none; border-radius: {small}px; padding: 2px; }}
QToolButton[fieldbutton="true"]:hover {{ background: {p['hover']}; }}
QToolButton[fieldbutton="true"]:pressed {{ background: {p['pressed']}; }}
QTabBar QToolButton {{ background: {p['panel']}; border: 1px solid {p['border']}; border-radius: {r}px; }}
QTabBar QToolButton:hover {{ background: {p['panel_hover']}; border-color: {p['line_strong']}; }}
QTabBar QToolButton:pressed {{ background: {p['pressed']}; }}

/* panels: one flat raised panel with an outline; never nested, never shadowed */
QFrame[role="card"], QFrame[role="panel"] {{ background: {p['panel']}; border: 1px solid {p['border']};
    border-radius: {panel}px; }}
QFrame[role="divider"] {{ background: {p['border']}; border: none; }}
/* settings: one panel per group, a thin line between rows, fold-outs on the page's ground */
QFrame#SettingGroup {{ background: {p['panel']}; border: 1px solid {p['border']}; border-radius: {panel}px; }}
QFrame#SettingRow {{ background: transparent; border: none; }}
QFrame#SettingRow[place="mid"], QFrame#SettingRow[place="last"], QFrame#FoldBody {{ border-top: 1px solid {p['line']}; }}
QFrame#SettingRow[place="first"], QFrame#SettingRow[place="only"] {{ border-top-left-radius: {inner}px;
    border-top-right-radius: {inner}px; }}
QFrame#SettingRow[place="last"], QFrame#SettingRow[place="only"] {{ border-bottom-left-radius: {inner}px;
    border-bottom-right-radius: {inner}px; }}
QFrame#SettingRow[fold="true"]:hover {{ background: {p['panel_hover']}; }}
QFrame#FoldBody {{ background: {p['background']}; border-bottom-left-radius: {inner}px;
    border-bottom-right-radius: {inner}px; }}
QGroupBox {{ background: {p['panel']}; border: 1px solid {p['border']}; border-radius: {panel}px;
    margin-top: 24px; padding: 12px 12px 12px 12px; }}
QGroupBox::title {{ subcontrol-origin: margin; subcontrol-position: top left; left: 0px; top: 0px;
    color: {p['text']}; font-weight: 600; font-size: 10pt; }}

/* buttons: three kinds, 28 px high. Main = role "primary": the black key (one per page). Normal = no role: a raised
   panel with an outline that gets lighter under the mouse. Quiet = roles "ghost" and "icon": words only, a shade
   under the mouse. Disabled: a flat ground-coloured fill, a lighter outline and grey words. */
QPushButton {{ color: {p['key_ink']}; background: {p['key_face']}; border: 1px solid {p['border']}; border-radius: {r}px;
    padding: 4px 12px; min-height: 18px; }}
QPushButton:hover {{ background: {p['panel_hover']}; border-color: {p['line_strong']}; }}
QPushButton:pressed {{ background: {p['pressed']}; border-color: {p['line_strong']}; }}
QPushButton:checked {{ background: {p['pressed']}; border-color: {p['line_strong']}; }}
QPushButton[role="primary"] {{ background: {p['primary']}; color: {p['on_primary']}; border: 1px solid {p['primary']};
    font-weight: 600; padding: 4px 14px; }}
QPushButton[role="primary"]:hover {{ background: {p['primary_hover']}; border-color: {p['primary_hover']}; }}
QPushButton[role="primary"]:pressed {{ background: {p['primary_pressed']}; border-color: {p['primary_pressed']}; }}
QPushButton[role="ghost"], QPushButton[role="icon"] {{ background: transparent; border: 1px solid transparent;
    color: {p['muted']}; padding: 4px 10px; }}
QPushButton[role="icon"] {{ padding: 4px 6px; }}
QPushButton[role="ghost"]:hover, QPushButton[role="icon"]:hover {{ background: {p['hover']}; color: {p['text']}; }}
QPushButton[role="ghost"]:pressed, QPushButton[role="icon"]:pressed {{ background: {p['pressed']}; }}
QPushButton[role="ghost"]:checked {{ background: {p['pressed']}; color: {p['text']}; }}
/* a button in a column of buttons (core/buttonlayout.py): icons and words in line */
QPushButton[stacked="true"] {{ text-align: left; }}
/* a button inside a list's row: low enough for the 24 px rows of some skins */
QPushButton[role="ghost"][cell="true"] {{ min-height: 14px; padding-top: 2px; padding-bottom: 2px; }}
/* number box buttons (core/stepper.py): round, 28 px, a normal button's colours */
QPushButton[role="stepper"] {{ border-radius: {STEPPER_BUTTON // 2}px; padding: 0px; min-height: 0px; min-width: 0px; }}
QPushButton[role="danger"]:hover {{ background: {p['danger_tint']}; border-color: {p['danger']}; color: {p['danger']}; }}
QPushButton[role="segment"] {{ background: {p['key_face']}; border: 1px solid {p['border']}; border-radius: 0px;
    padding: 4px 14px; color: {p['muted']}; }}
QPushButton[role="segment"]:hover {{ background: {p['panel_hover']}; color: {p['text']}; }}
QPushButton[role="segment"][pos="first"] {{ border-top-left-radius: {r}px; border-bottom-left-radius: {r}px; }}
QPushButton[role="segment"][pos="last"] {{ border-top-right-radius: {r}px; border-bottom-right-radius: {r}px;
    border-left: none; }}
QPushButton[role="segment"]:checked {{ background: {p['primary']}; color: {p['on_primary']}; border-color: {p['primary']};
    font-weight: 600; }}
QPushButton:disabled, QPushButton[role="stepper"]:disabled, QPushButton[role="danger"]:disabled,
QPushButton[role="segment"]:disabled {{
    color: {p['faint']}; background: {p['background']}; border: 1px solid {p['line']}; }}
QPushButton[role="primary"]:disabled {{ color: {p['faint']}; background: {p['key_disabled']};
    border: 1px solid {p['key_disabled']}; }}
QPushButton[role="ghost"]:disabled, QPushButton[role="icon"]:disabled {{ color: {p['faint']}; background: transparent;
    border-color: transparent; }}
/* the window's own minimize / maximize / close buttons (app/titlebar.py, Windows): flat, square, full strip height */
QPushButton[role="caption"], QPushButton[role="caption_close"] {{ background: transparent; border: none;
    border-radius: 0px; padding: 0px; min-height: 0px; }}
QPushButton[role="caption"]:hover {{ background: {p['hover']}; }}
QPushButton[role="caption"]:pressed {{ background: {p['pressed']}; }}
QPushButton[role="caption_close"]:hover {{ background: {p['caption_close']}; }}
QPushButton[role="caption_close"]:pressed {{ background: {mix(p['caption_close'], p['text'], 0.25)}; }}
{hover_steps(p, look.own_keys)}QSlider::groove:horizontal {{ background: {p['key_disabled']}; height: 4px;
    border-radius: {small}px; }}
QSlider::sub-page:horizontal {{ background: {p['primary']}; height: 4px; border-radius: {small}px; }}
QSlider::handle:horizontal {{ background: {p['panel']}; border: 1px solid {p['line_strong']}; width: 8px; height: 14px;
    margin: -6px 0; border-radius: {small}px; }}
QSlider::handle:horizontal:hover {{ border-color: {p['text']}; }}
QSlider::groove:horizontal:disabled, QSlider::sub-page:horizontal:disabled {{ background: {p['line']}; }}
QSlider::handle:horizontal:disabled {{ background: {p['background']}; border-color: {p['border']}; }}

/* inputs: 28 px high like the buttons, on the lightest shade */
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {p['field']}; border: 1px solid {p['control_border']}; border-radius: {r}px; padding: 3px 8px;
    min-height: 20px; selection-background-color: {p['selection']}; selection-color: {p['text']}; }}
QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{ border-color: {p['text']}; }}
QComboBox:on {{ border: 2px solid {p['teal']}; padding: 2px 7px; }}
QSpinBox, QDoubleSpinBox {{ padding: 2px 8px; min-height: 19px; }}   /* they add their own frame: 28 like the rest */
QLineEdit[role="band"] {{ padding: 2px 1px; margin: 0px 2px; min-height: 0px; }}
QLineEdit[error="true"] {{ border: 1px solid {p['danger']}; background: {p['danger_tint']}; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{ color: {p['faint']}; background: {p['background']};
    border-color: {p['border']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox {{ combobox-popup: 0; }}   /* a list that drops out of its box, not a menu over it (core/style.py, v.8.30.0) */
QComboBox::down-arrow {{ image: url("{ICON_FOLDER}/{chevron}.svg"); width: 14px; height: 14px; }}
QComboBox::down-arrow:disabled {{ image: url("{ICON_FOLDER}/{chevron}-disabled.svg"); }}
/* the open list of a drop-down: rounded (core.style makes its window see-through so the corners really are round),
   the hover shade on items, and a check mark beside the current item (drawn by core.style.ComboItems) */
QComboBoxPrivateContainer {{ background: transparent; border: none; }}
QComboBox QAbstractItemView {{ background: {p['panel']}; border: 1px solid {p['line_strong']}; border-radius: {panel}px;
    padding: 4px; outline: 0; }}
QComboBox QAbstractItemView::item {{ padding: 5px 10px 5px 28px; border: none; border-radius: {small}px;
    color: {p['text']}; }}
QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected {{ background: {p['menu_hover']};
    color: {p['text']}; }}
/* check boxes: the box and its check mark are painted by core.style. The ::indicator rules give only the size:
   with a colour or border here, Qt would draw the box itself. */
QCheckBox {{ spacing: 8px; border: 1px solid transparent; border-radius: {small}px; padding: 1px 3px; }}
QCheckBox::indicator, QAbstractItemView::indicator {{ width: 16px; height: 16px; }}

/* tables: a raised panel, row lines, a faceplate header */
QTableView, QTreeView, QListView {{ color: {p['list_text']}; background: {p['list_ground']};
    border: 1px solid {p['border']}; border-radius: {panel}px;
    gridline-color: {p['line']}; selection-background-color: {p['selection']}; selection-color: {p['text']};
    alternate-background-color: {p['stripe']}; outline: 0; }}
{row_keys(look.row_trim)}QHeaderView {{ background: {p['surface']}; border: none; border-top-left-radius: {inner}px;
    border-top-right-radius: {inner}px; }}
QHeaderView::section {{ background: {p['surface']}; color: {p['text']}; border: none;
    border-bottom: 1px solid {p['border']}; border-right: 1px solid {p['line']}; padding: 5px 8px; font-weight: 600;
    font-size: 9.5pt; }}
QHeaderView::section:hover {{ background: {p['hover']}; }}
QTableCornerButton::section {{ background: {p['surface']}; border: none; }}
QProgressBar {{ background: {p['background']}; border: 1px solid {p['border']}; border-radius: {small}px;
    text-align: center;
    color: {p['text']}; font-size: 8.5pt; font-weight: 600; min-height: 14px; max-height: 14px; }}
QProgressBar::chunk {{ background: {p['bar_fill']}; border-radius: 1px; }}
QProgressBar[role="thin"] {{ min-height: 4px; max-height: 4px; border: none; background: {p['key_disabled']};
    border-radius: {small}px; }}
QProgressBar[role="thin"]::chunk {{ background: {p['primary']}; border-radius: {small}px; }}

/* scrollbars */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle {{ background: {p['border']}; border-radius: 3px; }}
QScrollBar::handle:hover {{ background: {p['line_strong']}; }}
QScrollBar::handle:vertical {{ min-height: 28px; }}
QScrollBar::handle:horizontal {{ min-width: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ width: 0; height: 0;
    background: none; }}

/* small tab bars (activity drawer) */
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; color: {p['muted']}; padding: 5px 12px; border: none;
    border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {p['text']}; border-bottom: 2px solid {p['text']}; font-weight: 600; }}
QTabBar::tab:hover {{ color: {p['text']}; }}

/* no focus outline on anything (v.8.35.3): Qt hands the focus to the next button whenever a page changes, so an outline
   showed without anyone using the keyboard. outline: 0 also stops the one Qt itself would draw. */
QPushButton, QToolButton, QCheckBox, QRadioButton, QSlider, QTabBar, QTabBar::tab {{ outline: 0; }}
/* a split main button (widgets.SplitButton: Download + its menu): one key, a thin light line between the halves */
QPushButton[split="main"] {{ border-top-right-radius: 0px; border-bottom-right-radius: 0px; }}
QPushButton[split="arrow"] {{ border-top-left-radius: 0px; border-bottom-left-radius: 0px; padding: 4px 6px;
    border-left: 1px solid {p['line_strong']}; }}
QPushButton[split="arrow"]:disabled {{ border: 1px solid {p['key_disabled']}; border-left: 1px solid {p['border']}; }}

/* the display strips (vacuum-fluorescent display): the status bar and the Player's sidebar panel. Dark glass,
   phosphor words in the dot-matrix font; the only dark parts of the app. */
QFrame#BottomBar {{ background: {p['vfd_glass']}; border-top: 1px solid {p['vfd_edge']}; }}
QFrame#BottomBar QLabel {{ font-family: {display}; font-weight: {look.display_weight}; font-size: 12pt;
    color: {p['vfd_text']}; }}
QFrame#BottomBar QPushButton, QFrame#BottomBar QPushButton:hover, QFrame#BottomBar QPushButton:pressed {{ font-family: {display}; font-weight: {look.display_weight}; font-size: 12pt;
    color: {p['vfd_text']};
    background: transparent; border: 1px solid transparent; border-radius: {small}px; padding: 0px 8px; min-height: 22px; }}
QFrame#BottomBar QPushButton:hover {{ background: {p['vfd_hover']}; }}
QFrame#BottomBar QProgressBar[role="thin"] {{ background: {p['vfd_track']}; }}
QFrame#BottomBar QProgressBar[role="thin"]::chunk {{ background: {p['vfd_text']}; }}
QFrame#StatusDot {{ background: {p['vfd_text']}; border-radius: 1px; }}
QFrame#NowPlayingDock {{ background: {p['vfd_glass']}; border: none; border-radius: {panel}px; }}
QFrame#NowPlayingDock QLabel {{ color: {p['vfd_text']}; }}
QFrame#NowPlayingDock QLabel[role="dim"] {{ color: {p['vfd_dim']}; font-size: 9pt; }}
QFrame#NowPlayingDock QLabel[role="time"] {{ font-family: {display}; font-weight: {look.display_weight}; font-size: 14pt; }}
QFrame#NowPlayingDock QPushButton {{ padding: 0; min-height: 28px; background: transparent; border: 1px solid transparent;
    border-radius: {r}px; color: {p['vfd_text']}; }}
QFrame#NowPlayingDock QPushButton:hover {{ background: {p['vfd_hover']}; }}
QFrame#NowPlayingDock QPushButton#OpenPlayingSong {{ min-height: 44px; text-align: left; }}
QSlider#DockSeek::groove:horizontal {{ background: {p['vfd_track']}; height: 2px; border-radius: 0px; }}
QSlider#DockSeek::sub-page:horizontal {{ background: {p['vfd_text']}; height: 2px; border-radius: 0px; }}
QSlider#DockSeek::handle:horizontal {{ background: transparent; border: none; width: 8px; margin: -4px 0; }}
QSlider#DockSeek::groove:horizontal:hover, QSlider#DockSeek::sub-page:horizontal:hover {{ height: 4px; }}
QSlider#DockSeek::handle:horizontal:hover {{ background: {p['vfd_text']};
    border-radius: {small}px; }}

/* pop-ups, menus, splitters */
QFrame#MessagePopup {{ background: {p['panel']}; border: 1px solid {p['line_strong']}; border-radius: {panel}px; }}
QFrame#Drawer {{ background: {p['panel']}; border-top: 1px solid {p['border']}; }}
QPlainTextEdit#Log {{ font-family: {mono}; font-size: 9pt; background: {p['field']}; }}
/* menus: rounded like the drop-down lists, see-through corners (core.style.round_menu), the item under the mouse
   (or chosen with the keys) lit with the hover shade */
QMenu {{ background: {p['panel']}; border: 1px solid {p['line_strong']}; border-radius: {panel}px; padding: 4px; }}
QMenu::item {{ padding: 5px 18px; border: none; border-radius: {small}px; color: {p['text']}; background: transparent; }}
QMenu::item:selected {{ background: {p['menu_hover']}; color: {p['text']}; }}
QMenu::item:disabled {{ color: {p['faint']}; background: transparent; }}
QMenu QLabel[role="menuhead"] {{ color: {p['muted']}; font-size: 8pt; padding: 4px 18px 4px 18px; }}
QMenu::separator {{ height: 1px; background: {p['line']}; margin: 4px 8px; }}
QSplitter::handle {{ background: transparent; }}
QSplitter::handle:vertical:hover {{ background: {p['border']}; }}   /* Activity's height can be dragged */
QMessageBox QLabel {{ min-width: 320px; }}

/* the app's own screens (v.8.5.0; app/parts.py, app/activity.py, app/setup, app/window.py ToolError): a settings or
   setup row with a problem gets the error block's tint; the error block itself; the details of a tool that failed to
   load; the display strip's problem words, Activity's "open" key (the tile's lit display key) and percentage */
QFrame#SettingRow[problem="true"], QFrame#SetupRow[problem="true"] {{ background: {p['danger_tint']}; }}
QFrame#SetupGroup {{ background: {p['panel']}; border: 1px solid {p['border']}; border-radius: {panel}px; }}
QFrame#SetupRow {{ background: transparent; border: none; }}
QFrame#SetupRow[place="mid"], QFrame#SetupRow[place="last"] {{ border-top: 1px solid {p['line']}; }}
QFrame#SetupRow[place="first"] {{ border-top-left-radius: {inner}px; border-top-right-radius: {inner}px; }}
QFrame#SetupRow[place="last"] {{ border-bottom-left-radius: {inner}px; border-bottom-right-radius: {inner}px; }}
QFrame#Problem {{ background: {p['danger_tint']}; border: 1px solid {p['danger']}; border-radius: {panel}px; }}
QLabel[role="problem"] {{ font-weight: {skins.weight(500)}; }}
QPlainTextEdit#Details {{ font-family: {mono}; font-size: 9pt; background: {p['field']}; }}
QFrame#BottomBar QLabel[role="error"] {{ color: {p['vfd_alert']}; }}
QFrame#BottomBar QLabel[role="percent"] {{ color: {p['vfd_dim']}; }}
QFrame#BottomBar QPushButton[open="true"] {{ border-color: {p['vfd_dim']}; }}
/* a question's sign keeps its own size, and its words wrap where Qt decides (a min-width on them stops the wrapping:
   long messages were cut off once the sign was a Lucide icon instead of a 320 px wide system one) */
QMessageBox QLabel#qt_msgboxex_icon_label, QMessageBox QLabel#qt_msgbox_label {{ min-width: 0px; }}
""" + (finish(p, r, inner, dark) if look.finish else '') + (look.sheet(p, dark) if look.sheet else '')


def scale_points(qss: str, factor: float = FONT_SCALE) -> str:
    """Multiply every 'NNpt' size in a style sheet by the computer's factor and the skin's, and bring it to the skin's
    grid when it has one (``Skin.text_step``)."""
    step = skin().text_step * factor
    factor *= skin().text_scale
    if factor == 1 and not step:
        return qss

    def scaled(match) -> str:
        size = float(match.group(1)) * factor
        return f'{max(1, round(size / step)) * step if step else size:.1f}pt'
    return re.sub(r'(\d+(?:\.\d+)?)pt', scaled, qss)


def current_qss() -> str:
    return scale_points(build_qss(PALETTE))


# ---------- switching ----------

class _Signals(QObject):
    changed = Signal(str)       # the palette now in use: 'light' or 'dark'


signals = _Signals()


def resolve(mode: str) -> str:
    """'light' or 'dark' for a saved choice; 'system' asks the operating system (via Qt's colour scheme)."""
    if mode in PALETTES:
        return mode
    return 'dark' if _system_scheme() == Qt.ColorScheme.Dark else 'light'


def _system_scheme():
    """The computer's colour scheme as Qt reports it (Unknown where Qt cannot tell: then the light look)."""
    app = QGuiApplication.instance()
    return app.styleHints().colorScheme() if app is not None else Qt.ColorScheme.Unknown


def current() -> str:
    return _state['mode']


def is_dark() -> bool:
    return _state['mode'] == 'dark'


def apply(mode: str = 'system', *, skin: str | None = None, restyle: bool = True) -> str:
    """Use the palette for ``mode`` ('system', 'light' or 'dark') of ``skin`` (None: the one in use): refill PALETTE in
    place, rebuild and set the app's style sheet, recolour the app icon and tell every widget that has a ``retheme()`` method (icons and local style
    sheets that were made from the old colours). Returns the palette now in use."""
    guard = QGuiApplication.instance()
    if guard is not None and hasattr(guard.styleHints(), 'setColorScheme'):
        # Qt 6.8+: an explicit choice also tells the platform (title bar, native dialogs); 'system' lets go again
        if mode in PALETTES:
            _forced[0] = True
            guard.styleHints().setColorScheme(Qt.ColorScheme.Dark if mode == 'dark' else Qt.ColorScheme.Light)
        elif _forced[0]:
            _forced[0] = False
            guard.styleHints().setColorScheme(Qt.ColorScheme.Unknown)
    name = resolve(mode)
    before = dict(PALETTE)
    if skin is not None:
        _state['skin'] = skins.get(skin).key
    look = skins.get(_state['skin'])
    fonts.load_files(look.font_files)
    PALETTE.clear()
    PALETTE.update(look.palette(name))
    _state['mode'] = name
    if restyle:
        app = QApplication.instance()
        if app is not None:
            _restyle(app, before)
        signals.changed.emit(name)
    return name


def _restyle(app, before: dict) -> None:
    """Put the new palette on screen: font, Qt palette, style sheet, list items' colours, every ``retheme()``.

    Fast on purpose (v.8.6.1; a switch took 2.2 s on Windows before). Changing the sheet of a running app makes Qt
    restyle every widget once for each level of windows and boxes above it (about ten times each here). Taking the sheet
    off first and then setting the new one avoids that (``_Aside`` keeps those two steps short); the end result is the
    same as a fresh start (tests/test_dark_mode.py checks). The visible windows stop drawing meanwhile, so they repaint
    once at the end instead of showing the in-between plain look.

    The body font is set before and after the sheet, and in between by core.style (``hold_font``): a sheet change gives
    menus, lists and tooltips the platform's own fonts again, which the old ``*`` font rule used to hide."""
    _state.setdefault('qt_font', app.font())     # Qt's own font, for plain()
    _state['font'] = True        # from now on the app's style keeps the body font (hold_font)
    windows = [window for window in app.topLevelWidgets() if window.isVisible() and window.updatesEnabled()]
    for window in windows:
        window.setUpdatesEnabled(False)
    try:
        app.setFont(app_font())
        if (icon := window_icon()) is not None:
            app.setWindowIcon(icon)
        app.setPalette(native_palette())      # before the sheet, so each widget's colours are worked out only once
        later = latestyle.later(_restyle_page)
        waits = latestyle.waiting(app)
        aside = _Aside(app, waits)
        try:
            if app.styleSheet():
                app.setStyleSheet('')
            aside.back(own_sheets=False)
            app.setStyleSheet(current_qss())
        finally:
            aside.back()
        app.setFont(app_font())     # for widgets made from now on, also where core.style is not in use (tests)
        now = [widget for widget in app.allWidgets() if widget not in aside.waits]
        _remap_items(now, before, PALETTE)
        _retheme(now)
        aside.restyle_own_sheets()
        _lay_out(app)
        later.put_off(waits, before)
    finally:
        for window in windows:
            window.setUpdatesEnabled(True)      # and repaint, once


def _retheme(widgets) -> None:
    for widget in widgets:
        retheme = getattr(widget, 'retheme', None)
        if callable(retheme):
            try:
                retheme()
            except Exception:       # one widget must not stop the others from restyling
                pass
        widget.update()


def _restyle_page(page, worn: dict) -> None:
    """A page that was left out of a switch gets the look in use. ``worn``: the palette it still has."""
    every = [page, *page.findChildren(QWidget)]
    own = [widget for widget in every if widget.styleSheet()]
    inside = {part for widget in own for part in (widget, *widget.findChildren(QWidget))}
    style = QApplication.style()
    for widget in every:
        if widget not in inside:
            style.unpolish(widget)
    for widget in every:
        if widget not in inside:
            style.polish(widget)
    for widget in every:                        # told only once all wear it: a list measures its columns by the letters of its header
        if widget not in inside:
            QApplication.sendEvent(widget, QEvent(QEvent.Type.StyleChange))
            widget.updateGeometry()
    sheets = [(widget, widget.styleSheet()) for widget in own]
    _remap_items(every, worn, PALETTE)
    _retheme(every)
    for widget, before in sheets:
        if widget.styleSheet() == before:       # (else ``retheme`` has just given it a new one)
            widget.setStyleSheet(before)


class _Aside:
    """While the app's sheet is changed (v.8.13.4), two kinds of work that Qt would do for nothing are left out:

    - between the old sheet and the new one no widget is told of a new style (Qt tells those without WA_SetStyle): each
      would work out its size and place in the plain look. Qt still takes the old look off every widget;
    - a widget with a sheet of its own (the Player's page) and all inside it are passed over by both changes (Qt restyles
      those with WA_WState_Polished): Qt would restyle them again for each level of boxes, more than half of a switch.
      Setting their own sheet again once the new app sheet is on restyles them, once."""

    def __init__(self, app, waits=()):
        """``waits``: pages that are left out too; who asked for it restyles them later (``latestyle``)."""
        every = app.allWidgets()
        self.waits = {part for page in waits for part in (page, *page.findChildren(QWidget))}
        polished, own_style = Qt.WidgetAttribute.WA_WState_Polished, Qt.WidgetAttribute.WA_SetStyle
        self.own_sheets = [(widget, widget.styleSheet()) for widget in every if widget.styleSheet() and widget not in self.waits]
        self.inside = {part for widget, _ in self.own_sheets for part in (widget, *widget.findChildren(QWidget))} | self.waits
        self.marks = [(widget, own_style, False) for widget in every if not widget.testAttribute(own_style)]
        self.marks += [(widget, polished, True) for widget in self.inside if widget.testAttribute(polished)]
        for widget, mark, usual in self.marks:
            widget.setAttribute(mark, not usual)

    def back(self, own_sheets: bool = True) -> None:
        """Put the marks back; ``own_sheets=False``: not yet those of the widgets with their own sheet."""
        for widget, mark, usual in self.marks:
            if own_sheets or widget not in self.inside:
                try:
                    widget.setAttribute(mark, usual)
                except RuntimeError:        # deleted meanwhile
                    pass

    def restyle_own_sheets(self) -> None:
        """Restyle the widgets with their own sheet, except where ``retheme()`` has just given them a new one."""
        for widget, before in self.own_sheets:
            try:
                if widget.styleSheet() == before:
                    widget.setStyleSheet(before)
            except RuntimeError:        # deleted meanwhile
                pass


def _lay_out(app) -> None:
    """Lay the visible widgets out in their new fonts and margins, the innermost first (v.8.13.4). Left to itself Qt
    starts anywhere and lays a page out again each time a part of it changes its size: 120 ms on the Settings page."""
    def depth(widget) -> int:
        steps = 0
        while (widget := widget.parentWidget()) is not None:
            steps += 1
        return steps
    for widget in sorted((w for w in app.allWidgets() if w.isVisible() and w.layout() is not None), key=depth, reverse=True):
        try:
            widget.layout().activate()
        except RuntimeError:        # deleted meanwhile
            pass


def plain() -> None:
    """Take the app's look off again: no style sheet, Qt's own palette and font, the computer's colour scheme. For tests
    that put the look on and must leave the plain state the other tests run in: since v.8.6.1 ``apply`` also sets the
    application's font, which outlasts the style sheet (a later test measuring sizes would get the app's font without
    its sheet, a mix the app never shows)."""
    app = QApplication.instance()
    if app is None:
        return
    _state['font'] = False
    if 'qt_font' in _state:
        app.setFont(_state['qt_font'])
    app.setStyleSheet('')       # (Qt hands the platform's own fonts back to menus, labels... as it sets its style)
    app.setPalette(QPalette())
    _forced[0] = False
    QGuiApplication.styleHints().setColorScheme(Qt.ColorScheme.Unknown)


ITEM_ROLES = ('list_text', 'list_dim', 'faint', 'playing', 'danger', 'warning', 'changed', 'changed_selected',
              'selection')


def _remap_items(widgets, old: dict, new: dict) -> None:
    """Rows and cells of the item lists that were given a palette colour (a warning's amber, a failed row's red) take
    the same role's colour in the new palette. A colour that is not in the old palette is left alone."""
    if not old or old == new:
        return
    role_of = {}        # the roles list items really use go first: a skin may give another role the same colour
    for role, colour in [(role, old[role]) for role in ITEM_ROLES if role in old] + list(old.items()):
        role_of.setdefault(colour.lower(), role)

    def swap(brush):
        if brush.style() == Qt.BrushStyle.NoBrush:
            return None
        role = role_of.get(brush.color().name().lower())
        return QBrush(QColor(new[role])) if role in new and role else None

    from PySide6.QtWidgets import QListWidget, QTableWidget, QTreeWidget
    for view in widgets:
        try:
            if isinstance(view, QTreeWidget):
                stack = [view.topLevelItem(i) for i in range(view.topLevelItemCount())]
                while stack:
                    item = stack.pop()
                    stack.extend(item.child(i) for i in range(item.childCount()))
                    for column in range(view.columnCount()):
                        for get, put in ((item.foreground, item.setForeground), (item.background, item.setBackground)):
                            brush = swap(get(column))
                            if brush is not None:
                                put(column, brush)
            elif isinstance(view, QTableWidget):
                for row in range(view.rowCount()):
                    for column in range(view.columnCount()):
                        item = view.item(row, column)
                        if item is not None:
                            for get, put in ((item.foreground, item.setForeground), (item.background, item.setBackground)):
                                brush = swap(get())
                                if brush is not None:
                                    put(brush)
            elif isinstance(view, QListWidget):
                for row in range(view.count()):
                    item = view.item(row)
                    for get, put in ((item.foreground, item.setForeground), (item.background, item.setBackground)):
                        brush = swap(get())
                        if brush is not None:
                            put(brush)
        except RuntimeError:        # a widget that is being deleted
            continue


def bind(widget, build) -> None:
    """Run ``build()`` now and again whenever the theme changes. For anything made from palette colours that the style
    sheet cannot reach: icons, pixmaps, a widget's own style sheet. ``build`` must only read PALETTE when it runs."""
    previous = getattr(widget, 'retheme', None)

    def run():
        if callable(previous):
            previous()
        build()
    widget.retheme = run
    build()


def icon_colour(key: str, otherwise: str) -> str:
    """The colour of the icon ``key``: its own in a skin with coloured icons, else ``otherwise``."""
    return skin().icon_colours(_state['mode']).get(key, otherwise)


def native_palette() -> QPalette:
    """Qt's own palette in the app's colours, for the parts a style sheet does not reach (native dialogs' text,
    scroll corners, menus of the platform style)."""
    p = PALETTE
    palette = QPalette()
    for role, key in ((QPalette.ColorRole.Window, 'background'), (QPalette.ColorRole.WindowText, 'text'),
                      (QPalette.ColorRole.Base, 'field'), (QPalette.ColorRole.AlternateBase, 'panel'),
                      (QPalette.ColorRole.Text, 'text'), (QPalette.ColorRole.Button, 'panel'),
                      (QPalette.ColorRole.ButtonText, 'text'), (QPalette.ColorRole.ToolTipBase, 'text'),
                      (QPalette.ColorRole.ToolTipText, 'on_primary'), (QPalette.ColorRole.Highlight, 'selection'),
                      (QPalette.ColorRole.HighlightedText, 'text'), (QPalette.ColorRole.PlaceholderText, 'faint'),
                      (QPalette.ColorRole.Link, 'teal')):
        palette.setColor(role, QColor(p[key]))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(p['faint']))
    return palette


def follow_system(get_mode) -> None:
    """Connect Qt's colour-scheme change signal: while ``get_mode()`` is 'system', re-apply when the OS switches."""
    app = QGuiApplication.instance()
    if app is None:
        return
    app.styleHints().colorSchemeChanged.connect(lambda *_: rescheme(get_mode))


def rescheme(get_mode) -> None:
    """The computer's colour scheme changed: restyle, but only while the choice is 'system'."""
    if get_mode() == 'system':
        apply('system')


# ---------- icons ----------

# The app icon (v.8.11.1, owner's choice): a white waveform and a grey dot on black; while the app runs, in the skin's
# own colours (Skin.logo, v.8.12.0). Drawn on a 128-unit grid.
# Up to SMALL_ICON px the dot goes and three thicker bars stay, so it still reads in a taskbar or a tab.
SMALL_ICON = 24
BIG_ICON = 64           # from this size up, slightly thinner bars and a smaller dot
_BARS = ((32, 76, 52), (50, 92, 36), (68, 80, 48), (86, 70, 58))     # x, bottom y, top y
_BARS_SMALL = ((34, 80, 48), (60, 96, 32), (86, 78, 50))


MAC_ICON_MARGIN = 0.1   # macOS draws icons about 80 % of the canvas, with empty space round them; without it the logo looks too big


def _draw_icon(size: int, margin: float = 0.0, colours: tuple[str, str, str] = LOGO) -> QImage:
    """App icon: square, waveform and dot in ``colours`` (three thicker bars, no dot, at 24 px and below).
    `margin` leaves that share of the canvas empty on every side (the Mac Dock and .icns need it)."""
    ground, bars, dot = colours
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(size * margin, size * margin)
    p.scale(size * (1 - 2 * margin) / 128.0, size * (1 - 2 * margin) / 128.0)
    small = size <= SMALL_ICON
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(ground)))
    p.drawRoundedRect(QRectF(0, 0, 128, 128), 28, 28)
    pen = QPen(QColor(bars), 16 if small else 11 if size >= BIG_ICON else 13)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    for x, bottom, top in (_BARS_SMALL if small else _BARS):
        p.drawLine(QPointF(x, bottom), QPointF(x, top))
    if not small:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(dot)))
        radius = 10 if size >= BIG_ICON else 11
        p.drawEllipse(QPointF(97, 40), radius, radius)
    p.end()
    return image


def app_icon() -> QIcon:
    """The logo in the colours of the skin in use. What shows it asks again when the skin changes (``bind``)."""
    return _icon(skin().logo)


def window_icon() -> QIcon | None:
    """The icon of the windows, in the task bar too. On a Mac it would take the Dock icon's place with a flat picture, so there the
    packaged app sets none (None) and keeps macOS's own layered one (v.8.32.0); the copy run from the project folder shows its
    picture, else the Dock would show Python's."""
    if not system.IS_MAC:
        return app_icon()
    return None if getattr(sys, 'frozen', False) else _mac_icon()


@cache
def _mac_icon() -> QIcon:
    return QIcon(str(Path(__file__).resolve().parent.parent / 'assets' / 'mac-icon' / 'AppIcon.icns'))


@cache
def _icon(colours: tuple[str, str, str]) -> QIcon:
    """Drawn once for each skin, then reused (it is asked for several times while the window starts)."""
    icon = QIcon()
    margin = MAC_ICON_MARGIN if system.IS_MAC else 0.0
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(QPixmap.fromImage(_draw_icon(size, margin, colours)))
    return icon


ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def save_ico(path) -> bool:
    """Write the .ico used by the desktop shortcut: every size Windows asks for, each stored as PNG."""
    import struct
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    images = []
    for size in ICO_SIZES:
        image = _draw_icon(size).convertToFormat(QImage.Format.Format_ARGB32)
        if size >= 256:          # big size as PNG (small and sharp)
            data = QByteArray()
            buffer = QBuffer(data)
            buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            if not image.save(buffer, 'PNG'):
                return False
            images.append((size, bytes(data)))
            continue
        # small sizes as classic bitmaps, which every part of Windows can read
        rows = [bytes(image.constScanLine(y))[:size * 4] for y in range(size - 1, -1, -1)]
        mask_row = b'\x00' * (((size + 31) // 32) * 4)
        dib = struct.pack('<IiiHHIIiiII', 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
        images.append((size, dib + b''.join(rows) + mask_row * size))
    header = struct.pack('<HHH', 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b'', b''
    for size, png in images:
        entries += struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0, 1, 32, len(png), offset)
        blobs += png
        offset += len(png)
    try:
        with open(path, 'wb') as file:
            file.write(header + entries + blobs)
    except OSError:
        return False
    return True
