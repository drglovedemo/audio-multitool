"""The small window beside Windows' own page: Windows lets only the person choose, type by type, and this counts along. It asks Windows once a second
which types open with the app, takes no focus, stays beside the page where there is room, and closes by itself once all of them do. Windows only."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QPixmap
from PySide6.QtWidgets import QDialog, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget

from core import applog, icons, theme
from core.widgets import button, keep_until_closed, label, set_role

from .. import fileassoc
from . import standard, texts, windows

ASK_MS = 1000                       # Windows answers in about 10 ms
LOOK_MS, LOOK_FOR_S = 250, 15       # Windows' page takes a moment to open: until it is seen, or for so long
CLOSES_MS = 1800                    # "Done" can be read before it goes
GAP = 12
COLUMNS = 4
SIGN = 16


class _Type(QWidget):
    """One type: its name, and a check mark once it is done. The room for the mark is there from the start."""

    def __init__(self, extension: str):
        super().__init__()
        self.name, self.done = standard.name(extension), None      # None: nothing is shown yet
        line = QHBoxLayout(self)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(6)
        self.sign = QLabel()
        self.sign.setFixedSize(SIGN, SIGN)
        line.addWidget(self.sign)
        self.words = label(self.name)
        line.addWidget(self.words, 1)
        theme.bind(self.sign, self._paint)
        self.show_done(False)

    def show_done(self, done: bool):
        if done != self.done:
            self.done = done
            set_role(self.words, 'strong' if done else 'dim')
            self.setAccessibleName((texts.TYPE_DONE if done else texts.TYPE_OPEN).format(name=self.name))
            self._paint()

    def _paint(self):
        self.sign.setPixmap(icons.line_icon('check', theme.PALETTE['text'], SIGN) if self.done else QPixmap())


class Beside(QDialog):
    def __init__(self, parent: QWidget | None = None, *, ask=standard.now, page=windows.settings_window, open_page=None):
        super().__init__(parent)
        self._ask, self._page = ask, page
        self._open_page = open_page or fileassoc.open_default_apps
        self.setWindowTitle(texts.TITLE)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        column = QVBoxLayout(self)
        column.setContentsMargins(20, 16, 20, 16)
        column.setSpacing(12)
        self.count = label('', 'title')
        column.addWidget(self.count)
        self.bar = QProgressBar()
        self.bar.setProperty('role', 'thin')
        self.bar.setTextVisible(False)
        self.bar.setAccessibleName(texts.TITLE)
        column.addWidget(self.bar)
        self.how = label(texts.HOW, wrap=True)
        column.addWidget(self.how)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        self.types = {extension: _Type(extension) for extension in standard.types()}
        for number, kind in enumerate(self.types.values()):
            grid.addWidget(kind, number // COLUMNS, number % COLUMNS)
        column.addLayout(grid)
        foot = QHBoxLayout()
        self.again = button(texts.BUTTON_AGAIN, self.open_page)
        self.again.setAutoDefault(False)
        foot.addWidget(self.again)
        foot.addStretch()
        self.close_key = button(texts.BUTTON_CLOSE, self.close)
        self.close_key.setAutoDefault(False)
        foot.addWidget(self.close_key)
        column.addLayout(foot)
        self.setFixedWidth(400)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.asks = QTimer(self, interval=ASK_MS, timeout=self.refresh)
        self.looks = QTimer(self, interval=LOOK_MS, timeout=self._stand_beside)
        self._looks_left = 0
        self._said = None
        self.refresh()

    def open_page(self):
        self._open_page()
        self._looks_left = LOOK_FOR_S * 1000 // LOOK_MS
        self.looks.start()

    def begin(self):
        self.ensurePolished()               # the fonts first: they decide where the words wrap
        self.setFixedHeight(self.layout().totalHeightForWidth(self.width()))
        self.setFocus()                     # not on a button: nobody chose one
        self._to(None)
        self.show()
        self.asks.start()
        self.open_page()

    def refresh(self):
        try:
            now = self._ask()
        except OSError as error:
            applog.write(f'Windows did not say which app opens audio files: {error}')
            return
        if now == self._said:
            return
        self._said = now
        for extension, kind in self.types.items():
            kind.show_done(extension in now.ours)
        self.count.setText(texts.COUNT.format(done=len(now.ours), all=len(self.types)))
        self.bar.setRange(0, len(self.types))
        self.bar.setValue(len(now.ours))
        if now.all:
            self.how.setText(texts.DONE)
            self.asks.stop()
            QTimer.singleShot(CLOSES_MS, self, self.close)

    # ----- its place -----
    def _stand_beside(self):
        """Once, when Windows' page is there; whoever moves the window afterwards has it where they want it."""
        self._looks_left -= 1
        found = self._page()
        if found is not None:
            self._to(found)
        if found is not None or self._looks_left <= 0:
            self.looks.stop()

    def _to(self, page):
        screens = QGuiApplication.screens()
        rect = screen = None
        if page is not None:
            for each in screens:
                rect = on_screen(page, each.geometry(), each.devicePixelRatio())
                if rect is not None:
                    screen = each
                    break
        screen = screen or self.screen() or screens[0]
        self.move(beside(self.frameGeometry().size(), rect, screen.availableGeometry()))

    def closeEvent(self, event):        # noqa: N802 (Qt's name)
        self.asks.stop()
        self.looks.stop()
        super().closeEvent(event)


def on_screen(edges: tuple[int, int, int, int], screen: QRect, scale: float) -> QRect | None:
    """A window's edges in the screen's own pixels as Qt counts them, when its middle is on this screen. (Qt keeps a screen's corner and divides what
    lies on it by its scale.)"""
    left, top, right, bottom = edges
    place = QRect(screen.x() + round((left - screen.x()) / scale), screen.y() + round((top - screen.y()) / scale), round((right - left) / scale),
                  round((bottom - top) / scale))
    return place if screen.contains(place.center()) else None


def beside(size: QSize, page: QRect | None, room: QRect) -> QPoint:
    """Where a window of ``size`` stands in ``room``: right of ``page``, left of it, or in the corner at the bottom right."""
    right, bottom = room.x() + room.width(), room.y() + room.height()
    corner = QPoint(max(room.x(), right - size.width() - GAP), max(room.y(), bottom - size.height() - GAP))
    if page is None:
        return corner
    top = min(max(room.y(), page.y()), corner.y())
    if page.x() + page.width() + GAP + size.width() <= right:
        return QPoint(page.x() + page.width() + GAP, top)
    if page.x() - GAP - size.width() >= room.x():
        return QPoint(page.x() - GAP - size.width(), top)
    return corner


_open: Beside | None = None


def show(parent: QWidget | None = None) -> Beside:
    """Windows' page and the window beside it; one of them at a time."""
    global _open
    if _open is not None:
        _open.close()
    _open = made = Beside(parent)
    keep_until_closed(made)

    def gone(*_):
        global _open
        if _open is made:
            _open = None
    made.finished.connect(gone)
    made.begin()
    return made
