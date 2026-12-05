"""Navy / teal dark theme (colours from the original Audio Tagger) and the app icon."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QImage, QPainter, QPixmap, QPolygonF

BACK = '#12161e'
PANEL = '#1a202b'
INPUT = '#232b39'
BORDER = '#364253'
TEXT = '#eaf0f8'
DIM = '#9daec3'
SELECT = '#27536d'
TEAL = '#61d2be'
TEAL_HOVER = '#8be5d3'
CHANGED = '#5c4812'          # unsaved rows (amber)
CHANGED_SELECT = '#967319'
ERROR = '#e5737a'
OK = TEAL

QSS = f"""
* {{ font-family: 'Segoe UI'; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QWidget#Page, QDialog {{ background: {BACK}; }}
QWidget {{ background: transparent; }}
QToolTip {{ background: {PANEL}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px; }}
QLabel[role="title"] {{ font-size: 20pt; font-weight: 600; }}
QLabel[role="heading"] {{ color: {DIM}; font-weight: 600; letter-spacing: 1px; }}
QLabel[role="dim"] {{ color: {DIM}; }}
QLabel[role="error"] {{ color: {ERROR}; }}
QLabel[role="ok"] {{ color: {TEAL}; }}
QFrame[role="panel"] {{ background: {PANEL}; border-radius: 9px; }}
QTabWidget::pane {{ border: none; background: {BACK}; }}
QTabBar::tab {{ background: {PANEL}; color: {DIM}; padding: 9px 18px; margin-right: 2px;
               border-top-left-radius: 6px; border-top-right-radius: 6px; }}
QTabBar::tab:selected {{ background: {INPUT}; color: {TEXT}; border-bottom: 2px solid {TEAL}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QPushButton {{ background: {INPUT}; border: 1px solid {BORDER}; border-radius: 5px; padding: 7px 14px; }}
QPushButton:hover {{ background: {BORDER}; }}
QPushButton:disabled {{ color: #5d6b7e; background: {PANEL}; }}
QPushButton:checked {{ background: #286e64; border-color: {TEAL}; }}
QPushButton[role="primary"] {{ background: {TEAL}; color: {BACK}; border: none; font-weight: 600; }}
QPushButton[role="primary"]:hover {{ background: {TEAL_HOVER}; }}
QPushButton[role="primary"]:disabled {{ background: #3b6f67; color: {PANEL}; }}
QPushButton[role="danger"]:hover {{ background: #6b2a30; }}
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTimeEdit {{
    background: {INPUT}; border: 1px solid {BORDER}; border-radius: 4px; padding: 5px;
    selection-background-color: {SELECT}; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{ color: #5d6b7e; background: {PANEL}; }}
QComboBox QAbstractItemView {{ background: {INPUT}; border: 1px solid {BORDER}; selection-background-color: {SELECT}; }}
QCheckBox, QRadioButton {{ spacing: 7px; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 15px; height: 15px; }}
QCheckBox::indicator, QRadioButton::indicator {{ background: {INPUT}; border: 1px solid #5d6b7e; }}
QCheckBox::indicator {{ border-radius: 3px; }}
QRadioButton::indicator {{ border-radius: 9px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {TEAL}; }}
QCheckBox::indicator:checked {{ background: {TEAL}; border-color: {TEAL}; }}
QRadioButton::indicator:checked {{ background: {TEAL}; border: 4px solid {INPUT}; outline: none; }}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{ background: {PANEL}; border-color: {BORDER}; }}
QTableView, QTreeView, QListView, QTreeWidget, QTableWidget {{
    background: {BACK}; alternate-background-color: #161c26; border: 1px solid {BORDER}; border-radius: 4px;
    gridline-color: {BORDER}; selection-background-color: {SELECT}; selection-color: white; }}
QHeaderView::section {{ background: {PANEL}; color: {TEXT}; border: none; border-right: 1px solid {BORDER};
                        padding: 6px; font-weight: 600; }}
QProgressBar {{ background: {INPUT}; border: 1px solid {BORDER}; border-radius: 4px; text-align: center; height: 16px; }}
QProgressBar::chunk {{ background: {TEAL}; border-radius: 3px; }}
QScrollBar:vertical {{ background: {BACK}; width: 12px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 5px; min-height: 24px; }}
QScrollBar:horizontal {{ background: {BACK}; height: 12px; }}
QScrollBar::handle:horizontal {{ background: {BORDER}; border-radius: 5px; min-width: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QGroupBox {{ border: 1px solid {BORDER}; border-radius: 6px; margin-top: 14px; padding: 10px 8px 8px 8px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; color: {DIM}; }}
QSplitter::handle {{ background: {BORDER}; }}
QMenu {{ background: {PANEL}; border: 1px solid {BORDER}; }}
QMenu::item:selected {{ background: {SELECT}; }}
QStatusBar {{ background: {PANEL}; color: {DIM}; }}
"""


def _draw_icon(size: int) -> QImage:
    """The Audio Tagger icon: navy disc, teal ring, white note."""
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 256.0, size / 256.0)
    p.setPen(Qt.PenStyle.NoPen)
    navy, teal, white = QColor(22, 29, 41), QColor(97, 210, 190), QColor(234, 240, 248)
    p.setBrush(QBrush(navy)); p.drawEllipse(QRectF(4, 4, 248, 248))
    p.setBrush(QBrush(teal)); p.drawEllipse(QRectF(29, 29, 198, 198))
    p.setBrush(QBrush(navy)); p.drawEllipse(QRectF(48, 48, 160, 160))
    p.setBrush(QBrush(white))
    p.drawRect(QRectF(133, 67, 15, 98))
    p.drawPolygon(QPolygonF([QPointF(133, 67), QPointF(191, 84), QPointF(191, 108), QPointF(133, 90)]))
    p.drawEllipse(QRectF(95, 146, 53, 36))
    p.end()
    return image


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(QPixmap.fromImage(_draw_icon(size)))
    return icon


def save_ico(path) -> bool:
    """Write a multi-size .ico (used by the desktop shortcut)."""
    return _draw_icon(256).save(str(path), 'ICO')
