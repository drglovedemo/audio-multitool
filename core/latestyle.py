"""Another skin on what is seen first (v.9.1.1): the pages that are not open and the closed parts of this one get theirs right after, one at a time, while nothing else is to do.

Of the window's 1,250 parts about 90 are seen; restyling all before the first picture was most of a switch. ``theme._restyle`` asks ``waiting`` for
the pages that can wait, leaves them out and gives them to ``put_off``. Opening one of them finishes it first, so nobody sees an old look.
Another switch meanwhile starts over; ``finish`` does all that is left at once."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtWidgets import QApplication, QWidget

PAUSE_MS = 15                   # between two pages: clicks and movement go first
FIRST_MS = 60                   # the new look is on the screen before the first of them
LEAST = 20                      # a page with fewer parts is not worth the trouble


def waiting(app) -> list[QWidget]:
    """What is hidden in the visible windows and big enough: pages that are not open, closed sections (each once, not what lies inside another)."""
    found = []
    for window in app.topLevelWidgets():
        if window.isVisible():
            look = [window]
            while look:
                for part in look.pop().children():
                    if isinstance(part, QWidget) and not part.isWindow():
                        if not part.isHidden():
                            look.append(part)
                        elif len(part.findChildren(QWidget)) >= LEAST:
                            found.append(part)
    return found


class _Later(QObject):
    def __init__(self, app, one_page):
        super().__init__(app)
        self.pages: dict[QWidget, dict] = {}        # page -> the palette it still wears
        self.one_page = one_page
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._next)
        self._watched = set()

    def put_off(self, pages, worn: dict):
        self.pages = {page: self.pages.get(page, worn) for page in pages}
        for page in pages:
            if page not in self._watched:
                self._watched.add(page)
                page.installEventFilter(self)
                page.destroyed.connect(lambda *_, page=page: (self._watched.discard(page), self.pages.pop(page, None)))
        if self.pages:
            self.timer.start(FIRST_MS)

    def worn(self, page, otherwise: dict) -> dict:
        return self.pages.get(page, otherwise)

    def eventFilter(self, page, event):     # noqa: N802 (Qt's name)
        if event.type() == QEvent.Type.Show and page in self.pages:
            self._do(page)
        return False

    def _do(self, page):
        worn = self.pages.pop(page, None)
        if worn is not None:
            try:
                self.one_page(page, worn)
            except RuntimeError:            # it is being deleted
                pass

    def _next(self):
        if self.pages:
            self._do(next(iter(self.pages)))
            self.timer.start(PAUSE_MS)

    def finish(self):
        self.timer.stop()
        for page in list(self.pages):
            self._do(page)


_later: dict[str, _Later] = {}


def later(one_page=None) -> _Later | None:
    """The app's own (made with the first switch)."""
    app = QApplication.instance()
    made = _later.get('it')
    try:
        if made is not None and made.parent() is app:
            return made
    except RuntimeError:                    # of an app that is gone
        pass
    if one_page is None or app is None:
        return None
    _later['it'] = _Later(app, one_page)
    return _later['it']


def finish():
    """All that still waits, now."""
    made = later()
    if made is not None:
        made.finish()
