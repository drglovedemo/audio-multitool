"""The window's guided tours: which there are, starting one, and putting the window back when it is over (``Context.tours``)."""
from __future__ import annotations

import traceback

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Signal
from PySide6.QtWidgets import QApplication, QWidget
from shiboken6 import isValid

from core import language

from .. import texts as app_texts
from ..parts import ask

APP = 'app'                     # the key of the tour of the whole app; a tool's own tour goes by the tool's id


class Tours(QObject):
    over = Signal()                 # no tour runs any more

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.guide = None               # the tour that runs
        self._outer = None              # the app's tour, waiting while a tool's own tour, offered on its card, runs
        self._before = None             # (page, Activity open, what had the keyboard) when the first one began

    # ----- which there are -----
    def names(self) -> list[tuple[str, str]]:
        """(key, name) of every tour, the app's first."""
        from . import texts
        return [(APP, texts.APP_NAME), *((spec.id, spec.tour_name) for spec in self.window.tool_specs() if spec.tour_name)]

    @property
    def running(self) -> bool:
        return self.guide is not None

    # ----- starting -----
    def start(self, key: str = APP, *, restart: bool = False):
        """Somebody pressed a button for this tour. ``restart``: they were told already that a new language needs one."""
        window = self.window
        if self.running or key not in dict(self.names()):
            return
        if language.current() != window.built_language:      # the window still speaks the old language: the tour's words would not match
            name = language.LANGUAGES[language.current()]
            if restart or ask(window, app_texts.RESTART_TOUR_TITLE, app_texts.RESTART_TOUR.format(language=name), default_no=False):
                window.restart_app(tour=key)
            return
        window.build_all()
        self._before = (window.tabs.currentIndex(), window._drawer_open, window.focusWidget())
        if self._begin(key):
            window.tabs.changed.connect(self._page_changed)
            window.installEventFilter(self)
        else:
            self._before = None

    def _begin(self, key: str) -> bool:
        from .guide import Guide
        window = self.window
        try:
            tour = self._tour(key)
            if tour.begin is not None:
                tour.begin()
        except Exception:
            window.sink.write(f'The tour could not start:\n{traceback.format_exc()}')
            window.bottom_bar.show_message(app_texts.TOUR_FAILED, error=True)
            return False
        names = dict(self.names())
        self.guide = guide = Guide(window.centralWidget(), tour, self._go, free=self._window_buttons, log=window.sink.write,
                                   offer_name=lambda other: names.get(other, ''))
        guide.ended.connect(self._ended)
        guide.offered.connect(self._offered)
        guide.start()
        return True

    def _tour(self, key: str):
        from dataclasses import replace

        from . import general
        if key == APP:
            return general.app_tour(self.window, self._open_activity)
        spec = next(spec for spec in self.window.tool_specs() if spec.id == key)
        page = self.window.tool_page(key)
        if page is None:
            raise RuntimeError(f'{spec.title} did not load')
        tour = general.tool_module(spec).tour(page)
        return replace(tour, steps=[replace(step, page=step.page or key) for step in tour.steps])

    # ----- while it runs -----
    def _go(self, page: str):
        """Open a page, unless it is open (Settings would go back to its overview)."""
        window = self.window
        wanted = window.settings_page if page == 'settings' else window.tool_widget(page)
        if wanted is not None and window.tabs.currentWidget() is not wanted:
            window.show_tool(page)

    def _open_activity(self, wanted: bool):
        if (wanted or self._before[1]) != self.window._drawer_open:
            self.window.toggle_drawer()

    def _window_buttons(self) -> QRect:
        """Minimize, maximize and close, with the strip to drag the window by: they work during a tour too."""
        bar, area = self.window.title_bar, self.window.centralWidget()
        return QRect(bar.mapTo(area, QPoint(0, 0)), bar.size()) if bar.isVisibleTo(area) else QRect()

    def _offered(self, key: str):
        """The button on a card: that tour now, then this one goes on after the step that offered it."""
        outer, self.guide = self.guide, None
        outer.set_shown(False)
        if self._begin(key):
            self._outer = outer
        else:
            self.guide = outer
            outer.set_shown(True)

    def _page_changed(self, _index: int):
        """Something other than the tour opened a page, e.g. a song from Explorer: that is what the person wants to see now."""
        if self.guide is not None and not self.guide.moving:
            self.close(stay=True)

    def eventFilter(self, _window, event):      # noqa: N802 (Qt's name)
        if event.type() == QEvent.Type.Hide and not event.spontaneous():        # closed, or into the tray
            self.close()
        return False

    # ----- the end -----
    def _ended(self, finished: bool):
        outer, self._outer = self._outer, None
        if finished and outer is not None:
            self.guide.finish()
            self.guide = outer
            outer.set_shown(True)
            outer.next()
            return
        self._outer = outer
        self.close()

    def close(self, stay: bool = False):
        """End every tour that is open and put the window back as it was (``stay``: but not the page)."""
        guides, before = [guide for guide in (self.guide, self._outer) if guide is not None], self._before
        if not guides:
            return
        window = self.window
        window.tabs.changed.disconnect(self._page_changed)
        window.removeEventFilter(self)
        self.guide = self._outer = None
        page, activity, focus = before
        if window._drawer_open != activity:
            window.toggle_drawer()              # while the card still has the keyboard: Activity gives it back there
        for guide in guides:
            guide.finish()
        self._before = None
        if not stay:
            window.tabs.setCurrentIndex(page) if window.tabs.currentIndex() != page else None
            if isinstance(focus, QWidget) and isValid(focus) and focus.isVisible():
                focus.setFocus()
            elif isinstance(QApplication.focusWidget(), QWidget):
                window.setFocus()
        self.over.emit()
