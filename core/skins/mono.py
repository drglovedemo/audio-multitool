"""Monochrome. After cobalt.tools: black and white with no accent colour, the open page and the chosen option simply
inverted, soft square corners, typewriter letters for labels and keys (never for running text).
Fonts: IBM Plex Mono and Sans (OFL). Colour is left to meaning only: errors, warnings, unsaved."""
from ..fonts import css
from .base import Skin

LIGHT = {
    'background': '#ffffff', 'surface': '#f3f3f3', 'panel': '#f1f1f1', 'raised': '#f1f1f1', 'field': '#ffffff',
    'line': '#e2e2e2', 'border': '#dcdcdc', 'line_strong': '#9a9a9a', 'control_border': '#7a7a7a',
    'text': '#000000', 'muted': '#4a4a4a', 'secondary': '#4a4a4a', 'faint': '#636363',
    'primary': '#000000', 'primary_hover': '#333333', 'primary_pressed': '#555555', 'accent': '#333333',
    'on_primary': '#ffffff', 'key_disabled': '#dedede',
    'hover': '#e4e4e4', 'pressed': '#d2d2d2', 'panel_hover': '#d8d8d8', 'menu_hover': '#e0e0e0', 'nav_active': '#000000',
    'selection': '#cccccc', 'changed': '#ffe9a8', 'changed_selected': '#f0dc9c', 'bar_fill': '#c4c4c4',
    'teal': '#0a0a0a', 'ok': '#0a0a0a', 'danger': '#a01010', 'danger_tint': '#fde4e4', 'warning': '#755000',
    'caption_close': '#c01818',
    'vfd_glass': '#000000', 'vfd_edge': '#000000', 'vfd_hover': '#262626', 'vfd_text': '#ffffff', 'vfd_dim': '#a3a3a3',
    'vfd_track': '#3d3d3d', 'vfd_alert': '#ff8f8f',
    'key_ink': '#000000', 'nav_ink': '#ffffff', 'nav_arrow': '#ffffff', 'list_ground': '#ffffff', 'key_face': '#e6e6e6', 'stripe': '#f1f1f1', 'fader': '#000000',
}
DARK = {
    'background': '#000000', 'surface': '#121212', 'panel': '#191919', 'raised': '#191919', 'field': '#0b0b0b',
    'line': '#262626', 'border': '#2b2b2b', 'line_strong': '#5e5e5e', 'control_border': '#757575',
    'text': '#e6e6e6', 'muted': '#b6b6b6', 'secondary': '#b6b6b6', 'faint': '#8c8c8c',
    'primary': '#e4e4e4', 'primary_hover': '#ffffff', 'primary_pressed': '#bdbdbd', 'accent': '#bdbdbd',
    'on_primary': '#000000', 'key_disabled': '#262626',
    'hover': '#262626', 'pressed': '#363636', 'panel_hover': '#383838', 'menu_hover': '#2c2c2c', 'nav_active': '#e4e4e4',
    'selection': '#3d3d3d', 'changed': '#453600', 'changed_selected': '#574505', 'bar_fill': '#4d4d4d',
    'teal': '#fafafa', 'ok': '#fafafa', 'danger': '#ff9696', 'danger_tint': '#3a1212', 'warning': '#e8c04a',
    'caption_close': '#c01818',
    'vfd_glass': '#121212', 'vfd_edge': '#2b2b2b', 'vfd_hover': '#262626', 'vfd_text': '#f2f2f2', 'vfd_dim': '#9a9a9a',
    'vfd_track': '#3d3d3d', 'vfd_alert': '#ff8f8f',
    'key_ink': '#e6e6e6', 'nav_ink': '#000000', 'nav_arrow': '#000000', 'list_ground': '#121212', 'key_face': '#272727', 'stripe': '#191919', 'fader': '#e4e4e4',
}


def sheet(p: dict, dark: bool) -> str:
    mono = f"font-family: {css('IBM Plex Mono')}; font-weight: 500;"
    return f"""
QPushButton, QPushButton[role="segment"], QHeaderView::section, QLabel[role="section"], QLabel[role="heading"],
QLabel[role="version"], QLabel[role="brand"], QGroupBox::title, QTabBar, QCheckBox {{ {mono} }}
QTabBar, QCheckBox {{ font-size: 9pt; }}
QFrame#BottomBar QPushButton {{ text-transform: none; }}
QPushButton, QLabel[role="title"], QLabel[role="section"], QLabel[role="heading"], QLabel[role="brand"],
QHeaderView::section {{ text-transform: lowercase; }}
QLabel#SongTitle {{ font-family: {css('IBM Plex Sans')}; font-weight: 600; text-transform: none; }}
QPushButton {{ border-color: {p['key_face']}; font-size: 9pt; }}
QPushButton[role="ghost"], QPushButton[role="icon"] {{ border-color: transparent; padding: 4px 8px; }}
QPushButton:hover {{ border-color: {p['panel_hover']}; }}
QPushButton[role="primary"], QPushButton[role="segment"]:checked {{ font-family: {css('IBM Plex Mono')}; font-weight: 600; }}
QPushButton[role="segment"] {{ border-color: {p['key_face']}; }}
QLabel[role="title"] {{ {mono} font-size: 16pt; }}
QPushButton[nav="true"] {{ {mono} font-size: 10pt; }}
QPushButton[nav="true"]:checked, QPushButton[nav="true"]:checked:hover {{ color: {p['nav_ink']}; font-weight: 500; }}
QPushButton[nav="true"]:checked:focus {{ border-color: {p['nav_ink']}; }}
QLabel[role="version"][open="true"] {{ color: {p['nav_ink']}; }}
QToolButton[navmenu="true"]:hover {{ background: rgba(128, 128, 128, 90); }}
QFrame#NavMarker {{ border: none; }}
QFrame#Sidebar {{ border-right: none; }}
QHeaderView, QHeaderView::section {{ background: {p['list_ground']}; }}
QTreeView[queue="true"]:focus {{ border-color: {p['line_strong']}; }}
QHeaderView::section {{ color: {p['muted']}; border-right: none; }}
QFrame#BottomBar QLabel, QFrame#BottomBar QPushButton {{ font-size: 10pt; }}
"""


SKIN = Skin(key='mono', light=LIGHT, dark=DARK, ui='IBM Plex Sans', display='IBM Plex Mono', mono='IBM Plex Mono',
            font_files=('IBMPlexSans-400.ttf', 'IBMPlexSans-500.ttf', 'IBMPlexSans-600.ttf', 'IBMPlexMono-500.ttf',
                        'IBMPlexMono-600.ttf'),
            display_weight=500, name_font='IBM Plex Mono', radius=9, radius_panel=9, radius_small=5, radius_switch=9, stroke=2.0, plain_queue=True,
            sheet=sheet)
