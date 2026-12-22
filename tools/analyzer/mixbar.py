"""The bar above the BPM & Key list that shows only the songs that mix with one song (v.8.10.0)."""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout

from core.widgets import button, expanding, label, set_role

from . import logic, texts

LONGEST_NAME = 48           # characters of the song's name in the bar


def _short(name: str) -> str:
    """A long name with its middle left out: the end tells versions apart."""
    return name if len(name) <= LONGEST_NAME else f'{name[:LONGEST_NAME - 21]}…{name[-20:]}'


class MixBar(QFrame):
    """Hidden until ``show_for(entry)``. Hides the other rows (and folders left empty) of ``table``; ``result_of(entry)``
    gives a song's result as the page shows it; ``on_change`` is called when other rows are shown."""

    def __init__(self, table, result_of, on_change):
        super().__init__()
        set_role(self, 'panel')
        self.table, self.result_of, self.on_change = table, result_of, on_change
        self.entry = None                   # the song the others must mix with; None: every song is shown
        self._closed = set()                # folders that were closed before (matches must be seen, so they open)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 6, 6, 6)
        row.setSpacing(12)
        self.words = expanding(label('', wrap=True))
        row.addWidget(self.words, 1)
        self.all_button = button(texts.MIX_ALL, self.show_all, None, texts.MIX_ALL_TIP, icon='close')
        row.addWidget(self.all_button)
        self.setVisible(False)

    def hides(self, entry) -> bool:
        return self.entry is not None and self.table.song_for(entry).isHidden()

    def show_for(self, entry):
        if self.entry is None:
            self._closed = {group.folder for group in self.table.groups() if not group.isExpanded()}
        self.entry = entry
        self.refresh()

    def refresh(self):
        """Compare again: after a new analysis, another BPM range or songs taken off the list."""
        if self.entry is None:
            return
        chosen = self.result_of(self.entry) if self.table.song_for(self.entry) else None
        if chosen is None or not logic.can_mix(chosen):
            self.show_all()
            return
        count = 0
        self.table.setUpdatesEnabled(False)
        quiet = self.table.blockSignals(True)       # one ``on_change`` at the end, not one per song taken off the selection
        for song in self.table.songs():
            result = self.result_of(song.payload)
            fits = song.payload is not self.entry and result is not None and logic.mixes(chosen, result)
            count += fits
            self._show(song, fits or song.payload is self.entry)
        for group in self.table.groups():
            some = any(not song.isHidden() for song in group.songs())
            self._show(group, some)
            if some:
                group.setExpanded(True)
        self.table.blockSignals(quiet)
        self.table.setUpdatesEnabled(True)
        words = texts.MIX_BAR if count else texts.MIX_NONE
        self.words.setText(words.format(count=count, name=_short(self.entry.path.name), code=chosen.camelot,
                                        bpm=chosen.bpm_text()))
        self.words.setToolTip(f'{self.entry.path.name}\n{texts.MIX_TIP}')
        self.setVisible(True)
        self.on_change()

    def _show(self, item, shown: bool):
        item.setHidden(not shown)
        if not shown:
            item.setSelected(False)         # Play and Remove never touch a song that can't be seen

    def show_all(self):
        if self.entry is None:
            return
        self.entry = None
        self.table.setUpdatesEnabled(False)
        for item in [*self.table.songs(), *self.table.groups()]:
            item.setHidden(False)
        for group in self.table.groups():
            if group.folder in self._closed:
                group.setExpanded(False)
        self.table.setUpdatesEnabled(True)
        if self.all_button.hasFocus():
            self.table.setFocus()           # the button goes away with the bar
        self.setVisible(False)
        self.on_change()
