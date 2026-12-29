"""The search bar above the Player's list (v.8.11.0; before, a small box that Ctrl+F opened).

Always there in the list view; Ctrl+F goes to it, Esc or its ✕ empties it. Searching only hides rows. The queue, what
plays next and what is saved never change by it, and nothing hidden can be removed, moved or sent anywhere
(``PlayerTab.selected_tracks`` leaves hidden songs out). Folders with a match are open while searching and go back to how
the person had them afterwards. Its look (a pill in every skin) is in ``look.page_sheet``.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QItemSelectionModel, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit

from core import icons, theme
from core.widgets import EmptyHint, add_shortcut, button, label, set_icon, shortcut_text

from . import logic, texts
from .listmenu import MOST_SELECTED

KEYS = 'Ctrl+F'
ICON = 16                       # px: the magnifying glass
MOST_SHOWN = 60                 # characters of what was typed that "No song … matches" repeats


class NoMatch(EmptyHint):
    """The words in the middle of the list when the search hides every song."""

    def __init__(self, view, finder):
        self.finder = finder
        super().__init__(view, '')
        self.setTextFormat(Qt.TextFormat.PlainText)     # it repeats what was typed

    def refresh(self, *_):
        super().refresh()
        nothing = self.finder.finding and not self.finder.shown_ids and self.view.model().rowCount() > 0
        if nothing:
            typed = self.finder.box.text().strip()
            typed = typed if len(typed) <= MOST_SHOWN else typed[:MOST_SHOWN] + '…'
            self.setText(texts.FOUND_NONE.format(text=typed))
        self.setVisible(nothing)


class FindBox(QFrame):
    def __init__(self, tab):
        super().__init__()
        self.tab = tab
        self.shown_ids: set[int] | None = None      # while finding: id() of the songs that match
        self.setObjectName('SearchBar')
        self.setFixedHeight(theme.SEARCH_HEIGHT)
        self.setCursor(Qt.CursorShape.IBeamCursor)  # the whole bar is the box: a click anywhere on it starts typing
        row = QHBoxLayout(self)
        row.setContentsMargins(theme.SEARCH_PAD, 0, theme.SEARCH_PAD_END, 0)
        row.setSpacing(8)
        self.glass = QLabel()
        row.addWidget(self.glass)
        self.box = QLineEdit()
        self.box.setProperty('role', 'search')
        self.box.setPlaceholderText(texts.FIND_PLACEHOLDER)
        self.box.setAccessibleName(texts.FIND)
        self.box.setToolTip(texts.FIND_TIP.format(keys=shortcut_text(KEYS)))
        self.box.textChanged.connect(self._typed)
        self.box.returnPressed.connect(self.play_first)
        self.box.installEventFilter(self)
        row.addWidget(self.box, 1)
        self.count = label('', 'clock')
        row.addWidget(self.count)
        self.clear_button = button('', self.clear, 'icon', texts.FIND_CLEAR)
        self.clear_button.setObjectName('SearchClear')
        self.clear_button.setFixedSize(theme.SEARCH_CLEAR, theme.SEARCH_CLEAR)
        set_icon(self.clear_button, 'close', 14)
        self.clear_button.setAccessibleName(texts.FIND_CLEAR)
        room = self.clear_button.sizePolicy()
        room.setRetainSizeWhenHidden(True)          # what is typed does not move when it comes
        self.clear_button.setSizePolicy(room)
        self.clear_button.setVisible(False)
        row.addWidget(self.clear_button)
        self.no_match = NoMatch(tab.table, self)
        escape = add_shortcut(self.box, 'Escape', self._escape, what=texts.FIND_CLEAR)
        escape.setContext(Qt.ShortcutContext.WidgetShortcut)
        self._list_escape = add_shortcut(tab.table, 'Escape', self.clear, what=texts.FIND_CLEAR)
        self._list_escape.setContext(Qt.ShortcutContext.WidgetShortcut)
        self._list_escape.setEnabled(False)
        down = add_shortcut(self.box, 'Down', self.go_to_list, what=texts.FIND_TO_LIST)
        down.setContext(Qt.ShortcutContext.WidgetShortcut)
        self.retheme()

    @property
    def finding(self) -> bool:
        return self.shown_ids is not None

    def retheme(self):
        self.glass.setPixmap(icons.line_icon('search', theme.PALETTE['muted'], ICON))

    def eventFilter(self, box, event):     # noqa: N802 (Qt's name)
        """The bar shows the focus ring for the box inside it."""
        if event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            self.setProperty('typing', event.type() == QEvent.Type.FocusIn)
            self.style().unpolish(self)
            self.style().polish(self)
        return False

    def mousePressEvent(self, _event):     # noqa: N802 (Qt's name)
        self.box.setFocus(Qt.FocusReason.MouseFocusReason)

    def open(self):
        """Ctrl+F: to the bar (from the big view too), what is in it selected."""
        self.tab.set_list_view()
        self.box.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.box.selectAll()

    def clear(self):
        self.box.clear()

    def _escape(self):
        """Esc in the bar empties it; in an empty bar it goes to the list."""
        if self.box.text():
            self.clear()
        else:
            self.tab.table.setFocus(Qt.FocusReason.OtherFocusReason)

    def _typed(self):
        was, chosen = self.finding, self.tab.selected_tracks()
        self.clear_button.setVisible(bool(self.box.text()))
        self.apply()
        if was and not self.finding:
            self._put_back(chosen)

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
            self._show_count()
            self.tab.list_head.finding_changed()

    def _show_count(self):
        """"2 of 13 songs" in the bar, and the words in the list when there is none."""
        self._list_escape.setEnabled(self.finding)
        self.count.setText(texts.FOUND.format(count=len(self.shown_ids), total=len(self.tab.queue))
                           if self.finding else '')
        self.no_match.refresh()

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
