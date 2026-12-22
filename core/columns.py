"""Table columns the person controls (UX-12 of the V3.85 UI audit): every column can be dragged wider or narrower,
right-clicking a header (or a page's own "Columns…" button) shows or hides columns, and the choice is remembered.

Before, Library & Tags gave fixed widths to the secondary columns and let Title, Artist, Album and Album Artist share
what was left, so the columns that identify a song got narrow and could not be widened. Now the identifying columns
start with the spare room (``identity``) and keep at least ``MIN_IDENTITY`` px, the last column fills the rest, and
changing a width never touches the selection.

v.8.10.0: the spare room can be shared unevenly (``weights``: Title gets more than Genre), and a width the person drags is
theirs: it stays, also after a restart, while the columns they never touched go on sharing what is left. The column the
list is sorted by is remembered too, and columns of less use can step aside while the list is small (``aside``).
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QHeaderView, QMenu

from . import settings, texts
from .widgets import ListHeader, header_width

MIN_IDENTITY = 140          # px: Title / File / Source columns never start narrower than this
MIN_SECTION = 40            # px: the narrowest any column can be dragged
MAX_REMEMBERED = 4000       # px: a remembered width beyond this is a damaged setting


def share(room: float, wants: dict[int, tuple[float, int]]) -> dict[int, int]:
    """Divide ``room`` px over columns, each given as (weight, least width): by weight, but nobody gets less than its
    least; what those take extra comes off the others. (Too little room for all: everyone gets the least.)"""
    result, waiting = {}, dict(wants)
    while waiting:
        total = sum(weight for weight, _least in waiting.values())
        short = [column for column, (weight, least) in waiting.items() if room * weight / total < least]
        if not short:
            result.update({column: int(room * weight / total) for column, (weight, _least) in waiting.items()})
            break
        for column in short:
            result[column] = waiting.pop(column)[1]
            room -= result[column]
    return result


class Columns:
    """Set up ``view``'s columns. ``names``: header texts in column order; ``widths``: {column: start width} for the
    secondary columns; ``identity``: the columns that share the spare width at the start (at least MIN_IDENTITY each);
    ``hidden``: columns hidden until the person shows them; ``key``: (settings section, entry) remembering hidden
    columns, or None. ``fixed``: columns that must keep their width (a column of buttons). ``min_identity``: the
    narrowest the identifying columns start (a page with many of them, Library & Tags, uses less). ``keys``: what is
    remembered for each column (default: its name); a page whose names change with the language gives fixed ones.
    ``weights``: {column: share} of the spare width, for ``identity`` columns (1 each without it) and for secondary ones
    that should grow too; those never get narrower than their width in ``widths``. ``right``: columns of numbers, whose
    header stands on the right like they do (without it that is noticed when the first row arrives).
    ``added``: columns a later version brought: they stay hidden for someone whose remembered choice is older than
    them, instead of turning up by surprise. ``aside``: {column: px}, columns that stay away while the list is narrower
    than that, unless the person asks for them in the menu. ``sorts``: the list can be sorted by its headers; the column
    is remembered too. A width in ``widths`` may be a function, for one that depends on the letters of the skin."""

    def __init__(self, view, names: list[str], *, widths: dict | None = None, identity=(), hidden=(),
                 key: tuple[str, str] | None = None, fixed=(), locked=(0,), fill: int | None = None,
                 min_identity: int = MIN_IDENTITY, keys: list[str] | None = None,
                 weights: dict[int, float] | None = None, right=(), added=(), aside: dict[int, int] | None = None,
                 sorts: bool = False):
        self.view, self.names, self.key = view, list(names), key
        self.keys = list(keys) if keys is not None else self.names
        self.min_identity = min_identity
        self.widths, self.identity, self.default_hidden = dict(widths or {}), tuple(identity), set(hidden)
        self.added = tuple(added)
        self.locked = set(locked)                  # never hidden (the column that names the row)
        self.weights = {**{column: 1.0 for column in self.identity}, **(weights or {})}
        self.fixed, self.aside, self.sorts = set(fixed), dict(aside or {}), sorts
        self._dragging = self._dragged = False
        header = self.header = view.header() if hasattr(view, 'header') else view.horizontalHeader()
        header.setMinimumSectionSize(MIN_SECTION)
        if isinstance(header, ListHeader):
            header.right |= set(right)
        header.setStretchLastSection(fill is None)      # the last column fills the rest, or ``fill`` does
        for column in range(len(self.names)):
            mode = (QHeaderView.ResizeMode.Fixed if column in fixed else QHeaderView.ResizeMode.Stretch if column == fill
                    else QHeaderView.ResizeMode.Interactive)
            header.setSectionResizeMode(column, mode)
            if column in self.widths:
                self.view.setColumnWidth(column, self.least(column))
        self.fill = fill
        self.own = self._remembered_widths()       # {column: width} the person dragged: these are theirs
        for column, width in self.own.items():
            self.view.setColumnWidth(column, width)
        header.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        header.customContextMenuRequested.connect(lambda point: self.menu().exec(header.mapToGlobal(point)))
        self.off = self.hidden()                    # hidden by choice (or from the start)
        self.kept = self._remembered_kept()         # shown by choice, however small the list is
        self._hide()
        if sorts:
            header.setSortIndicator(*self._remembered_sort())
            header.sortIndicatorChanged.connect(self._remember_sort)
        self._watch = _Watch(self, view)
        view.viewport().installEventFilter(self._watch)
        header.viewport().installEventFilter(self._watch)
        header.sectionResized.connect(self._resized)

    def _resized(self, column: int, _old: int, width: int):
        """A width the person dragged is theirs from now on (not the filling column's: that one only follows)."""
        if self._dragging and column != self._filling() and column not in self.fixed:
            self.own[column] = width
            self._dragged = True

    def _shown(self) -> list[int]:
        return [c for c in range(len(self.names)) if not self.view.isColumnHidden(c)]

    def _filling(self) -> int | None:
        """The column Qt itself stretches over the rest of the list."""
        shown = self._shown()
        return self.fill if self.fill in shown else shown[-1] if shown and self.fill is None else None

    def least(self, column: int) -> int:
        """The narrowest a column starts: its width in ``widths``, and never less than its header needs."""
        width = self.widths.get(column, self.min_identity if column in self.weights else 80)
        return max(width() if callable(width) else width, header_width(self.header, column))

    def _entry(self, name: str) -> str:
        """The settings entry beside the hidden columns' one."""
        return self.key[1].removesuffix('hidden_columns') + name

    def _remembered_widths(self) -> dict[int, int]:
        if self.key is None:
            return {}
        saved = settings.current().section(self.key[0]).get(self._entry('column_widths'))
        if not isinstance(saved, dict):
            return {}
        return {self.keys.index(name): width for name, width in saved.items()
                if name in self.keys and self.keys.index(name) not in self.fixed
                and type(width) is int and MIN_SECTION <= width <= MAX_REMEMBERED}

    def drag_ended(self):
        """The mouse let go of the header: remember the widths if one changed."""
        self._dragging = False
        if self._dragged:
            self._dragged = False
            self._remember_widths()

    def _remember_widths(self):
        if self.key is not None:
            settings.current().update_section(self.key[0], **{self._entry('column_widths'): {
                self.keys[column]: width for column, width in sorted(self.own.items())}})

    # ----- the column the list is sorted by -----
    def _remembered_sort(self) -> tuple[int, Qt.SortOrder]:
        saved = settings.current().section(self.key[0]).get(self._entry('sorted_by')) if self.key else None
        if isinstance(saved, dict) and saved.get('column') in self.keys:
            return (self.keys.index(saved['column']),
                    Qt.SortOrder.DescendingOrder if saved.get('down') is True else Qt.SortOrder.AscendingOrder)
        return -1, Qt.SortOrder.AscendingOrder          # not sorted: the order the files were added in

    def _remember_sort(self, column: int, order: Qt.SortOrder):
        if self.key is not None:
            chosen = {'column': self.keys[column], 'down': order == Qt.SortOrder.DescendingOrder} \
                if 0 <= column < len(self.keys) else {}
            settings.current().update_section(self.key[0], **{self._entry('sorted_by'): chosen})

    # ----- which columns are shown -----
    def hidden(self) -> set[int]:
        if self.key is None:
            return set(self.default_hidden)
        section, entry = self.key
        saved = settings.current().section(section).get(entry)
        if not isinstance(saved, list):
            return set(self.default_hidden)
        known = settings.current().section(section).get(entry + '_known') or []
        unasked = {column for column in self.added if self.keys[column] not in known} & self.default_hidden
        return ({self.keys.index(name) for name in saved if name in self.keys} | unasked) - self.locked

    def _remembered_kept(self) -> set[int]:
        saved = settings.current().section(self.key[0]).get(self._entry('kept_columns')) if self.key else None
        return {self.keys.index(name) for name in saved if name in self.keys} if isinstance(saved, list) else set()

    def _hide(self):
        """Hide the columns that were chosen to be, and those that step aside in a list this small."""
        room = self.view.viewport().width()
        for column in range(len(self.names)):
            away = column not in self.kept and room < self.aside.get(column, 0)
            if self.view.isColumnHidden(column) != (away or column in self.off):
                self.view.setColumnHidden(column, away or column in self.off)

    def set_shown(self, column: int, shown: bool):
        (self.off.discard if shown else self.off.add)(column)
        if column in self.aside:
            (self.kept.add if shown else self.kept.discard)(column)
        self._hide()
        if shown and self.view.columnWidth(column) < MIN_SECTION:      # a column hidden from the start has no width
            self.view.setColumnWidth(column, self.least(column))
        self._remember()
        self.fit()

    def reset(self):
        """Back to the start: the default columns, not sorted, with the identifying ones sharing the room again."""
        self.own.clear()
        self.kept.clear()
        self.off = set(self.default_hidden)
        self._hide()
        if self.sorts:
            self.header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self._remember()
        self._remember_widths()
        self.fit()

    def _remember(self):
        if self.key is not None:
            section, entry = self.key
            settings.current().update_section(section, **{entry: [
                self.keys[c] for c in sorted(self.off)]})
            if self.aside:
                settings.current().update_section(section, **{self._entry('kept_columns'): [
                    self.keys[c] for c in sorted(self.kept)]})
            if self.added:
                settings.current().update_section(section, **{entry + '_known': [self.keys[c] for c in self.added]})

    def menu(self) -> QMenu:
        """Show/hide each column (the one naming the row always stays), and Reset columns."""
        menu = QMenu(self.view)
        for column, name in enumerate(self.names):
            if not name or column in self.locked:
                continue
            action = QAction(name, menu)
            action.setCheckable(True)
            action.setChecked(not self.view.isColumnHidden(column))
            action.toggled.connect(lambda on, c=column: self.set_shown(c, on))
            menu.addAction(action)
        menu.addSeparator()
        reset = QAction(texts.RESET_COLUMNS, menu)
        reset.triggered.connect(self.reset)
        menu.addAction(reset)
        return menu

    # ----- widths -----
    def fit(self):
        """Give the columns that share (``weights``) the room the others leave. Runs whenever the list's width changes;
        a width the person dragged is left alone (Reset columns gives it back)."""
        self._hide()
        shown, last = self._shown(), self._filling()
        free = [c for c in shown if c not in self.own and c != last]
        for column in free:
            if column in self.widths and column not in self.weights:    # (its header or words may have other letters now)
                self.view.setColumnWidth(column, self.least(column))
        sharing = {c: (self.weights[c], self.least(c)) for c in free if c in self.weights}
        if not sharing:
            return
        room = self.view.viewport().width() - sum(self.view.columnWidth(c) for c in shown
                                                  if c not in sharing and c != last)
        if last is not None:
            if last in self.weights:
                sharing[last] = (self.weights[last], self.least(last))       # Qt gives it its share: what the others leave
            else:
                room -= self.least(last)
        for column, width in share(room, sharing).items():
            if column != last:
                self.view.setColumnWidth(column, width)


class _Watch(QObject):
    """Refits the columns when the list changes width or look, and notices when the person drags a column's edge."""

    def __init__(self, columns: Columns, parent):
        super().__init__(parent)
        self.columns = columns

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind in (QEvent.Type.Resize, QEvent.Type.StyleChange) and obj is self.columns.view.viewport() \
                and obj.width() > 200:
            self.columns.fit()
        elif kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick) and \
                obj is self.columns.header.viewport():      # (a double-click on an edge fits the column to its words)
            self.columns._dragging = True
        elif kind == QEvent.Type.MouseButtonRelease and obj is self.columns.header.viewport():
            self.columns.drag_ended()
        return False
