"""What is seen of a move: one quiet line in the window (``window.strip``) and the row in Settings, Windows or Mac."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QHBoxLayout, QWidget

from core.widgets import SettingRow, button, footer, label, open_folder, set_role

from ..activity import tell_reader
from ..parts import StatusLabel
from . import place, texts
from .mover import Mover, named


class Strip(QWidget):
    """The place for the line, above the window's bottom bar. Without a line it is not there."""

    def __init__(self):
        super().__init__()
        self.line: Line | None = None
        strip, self.inside = footer()
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(strip)
        self.setVisible(False)

    def show_line(self, line):
        self.clear()
        self.line = line
        self.inside.addWidget(line)
        self.setVisible(True)

    def clear(self):
        line, self.line = self.line, None
        if line is not None:
            self.inside.removeWidget(line)
            line.hide()
            line.deleteLater()
        self.setVisible(False)


class Line(QWidget):
    """Words and at most two buttons. It takes no focus and waits; every button puts it away. ``buttons``: (words, what it does, role)."""

    def __init__(self, strip, words: str, *buttons):
        super().__init__()
        self.strip = strip
        line = QHBoxLayout(self)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(8)
        self.words = label(words, wrap=True)
        line.addWidget(self.words, 1)
        self.buttons = []
        for text, call, role in buttons:
            key = button(text, lambda _=False, call=call: self._press(call), role)
            self.buttons.append(key)
            line.addWidget(key)

    def _press(self, call):
        if self.strip.line is self:
            self.strip.clear()
        if call is not None:
            call()


def show(strip, mover: Mover, kind: str, what) -> Line | None:
    """``Mover.tell``. An offer waits for another time when the place is taken; what has happened is said in any case."""
    close = (texts.BUTTON_CLOSE, None, None)
    if kind == 'offer':
        if strip.line is not None:
            return None
        there = what.kind == 'as new'
        words = named(texts.LINE_THERE, version=what.version) if there else offer_words(mover.copy.folder)
        line = Line(strip, words, (texts.BUTTON_OPEN if there else texts.BUTTON_MOVE, lambda: mover.start(), None), (texts.BUTTON_NOT_NOW, None, None))
        from .mover import SAID_KEY
        mover.ctx.settings.set(SAID_KEY, True)          # once
    elif kind == 'stays':
        line = Line(strip, texts.STAYS.format(reason=what), close)
    elif kind == 'opened':
        folder = Path(what)
        if not mover.offers_removal(folder):
            return None
        line = Line(strip, texts.NOT_NEEDED.format(folder=place.shown(folder)), (named(texts.BUTTON_REMOVE), lambda: mover.remove(folder), None),
                    (texts.BUTTON_KEEP, lambda: mover.keep(folder), None))
    else:
        words, folder = _result(kind, what)
        if not words:
            return None
        if folder is None:
            mover.said.emit(words)
            return None
        line = Line(strip, words, (texts.BUTTON_SHOW, lambda: open_folder(folder, strip.window()), None), close) if folder else Line(strip, words, close)
    strip.show_line(line)
    tell_reader(line.words, line.words.text())
    return line


def offer_words(folder: Path) -> str:
    where = place.shown(folder)
    return named(texts.LINE_OFFER, folder=where) if where else named(texts.LINE_OFFER_NOWHERE)


def _result(kind: str, result) -> tuple[str, Path | str | None]:
    """The sentence, and the folder it is about; None: it needs no line, the bottom bar says it."""
    arrived, where = kind == 'arrived', place.shown(Path(result.folder)) if result.folder else ''
    if result.old == 'gone':
        return named(texts.MOVED if arrived else texts.REMOVED), None
    if result.old == 'unknown':
        return named(texts.MOVED_UNKNOWN), ''
    if result.old == 'nothing':
        return (named(texts.MOVED_AND_NO_OLD) if arrived else ''), None
    others = result.why == 'others'
    words = (texts.KEPT_OTHERS if others else texts.KEPT) if arrived else (texts.REMOVE_OTHERS if others else texts.REMOVE_FAILED)
    return named(words, folder=where), Path(result.folder)


class MoveRow(SettingRow):
    """Settings: only in a copy that is not where programs belong."""

    def __init__(self, mover: Mover):
        self.mover, self.note = mover, StatusLabel()
        self.go = button(texts.BUTTON_MOVE, lambda: mover.start(), None)
        super().__init__(named(texts.ROW), self.note, self.go)
        self.go.setAccessibleName(named(texts.ROW))
        self._problem = ''
        mover.changed.connect(self.refresh)
        mover.failed.connect(self._failed)
        self.refresh()

    def _failed(self, why: str):
        self._problem = why
        self.refresh()

    def shown(self):
        """The page was opened."""
        if self.mover.offered and not self.mover.working:
            self.mover.look_again()
            self.refresh()

    def refresh(self):
        mover = self.mover
        if not mover.offered:
            return
        there = mover.there is not None and mover.there.kind == 'as new'
        self.go.setText(texts.BUTTON_OPEN if there else texts.BUTTON_MOVE)
        self.go.setEnabled(not mover.working)
        if mover.working:
            self._problem = ''
            self.note.setText(mover.job.message if mover.job is not None and mover.job.message else texts.STEP_READY)
            set_role(self.note, 'dim')
        elif self._problem:
            self.note.setText(texts.STAYS.format(reason=self._problem))
            set_role(self.note, 'error')
        else:
            folder = place.shown(mover.copy.folder)
            self.note.setText(named(texts.ROW_NOTE_THERE, version=mover.there.version) if there else
                              named(texts.ROW_NOTE, folder=folder) if folder else texts.ROW_NOTE_NOWHERE)
            set_role(self.note, 'dim')
