"""Tracker 87. After the Amiga's desktop, where the first music trackers ran: raised square keys, a drag bar along the
top and blocky screen letters. Light is the grey desktop of version 2, dark the blue, white and orange one of version
1.3. Font: Workbench (OFL), drawn on a 12 pt grid (``text_step``); its one weight is shipped under four names so Qt never
smears a false bold. The drag bars are our own drawing (design/make_textures.py)."""
from pathlib import Path

from .base import Skin

TEXTURES = (Path(__file__).resolve().parents[2] / 'assets' / 'skins').as_posix()

LIGHT = {
    'background': '#aaaaaa', 'surface': '#aaaaaa', 'panel': '#b8b8b8', 'raised': '#b8b8b8', 'field': '#c8c8c8',
    'line': '#a4a4a4', 'border': '#7e7e7e', 'line_strong': '#585858', 'control_border': '#555555',
    'text': '#000000', 'muted': '#2c2c2c', 'secondary': '#2c2c2c', 'faint': '#3e3e3e',
    'primary': '#6688bb', 'primary_hover': '#7b99c5', 'primary_pressed': '#91a9ce', 'accent': '#405676',
    'on_primary': '#000000', 'key_disabled': '#929292',
    'hover': '#9c9c9c', 'pressed': '#909090', 'panel_hover': '#dfdfdf', 'menu_hover': '#a2a2a2', 'nav_active': '#6688bb',
    'selection': '#8fb0e0', 'changed': '#e8cf9a', 'changed_selected': '#bcc0bd', 'bar_fill': '#8fb0e0',
    'teal': '#0b2f66', 'ok': '#0b2f66', 'danger': '#771915', 'danger_tint': '#bea5a1', 'warning': '#593700',
    'caption_close': '#b3261e',
    'vfd_glass': '#6688bb', 'vfd_edge': '#6688bb', 'vfd_hover': '#5875a1', 'vfd_text': '#000000', 'vfd_dim': '#0a1a33',
    'vfd_track': '#4b658a', 'vfd_alert': '#3c0f0a',
    'key_ink': '#000000', 'nav_ink': '#000000', 'nav_arrow': '#000000', 'stripe': '#b0b0b0', 'key_face': '#aaaaaa',
    'fader': '#405676',
}
DARK = {
    'background': '#0055aa', 'surface': '#00468c', 'panel': '#004c99', 'raised': '#004c99', 'field': '#003a75',
    'line': '#1c60a4', 'border': '#4281c0', 'line_strong': '#7aa7d3', 'control_border': '#86aed6',
    'text': '#ffffff', 'muted': '#f6f6f6', 'secondary': '#f6f6f6', 'faint': '#b8d0e6',
    'primary': '#ff8800', 'primary_hover': '#ff9924', 'primary_pressed': '#ffa947', 'accent': '#ff8e0d',
    'on_primary': '#000022', 'key_disabled': '#246db6',
    'hover': '#1463b1', 'pressed': '#266eb7', 'panel_hover': '#145aa1', 'menu_hover': '#1f61a5', 'nav_active': '#ff8800',
    'selection': '#ad5600', 'changed': '#5b4a00', 'changed_selected': '#875200', 'bar_fill': '#a85200',
    'teal': '#fff6ed', 'ok': '#fff6ed', 'danger': '#fff0ec', 'danger_tint': '#3f497a', 'warning': '#f6f6e7',
    'caption_close': '#b3261e',
    'vfd_glass': '#ffffff', 'vfd_edge': '#ffffff', 'vfd_hover': '#dde3ec', 'vfd_text': '#0a3a78', 'vfd_dim': '#1b5aa5',
    'vfd_track': '#bfccdc', 'vfd_alert': '#a82a14',
    'key_ink': '#ffffff', 'nav_ink': '#000022', 'nav_arrow': '#000022', 'nav_ground': '#ffffff', 'nav_text': '#0a3a78',
    'nav_quiet': '#0a3a78', 'nav_hover': '#cfe0f5', 'stripe': '#0050a0', 'key_face': '#0055aa', 'fader': '#ff8e0d',
}


def decorate(painter, box, p: dict, mode: str):
    """The drag bar in the picker's picture."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor
    unit = box.width() / 118
    bars = ((0, 1.4), (2.6, 1.4), (5.2, 1.4)) if mode == 'dark' else ((0, 6.6),)
    for top, height in bars:
        painter.fillRect(QRectF(box.left(), box.top() + top * unit, box.width(), height * unit), QColor(p['vfd_glass']))


def sheet(p: dict, dark: bool) -> str:
    light, shade = '#ffffff', '#000022' if dark else '#000000'
    knob = '#ffffff' if dark else '#aaaaaa'

    def raised(ground: str, top: str = light, bottom: str = shade) -> str:
        return f'background: {ground}; border: 1px solid; border-color: {top} {bottom} {bottom} {top};'

    def sunk(ground: str) -> str:
        return raised(ground, shade, light)

    return f"""
QWidget#TitleBar {{ background-image: url("{TEXTURES}/drag-{'dark' if dark else 'light'}.png"); background-repeat: repeat-x;
    background-position: top left; }}
QWidget#TitleBar QPushButton {{ background: {p['background']}; }}
QWidget#TitleBar QLabel {{ background: {p['background']}; }}
QWidget#TitleBar QPushButton[role="caption"]:hover {{ background: {p['hover']}; }}
QWidget#TitleBar QPushButton[role="caption_close"]:hover {{ background: {p['caption_close']}; }}
{'QFrame#Sidebar { border-right: none; }' if dark else ''}
QPushButton {{ {raised(p['key_face'])} }}
QPushButton:hover {{ {raised(p['panel_hover'])} }}
QPushButton:pressed, QPushButton:checked {{ {sunk(p['primary'])} color: {p['on_primary']}; }}
QPushButton[role="ghost"], QPushButton[role="icon"], QPushButton[nav="true"], QPushButton[role="caption"],
QPushButton[role="caption_close"], QPushButton[nav="true"]:checked {{ background: transparent;
    border: 1px solid transparent; }}
QPushButton[role="ghost"]:hover, QPushButton[role="icon"]:hover {{ {raised(p['hover'])} }}
QPushButton[role="primary"], QPushButton[role="primary"]:hover {{ {raised(p['primary'])} }}
QPushButton[role="segment"]:checked {{ {sunk(p['primary'])} color: {p['on_primary']}; }}
QPushButton:disabled {{ {raised(p['background'], p['border'], p['border'])} color: {p['faint']}; }}
QFrame#NavMarker {{ {'border: none;' if dark else sunk(p['nav_active'])} }}
QPushButton[nav="true"]:checked, QPushButton[nav="true"]:checked:hover {{ color: {p['nav_ink']}; }}
QPushButton[nav="true"]:focus {{ border: 2px solid {p['nav_text']}; }}
QToolButton[navmenu="true"]:focus {{ border-color: {p['nav_text']}; }}
QToolButton[navmenu="true"]:hover {{ background: {p['nav_hover']}; }}
QLabel[role="version"] {{ color: {p['nav_text']}; }}
QLabel[role="version"][open="true"] {{ color: {p['nav_ink']}; }}
QLabel[role="title"], QLabel#SongTitle {{ font-size: 20pt; }}
QTableView, QTreeView, QListView, QLineEdit, QComboBox {{ border: 1px solid; border-color: {shade} {light} {light} {shade}; }}
QHeaderView::section {{ {raised(p['surface'])} }}
QSlider::groove:horizontal {{ {sunk(p['field'])} height: 8px; border-radius: 0; }}
QSlider::sub-page:horizontal {{ background: {p['primary']}; border: 1px solid {shade}; height: 8px; border-radius: 0; }}
QSlider::handle:horizontal {{ {raised(knob)} width: 14px; margin: -4px 0; border-radius: 0; }}
QScrollBar::handle {{ {raised('#ffffff' if dark else p['primary'])} border-radius: 0; }}
"""


FONT = 'Workbench'
SKIN = Skin(key='tracker', light=LIGHT, dark=DARK, ui=FONT, display=FONT, mono=FONT,
            font_files=tuple(f'Workbench-{weight}.ttf' for weight in (400, 500, 600, 700)), display_weight=400,
            text_scale=1.2, text_step=12, radius=0, radius_panel=0, radius_small=0, radius_switch=0, stroke=2.2,
            own_keys=True, row_trim=4, sidebar_grows=True, decorate=decorate, sheet=sheet, logo=('#0055aa', '#ffffff', '#ff8800'))
