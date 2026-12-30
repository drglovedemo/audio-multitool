"""Jukebox. After the brushed-metal music libraries of 2003 (iTunes 4): a brushed steel window, white lists with pale
blue stripes, glossy blue for what is chosen, round glassy keys and an olive paper display with dark letters.
The dark look is the same window in graphite. Font: Noto Sans (OFL). The metal is our own drawing
(design/make_textures.py)."""
from pathlib import Path

from .base import Skin, weight

TEXTURES = (Path(__file__).resolve().parents[2] / 'assets' / 'skins').as_posix()

LIGHT = {
    'background': '#c9c9cb', 'surface': '#dde3ea', 'panel': '#ffffff', 'raised': '#ffffff', 'field': '#ffffff',
    'line': '#dfe3e8', 'border': '#94979c', 'line_strong': '#6c7076', 'control_border': '#5d6167',
    'text': '#101214', 'muted': '#3b3f45', 'secondary': '#3b3f45', 'faint': '#4c5056',
    'primary': '#2560b8', 'primary_hover': '#2f6fcd', 'primary_pressed': '#194a94', 'accent': '#2560b8',
    'on_primary': '#ffffff', 'key_disabled': '#b0b2b5',
    'hover': '#d3dbe6', 'pressed': '#b3bcc9', 'panel_hover': '#f3f7fc', 'menu_hover': '#cfe0f8', 'nav_active': '#2f6fcd',
    'selection': '#b4d2f8', 'changed': '#ffe7a3', 'changed_selected': '#dbdcc4', 'bar_fill': '#8fbdf2',
    'teal': '#114b9c', 'ok': '#114b9c', 'danger': '#9c1a10', 'danger_tint': '#fbe2df', 'warning': '#6b4200',
    'caption_close': '#c0392b',
    'vfd_glass': '#d9debf', 'vfd_edge': '#8b906f', 'vfd_hover': '#c8cea9', 'vfd_text': '#1d2015', 'vfd_dim': '#4d523b',
    'vfd_track': '#a9ae8c', 'vfd_alert': '#8f1708',
    'key_ink': '#101214', 'nav_ink': '#ffffff', 'nav_arrow': '#ffffff', 'stripe': '#edf3fe', 'key_face': '#ebecee', 'fader': '#2560b8',
}
DARK = {
    'background': '#36383b', 'surface': '#26282b', 'panel': '#1e2023', 'raised': '#1e2023', 'field': '#17181b',
    'line': '#2f3236', 'border': '#54585e', 'line_strong': '#7f848b', 'control_border': '#989da4',
    'text': '#eef0f2', 'muted': '#c2c6cb', 'secondary': '#c2c6cb', 'faint': '#a3a7ad',
    'primary': '#8dbdf8', 'primary_hover': '#abcffb', 'primary_pressed': '#6aa3e8', 'accent': '#8dbdf8',
    'on_primary': '#0b1c33', 'key_disabled': '#4b4e53',
    'hover': '#3d4249', 'pressed': '#4c525a', 'panel_hover': '#2a2d32', 'menu_hover': '#28456e', 'nav_active': '#8bb8ef',
    'selection': '#28497a', 'changed': '#54430f', 'changed_selected': '#4a4a3e', 'bar_fill': '#2d5e9e',
    'teal': '#93c2fa', 'ok': '#93c2fa', 'danger': '#ffa096', 'danger_tint': '#47201d', 'warning': '#f0c260',
    'caption_close': '#c0392b',
    'vfd_glass': '#262b1d', 'vfd_edge': '#5c6447', 'vfd_hover': '#363d29', 'vfd_text': '#d6deb0', 'vfd_dim': '#a3ab80',
    'vfd_track': '#4b533a', 'vfd_alert': '#ffa58a',
    'key_ink': '#eef0f2', 'nav_ink': '#0b1c33', 'nav_arrow': '#0b1c33', 'stripe': '#23262b', 'key_face': '#505459', 'fader': '#6aa3e8',
}


def glass(top: str, bottom: str) -> str:
    return f'background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {top}, stop:1 {bottom});'


def metal(mode: str) -> str:
    return f'{TEXTURES}/brushed-{mode}.png'


def decorate(painter, box, p: dict, mode: str):
    """The metal in the picker's picture."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QPixmap
    painter.drawTiledPixmap(box, QPixmap(metal(mode)), QPointF(0, 0))


def sheet(p: dict, dark: bool) -> str:
    key, key_hover, key_down = ((('#5e6268', '#43464b'), ('#6d7279', '#4e5257'), ('#3a3d41', '#4a4e53')) if dark else
                                (('#fdfdfd', '#d3d5d8'), ('#ffffff', '#e2e5e9'), ('#b9bcc1', '#d3d6da')))
    edge = '#1b1c1e' if dark else '#7b7f85'
    blue, blue_hover = ('#3a73cb', '#1c4f9f'), ('#2f6cc9', '#1a5ab8')          # white words on it: 4.5:1 and more
    # the main key: the same blue glass; in the dark, a light one with dark words
    main, main_hover, ink, rim = ((('#a9ccfa', '#6ba2e6'), ('#c2dbfc', '#85b5f0'), p['on_primary'], '#24466f') if dark else
                                  (blue, blue_hover, '#ffffff', '#163f80'))
    return f"""
QMainWindow, QDialog, QWidget#Page {{ background-image: url("{metal('dark' if dark else 'light')}"); }}
QStackedWidget#Pages, QStackedWidget#Pages QWidget#Page {{ background: transparent; background-image: none; }}
QFrame#Sidebar {{ background: {p['surface']}; border-right: 1px solid {edge}; }}
QPushButton[nav="true"] {{ font-weight: {weight(400)}; }}
QPushButton[nav="true"]:checked, QPushButton[nav="true"]:checked:hover {{ color: {ink}; font-weight: 600; }}
QPushButton[nav="true"]:checked:focus {{ border-color: {ink}; }}
QLabel[role="version"][open="true"] {{ color: {ink}; }}
QToolButton[navmenu="true"]:hover {{ background: rgba(128, 128, 128, 90); }}
QFrame#NavMarker {{ {glass(*main)} border: 1px solid {rim}; }}
QPushButton {{ {glass(*key)} border-color: {edge}; }}
QPushButton:hover {{ {glass(*key_hover)} border-color: {edge}; }}
QPushButton:pressed, QPushButton:checked {{ {glass(*key_down)} border-color: {edge}; }}
QPushButton:disabled {{ background: transparent; border-color: {p['border']}; }}
QPushButton[role="ghost"], QPushButton[role="icon"], QPushButton[nav="true"], QPushButton[role="caption"],
QPushButton[role="caption_close"] {{ background: transparent; border-color: transparent; }}
QPushButton[role="ghost"]:hover, QPushButton[role="icon"]:hover {{ {glass(*key_hover)} border-color: {edge}; }}
QPushButton[nav="true"]:hover, QPushButton[role="caption"]:hover {{ background: {p['hover']}; }}
QPushButton[role="caption_close"]:hover {{ background: {p['caption_close']}; }}
QPushButton[role="primary"] {{ {glass(*main)} color: {ink}; border-color: {rim}; }}
QPushButton[role="primary"]:hover {{ {glass(*main_hover)} border-color: {rim}; }}
QPushButton[role="primary"]:pressed {{ {glass(main[1], main[0])} }}
QPushButton[role="primary"]:disabled {{ background: {p['key_disabled']}; color: {p['faint']}; border-color: {p['border']}; }}
QPushButton[role="segment"] {{ {glass(*key)} border-color: {edge}; }}
QPushButton[role="segment"]:checked {{ {glass(*main)} color: {ink}; border-color: {rim}; }}
QHeaderView::section {{ {glass(*key)} border-right: 1px solid {p['border']}; border-bottom: 1px solid {edge};
    font-weight: {weight(500)}; }}
QFrame[role="divider"] {{ background: {p['border']}; }}
QSlider::groove:horizontal {{ background: {'#17181b' if dark else '#8e9196'}; height: 4px; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {'#6aa3e8' if dark else '#2f6fcd'}; border-radius: 2px; }}
QSlider::handle:horizontal {{ {glass('#e4e6e9', '#a3a7ad') if dark else glass(*key)} border: 1px solid {edge}; width: 14px; height: 14px; margin: -6px 0;
    border-radius: 8px; }}
QScrollBar:vertical {{ width: 14px; margin: 1px; }}
QScrollBar:horizontal {{ height: 14px; margin: 1px; }}
QScrollBar::handle {{ border-radius: 6px; border: 1px solid #2b5ea8; }}
QScrollBar::handle:vertical {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3f7ad0, stop:0.45 #a9ccf7,
    stop:1 #4a86dc); }}
QScrollBar::handle:horizontal {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #3f7ad0,
    stop:0.45 #a9ccf7, stop:1 #4a86dc); }}
QFrame#BottomBar {{ {glass('#2c3222', '#22271a') if dark else glass('#cdd3b0', '#e2e7ca')} }}
QFrame#BottomBar QLabel, QFrame#BottomBar QPushButton, QFrame#BottomBar QPushButton:hover,
QFrame#BottomBar QPushButton:pressed, QFrame#BottomBar QPushButton:focus {{ font-size: 9.5pt; }}
QFrame#NowPlayingDock {{ {glass('#2c3222', '#22271a') if dark else glass('#cdd3b0', '#e2e7ca')}
    border: 1px solid {p['vfd_edge']}; border-radius: 12px; }}
"""


SKIN = Skin(key='jukebox', light=LIGHT, dark=DARK, ui='Noto Sans', display='Noto Sans', mono='Noto Sans',
            font_files=('NotoSans-400.ttf', 'NotoSans-500.ttf', 'NotoSans-600.ttf'), display_weight=500,
            text_scale=0.95, radius=8, radius_panel=6, radius_small=3, radius_switch=9, row_trim=6, own_keys=True, decorate=decorate, sheet=sheet,
            logo=('#26282b', '#8dbdf8', '#d6deb0'))
