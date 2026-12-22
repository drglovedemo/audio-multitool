"""Where the main window opens (v.8.10.0): at the size and place it had, maximized or not, on the tool page it showed, and
how tall Activity was dragged.

Saved in settings.json (``window``) each time the window closes or hides in the tray; read once, before the window is
shown, so nothing moves on screen and start-up costs nothing. A saved place is only used while its title strip is on a
connected screen, and it is moved and shrunk to fit that screen (a monitor unplugged, another scaling); otherwise the
window opens as on the first start. Fullscreen is never saved: the window behind it is.
"""
from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QMainWindow

SETTING = 'window'
STRIP = 32                  # px at the top of the window that can be dragged …
GRIP = 120                  # … of which at least this much must be on one screen
OFF_SCREEN = -20_000        # Windows parks a minimized window at -32000


def read(saved) -> QRect | None:
    """The saved rectangle, or None when there is none (or the file holds something else there)."""
    try:
        rect = QRect(*(int(saved[key]) for key in ('x', 'y', 'width', 'height')))
    except (TypeError, KeyError, ValueError, OverflowError):
        return None
    return rect if rect.width() > 0 and rect.height() > 0 else None


def screens() -> list[QRect]:
    """The room each connected screen has for windows (without the taskbar or menu bar)."""
    return [screen.availableGeometry() for screen in QGuiApplication.screens()]


def fit(rect: QRect, screens: list[QRect], minimum: tuple[int, int]) -> QRect | None:
    """``rect`` inside the screen that shows most of its title strip (``screens``: the room each has for windows), or
    None when no screen shows enough of it to drag the window by. Never smaller than ``minimum``."""
    strip = QRect(rect.x(), rect.y(), rect.width(), STRIP)

    def shown(screen):
        part = strip.intersected(screen)
        return part.width() * part.height() if part.width() >= GRIP else 0
    screen = max(screens, key=shown, default=None)
    if screen is None or not shown(screen):
        return None
    width = max(minimum[0], min(rect.width(), screen.width()))
    height = max(minimum[1], min(rect.height(), screen.height()))
    x = max(screen.x(), min(rect.x(), screen.x() + screen.width() - width))
    y = max(screen.y(), min(rect.y(), screen.y() + screen.height() - height))
    return QRect(x, y, width, height)


def last_page(settings) -> str | None:
    """The tool page (its id) that was open last."""
    page = (settings.get(SETTING) or {}).get('page') if isinstance(settings.get(SETTING), dict) else None
    return page if isinstance(page, str) else None


class Placement:
    """Puts the window back where it was and remembers where it is."""

    def __init__(self, window: QMainWindow, settings, minimum: tuple[int, int]):
        self.window, self.settings, self.minimum = window, settings, minimum
        saved = settings.get(SETTING)
        height = saved.get('activity') if isinstance(saved, dict) else None
        self.activity: int | None = height if type(height) is int and height > 0 else None      # None: never dragged
        self._asked: QRect | None = None        # the saved place, and the one the window really got for it:
        self._got: QRect | None = None          # while it is still there, the saved one stays as it is (see save)

    def restore(self):
        """Before the window is shown."""
        saved = self.settings.get(SETTING)
        rect = read(saved)
        if rect is None:
            return
        place = fit(rect, screens(), self.minimum)
        if place is not None:
            self.window.setGeometry(place)
        self._asked = rect
        if saved.get('maximized') is True:
            self.window.setWindowState(self.window.windowState() | Qt.WindowState.WindowMaximized)

    def settled(self):
        """The window is up and still: note the place it really got."""
        if self._asked is not None and self._got is None:
            self._got = self._normal()

    def _normal(self) -> QRect | None:
        """The window's place when it is neither maximized, minimized nor fullscreen."""
        special = (Qt.WindowState.WindowMaximized | Qt.WindowState.WindowMinimized | Qt.WindowState.WindowFullScreen)
        rect = self.window.normalGeometry() if self.window.windowState() & special else self.window.geometry()
        return rect if rect.isValid() and min(rect.x(), rect.y()) > OFF_SCREEN else None

    def save(self, page: str | None, maximized: bool):
        """Remember the window as it is now. A window nobody moved keeps the place saved before: a monitor that is
        unplugged today gets its window back tomorrow, and rounding (scaling, the window's own frame) never adds up."""
        rect = self._normal()
        if self._asked is not None and (rect is None or self._got is None or rect == self._got):
            rect = self._asked
        if rect is None:
            return
        now = {'x': rect.x(), 'y': rect.y(), 'width': rect.width(), 'height': rect.height(), 'maximized': maximized,
               'page': page}
        if self.activity is not None:
            now['activity'] = self.activity
        if now != self.settings.get(SETTING):
            self.settings.set(SETTING, now)
