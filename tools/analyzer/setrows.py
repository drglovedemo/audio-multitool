"""The songs of a DJ set as a chain (v.8.26.0; design "B", v.8.42.0): a card per song, and between two cards the link that says how the first goes into
the second. Songs that could not be placed stand at the end, after a line that says so. Knows nothing about ordering: it shows a
``setlist.SetList`` and says what the person does (signals)."""
from __future__ import annotations

import os

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QAbstractItemView, QToolTip, QTreeWidget, QTreeWidgetItem

from core import icons, rowdrag, skins, theme
from core.rowshift import ShiftingRows
from core.folders import songs_text

from . import logic, setorder, texts
from .live.knobs import How

SONG_ROLE = Qt.ItemDataRole.UserRole + 30
CARD, LINK = 34, 24             # px: a song, and the way into the next one
GAP = 6                         # px under a card without a link
HEADING = 34                    # px: "Not placed"
PAD = 10                        # px inside a card
ICON = 16
LINE_AT = 29                    # px from the left: the line that holds the chain together, under the numbers' middle
WORDS_AT = 48                   # px: where names and the words of a change begin
ARROW = 11                      # px: the arrow beside how a change is made
CHOICE_PAD = 6                  # px beside the words of the two speeds
NARROW = 430                    # px: with less, a key is only its Camelot code, and "BPM" is not said
FIT_ICONS = {setorder.GOOD: 'check', setorder.POSSIBLE: 'roughly', setorder.HARD: 'warning', setorder.UNKNOWN: 'question'}
FIT_COLOURS = {setorder.GOOD: 'ok', setorder.POSSIBLE: 'warning', setorder.HARD: 'danger', setorder.UNKNOWN: 'list_dim'}


def why_aside(song) -> str:
    """Why this song could not be placed."""
    if song.why:
        return texts.ASIDE_WHY[song.why]
    bpm, key = song.found.bpm is None, not song.found.camelot
    return texts.ASIDE_WHY['both' if bpm and key else 'bpm' if bpm else 'key']


def how_words(how: How) -> str:
    """"Bass swap · 32"; without what the app chooses."""
    return texts.MIX_KINDS[how.kind] + (f' · {how.beats}' if how.beats else '')


def change_words(change) -> str:
    return f'{texts.CHANGE_WORDS[change.fit]}: {change.reason()}'


def small(font: QFont) -> QFont:
    font = QFont(font)
    font.setPointSizeF(font.pointSizeF() * 0.9)
    return font


def heavy(font: QFont, weight=None) -> QFont:
    """A step stronger than plain words (``skins.weight``: they are stronger on Windows already)."""
    font = QFont(font)
    font.setWeight(weight or QFont.Weight(skins.weight(500)))
    return font


def draw_change(painter, rect: QRectF, change, *, short: bool = False, font: QFont, on_tint: bool = False,
                sign: str | None = None):
    """The sign, the word and the reason, as much of it as fits. Never by colour alone."""
    colour = theme.PALETTE[FIT_COLOURS[change.fit]]
    middle = rect.center().y()
    painter.drawPixmap(QPointF(rect.left(), round(middle - ICON / 2)), icons.line_icon(sign or FIT_ICONS[change.fit], colour, ICON))
    left = rect.left() + ICON + 5
    word = texts.CHANGE_WORDS[change.fit]
    strong = heavy(font, QFont.Weight.DemiBold)
    painter.setFont(strong)
    painter.setPen(QColor(colour))
    room = rect.right() - left
    metrics = QFontMetrics(strong)
    painter.drawText(QRectF(left, rect.top(), room, rect.height()), Qt.AlignmentFlag.AlignVCenter,
                     metrics.elidedText(word, Qt.TextElideMode.ElideRight, int(room)))
    left += metrics.horizontalAdvance(word) + 8
    room = rect.right() - left
    metrics = QFontMetrics(font)
    reason = change.reason()
    if short or metrics.horizontalAdvance(reason) > room:
        reason = change.reason(short=True)
    if room < 24:
        return
    painter.setFont(font)
    painter.setPen(QColor(theme.PALETTE['text' if on_tint else 'list_dim']))
    painter.drawText(QRectF(left, rect.top(), room, rect.height()), Qt.AlignmentFlag.AlignVCenter,
                     metrics.elidedText(reason, Qt.TextElideMode.ElideRight, int(room)))


def draw_chip(painter, left: float, middle: float, words: str, font: QFont) -> float:
    """A Camelot code as on the BPM & Key page (``core.widgets.TagDelegate``); returns its width."""
    metrics = QFontMetrics(font)
    height = metrics.height() + 2
    chip = QRectF(round(left) + 0.5, round(middle - height / 2) + 0.5, metrics.horizontalAdvance(words) + 14, height)
    painter.setPen(QPen(QColor(theme.PALETTE['line_strong']), 1))
    painter.setBrush(QColor(theme.PALETTE['field']))
    painter.drawRoundedRect(chip, theme.RADIUS_SMALL, theme.RADIUS_SMALL)
    painter.setPen(QColor(theme.PALETTE['text']))
    painter.setFont(font)
    painter.drawText(chip, Qt.AlignmentFlag.AlignCenter, words)
    return chip.width()


class SetRows(ShiftingRows, QTreeWidget):
    speed_chosen = Signal(int, float)       # song id, BPM
    moved = Signal(list, int)               # song ids, before which place
    listen_wanted = Signal(int)             # to the change after song number …
    how_wanted = Signal(int)                # … how it goes into the next one is to be chosen

    def __init__(self):
        super().__init__()
        self.setProperty('chain', True)
        self.setAccessibleName(texts.SET_LIST_NAME)
        self.setColumnCount(1)
        self.setHeaderHidden(True)
        self.setRootIsDecorated(False)
        self.setIndentation(0)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.verticalScrollBar().setSingleStep((CARD + LINK) // 2)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)      # the speeds light up under the mouse
        self.viewport().setAutoFillBackground(False)
        self.placed = 0                             # how many rows are the set's songs
        self.changes: list[setorder.Change] = []
        self.kinds: list[How] = []                  # how each song goes into the next one
        self._measured = '', 0
        self.gap_song: int | None = None            # under this song's link there is room for the card of its transition …
        self.gap_height = 0                         # … so high
        self.pointed: tuple[int, int] | None = None     # (song id, 0 or 1): the speed under the mouse
        self.heard: int | None = None           # the change that is played now …
        self.near: int | None = None            # … and the one under the mouse: a click on its key plays it
        self.how_near: int | None = None        # the change whose kind is under the mouse
        self.playing = ''                       # the path of the song in the Player
        self.drag = _Drag(self)

    # ----- rows that join and move smoothly (core/rowshift.py) -----
    def row_key(self, item):
        song = item.data(0, SONG_ROLE)
        return song.id if song is not None else HEADING

    def name_rows(self) -> set:
        return {self.row_key(self.topLevelItem(number)) for number in range(self.topLevelItemCount())}

    def forget_names(self):
        """(songs keep their ids)"""

    def end_slide(self, *_):
        """(nothing folds here)"""

    # ----- filling it -----
    def show_set(self, songs, aside, changes, kinds=()):
        """Show the set as it is now. The selection, the current row and the place in the list stay."""
        chosen, current = set(self.selected_ids()), self.current_id()
        place = self.verticalScrollBar().value()
        self.placed, self.changes, self.kinds = len(songs), list(changes), [How(*kind) for kind in kinds]
        quiet = self.blockSignals(True)
        self.setUpdatesEnabled(False)
        self.clear()
        rows = []
        for number, song in enumerate(songs):
            change = self.changes[number] if number < len(self.changes) else None
            rows.append(self._row(song, number + 1, change, self.is_playing(song)))
        if aside:
            head = QTreeWidgetItem([texts.ASIDE_ROW])
            head.setFlags(Qt.ItemFlag.ItemIsEnabled)
            head.setSizeHint(0, QSize(0, HEADING))
            rows.append(head)
            rows += [self._row(song, 0, None, self.is_playing(song)) for song in aside]
        self.addTopLevelItems(rows)
        for row in rows:
            song = row.data(0, SONG_ROLE)
            if song is not None and song.id in chosen:
                row.setSelected(True)
            if song is not None and song.id == current:
                self.setCurrentItem(row, 0, self.selectionModel().SelectionFlag.NoUpdate)
        self.setUpdatesEnabled(True)
        self.blockSignals(quiet)
        self.doItemsLayout()
        self.verticalScrollBar().setValue(place)
        self.itemSelectionChanged.emit()
        self.viewport().update()

    def _row(self, song, number: int, change, playing: bool = False) -> QTreeWidgetItem:
        """``number``: its place in the set, 0 for one that is not placed."""
        row = QTreeWidgetItem()
        self._describe(row, song, number, change, playing)
        return row

    def _describe(self, row: QTreeWidgetItem, song, number: int, change, playing: bool):
        """The row's text is what a screen reader says."""
        result = song.result
        name = f'{song.name} – {song.artist}' if song.artist else song.name
        energy = texts.ENERGY_NONE if song.energy is None else texts.ENERGY_TIP.format(energy=f'{song.energy:.0f}')
        facts = ', '.join(filter(None, (f'{result.bpm_text()} BPM' if result.bpm_text() else '', result.camelot, logic.short_key(result.key))))
        words = [*([texts.SET_PLAYING] if playing else []), f'{number}. {name}' if number else name, facts or '—', *([texts.SET_PINNED_TIP] if song.pinned else []),
                 *([texts.ROW_INTO.format(change=change_words(change))] if change else [] if number else [why_aside(song)])]
        row.setText(0, '. '.join(words))
        row.setData(0, SONG_ROLE, song)
        row.setSizeHint(0, QSize(0, CARD + (LINK if change else GAP) + self._gap(song)))
        tip = [texts.SET_GONE_TIP.format(path=song.path) if song.missing else f'{name}\n{song.path}', energy]
        if song.pinned:
            tip.append(texts.SET_PINNED_TIP)
        if song.unsure_bpm:
            tip.append(texts.SET_BPM_TIP)
        if song.unsure_key:
            other = logic.shown_key(song.found.key_alternative)
            tip.append(texts.SET_KEY_TIP.format(key=other) if other else texts.SET_KEY_TIP_PLAIN)
        row.setToolTip(0, '\n'.join(tip))

    # ----- the song in the Player -----
    def is_playing(self, song) -> bool:
        return bool(self.playing) and os.path.normcase(str(song.path)) == self.playing

    def set_playing(self, path: str):
        """Mark it. Who was looking at the song before goes along to this one; who looks at another place stays there."""
        before, self.playing = self.playing, os.path.normcase(path)
        if before == self.playing:
            return
        follows, now = not before, None
        for number in range(self.topLevelItemCount()):
            item = self.topLevelItem(number)
            song = item.data(0, SONG_ROLE)
            if song is None:
                continue
            was, is_now = bool(before) and os.path.normcase(str(song.path)) == before, self.is_playing(song)
            if was or is_now:
                self._describe(item, song, number + 1 if number < self.placed else 0, self.changes[number] if number < len(self.changes) else None, is_now)
            follows = follows or was and self.viewport().rect().intersects(self.card(item))
            now = item if is_now else now
        if now is not None and follows and not self.drag.dragging:
            self.scrollToItem(now, QAbstractItemView.ScrollHint.PositionAtCenter)
        self.viewport().update()

    # ----- the room for the card of one transition -----
    def _gap(self, song) -> int:
        return self.gap_height if song is not None and song.id == self.gap_song else 0

    def set_gap(self, song_id: int | None, height: int):
        """Room under this song's link; None: none."""
        if (song_id, height) == (self.gap_song, self.gap_height):
            return
        changed = {self.gap_song, song_id}
        self.gap_song, self.gap_height = song_id, height if song_id is not None else 0
        for number in range(self.topLevelItemCount()):
            item = self.topLevelItem(number)
            song = item.data(0, SONG_ROLE)
            if song is not None and song.id in changed:
                item.setSizeHint(0, QSize(0, CARD + (LINK if number < len(self.changes) else GAP) + self._gap(song)))
        self.doItemsLayout()
        self.viewport().update()

    def gap_number(self) -> int | None:
        item = self.row_of(self.gap_song) if self.gap_song is not None else None
        return self.indexOfTopLevelItem(item) if item is not None else None

    def gap_rect(self) -> QRect:
        """That room in the viewport (its width also while there is none)."""
        number, left = self.gap_number(), LINE_AT + 11
        top = self.link(number).bottom() + 1 if number is not None else 0
        return QRect(left, top, self.viewport().width() - left - 1, max(0, self.gap_height - GAP))

    def gap_scroll(self) -> int:
        """Where the list has to stand for the room, with the songs around it, to be in sight as well as can be."""
        number = self.gap_number()
        if number is None:
            return self.verticalScrollBar().value()
        row, here, high = self.visualItemRect(self.topLevelItem(number)), self.verticalScrollBar().value(), self.viewport().height()
        top, bottom = row.top() + here, row.bottom() + here + CARD
        if bottom - top >= high or top < here:
            return top
        return max(here, bottom - high)

    # ----- reading -----
    def selected_ids(self) -> list[int]:
        """The selected songs, in the order shown."""
        return [song.id for n in range(self.topLevelItemCount()) if (item := self.topLevelItem(n)).isSelected()
                and (song := item.data(0, SONG_ROLE)) is not None]

    def current_id(self) -> int | None:
        item = self.currentItem()
        song = item.data(0, SONG_ROLE) if item is not None else None
        return song.id if song is not None else None

    def row_of(self, song_id: int) -> QTreeWidgetItem | None:
        return next((item for n in range(self.topLevelItemCount()) if (item := self.topLevelItem(n)).data(0, SONG_ROLE) is not None
                     and item.data(0, SONG_ROLE).id == song_id), None)

    def go_to(self, song_ids, select: bool = True):
        """Bring these songs into sight, selected; the keyboard goes on from the first."""
        rows = [row for row in map(self.row_of, song_ids) if row is not None]
        if not rows:
            return
        self.setCurrentItem(rows[0], 0, self.selectionModel().SelectionFlag.NoUpdate)
        if select:
            quiet = self.blockSignals(True)         # one change of the selection, not one per row
            self.clearSelection()
            for row in rows:
                row.setSelected(True)
            self.blockSignals(quiet)
            self.itemSelectionChanged.emit()
        self.scrollToItem(rows[-1])
        self.scrollToItem(rows[0])

    # ----- where things are, in the viewport -----
    def _wide(self, words: str, font: QFont | None = None) -> int:
        return QFontMetrics(font or self.font()).horizontalAdvance(words)

    def card(self, item: QTreeWidgetItem) -> QRect:
        row = self.visualItemRect(item)
        return QRect(1, row.top(), self.viewport().width() - 2, CARD)

    def link(self, number: int) -> QRect:
        """The way from song ``number`` (counted from 0) into the next one."""
        row = self.visualItemRect(self.topLevelItem(number))
        return QRect(LINE_AT - 8, row.top() + CARD, self.viewport().width() - LINE_AT + 7, LINK)

    def key_place(self, number: int) -> QRect:
        """The small key in a link: Listen."""
        link, right = self.link(number), self.how_place(number).left() - 6
        wide = max(self._wide(words, small(self.font())) for words in (texts.LISTEN, texts.LISTEN_STOP)) + 13 + 5 + 14
        return QRect(right - wide, link.top() + 2, wide, LINK - 4)

    def _how_wide(self) -> int:
        """px of the longest of those words (asked for by every link that is drawn: measured once for each font)."""
        font = heavy(small(self.font()))
        if self._measured[0] != font.key():
            self._measured = font.key(), max(self._wide(how_words(How(kind, 64 if kind else 0)), font) for kind in texts.MIX_KINDS)
        return self._measured[1]

    def how_place(self, number: int) -> QRect:
        """At the end of a link: how the change is made ("Auto", "Blend" …); no wider than nothing where there is no room."""
        link = self.link(number)
        wide = 0 if self._narrow() or not self.kinds else self._how_wide() + 5 + ARROW + 12
        return QRect(link.right() - wide + 1, link.top() + 2, wide, LINK - 4)

    def _narrow(self) -> bool:
        return self.viewport().width() < NARROW

    def _choice_width(self) -> int:
        return self._wide('188.8', small(self.font())) + 2 * CHOICE_PAD

    def _key_width(self) -> int:
        return self._wide('12A') + 14 + (0 if self._narrow() else 6 + self._wide(logic.short_key('G# minor') + ' ?'))

    def bpm_place(self, item: QTreeWidgetItem) -> QRect:
        card, unit = self.card(item), 0 if self._narrow() else 5 + self._wide('BPM')
        right = card.right() - PAD - self._key_width() - 14
        return QRect(QPoint(right - unit - 2 * self._choice_width() + 1, card.top()), QPoint(right, card.bottom()))

    def choices(self, item: QTreeWidgetItem) -> list[tuple[float, QRect]]:
        """[(BPM, its place)] of an unsure song's card, else []."""
        song = item.data(0, SONG_ROLE)
        if song is None or not song.unsure_bpm:
            return []
        place, width, height = self.bpm_place(item), self._choice_width(), 20
        return [(bpm, QRect(place.left() + n * width - n, place.center().y() - height // 2 + 1, width, height)) for n, bpm in enumerate(song.speeds())]

    # ----- the mouse -----
    def _choice_at(self, at: QPoint) -> tuple[int, int, float] | None:
        item = self.itemAt(at)
        for number, (bpm, place) in enumerate(self.choices(item) if item is not None else ()):
            if place.contains(at):
                return item.data(0, SONG_ROLE).id, number, bpm
        return None

    def change_at(self, at: QPoint) -> int | None:
        item = self.itemAt(at)
        number = self.indexOfTopLevelItem(item) if item is not None else -1
        return number if 0 <= number < len(self.changes) and self.link(number).contains(at) else None

    def _sign_at(self, at: QPoint) -> int | None:
        """The change whose sign or key is here: a click plays it."""
        number = self.change_at(at)
        if number is None:
            return None
        link = self.link(number)
        sign = QRect(WORDS_AT - 4, link.top(), ICON + 8, link.height())
        return number if sign.contains(at) or self.key_place(number).contains(at) else None

    def _how_at(self, at: QPoint) -> int | None:
        """The change whose kind is here: a click asks for another one."""
        number = self.change_at(at)
        return number if number is not None and self.how_place(number).contains(at) else None

    def mousePressEvent(self, event):       # noqa: N802 (Qt's name)
        at = event.position().toPoint()
        if event.button() == Qt.MouseButton.LeftButton:
            if (found := self._choice_at(at)) is not None:
                event.accept()
                self.speed_chosen.emit(found[0], found[2])
                return
            if (how := self._how_at(at)) is not None:
                event.accept()
                self.how_wanted.emit(how)
                return
            if (sign := self._sign_at(at)) is not None:
                event.accept()
                self.listen_wanted.emit(sign)
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):     # noqa: N802 (Qt's name)
        at = event.position().toPoint()
        if self._choice_at(at) is not None or self._sign_at(at) is not None or self._how_at(at) is not None:        # two quick clicks on the speeds do not play
            self.mousePressEvent(event)
            return
        super().mouseDoubleClickEvent(event)

    def _point(self, at: QPoint | None):
        found = self._choice_at(at) if at is not None else None
        now, near = found[:2] if found else None, self.change_at(at) if at is not None else None
        how = self._how_at(at) if at is not None else None
        hand = found is not None or how is not None or at is not None and self._sign_at(at) is not None
        self.viewport().setCursor(Qt.CursorShape.PointingHandCursor) if hand else self.viewport().unsetCursor()
        if (now, near, how) != (self.pointed, self.near, self.how_near):
            self.pointed, self.near, self.how_near = now, near, how
            self.viewport().update()

    def viewportEvent(self, event):         # noqa: N802 (Qt's name)
        kind = event.type()
        if kind == QEvent.Type.MouseMove and not self.drag.dragging:
            self._point(event.position().toPoint())
        elif kind == QEvent.Type.Leave:
            self._point(None)
        elif kind == QEvent.Type.ToolTip:
            number = self.change_at(event.pos())
            if (how := self._how_at(event.pos())) is not None:
                kind = self.kinds[how]
                QToolTip.showText(event.globalPos(), f'{texts.MIX_NAME}: {how_words(kind)}\n{texts.MIX_TIPS[kind.kind]}', self)
                return True
            if number is not None:
                QToolTip.showText(event.globalPos(), change_words(self.changes[number]), self)
                return True
        return super().viewportEvent(event)

    def set_heard(self, number: int | None):
        self.heard = number
        self.viewport().update()

    # ----- painting -----
    def drawRow(self, painter, option, index):      # noqa: N802 (Qt's name)
        item = self.itemFromIndex(index)
        number, song = index.row(), item.data(0, SONG_ROLE)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if song is None:
            row = self.visualItemRect(item)
            self._words(painter, QRectF(PAD, row.top(), self.viewport().width() - 2 * PAD, row.height() - 4), item.text(0), 'list_dim')
        else:
            self._draw_card(painter, item, number, song)
            if number < len(self.changes):
                self._draw_link(painter, number, self.changes[number])
        painter.restore()

    def _words(self, painter, rect: QRectF, words: str, colour: str, font: QFont | None = None, right: bool = False) -> int:
        font = font or self.font()
        metrics = QFontMetrics(font)
        painter.setFont(font)
        painter.setPen(QColor(theme.PALETTE[colour]))
        words = metrics.elidedText(words, Qt.TextElideMode.ElideRight, max(0, int(rect.width())))
        painter.drawText(rect, Qt.AlignmentFlag.AlignVCenter | (Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft), words)
        return metrics.horizontalAdvance(words)

    def _draw_card(self, painter, item, number: int, song):
        palette, card = theme.PALETTE, self.card(item)
        chosen, placed = item.isSelected(), number < self.placed
        playing = self.is_playing(song)
        painter.setPen(QPen(QColor(palette['primary' if playing else 'mark' if chosen else 'border']), 2 if chosen else 1,
                            Qt.PenStyle.SolidLine if placed or chosen or playing else Qt.PenStyle.DashLine))
        painter.setBrush(QColor(palette['primary' if playing else 'list_ground']))         # filled: it plays; an outline: it was clicked
        edge = 1 if chosen else 0.5
        painter.drawRoundedRect(QRectF(card).adjusted(edge, edge, -edge, -edge), theme.RADIUS_PANEL, theme.RADIUS_PANEL)
        if chosen and playing:                      # both: a line inside the fill
            painter.setPen(QPen(QColor(palette['on_primary']), 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(card).adjusted(3, 3, -3, -3), max(0, theme.RADIUS_PANEL - 2), max(0, theme.RADIUS_PANEL - 2))
        plain, quiet = ('on_primary', 'on_primary') if playing else ('list_text', 'list_dim')
        name = plain
        middle = card.center().y() + 0.5
        if song.pinned:
            painter.drawPixmap(QPointF(card.left() + 5, round(middle - 6)), icons.line_icon('pin', palette[plain], 12))
        if playing:                                 # a sign in the number's place: also without its colour
            painter.drawPixmap(QPointF(LINE_AT - 8, round(middle - 8)), icons.line_icon('play', palette[name], 16))
        elif placed:
            self._words(painter, QRectF(card.left(), card.top(), WORDS_AT - 11, CARD), str(number + 1), quiet, right=True)
        bpm = self.bpm_place(item)
        room = QRectF(WORDS_AT, card.top(), bpm.left() + self._bpm_free(item, song, bpm) - 10 - WORDS_AT, CARD)
        used = self._words(painter, room, song.name, quiet if song.missing else name, heavy(self.font(), QFont.Weight.DemiBold))
        room.setLeft(room.left() + used + 9)
        if room.width() > 40:
            more = texts.SET_GONE if song.missing else song.artist if placed else why_aside(song)
            self._words(painter, room, more, plain if playing else 'danger' if song.missing else 'list_dim')
        self._draw_bpm(painter, item, song, bpm, playing, plain, quiet, placed)
        found, left = song.found, card.right() - PAD - self._key_width() + 1
        if not found.camelot:
            self._words(painter, QRectF(left, card.top(), 40, CARD), '…' if song.why == 'not_done' and placed else '—', quiet)
            return
        wide = draw_chip(painter, left, middle, found.camelot, self.font())
        key = logic.short_key(found.key) + (' ?' if song.unsure_key else '')
        if self._narrow():
            key = '?' if song.unsure_key else ''
        self._words(painter, QRectF(left + wide + 6, card.top(), card.right() - left - wide - 6, CARD), key,
                    'warning' if song.unsure_key and not playing else quiet)

    def _bpm_free(self, _item, song, place: QRect) -> int:
        """px of the BPM's place a sure one leaves to the name."""
        if song.unsure_bpm:
            return -18 if song.to_decide else 0
        unit = 0 if self._narrow() else 5 + self._wide('BPM')
        return max(0, place.width() - unit - self._wide(song.result.bpm_text() or '—', heavy(self.font(), QFont.Weight.DemiBold)))

    def _draw_bpm(self, painter, item, song, place: QRect, filled: bool, plain: str, quiet: str, placed: bool):
        palette, unit = theme.PALETTE, 0 if self._narrow() else 5 + self._wide('BPM')
        if unit:
            self._words(painter, QRectF(place.right() + 1 - self._wide('BPM'), place.top(), self._wide('BPM') + 1, CARD), 'BPM', quiet)
        choices = self.choices(item)
        if not choices:
            self._words(painter, QRectF(place.left(), place.top(), place.width() - unit, CARD), song.result.bpm_text() or ('…' if song.why == 'not_done' and placed else '—'), plain,
                        heavy(self.font(), QFont.Weight.DemiBold), right=True)
            return
        if song.to_decide:
            painter.drawPixmap(QPointF(choices[0][1].left() - 18, round(place.center().y() - 6)),
                               icons.line_icon('question', palette['on_primary' if filled else 'warning'], 14))
        # the one that counts is filled: on a filled card the other way round
        full, words_full, empty, words_empty, edge = (('on_primary', 'primary', 'primary', 'on_primary', 'on_primary') if filled else
                                                      ('primary', 'on_primary', 'field', 'text', 'control_border'))
        for number, (bpm, box) in enumerate(choices):
            on, under = abs(bpm - song.result.bpm) < 0.01, self.pointed == (song.id, number)
            painter.setPen(QPen(QColor(palette[edge]), 1))
            painter.setBrush(QColor(palette[full if on else 'panel_hover' if under and not filled else empty]))
            painter.drawRect(QRectF(box).adjusted(0.5, 0.5, -0.5, -0.5))
            painter.setFont(small(self.font()))
            painter.setPen(QColor(palette[words_full if on else words_empty]))
            painter.drawText(QRectF(box), Qt.AlignmentFlag.AlignCenter, logic.bpm_text(bpm))

    def _draw_link(self, painter, number: int, change):
        palette, link = theme.PALETTE, self.link(number)
        hard = change.fit == setorder.HARD
        colour = 'line_strong' if change.fit in (setorder.GOOD, setorder.UNKNOWN) else FIT_COLOURS[change.fit]
        pen = QPen(QColor(palette[colour]), 2)
        if hard:                                    # broken: also without its colour
            pen.setDashPattern([2, 2])
        painter.setPen(pen)
        painter.drawLine(QPointF(LINE_AT, link.top()), QPointF(LINE_AT, link.bottom() + 1 + self._gap(self.topLevelItem(number).data(0, SONG_ROLE))))
        heard, near, key = number == self.heard, number == self.near, self.key_place(number)
        shows_key = heard or near or hard
        how = self.how_place(number)
        place = QRectF(WORDS_AT, link.top(), (key.left() - 8 if shows_key else how.left() - 4) - WORDS_AT, LINK)
        draw_change(painter, place, change, font=self.font(), sign='pause' if heard else 'play' if near else None)
        if how.width() > 1:
            self._draw_how(painter, number, how)
        if shows_key:
            painter.setPen(QPen(QColor(palette['border']), 1))
            painter.setBrush(QColor(palette['panel_hover' if near else 'panel']))
            painter.drawRoundedRect(QRectF(key).adjusted(0.5, 0.5, -0.5, -0.5), theme.RADIUS_SMALL, theme.RADIUS_SMALL)
            painter.drawPixmap(QPointF(key.left() + 7, round(key.center().y() - 6)), icons.line_icon('pause' if heard else 'speaker', palette['text'], 13))
            self._words(painter, QRectF(key).adjusted(7 + 13 + 5, 0, -4, 0), texts.LISTEN_STOP if heard else texts.LISTEN, 'text', small(self.font()))


    def _draw_how(self, painter, number: int, place: QRect):
        """Quiet while the app chooses; what somebody chose stands out."""
        palette, kind, under = theme.PALETTE, self.kinds[number], number == self.how_near
        if under:
            painter.setPen(QPen(QColor(palette['border']), 1))
            painter.setBrush(QColor(palette['panel_hover']))
            painter.drawRoundedRect(QRectF(place).adjusted(0.5, 0.5, -0.5, -0.5), theme.RADIUS_SMALL, theme.RADIUS_SMALL)
        chosen, open_now = kind != How(), self.gap_song is not None and number == self.gap_number()
        ink, font = 'text' if under else 'list_text' if chosen or open_now else 'list_dim', small(self.font())
        words = QRectF(place).adjusted(6, 0, -6 - ARROW - 4, 0)
        self._words(painter, words, how_words(kind), ink, heavy(font) if chosen else font, right=True)
        painter.drawPixmap(QPointF(place.right() - 6 - ARROW + 1, round(place.center().y() - ARROW / 2 + 1)), icons.line_icon('chevron_up' if open_now else 'chevron_down', palette[ink], ARROW))


class _Drag(rowdrag.RowDrag):
    """Songs go before or after another song of the set; under its last one is its end, also from among those not placed."""

    def takes(self, at: QPoint) -> bool:
        item = self.table.itemAt(at)
        return item is not None and item.data(0, SONG_ROLE) is not None and self.table._choice_at(at) is None \
            and self.table.change_at(at) is None and self.table.isEnabled()

    def words(self) -> str | None:
        songs = [item.data(0, SONG_ROLE) for item in self.table.selectedItems()]
        return songs[0].name if len(songs) == 1 else songs_text(len(songs)) if songs else None

    def place(self, mouse: QPoint) -> rowdrag.Place | None:
        table = self.table
        if self.beside(mouse):
            return None
        if not table.placed:
            return rowdrag.Place(None, 0, 0, 0)
        item = table.itemAt(QPoint(5, min(max(mouse.y(), 0), self.view.height() - 1)))
        number = table.indexOfTopLevelItem(item) if item is not None else table.placed
        if number >= table.placed:
            return rowdrag.Place(None, table.placed, table.card(table.topLevelItem(table.placed - 1)).bottom() + GAP // 2 + 1, 0)
        card = table.card(item)
        lower = mouse.y() > card.center().y()
        last = number == table.placed - 1
        return rowdrag.Place(None, number + lower, card.bottom() + (GAP if last else LINK) // 2 + 1 if lower else card.top() - LINK // 2, 0)

    def drop(self, place: rowdrag.Place):
        self.table.moved.emit(self.table.selected_ids(), place.at)
