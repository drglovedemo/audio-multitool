"""The Find box of the Player's list (v.8.10.0): Ctrl+F or the ⋯ menu shows it, Esc closes it.

Finding only hides rows. The queue, what plays next and what is saved never change by it, and nothing hidden can be
removed, moved or sent anywhere (``PlayerTab.selected_tracks`` leaves hidden songs out). Folders with a match are open
while finding and go back to how the person had them afterwards.
"""
from __future__ import annotations

from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QWidget

from core.widgets import add_shortcut, button, set_icon

from . import logic, texts
from .listmenu import MOST_SELECTED

KEYS = 'Ctrl+F'
BOX_WIDTH, WIDE_BOX = 92, 200   # px: fits beside the buttons in the smallest window (Spanish), and with room to spare
WIDE_PAGE = 900                 # px: from this page width on there is room


class FindBox(QWidget):
    def __init__(self, tab):
        super().__init__()
        self.tab = tab
        self.shown_ids: set[int] | None = None      # while finding: id() of the songs that match
        self._said = ''
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self.box = QLineEdit()
        self.box.setPlaceholderText(texts.FIND_PLACEHOLDER)
        self.box.setAccessibleName(texts.FIND)
        self.box.setFixedWidth(BOX_WIDTH)
        self.box.textChanged.connect(self._typed)
        self.box.returnPressed.connect(self.play_first)
        row.addWidget(self.box)
        self.close_button = button('', self.close_box, 'icon', texts.FIND_CLOSE)
        set_icon(self.close_button, 'close')
        self.close_button.setAccessibleName(texts.FIND_CLOSE)
        row.addWidget(self.close_button)
        self._escapes = []
        for widget in (self.box, tab.table):
            escape = add_shortcut(widget, 'Escape', self.close_box, what=texts.FIND_CLOSE)
            escape.setContext(Qt.ShortcutContext.WidgetShortcut)
            self._escapes.append(escape)
        down = add_shortcut(self.box, 'Down', self.go_to_list, what=texts.FIND_TO_LIST)
        down.setContext(Qt.ShortcutContext.WidgetShortcut)
        self._show(False)

    @property
    def finding(self) -> bool:
        return self.shown_ids is not None

    def _show(self, on: bool):
        self.setVisible(on)
        for escape in self._escapes:
            escape.setEnabled(on)

    def open(self):
        self.tab.set_list_view()
        self.box.setFixedWidth(WIDE_BOX if self.tab.width() >= WIDE_PAGE else BOX_WIDTH)
        self._show(True)
        self.box.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.box.selectAll()

    def close_box(self):
        self.box.clear()
        self._show(False)
        self.tab.table.setFocus(Qt.FocusReason.OtherFocusReason)

    def _typed(self):
        was, chosen = self.finding, self.tab.selected_tracks()
        self.apply()
        if self.finding:
            count, total = len(self.shown_ids), len(self.tab.queue)
            self._said = (texts.FOUND.format(count=count, total=total) if count
                          else texts.FOUND_NONE.format(text=self.box.text().strip()))
            self.tab._say(self._said)
        elif was:
            self._put_back(chosen)
            if self.tab.status.text() == self._said:
                self.tab._say('')

    # ----- hiding rows -----
    def apply(self):
        """Hide the rows that do not match; called again whenever rows were added, removed or redrawn."""
        words = logic.folded(self.box.text()).split()
        if not words and not self.finding:
            return
        tracks = self.tab.queue.tracks
        self.shown_ids = {id(t) for t in tracks if all(word in t.find_text for word in words)} if words else None
        table = self.tab.table
        table.setUpdatesEnabled(False)
        try:
            with_match = set()                  # id() of the folder rows with a song that is shown
            for track in tracks:
                song = table.song_for(track)
                hide = bool(words) and id(track) not in self.shown_ids
                if song.isHidden() != hide:
                    song.setHidden(hide)
                group = None if hide else song.parent()
                while group is not None and id(group) not in with_match:
                    with_match.add(id(group))
                    group = group.parent()
            for group in self.tab.folder_rows():
                group.setHidden(id(group) not in with_match)
                if words and id(group) in with_match:
                    group.setExpanded(True)
        finally:
            table.setUpdatesEnabled(True)

    def _put_back(self, chosen):
        """Finding is over: the folders as they were, and the ``chosen`` songs still selected and in sight. Only those:
        a selected folder row stood for the songs shown in it, and must not mean all of them now."""
        self.tab.restore_open_folders()
        self.tab.table.clearSelection()
        if len(chosen) <= MOST_SELECTED:
            self.tab.list_menu.select(chosen)

    # ----- from the box to the songs -----
    def _first(self):
        return next((song for song in self.tab.table.songs() if not song.isHidden()), None)

    def play_first(self):
        """Enter in the box plays the first song found."""
        song = self._first() if self.finding else None
        if song is not None:
            self.tab.play_track(song.payload)

    def go_to_list(self):
        """Down in the box: on to the songs found."""
        song = self._first()
        if song is not None:
            flags = QItemSelectionModel.SelectionFlag
            self.tab.table.setCurrentItem(song, 0, flags.ClearAndSelect | flags.Rows)
            self.tab.table.setFocus(Qt.FocusReason.OtherFocusReason)

    def shown(self, songs) -> list:
        """Those of these songs that are not hidden."""
        return songs if self.shown_ids is None else [t for t in songs if id(t) in self.shown_ids]
