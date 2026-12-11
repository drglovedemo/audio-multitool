"""Look of the whole app: one palette, one style sheet, the app icon and the sidebar icons.

Every colour in the app comes from PALETTE. To try a new palette, change the five
colours passed to ``palette_from`` at the bottom of the "Palette" section; all
surfaces, borders, hover and selection shades are mixed from them.
"""
from __future__ import annotations

import re
from functools import cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QImage, QPainter, QPixmap, QPolygonF

from . import system


# ---------- Palette ----------

def mix(a: str, b: str, amount: float) -> str:
    """Colour a moved ``amount`` (0–1) of the way towards colour b."""
    ca, cb = QColor(a), QColor(b)
    return QColor(round(ca.red() + (cb.red() - ca.red()) * amount),
                  round(ca.green() + (cb.green() - ca.green()) * amount),
                  round(ca.blue() + (cb.blue() - ca.blue()) * amount)).name()


def palette_from(text: str, background: str, primary: str, secondary: str, accent: str) -> dict:
    """Build every shade the app needs from five colours (the five a palette site such as
    realtimecolors.com gives you: text, background, primary, secondary, accent)."""
    return {
        'text': text,
        'background': background,
        'primary': primary,
        'secondary': secondary,
        'accent': accent,
        'surface': mix(background, text, 0.035),       # sidebar, cards, table headers
        'raised': mix(background, text, 0.075),        # inputs and buttons
        'hover': mix(background, text, 0.13),
        'border': mix(background, text, 0.14),
        'line': mix(background, text, 0.06),           # row separators
        'muted': mix(text, background, 0.42),          # secondary text
        'faint': mix(text, background, 0.62),          # disabled text
        'selection': mix(background, primary, 0.22),
        'nav_active': mix(background, primary, 0.14),
        'primary_hover': mix(primary, text, 0.25),
        'on_primary': background,
        'danger': '#ef6b73',
        'warning': '#e0a526',                           # readable amber for warning TEXT (changed is only a tint)
        'control_border': mix(background, text, 0.42),  # outline of text boxes and lists: 3:1 against the page
        'bar_fill': mix(background, primary, 0.5),      # progress bars that print a number inside the fill
        'changed': mix(background, '#e0a526', 0.22),   # rows with unsaved edits
        'changed_selected': mix(background, '#e0a526', 0.38),
    }


PALETTE = palette_from(text='#e6ebf2', background='#0f1319', primary='#5fd3bc', secondary='#2b4f6e',
                       accent='#8be5d3')
P = PALETTE

# Names used across the tools (kept short on purpose).
BACK, PANEL, INPUT, BORDER = P['background'], P['surface'], P['raised'], P['border']
TEXT, DIM, SELECT, TEAL, PRIMARY = P['text'], P['muted'], P['selection'], P['primary'], P['primary']
CHANGED, CHANGED_SELECT, ERROR, OK = P['changed'], P['changed_selected'], P['danger'], P['primary']
WARNING = P['warning']      # text colour for warnings. CHANGED is a dark background tint: never use it for text

# On a Mac the system font is used (no font-family rule), and text sizes are scaled: Qt counts a
# point as 1/72 inch on a Mac but 1/96 inch on Windows, so the same "10pt" would look much smaller.
FONT = '' if system.IS_MAC else "font-family: 'Segoe UI Variable Text', 'Segoe UI'; "
FONT_SCALE = 4 / 3 if system.IS_MAC else 1.0
MONO = 'Menlo, monospace' if system.IS_MAC else "Consolas, 'Cascadia Mono', monospace"
ICON_FONT = ['Segoe Fluent Icons', 'Segoe MDL2 Assets']   # built into Windows 10/11
ICONS = {'downloader': '', 'library': '', 'converter': '', 'analyzer': '', 'player': '', 'audiotools': '',
         'health': '', 'settings': '', 'activity': '', 'warning': ''}


def build_qss(p: dict) -> str:
    return f"""
* {{ {FONT}font-size: 10pt; color: {p['text']}; }}
QMainWindow, QDialog, QWidget#Page, QStackedWidget#Pages {{ background: {p['background']}; }}
QWidget {{ background: transparent; }}
QDialog {{ background: {p['background']}; }}   /* after the QWidget rule, so popups aren't black */
QToolTip {{ background: {p['raised']}; color: {p['text']}; border: 1px solid {p['border']}; padding: 6px 8px; }}

/* text */
QLabel[role="title"] {{ font-size: 18pt; font-weight: 600; }}
QLabel[role="big_title"] {{ font-size: 22pt; font-weight: 600; }}
QLabel[role="big"] {{ font-size: 14pt; }}
QLabel[role="big_dim"] {{ color: {p['muted']}; font-size: 12pt; }}
QLabel[role="brand"] {{ font-size: 11.5pt; font-weight: 600; }}
QLabel[role="section"] {{ color: {p['muted']}; font-size: 9pt; font-weight: 600; }}
QLabel[role="strong"] {{ font-weight: 600; }}
QLabel[role="heading"] {{ color: {p['muted']}; font-weight: 600; }}
QLabel[role="dim"] {{ color: {p['muted']}; }}
QLabel[role="error"] {{ color: {p['danger']}; }}
QLabel[role="ok"] {{ color: {p['primary']}; }}
QLabel[role="warning"] {{ color: {p['warning']}; }}
QLabel[role="empty"] {{ color: {p['muted']}; font-size: 11pt; }}

/* sidebar */
QFrame#Sidebar {{ background: {p['surface']}; border-right: 1px solid {p['line']}; }}
QPushButton[nav="true"] {{ background: transparent; border: none; border-radius: 8px; color: {p['muted']};
    padding: 9px 12px; text-align: left; font-size: 10.5pt; }}
QPushButton[nav="true"]:hover {{ background: {p['raised']}; color: {p['text']}; }}
QPushButton[nav="true"]:checked {{ background: {p['nav_active']}; color: {p['text']}; font-weight: 600; }}
QToolButton[navmenu="true"] {{ background: transparent; border: none; border-radius: 6px; padding: 3px; }}
QToolButton[navmenu="true"]:hover {{ background: {p['hover']}; }}

/* cards */
QFrame[role="card"], QFrame[role="panel"] {{ background: {p['surface']}; border: 1px solid {p['line']};
    border-radius: 10px; }}
QGroupBox {{ background: {p['surface']}; border: 1px solid {p['line']}; border-radius: 10px;
    margin-top: 26px; padding: 14px 12px 12px 12px; }}
QGroupBox::title {{ subcontrol-origin: margin; subcontrol-position: top left; left: 2px; top: 0px;
    color: {p['muted']}; font-weight: 600; font-size: 9pt; }}

/* buttons */
QPushButton {{ background: {p['raised']}; border: 1px solid {p['border']}; border-radius: 6px;
    padding: 6px 14px; }}
QPushButton:hover {{ background: {p['hover']}; }}
QPushButton:pressed {{ background: {p['border']}; }}
QPushButton:disabled {{ color: {p['faint']}; background: {p['surface']}; border-color: {p['line']}; }}
QPushButton[role="primary"] {{ background: {p['primary']}; color: {p['on_primary']}; border: 1px solid {p['primary']};
    font-weight: 600; padding: 6px 18px; }}
QPushButton[role="primary"]:hover {{ background: {p['primary_hover']}; border-color: {p['primary_hover']}; }}
QPushButton[role="primary"]:disabled {{ background: {p['raised']}; color: {p['faint']}; border-color: {p['raised']}; }}
QPushButton[role="ghost"] {{ background: transparent; border: 1px solid {p['line']}; color: {p['muted']}; }}
QPushButton[role="ghost"]:hover {{ background: {p['hover']}; border-color: {p['border']}; color: {p['text']}; }}
QPushButton[role="ghost"]:disabled {{ background: transparent; border-color: transparent; }}
QPushButton[role="icon"] {{ background: transparent; border: 1px solid transparent; padding: 6px 10px; }}
QPushButton[role="icon"]:hover {{ background: {p['hover']}; border-color: {p['border']}; }}
QPushButton[role="icon"]:disabled {{ border-color: transparent; }}
QSlider::groove:horizontal {{ background: {p['faint']}; height: 4px; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {p['primary']}; height: 4px; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {p['text']}; width: 12px; height: 12px; margin: -4px 0; border-radius: 6px; }}
QSlider::groove:horizontal:disabled, QSlider::sub-page:horizontal:disabled {{ background: {p['border']}; }}
QSlider::handle:horizontal:disabled {{ background: {p['faint']}; }}
QSlider:focus {{ border: 1px solid {p['primary']}; }}
QPushButton[role="danger"] {{ background: transparent; border: 1px solid {p['border']}; color: {p['text']}; }}
QPushButton[role="danger"]:hover {{ background: {mix(p['background'], p['danger'], 0.25)};
    border-color: {p['danger']}; }}
QPushButton[role="danger"]:disabled {{ color: {p['faint']}; border-color: {p['line']}; }}
QPushButton[role="segment"] {{ background: {p['raised']}; border: 1px solid {p['border']}; border-radius: 0px;
    padding: 6px 16px; color: {p['muted']}; }}
QPushButton[role="segment"][pos="first"] {{ border-top-left-radius: 6px; border-bottom-left-radius: 6px; }}
QPushButton[role="segment"][pos="last"] {{ border-top-right-radius: 6px; border-bottom-right-radius: 6px;
    border-left: none; }}
QPushButton[role="segment"]:checked {{ background: {p['nav_active']}; color: {p['text']}; border-color: {p['primary']};
    font-weight: 600; }}
QPushButton:checked {{ background: {p['nav_active']}; border-color: {p['primary']}; }}

/* inputs */
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {p['raised']}; border: 1px solid {p['control_border']}; border-radius: 6px; padding: 5px 8px;
    selection-background-color: {p['selection']}; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color: {p['primary']}; }}
QLineEdit[role="band"] {{ padding: 3px 1px; margin: 0px 2px; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{ color: {p['faint']}; background: {p['surface']};
    border-color: {p['line']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {p['raised']}; border: 1px solid {p['control_border']}; padding: 4px;
    selection-background-color: {p['selection']}; outline: 0; }}
QCheckBox {{ spacing: 8px; border: 1px solid transparent; border-radius: 4px; padding: 1px 3px; }}
QCheckBox::indicator, QListView::indicator {{ width: 16px; height: 16px; border-radius: 4px;
    background: {p['raised']}; border: 1px solid {p['muted']}; }}
QCheckBox::indicator:hover, QListView::indicator:hover {{ border-color: {p['primary']}; }}
QCheckBox::indicator:checked, QListView::indicator:checked {{ background: {p['primary']};
    border-color: {p['primary']}; }}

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
QTabBar::tab:selected {{ color: {p['text']}; border-bottom: 2px solid {p['primary']}; }}
QTabBar::tab:hover {{ color: {p['text']}; }}

/* keyboard focus: a 2 px ring. The padding shrinks by 1 px so nothing moves. Buttons only take focus with the
   Tab key (core.widgets.tab_focus), so the ring never lingers after a mouse click. */
QPushButton:focus, QPushButton[role="ghost"]:focus, QPushButton[role="danger"]:focus {{
    border: 2px solid {p['text']}; padding: 5px 13px; }}
QPushButton[role="primary"]:focus {{ border: 2px solid {p['text']}; padding: 5px 17px; }}
QPushButton[role="icon"]:focus {{ border: 2px solid {p['text']}; padding: 5px 9px; }}
QPushButton[role="segment"]:focus {{ border: 2px solid {p['text']}; padding: 5px 15px; }}
QPushButton[role="segment"][pos="last"]:focus {{ border: 2px solid {p['text']}; padding: 5px 15px 5px 14px; }}
QPushButton[nav="true"]:focus {{ border: 2px solid {p['primary']}; padding: 7px 10px; }}
QToolButton[navmenu="true"]:focus {{ border: 2px solid {p['primary']}; padding: 1px; }}
QCheckBox:focus {{ border: 1px solid {p['text']}; }}
QTableView:focus, QTreeView:focus, QListView:focus {{ border: 1px solid {p['primary']}; }}
QTabBar::tab:selected:focus {{ background: {p['hover']}; }}

/* bottom bar, menus, splitters */
QFrame#BottomBar {{ background: {p['surface']}; border-top: 1px solid {p['line']}; }}
QFrame#Drawer {{ background: {p['surface']}; border-top: 1px solid {p['line']}; }}
QPlainTextEdit#Log {{ font-family: {MONO}; font-size: 9pt;
    background: {p['background']}; }}
QMenu {{ background: {p['raised']}; border: 1px solid {p['border']}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 4px; }}
QMenu::item:selected {{ background: {p['selection']}; }}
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


def _draw_icon(size: int) -> QImage:
    """App icon: dark disc, primary-coloured ring, a note (same design as the old Audio Tagger icon)."""
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 256.0, size / 256.0)
    p.setPen(Qt.PenStyle.NoPen)
    dark, ring, note = QColor(mix(P['background'], P['text'], 0.06)), QColor(P['primary']), QColor(P['text'])
    p.setBrush(QBrush(dark)); p.drawEllipse(QRectF(4, 4, 248, 248))
    p.setBrush(QBrush(ring)); p.drawEllipse(QRectF(29, 29, 198, 198))
    p.setBrush(QBrush(dark)); p.drawEllipse(QRectF(48, 48, 160, 160))
    p.setBrush(QBrush(note))
    p.drawRect(QRectF(133, 67, 15, 98))
    p.drawPolygon(QPolygonF([QPointF(133, 67), QPointF(191, 84), QPointF(191, 108), QPointF(133, 90)]))
    p.drawEllipse(QRectF(95, 146, 53, 36))
    p.end()
    return image


@cache
def app_icon() -> QIcon:
    """Drawn once, then reused (it is asked for several times while the window starts)."""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(QPixmap.fromImage(_draw_icon(size)))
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
                if not _draw_icon(size * scale).save(str(iconset / name), 'PNG'):
                    return False
        result = subprocess.run(['iconutil', '-c', 'icns', str(iconset), '-o', str(path)], capture_output=True)
        return result.returncode == 0
