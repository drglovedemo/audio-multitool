"""Tag desk. After Mp3tag and the Windows XP it grew up on: a warm grey window, white lists and keys with thin blue
outlines, orange under the mouse, green progress, low rows that show more songs, small coloured icons.
Font: Selawik (OFL), Microsoft's open twin of Segoe UI, so a Mac shows the same letters."""
from .base import Skin

LIGHT = {
    'background': '#ece9d8', 'surface': '#ece9d8', 'panel': '#ffffff', 'raised': '#ffffff', 'field': '#ffffff',
    'line': '#e0ddcc', 'border': '#bdb9a5', 'line_strong': '#7b8fa8', 'control_border': '#5c7a9c',
    'text': '#000000', 'muted': '#45433a', 'secondary': '#45433a', 'faint': '#636052',
    'primary': '#2458c5', 'primary_hover': '#3568d8', 'primary_pressed': '#193f91', 'accent': '#2458c5',
    'on_primary': '#ffffff', 'key_disabled': '#d3cfbd',
    'hover': '#dbe4f3', 'pressed': '#b9cbea', 'panel_hover': '#fff3d6', 'menu_hover': '#c1d2ee', 'nav_active': '#c1d2ee',
    'selection': '#c1d2ee', 'changed': '#ffe3a6', 'changed_selected': '#e0dcc6', 'bar_fill': '#8fdc8a',
    'teal': '#15489f', 'ok': '#15489f', 'danger': '#a81f14', 'danger_tint': '#fbe3dc', 'warning': '#714400',
    'caption_close': '#c42b1c',
    'vfd_glass': '#ece9d8', 'vfd_edge': '#bdb9a5', 'vfd_hover': '#dbe4f3', 'vfd_text': '#101010', 'vfd_dim': '#4e4b3f',
    'vfd_track': '#c8c4b0', 'vfd_alert': '#a81f14',
    'key_ink': '#000000', 'nav_ink': '#15489f', 'stripe': '#f8f7f1', 'key_face': '#f8f7f1', 'fader': '#2458c5',
}
DARK = {
    'background': '#2d2b25', 'surface': '#2d2b25', 'panel': '#1f1d19', 'raised': '#1f1d19', 'field': '#191814',
    'line': '#36332b', 'border': '#575343', 'line_strong': '#7f93b3', 'control_border': '#8499b8',
    'text': '#f5f2e6', 'muted': '#cac5b3', 'secondary': '#cac5b3', 'faint': '#a39e8b',
    'primary': '#a3c0ff', 'primary_hover': '#c2d5ff', 'primary_pressed': '#7fa3ee', 'accent': '#a3c0ff',
    'on_primary': '#0c1a38', 'key_disabled': '#45423a',
    'hover': '#3a3f4a', 'pressed': '#465068', 'panel_hover': '#4a3d1f', 'menu_hover': '#33456b', 'nav_active': '#33456b',
    'selection': '#33456b', 'changed': '#573f0b', 'changed_selected': '#4c4630', 'bar_fill': '#2a6b2a',
    'teal': '#a3c0ff', 'ok': '#a3c0ff', 'danger': '#ff9a88', 'danger_tint': '#4a1f17', 'warning': '#f3bd55',
    'caption_close': '#c42b1c',
    'vfd_glass': '#2d2b25', 'vfd_edge': '#575343', 'vfd_hover': '#3a3f4a', 'vfd_text': '#f5f2e6', 'vfd_dim': '#b9b4a2',
    'vfd_track': '#524e40', 'vfd_alert': '#ff9a88',
    'key_ink': '#f5f2e6', 'nav_ink': '#c2d5ff', 'stripe': '#25231e', 'key_face': '#3b3830', 'fader': '#a3c0ff',
}
# The toolbar icons' colours by what they do: yellow = files and folders, blue = save and edit, red = remove,
# green = play and send on, purple = arrange.
YELLOW, BLUE, RED, GREEN, PURPLE = '#966000', '#0063b1', '#c0281c', '#1b7a35', '#7a3fa5'
YELLOW_D, BLUE_D, RED_D, GREEN_D, PURPLE_D = '#f2c04c', '#6cc4ff', '#ff8278', '#76d48a', '#cda0f0'
KINDS = (
    (YELLOW, YELLOW_D, 'add_file add_folder folder folder_open library file_audio csv image'),
    (BLUE, BLUE_D, 'save save_all edit undo downloader install info open_window mini_player big_view list_view'),
    (RED, RED_D, 'remove clear erase trash close'),
    (GREEN, GREEN_D, 'play converter send export refresh player check shuffle repeat repeat_one'),
    (PURPLE, PURPLE_D, 'sort reorder columns number analyzer equalizer sliders music disc'),
)


def _colours(which: int) -> dict:
    return {key: kind[which] for kind in KINDS for key in kind[2].split()}


def sheet(p: dict, dark: bool) -> str:
    outline, glow, picked = ('#7f93b3', '#f0a93a', '#7f9ede') if dark else ('#2b4f86', '#d27c00', '#316ac5')
    return f"""
QPushButton {{ border-color: {outline}; }}
QPushButton:hover {{ background: {p['panel_hover']}; border-color: {glow}; }}
QPushButton[role="ghost"], QPushButton[role="icon"], QPushButton[nav="true"], QPushButton[role="caption"],
QPushButton[role="caption_close"] {{ border-color: transparent; }}
QPushButton[role="ghost"]:hover, QPushButton[role="icon"]:hover {{ background: {p['hover']}; border-color: {picked}; }}
QPushButton[role="primary"], QPushButton[role="primary"]:hover {{ border-color: {p['primary'] if dark else '#14337a'}; }}
QPushButton[role="segment"] {{ border-color: {outline}; }}
QPushButton:disabled, QPushButton[role="segment"]:disabled {{ border-color: {p['border']}; }}
QPushButton[role="ghost"]:disabled, QPushButton[role="icon"]:disabled {{ border-color: transparent; }}
QFrame#NavMarker {{ border: 1px solid {picked}; }}
QPushButton[nav="true"] {{ font-weight: 400; padding: 5px 4px 5px 10px; }}
QHeaderView, QHeaderView::section {{ background: {'#33302a' if dark else '#ebeadb'}; font-weight: 400; }}
QHeaderView::section {{ border-bottom: 2px solid {'#575343' if dark else '#cbc7b8'};
    border-right: 1px solid {p['border']}; }}
QHeaderView::section:hover {{ background: {p['panel_hover']}; border-bottom-color: {glow}; }}
QLabel[role="title"] {{ font-size: 14pt; }}
QScrollBar:vertical {{ background: {p['background']}; width: 14px; margin: 0px; }}
QScrollBar:horizontal {{ background: {p['background']}; height: 14px; margin: 0px; }}
QScrollBar::handle {{ background: {'#4a5a7d' if dark else '#c1d2ee'}; border: 1px solid {picked}; border-radius: 2px; }}
QScrollBar::handle:hover {{ background: {'#5d71a0' if dark else '#a9c0e8'}; }}
QFrame#BottomBar QLabel, QFrame#BottomBar QPushButton, QFrame#BottomBar QPushButton:hover,
QFrame#BottomBar QPushButton:pressed, QFrame#BottomBar QPushButton:focus {{ font-size: 9.5pt; }}
QFrame#StatusDot {{ background: {'#6fce6a' if dark else '#2c8a2a'}; }}
QFrame#NowPlayingDock {{ background: {p['panel']}; border: 1px solid {p['border']}; }}
"""


SKIN = Skin(key='tagger', windows_weight=400, light=LIGHT, dark=DARK, ui='Selawik', display='Selawik', mono='Selawik',
            font_files=('Selawik-400.ttf', 'Selawik-600.ttf'), display_weight=400, radius=3, radius_panel=0,
            radius_small=2, radius_switch=3, row_trim=6, own_keys=True, stroke=1.75, icons_light=_colours(0),
            icons_dark=_colours(1), icon_fill=0.22, sheet=sheet,
            logo=('#2458c5', '#ffffff', '#f3bd55'))
