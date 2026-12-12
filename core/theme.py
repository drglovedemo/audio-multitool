"""Look of the whole app: one palette, one style sheet, the app icon and the sidebar icons.

Every colour in the app comes from PALETTE. To try a new palette, change the five
colours passed to ``palette_from`` at the bottom of the "Palette" section; all
surfaces, borders, hover and selection shades are mixed from them.
"""
from __future__ import annotations

import re
from functools import cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QImage, QPainter, QPen, QPixmap

from . import system


# ---------- Palette ----------

def mix(a: str, b: str, amount: float) -> str:
    """Colour a moved ``amount`` (0–1) of the way towards colour b."""
    ca, cb = QColor(a), QColor(b)
    return QColor(round(ca.red() + (cb.red() - ca.red()) * amount),
                  round(ca.green() + (cb.green() - ca.green()) * amount),
                  round(ca.blue() + (cb.blue() - ca.blue()) * amount)).name()


def palette_from(text: str, background: str, primary: str, secondary: str, accent: str) -> dict:
    """Build every shade the app needs from five colours: the text, the background, the one main colour (``primary``:
    main buttons, playing state, switches that are on, progress, the sidebar's marker), the dim text (``secondary``)
    and the main colour's hover shade (``accent``). Everything else is mixed from them."""
    return {
        'text': text,
        'background': background,
        'primary': primary,
        'secondary': secondary,
        'accent': accent,
        'surface': mix(background, text, 0.035),       # sidebar, cards, table headers
        'raised': mix(background, text, 0.075),        # inputs and buttons
        'hover': mix(background, text, 0.13),
        'menu_hover': mix(background, text, 0.2),      # the item under the mouse in menus and drop-down lists
        'caption_close': '#c42b1c',     # the window's close button under the mouse: the red Windows uses (v.8.3.0)
        'border': mix(background, text, 0.18),         # outline of normal buttons
        'line': mix(background, text, 0.06),           # row separators
        'muted': secondary,                            # secondary text
        'faint': mix(secondary, background, 0.39),     # disabled text
        'selection': mix(background, text, 0.10),      # selected rows: a quiet tint, not the main colour
        'nav_active': mix(background, primary, 0.12),  # the open page in the sidebar: a quiet warm tint
        'primary_hover': accent,
        'on_primary': background,
        'danger': '#ef6b6b',
        'warning': '#e6d36a',                           # pale yellow for warning TEXT: amber is the main colour now
        'ok': '#8fcf7a',
        'control_border': mix(background, text, 0.42),  # outline of text boxes and lists: 3:1 against the page
        'bar_fill': mix(background, primary, 0.5),      # progress bars that print a number inside the fill
        'changed': mix(background, primary, 0.10),      # rows with unsaved edits
        'changed_selected': mix(background, primary, 0.24),
    }


# Palette A, "Studio amber" (owner's choice, 11 December 2026): warm graphite and the amber of a VU meter's glow.
PALETTE = palette_from(text='#ece7df', background='#131211', primary='#f2a93b', secondary='#a39b90',
                       accent='#f6bf6b')
P = PALETTE

# Names used across the tools (kept short on purpose). TEAL is the old name of the main colour (amber since v.8.1.0).
BACK, PANEL, INPUT, BORDER = P['background'], P['surface'], P['raised'], P['border']
TEXT, DIM, SELECT, TEAL, PRIMARY = P['text'], P['muted'], P['selection'], P['primary'], P['primary']
CHANGED, CHANGED_SELECT, ERROR, OK = P['changed'], P['changed_selected'], P['danger'], P['ok']
WARNING = P['warning']      # text colour for warnings. CHANGED is a dark background tint: never use it for text

# On a Mac the system font is used (no font-family rule), and text sizes are scaled: Qt counts a
# point as 1/72 inch on a Mac but 1/96 inch on Windows, so the same "10pt" would look much smaller.
FONT = '' if system.IS_MAC else "font-family: 'Segoe UI Variable Text', 'Segoe UI'; "
FONT_SCALE = 4 / 3 if system.IS_MAC else 1.0
MONO = 'Menlo, monospace' if system.IS_MAC else "Consolas, 'Cascadia Mono', monospace"
ICON_FONT = ['Segoe Fluent Icons', 'Segoe MDL2 Assets']   # built into Windows 10/11
ICONS = {'downloader': '', 'library': '', 'converter': '', 'analyzer': '', 'player': '', 'audiotools': '',
         'health': '', 'settings': '', 'activity': '', 'warning': ''}


def _blend(a: str | None, b: str | None, amount: float) -> str:
    """A colour ``amount`` of the way from a to b, where None is "transparent" (the other colour, see-through)."""
    if a is None and b is None:
        return 'transparent'
    if a is None or b is None:
        colour = QColor(b if a is None else a)
        alpha = amount if a is None else 1 - amount
        return f'rgba({colour.red()}, {colour.green()}, {colour.blue()}, {round(alpha * 255)})'
    return mix(a, b, amount)


def hover_steps(p: dict) -> str:
    """The in-between looks of each button kind (redesign step 6) and of text, drop-down and number boxes (v.8.2.0)
    while their hover colours fade (``core.style`` steps the
    ``hin`` property 1, 2 as the mouse comes, ``hout`` 2, 1 as it goes). Step k is k/3 of the way from rest to hover.
    Each kind: (selector, {property: (resting colour, hover colour)}); None = transparent."""
    kinds = [
        ('QPushButton', {'background': (p['raised'], p['hover']), 'border-color': (p['border'], p['muted'])}),
        ('QPushButton[role="primary"]', {'background': (p['primary'], p['primary_hover']),
                                         'border-color': (p['primary'], p['primary_hover'])}),
        ('QPushButton[role="ghost"]', {'background': (None, p['hover']), 'border-color': (None, p['border'])}),
        ('QPushButton[role="icon"]', {'background': (None, p['hover']), 'border-color': (None, p['border'])}),
        ('QPushButton[role="danger"]', {'background': (p['raised'], mix(p['background'], p['danger'], 0.25)),
                                        'border-color': (p['border'], p['danger'])}),
        ('QPushButton[role="segment"]', {'background': (p['raised'], p['hover']), 'color': (p['muted'], p['text']),
                                         'border-color': (p['border'], p['border'])}),
        ('QPushButton[nav="true"]', {'background': (None, p['raised']), 'color': (p['muted'], p['text']),
                                     'border-color': (None, None)}),
        ('QPushButton[role="caption"]', {'background': (None, p['hover'])}),
        ('QPushButton[role="caption_close"]', {'background': (None, p['caption_close'])}),
        ('QToolButton[navmenu="true"]', {'background': (None, p['hover'])}),       # the sidebar's ▾ (v.8.4.0)
        ('QToolButton[fieldbutton="true"]', {'background': (None, p['hover'])}),   # a button inside a text box
        ('QTabBar QToolButton', {'background': (p['raised'], p['hover']), 'border-color': (p['border'], p['muted'])}),
        # text boxes, drop-down boxes and number boxes: only their outline brightens (v.8.2.0). These rules come
        # before the boxes' own :focus and :disabled rules, which win over the "hout" steps (and the fade skips a
        # box that has the keyboard focus, whose amber outline must win at once)
        *((kind, {'border-color': (p['control_border'], p['muted'])})
          for kind in ('QLineEdit', 'QComboBox', 'QSpinBox', 'QDoubleSpinBox')),
    ]
    rules = []
    for selector, colours in kinds:
        for step in (1, 2):
            body = ' '.join(f'{name}: {_blend(rest, hover, step / 3)};' for name, (rest, hover) in colours.items())
            rules.append(f'{selector}[hin="{step}"]:hover, {selector}[hout="{step}"] {{ {body} }}')
    return '\n'.join(rules) + '\n'


def build_qss(p: dict) -> str:
    return f"""
* {{ {FONT}font-size: 10pt; color: {p['text']}; }}
QMainWindow, QDialog, QWidget#Page, QStackedWidget#Pages {{ background: {p['background']}; }}
QWidget {{ background: transparent; }}
QDialog {{ background: {p['background']}; }}   /* after the QWidget rule, so popups aren't black */
QToolTip {{ background: {p['raised']}; color: {p['text']}; border: 1px solid {p['border']}; padding: 6px 8px;
    border-radius: 6px; }}   /* really round: core.style.round_tip makes the tooltip's window see-through */

/* text */
QLabel[role="title"] {{ font-size: 18pt; font-weight: 600; }}
QLabel[role="big_title"] {{ font-size: 22pt; font-weight: 600; }}
QLabel[role="big"] {{ font-size: 14pt; }}
QLabel[role="big_dim"] {{ color: {p['muted']}; font-size: 12pt; }}
QLabel[role="brand"] {{ font-size: 11.5pt; font-weight: 600; }}
QLabel[role="section"] {{ color: {p['muted']}; font-size: 9pt; font-weight: 600; }}
QLabel[role="strong"] {{ font-weight: 600; }}
QLabel[role="heading"] {{ color: {p['muted']}; font-weight: 600; }}
QLabel[role="version"] {{ color: {p['muted']}; font-size: 9pt; }}
QLabel[role="dim"] {{ color: {p['muted']}; }}
QLabel[role="error"] {{ color: {p['danger']}; }}
QLabel[role="ok"] {{ color: {p['ok']}; }}
QLabel[role="warning"] {{ color: {p['warning']}; }}
QLabel[role="empty"] {{ color: {p['muted']}; font-size: 11pt; }}

/* sidebar */
QFrame#Sidebar {{ background: {p['surface']}; border-right: 1px solid {p['line']}; }}
QPushButton[nav="true"] {{ background: transparent; border: none; border-left: 3px solid transparent;
    border-radius: 7px; color: {p['muted']}; padding: 9px 12px 9px 9px; text-align: left; font-size: 10.5pt; }}
QPushButton[nav="true"]:hover {{ background: {p['raised']}; color: {p['text']}; }}
/* the open page's tint and amber left edge are one marker behind the buttons (QFrame#NavMarker), which slides to the
   page chosen (redesign step 6); the checked button itself stays clear so the marker shows through */
QPushButton[nav="true"]:checked, QPushButton[nav="true"]:checked:hover {{ background: transparent; color: {p['text']};
    font-weight: 600; }}
QFrame#NavMarker {{ background: {p['nav_active']}; border: none; border-left: 3px solid {p['primary']};
    border-radius: 7px; border-top-left-radius: 2px; border-bottom-left-radius: 2px; }}
QToolButton[navmenu="true"] {{ background: transparent; border: none; border-radius: 6px; padding: 3px; }}
QToolButton[navmenu="true"]:hover {{ background: {p['hover']}; }}
/* every button is round with a fading hover look (owner's rule, v.8.4.0): a small button inside a text box
   (widgets.add_box_button), and the arrows Qt adds to a tab bar too narrow for its tabs */
QToolButton[fieldbutton="true"] {{ background: transparent; border: none; border-radius: 6px; padding: 2px; }}
QToolButton[fieldbutton="true"]:hover {{ background: {p['hover']}; }}
QToolButton[fieldbutton="true"]:pressed {{ background: {p['border']}; }}
QTabBar QToolButton {{ background: {p['raised']}; border: 1px solid {p['border']}; border-radius: 6px; }}
QTabBar QToolButton:hover {{ background: {p['hover']}; border-color: {p['muted']}; }}
QTabBar QToolButton:pressed {{ background: {p['border']}; }}

/* cards */
QFrame[role="card"], QFrame[role="panel"] {{ background: {p['surface']}; border: 1px solid {p['line']};
    border-radius: 10px; }}
QFrame[role="divider"] {{ background: {p['line']}; border: none; }}
/* settings (redesign step 4): one frame per group, a thin line between rows, fold-outs on the page's shade */
QFrame#SettingGroup {{ background: {p['surface']}; border: 1px solid {p['line']}; border-radius: 8px; }}
QFrame#SettingRow {{ background: transparent; border: none; }}
QFrame#SettingRow[place="mid"], QFrame#SettingRow[place="last"], QFrame#FoldBody {{ border-top: 1px solid {p['line']}; }}
QFrame#SettingRow[place="first"], QFrame#SettingRow[place="only"] {{ border-top-left-radius: 7px;
    border-top-right-radius: 7px; }}
QFrame#SettingRow[place="last"], QFrame#SettingRow[place="only"] {{ border-bottom-left-radius: 7px;
    border-bottom-right-radius: 7px; }}
QFrame#SettingRow[fold="true"]:hover {{ background: {p['raised']}; }}
QFrame#FoldBody {{ background: {p['background']}; border-bottom-left-radius: 7px; border-bottom-right-radius: 7px; }}
QGroupBox {{ background: {p['surface']}; border: 1px solid {p['line']}; border-radius: 10px;
    margin-top: 26px; padding: 14px 12px 12px 12px; }}
QGroupBox::title {{ subcontrol-origin: margin; subcontrol-position: top left; left: 2px; top: 0px;
    color: {p['muted']}; font-weight: 600; font-size: 9pt; }}

/* buttons: three kinds (redesign step 1). Main = role "primary" (filled, one per page). Normal = no role (outlined;
   on hover the outline brightens to the dim text colour and the fill lightens). Quiet = roles "ghost" and "icon" (no
   outline until hover). "danger" looks normal and turns red on hover. Disabled: dim text and a dashed outline, so it
   never looks like a quiet button (disabled icon buttons show it with their dim icon instead). */
QPushButton {{ background: {p['raised']}; border: 1px solid {p['border']}; border-radius: 6px;
    padding: 6px 14px; min-height: 18px; }}
QPushButton:hover {{ background: {p['hover']}; border-color: {p['muted']}; }}
QPushButton:pressed {{ background: {p['border']}; }}
QPushButton:checked {{ background: {p['hover']}; border-color: {p['muted']}; }}
QPushButton[role="primary"] {{ background: {p['primary']}; color: {p['on_primary']}; border: 1px solid {p['primary']};
    font-weight: 600; padding: 6px 18px; }}
QPushButton[role="primary"]:hover {{ background: {p['primary_hover']}; border-color: {p['primary_hover']}; }}
QPushButton[role="primary"]:pressed {{ background: {p['primary']}; border-color: {p['primary']}; }}
QPushButton[role="ghost"], QPushButton[role="icon"] {{ background: transparent; border: 1px solid transparent; }}
QPushButton[role="icon"] {{ padding: 6px 10px; }}
QPushButton[role="ghost"]:hover, QPushButton[role="icon"]:hover {{ background: {p['hover']};
    border-color: {p['border']}; }}
QPushButton[role="ghost"]:pressed, QPushButton[role="icon"]:pressed {{ background: {p['border']}; }}
QPushButton[role="ghost"]:checked {{ background: {p['hover']}; border-color: {p['muted']}; }}
QPushButton[role="danger"]:hover {{ background: {mix(p['background'], p['danger'], 0.25)};
    border-color: {p['danger']}; }}
QPushButton[role="segment"] {{ background: {p['raised']}; border: 1px solid {p['border']}; border-radius: 0px;
    padding: 6px 16px; color: {p['muted']}; }}
QPushButton[role="segment"]:hover {{ background: {p['hover']}; color: {p['text']}; }}
QPushButton[role="segment"][pos="first"] {{ border-top-left-radius: 6px; border-bottom-left-radius: 6px; }}
QPushButton[role="segment"][pos="last"] {{ border-top-right-radius: 6px; border-bottom-right-radius: 6px;
    border-left: none; }}
QPushButton[role="segment"]:checked {{ background: {p['background']}; color: {p['text']}; border-color: {p['muted']};
    font-weight: 600; }}
QPushButton:disabled, QPushButton[role="primary"]:disabled, QPushButton[role="ghost"]:disabled,
QPushButton[role="danger"]:disabled, QPushButton[role="segment"]:disabled {{ color: {p['faint']};
    background: transparent; border: 1px dashed {p['border']}; }}
QPushButton[role="icon"]:disabled {{ background: transparent; border-color: transparent; }}
/* the window's own minimize / maximize / close buttons (app/titlebar.py, Windows): flat, square, full strip height */
QPushButton[role="caption"], QPushButton[role="caption_close"] {{ background: transparent; border: none;
    border-radius: 0px; padding: 0px; min-height: 0px; }}
QPushButton[role="caption"]:hover {{ background: {p['hover']}; }}
QPushButton[role="caption"]:pressed {{ background: {p['border']}; }}
QPushButton[role="caption_close"]:hover {{ background: {p['caption_close']}; }}
QPushButton[role="caption_close"]:pressed {{ background: {mix(p['caption_close'], p['background'], 0.25)}; }}
{hover_steps(p)}QSlider::groove:horizontal {{ background: {p['faint']}; height: 4px; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {p['primary']}; height: 4px; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {p['text']}; width: 12px; height: 12px; margin: -4px 0; border-radius: 6px; }}
QSlider::groove:horizontal:disabled, QSlider::sub-page:horizontal:disabled {{ background: {p['border']}; }}
QSlider::handle:horizontal:disabled {{ background: {p['faint']}; }}
QSlider:focus {{ border: 1px solid {p['primary']}; }}

/* inputs: 32 px high like the buttons */
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {p['raised']}; border: 1px solid {p['control_border']}; border-radius: 6px; padding: 5px 8px;
    min-height: 20px; selection-background-color: {p['selection']}; }}
QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{ border-color: {p['muted']}; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus,
QComboBox:on {{ border-color: {p['primary']}; }}
QSpinBox, QDoubleSpinBox {{ padding: 4px 8px; min-height: 19px; }}   /* they add their own frame: 32 like the rest */
QLineEdit[role="band"] {{ padding: 3px 1px; margin: 0px 2px; min-height: 0px; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{ color: {p['faint']}; background: {p['surface']};
    border-color: {p['line']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
/* the open list of a drop-down: rounded (core.style makes its window see-through so the corners really are round),
   the hover shade on items, and a check mark beside the current item (drawn by core.style.ComboItems) */
QComboBoxPrivateContainer {{ background: transparent; border: none; }}
QComboBox QAbstractItemView {{ background: {p['raised']}; border: 1px solid {p['border']}; border-radius: 10px;
    padding: 5px; outline: 0; }}
QComboBox QAbstractItemView::item {{ padding: 6px 10px 6px 28px; border: none; border-radius: 6px;
    color: {p['text']}; }}
QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected {{ background: {p['menu_hover']};
    color: {p['text']}; }}
/* check boxes: the box and its check mark are painted by core.style. The ::indicator rules give only the size (18 px):
   with a colour or border here, Qt would draw the box itself. */
QCheckBox {{ spacing: 8px; border: 1px solid transparent; border-radius: 4px; padding: 1px 3px; }}
QCheckBox::indicator, QAbstractItemView::indicator {{ width: 18px; height: 18px; }}

/* tables */
QTableView, QTreeView, QListView {{ background: {p['background']}; border: 1px solid {p['line']}; border-radius: 8px;
    gridline-color: {p['line']}; selection-background-color: {p['selection']}; selection-color: {p['text']};
    alternate-background-color: {mix(p['background'], p['text'], 0.018)}; outline: 0; }}
QHeaderView {{ background: {p['surface']}; border: none; border-top-left-radius: 8px; border-top-right-radius: 8px; }}
QHeaderView::section {{ background: {p['surface']}; color: {p['muted']}; border: none;
    border-bottom: 1px solid {p['line']}; padding: 7px 8px; font-weight: 600; font-size: 9pt; }}
QTableCornerButton::section {{ background: {p['surface']}; border: none; }}
QProgressBar {{ background: {p['raised']}; border: none; border-radius: 4px; text-align: center;
    color: {p['text']}; font-size: 8.5pt; min-height: 14px; max-height: 14px; }}
QProgressBar::chunk {{ background: {p['bar_fill']}; border-radius: 4px; }}
QProgressBar[role="thin"] {{ min-height: 4px; max-height: 4px; border-radius: 2px; }}
QProgressBar[role="thin"]::chunk {{ background: {p['primary']}; border-radius: 2px; }}

/* scrollbars */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle {{ background: {p['border']}; border-radius: 3px; }}
QScrollBar::handle:hover {{ background: {p['muted']}; }}
QScrollBar::handle:vertical {{ min-height: 28px; }}
QScrollBar::handle:horizontal {{ min-width: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ width: 0; height: 0;
    background: none; }}

/* small tab bars (activity drawer) */
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; color: {p['muted']}; padding: 6px 12px; border: none;
    border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {p['text']}; border-bottom: 2px solid {p['text']}; }}
QTabBar::tab:hover {{ color: {p['text']}; }}

/* keyboard focus: a 2 px ring. The padding shrinks by 1 px so nothing moves. Buttons only take focus with the
   Tab key (core.widgets.tab_focus), so the ring never lingers after a mouse click. */
QPushButton:focus, QPushButton[role="ghost"]:focus, QPushButton[role="danger"]:focus {{
    border: 2px solid {p['text']}; padding: 5px 13px; }}
QPushButton[role="primary"]:focus {{ border: 2px solid {p['text']}; padding: 5px 17px; }}
QPushButton[role="icon"]:focus {{ border: 2px solid {p['text']}; padding: 5px 9px; }}
QPushButton[role="segment"]:focus {{ border: 2px solid {p['text']}; padding: 5px 15px; }}
QPushButton[role="segment"][pos="last"]:focus {{ border: 2px solid {p['text']}; padding: 5px 15px 5px 14px; }}
QPushButton[nav="true"]:focus {{ border: 2px solid {p['text']}; padding: 7px 10px; }}
QToolButton[navmenu="true"]:focus {{ border: 2px solid {p['text']}; padding: 1px; }}
QCheckBox:focus {{ border: 1px solid {p['text']}; }}
/* a split main button (widgets.SplitButton: Download + its ▾ menu): one shape, a thin dark line between the halves */
QPushButton[split="main"] {{ border-top-right-radius: 0px; border-bottom-right-radius: 0px; }}
QPushButton[split="arrow"] {{ border-top-left-radius: 0px; border-bottom-left-radius: 0px; padding: 6px 7px;
    border-left: 1px solid {mix(p['primary'], p['on_primary'], 0.35)}; }}
QPushButton[split="arrow"]:focus {{ border: 2px solid {p['text']}; padding: 5px 6px; }}
QPushButton[split="arrow"]:disabled {{ border: 1px dashed {p['border']}; border-left: none; }}
QTableView:focus, QTreeView:focus, QListView:focus {{ border: 1px solid {p['primary']}; }}
QComboBox QAbstractItemView:focus {{ border: 1px solid {p['border']}; }}   /* an open drop-down list keeps its outline */
QTabBar::tab:selected:focus {{ background: {p['hover']}; }}

/* bottom bar, menus, splitters */
QFrame#NowPlayingDock {{ border-top: 1px solid {p['line']}; }}
QFrame#NowPlayingDock QPushButton {{ padding: 0; min-height: 30px; }}
QFrame#NowPlayingDock QPushButton#OpenPlayingSong {{ min-height: 44px; }}
QSlider#DockSeek::handle:horizontal {{ background: transparent; }}
QSlider#DockSeek::groove:horizontal:hover, QSlider#DockSeek::sub-page:horizontal:hover {{ height: 6px; }}
QSlider#DockSeek::handle:horizontal:hover, QSlider#DockSeek::handle:horizontal:focus {{ background: {p['text']}; }}
QFrame#StatusDot {{ background: {p['primary']}; border-radius: 3px; }}
QFrame#BottomBar {{ background: {p['surface']}; border-top: 1px solid {p['line']}; }}
QFrame#MessagePopup {{ background: {p['raised']}; border: 1px solid {p['border']}; border-radius: 8px; }}
QFrame#Drawer {{ background: {p['surface']}; border-top: 1px solid {p['line']}; }}
QPlainTextEdit#Log {{ font-family: {MONO}; font-size: 9pt;
    background: {p['background']}; }}
/* menus (redesign step 6, owner's request): rounded like the drop-down lists, see-through corners (core.style.round_menu),
   and the item under the mouse (or chosen with the keys) clearly lit up with the hover shade */
QMenu {{ background: {p['raised']}; border: 1px solid {p['border']}; border-radius: 10px; padding: 5px; }}
QMenu::item {{ padding: 6px 18px; border: none; border-radius: 6px; color: {p['text']}; background: transparent; }}
QMenu::item:selected {{ background: {p['menu_hover']}; color: {p['text']}; }}
QMenu::item:disabled {{ color: {p['faint']}; background: transparent; }}
QMenu::separator {{ height: 1px; background: {p['line']}; margin: 4px 8px; }}
QSplitter::handle {{ background: transparent; }}
QSplitter::handle:vertical {{ height: 8px; }}
QSplitter::handle:vertical:hover {{ background: {p['border']}; }}   /* Activity's height can be dragged */
QMessageBox QLabel {{ min-width: 320px; }}
"""


def scale_points(qss: str, factor: float = FONT_SCALE) -> str:
    """Multiply every 'NNpt' size in a style sheet (no change when the factor is 1)."""
    if factor == 1:
        return qss
    return re.sub(r'(\d+(?:\.\d+)?)pt', lambda m: f'{float(m.group(1)) * factor:.1f}pt', qss)


QSS = scale_points(build_qss(PALETTE))


# ---------- icons ----------

def icon_font_family() -> str | None:
    """The first Windows icon font that is installed (None in test runs without system fonts)."""
    from PySide6.QtGui import QFontDatabase
    families = set(QFontDatabase.families())
    return next((name for name in ICON_FONT if name in families), None)


# The app icon (the mock-up's, v.8.1.0): amber level bars and a light dot on a dark rounded square. Drawn on a 128-unit
# grid. Up to SMALL_ICON px the dot goes and three thicker bars stay, so it still reads in a taskbar or a tab.
SMALL_ICON = 24
RING_ICON = 64          # from this size up, a thin lighter outline round the square (Dock, Start menu)
_BARS = ((32, 76, 52), (50, 92, 36), (68, 80, 48), (86, 70, 58))     # x, bottom y, top y
_BARS_SMALL = ((34, 80, 48), (60, 96, 32), (86, 78, 50))


MAC_ICON_MARGIN = 0.1   # macOS draws icons about 80 % of the canvas, with empty space round them; without it the logo looks too big


def _draw_icon(size: int, margin: float = 0.0) -> QImage:
    """App icon: dark rounded square, amber level bars, a light dot (three thicker bars, no dot, at 24 px and below).
    `margin` leaves that share of the canvas empty on every side (the Mac Dock and .icns need it)."""
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(size * margin, size * margin)
    p.scale(size * (1 - 2 * margin) / 128.0, size * (1 - 2 * margin) / 128.0)
    small = size <= SMALL_ICON
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(P['raised'])))
    p.drawRoundedRect(QRectF(0, 0, 128, 128), 28, 28)
    if size >= RING_ICON:
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(P['border']), 3))
        p.drawRoundedRect(QRectF(1.5, 1.5, 125, 125), 26.5, 26.5)
    pen = QPen(QColor(P['primary']), 16 if small else 11 if size >= RING_ICON else 13)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    for x, bottom, top in (_BARS_SMALL if small else _BARS):
        p.drawLine(QPointF(x, bottom), QPointF(x, top))
    if not small:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(P['text'])))
        radius = 10 if size >= RING_ICON else 11
        p.drawEllipse(QPointF(97, 40), radius, radius)
    p.end()
    return image


@cache
def app_icon() -> QIcon:
    """Drawn once, then reused (it is asked for several times while the window starts)."""
    icon = QIcon()
    margin = MAC_ICON_MARGIN if system.IS_MAC else 0.0
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(QPixmap.fromImage(_draw_icon(size, margin)))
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


def save_icns(path) -> bool:
    """Write the .icns used by the Mac app (needs the `iconutil` program that comes with macOS)."""
    import subprocess
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as temp:
        iconset = Path(temp) / 'AppIcon.iconset'
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                name = f'icon_{size}x{size}{"@2x" if scale == 2 else ""}.png'
                if not _draw_icon(size * scale, MAC_ICON_MARGIN).save(str(iconset / name), 'PNG'):
                    return False
        result = subprocess.run(['iconutil', '-c', 'icns', str(iconset), '-o', str(path)], capture_output=True)
        return result.returncode == 0
