"""Pocket synth. After the small Swedish pocket instruments (Teenage Engineering's OP-1): warm white plastic, round keys,
thin letters and thin line icons, one colour per tool like the four coloured knobs, and a black screen with coloured
readings. Font: Hanken Grotesk (OFL)."""
from .base import Skin, weight

LIGHT = {
    'background': '#eeecea', 'surface': '#e4e1de', 'panel': '#fbfaf9', 'raised': '#fbfaf9', 'field': '#ffffff',
    'line': '#e6e3e0', 'border': '#d2cdc9', 'line_strong': '#97908b', 'control_border': '#7d7671',
    'text': '#1c1a19', 'muted': '#534e4a', 'secondary': '#534e4a', 'faint': '#66605c',
    'primary': '#c93a10', 'primary_hover': '#b8340d', 'primary_pressed': '#8f2607', 'accent': '#c93a10',
    'on_primary': '#ffffff', 'key_disabled': '#d6d1cd',
    'hover': '#d9d5d1', 'pressed': '#cbc6c1', 'panel_hover': '#ffffff', 'menu_hover': '#ebe8e5', 'nav_active': '#fbfaf9',
    'selection': '#cfe3f5', 'changed': '#f8e2ae', 'changed_selected': '#dfe0c9', 'bar_fill': '#9fcdf0',
    'teal': '#00589b', 'ok': '#00589b', 'danger': '#ab1d14', 'danger_tint': '#f9e0dc', 'warning': '#744a00',
    'caption_close': '#c0301c',
    'vfd_glass': '#0c0c0d', 'vfd_edge': '#0c0c0d', 'vfd_hover': '#242426', 'vfd_text': '#f4f3f1', 'vfd_dim': '#5db1f5',
    'vfd_track': '#3a3a3d', 'vfd_alert': '#ff8a5c',
    'key_ink': '#1c1a19', 'nav_ink': '#c93a10', 'stripe': '#fbfaf9', 'fader': '#0071bc',
}
DARK = {
    'background': '#201f1e', 'surface': '#292726', 'panel': '#2e2c2b', 'raised': '#2e2c2b', 'field': '#191817',
    'line': '#3a3836', 'border': '#474442', 'line_strong': '#7c7773', 'control_border': '#96908b',
    'text': '#f1efec', 'muted': '#c2bdb8', 'secondary': '#c2bdb8', 'faint': '#a19b96',
    'primary': '#ff7a4d', 'primary_hover': '#ff9875', 'primary_pressed': '#e2602f', 'accent': '#ff7a4d',
    'on_primary': '#230a02', 'key_disabled': '#413e3c',
    'hover': '#3a3735', 'pressed': '#494543', 'panel_hover': '#3a3735', 'menu_hover': '#403d3b', 'nav_active': '#3d3a38',
    'selection': '#1f4159', 'changed': '#523f12', 'changed_selected': '#434629', 'bar_fill': '#1f5f8f',
    'teal': '#72bdf7', 'ok': '#72bdf7', 'danger': '#ff9484', 'danger_tint': '#48201a', 'warning': '#efbd58',
    'caption_close': '#c0301c',
    'vfd_glass': '#0a0a0a', 'vfd_edge': '#474442', 'vfd_hover': '#242426', 'vfd_text': '#f4f3f1', 'vfd_dim': '#5db1f5',
    'vfd_track': '#3a3a3d', 'vfd_alert': '#ff8a5c',
    'key_ink': '#f1efec', 'nav_ink': '#ff8c64', 'stripe': '#2e2c2b', 'fader': '#5db1f5',
}
# One colour per tool, like the instrument's four knobs (blue, ochre, green, orange) and its red record key
KNOBS = {'downloader': ('#0071bc', '#5db1f5'), 'library': ('#9a6a00', '#e8b448'), 'converter': ('#2f7550', '#7ccf9f'),
         'analyzer': ('#b0304f', '#f58aa3'), 'player': ('#c93a10', '#ff7a4d')}


def sheet(p: dict, dark: bool) -> str:
    return f"""
QPushButton {{ border-radius: 14px; padding: 4px 14px; }}
QPushButton[role="primary"] {{ padding: 4px 18px; font-weight: {weight(500)}; }}
QPushButton[role="ghost"] {{ padding: 4px 8px; }}
QPushButton[role="icon"] {{ padding: 4px 6px; }}
QPushButton[role="segment"] {{ border-radius: 0px; }}
QPushButton[role="segment"][place="first"] {{ border-top-left-radius: 14px; border-bottom-left-radius: 14px; }}
QPushButton[role="segment"][place="last"] {{ border-top-right-radius: 14px; border-bottom-right-radius: 14px; }}
QPushButton[role="segment"]:checked {{ background: {p['text']}; border-color: {p['text']}; color: {p['background']};
    font-weight: {weight(500)}; }}
QPushButton[role="caption"], QPushButton[role="caption_close"] {{ border-radius: 0px; padding: 0px; }}
QPushButton[split="main"] {{ border-top-right-radius: 0px; border-bottom-right-radius: 0px; }}
QPushButton[split="arrow"] {{ border-top-left-radius: 0px; border-bottom-left-radius: 0px; padding: 4px 8px 4px 6px; }}
QPushButton[nav="true"] {{ border-radius: 16px; padding: 6px 4px 6px 10px; font-weight: {weight(400)}; }}
QPushButton[nav="true"]:checked, QPushButton[nav="true"]:checked:hover {{ font-weight: {weight(500)}; }}
QFrame#NavMarker {{ border-radius: 16px; border-color: {p['border']}; }}
QFrame#Sidebar {{ border-right: none; }}
QLabel[role="title"] {{ font-size: 20pt; font-weight: 300; }}
QLabel[role="big_title"] {{ font-size: 23pt; font-weight: 300; }}
QLabel[role="section"], QLabel[role="heading"], QLabel[role="brand"] {{ font-weight: {weight(500)}; }}
QHeaderView, QHeaderView::section {{ background: {p['panel']}; color: {p['muted']}; font-weight: {weight(400)}; }}
QHeaderView::section {{ border-right: none; }}
QSlider::handle:horizontal {{ width: 16px; height: 16px; margin: -7px 0; border-radius: 9px; }}
QFrame#BottomBar QLabel, QFrame#BottomBar QPushButton, QFrame#BottomBar QPushButton:hover,
QFrame#BottomBar QPushButton:pressed, QFrame#BottomBar QPushButton:focus {{ font-size: 10pt; }}
QFrame#StatusDot {{ background: #ff5a2b; border-radius: 3px; }}
QFrame#NowPlayingDock {{ border-radius: 12px; }}
QFrame#NowPlayingDock QLabel[role="time"] {{ font-size: 17pt; color: #ff8a5c; }}
"""


SKIN = Skin(key='pocket', header_ink='muted', light=LIGHT, dark=DARK, ui='Hanken Grotesk', display='Hanken Grotesk', mono='Hanken Grotesk',
            font_files=('HankenGrotesk-300.ttf', 'HankenGrotesk-400.ttf', 'HankenGrotesk-500.ttf',
                        'HankenGrotesk-600.ttf'),
            display_weight=300, radius=10, radius_panel=10, radius_small=5, radius_switch=9,
            stroke=1.4, row_lines=True, icons_light={key: pair[0] for key, pair in KNOBS.items()},
            icons_dark={key: pair[1] for key, pair in KNOBS.items()}, sheet=sheet,
            logo=('#ff7a4d', '#230a02', '#fbfaf9'))
