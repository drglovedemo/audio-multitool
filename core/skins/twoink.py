"""Two-ink print. After risograph posters: two inks, fluorescent pink and blue, on cream paper; heavy outlines, square
corners and printed dots that fade up the sidebar. The dark look is the same poster printed on blue paper.
Font: Bricolage Grotesque (OFL). Paper and dots are our own drawing (design/make_textures.py)."""
from pathlib import Path

from .base import Skin

TEXTURES = (Path(__file__).resolve().parents[2] / 'assets' / 'skins').as_posix()
INK = {'light': '#ff48b0', 'dark': '#a81d73'}       # the sidebar's dots

LIGHT = {
    'background': '#f4efe3', 'surface': '#eee7d6', 'panel': '#fbf8f0', 'raised': '#fbf8f0', 'field': '#fffdf8',
    'line': '#dfe0e4', 'border': '#6f82bb', 'line_strong': '#7f8db5', 'control_border': '#7481ab',
    'text': '#002284', 'muted': '#3f579d', 'secondary': '#3f579d', 'faint': '#546598',
    'primary': '#ff48b0', 'primary_hover': '#ff62bb', 'primary_pressed': '#ff7bc6', 'accent': '#e6419f',
    'on_primary': '#001a66', 'key_disabled': '#d2d2d6',
    'hover': '#e0dfdb', 'pressed': '#cfd0d5', 'panel_hover': '#ffd3ec', 'menu_hover': '#dddee3', 'nav_active': '#ff48b0',
    'selection': '#ffc9e7', 'changed': '#ffee7a', 'changed_selected': '#ffdcb0', 'bar_fill': '#8cc8ef',
    'teal': '#005a94', 'ok': '#005a94', 'danger': '#b3261e', 'danger_tint': '#f7dbd0', 'warning': '#7a4b00',
    'caption_close': '#b3261e',
    'vfd_glass': '#002284', 'vfd_edge': '#002284', 'vfd_hover': '#244095', 'vfd_text': '#fff6fb', 'vfd_dim': '#ff9bd4',
    'vfd_track': '#4259a3', 'vfd_alert': '#ff8f78',
    'key_ink': '#002284', 'nav_ink': '#001a66', 'nav_arrow': '#001a66', 'nav_ground': '#f4efe3', 'nav_text': '#001a66',
    'nav_quiet': '#001a66', 'stripe': '#fbf8f0', 'fader': '#e6419f',
}
DARK = {
    'background': '#0b1650', 'surface': '#101d62', 'panel': '#121f66', 'raised': '#121f66', 'field': '#081040',
    'line': '#2b3673', 'border': '#484e75', 'line_strong': '#7c7e95', 'control_border': '#808298',
    'text': '#f6efe0', 'muted': '#b9b7bb', 'secondary': '#b9b7bb', 'faint': '#9d9da9',
    'primary': '#ff5cb8', 'primary_hover': '#ff73c2', 'primary_pressed': '#ff8acc', 'accent': '#ff5cb8',
    'on_primary': '#0b1650', 'key_disabled': '#2c3464',
    'hover': '#1e275c', 'pressed': '#2e3766', 'panel_hover': '#23358a', 'menu_hover': '#2d3875', 'nav_active': '#ff5cb8',
    'selection': '#7a2470', 'changed': '#56510f', 'changed_selected': '#683a40', 'bar_fill': '#a12f7d',
    'teal': '#ff9bd4', 'ok': '#ff9bd4', 'danger': '#ff9f8b', 'danger_tint': '#4c2855', 'warning': '#e8b04a',
    'caption_close': '#b3261e',
    'vfd_glass': '#060c33', 'vfd_edge': '#060c33', 'vfd_hover': '#291e49', 'vfd_text': '#ff8fce', 'vfd_dim': '#d978b2',
    'vfd_track': '#472e5b', 'vfd_alert': '#ff8f78',
    'key_ink': '#f6efe0', 'nav_ink': '#0b1650', 'nav_spot': '#5a808080', 'nav_arrow': '#0b1650', 'nav_ground': '#0b1650', 'nav_text': '#f6efe0',
    'nav_quiet': '#f6efe0', 'stripe': '#121f66', 'fader': '#ff5cb8',
}


def decorate(painter, box, p: dict, mode: str):
    """The sidebar's dots and its heavy line in the picker's picture (``box`` is the page beside the sidebar)."""
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor
    unit = box.width() / 118
    left, foot = box.left() - 42 * unit, box.bottom() - 9 * unit
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(INK[mode]))
    painter.fillRect(QRectF(left, foot, 42 * unit, box.bottom() - foot), QColor(INK[mode]))
    for row in range(8):
        for column in range(12):
            middle = QPointF(left + (column * 4 + (row % 2) * 2) * unit, foot - row * 3 * unit)
            if middle.x() < box.left() - unit:
                painter.drawEllipse(middle, (1.9 - row * 0.2) * unit, (1.9 - row * 0.2) * unit)
    painter.fillRect(QRectF(box.left() - unit, box.top(), unit, box.height()), QColor(p['text']))


def sheet(p: dict, dark: bool) -> str:
    mode = 'dark' if dark else 'light'
    return f"""
QMainWindow, QDialog, QWidget#Page {{ background-image: url("{TEXTURES}/riso-{mode}.png"); }}
QStackedWidget#Pages, QStackedWidget#Pages QWidget#Page {{ background: transparent; background-image: none; }}
QFrame#Sidebar {{ background: transparent; border: none; border-right: 2px solid {p['text']};
    background-image: url("{TEXTURES}/halftone-{mode}.png"); background-repeat: no-repeat;
    background-position: bottom left; }}
QFrame#NavMarker {{ border: none; }}
QPushButton[nav="true"]:checked, QPushButton[nav="true"]:checked:hover {{ color: {p['nav_ink']}; }}
QPushButton[nav="true"]:focus, QToolButton[navmenu="true"]:focus {{ border-color: {p['text']}; }}
QPushButton[nav="true"]:checked:focus {{ border-color: {p['nav_ink']}; }}
QLabel[role="version"] {{ color: {p['nav_text']}; }}
QLabel[role="version"][open="true"] {{ color: {p['nav_ink']}; }}
QLabel[role="title"] {{ font-size: 22pt; font-weight: 800; color: {'#ff6cc0' if dark else '#c4006f'}; }}
QLabel#SongTitle {{ color: {p['text']}; }}
QPushButton {{ border: 2px solid {p['text']}; padding: 3px 11px; font-weight: 500; }}
QPushButton:hover {{ background: {p['panel_hover']}; border-color: {p['text']}; }}
QPushButton[role="ghost"], QPushButton[role="icon"], QPushButton[nav="true"], QPushButton[role="caption"],
QPushButton[role="caption_close"] {{ border-color: transparent; }}
QPushButton[role="icon"] {{ padding: 3px 5px; }}
QPushButton[role="ghost"] {{ padding: 3px 9px; }}
QPushButton[role="primary"], QPushButton[role="primary"]:hover {{ border-color: {p['primary'] if dark else p['on_primary']};
    padding: 3px 13px; }}
QPushButton[role="primary"] {{ background: {p['primary']}; }}
QPushButton[role="primary"]:hover {{ background: {p['primary_hover']}; }}
QPushButton[role="segment"]:checked {{ background: {p['text']}; color: {p['background']}; border-color: {p['text']}; }}
QPushButton:disabled {{ border-color: {p['border']}; background: transparent; }}
QHeaderView, QHeaderView::section {{ background: {p['text']}; color: {p['background']}; border: none; }}
QHeaderView::section:hover {{ background: {'#c7c4c3' if dark else '#314b97'}; }}
QTableView, QTreeView, QListView {{ border: 2px solid {p['text']}; }}
QSlider::groove:horizontal {{ background: {p['text']}; height: 4px; }}
QSlider::sub-page:horizontal {{ background: {p['primary']}; height: 4px; }}
QSlider::handle:horizontal {{ background: {p['primary']}; border: 1px solid {p['text']}; width: 14px; height: 14px;
    margin: -6px 0; border-radius: 8px; }}
QFrame#BottomBar QLabel, QFrame#BottomBar QPushButton, QFrame#BottomBar QPushButton:hover,
QFrame#BottomBar QPushButton:pressed, QFrame#BottomBar QPushButton:focus {{ font-size: 10pt; }}
"""


FONT = 'Bricolage Grotesque'
SKIN = Skin(key='twoink', header_ink='background', light=LIGHT, dark=DARK, ui=FONT, display=FONT, mono=FONT,
            font_files=tuple(f'BricolageGrotesque-{weight}.ttf' for weight in (400, 500, 600, 800)), display_weight=600,
            radius=0, radius_panel=0, radius_small=0, radius_switch=0, stroke=2.1, row_lines=True, own_keys=True,
            decorate=decorate, sheet=sheet, logo=('#ff48b0', '#001a66', '#f4efe3'))
