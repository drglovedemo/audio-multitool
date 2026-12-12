"""Library & Tags tab: the tag table, the editor panel, cover art, saving and the Apple Music / Spotify exports."""
from __future__ import annotations

import dataclasses
import os
import threading

from pathlib import Path

from PySide6.QtCore import (QAbstractItemModel, QItemSelection, QItemSelectionModel, QModelIndex, QPoint, QRect, QSize, Qt,
                            QObject, QTimer, QUrl, Signal)
from PySide6.QtGui import QAction, QBrush, QColor, QDesktopServices, QFont, QIcon, QKeySequence, QPainter, QPalette, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QDialog, QFileDialog, QFrame,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox, QScrollArea, QSizePolicy, QStyle,
                               QStyleOptionViewItem, QTreeView, QVBoxLayout, QWidget)

from core import icons, safety, system, tags, theme
from core.bus import busy_note, intake_note, play_note
from core.errors import MultitoolError
from core.folders import folder_title, group_by_folder
from core.columns import Columns
from core.flow import FlowRow
from core.foldertree import folder_icon
from core.tags import LABELS
from core.toolkit import Context
from core.widgets import (EmptyHint, MenuButton, RowDelegate, add_box_button, add_shortcut, button, confirm,
                          fade_new_rows, label, page, set_role, show_file, style_table)

from . import logic
from .export_ui import ExportChoice, ExportDialog

# (key, header, width). Width 0 = shares the free space. Comment (it is in the editor) and Format (the file name's
# extension says it) start hidden, so every column fits without a sideways scroll at the usual 1440×900 window
# (redesign step 6); Columns… shows them.
COLUMNS = [('file', 'File', 150), ('title', 'Title', 0), ('artist', 'Artist', 0), ('album', 'Album', 0),
           ('album_artist', 'Album Artist', 0), ('track', 'Track', 54), ('disc', 'Disc', 48),
           ('date', 'Year', 64), ('genre', 'Genre', 96), ('comment', 'Comment', 90),
           ('explicit', 'Explicit', 76), ('cover', 'Cover', 64), ('format', 'Format', 84), ('status', 'Status', 96)]
HIDDEN_COLUMNS = {'comment', 'format'}
PAGE_MARGINS = 56           # px: the page's left + right margins (28 + 28)
MIN_IDENTITY = 110          # px: Title, Artist, Album and Album Artist start at least this wide
IDENTITY_COLUMNS = ('title', 'artist', 'album', 'album_artist')   # they share the spare width
RIGHT_ALIGNED = {'track', 'disc', 'date'}                           # numbers line up on the right (UX-12)
# The editor's text boxes, in reading order (two to a row; Track, Disc and Year share one row's cell).
FIELD_ORDER = ('title', 'artist', 'album', 'album_artist', 'track', 'disc', 'date', 'genre', 'comment')
NONE_TEXT = '(none)'
MIXED_TEXT = 'Multiple values — unchanged'   # shown (not as a value) where the selected tracks differ
EDITED_MARK = ' •'                            # after a field's name while it has unsaved edits
AUDIO_FILTER = 'Audio files (' + ' '.join('*' + e for e in tags.SUPPORTED_EXTENSIONS) + ');;All files (*.*)'


class Group:
    """A folder that was added: one row in the list that opens to show the tracks inside it."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.tracks: list[logic.Track] = []
        self.unsaved = 0
        self.failed = 0

    def recount(self):
        self.unsaved = sum(t.changed for t in self.tracks)
        self.failed = sum(t.status.startswith('Failed') for t in self.tracks)

    def title(self) -> str:
        """The folder's name and size; unsaved and failed tracks are counted here too, since a closed
        folder hides them. The row spans every column, so the whole text fits."""
        parts = [folder_title(self.folder), f'{len(self.tracks)} track{"" if len(self.tracks) == 1 else "s"}']
        if self.unsaved:
            parts.append(f'{self.unsaved} unsaved')
        if self.failed:
            parts.append(f'{self.failed} failed')
        return '  ·  '.join(parts)


class TrackModel(QAbstractItemModel):
    """The tracks as a tree: a folder that was added is one row with its tracks under it; tracks added by
    themselves are rows of their own. ``tracks`` is every track in the order shown (folders opened or not)."""

    def __init__(self):
        super().__init__()
        self.nodes: list = []                     # top level, in the order shown: a Group, or a track on its own
        self._group_of: dict[int, Group] = {}     # id(track) -> the folder it is in
        self._flat: list[logic.Track] | None = None
        self._rows: dict[int, int] = {}           # id(node) -> its row in its parent
        self._flat_position: dict[int, int] = {}  # id(track) -> its place in ``tracks``

    # ----- reading -----
    def _ensure(self):
        if self._flat is not None:
            return
        flat, rows, position = [], {}, {}
        for row, node in enumerate(self.nodes):
            rows[id(node)] = row
            for number, track in enumerate(node.tracks if isinstance(node, Group) else [node]):
                if isinstance(node, Group):
                    rows[id(track)] = number
                position[id(track)] = len(flat)
                flat.append(track)
        self._flat, self._rows, self._flat_position = flat, rows, position

    def _changed_structure(self):
        self._flat = None

    @property
    def tracks(self) -> list[logic.Track]:
        self._ensure()
        return self._flat

    def groups(self) -> list[Group]:
        return [node for node in self.nodes if isinstance(node, Group)]

    def group_of(self, track) -> Group | None:
        return self._group_of.get(id(track))

    def flat_position(self, track) -> int:
        self._ensure()
        return self._flat_position[id(track)]

    def node_at(self, index):
        return index.internalPointer() if index.isValid() else None

    def track_at(self, index) -> logic.Track | None:
        node = self.node_at(index)
        return None if node is None or isinstance(node, Group) else node

    def index_of(self, node, column: int = 0) -> QModelIndex:
        """The index of a Group or of a track (wherever it is)."""
        self._ensure()
        return self.createIndex(self._rows[id(node)], column, node)

    # ----- shape -----
    def index(self, row, column, parent=QModelIndex()):
        if row < 0 or not 0 <= column < len(COLUMNS):
            return QModelIndex()
        if not parent.isValid():
            return self.createIndex(row, column, self.nodes[row]) if row < len(self.nodes) else QModelIndex()
        group = parent.internalPointer()
        if isinstance(group, Group) and parent.column() == 0 and row < len(group.tracks):
            return self.createIndex(row, column, group.tracks[row])
        return QModelIndex()

    def parent(self, child):
        node = self.node_at(child)
        group = None if node is None or isinstance(node, Group) else self._group_of.get(id(node))
        return QModelIndex() if group is None else self.index_of(group)

    def rowCount(self, parent=QModelIndex()):
        if not parent.isValid():
            return len(self.nodes)
        node = parent.internalPointer()
        return len(node.tracks) if isinstance(node, Group) and parent.column() == 0 else 0

    def columnCount(self, parent=QModelIndex()):
        return len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return COLUMNS[section][1]
        return None

    def flags(self, index):
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        node = self.node_at(index)
        if node is None:
            return None
        key = COLUMNS[index.column()][0]
        if isinstance(node, Group):
            return self._group_data(node, key, role)
        track = node
        if role == Qt.ItemDataRole.DisplayRole:
            return self.text(track, key)
        if role == Qt.ItemDataRole.ToolTipRole:
            if key == 'file':
                return str(track.path)
            if key == 'status' and track.status:
                return track.status
            return self.text(track, key) or None
        if role == Qt.ItemDataRole.BackgroundRole and track.changed:
            return QColor(theme.CHANGED)
        if role == Qt.ItemDataRole.TextAlignmentRole and key in RIGHT_ALIGNED:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.ForegroundRole:
            if key == 'status' and track.status.startswith('Failed'):
                return QColor(theme.ERROR)
            if key == 'explicit' and not track.can_explicit:
                return QColor(theme.DIM)
        if role == Qt.ItemDataRole.UserRole:
            return track.changed
        return None

    @staticmethod
    def _group_data(group: Group, key: str, role):
        if role == Qt.ItemDataRole.DisplayRole:
            return group.title() if key == 'file' else None
        if role == Qt.ItemDataRole.DecorationRole and key == 'file':
            return folder_icon()
        if role == Qt.ItemDataRole.FontRole and key == 'file':
            font = QFont()
            font.setBold(True)
            return font
        if role == Qt.ItemDataRole.ToolTipRole and key == 'file':
            return str(group.folder)
        if role == Qt.ItemDataRole.BackgroundRole and group.unsaved:
            return QColor(theme.CHANGED)
        if role == Qt.ItemDataRole.ForegroundRole and key == 'file' and group.failed:
            return QColor(theme.ERROR)
        if role == Qt.ItemDataRole.UserRole:
            return bool(group.unsaved)
        return None

    @staticmethod
    def text(track: logic.Track, key: str) -> str:
        if key == 'file':
            return track.path.name
        if key == 'format':
            return track.format
        if key == 'cover':
            return logic.cover_label(track)
        if key == 'status':        # unsaved edits are said in words too, not only by the amber row (UX-13)
            if track.changed and not track.status.startswith('Failed'):
                return 'Unsaved'          # short: the Status column is narrow
            return track.status
        if key == 'explicit' and not track.can_explicit:
            return 'n/a'
        return track.current.get(key, '')

    # ----- changes -----
    def add(self, tracks: list[logic.Track], folder: Path | None = None):
        """Add tracks at the end: on their own, or (with ``folder``) inside that folder's row."""
        if not tracks:
            return
        group = next((g for g in self.groups() if g.folder == folder), None) if folder is not None else None
        if folder is None:
            self.beginInsertRows(QModelIndex(), len(self.nodes), len(self.nodes) + len(tracks) - 1)
            self.nodes.extend(tracks)
            self._changed_structure()
            self.endInsertRows()
            return
        if group is None:
            group = Group(folder)
            group.tracks = list(tracks)
            self.beginInsertRows(QModelIndex(), len(self.nodes), len(self.nodes))
            self.nodes.append(group)
        else:
            self.beginInsertRows(self.index_of(group), len(group.tracks), len(group.tracks) + len(tracks) - 1)
            group.tracks.extend(tracks)
        self._group_of.update({id(t): group for t in tracks})
        self._changed_structure()
        self.endInsertRows()
        self.refresh()

    def remove(self, tracks: list[logic.Track]):
        ids = {id(t) for t in tracks}
        self.beginResetModel()
        kept = []
        for node in self.nodes:
            if isinstance(node, Group):
                node.tracks = [t for t in node.tracks if id(t) not in ids]
                if node.tracks:
                    kept.append(node)
            elif id(node) not in ids:
                kept.append(node)
        self.nodes = kept
        self._group_of = {id(t): g for g in self.groups() for t in g.tracks}
        self._changed_structure()
        self.endResetModel()

    def refresh(self, tracks=None):
        """Redraw every row (after an edit or a save), and recount each folder's unsaved and failed tracks."""
        last = len(COLUMNS) - 1
        for group in self.groups():
            group.recount()
        if self.nodes:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.nodes) - 1, last))
        for group in self.groups():
            self.dataChanged.emit(self.index(0, 0, self.index_of(group)),
                                  self.index(len(group.tracks) - 1, last, self.index_of(group)))

    def set_order(self, tracks: list[logic.Track]):
        """Show the same tracks in the order given, keeping the selection on the same tracks. Inside a folder
        the tracks follow that order; folders keep their places, and tracks that are on their own take
        turns in their own places."""
        self.layoutAboutToBeChanged.emit()
        old = self.persistentIndexList()
        moved = [(self.node_at(i), i.column()) for i in old]
        position = {id(t): n for n, t in enumerate(tracks)}
        for group in self.groups():
            group.tracks.sort(key=lambda t: position[id(t)])
        places = [row for row, node in enumerate(self.nodes) if not isinstance(node, Group)]
        for row, track in zip(places, sorted((self.nodes[r] for r in places), key=lambda t: position[id(t)])):
            self.nodes[row] = track
        self._changed_structure()
        self.changePersistentIndexList(old, [self.index_of(node, column) for node, column in moved])
        self.layoutChanged.emit()

    def sort(self, column, order=Qt.SortOrder.AscendingOrder):
        if not 0 <= column < len(COLUMNS) or COLUMNS[column][0] == 'status':
            return
        ordered = sorted(self.tracks, key=logic.column_key(COLUMNS[column][0]),
                         reverse=order == Qt.SortOrder.DescendingOrder)
        self.set_order(ordered)

    def can_move(self, moving: list[logic.Track], target: int) -> bool:
        """Tracks can only be moved inside their own folder (or among the tracks that are on their own).
        ``target`` is a place in ``tracks`` (the tracks land before the one now there; len = the end)."""
        homes = {id(self.group_of(t)) if self.group_of(t) else 0 for t in moving}
        if len(homes) != 1:
            return False
        group = self.group_of(moving[0])
        if group is not None:
            first = self.flat_position(group.tracks[0])
            return first <= target <= first + len(group.tracks)
        for other in self.groups():
            first = self.flat_position(other.tracks[0])
            if first < target < first + len(other.tracks):
                return False
        return True


class TrackView(QTreeView):
    """The list of tracks. In reorder mode, tracks can be dragged (or moved with Alt+Up/Down) inside their folder."""
    move_requested = Signal(int)          # place (in the model's ``tracks``) the selected tracks should land before
    step_requested = Signal(int)          # -1 up, +1 down

    def __init__(self):
        super().__init__()
        self.reorder = False
        self._press: QPoint | None = None
        self._dragging = False
        self._drop: tuple[int, int] | None = None       # (place to land before, y of the line)
        self._open: set[int] = set()
        self.setRootIsDecorated(True)
        self.setIndentation(20)
        self.setAllColumnsShowFocus(True)
        self.setExpandsOnDoubleClick(True)

    def setModel(self, model):
        super().setModel(model)
        model.modelAboutToBeReset.connect(self._remember_open)
        model.modelReset.connect(self._restore_open)
        model.modelReset.connect(self._span_folders)
        model.rowsInserted.connect(self._span_folders)

    def _span_folders(self, *_):
        """A folder's row is one wide cell (its name would not fit in the narrow File column)."""
        model = self.model()
        for row, node in enumerate(model.nodes):
            if isinstance(node, Group):
                self.setFirstColumnSpanned(row, QModelIndex(), True)

    def _remember_open(self):
        self._open = {id(g) for g in self.model().groups() if self.isExpanded(self.model().index_of(g))}

    def _restore_open(self):
        for group in self.model().groups():
            if id(group) in self._open:
                self.expand(self.model().index_of(group))

    def keyPressEvent(self, event):
        if self.reorder and event.modifiers() & Qt.KeyboardModifier.AltModifier and \
                event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self.step_requested.emit(-1 if event.key() == Qt.Key.Key_Up else 1)
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event):
        self._press = None
        if self.reorder and event.button() == Qt.MouseButton.LeftButton:
            index = self.indexAt(event.position().toPoint())
            if index.isValid() and self.model().track_at(index) is not None and \
                    self.selectionModel().isRowSelected(index.row(), index.parent()) and \
                    not event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier):
                self._press = event.position().toPoint()
                return          # keep the selection for dragging
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._press is not None:
            if not self._dragging and (event.position().toPoint() - self._press).manhattanLength() > 6:
                self._dragging = True
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
            if self._dragging:
                self._drop = self._drop_at(event.position().toPoint())
                self.viewport().update()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._press is not None:
            if self._dragging:
                target = self._drop
                self._dragging = False
                self._drop = None
                self.unsetCursor()
                self.viewport().update()
                if target is not None:
                    self.move_requested.emit(target[0])
            else:
                index = self.indexAt(self._press)
                if index.isValid():
                    self.selectionModel().select(index, QItemSelectionModel.SelectionFlag.ClearAndSelect |
                                                 QItemSelectionModel.SelectionFlag.Rows)
            self._press = None
            return
        super().mouseReleaseEvent(event)

    def _drop_at(self, point: QPoint) -> tuple[int, int] | None:
        """Where a dragged track would land if let go at ``point``: (place to land before, y of the line),
        or None where nothing can land (on a folder's own row, or past the end of an closed folder)."""
        model = self.model()
        index = self.indexAt(point)
        if index.isValid():
            track = model.track_at(index)
            if track is None:
                return None
            rect = self.visualRect(index)
            after = point.y() > rect.center().y()
            return model.flat_position(track) + (1 if after else 0), rect.bottom() if after else rect.top()
        if not model.nodes:
            return None
        last = model.nodes[-1]
        if isinstance(last, Group):
            if not self.isExpanded(model.index_of(last)):
                return None
            last = last.tracks[-1]
        rect = self.visualRect(model.index_of(last))
        return model.flat_position(last) + 1, rect.bottom()

    EDGE = 3        # px: the accent edge at the left of a row with unsaved edits (redesign step 6)

    def drawRow(self, painter, option, index):          # noqa: N802 (Qt's name)
        """Rows with unsaved edits: the warm tint (the model's background) and an accent edge at the far left."""
        super().drawRow(painter, option, index)
        if index.data(Qt.ItemDataRole.UserRole):
            painter.fillRect(QRect(0, option.rect.top(), self.EDGE, option.rect.height()), QColor(theme.PRIMARY))

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._dragging and self._drop is not None:
            painter = QPainter(self.viewport())
            painter.setPen(QPen(QColor(theme.TEAL), 3))
            painter.drawLine(0, self._drop[1], self.viewport().width(), self._drop[1])


class ChangedRowDelegate(RowDelegate):
    """Unsaved rows stay amber when selected (a darker amber), as in the old tagger."""
    def paint(self, painter, option, index):
        if index.data(Qt.ItemDataRole.UserRole) and option.state & QStyle.StateFlag.State_Selected:
            opt = QStyleOptionViewItem(option)
            self.initStyleOption(opt, index)
            opt.state &= ~QStyle.StateFlag.State_Selected
            opt.backgroundBrush = QBrush(QColor(theme.CHANGED_SELECT))
            opt.palette.setColor(QPalette.ColorRole.Text, QColor('white'))
            widget = option.widget
            (widget.style() if widget else QApplication.style()).drawControl(
                QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)
            return
        super().paint(painter, option, index)


class FieldEdit(QLineEdit):
    """Text box that selects its text when clicked into, like the old tagger."""
    def focusInEvent(self, event):
        super().focusInEvent(event)
        QTimer.singleShot(0, self.selectAll)


class _CoverRelay(QObject):
    """Brings a cover read on a helper thread back to the window: (request number, image bytes or None, caption)."""
    ready = Signal(int, object, str)


class LibraryTab(QWidget):
    def __init__(self, ctx: Context):
        super().__init__()
        page(self)
        self.ctx = ctx
        self.job = None
        self._cover_request = 0                # only the newest cover read is shown (UX-19)
        self._cover_relay = _CoverRelay()
        self._cover_relay.ready.connect(self._cover_ready)
        self._busy = False
        self.loading = False          # True while the editor is filled from the selection
        self.snapshot: dict[int, dict] = {}
        self.boxes: dict[str, QLineEdit] = {}

        # On a small window (or with Activity open) the page scrolls instead of squeezing the list or the editor until
        # they overlap (UX-11); the list keeps room for a few rows.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        self.scroll.setWidget(content)
        outer.addWidget(self.scroll)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(28, 8, 28, 16)
        layout.setSpacing(12)

        # ----- top bar (the same on every list page, redesign step 6): Add normal, Remove/Clear quiet, then the page's
        # own tools quiet on the right. The row wraps onto a second line when narrow; the counts sit at the far right.
        bar = QHBoxLayout()
        bar.setSpacing(12)
        top = self.toolbar = FlowRow()
        bar.addLayout(top, 1)
        self.add_files_button = button('Add files…', self.add_files)
        add_shortcut(self, 'Ctrl+O', self.add_files, shown_on=self.add_files_button)
        top.addWidget(self.add_files_button)
        self.add_folder_button = button('Add folder…', self.add_folder,
                                        tip='Adds every audio file in the folder and its subfolders.')
        top.addWidget(self.add_folder_button)
        self.remove_button = button('Remove', self.remove_selected, 'ghost',
                                    'Take the selected files off the list (Delete key). Nothing is deleted.')
        top.addWidget(self.remove_button)
        self.clear_button = button('Clear', self.clear_list, 'ghost', 'Empty the list. Nothing is deleted.')
        top.addWidget(self.clear_button)
        top.add_stretch()
        self.sort_button = button('Sort by album', self.sort_by_album, 'ghost',
                                  'Album artist, album, disc, then track number (or the number at the start '
                                  'of the filename).')
        top.addWidget(self.sort_button)
        self.reorder_button = button('Reorder', self.toggle_reorder, 'ghost',
                                     f'Drag rows (or press {system.ALT_KEY}+Up/Down) to change the order. Track numbers '
                                     'follow: each album is numbered 1, 2, 3… in the order shown.')
        self.reorder_button.setCheckable(True)
        top.addWidget(self.reorder_button)
        self.columns_button = button('Columns…', lambda: self.columns.menu().exec(
            self.columns_button.mapToGlobal(self.columns_button.rect().bottomLeft())), 'ghost',
            'Show or hide columns (also: right-click the column titles). Every field stays in the editor below.')
        top.addWidget(self.columns_button)
        self.counts = label('', 'dim')
        self.counts.setMinimumHeight(self.add_files_button.sizeHint().height())     # level with the buttons
        bar.addWidget(self.counts, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(bar)

        # ----- table -----
        self.model = TrackModel()
        self.view = TrackView()
        self.view.setAccessibleName('Tracks')
        self.view.setMinimumHeight(150)         # a few rows; below that the page scrolls (UX-11)
        self.view.setModel(self.model)
        style_table(self.view)
        self.view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.view.setItemDelegate(ChangedRowDelegate(self.view))
        fade_new_rows(self.view)                # added files fade in (v.8.2.0)
        header = self.view.header()
        header.setSectionsMovable(False)
        header.ensurePolished()     # header text in the app's font, so its width can be measured
        # Every column can be dragged (UX-12); secondary ones start at their width (never narrower than their header:
        # "Track" was cut off once), the identifying ones share the rest. Right-click the header or "Columns…" to
        # show or hide columns; the choice is remembered.
        self.columns = Columns(self.view, [name for _key, name, _w in COLUMNS],
                               widths={c: w for c, (_k, _n, w) in enumerate(COLUMNS) if w},
                               identity=[c for c, (k, _n, _w) in enumerate(COLUMNS) if k in IDENTITY_COLUMNS],
                               hidden=[c for c, (k, _n, _w) in enumerate(COLUMNS) if k in HIDDEN_COLUMNS],
                               key=('library', 'hidden_columns'), min_identity=MIN_IDENTITY)
        header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.view.setSortingEnabled(True)
        self.view.selectionModel().selectionChanged.connect(self.update_editor)
        self.view.doubleClicked.connect(self._double_clicked)
        self.view.move_requested.connect(self.move_selected_to)
        self.view.step_requested.connect(self.move_selected_by)
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self.context_menu)
        EmptyHint(self.view, 'Add files or a folder — or drop them anywhere on this window.')
        delete = QShortcut(QKeySequence(Qt.Key.Key_Delete), self.view)
        delete.activated.connect(self.remove_selected)

        # ----- editor (redesign step 6) -----
        # A header line ("Editing 2 songs · 1 not saved yet" with the tag tools on its right), then the fields in two
        # columns of name + box with the names lined up, and the cover on the right.
        editor = QFrame()
        editor.setProperty('role', 'card')
        self.editor = editor
        outer = QVBoxLayout(editor)
        outer.setContentsMargins(16, 12, 16, 14)
        outer.setSpacing(10)

        head = self.editor_head = FlowRow()
        self.editor_heading = label('', 'strong')
        head.addWidget(self.editor_heading)
        self.editor_hint = label('', 'dim')
        head.addWidget(self.editor_hint)
        head.add_stretch()
        self.number_button = button('Number tracks', self.number_tracks, 'ghost',
                                    'The selected rows, top to bottom, become track 1, 2, 3…')
        self.revert_button = button('Revert selected edits', self.revert_selected, 'ghost',
                                    'Forget every unsaved edit on the selected tracks: all fields, the cover and '
                                    'Clear all metadata. Files already saved are not changed.')
        self.clear_meta_button = button('Clear all metadata…', self.clear_metadata, 'danger')
        for widget in (self.number_button, self.revert_button, self.clear_meta_button):
            head.addWidget(widget)
        outer.addLayout(head)

        editor_layout = QHBoxLayout()
        editor_layout.setSpacing(14)
        outer.addLayout(editor_layout)
        grid = self.editor_grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        self.field_labels: dict[str, QLabel] = {}
        self.keep_actions: dict[str, QWidget] = {}     # each field's Keep individual values button
        for key in FIELD_ORDER:
            self.boxes[key] = self._field_box(key)
        numbers = QWidget()                     # Track, Disc and Year share one cell: three short numbers
        holder = QHBoxLayout(numbers)
        holder.setContentsMargins(0, 0, 0, 0)
        holder.setSpacing(6)
        for key in ('track', 'disc', 'date'):
            if key != 'track':
                holder.addWidget(self.field_labels[key])
            self.boxes[key].setMinimumWidth(52 if key == 'date' else 36)      # room for "2026"; "12" in the others
            holder.addWidget(self.boxes[key], 1)
        genre = QWidget()                       # the box and its small list of presets
        holder = QHBoxLayout(genre)
        holder.setContentsMargins(0, 0, 0, 0)
        holder.setSpacing(4)
        holder.addWidget(self.boxes['genre'], 1)
        self.genre_presets = MenuButton('', tip='Genre presets')
        self.genre_presets.setToolTip('Presets…: pick a common genre.')
        for name in logic.GENRES:
            self.genre_presets.add_action(name, lambda _=False, name=name: self.genre_preset(name))
        holder.addWidget(self.genre_presets)
        explicit_name = label('Explicit')
        self.explicit_box = QComboBox()
        self.explicit_box.setAccessibleName('Explicit')
        explicit_name.setBuddy(self.explicit_box)
        self.explicit_box.setToolTip('Explicit / Clean flag. M4A stores Apple’s flag; MP3, FLAC, Ogg, WAV and AIFF '
                                     'store the iTunes advisory tag. WMA cannot hold it.')
        self.explicit_box.activated.connect(self.explicit_chosen)
        # (name, field) in reading order: Title, Artist / Album, Album Artist / Track Disc Year, Genre / Comment, Explicit
        self.editor_cells: list[tuple[QLabel, QWidget]] = [
            (self.field_labels['title'], self.boxes['title']), (self.field_labels['artist'], self.boxes['artist']),
            (self.field_labels['album'], self.boxes['album']),
            (self.field_labels['album_artist'], self.boxes['album_artist']),
            (self.field_labels['track'], numbers), (self.field_labels['genre'], genre),
            (self.field_labels['comment'], self.boxes['comment']), (explicit_name, self.explicit_box)]
        for number, (name, field) in enumerate(self.editor_cells):
            row, col = divmod(number, 2)
            grid.addWidget(name, row, col * 2)
            grid.addWidget(field, row, col * 2 + 1)
            # The two columns of boxes share the room equally: no box asks for more than its minimum (Track, Disc
            # and Year together would otherwise take most of it and squeeze Artist and Genre on a small window).
            field.setMinimumWidth(max(field.minimumSizeHint().width(), 90))
            field.setSizePolicy(QSizePolicy.Policy.Ignored, field.sizePolicy().verticalPolicy())
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        fields_box = QVBoxLayout()
        fields_box.addLayout(grid)
        fields_box.addStretch()
        editor_layout.addLayout(fields_box, 1)

        cover_box = QVBoxLayout()
        cover_box.addWidget(label('Cover', 'section'))
        self.cover_preview = QLabel()
        self.cover_preview.setFixedSize(112, 112)
        self.cover_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_preview.setStyleSheet(f'background: {theme.INPUT}; border: 1px solid {theme.BORDER}; '
                                         f'border-radius: 8px; color: {theme.DIM};')
        cover_box.addWidget(self.cover_preview, 0, Qt.AlignmentFlag.AlignHCenter)
        self.cover_caption = label('No track selected', 'dim')
        self.cover_caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cover_box.addWidget(self.cover_caption)
        cover_buttons = QHBoxLayout()
        self.cover_button = button('Set…', self.set_cover, 'ghost', 'Choose a JPEG or PNG for the selected tracks.')
        self.remove_cover_button = button('Remove', self.remove_cover, 'ghost',
                                          'Remove the cover from the selected tracks.')
        cover_buttons.addWidget(self.cover_button)
        cover_buttons.addWidget(self.remove_cover_button)
        cover_box.addLayout(cover_buttons)
        cover_box.addStretch()
        editor_layout.addLayout(cover_box)

        layout.addWidget(self.view, 1)
        layout.addWidget(editor)

        # ----- bottom: Play, Send to Convert, Export for ▾ on the left; the saves on the right; the status under -----
        foot = self.foot = FlowRow()
        self.play_button = button('Play', lambda: self.play_selected(True), 'ghost',
                                  'Play the selected songs in the Player (right-click for Add to queue). '
                                  'Plays the file as it is saved on disk, without unsaved edits.')
        foot.addWidget(self.play_button)
        self.send_button = button('Send to Convert', self.send_to_convert, 'ghost',
                                  'Open the selected files (or all) in Convert.')
        foot.addWidget(self.send_button)
        self.explicit_choice = False        # "Mark as Explicit" in the export window, remembered for the next one
        self.export_button = MenuButton('Export for', tip='Export the selected files (or all) for Apple Music or '
                                                          'Spotify.', up=True)
        self.apple_action = self.export_button.add_action(
            'Apple Music', lambda: self.export(logic.APPLE),
            'Saves your changes, then asks for a folder name, cover and Explicit.\n'
            'AAC 256 kbps .m4a (AAC files are copied without re-encoding) into a new folder in “Apple Export”. '
            'Uses the selected files (or all).')
        self.spotify_action = self.export_button.add_action(
            'Spotify', lambda: self.export(logic.SPOTIFY),
            'Saves your changes, then asks for a folder name, cover and Explicit.\n'
            'MP3 320 kbps (MP3 files are copied without re-encoding), ID3v2.3 tags and one square JPEG cover, into a '
            'new folder in “Spotify Export”.\nUses the selected files (or all).')
        foot.addWidget(self.export_button)
        foot.add_stretch()
        self.cancel_button = button('Cancel', self.cancel, 'danger')
        self.cancel_button.setVisible(False)
        foot.addWidget(self.cancel_button)
        self.save_selected_button = button('Save selected', lambda: self.save(self.selected()), None,
                                           'Saved files go to “Tagged”; your originals are never changed.')
        foot.addWidget(self.save_selected_button)
        self.save_all_button = button('Save all changes', lambda: self.save(self.model.tracks), 'primary',
                                      'Saved files go to “Tagged”; your originals are never changed.')
        foot.addWidget(self.save_all_button)
        # Ctrl+S works even while the button is dimmed, so it can say "Nothing to save."
        add_shortcut(self, 'Ctrl+S', lambda: self.save(self.model.tracks), shown_on=self.save_all_button)
        layout.addLayout(foot)
        self.status = label('', 'dim', wrap=True)
        layout.addWidget(self.status)

        self.update_editor()

    # ----- helpers -----
    def selected(self) -> list[logic.Track]:
        """The selected tracks in the order shown; a selected folder counts as all its tracks."""
        chosen: set[int] = set()
        for index in self.view.selectionModel().selectedRows():
            node = self.model.node_at(index)
            for track in (node.tracks if isinstance(node, Group) else [node]):
                chosen.add(id(track))
        return [track for track in self.model.tracks if id(track) in chosen]

    def _double_clicked(self, index):
        track = self.model.track_at(index)
        if track is not None:                   # a folder row just opens or closes
            show_file(track.path, self)

    def busy(self) -> bool:
        """True from starting a job until its results have been taken in."""
        return self._busy

    def update_counts(self):
        tracks = self.model.tracks
        changed = sum(t.changed for t in tracks)
        parts = [f'{len(tracks)} track{"s" if len(tracks) != 1 else ""}'] if tracks else []
        if self.selected():
            parts.append(f'{len(self.selected())} selected')
        if changed:
            parts.append(f'{changed} unsaved')
        self.counts.setText('  ·  '.join(parts))
        self.counts.setVisible(bool(parts))
        self._update_saves(changed)

    def _update_saves(self, changed: int):
        """The editor's header line and the Save buttons follow the unsaved edits: "Editing 2 songs · 1 not saved
        yet", and Save selected / Save all changes stay dimmed until there is something to save."""
        chosen = self.selected()
        if changed:
            self.editor_hint.setText(f'· {changed} not saved yet')
        else:
            self.editor_hint.setText('· changes are kept until you save' if chosen else '')
        idle = not self.busy()
        self.save_all_button.setEnabled(idle and bool(changed))
        self.save_selected_button.setEnabled(idle and any(t.changed for t in chosen))

    def refresh(self):
        self.model.refresh()
        self.update_counts()

    def set_busy(self, busy: bool):
        self._busy = busy
        for widget in (self.editor, self.remove_button, self.clear_button, self.sort_button, self.reorder_button,
                       self.export_button, self.add_files_button, self.add_folder_button):
            widget.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        self.view.setSortingEnabled(not busy and not self.view.reorder)
        if not busy:
            self.update_editor()

    # ----- loading -----
    def accept_files(self, paths) -> str | None:
        """Files sent or dropped here. Returns None when they are being added, or why not (busy). The files given
        (not the contents of folders) are selected afterwards, also when they were already in the list, so Edit tags
        in the Player lands on exactly that song (UX-18)."""
        self._select_after = {os.path.normcase(os.path.realpath(p)) for p in paths if os.path.isfile(p)}
        refusal = self.load(paths)
        if refusal:
            self._select_after = set()
        return refusal

    def add_files(self):
        if self.busy():                             # Ctrl+O while busy: say so instead of opening the picker
            self.status.setText(busy_note('Library & Tags'))
            return
        files, _ = QFileDialog.getOpenFileNames(self, 'Add audio files', '', AUDIO_FILTER)
        if files:
            self.load(files)

    def add_folder(self):
        if self.busy():
            self.status.setText(busy_note('Library & Tags'))
            return
        folder = QFileDialog.getExistingDirectory(self, 'Add every audio file in this folder (and subfolders)')
        if folder:
            self.load([folder])

    def load(self, paths) -> str | None:
        """Read the files' tags in the background. Returns None, or why nothing is added (busy)."""
        if self.busy():
            note = busy_note('Library & Tags')
            self.status.setText(note)
            return note
        known = {str(t.path).casefold() for t in self.model.tracks}

        def work(job):
            folder_of = {}
            found, skipped, _ = logic.collect(paths, folder_of=folder_of)
            files = [f for f in found if str(f).casefold() not in known]
            tracks = []
            for number, file in enumerate(files):
                job.token.check()
                if number % 10 == 0:
                    job.report(number / max(1, len(files)) * 100, f'Reading {number + 1} of {len(files)}')
                try:
                    tracks.append(logic.load_track(file))
                except MultitoolError as error:
                    skipped.append(f'{file.name} ({error})')
            job.report(100, f'Read {len(tracks)} file(s)' + (f', skipped {len(skipped)}' if skipped else ''))
            return tracks, skipped, folder_of, len(found) - len(files)

        self.job = self.ctx.jobs.submit(f'Read {len(paths)} item(s)', 'Library', work,
                                        on_done=self._loaded)
        self.set_busy(True)
        self.status.setText('Reading tags…')
        return None

    def _loaded(self, result):
        self.set_busy(False)
        if result is None:
            if self.job is not None and self.job.state == 'Cancelled':
                self.status.setText('Adding files was cancelled. Nothing was added.')
            else:
                self.status.setText('Adding files failed: ' + ((self.job.error if self.job else '') or 'unknown problem')
                                    + ' (Activity → Details… has more).')
            return
        tracks, skipped, folder_of, already = result
        for folder, found in group_by_folder(folder_of, tracks, lambda track: track.path):
            # a folder's tracks are shown in album order; tracks added one by one stay in the order given
            self.model.add(logic.album_order(found) if folder is not None else found, folder)
        self.update_counts()
        self.status.setText(intake_note(len(tracks), already, len(skipped)) + f' {len(self.model.tracks)} in the list.')
        wanted, self._select_after = getattr(self, '_select_after', set()), set()
        if wanted:
            self.select_paths(wanted)
        if skipped:
            listing = '\n'.join(skipped[:40]) + (f'\n…and {len(skipped) - 40} more' if len(skipped) > 40 else '')
            QMessageBox.information(self, 'Skipped files', f'Skipped {len(skipped)} file(s):\n\n{listing}')

    def select_paths(self, wanted: set[str]):
        """Select (and scroll to) the tracks at these paths (normalised with normcase + realpath), new or not."""
        found = [t for t in self.model.tracks if os.path.normcase(os.path.realpath(t.path)) in wanted]
        if not found:
            return
        selection = QItemSelection()
        for track in found:
            index = self.model.index_of(track)
            selection.select(index, index.siblingAtColumn(len(COLUMNS) - 1))
        for track in found:                         # a song inside a closed folder row: open the row
            parent = self.model.parent(self.model.index_of(track))
            if parent.isValid():
                self.view.expand(parent)
        self.view.selectionModel().select(selection, QItemSelectionModel.SelectionFlag.ClearAndSelect)
        self.view.setCurrentIndex(self.model.index_of(found[0]))
        self.view.scrollTo(self.model.index_of(found[0]))
        self.update_editor()

    def remove_selected(self):
        chosen = self.selected()
        if not chosen:
            return
        unsaved = sum(t.changed for t in chosen)
        if unsaved and not confirm(self, 'Remove from list',
                                   f'{unsaved} of these have unsaved changes. Remove them anyway? '
                                   'Files on disk are not deleted.'):
            return
        self.model.remove(chosen)
        self.update_editor()

    def clear_list(self):
        if any(t.changed for t in self.model.tracks) and not confirm(
                self, 'Clear list', 'Discard unsaved tag and cover changes and clear the list? '
                                    'Files on disk are not deleted.'):
            return
        self.model.remove(list(self.model.tracks))
        self.update_editor()
        self.status.setText('Cleared the list. No files were deleted.')

    # ----- ordering -----
    def sort_by_album(self):
        self.view.header().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.model.set_order(logic.album_order(self.model.tracks))

    def toggle_reorder(self):
        on = self.reorder_button.isChecked()
        self.view.reorder = on
        self.view.setSortingEnabled(not on)
        if on:
            self.view.header().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
            self.status.setText(f'Reorder mode: drag the selected rows, or press {system.ALT_KEY}+Up/Down. '
                                'Tracks move inside their folder. Track numbers follow.')
        else:
            self.status.setText('Reorder mode off.')

    def move_selected_to(self, target: int):
        moving = self.selected()
        if not moving or self.busy():
            return
        if not self.model.can_move(moving, target):
            self.status.setText('Tracks can only be moved inside their own folder (or among the tracks '
                                'that were added one by one).')
            return
        self._apply_order(logic.move_block(self.model.tracks, moving, target), moving)

    def move_selected_by(self, step: int):
        moving = self.selected()
        if not moving or self.busy():
            return
        rows = [self.model.flat_position(t) for t in moving]
        target = min(rows) - 1 if step < 0 else max(rows) + 2
        if target < 0 or target > len(self.model.tracks) or not self.model.can_move(moving, target):
            return
        self._apply_order(logic.move_block(self.model.tracks, moving, target), moving)

    def _apply_order(self, order, moving):
        self.model.set_order(order)
        logic.renumber(self.model.tracks)
        selection = QItemSelection()
        for track in moving:
            selection.select(self.model.index_of(track, 0), self.model.index_of(track, len(COLUMNS) - 1))
        self.view.selectionModel().select(selection, QItemSelectionModel.SelectionFlag.ClearAndSelect)
        self.refresh()
        self.update_editor()

    # ----- editor -----
    def _field_box(self, key: str) -> QLineEdit:
        """One field's text box and its name (``field_labels``). Typing sets the field on every selected track."""
        name = label(LABELS[key])
        self.field_labels[key] = name
        box = FieldEdit()
        name.setBuddy(box)
        box.setAccessibleName(LABELS[key])
        box.setProperty('field', key)
        box.textEdited.connect(lambda text, key=key: self.field_edited(key, text))
        # Shown on a field whose selected tracks had different values, once it was typed in: puts each track's own
        # value back.
        # A real button inside the box (v.8.4.0): Qt's own in-box action had no hover look (owner's button rule).
        keep = add_box_button(box, QIcon(icons.line_icon('undo', theme.TEXT, 16)), 'Keep individual values',
                              'Keep individual values: put back each track’s own value for this field.',
                              lambda key=key: self.keep_individual(key))
        self.keep_actions[key] = keep
        return box

    def update_editor(self, *_):
        chosen = self.selected()
        self.update_counts()
        has = bool(chosen) and not self.busy()
        self.editor_heading.setText(f'Editing {len(chosen)} song{"s" if len(chosen) != 1 else ""}' if chosen
                                    else 'Select songs to edit')
        self.loading = True
        self.snapshot = {id(t): dict(t.current) for t in chosen}
        self.mixed = set()
        for key, box in self.boxes.items():
            box.setEnabled(has)
            value = logic.shared_value(chosen, key) if chosen else ''
            if value == logic.KEEP_TEXT:            # the tracks differ: an empty box that says so, not a value
                self.mixed.add(key)
                value = ''
            box.setText(value)
            box.setPlaceholderText(MIXED_TEXT if key in self.mixed else '')
            box.setCursorPosition(0)
            self.keep_actions[key].setVisible(False)
        self.genre_presets.setEnabled(has)
        self.explicit_box.clear()
        able = [t for t in chosen if t.can_explicit]
        if able:
            value = logic.shared_value(able, 'explicit')
            if value == logic.KEEP_TEXT:
                self.explicit_box.addItem(MIXED_TEXT)
                value = MIXED_TEXT
            self.explicit_box.addItems([NONE_TEXT, 'Explicit', 'Clean'])
            self.explicit_box.setCurrentText(value or NONE_TEXT)
        elif chosen:
            self.explicit_box.addItem('n/a (WMA)')
        self.explicit_box.setEnabled(has and bool(able))
        for widget in (self.number_button, self.revert_button, self.clear_meta_button,
                       self.cover_button, self.remove_cover_button):
            widget.setEnabled(has)
        self.loading = False
        self._mark_edited(chosen)
        self.update_cover(chosen)

    def _mark_edited(self, chosen):
        """A field with unsaved edits on a selected track says so in words (its name gets " •" and screen readers hear
        "edited, not saved"), not only through the amber row colour (UX-13)."""
        for key, name in self.field_labels.items():
            edited = any(t.current.get(key, '') != t.original.get(key, '') for t in chosen)
            name.setText(LABELS[key] + (EDITED_MARK if edited else ''))
            name.setToolTip('Edited, not saved yet' if edited else '')
            self.boxes[key].setAccessibleName(LABELS[key] + (', edited, not saved' if edited else '')
                                              + (', multiple values' if key in self.mixed else ''))
            set_role(name, 'warning' if edited else None)

    def keep_individual(self, key: str):
        """Put back each selected track's own value for a field whose tracks had different values."""
        logic.apply_edit(self.selected(), key, logic.KEEP_TEXT, self.snapshot)
        self.loading = True
        self.boxes[key].setText('')
        self.loading = False
        self.keep_actions[key].setVisible(False)
        self.refresh()
        self._mark_edited(self.selected())

    def update_cover(self, chosen):
        if not chosen:
            self.cover_preview.setPixmap(QPixmap())
            self.cover_preview.setText('')
            self.cover_caption.setText('No track selected')
            return
        self._cover_request += 1
        request, first, several = self._cover_request, chosen[0].snapshot(), len(chosen) > 1
        if first.cover is not logic.KEEP:           # a pending change is in memory: nothing to read
            self._cover_ready(request, *logic.preview_cover(first), several)
            return
        self.cover_preview.setPixmap(QPixmap())
        self.cover_preview.setText('…')
        self.cover_caption.setText('Reading the cover…')

        def read():                                 # the file may be on a slow drive: never on the window's thread
            try:
                data, caption = logic.preview_cover(first)
            except OSError:
                data, caption = None, 'Preview unavailable'
            try:
                self._cover_relay.ready.emit(request, data, ('First selected track: ' + caption[0].lower()
                                                             + caption[1:]) if several else caption)
            except RuntimeError:                    # the window closed meanwhile
                pass
        threading.Thread(target=read, name='cover preview', daemon=True).start()

    def _cover_ready(self, request: int, data, caption: str, several: bool = False):
        """Show a cover, unless the selection changed since it was asked for (a late answer is dropped)."""
        if request != self._cover_request:
            return
        if several and not caption.startswith('First selected track'):
            caption = 'First selected track: ' + caption[0].lower() + caption[1:]
        pixmap = QPixmap()
        if data and pixmap.loadFromData(data):
            self.cover_preview.setPixmap(pixmap.scaled(self.cover_preview.size() - QSize(8, 8),
                                                       Qt.AspectRatioMode.KeepAspectRatio,
                                                       Qt.TransformationMode.SmoothTransformation))
        else:
            self.cover_preview.setPixmap(QPixmap())
            self.cover_preview.setText('No cover' if not data else 'Preview\nunavailable')
        self.cover_caption.setText(caption)

    def field_edited(self, key: str, text: str):
        """Typing sets this one field on every selected track (an emptied box removes the tag). Clicking into or
        leaving a field changes nothing."""
        if self.loading:
            return
        logic.apply_edit(self.selected(), key, text, self.snapshot)
        if key in self.mixed:
            self.keep_actions[key].setVisible(True)
        self.refresh()
        self._mark_edited(self.selected())

    def genre_preset(self, genre: str):
        """A genre picked from the presets list beside the Genre box."""
        self.boxes['genre'].setText(genre)
        self.field_edited('genre', genre)

    def explicit_chosen(self, _index):
        if self.loading:
            return
        text = self.explicit_box.currentText()
        value = logic.KEEP_TEXT if text == MIXED_TEXT else '' if text == NONE_TEXT else text
        logic.apply_edit(self.selected(), 'explicit', value, self.snapshot)
        self.refresh()
        self._mark_edited(self.selected())

    def number_tracks(self):
        chosen = self.selected()
        if chosen:
            logic.number_tracks(chosen)
            self.refresh()
            self.update_editor()
            self.status.setText(f'Numbered {len(chosen)} track(s). Save to write them.')

    def revert_selected(self):
        for track in self.selected():
            track.revert()
        self.refresh()
        self.update_editor()

    def clear_metadata(self):
        chosen = self.selected()
        if not chosen or not confirm(self, 'Clear all metadata',
                                     f'Clear ALL metadata from {len(chosen)} selected track(s)?\n\nTitles, artists, '
                                     'Explicit flags, artwork and every other tag are removed. The audio is kept.\n\n'
                                     'Nothing happens until you click Save, and your originals are never changed.'):
            return
        logic.clear_metadata(chosen)
        self.refresh()
        self.update_editor()
        self.status.setText(f'Metadata removal queued for {len(chosen)} track(s). Click Save to apply.')

    def set_cover(self):
        chosen = self.selected()
        if not chosen:
            return
        path, _ = QFileDialog.getOpenFileName(self, 'Choose cover art', '', 'Images (*.jpg *.jpeg *.png)')
        if not path:
            return
        try:
            logic.set_cover(chosen, Path(path).read_bytes())
        except (OSError, MultitoolError) as error:
            QMessageBox.warning(self, 'Cover art', str(error))
            return
        self.refresh()
        self.update_cover(chosen)
        self.status.setText(f'Cover queued for {len(chosen)} track(s). Save (or export) to use it.')

    def remove_cover(self):
        chosen = self.selected()
        logic.remove_cover(chosen)
        self.refresh()
        self.update_cover(chosen)

    def context_menu(self, point):
        index = self.view.indexAt(point)
        if not index.isValid():
            return
        node = self.model.node_at(index)
        shown = node.folder if isinstance(node, Group) else node.path          # a folder row shows its folder
        menu = QMenu(self)
        play = QAction('Play', menu)
        play.triggered.connect(lambda: self.play_selected(True))
        menu.addAction(play)
        queue = QAction('Add to queue', menu)
        queue.triggered.connect(lambda: self.play_selected(False))
        menu.addAction(queue)
        menu.addSeparator()
        reveal = QAction(f'Show in {system.FILE_MANAGER}', menu)
        reveal.triggered.connect(lambda: show_file(shown, self))
        menu.addAction(reveal)
        remove = QAction('Remove from list', menu)
        remove.triggered.connect(self.remove_selected)
        menu.addAction(remove)
        menu.exec(self.view.viewport().mapToGlobal(point))

    # ----- saving -----
    def save(self, tracks, then=None):
        """Save the changed tracks. ``then()`` runs afterwards (the exports use it), unless saving was
        cancelled, nothing saved, or the person chose not to go on after a failure."""
        if self.busy():
            return
        todo = [t for t in tracks if t.changed]
        if not todo:
            self.status.setText('Nothing to save.')
            if then is not None:
                then()
            return
        pairs = [(t, t.snapshot()) for t in todo]
        guard = self.ctx.guard()
        outcomes = []       # filled by the job; also read after Cancel, so files already saved are not lost

        def work(job):
            def report(done, total, name):
                job.report(done / total * 100, f'Saved {done} of {total}: {name}')

            outcomes.extend(logic.save_many([copy for _, copy in pairs], guard, cancel=job.token, log=job.log,
                                            report=report))
            job.token.check()
            failed = sum(not isinstance(r, logic.Saved) for r in outcomes)
            job.report(100, f'Saved {len(outcomes) - failed}' + (f', {failed} failed' if failed else ''))
            return outcomes

        self.job = self.ctx.jobs.submit(f'Save {len(todo)} file(s)', 'Library', work,
                                        on_done=lambda results: self._saved(pairs, results, outcomes, then))
        self.set_busy(True)
        self.status.setText(f'Saving {len(todo)} file(s)…')

    def _saved(self, pairs, results, partial=(), then=None):
        self.set_busy(False)
        if results is None:
            # Cancelled (or failed): files that were already saved still point the list at their copies.
            saved = 0
            for (track, _), outcome in zip(pairs, partial):
                if isinstance(outcome, logic.Saved):
                    logic.apply_saved(track, outcome)
                    saved += 1
            if saved:
                self.refresh()
                self.update_editor()
            self.status.setText(f'Saving was cancelled or failed after {saved} file(s); '
                                'files not yet saved keep their edits.')
            return
        errors = []
        for (track, _), outcome in zip(pairs, results):
            if isinstance(outcome, logic.Saved):
                logic.apply_saved(track, outcome)
            else:
                track.status = 'Failed'
                errors.append(f'{track.path.name}: {outcome}')
        self.refresh()
        self.update_editor()
        done = len(results) - len(errors)
        self.status.setText(f'Saved {done} of {len(results)} file(s) to “{safety.TAGGED}” (or updated the '
                            f'app’s own files). {len(errors)} failed.')
        if then is not None:
            if errors and not confirm(self, 'Some changes were not saved',
                                      'These files could not be saved, so they will not be exported:\n\n'
                                      + '\n\n'.join(errors[:15]) + '\n\nExport the other files?',
                                      default_no=False):
                return
            then()
        elif errors:
            QMessageBox.warning(self, 'Save errors', 'These files were NOT saved:\n\n' + '\n\n'.join(errors[:30]))

    # ----- exports -----
    def export(self, target: logic.ExportTarget):
        """Ask for the folder name, cover, Explicit and which tracks FIRST; only after the person confirms are the
        ticked tracks' unsaved edits saved (unticked tracks are never touched), then they are exported (UX-01).
        Cancelling the window saves nothing and keeps every edit."""
        if self.busy():
            return
        tracks = self.selected() or list(self.model.tracks)
        if not tracks:
            self.status.setText('Add some files first.')
            return
        dialog = ExportDialog(self, self.ctx, target, tracks, explicit=self.explicit_choice)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            unsaved = sum(t.changed for t in tracks)
            self.status.setText(f'{target.name} export cancelled. Nothing was saved'
                                + (f'; your {unsaved} unsaved edit(s) are still here.' if unsaved else '.'))
            return
        choice = dialog.choice()
        self.explicit_choice = choice.explicit
        changed = [t for t in choice.tracks if t.changed]
        if changed:     # save just these; a file that cannot be saved is named and left out (save asks first)
            self.save(changed, then=lambda: self._export_saved(target, choice))
        else:
            self._run_export(target, choice)

    def _export_saved(self, target: logic.ExportTarget, choice: ExportChoice):
        ready = [t for t in choice.tracks if not t.changed]    # a file that could not be saved is left out
        if not ready:
            self.status.setText(f'{target.name} export stopped: none of the ticked files could be saved.')
            return
        self._run_export(target, dataclasses.replace(choice, tracks=ready))

    def _run_export(self, target: logic.ExportTarget, choice: ExportChoice):
        copies = [t.snapshot() for t in choice.tracks]
        guard = self.ctx.guard()

        def work(job):
            def report(done, total, name):
                job.report(message=f'{done + 1} of {total}: {name}')
            results, path = logic.export_many(copies, target, guard, explicit=choice.explicit, cancel=job.token,
                                              log=job.log, report=report, progress=lambda p: job.report(p),
                                              folder_name=choice.name, album=choice.name, cover=choice.cover)
            failed = sum(bool(r.error) for r in results)
            job.report(100, f'Exported {len(results) - failed}' + (f', {failed} failed' if failed else ''))
            return results, path

        self.job = self.ctx.jobs.submit(f'{target.name} export: {choice.name} ({len(copies)})', 'Library', work,
                                        on_done=lambda result: self._exported(target, result, choice))
        self.set_busy(True)
        self.status.setText(f'Exporting {len(copies)} file(s) for {target.name} into “{choice.name}”…')

    def _exported(self, target, result, choice: ExportChoice | None = None):
        self.set_busy(False)
        job = self.job
        cancelled = job is not None and job.state == 'Cancelled'
        if result is None and cancelled and job.result:
            result = job.result         # Cancel keeps the finished files: export_many still returned them (UX-03)
        if result is None:
            if cancelled:
                self.status.setText(f'{target.name} export cancelled before any file was finished.')
            else:
                self.status.setText(f'{target.name} export failed: {(job.error if job else "") or "unknown problem"}')
            return
        results, report = result
        done = [r for r in results if r.path]
        failed = [r for r in results if r.error]
        asked = len(choice.tracks) if choice is not None else len(results)
        folder = done[0].path.parent if done else None
        where = str(Path(target.subfolder, folder.name)) if folder else target.subfolder     # this system's separator
        if cancelled:
            self.status.setText(f'{target.name} export cancelled: {len(done)} exported into “{where}”, '
                                f'{len(failed)} failed, {asked - len(results)} not exported. Report: {report.name}')
        else:
            self.status.setText(f'{target.name}: exported {len(done)} into “{where}”, failed {len(failed)}. '
                                f'Report: {report.name}')
        box = QMessageBox(self)
        box.setWindowTitle(f'{target.name} export' + (' cancelled' if cancelled else ''))
        text = (f'Cancelled. {len(done)} file(s) were finished and kept in “{where}”; '
                f'{asked - len(results)} were not exported.' if cancelled else f'Exported {len(done)} file(s) to “{where}”.')
        if failed:
            text += f'\n\n{len(failed)} failed:\n' + '\n'.join(f'{r.source.name}: {r.error}' for r in failed[:15])
        if target is logic.SPOTIFY and choice is not None and choice.explicit:
            text += '\n\nThe Explicit tag was written, but Spotify won’t show an E badge for local files.'
        box.setText(text)
        open_button = box.addButton('Open export folder', QMessageBox.ButtonRole.AcceptRole)
        report_button = box.addButton('Open report', QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Close)
        box.exec()
        if box.clickedButton() is open_button:
            show_file(folder or report, self)
        elif box.clickedButton() is report_button:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(report)))      # the system's text editor

    def cancel(self):
        if self.job is not None:
            self.job.cancel()

    def play_selected(self, now: bool = True):
        """Play (or only queue) the selected songs in the Player, as they are on disk."""
        chosen = self.selected()
        if not chosen:
            self.status.setText('Select the songs to play first.')
            return
        paths = [t.path for t in chosen]
        text = play_note(paths, self.ctx.bus.play_files(paths, now=now), now=now)
        unsaved = sum(t.changed for t in chosen)
        if unsaved:
            text += f' It plays the saved file; {unsaved} unsaved edit{"" if unsaved == 1 else "s"} not included.'
        self.status.setText(text)

    def send_to_convert(self):
        """Send the selected tracks (or all) to Convert. Convert reads files on disk, so unsaved edits are never sent
        silently: the person chooses to save them first or to send the saved files without them (UX-18)."""
        tracks = list(self.selected() or self.model.tracks)
        unsaved = [t for t in tracks if t.changed]
        if unsaved:
            answer = self.ask_unsaved_for_convert(len(unsaved))
            if answer is None:
                return
            if answer == 'save':
                self.save(unsaved, then=lambda: self._send_to_convert(tracks, left_out=sum(t.changed for t in tracks)))
                return
        self._send_to_convert(tracks, left_out=len(unsaved))

    def ask_unsaved_for_convert(self, count: int) -> str | None:
        """'save', 'as_is' or None (cancel). A separate method so tests can answer it."""
        box = QMessageBox(QMessageBox.Icon.Question, 'Unsaved edits',
                          f'{count} of the tracks to convert have unsaved edits. Convert works from the files on disk, '
                          'so those edits are only included if they are saved first.', parent=self)
        save = box.addButton('Save edits and send', QMessageBox.ButtonRole.AcceptRole)
        as_is = box.addButton('Send saved files', QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(save)
        box.exec()
        return {id(save): 'save', id(as_is): 'as_is'}.get(id(box.clickedButton()))

    def _send_to_convert(self, tracks, left_out: int = 0):
        refusal = self.ctx.bus.send('converter', [str(t.path) for t in tracks])
        if refusal:
            self.status.setText(refusal)
        elif left_out:
            self.status.setText(f'Sent {len(tracks)} file(s) to Convert as they are on disk; {left_out} unsaved '
                                f'edit{"" if left_out == 1 else "s"} not included.')

    def can_close(self) -> bool:
        unsaved = sum(t.changed for t in self.model.tracks)
        return not unsaved or confirm(self, 'Unsaved changes',
                                      f'{unsaved} file(s) in Library & Tags have unsaved changes. Close anyway?')
