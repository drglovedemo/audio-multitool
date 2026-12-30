"""Playlist 98. After the classic late-90s player skins (Winamp 2): a gunmetal body with bevelled steel keys, gold
rules in the title bar, a black playlist with green letters, yellow equalizer faders and an orange volume line.
The light look is the same machine in pale steel, with light lists. Fonts: Arimo and Silkscreen (OFL)."""
from .base import Skin

LIGHT = {
    'background': '#c3c7d3', 'surface': '#b3b8c7', 'panel': '#e9ebf1', 'raised': '#e9ebf1', 'field': '#f5f6fa',
    'line': '#cfd3dd', 'border': '#8b91a5', 'line_strong': '#5f657b', 'control_border': '#555b72',
    'text': '#14152a', 'muted': '#363a52', 'secondary': '#363a52', 'faint': '#484c62',
    'primary': '#2f3152', 'primary_hover': '#40436c', 'primary_pressed': '#1e2038', 'accent': '#40436c',
    'on_primary': '#ffffff', 'key_disabled': '#a7acbc',
    'hover': '#d3d7e1', 'pressed': '#a9afc0', 'panel_hover': '#f7f8fb', 'menu_hover': '#cfd5ea', 'nav_active': '#2f3152',
    'selection': '#b9c4f2', 'changed': '#f2dfa0', 'changed_selected': '#d9d6b8', 'bar_fill': '#8fdd8f',
    'teal': '#0c4f1c', 'ok': '#0c4f1c', 'danger': '#8f1708', 'danger_tint': '#f3dcd8', 'warning': '#5e3a00',
    'caption_close': '#a32412',
    'vfd_glass': '#000000', 'vfd_edge': '#5f657b', 'vfd_hover': '#17301a', 'vfd_text': '#00f000', 'vfd_dim': '#00b400',
    'vfd_track': '#14501a', 'vfd_alert': '#ffa03c',
    'key_ink': '#14152a', 'nav_ink': '#ffdf7a', 'nav_spot': '#5a808080', 'nav_arrow': '#ffdf7a', 'stripe': '#e0e3eb', 'key_face': '#dfe2ea', 'fader': '#7a5c00',
}
DARK = {
    'background': '#32334f', 'surface': '#262740', 'panel': '#2a2b45', 'raised': '#2a2b45', 'field': '#000000',
    'line': '#3f4162', 'border': '#565a7c', 'line_strong': '#8a8fb0', 'control_border': '#9096b6',
    'text': '#ececf6', 'muted': '#c3c6da', 'secondary': '#c3c6da', 'faint': '#a9adc6',
    'primary': '#e3c766', 'primary_hover': '#f3dc8a', 'primary_pressed': '#c2a440', 'accent': '#e3c766',
    'on_primary': '#1a1a2c', 'key_disabled': '#4a4c6b',
    'hover': '#43456a', 'pressed': '#52557d', 'panel_hover': '#363858', 'menu_hover': '#0a0ab8', 'nav_active': '#16172a',
    'selection': '#1a1a9c', 'changed': '#574400', 'changed_selected': '#4a4660', 'bar_fill': '#0c6e14',
    'teal': '#3cf03c', 'ok': '#3cf03c', 'danger': '#ffa294', 'danger_tint': '#4a1a1c', 'warning': '#f5c64a',
    'caption_close': '#a32412',
    'vfd_glass': '#000000', 'vfd_edge': '#8a8fb0', 'vfd_hover': '#17301a', 'vfd_text': '#00f000', 'vfd_dim': '#00b400',
    'vfd_track': '#14501a', 'vfd_alert': '#ffa03c',
    'key_ink': '#14152a', 'nav_ink': '#e3c766', 'stripe': '#0b0b12', 'key_face': '#b7bccd', 'list_ground': '#000000', 'fader': '#e6d72e',
    'list_text': '#00e000', 'list_dim': '#00b800', 'playing': '#ffffff', 'key_arrow': '#14152a',
}


def bevel(face: str, light: str, shade: str) -> str:
    """A raised key: lit from the top left. Swap light and shade for a sunken one."""
    return (f'background: {face}; border: 1px solid; border-top-color: {light}; border-left-color: {light}; '
            f'border-bottom-color: {shade}; border-right-color: {shade};')


def decorate(painter, box, p: dict, mode: str):
    """The gold rules of the title bar in the picker's picture."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor
    for line in range(3):       # on whole pixels, so three crisp lines
        painter.fillRect(QRectF(int(box.left()) + 2, int(box.top()) + 2 + line * 3, int(box.width() * 0.8), 1),
                         QColor('#e3c766' if mode == 'dark' else '#8f6f16'))


def sheet(p: dict, dark: bool) -> str:
    face, face_hover, face_down = ('#b7bccd', '#cdd1de', '#949ab0') if dark else ('#dfe2ea', '#f0f2f6', '#b4b9c8')
    light, shade, body_light, body_shade = (('#f0f2f8', '#4a4e68', '#6a6d92', '#15162a') if dark else
                                            ('#ffffff', '#5f657b', '#e6e8ef', '#7d8398'))
    gold, gold_dark = ('#e3c766', '#7d6a2c') if dark else ('#8f6f16', '#e9dcae')
    title = gold if dark else '#574300'
    screen = ("QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QComboBox { color: #00f000; }\n"
              "QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled { color: " + p['faint'] + "; }") if dark else ''
    return f"""
QPushButton {{ {bevel(face, light, shade)} font-weight: 500; }}
QPushButton:hover {{ {bevel(face_hover, light, shade)} }}
QPushButton:pressed, QPushButton:checked {{ {bevel(face_down, shade, light)} }}
QPushButton:disabled {{ {bevel(p['background'], body_light, body_shade)} color: {p['faint']}; }}
QPushButton[role="primary"] {{ {bevel(p['primary'], '#fff3c4' if dark else '#7f84ad', '#7d6a2c' if dark else '#0f1020')} }}
QPushButton[role="primary"]:hover {{ {bevel(p['primary_hover'], '#fff3c4' if dark else '#7f84ad', '#7d6a2c' if dark else '#0f1020')} }}
QPushButton[role="primary"]:disabled {{ {bevel(p['key_disabled'], body_light, body_shade)} }}
QPushButton[role="segment"] {{ {bevel(face, light, shade)} color: {p['key_ink']}; }}
QPushButton[role="segment"]:hover {{ {bevel(face_hover, light, shade)} color: {p['key_ink']}; }}
QPushButton[role="segment"]:checked {{ {bevel('#000000', body_shade, body_light)} color: #00f000; }}
QPushButton[role="stepper"], QPushButton[role="stepper"]:hover {{ border-radius: 0px; }}
QPushButton[role="ghost"], QPushButton[role="icon"], QPushButton[nav="true"], QPushButton[role="caption"],
QPushButton[role="caption_close"] {{ background: transparent; border: 1px solid transparent; }}
QPushButton[role="ghost"]:hover, QPushButton[role="icon"]:hover {{ {bevel(p['hover'], body_light, body_shade)} }}
QPushButton[nav="true"]:hover {{ background: {p['hover']}; }}
QPushButton[nav="true"]:checked, QPushButton[nav="true"]:checked:hover {{ background: transparent; color: {p['nav_ink']}; }}
QLabel[role="version"][open="true"] {{ color: {p['nav_ink']}; }}
QFrame#NavMarker {{ {bevel(p['nav_active'], body_shade, body_light)} }}
QFrame#Sidebar {{ border-right: 1px solid {body_shade}; }}
QLabel[role="title"] {{ font-size: 12pt; font-weight: 600; color: {title}; text-transform: uppercase; letter-spacing: 1px; }}
QLabel#SongTitle {{ color: {p['text']}; text-transform: none; letter-spacing: 0px; font-size: 13pt; }}
QPushButton[role="ghost"] {{ padding: 4px 8px; }}
QLineEdit, QPlainTextEdit, QTextEdit {{ placeholder-text-color: {p['list_dim'] if dark else p['faint']}; }}
QLabel[role="brand"] {{ color: {title}; }}
QWidget#TitleBar {{ background: qlineargradient(spread:repeat, x1:0, y1:0, x2:0, y2:0.1875, stop:0 {p['background']},
    stop:0.5 {p['background']}, stop:0.501 {gold}, stop:0.66 {gold}, stop:0.661 {gold_dark}, stop:0.83 {gold_dark},
    stop:0.831 {p['background']}, stop:1 {p['background']}); }}
QWidget#TitleBar QPushButton {{ background: {p['background']}; border: none; }}
QWidget#TitleBar QLabel {{ background: {p['background']}; }}
QWidget#TitleBar QPushButton[role="caption"]:hover {{ background: {p['hover']}; }}
QWidget#TitleBar QPushButton[role="caption_close"]:hover {{ background: {p['caption_close']}; }}
QTableView, QTreeView, QListView, QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox {{
    border: 1px solid; border-top-color: {body_shade}; border-left-color: {body_shade};
    border-bottom-color: {body_light}; border-right-color: {body_light}; }}
{screen}
QComboBox QAbstractItemView {{ color: {p['text']}; background: {p['panel']}; }}
QHeaderView::section {{ {bevel(p['surface'], body_light, body_shade)} font-size: 9pt; }}
QFrame#SettingGroup, QFrame#SetupGroup, QFrame[role="card"], QFrame[role="panel"], QMenu, QFrame#MessagePopup {{
    border: 1px solid; border-top-color: {body_light}; border-left-color: {body_light};
    border-bottom-color: {body_shade}; border-right-color: {body_shade}; }}
QSlider::groove:horizontal {{ background: #000000; height: 6px; border: 1px solid; border-top-color: {body_shade};
    border-left-color: {body_shade}; border-bottom-color: {body_light}; border-right-color: {body_light}; }}
QSlider::sub-page:horizontal {{ background: {'#e8902c' if dark else '#d4761a'}; height: 6px;
    border: 1px solid {body_shade}; }}
QSlider::handle:horizontal {{ {bevel(face, light, shade)} width: 12px; margin: -6px 0; }}
QScrollBar:vertical {{ background: {p['surface']}; width: 13px; margin: 0px; }}
QScrollBar:horizontal {{ background: {p['surface']}; height: 13px; margin: 0px; }}
QScrollBar::handle, QScrollBar::handle:hover {{ {bevel(gold if dark else face, '#fff3c4' if dark else light, shade)}
    border-radius: 0px; }}
QFrame#BottomBar {{ border-top: 2px solid {body_shade}; }}
QFrame#NowPlayingDock {{ border: 1px solid; border-top-color: {body_shade}; border-left-color: {body_shade};
    border-bottom-color: {body_light}; border-right-color: {body_light}; }}
"""


SKIN = Skin(key='playlist', light=LIGHT, dark=DARK, ui='Arimo', display='Silkscreen', mono='Arimo',
            font_files=('Arimo-400.ttf', 'Arimo-500.ttf', 'Arimo-600.ttf', 'Silkscreen-400.ttf'),
            display_weight=400, text_scale=0.97, radius=0, radius_panel=0, radius_small=0, radius_switch=0, row_trim=6,
            stroke=2.0, own_keys=True, decorate=decorate, sheet=sheet,
            logo=('#262740', '#00f000', '#e3c766'))
