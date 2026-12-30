"""The list of a DJ set (v.8.26.0): a row per song, and between two songs, half a row lower, how the first goes into the
second. Songs that could not be placed stand at the end, after a row that says so. Knows nothing about ordering: it shows a
``setlist.SetList`` and says what the person does (signals)."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QStyle, QStyleOptionViewItem, QToolTip, QTreeWidget,
                               QTreeWidgetItem)

from core import icons, rowdrag, skins, theme
from core.columns import Columns
from core.folders import songs_text
from core.widgets import RowDelegate, row_line, style_table

from . import logic, setorder, texts

NUMBER, SONG, BPM, KEY, ENERGY, CHANGE = range(6)
COLUMN_KEYS = ['Number', 'Song', 'BPM', 'Key', 'Energy', 'Change']    # remembered under these, whatever the language
SONG_ROLE = Qt.ItemDataRole.UserRole + 30
ROW = 34                        # px; a little higher than other lists: the change between two rows needs air
PAD = 8                         # px, as in every list
ICON = 16
FIT_ICONS = {setorder.GOOD: 'check', setorder.POSSIBLE: 'roughly', setorder.HARD: 'warning', setorder.UNKNOWN: 'question'}
FIT_COLOURS = {setorder.GOOD: 'ok', setorder.POSSIBLE: 'warning', setorder.HARD: 'danger', setorder.UNKNOWN: 'list_dim'}
ENERGY_ROOM = 800               # px: with less, the energy steps aside for the song's name (it is in the tooltip then)
SHORT_TITLE = 760               # px: below this the last column's title is one word
LEAST_REASON = 150              # px a reason keeps in a narrow list, also in a skin with wide letters
CHOICE_PAD = 6                  # px beside the words of the two speeds
NARROW = 700                    # px: below this a key is only its Camelot code


def why_aside(song) -> str:
    """Why this song could not be placed."""
    if song.why:
        return texts.ASIDE_WHY[song.why]
    bpm, key = song.found.bpm is None, not song.found.camelot
    return texts.ASIDE_WHY['both' if bpm and key else 'bpm' if bpm else 'key']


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


class _Cell(RowDelegate):
    """The row's own ground (stripe, selection), then what the column draws itself."""

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ''
        widget = option.widget
        (widget.style() if widget else QApplication.style()).drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)
        row_line(painter, option.rect)
        song = index.siblingAtColumn(0).data(SONG_ROLE)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setClipRect(option.rect)
        self.draw(painter, QRectF(option.rect), index, song, opt.font)
        painter.restore()

    def draw(self, painter, rect, index, song, font):
        if song is None and index.column() == NUMBER:
            return
        self.words(painter, rect.adjusted(PAD, 0, -PAD, 0), str(index.data() or ''), font, 'list_dim')

    @staticmethod
    def words(painter, rect, words: str, font, colour: str = 'list_text', right: bool = False) -> int:
        painter.setFont(font)
        painter.setPen(QColor(theme.PALETTE[colour]))
        metrics = QFontMetrics(font)
        words = metrics.elidedText(words, Qt.TextElideMode.ElideRight, max(0, int(rect.width())))
        painter.drawText(rect, Qt.AlignmentFlag.AlignVCenter | (Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft), words)
        return metrics.horizontalAdvance(words)


class _Number(_Cell):
    def draw(self, painter, rect, index, song, font):
        if song is None:
            return
        if song.pinned:
            painter.drawPixmap(QPointF(rect.left() + PAD, round(rect.center().y() - 7)),
                               icons.line_icon('pin', theme.PALETTE['list_text'], 14))
        self.words(painter, rect.adjusted(PAD, 0, -PAD, 0), str(index.data() or ''), font, 'list_dim', right=True)


class _Song(_Cell):
    def draw(self, painter, rect, index, song, font):
        rect = rect.adjusted(PAD, 0, -PAD, 0)
        if song is None:                        # the row before the songs that are not placed
            self.words(painter, rect, str(index.data() or ''), heavy(font, QFont.Weight.DemiBold))
            return
        used = self.words(painter, rect, song.name, heavy(font), 'list_dim' if song.missing else 'list_text')
        rect.setLeft(rect.left() + used + 10)
        if rect.width() > 40:
            self.words(painter, rect, texts.SET_GONE if song.missing else song.artist, font, 'danger' if song.missing else 'list_dim')


class _Bpm(_Cell):
    """The BPM; for an unsure one its two possible speeds, the one that counts filled."""

    def draw(self, painter, rect, index, song, font):
        if song is None:
            return
        if not song.unsure_bpm:
            result = song.result
            self.words(painter, rect.adjusted(PAD, 0, -PAD, 0), result.bpm_text() or '—', font, right=True)
            return
        view = self.parent()
        choices = view.choices(index, rect.toRect())
        if song.to_decide:
            painter.drawPixmap(QPointF(choices[0][1].left() - 18, round(rect.center().y() - 7)),
                               icons.line_icon('question', theme.PALETTE['warning'], 14))
        for number, (bpm, place) in enumerate(choices):
            on = abs(bpm - song.result.bpm) < 0.01
            under = view.pointed == (song.id, number)
            painter.setPen(QPen(QColor(theme.PALETTE['control_border']), 1))
            painter.setBrush(QColor(theme.PALETTE['primary' if on else 'panel_hover' if under else 'field']))
            painter.drawRect(QRectF(place).adjusted(0.5, 0.5, -0.5, -0.5))
            painter.setFont(small(font))
            painter.setPen(QColor(theme.PALETTE['on_primary' if on else 'text']))
            painter.drawText(QRectF(place), Qt.AlignmentFlag.AlignCenter, logic.bpm_text(bpm))


class _Key(_Cell):
    def draw(self, painter, rect, index, song, font):
        if song is None:
            return
        found = song.found
        if not found.camelot:
            self.words(painter, rect.adjusted(PAD, 0, -PAD, 0), '—', font)
            return
        used = draw_chip(painter, rect.left() + PAD, rect.center().y(), found.camelot, font)
        name = logic.short_key(found.key) + (' ?' if song.unsure_key else '')
        rect = rect.adjusted(PAD + used + 6, 0, -2, 0)
        if QFontMetrics(font).horizontalAdvance(name) > rect.width():
            name = '?' if song.unsure_key else ''
        self.words(painter, rect, name, font, 'warning' if song.unsure_key else 'list_dim')


class _Energy(_Cell):
    """A number and a small bar, 1 to 10."""
    BAR = 30

    def draw(self, painter, rect, index, song, font):
        if song is None or song.energy is None:
            return
        metrics = QFontMetrics(font)
        wide = metrics.horizontalAdvance('10')
        number = QRectF(rect.left() + PAD, rect.top(), wide, rect.height())
        self.words(painter, number, str(round(song.energy)), font, 'list_dim', right=True)
        bar = QRectF(number.right() + 7, round(rect.center().y()) - 2.5, min(self.BAR, rect.right() - number.right() - 9), 6)
        if bar.width() < 8:
            return
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.PALETTE['line_strong']))
        painter.setOpacity(0.35)
        painter.drawRoundedRect(bar, 3, 3)
        painter.setOpacity(1)
        painter.setBrush(QColor(theme.PALETTE['ok']))
        painter.drawRoundedRect(QRectF(bar.left(), bar.top(), max(6.0, bar.width() * song.energy / 10), bar.height()), 3, 3)


class _Change(_Cell):
    """Only the ground, and why a song could not be placed: the changes stand between two rows (``SetRows.paintEvent``)."""

    def draw(self, painter, rect, index, song, font):
        view = self.parent()
        if song is not None and index.row() > view.placed:
            self.words(painter, rect.adjusted(PAD, 0, -PAD, 0), str(index.data() or ''), font, 'list_dim')


class SetRows(QTreeWidget):
    speed_chosen = Signal(int, float)       # song id, BPM
    moved = Signal(list, int)               # song ids, before which place
    listen_wanted = Signal(int)             # to the change after song number …

    def __init__(self):
        super().__init__()
        self.setAccessibleName(texts.SET_LIST_NAME)
        self.setColumnCount(len(COLUMN_KEYS))
        self.setHeaderLabels(list(texts.SET_COLUMNS))
        self.setRootIsDecorated(False)
        self.setAllColumnsShowFocus(True)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        style_table(self, ROW)
        self.viewport().setMouseTracking(True)      # the speeds light up under the mouse
        for column, kind in ((NUMBER, _Number), (SONG, _Song), (BPM, _Bpm), (KEY, _Key), (ENERGY, _Energy), (CHANGE, _Change)):
            self.setItemDelegateForColumn(column, kind(self, ROW))
        self.placed = 0                             # how many rows are the set's songs
        self.changes: list[setorder.Change] = []
        self.only_words = False                     # the Swap panel is open: the changes without their reasons
        self.pointed: tuple[int, int] | None = None     # (song id, 0 or 1): the speed under the mouse
        self.heard: int | None = None           # the change that is played now …
        self.near: int | None = None            # … and the one whose sign is under the mouse: a click plays it
        self.columns = Columns(self, list(texts.SET_COLUMNS),
                               widths={NUMBER: self._number_width, BPM: self._bpm_width, KEY: self._key_width, ENERGY: self._energy_width,
                                       CHANGE: self._change_width},
                               identity=(SONG,), weights={SONG: 1.35, CHANGE: 1}, right=(NUMBER, BPM), locked=set(range(len(COLUMN_KEYS))) - {ENERGY},
                               aside={ENERGY: ENERGY_ROOM},
                               key=('analyzer', 'set_hidden_columns'), keys=COLUMN_KEYS, min_identity=120)
        self.drag = _Drag(self)

    # ----- widths, in the letters of the skin -----
    def _wide(self, words: str) -> int:
        return QFontMetrics(theme.app_font()).horizontalAdvance(words)

    def _number_width(self) -> int:
        return self._wide('200') + 2 * PAD + 20

    def _choice_width(self) -> int:
        return QFontMetrics(small(theme.app_font())).horizontalAdvance('188.8') + 2 * CHOICE_PAD

    def _bpm_width(self) -> int:
        return 2 * self._choice_width() + 2 * PAD + 18

    def _key_width(self) -> int:
        chip = self._wide('12A') + 14 + 2 * PAD
        return chip + 14 if self.viewport().width() < NARROW else chip + self._wide(logic.short_key('G# minor') + ' ?') + 8

    def _energy_width(self) -> int:
        return self._wide('10') + 7 + _Energy.BAR + 2 * PAD

    def _change_width(self) -> int:
        word = max(self._wide(word) for word in texts.CHANGE_WORDS.values()) * 1.08 + ICON + 5 + 2 * PAD
        return round(word) + 6 if self.only_words else round(word) + min(self._wide('keys clash, +99 BPM') + 8, LEAST_REASON)

    def show_reasons(self, on: bool):
        self.only_words = not on
        self._name_change()
        self.columns.weights[CHANGE] = 1 if on else 0.01
        self.columns.fit()
        self.viewport().update()

    def _name_change(self) -> bool:
        """The last column's title, in one word when there is little room."""
        words = texts.SET_CHANGE_SHORT if self.only_words or self.viewport().width() < SHORT_TITLE else texts.SET_COLUMNS[CHANGE]
        if self.headerItem().text(CHANGE) == words:
            return False
        self.headerItem().setText(CHANGE, words)
        return True

    def resizeEvent(self, event):           # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        if self._name_change():
            self.columns.fit()
        QTimer.singleShot(0, self, self._check_widths)

    def _check_widths(self):
        """After two quick changes of width (somebody drags the window's edge) Qt can leave the last column as wide as it was,
        and its end out of sight: give it the rest of the list again."""
        header, others = self.header(), sum(self.columnWidth(column) for column in range(CHANGE))
        if others + self.columnWidth(CHANGE) > self.viewport().width() + 1:
            header.resizeSection(CHANGE, max(header.minimumSectionSize(), self.viewport().width() - others))

    # ----- filling it -----
    def show_set(self, songs, aside, changes):
        """Show the set as it is now. The selection, the current row and the place in the list stay."""
        chosen, current = set(self.selected_ids()), self.current_id()
        place = self.verticalScrollBar().value()
        self.placed, self.changes = len(songs), list(changes)
        quiet = self.blockSignals(True)
        self.setUpdatesEnabled(False)
        self.clear()
        rows = []
        for number, song in enumerate(songs):
            change = self.changes[number] if number < len(self.changes) else None
            rows.append(self._row(song, str(number + 1), change_words(change) if change else ''))
        if aside:
            head = QTreeWidgetItem(['', texts.ASIDE_ROW, '', '', '', ''])
            head.setFlags(Qt.ItemFlag.ItemIsEnabled)
            rows.append(head)
            rows += [self._row(song, '', why_aside(song)) for song in aside]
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

    @staticmethod
    def _row(song, number: str, change: str) -> QTreeWidgetItem:
        result = song.result
        name = f'{song.name} – {song.artist}' if song.artist else song.name
        row = QTreeWidgetItem([number, name, result.bpm_text() or '—', f'{result.camelot} {logic.short_key(result.key)}'.strip() or '—',
                               '' if song.energy is None else str(round(song.energy)), change])
        row.setData(0, SONG_ROLE, song)
        energy = texts.ENERGY_NONE if song.energy is None else texts.ENERGY_TIP.format(energy=f'{song.energy:.0f}')
        row.setToolTip(SONG, texts.SET_GONE_TIP.format(path=song.path) if song.missing else f'{name}\n{song.path}\n{energy}')
        row.setToolTip(ENERGY, energy)
        if song.pinned:
            row.setToolTip(NUMBER, texts.SET_PINNED_TIP)
        if song.unsure_bpm:
            row.setToolTip(BPM, texts.SET_BPM_TIP)
        if song.unsure_key:
            other = logic.shown_key(song.found.key_alternative)
            row.setToolTip(KEY, texts.SET_KEY_TIP.format(key=other) if other else texts.SET_KEY_TIP_PLAIN)
        return row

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

    # ----- the two speeds of an unsure BPM -----
    def choices(self, index, cell: QRect) -> list[tuple[float, QRect]]:
        """[(BPM, its place)] of an unsure song's row, else []."""
        song = index.siblingAtColumn(0).data(SONG_ROLE)
        if song is None or not song.unsure_bpm:
            return []
        width, height = self._choice_width(), min(22, cell.height() - 4)
        left, top = cell.right() + 1 - PAD - 2 * width, cell.center().y() - height // 2 + 1
        return [(bpm, QRect(left + n * width - n, top, width, height)) for n, bpm in enumerate(song.speeds())]

    def _choice_at(self, at: QPoint) -> tuple[int, int, float] | None:
        index = self.indexAt(at)
        if not index.isValid() or index.column() != BPM:
            return None
        for number, (bpm, place) in enumerate(self.choices(index, self.visualRect(index))):
            if place.contains(at):
                return index.siblingAtColumn(0).data(SONG_ROLE).id, number, bpm
        return None

    def mousePressEvent(self, event):       # noqa: N802 (Qt's name)
        found = self._choice_at(event.position().toPoint()) if event.button() == Qt.MouseButton.LeftButton else None
        if found is not None:
            event.accept()
            self.speed_chosen.emit(found[0], found[2])
            return
        if event.button() == Qt.MouseButton.LeftButton and (sign := self._sign_at(event.position().toPoint())) is not None:
            event.accept()
            self.listen_wanted.emit(sign)
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):     # noqa: N802 (Qt's name)
        at = event.position().toPoint()
        if self._choice_at(at) is not None or self._sign_at(at) is not None:        # two quick clicks on the speeds do not play
            self.mousePressEvent(event)
            return
        super().mouseDoubleClickEvent(event)

    def _point(self, at: QPoint | None):
        found = self._choice_at(at) if at is not None else None
        now, sign = found[:2] if found else None, self._sign_at(at) if at is not None else None
        if (now, sign) != (self.pointed, self.near):
            self.pointed, self.near = now, sign
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor) if now or sign is not None else self.viewport().unsetCursor()
            self.viewport().update()

    def viewportEvent(self, event):         # noqa: N802 (Qt's name)
        kind = event.type()
        if kind == QEvent.Type.MouseMove and not self.drag.dragging:
            self._point(event.position().toPoint())
        elif kind == QEvent.Type.Leave:
            self._point(None)
        elif kind == QEvent.Type.ToolTip:
            number = self.change_at(event.pos())
            if number is not None:
                QToolTip.showText(event.globalPos(), change_words(self.changes[number]), self)
                return True
        return super().viewportEvent(event)

    # ----- the changes between two rows -----
    def _change_cell(self, number: int) -> QRect:
        """Where the change after song ``number`` stands: half on its row, half on the next."""
        row = self.visualItemRect(self.topLevelItem(number))
        header = self.header()
        return QRect(header.sectionViewportPosition(CHANGE), row.top() + row.height() // 2, header.sectionSize(CHANGE), row.height())

    def change_at(self, at: QPoint) -> int | None:
        if not self.changes or self.header().logicalIndexAt(at.x()) != CHANGE:
            return None
        first = self._change_cell(0)
        number = (at.y() - first.top()) // max(1, first.height())
        return number if 0 <= number < len(self.changes) else None

    def _sign_at(self, at: QPoint) -> int | None:
        """The change whose sign is here: it becomes a Play sign under the mouse."""
        number = self.change_at(at)
        left = self.header().sectionViewportPosition(CHANGE)
        return number if number is not None and left + 4 <= at.x() <= left + PAD + 4 + ICON + 6 else None

    def set_heard(self, number: int | None):
        self.heard = number
        self.viewport().update()

    def paintEvent(self, event):            # noqa: N802 (Qt's name)
        super().paintEvent(event)
        if not self.placed:
            return
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        header, palette = self.header(), theme.PALETTE
        left, width = header.sectionViewportPosition(CHANGE), header.sectionSize(CHANGE)
        first, last = self.visualItemRect(self.topLevelItem(0)), self.visualItemRect(self.topLevelItem(self.placed - 1))
        painter.fillRect(QRect(left, first.top(), width, last.bottom() + 1 - first.top()), QColor(palette['list_ground']))
        painter.setPen(QPen(QColor(palette['line']), 1))
        painter.drawLine(QPointF(left + 0.5, first.top()), QPointF(left + 0.5, last.bottom() + 1))
        height, font = first.height(), self.font()
        begin = max(0, (-first.top() - height) // height)
        # the long reasons in the whole list, or the short ones: never some of each
        room = width - 2 * PAD - 4 - ICON - 5 - 8
        metrics, strong = QFontMetrics(font), QFontMetrics(heavy(font, QFont.Weight.DemiBold))
        short = any(strong.horizontalAdvance(texts.CHANGE_WORDS[c.fit]) + metrics.horizontalAdvance(c.reason()) > room
                    for c in set(self.changes))
        for number in range(begin, len(self.changes)):
            cell = self._change_cell(number)
            if cell.top() > self.viewport().height():
                break
            change = self.changes[number]
            tinted = change.fit == setorder.HARD
            if tinted:
                painter.fillRect(cell.adjusted(1, 0, 0, -1), QColor(palette['danger_tint']))
            x, middle = left + 0.5, cell.center().y() + 0.5         # a small bracket holds the two songs together
            painter.setPen(QPen(QColor(palette['line_strong']), 1))
            painter.drawPolyline([QPointF(x - 5, middle - 8), QPointF(x, middle - 8), QPointF(x, middle + 8), QPointF(x - 5, middle + 8)])
            place = QRectF(cell).adjusted(PAD + 4, 0, -PAD, 0)
            if self.only_words:
                place.setWidth(min(place.width(), ICON + 5 + self._wide(texts.CHANGE_WORDS[change.fit]) * 1.1 + 6))
            sign = 'pause' if number == self.heard else 'play' if number == self.near else None
            draw_change(painter, place, change, short=short, font=font, on_tint=tinted, sign=sign)
        painter.end()


class _Drag(rowdrag.RowDrag):
    """Songs go before or after another song of the set; under its last one is its end, also from among those not placed."""

    def takes(self, at: QPoint) -> bool:
        item = self.table.itemAt(at)
        return item is not None and item.data(0, SONG_ROLE) is not None and self.table._choice_at(at) is None \
            and self.table._sign_at(at) is None and self.table.isEnabled()

    def words(self) -> str | None:
        songs = [item.data(0, SONG_ROLE) for item in self.table.selectedItems()]
        return songs[0].name if len(songs) == 1 else songs_text(len(songs)) if songs else None

    def place(self, mouse: QPoint) -> rowdrag.Place | None:
        table = self.table
        if self.beside(mouse):
            return None
        if not table.placed:
            return rowdrag.Place(None, 0, 0, 0)
        item = table.itemAt(QPoint(1, min(max(mouse.y(), 0), self.view.height() - 1)))
        number = table.indexOfTopLevelItem(item) if item is not None else table.placed
        if number >= table.placed:
            return rowdrag.Place(None, table.placed, table.visualItemRect(table.topLevelItem(table.placed - 1)).bottom() + 1, 0)
        rect = table.visualItemRect(item)
        lower = mouse.y() > rect.center().y()
        return rowdrag.Place(None, number + lower, rect.bottom() + 1 if lower else rect.top(), 0)

    def drop(self, place: rowdrag.Place):
        self.table.moved.emit(self.table.selected_ids(), place.at)
