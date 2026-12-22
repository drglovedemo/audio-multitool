"""Table columns the person controls (UX-12 of the V3.85 UI audit): every column can be dragged wider or narrower,
right-clicking a header (or a page's own "Columns…" button) shows or hides columns, and the choice is remembered.

Before, Library & Tags gave fixed widths to the secondary columns and let Title, Artist, Album and Album Artist share
what was left, so the columns that identify a song got narrow and could not be widened. Now the identifying columns
start with the spare room (``identity``) and keep at least ``MIN_IDENTITY`` px, the last column fills the rest, and
changing a width never touches the selection.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QHeaderView, QMenu

from . import settings, texts
from .widgets import header_width

MIN_IDENTITY = 140          # px: Title / File / Source columns never start narrower than this
MIN_SECTION = 40            # px: the narrowest any column can be dragged


class Columns:
    """Set up ``view``'s columns. ``names``: header texts in column order; ``widths``: {column: start width} for the
    secondary columns; ``identity``: the columns that share the spare width at the start (at least MIN_IDENTITY each);
    ``hidden``: columns hidden until the person shows them; ``key``: (settings section, entry) remembering hidden
    columns, or None. ``fixed``: columns that must keep their width (a column of buttons). ``min_identity``: the
    narrowest the identifying columns start (a page with many of them, Library & Tags, uses less). ``keys``: what is
    remembered for each column (default: its name); a page whose names change with the language gives fixed ones.
    ``added``: columns a later version brought: they stay hidden for someone whose remembered choice is older than
    them, instead of turning up by surprise."""

    def __init__(self, view, names: list[str], *, widths: dict[int, int] | None = None, identity=(), hidden=(),
                 key: tuple[str, str] | None = None, fixed=(), locked=(0,), fill: int | None = None,
                 min_identity: int = MIN_IDENTITY, keys: list[str] | None = None, added=()):
        self.view, self.names, self.key = view, list(names), key
        self.keys = list(keys) if keys is not None else self.names
        self.min_identity = min_identity
        self.widths, self.identity, self.default_hidden = dict(widths or {}), tuple(identity), set(hidden)
        self.added = tuple(added)
        self.locked = set(locked)                  # never hidden (the column that names the row)
        self.user_sized = False                    # once the person drags a column, widths are theirs
        self._dragging = False
        header = self.header = view.header() if hasattr(view, 'header') else view.horizontalHeader()
        header.setMinimumSectionSize(MIN_SECTION)
        header.setStretchLastSection(fill is None)      # the last column fills the rest, or ``fill`` does
        for column in range(len(self.names)):
            mode = (QHeaderView.ResizeMode.Fixed if column in fixed else QHeaderView.ResizeMode.Stretch if column == fill
                    else QHeaderView.ResizeMode.Interactive)
            header.setSectionResizeMode(column, mode)
            if column in self.widths:
                self.view.setColumnWidth(column, max(self.widths[column], header_width(header, column)))
        self.fill = fill
        header.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        header.customContextMenuRequested.connect(lambda point: self.menu().exec(header.mapToGlobal(point)))
        for column in self.hidden():
            self.view.setColumnHidden(column, True)
        self._watch = _Watch(self, view)
        view.viewport().installEventFilter(self._watch)
        header.viewport().installEventFilter(self._watch)
        header.sectionResized.connect(self._resized)

    def _resized(self, *_):
        if self._dragging:                       # a width the person dragged: stop fitting from now on
            self.user_sized = True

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

    def set_shown(self, column: int, shown: bool):
        self.view.setColumnHidden(column, not shown)
        if shown and self.view.columnWidth(column) < MIN_SECTION:      # a column hidden from the start has no width
            self.view.setColumnWidth(column, max(self.widths.get(column, 100), header_width(self.header, column)))
        self._remember()

    def reset(self):
        """Back to the start: the default columns, with the identifying ones sharing the room again."""
        for column in range(len(self.names)):
            self.view.setColumnHidden(column, column in self.default_hidden)
            if column in self.widths:
                self.view.setColumnWidth(column, max(self.widths[column], header_width(self.header, column)))
        self.user_sized = False
        self._remember()
        self.fit()

    def _remember(self):
        if self.key is not None:
            section, entry = self.key
            settings.current().update_section(section, **{entry: [
                self.keys[c] for c in range(len(self.names)) if self.view.isColumnHidden(c)]})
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
        """Give the identifying columns the room the others leave. Runs whenever the list's width changes, until the
        person drags a column (then the widths are theirs; Reset columns starts fitting again)."""
        if not self.identity or self.user_sized:
            return
        shown = [c for c in range(len(self.names)) if not self.view.isColumnHidden(c)]
        last = self.fill if self.fill is not None and self.fill in shown else (shown[-1] if shown else None)
        others = sum(self.view.columnWidth(c) for c in shown if c not in self.identity and c != last)
        last_width = max(self.widths.get(last, 80), header_width(self.header, last)) if last is not None else 0
        spare = self.view.viewport().width() - others - last_width
        names = [c for c in self.identity if c in shown and c != last]
        if names:
            each = max(self.min_identity, spare // len(names))
            for column in names:
                self.view.setColumnWidth(column, each)


class _Watch(QObject):
    """Refits the columns when the list changes width, and notices when the person drags a column's edge."""

    def __init__(self, columns: Columns, parent):
        super().__init__(parent)
        self.columns = columns

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.Type.Resize and obj is self.columns.view.viewport() and obj.width() > 200:
            self.columns.fit()
        elif kind == QEvent.Type.MouseButtonPress and obj is self.columns.header.viewport():
            self.columns._dragging = True
        elif kind == QEvent.Type.MouseButtonRelease and obj is self.columns.header.viewport():
            self.columns._dragging = False
        return False
