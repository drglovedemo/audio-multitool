"""The Find box over the Library's list and the chooser beside it (v.8.10.0, Ctrl+F): which songs are shown.

Finding only hides rows (``TrackModel.show_only``). What cannot be seen is never selected, removed, renamed or exported;
only Save all changes also saves hidden songs, and its button says how many. A song edited so that it no longer matches
stays in sight until the next search.
"""
from __future__ import annotations

import unicodedata

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLineEdit, QWidget

from core.widgets import add_shortcut, button, set_icon

from . import logic, texts

KINDS = ('all', 'unsaved', 'no_cover', 'no_artist', 'no_album')
TYPING_MS = 150             # the list follows this long after the last letter
BOX_WIDTH = 200             # px


def folded(text: str) -> str:
    """Letters as they are compared: small, without accents."""
    letters = unicodedata.normalize('NFKD', text.casefold())
    return ''.join(c for c in letters if not unicodedata.combining(c))


def matches(track: logic.Track, words: list[str], kind: str) -> bool:
    """Is this song one of the ``kind`` asked for, and is every word (``folded``) in its title, artist, album or file
    name?"""
    current = track.current
    if kind == 'unsaved' and not track.changed or kind == 'no_cover' and logic.has_cover(track) \
            or kind == 'no_artist' and (current.get('artist') or '').strip() \
            or kind == 'no_album' and (current.get('album') or '').strip():
        return False
    if not words:
        return True
    text = folded('\n'.join([track.path.name, *(current.get(key) or '' for key in ('title', 'artist', 'album',
                                                                                    'album_artist'))]))
    return all(word in text for word in words)


class FindBar(QWidget):
    """The box, the chooser and the button that ends finding. ``changed``: look again, ``asked()`` says for what."""
    changed = Signal()
    to_list = Signal()

    def __init__(self, view):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.box = QLineEdit()
        self.box.setPlaceholderText(texts.FIND_PLACEHOLDER)
        self.box.setAccessibleName(texts.FIND)
        self.box.setToolTip(texts.FIND_TIP)
        self.box.setFixedWidth(BOX_WIDTH)
        row.addWidget(self.box)
        self.kind = QComboBox()
        self.kind.setAccessibleName(texts.FIND_KIND)
        self.kind.setToolTip(texts.FIND_KIND)
        for key in KINDS:
            self.kind.addItem(texts.FIND_KINDS[key], key)
        row.addWidget(self.kind)
        self.close_button = button('', self.clear, 'icon', texts.FIND_CLOSE)
        set_icon(self.close_button, 'close')
        self.close_button.setAccessibleName(texts.FIND_CLOSE)
        self.close_button.setVisible(False)
        row.addWidget(self.close_button)

        self._typing = QTimer(self, singleShot=True, interval=TYPING_MS)
        self._typing.timeout.connect(self.changed)
        self.box.textChanged.connect(lambda text: self._typing.start() if text else self._now())
        self.box.returnPressed.connect(self._go)
        self.kind.currentIndexChanged.connect(lambda _index: self._now())
        for keys, slot, what in (('Down', self._go, texts.FIND_TO_LIST), ('Escape', self._escape, texts.FIND_CLOSE)):
            add_shortcut(self.box, keys, slot, what=what).setContext(Qt.ShortcutContext.WidgetShortcut)
        self._view_escape = add_shortcut(view, 'Escape', self.clear, what=texts.FIND_CLOSE)
        self._view_escape.setContext(Qt.ShortcutContext.WidgetShortcut)
        self._view_escape.setEnabled(False)

    def asked(self) -> tuple[list[str], str]:
        """(the words, the kind of songs)."""
        return folded(self.box.text()).split(), self.kind.currentData()

    @property
    def asks(self) -> bool:
        words, kind = self.asked()
        return bool(words) or kind != 'all'

    def show_state(self, finding: bool):
        self.close_button.setVisible(finding)
        self._view_escape.setEnabled(finding)

    def _now(self):
        self._typing.stop()
        self.changed.emit()

    def _go(self):
        """Enter or Down: on to the songs found."""
        self._now()
        self.to_list.emit()

    def _escape(self):
        if self.asks:
            self.clear()
        else:
            self.to_list.emit()

    def clear(self):
        """Every song again."""
        for widget in (self.box, self.kind):
            blocked = widget.blockSignals(True)
            if widget is self.box:
                self.box.clear()
            else:
                self.kind.setCurrentIndex(0)
            widget.blockSignals(blocked)
        self._now()
