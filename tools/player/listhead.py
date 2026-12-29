"""The line above the Player's list (v.8.20.0): the search bar, what plays next, the way back to the playing song, and how long
the list is.

"Next" is ``Queue.upcoming()``, the very song the engine is told about, so it is right with shuffle and repeat too. The page
calls ``refresh`` after everything that changes the list or what plays; the position only moves the time left.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QWidget

from core import theme
from core.folders import songs_text
from core.widgets import add_shortcut, button, label, set_icon, shortcut_text

from . import logic, texts
from .nowplaying import LinesLabel

GO_KEYS = 'Ctrl+L'
SEARCH_SHARE = 0.4              # of the line: the search bar, between the two widths below
SEARCH_LEAST, SEARCH_MOST = 200, 340    # px
SEARCH_ROOM = 330               # px: what a search and its "2 of 13 songs" need; with less the bar takes the whole line
NEXT_LEAST = 150                # px: "Next: …" keeps this much; the times give way first
GAP = 12
KEY = 28                        # px: the two small buttons


class ListHead(QWidget):
    def __init__(self, tab, finder, follower):
        super().__init__()
        self.tab, self.finder = tab, finder
        self._after = None              # seconds of the songs after the one playing; None: there is no time left to tell
        self._total = ''
        self._left = ''
        self.setFixedHeight(theme.SEARCH_HEIGHT)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(GAP)
        row.addWidget(finder)
        self.next_label = LinesLabel('dim', 1, '', Qt.AlignmentFlag.AlignLeft)
        self.next_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.next_label, 1)
        self.go_button = button('', follower.go, 'icon', texts.GO_TO_PLAYING)
        set_icon(self.go_button, 'locate')
        self.go_button.setAccessibleName(texts.GO_TO_PLAYING)
        self._away, self._can = False, False
        self.go_button.setVisible(False)
        row.addWidget(self.go_button)
        add_shortcut(tab, GO_KEYS, follower.go, what=texts.GO_TO_PLAYING)
        self.go_button.setToolTip(f'{texts.GO_TO_PLAYING} ({shortcut_text(GO_KEYS)})')
        self.times = label('', 'clock')
        self.times.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.times)
        self.tall_button = button('', tab.toggle_tall_list, 'icon')
        for small in (self.go_button, self.tall_button):
            small.setFixedSize(KEY, KEY)
        row.addWidget(self.tall_button)
        follower.away.connect(self._show_go)
        tab.position_shown.connect(self.show_position)
        self._place = 0.0

    def show_tall(self, tall: bool, can: bool):
        """The button that hides the cover for a taller list, or brings it back (``can``: this layout has it over the list)."""
        self._can = can
        words = texts.SHOW_COVER if tall else texts.TALL_LIST
        set_icon(self.tall_button, 'cover_back' if tall else 'taller')
        self.tall_button.setAccessibleName(words)
        self.tall_button.setToolTip(texts.SHOW_COVER_TIP if tall else texts.TALL_LIST_TIP)
        self._arrange()

    def _show_go(self, away: bool):
        self._away = away
        self._arrange()

    # ----- what it says -----
    def refresh(self):
        """The list, or what plays, may have changed."""
        queue = self.tab.queue
        current, after = queue.current, queue.upcoming()
        if current is None:
            words = ''
        elif after is None:
            words = texts.NEXT_NONE
        elif after is current:
            words = texts.NEXT_AGAIN
        else:
            words = texts.NEXT.format(title=' · '.join(part for part in (after.title, after.artist) if part))
        if words != self.next_label.full_text():
            self.next_label.set_full_text(words)
            self.next_label.setAccessibleName(words)
        count = len(queue)
        self._total = f'{songs_text(count)} · {logic.minutes_text(queue.total_length())}' if count else ''
        self._after = queue.still_to_come()
        self._write()

    def show_position(self, seconds: float):
        self._place = seconds
        if self._after is not None:
            self._write()

    def _write(self):
        current = self.tab.queue.current
        left = ''
        if self._after is not None and current is not None:
            seconds = self._after + max(0.0, (current.length or 0) - self._place)
            left = texts.TIME_LEFT.format(time=logic.minutes_text(seconds))
        if (left, self._total) != (self._left, self.times.property('total')):
            self._left = left
            self.times.setProperty('total', self._total)
            self._arrange()

    # ----- room -----
    def resizeEvent(self, event):       # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self._arrange()

    def _arrange(self):
        """The search bar's width, and as much of the times as leaves "Next: …" readable."""
        width = self.width()
        bar = int(min(max(width * SEARCH_SHARE, SEARCH_LEAST), SEARCH_MOST))
        whole = self.finder.finding and bar < SEARCH_ROOM
        self.finder.setFixedWidth(width if whole else bar)
        self.next_label.setVisible(not whole)
        room = self.go_button.sizePolicy()
        room.setRetainSizeWhenHidden(not whole)     # the words beside it do not jump when it comes
        self.go_button.setSizePolicy(room)
        self.go_button.setVisible(self._away and not whole)
        self.tall_button.setVisible(self._can and not whole)
        metrics = self.times.fontMetrics()
        room = width - bar - NEXT_LEAST - KEY - 3 * GAP
        room -= (KEY + GAP) if self._can else 0
        words = ''
        for words in (' · '.join(part for part in (self._total, self._left) if part), self._left or self._total, ''):
            if metrics.horizontalAdvance(words) + 2 <= room:
                break
        self.times.setText(words)
        self.times.setToolTip(' · '.join(part for part in (self._total, self._left) if part))
        self.times.setVisible(bool(words) and not whole)

    def finding_changed(self):
        self._arrange()

    def minimumSizeHint(self):          # noqa: N802 (Qt's name)
        size = super().minimumSizeHint()
        size.setWidth(SEARCH_LEAST)     # the line shares what there is; it never makes the page wider
        return size
