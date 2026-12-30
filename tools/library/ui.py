"""Library & Tags tab: the tag table, the editor panel, cover art, saving and the Apple Music / Spotify exports."""
from __future__ import annotations

import dataclasses
import os
import threading
from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import (QAbstractItemModel, QBuffer, QByteArray, QEvent, QIODevice, QItemSelection, QItemSelectionModel,
                            QItemSelectionRange, QModelIndex, QPoint, QRect, QSize, Qt, QObject, QTimer, QUrl, Signal)
from PySide6.QtGui import (QAction, QBrush, QColor, QDesktopServices, QFont, QIcon, QImage, QImageReader, QKeySequence,
                           QPainter, QPalette, QPen, QPixmap)
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox, QScrollArea, QSizePolicy, QStyle,
                               QStyleOptionViewItem, QTreeView, QVBoxLayout, QWidget)

from core import icons, media, safety, system, tags, theme
from core import texts as core_texts
from core.bus import busy_note, intake_note, play_note
from core.buttonlayout import ButtonLayout, Groups
from core.errors import MultitoolError
from core.folders import folder_title, group_by_folder
from core.columns import Columns
from core.details import add_details_action, add_details_key, show_details
from core.flow import FlowRow
from core.foldertree import folder_icon
from core.intake import not_added, show_skipped
from core.narrow import SCROLL_BAR, OneLine
from core.rowfold import FoldingRows
from core.sendto import add_send_menu, send_files
from core.settings import ASK_ORIGINALS, SAVE_TO_ORIGINALS
from core.toolkit import Context
from core.widgets import (STATUS_ROLE, EmptyState, MenuButton, RowDelegate, StatusDelegate, add_box_button,
                          add_shortcut, button, confirm, divider, fade_new_rows, file_manager_name, footer, info, label,
                          page, row_line, set_icon, set_role, shortcut_text, show_file, status_width, style_table)

from . import logic, recovery, rename, texts
from .export_ui import ExportChoice, ExportDialog
from .find import FindBar, found
from .history import History
from .recovery import RecoveryFile, entry_of
from .pictures import has_picture, picture_in
from .rename_ui import RenameDialog
from .tidy_ui import TidyDialog

# (key, English header, width). The English header is what is remembered for hidden columns; the header shown comes from
# ``texts`` (``column_name``). Width 0 = shares the free space. Comment (it is in the editor) and Format (the file name's
# extension says it) start hidden, so every column fits without a sideways scroll at the usual 1440×900 window
# (redesign step 6); v.8.5.0 (style tile): Album Artist, Disc, Explicit and Cover too (all four are in the editor), so
# the file names and titles have room; Columns… shows them.
COLUMNS = [('file', 'File', 200), ('title', 'Title', 0), ('artist', 'Artist', 0), ('album', 'Album', 0),
           ('album_artist', 'Album Artist', 0), ('track', 'Track', 54), ('disc', 'Disc', 48),
           ('date', 'Year', 64), ('genre', 'Genre', 96), ('comment', 'Comment', 90),
           ('bpm', 'BPM', 56), ('key', 'Key', 56),
           ('explicit', 'Explicit', 76), ('cover', 'Cover', 64), ('format', 'Format', 84), ('status', 'Status', 96)]
HIDDEN_COLUMNS = {'album_artist', 'disc', 'comment', 'bpm', 'key', 'explicit', 'cover', 'format'}
ADDED_COLUMNS = {'bpm', 'key'}       # new in v.8.10.0: hidden also for someone who chose his columns before
PAGE_MARGINS = 56           # px: the page's left + right margins (28 + 28)
MIN_IDENTITY = 110          # px: Title, Artist, Album and Album Artist start at least this wide
IDENTITY_COLUMNS = ('title', 'artist', 'album', 'album_artist')   # they share the spare width
WEIGHTS = {'file': 1.2, 'title': 1.5, 'artist': 1, 'album': 1, 'album_artist': 1, 'genre': 0.6}     # by these shares
RIGHT_ALIGNED = {'track', 'disc', 'date', 'bpm'}                        # numbers line up on the right (UX-12)
# The editor's text boxes, in reading order (two to a row; Track, Disc and Year share one row's cell).
FIELD_ORDER = ('title', 'artist', 'album', 'album_artist', 'track', 'disc', 'date', 'genre', 'comment', 'bpm', 'key')
EDITED_MARK = ' •'                            # after a field's name while it has unsaved edits
STATUS_COLUMN = next(c for c, (key, _n, _w) in enumerate(COLUMNS) if key == 'status')
LABEL_WIDTH = 88            # px: the editor's names stand right-aligned in a column this wide (style tile)
NUMBER_WIDTH = 72           # px: Track, Disc and Year are small boxes (style tile)
SMALL_FIELDS = ('track', 'disc', 'date', 'bpm', 'key')
KEEP_EDITS_MS = 2000        # at most this long after an edit it is in the recovery file
COVER_SIZE = 128            # px: the cover picture beside the fields
LIST_HEIGHT = 128           # px: the list keeps room for a few rows; below that the page scrolls (UX-11)
SMALL_COVER = 72            # px: the same on a low page, so that the fields fit under the list
LOW_PAGE = 660              # px: below this height the page is low (the smallest window's page is 572)
NARROW_PAGE = 860           # px: below this width the page is narrow (the smallest window's page is 749)
NARROW_COVER_TEXT = 112     # px: the words under the cover there, about as wide as its buttons
PAGE_MARGIN = 28            # px: left and right of everything on the page
QUICK_COVER = 300 * 1024    # bytes: a new cover up to this size is shown at once, a larger one is read on a helper thread


def column_name(key: str) -> str:
    """A column's (or editor field's) name in the language in use."""
    return texts.COLUMN_EXTRA.get(key) or texts.FIELD_LABELS[key]


def details_text(track: logic.Track) -> str:
    """A song's Details: where the file is, then every column that says something, hidden ones too."""
    lines = [str(track.path)]
    if track.source not in (None, track.path):
        lines.append(texts.MADE_FROM.format(path=track.source))
    for key, _name, _width in COLUMNS:
        value = '' if key in ('file', 'status') else TrackModel.text(track, key)
        if value:
            lines.append(f'{column_name(key)}: {value}')
    return '\n'.join(lines)


def audio_filter() -> str:
    return (f'{texts.AUDIO_FILES} (' + ' '.join('*' + e for e in tags.SUPPORTED_EXTENSIONS)
            + f');;{texts.ALL_FILES} (*.*)')


class Group:
    """A folder that was added: one row in the list that opens to show the tracks inside it."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.tracks: list[logic.Track] = []
        self.unsaved = 0
        self.failed = 0
        self.shown: int | None = None           # while finding: how many of its songs are shown

    def recount(self):
        self.unsaved = sum(t.changed for t in self.tracks)
        self.failed = len(self.failed_tracks())

    def failed_tracks(self) -> list[logic.Track]:
        return [t for t in self.tracks if t.status.startswith(texts.STATUS_FAILED)]

    def title(self) -> str:
        """The folder's name and size; unsaved and failed tracks are counted here too, since a closed
        folder hides them. The row spans every column, so the whole text fits."""
        parts = [folder_title(self.folder), texts.TRACKS_COUNT.format(count=len(self.tracks)) if self.shown is None
                 else texts.SHOWN_COUNT.format(count=self.shown, total=len(self.tracks))]
        if self.unsaved:
            parts.append(texts.UNSAVED_COUNT.format(count=self.unsaved))
        if self.failed:
            parts.append(texts.FAILED_COUNT.format(count=self.failed))
        return '  ·  '.join(parts)


class TrackModel(QAbstractItemModel):
    """The tracks as a tree: a folder that was added is one row with its tracks under it; tracks added by
    themselves are rows of their own. ``tracks`` is every track in the order shown (folders opened or not); while
    finding (``show_only``) some have no row, and ``rows`` / ``shown_tracks`` are the ones that do."""
    redraw = Signal()                     # the values changed, the rows did not
    reordering = Signal()                 # just before and just after ``set_order``
    reordered = Signal()

    def __init__(self):
        super().__init__()
        self.nodes: list = []                     # top level, in the order shown: a Group, or a track on its own
        self._group_of: dict[int, Group] = {}     # id(track) -> the folder it is in
        self.shown: set[int] | None = None        # while finding: id() of the tracks shown; None = every track
        self._flat: list[logic.Track] | None = None
        self._visible: dict[int, list] = {}       # id(Group), or 0 for the top level -> its rows
        self._rows: dict[int, int] = {}           # id(node) -> its row in its parent (only those that have one)
        self._flat_position: dict[int, int] = {}  # id(track) -> its place in ``tracks``

    # ----- reading -----
    def _ensure(self):
        if self._flat is not None:
            return
        flat, rows, position, visible = [], {}, {}, {0: []}
        for node in self.nodes:
            tracks = node.tracks if isinstance(node, Group) else [node]
            shown = tracks if self.shown is None else [t for t in tracks if id(t) in self.shown]
            if shown:
                rows[id(node)] = len(visible[0])
                visible[0].append(node)
            if isinstance(node, Group):
                visible[id(node)] = shown
                rows.update((id(track), number) for number, track in enumerate(shown))
            for track in tracks:
                position[id(track)] = len(flat)
                flat.append(track)
        self._flat, self._rows, self._flat_position, self._visible = flat, rows, position, visible

    def _changed_structure(self):
        self._flat = None

    @property
    def tracks(self) -> list[logic.Track]:
        self._ensure()
        return self._flat

    def rows(self, group: Group | None = None) -> list:
        """The rows there are: at the top level, or in a folder."""
        self._ensure()
        return self._visible[0 if group is None else id(group)]

    @property
    def shown_tracks(self) -> list[logic.Track]:
        """The tracks that have a row (folders opened or not), in the order shown."""
        return self.tracks if self.shown is None else [t for t in self.tracks if id(t) in self.shown]

    def is_shown(self, node) -> bool:
        self._ensure()
        return id(node) in self._rows

    def groups(self) -> list[Group]:
        return [node for node in self.nodes if isinstance(node, Group)]

    def group_of(self, track) -> Group | None:
        return self._group_of.get(id(track))

    def beside(self, track) -> list[logic.Track]:
        """The songs in the same folder as this one, or, for a song on its own, all the songs on their own."""
        group = self.group_of(track)
        return group.tracks if group is not None else [n for n in self.nodes if not isinstance(n, Group)]

    def flat_position(self, track) -> int:
        self._ensure()
        return self._flat_position[id(track)]

    def node_at(self, index):
        return index.internalPointer() if index.isValid() else None

    def track_at(self, index) -> logic.Track | None:
        node = self.node_at(index)
        return None if node is None or isinstance(node, Group) else node

    def nodes_between(self, parent: QModelIndex, first: int, last: int) -> list:
        """The folders and tracks in these rows (``last`` included) of the list, or of a folder's row."""
        group = self.node_at(parent)
        return self.rows(group)[first:last + 1]

    def index_of(self, node, column: int = 0) -> QModelIndex:
        """The index of a Group or of a track (wherever it is)."""
        self._ensure()
        return self.createIndex(self._rows[id(node)], column, node)

    def rows_of(self, nodes) -> QItemSelection:
        """These folders and tracks as a selection of whole rows, neighbours joined into one block: Qt then has a few
        blocks to look after instead of thousands of rows. Those that are hidden have none."""
        nodes = [node for node in nodes if self.is_shown(node)]
        homes: dict[int, tuple[Group | None, list[int]]] = {}
        for node in nodes:
            group = None if isinstance(node, Group) else self._group_of.get(id(node))
            homes.setdefault(id(group), (group, []))[1].append(self._rows[id(node)])
        selection, last = QItemSelection(), len(COLUMNS) - 1
        for group, rows in homes.values():
            parent = QModelIndex() if group is None else self.index_of(group)
            rows.sort()
            first = 0
            for at in range(1, len(rows) + 1):
                if at == len(rows) or rows[at] != rows[at - 1] + 1:
                    selection.append(QItemSelectionRange(self.index(rows[first], 0, parent),
                                                         self.index(rows[at - 1], last, parent)))
                    first = at
        return selection

    # ----- shape -----
    def index(self, row, column, parent=QModelIndex()):
        if row < 0 or not 0 <= column < len(COLUMNS):
            return QModelIndex()
        if not parent.isValid():
            nodes = self.rows()
            return self.createIndex(row, column, nodes[row]) if row < len(nodes) else QModelIndex()
        group = parent.internalPointer()
        if isinstance(group, Group) and parent.column() == 0 and row < len(self.rows(group)):
            return self.createIndex(row, column, self.rows(group)[row])
        return QModelIndex()

    def parent(self, child):
        node = self.node_at(child)
        group = None if node is None or isinstance(node, Group) else self._group_of.get(id(node))
        return QModelIndex() if group is None else self.index_of(group)

    def rowCount(self, parent=QModelIndex()):
        if not parent.isValid():
            return len(self.rows())
        node = parent.internalPointer()
        return len(self.rows(node)) if isinstance(node, Group) and parent.column() == 0 else 0

    def columnCount(self, parent=QModelIndex()):
        return len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return column_name(COLUMNS[section][0])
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
            text = self.text(track, key)
            return logic.year_of(text) if key == 'date' else text       # (the whole date: tooltip and editor)
        if role == Qt.ItemDataRole.ToolTipRole:
            if key == 'file':
                return str(track.path)
            if key == 'status' and track.status:
                return f'{track.status}: {track.problem}' if track.problem else track.status
            return self.text(track, key) or None
        if role == Qt.ItemDataRole.BackgroundRole and self.edited(track, key):
            return QColor(theme.CHANGED)            # only the cells edited (the Status column says "Unsaved")
        if role == Qt.ItemDataRole.TextAlignmentRole and key in RIGHT_ALIGNED:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.ForegroundRole:
            if key == 'status' and track.status.startswith(texts.STATUS_FAILED):
                return QColor(theme.ERROR)
            if key == 'explicit' and not track.can_explicit:
                return QColor(theme.LIST_DIM)
            if key == 'file':
                return QColor(theme.LIST_DIM)            # the file name is secondary to the tags (style tile)
        if role == STATUS_ROLE and key == 'status':
            return self.status_kind(track)
        if role == Qt.ItemDataRole.UserRole:
            return track.changed
        return None

    @staticmethod
    def edited(track: logic.Track, key: str) -> bool:
        """True when this cell of the track has an unsaved edit (its warm tint)."""
        if key == 'cover':
            return track.cover is not logic.KEEP or (track.clear_all and bool(track.cover_count))
        if key in texts.FIELD_LABELS:
            before, now = track.original.get(key, ''), track.current.get(key, '')
            return now != before or (track.clear_all and bool(before))
        return False

    @staticmethod
    def status_kind(track: logic.Track) -> str | None:
        """The Status cell's look (``core.widgets.STATUS_LOOKS``): failed, unsaved, saved or none."""
        if track.status.startswith(texts.STATUS_FAILED):
            return 'failed'
        if track.changed:
            return 'unsaved'
        if track.status.startswith(texts.STATUS_SAVED):
            return 'saved'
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
            if track.changed and not track.status.startswith(texts.STATUS_FAILED):
                return texts.STATUS_UNSAVED          # short: the Status column is narrow
            return track.status
        if key == 'explicit' and not track.can_explicit:
            return texts.NOT_APPLICABLE
        value = track.current.get(key, '')
        if key == 'date':
            return logic.shown_date(value)
        return texts.EXPLICIT_NAMES.get(value, value) if key == 'explicit' else value

    # ----- changes -----
    def show_only(self, tracks: list[logic.Track] | None):
        """Give only these tracks (and the folders they are in) a row; None = every track."""
        self.beginResetModel()
        self.shown = None if tracks is None else {id(t) for t in tracks}
        self._changed_structure()
        for group in self.groups():
            group.shown = None if tracks is None else len(self.rows(group))
        self.endResetModel()

    def add(self, tracks: list[logic.Track], folder: Path | None = None):
        """Add tracks at the end: on their own, or (with ``folder``) inside that folder's row. Ends finding: what was
        just added must be in sight."""
        if not tracks:
            return
        if self.shown is not None:
            self.show_only(None)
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
        if self.shown is not None:
            self.shown -= ids                       # (another song may get the same id later)
            for group in self.groups():
                group.shown = len(self.rows(group))
        self.endResetModel()

    def refresh(self):
        """Redraw the rows (after an edit or a save), and recount each folder's unsaved and failed tracks. Not with
        ``dataChanged``: for a large block of rows Qt then measures every row again, on every letter typed; the rows
        in sight read their values anew whenever they are drawn."""
        for group in self.groups():
            group.recount()
        self.redraw.emit()

    def set_order(self, tracks: list[logic.Track]):
        """Show the same tracks in the order given, keeping the selection on the same tracks. Inside a folder
        the tracks follow that order; folders keep their places, and tracks that are on their own take
        turns in their own places."""
        self.reordering.emit()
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
        self.reordered.emit()

    def sort(self, column, order=Qt.SortOrder.AscendingOrder):
        if not 0 <= column < len(COLUMNS) or COLUMNS[column][0] == 'status':
            return
        self.set_order(logic.sort_by_column(self.tracks, COLUMNS[column][0], order == Qt.SortOrder.DescendingOrder))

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


class TrackView(FoldingRows, QTreeView):
    """The list of tracks. In reorder mode, tracks can be dragged (or moved with Alt+Up/Down) inside their folder."""
    move_requested = Signal(int)          # place (in the model's ``tracks``) the selected tracks should land before

    def __init__(self):
        super().__init__()
        self.reorder = False
        self._press: QPoint | None = None
        self._dragging = False
        self._drop: tuple[int, int] | None = None       # (place to land before, y of the line)
        self._open: set[int] = set()                    # id() of the open folders, over a change of the rows
        self._open_found: set[int] = set()              # the same while finding, so ``_open`` comes back afterwards
        self._kept: list = []                           # the selected rows while the list is put in another order
        self.setRootIsDecorated(True)
        self.setIndentation(20)
        self.viewport().setMouseTracking(True)      # the arrows show when the mouse is on them
        self.setAllColumnsShowFocus(True)
        self.setExpandsOnDoubleClick(True)

    def setModel(self, model):
        super().setModel(model)
        model.modelAboutToBeReset.connect(self._remember_open)
        model.modelReset.connect(self._restore_open)
        model.modelReset.connect(self._span_folders)
        model.rowsInserted.connect(self._span_folders)
        model.redraw.connect(self.viewport().update)
        model.reordering.connect(self._put_selection_aside)
        model.reordered.connect(self._put_selection_back)

    def _put_selection_aside(self):
        """Before a new order: with rows selected, Qt follows every selected cell to its new place, which froze the
        window for seconds with everything selected. So the selection is taken off and put back afterwards, without
        telling anyone: the same songs stay selected."""
        selection = self.selectionModel()
        self._kept = [node for block in selection.selection()
                      for node in self.model().nodes_between(block.parent(), block.top(), block.bottom())]
        blocked = selection.blockSignals(True)
        selection.clearSelection()
        selection.blockSignals(blocked)

    def _put_selection_back(self):
        selection = self.selectionModel()
        blocked = selection.blockSignals(True)
        self.select_nodes(self._kept)
        selection.blockSignals(blocked)
        self._kept = []
        self.viewport().update()

    def _span_folders(self, *_):
        """A folder's row is one wide cell (its name would not fit in the narrow File column)."""
        model = self.model()
        for row, node in enumerate(model.rows()):
            if isinstance(node, Group):
                self.setFirstColumnSpanned(row, QModelIndex(), True)

    def _remember_open(self):
        opened = {id(g) for g in self._folders() if self.isExpanded(self.model().index_of(g))}
        if self.model().shown is None:
            self._open = opened
        else:
            self._open_found = opened

    def _restore_open(self):
        opened = self._open if self.model().shown is None else self._open_found
        for group in self._folders():
            if id(group) in opened:
                self.expand(self.model().index_of(group))

    def _folders(self) -> list[Group]:
        return [node for node in self.model().rows() if isinstance(node, Group)]

    def sizeHint(self):             # noqa: N802 (Qt's name)
        """The list asks for its smallest height (it takes all that is left over): on a low page Qt's own 192 px would
        push the fields out of sight."""
        return QSize(super().sizeHint().width(), LIST_HEIGHT)

    def open_folders(self):
        """Every folder that has a row: what was found is in sight."""
        for group in self._folders():
            self.expand(self.model().index_of(group))

    def select_nodes(self, nodes):
        """Select exactly these folders and tracks."""
        self.selectionModel().select(self.model().rows_of(nodes), QItemSelectionModel.SelectionFlag.ClearAndSelect)

    def selectAll(self):     # noqa: N802 (Qt's name)
        """Every row that can be reached: the top level and what is in the open folders. As blocks: Qt's own way asks
        about every row many times (a pause of a second with 2,000 songs)."""
        model = self.model()
        opened = [t for group in self._folders() if self.isExpanded(model.index_of(group)) for t in model.rows(group)]
        self.select_nodes([*model.rows(), *opened])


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

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._dragging and self._drop is not None:
            painter = QPainter(self.viewport())
            painter.setPen(QPen(QColor(theme.TEAL), 3))
            painter.drawLine(0, self._drop[1], self.viewport().width(), self._drop[1])


class ChangedRowDelegate(RowDelegate):
    """Edited cells keep their warm tint when their row is selected (style tile), and file names lose their middle
    when too long, so the extension stays readable."""

    def initStyleOption(self, option, index):     # noqa: N802 (Qt's name)
        super().initStyleOption(option, index)
        model = index.model()
        if index.column() == 0 and hasattr(model, 'track_at') and model.track_at(index) is not None:
            option.textElideMode = Qt.TextElideMode.ElideMiddle

    def paint(self, painter, option, index):
        if option.state & QStyle.StateFlag.State_Selected and \
                index.data(Qt.ItemDataRole.BackgroundRole) is not None:
            opt = QStyleOptionViewItem(option)
            self.initStyleOption(opt, index)
            opt.state &= ~QStyle.StateFlag.State_Selected
            opt.backgroundBrush = QBrush(QColor(theme.CHANGED))
            opt.palette.setColor(QPalette.ColorRole.Text, QColor(theme.TEXT))        # as the rest of the row
            widget = option.widget
            (widget.style() if widget else QApplication.style()).drawControl(
                QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)
            row_line(painter, option.rect)
            return
        super().paint(painter, option, index)


def picture_size(image: bytes) -> tuple[int, int]:
    """A picture's width and height, read from its first bytes only ((0, 0) if it is not one)."""
    data = QByteArray(image)
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    size = QImageReader(buffer).size()
    return max(0, size.width()), max(0, size.height())


HUGE_PICTURE = 1024         # MB of memory: a picture of 16,000 × 16,000 pixels
_huge_picture = threading.Lock()


def small_picture(image: bytes, side: int, ratio: float = 1.0) -> QImage:
    """A picture read at the size it is shown (``side`` points, ``ratio`` screen pixels each), so a huge cover neither
    takes long nor runs into Qt's memory limit. Empty if it is not a picture. Safe outside the window's thread."""
    data = QByteArray(image)
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer)
    room = QSize(round(side * ratio), round(side * ratio))
    size, usual = reader.size(), QImageReader.allocationLimit()
    if size.isValid():
        reader.setScaledSize(size.scaled(room, Qt.AspectRatioMode.KeepAspectRatio))
    if size.width() * size.height() * 4 <= usual * 1024 * 1024:
        result = reader.read()
    else:                                   # a PNG is always read in full: one at a time, up to HUGE_PICTURE
        with _huge_picture:
            QImageReader.setAllocationLimit(HUGE_PICTURE)
            try:
                result = reader.read()
            finally:
                QImageReader.setAllocationLimit(usual)
    result.setDevicePixelRatio(ratio)
    return result


def cover_view(data: bytes | None, side: int, ratio: float) -> tuple[QImage | None, str]:
    """(the picture to show, its facts such as "3000 × 3000, 4.1 MB") for a cover; (None, '') without one."""
    if not data:
        return None, ''
    width, height = picture_size(data)
    size = logic.size_text(len(data))
    return small_picture(data, side, ratio), f'{width} × {height}, {size}' if width else size


class CoverPreview(QLabel):
    """The cover beside the editor's fields (style tile): the picture on the field shade, or, without one, a flat
    faceplate square with a disc (its text, "No cover" or "…", is for screen readers: the caption under it says it)."""

    picture_dropped = Signal(object)            # what was dropped on it (QMimeData), when it holds a picture

    def __init__(self):
        super().__init__()
        self.setFixedSize(COVER_SIZE, COVER_SIZE)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAcceptDrops(True)
        self.can_drop = lambda: True

    def dragEnterEvent(self, event):    # noqa: N802 (Qt's name)
        if self.can_drop() and has_picture(event.mimeData()):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()                      # songs dropped here are added, as anywhere else in the window

    def dropEvent(self, event):         # noqa: N802 (Qt's name)
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        self.picture_dropped.emit(event.mimeData())

    def paintEvent(self, event):     # noqa: N802 (Qt's name)
        from PySide6.QtCore import QPointF, QRectF
        pixmap = self.pixmap()
        empty = pixmap is None or pixmap.isNull()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(theme.BORDER), 1))
        painter.setBrush(QColor(theme.PANEL if empty else theme.INPUT))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), theme.RADIUS, theme.RADIUS)
        if not empty:
            size = pixmap.size() / pixmap.devicePixelRatio()
            painter.drawPixmap(QPointF((self.width() - size.width()) / 2, (self.height() - size.height()) / 2), pixmap)
            return
        disc = icons.line_icon('disc', theme.DIM, 48)
        if disc is not None:
            painter.drawPixmap(QPointF((self.width() - 48) / 2, (self.height() - 48) / 2), disc)
        painter.end()


class FieldEdit(QLineEdit):
    """Text box that selects its text when clicked into, like the old tagger. Undo and Redo are the page's (every
    edit has one history), from the keys and from the right-click menu, which ``extend_menu`` adds the page's own
    lines to."""
    undo_asked = Signal()
    redo_asked = Signal()
    song_asked = Signal(int)            # Ctrl+Down (1), Ctrl+Up (-1): the same field of the next or previous song

    def __init__(self):
        super().__init__()
        self.extend_menu = lambda menu: None
        self.can_undo = self.can_redo = lambda: False

    def focusInEvent(self, event):
        super().focusInEvent(event)
        QTimer.singleShot(0, self.selectAll)

    def keyPressEvent(self, event):     # noqa: N802 (Qt's name)
        if event.matches(QKeySequence.StandardKey.Undo):
            self.undo_asked.emit()
        elif event.matches(QKeySequence.StandardKey.Redo):
            self.redo_asked.emit()
        elif event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Up) and \
                event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier == Qt.KeyboardModifier.ControlModifier:
            # (the page has these as shortcuts too, for the list of keys; on a Mac the box gets them first)
            self.song_asked.emit(1 if event.key() == Qt.Key.Key_Down else -1)
        else:
            super().keyPressEvent(event)

    def menu(self) -> QMenu:
        """The right-click menu: Qt's own, with the page's Undo and Redo."""
        menu = self.createStandardContextMenu()
        for action in menu.actions():
            asked, can = {'edit-undo': (self.undo_asked, self.can_undo),
                          'edit-redo': (self.redo_asked, self.can_redo)}.get(action.objectName(), (None, None))
            if asked is not None:
                action.triggered.disconnect()
                action.triggered.connect(lambda _=False, asked=asked: asked.emit())
                action.setEnabled(can())
        self.extend_menu(menu)
        return menu

    def contextMenuEvent(self, event):     # noqa: N802 (Qt's name)
        menu = self.menu()
        menu.exec(event.globalPos())
        menu.deleteLater()


class _CoverRelay(QObject):
    """Brings a cover read on a helper thread back to the window: (request number, picture or None, its facts, caption,
    several tracks selected)."""
    ready = Signal(int, object, str, str, bool)


class LibraryTab(QWidget):
    def __init__(self, ctx: Context, parent=None):
        super().__init__(parent)      # the window builds it inside its page stack (v.8.6.1)
        page(self)
        self.ctx = ctx
        self.job = None
        self._cover_request = 0                # only the newest cover read is shown (UX-19)
        self._cover_relay = _CoverRelay()
        self._cover_relay.ready.connect(self._cover_ready)
        self._busy = False
        self._low = self._narrow = None     # a low page has a small cover, a narrow one small gaps (``_fit_page``)
        self.loading = False          # True while the editor is filled from the selection
        self.snapshot: dict[int, dict] = {}
        self.mixed: set[str] = set()  # the fields whose selected songs have different values
        self.boxes: dict[str, QLineEdit] = {}
        self.history = History()      # every unsaved edit goes through ``editing``, so all of them can be undone
        self.next_tip = texts.NEXT_SONG_TIP.format(next=shortcut_text('Ctrl+Down'), previous=shortcut_text('Ctrl+Up'))
        self.recovery = RecoveryFile(Path(ctx.settings.path).parent)    # unsaved edits, in case the app crashes
        self._recovery_busy = False                 # it could not be read, and the log says so
        self._left_behind: list[dict] | None = None   # what a crash left there; None = not looked yet (``showEvent``)
        self._keep_timer = QTimer(self, singleShot=True, interval=KEEP_EDITS_MS)
        self._keep_timer.timeout.connect(self._keep_edits)
        self._typing_note = ''        # what the status line says about the text being typed (``_say_while_typing``)

        # On a small window (or with Activity open) the page scrolls instead of squeezing the list or the editor until
        # they overlap (UX-11); the list keeps room for a few rows. The bottom strip (Play… Save all changes) stays put
        # under the scrolling part, behind a line across the page (style tile, v.8.5.0).
        across = QHBoxLayout(self)          # the page, and beside it the column of the "Side column" button layout
        across.setContentsMargins(0, 0, 0, 0)
        across.setSpacing(0)
        outer = QVBoxLayout()
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        across.addLayout(outer, 1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        self.scroll.setWidget(content)
        outer.addWidget(self.scroll, 1)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(PAGE_MARGIN, 8, PAGE_MARGIN, 16)
        layout.setSpacing(12)

        # ----- top bar (the same on every list page): Add normal, a short line, Remove/Clear quiet, then the page's own
        # tools quiet on the right, each with its icon. The row wraps onto a second line when narrow; the counts sit
        # at the far right. ``ButtonLayout`` (below) puts them there, or where Settings says (v.8.16.0).
        bar = QHBoxLayout()
        bar.setSpacing(12)
        top = self.toolbar = FlowRow(spacing=6)
        bar.addLayout(top, 1)
        self.add_files_button = button(texts.ADD_FILES, self.add_files, icon='add_file')
        add_shortcut(self, 'Ctrl+O', self.add_files, shown_on=self.add_files_button)
        self.add_folder_button = button(texts.ADD_FOLDER, self.add_folder, tip=texts.ADD_FOLDER_TIP, icon='add_folder')
        self.remove_button = button(texts.REMOVE, self.remove_selected, 'ghost', texts.REMOVE_TIP, icon='remove')
        self.clear_button = button(texts.CLEAR, self.clear_list, 'ghost', texts.CLEAR_TIP, icon='clear')
        self.sort_button = button(texts.SORT_BY_ALBUM, self.sort_by_album, 'ghost', texts.SORT_BY_ALBUM_TIP, icon='sort')
        self.reorder_button = button(texts.REORDER, self.toggle_reorder, 'ghost',
                                     texts.REORDER_TIP.format(key=system.ALT_KEY), icon='reorder')
        self.reorder_button.setCheckable(True)
        self.columns_button = button(texts.COLUMNS_BUTTON, lambda: self.columns.menu().exec(
            self.columns_button.mapToGlobal(self.columns_button.rect().bottomLeft())), 'ghost', texts.COLUMNS_TIP,
            icon='columns')
        layout.addLayout(bar)

        # ----- after a crash: the edits that were not saved -----
        self.recovery_strip = QFrame()
        strip_row = QHBoxLayout(self.recovery_strip)
        strip_row.setContentsMargins(0, 0, 0, 0)
        strip_row.setSpacing(6)
        self.recovery_text = label('', wrap=True)
        strip_row.addWidget(self.recovery_text, 1)
        self.bring_back_button = button(texts.BRING_BACK, self.bring_back_edits, None, texts.BRING_BACK_TIP, icon='undo')
        strip_row.addWidget(self.bring_back_button)
        self.forget_button = button(texts.FORGET_EDITS, self.forget_edits, 'ghost', texts.FORGET_EDITS_TIP)
        strip_row.addWidget(self.forget_button)
        self.recovery_strip.setVisible(False)
        layout.addWidget(self.recovery_strip)

        # ----- right over the list: Find with its chooser, and the counts (v.8.10.0); only while there are songs -----
        self.view = TrackView()
        self.find_row = QWidget()
        find_row = QHBoxLayout(self.find_row)
        find_row.setContentsMargins(0, 0, 0, 0)
        find_row.setSpacing(12)
        self.find_bar = FindBar(self.view)
        self.find_bar.changed.connect(self.apply_find)
        self.find_bar.to_list.connect(self._go_to_list)
        add_shortcut(self, 'Ctrl+F', self.find, what=texts.FIND)
        find_row.addWidget(self.find_bar)
        find_row.addStretch(1)
        self.counts = label('', 'dim')
        find_row.addWidget(self.counts)
        layout.addWidget(self.find_row)

        # ----- table -----
        self.model = TrackModel()
        self.view.setAccessibleName(texts.TRACKS_NAME)
        self.view.setMinimumHeight(LIST_HEIGHT)
        self.view.setModel(self.model)
        style_table(self.view)
        self.view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.view.setItemDelegate(ChangedRowDelegate(self.view))
        self.view.setItemDelegateForColumn(STATUS_COLUMN, StatusDelegate(self.view))    # icon + word (style tile)
        fade_new_rows(self.view)                # added files fade in (v.8.2.0)
        header = self.view.header()
        header.setSectionsMovable(False)
        header.ensurePolished()     # header text in the app's font, so its width can be measured
        # Every column can be dragged (UX-12); secondary ones start at their width (never narrower than their header:
        # "Track" was cut off once), the identifying ones share the rest. Right-click the header or "Columns…" to
        # show or hide columns; the choice is remembered.
        self.columns = Columns(self.view, [column_name(key) for key, _name, _w in COLUMNS],
                               keys=[name for _key, name, _w in COLUMNS],
                               widths={**{c: w for c, (_k, _n, w) in enumerate(COLUMNS) if w},
                                       STATUS_COLUMN: self._status_width},
                               weights={c: WEIGHTS[k] for c, (k, _n, _w) in enumerate(COLUMNS) if k in WEIGHTS},
                               right=[c for c, (k, _n, _w) in enumerate(COLUMNS) if k in RIGHT_ALIGNED], sorts=True,
                               identity=[c for c, (k, _n, _w) in enumerate(COLUMNS) if k in IDENTITY_COLUMNS],
                               hidden=[c for c, (k, _n, _w) in enumerate(COLUMNS) if k in HIDDEN_COLUMNS],
                               added=[c for c, (k, _n, _w) in enumerate(COLUMNS) if k in ADDED_COLUMNS],
                               key=('library', 'hidden_columns'), min_identity=MIN_IDENTITY)
        self.view.setSortingEnabled(True)
        self._selected: list[logic.Track] | None = None     # ``selected()``'s answer, until something moves
        for signal in (self.view.selectionModel().selectionChanged, self.model.modelReset, self.model.reordered,
                       self.model.rowsInserted):
            signal.connect(self._forget_selected)
        self.view.selectionModel().selectionChanged.connect(self.update_editor)
        self.view.doubleClicked.connect(self._double_clicked)
        self.view.move_requested.connect(self.move_selected_to)
        self.reorder_keys = [
            add_shortcut(self.view, 'Alt+Up', lambda: self.move_selected_by(-1), what=texts.KEY_MOVE_UP),
            add_shortcut(self.view, 'Alt+Down', lambda: self.move_selected_by(1), what=texts.KEY_MOVE_DOWN)]
        for shortcut in self.reorder_keys:          # only in the list, and only in reorder mode
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
            shortcut.setEnabled(False)
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self.context_menu)
        self.empty = EmptyState(self.view, texts.EMPTY_HINT, 'file_audio')
        add_shortcut(self.view, 'Delete', self.remove_selected, what=texts.MENU_REMOVE)
        add_details_key(self.view, self.show_row_details)

        # ----- editor (style tile): no box around it, a line above. A header line ("Editing 2 songs · 1 not saved
        # yet" with the tag tools on its right), then two columns of right-aligned names + boxes (Title, Artist, Album,
        # Album Artist | Track Disc Year, Genre, Comment, Explicit) and the cover on the right.
        editor = QFrame()
        editor.setObjectName('TagEditor')
        self.editor = editor
        editor_box = QVBoxLayout(editor)
        editor_box.setContentsMargins(0, 4, 0, 0)
        editor_box.setSpacing(12)

        head = self.editor_head = FlowRow(spacing=4)
        self.editor_heading = label('', 'section')
        head.addWidget(self.editor_heading)
        self.editor_hint = label('', 'dim')
        self.editor_hint.setContentsMargins(8, 0, 0, 0)
        head.addWidget(self.editor_hint)
        head.add_stretch()
        self.undo_button = button('', self.undo, 'ghost', texts.UNDO_TIP, icon='undo')
        self.redo_button = button('', self.redo, 'ghost', texts.REDO_TIP, icon='redo')
        self.undo_button.setAccessibleName(texts.UNDO)
        self.redo_button.setAccessibleName(texts.REDO)
        add_shortcut(self, 'Ctrl+Z', self.undo, shown_on=self.undo_button)
        add_shortcut(self, 'Ctrl+Y', self.redo, shown_on=self.redo_button)
        add_shortcut(self, 'Ctrl+Shift+Z', self.redo, what=texts.REDO)
        for keys, step, what in (('Ctrl+Down', 1, texts.KEY_NEXT_SONG), ('Ctrl+Up', -1, texts.KEY_PREVIOUS_SONG)):
            next_song = add_shortcut(editor, keys, lambda step=step: self._edit_next_here(step), what=what)
            next_song.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)     # in the list they are Qt's own
        self.names_button = MenuButton(texts.NAMES, 'ghost', texts.NAMES_TIP)
        self.tidy_action = self.names_button.add_action(texts.TIDY_NAMES, self.tidy_names, texts.TIDY_NAMES_TIP)
        self.rename_action = self.names_button.add_action(texts.RENAME_FILES, self.rename_files, texts.RENAME_FILES_TIP)
        self.name_pattern = 'artist_title'      # chosen in the rename or export window, remembered for the next one
        self.export_names = ''                  # the same while exports are named from tags
        self.square_covers = False              # and the tick for square covers in the Apple Music window
        self.number_button = button(texts.NUMBER_TRACKS, self.number_tracks, 'ghost', texts.NUMBER_TRACKS_TIP,
                                    icon='number')
        self.revert_button = button(texts.REVERT, self.revert_selected, 'ghost', texts.REVERT_TIP, icon='revert')
        self.clear_meta_button = button(texts.CLEAR_META, self.clear_metadata, 'ghost', icon='erase')
        for widget in (self.undo_button, self.redo_button, self.names_button, self.number_button, self.revert_button,
                       self.clear_meta_button):
            head.addWidget(widget)
        editor_box.addLayout(head)
        self.head_line = OneLine(head, self.scroll, 2 * PAGE_MARGIN + SCROLL_BAR, [
            {self.number_button: '', self.revert_button: '', self.clear_meta_button: ''}])

        editor_layout = self.editor_layout = QHBoxLayout()
        editor_box.addLayout(editor_layout)
        grid = self.editor_grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)
        self.field_labels: dict[str, QLabel] = {}
        self.keep_actions: dict[str, QWidget] = {}     # each field's Keep individual values button
        self.clear_actions: dict[str, QWidget] = {}    # Remove this field, while the songs' values differ
        for key in FIELD_ORDER:
            self.boxes[key] = self._field_box(key)
        numbers = QWidget()                     # Track, Disc and Year share one cell: three small boxes
        holder = QHBoxLayout(numbers)
        holder.setContentsMargins(0, 0, 0, 0)
        holder.setSpacing(8)
        for key in ('track', 'disc', 'date'):
            if key != 'track':
                self.field_labels[key].setContentsMargins(4, 0, 0, 0)
                holder.addWidget(self.field_labels[key])
            self.boxes[key].setMinimumWidth(52 if key == 'date' else 36)      # room for "2026"; "12" in the others
            self.boxes[key].setMaximumWidth(NUMBER_WIDTH)
            holder.addWidget(self.boxes[key], 1)
        holder.addStretch(0)
        genre = QWidget()                       # the box and its small list of presets
        holder = QHBoxLayout(genre)
        holder.setContentsMargins(0, 0, 0, 0)
        holder.setSpacing(4)
        holder.addWidget(self.boxes['genre'], 1)
        self.genre_presets = MenuButton('', tip=texts.GENRE_PRESETS_NAME)
        self.genre_presets.setToolTip(texts.GENRE_PRESETS_TIP)
        for name in logic.GENRES:
            self.genre_presets.add_action(name, lambda _=False, name=name: self.genre_preset(name))
        holder.addWidget(self.genre_presets)
        explicit_name = label(texts.FIELD_LABELS['explicit'])
        self.explicit_box = QComboBox()
        self.explicit_box.setAccessibleName(texts.FIELD_LABELS['explicit'])
        explicit_name.setBuddy(self.explicit_box)
        self.explicit_box.setToolTip(texts.EXPLICIT_TIP)
        self.explicit_box.activated.connect(self.explicit_chosen)
        explicit = QWidget()                    # a small drop-down, like the number boxes
        holder = QHBoxLayout(explicit)
        holder.setContentsMargins(0, 0, 0, 0)
        holder.addWidget(self.explicit_box, 1)
        self.explicit_box.setMaximumWidth(NUMBER_WIDTH * 2)
        holder.addStretch(0)
        small = {}
        for key in ('bpm', 'key'):              # small boxes too, in a row of their own (v.8.10.0)
            small[key] = QWidget()
            holder = QHBoxLayout(small[key])
            holder.setContentsMargins(0, 0, 0, 0)
            self.boxes[key].setMaximumWidth(NUMBER_WIDTH)
            holder.addWidget(self.boxes[key], 1)
            holder.addStretch(0)
        # (name, field) two to a row: the even ones make the left column (Title, Artist, Album, Album Artist, BPM), the
        # odd ones the right (Track Disc Year, Genre, Comment, Explicit, Key), so each column reads top to bottom.
        self.editor_cells: list[tuple[QLabel, QWidget]] = [
            (self.field_labels['title'], self.boxes['title']), (self.field_labels['track'], numbers),
            (self.field_labels['artist'], self.boxes['artist']), (self.field_labels['genre'], genre),
            (self.field_labels['album'], self.boxes['album']), (self.field_labels['comment'], self.boxes['comment']),
            (self.field_labels['album_artist'], self.boxes['album_artist']), (explicit_name, explicit),
            (self.field_labels['bpm'], small['bpm']), (self.field_labels['key'], small['key'])]
        for number, (name, field) in enumerate(self.editor_cells):
            row, col = divmod(number, 2)
            name.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            grid.addWidget(name, row, col * 3)
            grid.addWidget(field, row, col * 3 + 1)
            # The two columns of boxes share the room equally: no box asks for more than its minimum (Track, Disc
            # and Year together would otherwise take most of it and squeeze Artist and Genre on a small window).
            field.setMinimumWidth(max(field.minimumSizeHint().width(), 90))
            field.setSizePolicy(QSizePolicy.Policy.Ignored, field.sizePolicy().verticalPolicy())
        names = [name for name, _field in self.editor_cells]
        # The names of a column: right-aligned, as wide as the widest with its mark, and at least LABEL_WIDTH where there
        # is room (``_fit_page``, which also sets the gaps).
        self._name_widths = {col: max(n.sizeHint().width() + n.fontMetrics().horizontalAdvance(EDITED_MARK)
                                      for n in names[col // 3::2]) for col in (0, 3)}
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(4, 1)
        fields_box = QVBoxLayout()
        fields_box.addLayout(grid)
        self.explicit_note = label('', 'dim', wrap=True)        # why Explicit is greyed out, or what it changes
        fields_box.addWidget(self.explicit_note)
        fields_box.addStretch()
        editor_layout.addLayout(fields_box, 1)

        cover_box = QVBoxLayout()
        cover_box.setSpacing(6)
        self.cover_preview = CoverPreview()
        self.cover_preview.setAccessibleName(texts.COVER)
        cover_box.addWidget(self.cover_preview)
        cover_buttons = QHBoxLayout()
        cover_buttons.setSpacing(4)
        self.cover_button = button(texts.SET_COVER, self.set_cover, None, texts.SET_COVER_TIP)
        self.remove_cover_button = button(texts.REMOVE_COVER, self.remove_cover, None, texts.REMOVE_COVER_TIP)
        self.remove_cover_small = button('', self.remove_cover, None, f'{texts.REMOVE_COVER}\n{texts.REMOVE_COVER_TIP}',
                                         icon='trash')      # in place of the other on a narrow page
        self.remove_cover_small.setAccessibleName(texts.REMOVE_COVER)
        self.cover_more = MenuButton('', tip=texts.COVER_MORE)
        self.cover_more.add_action(texts.PASTE_COVER, self.paste_cover, texts.PASTE_COVER_TIP.format(
            keys=shortcut_text('Ctrl+V')))
        self.cover_more.add_action(texts.CROP_COVER, self.crop_cover, texts.CROP_COVER_TIP)
        paste = add_shortcut(self.view, 'Ctrl+V', self.paste_cover, what=texts.KEY_PASTE_COVER)
        paste.setContext(Qt.ShortcutContext.WidgetShortcut)         # only in the list: boxes paste words
        for widget, share in ((self.cover_button, 1), (self.cover_more, 0), (self.remove_cover_button, 1),
                              (self.remove_cover_small, 0)):
            side = 8 if share else 4
            widget.setStyleSheet(f'QPushButton {{ padding: 4px {side}px; }} '
                                 f'QPushButton:focus {{ padding: 3px {side - 1}px; }}')
            cover_buttons.addWidget(widget, share)
        self.cover_preview.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.cover_preview.customContextMenuRequested.connect(
            lambda point: self.cover_more.isEnabled() and self.cover_more.menu.popup(self.cover_preview.mapToGlobal(point)))
        self.cover_preview.can_drop = lambda: not self.busy() and bool(self.selected())
        self.cover_preview.picture_dropped.connect(lambda mime: self._use_picture_in(mime, texts.NO_PICTURE_DROPPED))
        cover_box.addLayout(cover_buttons)
        self.cover_caption = label(texts.NO_TRACK_SELECTED, 'dim', wrap=True)     # (its width: ``_fit_page``)
        cover_box.addWidget(self.cover_caption)
        self.cover_facts = label('', 'dim', wrap=True)                           # "3000 × 3000, 4.1 MB"
        self.cover_facts.setVisible(False)
        cover_box.addWidget(self.cover_facts)
        cover_box.addStretch()
        editor_layout.addLayout(cover_box)

        layout.addWidget(self.view, 1)
        layout.addSpacing(4)
        layout.addWidget(divider())
        layout.addWidget(editor)

        # ----- bottom strip: Play, Send to Convert, Export for ▾ on the left; the saves on the right; the status under
        strip, foot_box = footer(PAGE_MARGIN)
        foot = self.foot = FlowRow(spacing=6)
        self.play_button = button(texts.PLAY, lambda: self.play_selected(True), None, texts.PLAY_TIP, icon='play')
        self.send_button = button(texts.SEND_TO_CONVERT, self.send_to_convert, None, texts.SEND_TO_CONVERT_TIP,
                                  icon='converter')
        self.explicit_choice = False        # "Mark as Explicit" in the export window, remembered for the next one
        self.export_button = MenuButton(texts.EXPORT_FOR, tip=texts.EXPORT_FOR_TIP, up=True)
        self.apple_action = self.export_button.add_action(
            'Apple Music', lambda: self.export(logic.APPLE), texts.EXPORT_APPLE_TIP)
        self.spotify_action = self.export_button.add_action(
            'Spotify', lambda: self.export(logic.SPOTIFY), texts.EXPORT_SPOTIFY_TIP)
        self.cancel_button = button(texts.CANCEL, self.cancel, 'danger', icon='close')
        self.cancel_button.setVisible(False)
        # "Save to original" (v.8.8.0): a normal key with the pencil, before the other two; it asks first, until told not to.
        # The main button saves into "Tagged" or, chosen in Settings, into the originals (v.8.22.0, ``_show_save_choice``)
        self.save_original_button = button(texts.SAVE_ORIGINAL, lambda: self.save_to_original(), None, texts.SAVE_ORIGINAL_TIP,
                                           icon='edit')
        self.save_selected_button = button(texts.SAVE_SELECTED, lambda: self.save(self.selected()), None, texts.SAVE_TIP,
                                           icon='save')
        self.save_all_button = button(texts.SAVE_ALL, lambda: self.save_as_chosen(self.model.tracks), 'primary', texts.SAVE_TIP,
                                      icon='save_all')
        # Ctrl+S works even while the button is dimmed, so it can say "Nothing to save."
        add_shortcut(self, 'Ctrl+S', lambda: self.save_as_chosen(self.model.tracks), shown_on=self.save_all_button)
        self._save_all_tip = self.save_all_button.toolTip()
        foot_box.addLayout(foot)
        under = QHBoxLayout()
        under.setSpacing(12)
        self.status = label('', 'dim', wrap=True)
        under.addWidget(self.status, 1)
        self.keep_folders_box = QCheckBox(texts.KEEP_FOLDERS)
        self.keep_folders_box.setToolTip(texts.KEEP_FOLDERS_TIP)
        self.keep_folders_box.setChecked(bool(ctx.settings.section('library', {'keep_folders': False})['keep_folders']))
        self.keep_folders_box.toggled.connect(lambda on: self.ctx.settings.update_section('library', keep_folders=on))
        foot_box.addLayout(under)
        outer.addWidget(strip)
        self.buttons = ButtonLayout(self, ctx.settings, 'library', Groups(
            add=[self.add_files_button, self.add_folder_button], edit=[self.remove_button, self.clear_button],
            results=[self.play_button, self.send_button, self.export_button],
            own=[self.sort_button, self.reorder_button, self.columns_button],
            finish=[self.cancel_button, self.save_original_button, self.save_selected_button, self.save_all_button],
            needed=[self.cancel_button], aside=[self.keep_folders_box],
            menus={self.columns_button: self.columns.menu},
            short={self.save_all_button: texts.SAVE_ALL_SHORT, self.save_original_button: texts.SAVE_ORIGINAL_SHORT,
                   self.save_selected_button: texts.SAVE_SELECTED_SHORT},
            narrow_top=[[self.sort_button, self.reorder_button, self.columns_button]],
            narrow_foot=[[self.save_all_button], [self.play_button, self.send_button], [self.save_original_button],
                         [self.save_selected_button]],
            longest=texts.WITH_COUNT.format(words=texts.SAVE_ALL, count=999)),
            across=across, top=top, foot=foot, foot_box=foot_box, status=self.status, margins=2 * PAGE_MARGIN,
            scrolls=True, status_row=under)
        self._show_save_choice()
        ctx.settings.on_change(self._setting_changed)
        self.scroll.installEventFilter(self)        # its width is the page's without the side column

        self._fit_page(low=False, narrow=False)
        self.update_editor()

    # ----- helpers -----
    def selected(self) -> list[logic.Track]:
        """The selected tracks in the order shown; a selected folder counts as all its tracks (while finding: those
        shown), so nothing out of sight is ever edited, removed or exported by a selection. Read from the
        selection's blocks of rows (Qt's own ``selectedRows`` asks the model about every single row, which froze the
        window with thousands selected) and kept until the selection or the list changes."""
        if self._selected is None:
            chosen: set[int] = set()
            for block in self.view.selectionModel().selection():
                for node in self.model.nodes_between(block.parent(), block.top(), block.bottom()):
                    chosen.update(map(id, self.model.rows(node) if isinstance(node, Group) else [node]))
            self._selected = [track for track in self.model.tracks if id(track) in chosen]
        return list(self._selected)

    def _forget_selected(self, *_):
        self._selected = None

    def wanted(self) -> list[logic.Track]:
        """What an action takes that works on "the selected songs (or all)": all = every song shown."""
        return self.selected() or list(self.model.shown_tracks)

    # ----- finding (``find.py``) -----
    @property
    def finding(self) -> bool:
        return self.model.shown is not None

    def find(self):
        """Ctrl+F."""
        if self.model.tracks:
            self.find_bar.box.setFocus(Qt.FocusReason.ShortcutFocusReason)
            self.find_bar.box.selectAll()

    def apply_find(self):
        """Show the songs the Find box and its chooser ask for. What stays in sight stays selected."""
        words, kind = self.find_bar.asked()
        if not self.find_bar.asks and not self.finding:
            return
        chosen = self.selected()
        if self.find_bar.asks:
            if self.view.reorder:                   # places in a list with gaps would mean nothing
                self.reorder_button.setChecked(False)
                self.toggle_reorder()
            self.model.show_only(found(self.model.tracks, words, kind))
            self.view.open_folders()
        else:
            self.model.show_only(None)
            for group in {id(g): g for g in map(self.model.group_of, chosen) if g is not None}.values():
                self.view.expand(self.model.index_of(group))        # what was found and chosen stays in sight
        self.empty.setText(texts.FIND_NOTHING if self.finding else texts.EMPTY_HINT)
        self.empty.icon_key = 'search' if self.finding else 'file_audio'
        self.find_bar.show_state(self.finding)
        self.view.select_nodes(chosen)
        chosen = self.selected()
        if chosen:
            self.view.scrollTo(self.model.index_of(chosen[0]))
        self.update_editor()

    def show_all(self):
        """End finding."""
        if self.finding or self.find_bar.asks:
            self.find_bar.clear()

    def _go_to_list(self):
        self.view.setFocus(Qt.FocusReason.OtherFocusReason)
        first = next(iter(self.model.shown_tracks), None)
        if first is not None and not self.selected():
            self.view.setCurrentIndex(self.model.index_of(first))

    def _double_clicked(self, index):
        track = self.model.track_at(index)
        if track is not None:                   # a folder row just opens or closes
            show_file(track.path, self)

    def busy(self) -> bool:
        """True from starting a job until its results have been taken in."""
        return self._busy

    def update_counts(self):
        tracks, chosen = self.model.tracks, self.selected()
        changed = sum(t.changed for t in tracks)
        shown = self.model.shown_tracks
        parts = [texts.SHOWN_COUNT.format(count=len(shown), total=len(tracks)) if self.finding
                 else texts.TRACKS_COUNT.format(count=len(tracks))]
        if chosen:
            parts.append(texts.SELECTED_COUNT.format(count=len(chosen)))
        if changed:
            parts.append(texts.UNSAVED_COUNT.format(count=changed))
        self.counts.setText('  ·  '.join(parts))
        self.find_row.setVisible(bool(tracks))
        self._update_saves(changed, chosen)
        self._say_counts(changed, sum(t.changed for t in shown), len(chosen) or len(shown))
        self.reorder_button.setEnabled(not self.busy() and not self.finding)
        self.number_button.setEnabled(not self.busy() and not self.finding and bool(chosen))
        self.names_button.setEnabled(not self.busy() and bool(tracks))
        self.undo_button.setEnabled(not self.busy() and bool(self.history.done))
        self.redo_button.setEnabled(not self.busy() and bool(self.history.undone))

    def _update_saves(self, changed: int, chosen: list[logic.Track]):
        """The editor's header line and the Save buttons follow the unsaved edits: "Editing 2 songs · 1 not saved
        yet", and Save selected / Save all changes stay dimmed until there is something to save."""
        if changed:
            self.editor_hint.setText(texts.NOT_SAVED_YET.format(count=changed))
        else:
            self.editor_hint.setText(texts.CHANGES_KEPT if chosen else '')
        idle = not self.busy()
        self.save_all_button.setEnabled(idle and bool(changed))
        self.save_selected_button.setEnabled(idle and any(t.changed for t in chosen))
        self.save_original_button.setEnabled(idle and any(t.changed for t in chosen))

    def to_originals(self) -> bool:
        """Settings → Files: the main save writes into the songs themselves."""
        return self.ctx.settings.get(SAVE_TO_ORIGINALS) is True

    def _setting_changed(self, key: str):
        if key == SAVE_TO_ORIGINALS:
            try:
                self._show_save_choice()
            except RuntimeError:                # the window is gone
                pass

    def _save_all_words(self) -> tuple[str, str, str]:
        """The main button's words, its short ones and its tooltip."""
        if self.to_originals():
            return (texts.SAVE_ALL_ORIGINALS, texts.SAVE_ALL_ORIGINALS_SHORT,
                    self._save_all_tip.replace(texts.SAVE_TIP, texts.SAVE_ALL_ORIGINALS_TIP))
        return texts.SAVE_ALL, texts.SAVE_ALL_SHORT, self._save_all_tip

    def _show_save_choice(self):
        """The save buttons say where they write. While the main one means the originals, "Save selected" names Tagged."""
        ours = self.to_originals()
        self.buttons.say(self.save_selected_button, texts.SAVE_SELECTED_TAGGED if ours else texts.SAVE_SELECTED,
                         texts.SAVE_SELECTED_TAGGED_SHORT if ours else texts.SAVE_SELECTED_SHORT)
        self.buttons.groups.longest = texts.WITH_COUNT.format(words=self._save_all_words()[0], count=999)
        self.update_counts()
        self.buttons.arrange_again()

    def _say_counts(self, changed: int, changed_shown: int, taken: int):
        """While some songs are hidden, the buttons that take "all" say how many that is."""
        of = lambda words, count: texts.WITH_COUNT.format(words=words, count=count) if self.finding else words
        self.export_button.setText(of(texts.EXPORT_FOR, taken))
        hidden = changed - changed_shown
        words, short, tip = self._save_all_words()
        self.buttons.say(self.save_all_button, of(words, changed), of(short, changed),
                         tip + ('\n' + texts.HIDDEN_UNSAVED.format(count=hidden) if hidden else ''))
        self.buttons.say(self.send_button, of(texts.SEND_TO_CONVERT, taken), str(taken) if self.finding else '')
        self.buttons.fit()
        self.head_line.fit()

    def refresh(self):
        self.model.refresh()
        self.update_counts()

    def set_busy(self, busy: bool):
        self._busy = busy
        for widget in (self.editor, self.remove_button, self.clear_button, self.sort_button, self.find_bar,
                       self.export_button, self.add_files_button, self.add_folder_button):
            widget.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        self.view.setSortingEnabled(not busy and not self.view.reorder)
        if not busy:
            self.update_editor()
        else:
            self.update_counts()                # the Save buttons dim while a job runs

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
            self.status.setText(busy_note(texts.TOOL_NAME, 'songs'))
            return
        files, _ = QFileDialog.getOpenFileNames(self, texts.ADD_AUDIO_FILES, '', audio_filter())
        if files:
            self.load(files)

    def add_folder(self):
        if self.busy():
            self.status.setText(busy_note(texts.TOOL_NAME, 'songs'))
            return
        folder = QFileDialog.getExistingDirectory(self, texts.ADD_FOLDER_TITLE)
        if folder:
            self.load([folder])

    def load(self, paths) -> str | None:
        """Read the files' tags in the background. Returns None, or why nothing is added (busy)."""
        if self.busy():
            note = busy_note(texts.TOOL_NAME, 'songs')
            self.status.setText(note)
            return note
        known = media.Places((place, True) for t in self.model.tracks for place in t.places)

        def work(job):
            folder_of = {}
            found, skipped, _ = logic.collect(paths, folder_of=folder_of)
            files = [f for f in found if f not in known]
            tracks = []
            for number, file in enumerate(files):
                job.token.check()
                if number % 10 == 0:
                    job.report(number / max(1, len(files)) * 100,
                               texts.READING_OF.format(number=number + 1, total=len(files)))
                try:
                    tracks.append(logic.load_track(file))
                except MultitoolError as error:
                    skipped.append(texts.SKIP_REASON.format(name=file.name, reason=error))
                except Exception as error:          # one odd file must not keep the other songs out
                    job.log(f'{file.name}: {type(error).__name__}: {error}')
                    skipped.append(texts.SKIP_REASON.format(name=file.name, reason=error or type(error).__name__))
            job.report(100, (texts.READ_DONE_SKIPPED if skipped else texts.READ_DONE).format(count=len(tracks),
                                                                                          skipped=len(skipped)))
            return tracks, skipped, folder_of, len(found) - len(files)

        self.job = self.ctx.jobs.submit(texts.JOB_READ.format(count=len(paths)), 'Library', work,
                                        on_done=self._loaded)
        self.set_busy(True)
        self.status.setText(texts.READING_TAGS)
        return None

    def _loaded(self, result):
        self.set_busy(False)
        if result is None:
            self.status.setText(not_added(self.job))
            return
        tracks, skipped, folder_of, already = result
        if tracks:
            self.show_all()                         # what was just added must be in sight
        for folder, found in group_by_folder(folder_of, tracks, lambda track: track.path):
            # a folder's tracks are shown in album order; tracks added one by one stay in the order given
            self.model.add(logic.album_order(found) if folder is not None else found, folder)
        header = self.view.header()                 # the list may be sorted by a column (also from the last time)
        self.model.sort(header.sortIndicatorSection(), header.sortIndicatorOrder())
        self.update_counts()
        self.status.setText(intake_note(len(tracks), already, len(skipped), what='song'))
        wanted, self._select_after = getattr(self, '_select_after', set()), set()
        if wanted:
            self.select_paths(wanted)
        show_skipped(self, skipped)

    def select_paths(self, wanted: set[str]):
        """Select (and scroll to) the tracks at these paths (normalised with normcase + realpath), new or not."""
        found = [t for t in self.model.tracks
                 if any(os.path.normcase(os.path.realpath(place)) in wanted for place in t.places)]
        if not found:
            return
        if not all(map(self.model.is_shown, found)):
            self.show_all()
        for track in found:                         # a song inside a closed folder row: open the row
            parent = self.model.parent(self.model.index_of(track))
            if parent.isValid():
                self.view.expand(parent)
        self.view.setCurrentIndex(self.model.index_of(found[0]))
        self.view.select_nodes(found)
        self.view.scrollTo(self.model.index_of(found[0]))
        self.update_editor()

    def remove_selected(self):
        chosen = self.selected()
        if not chosen:
            return
        if self.busy():                             # a save would go on with songs that are no longer in the list
            self.status.setText(busy_note(texts.TOOL_NAME, 'songs'))
            return
        unsaved = sum(t.changed for t in chosen)
        if unsaved and not confirm(self, texts.REMOVE_TITLE, texts.REMOVE_CONFIRM.format(count=unsaved)):
            return
        self.history.forget(chosen)
        neighbour, scrolled = self._neighbour(chosen), self.view.verticalScrollBar().value()
        self.model.remove(chosen)
        if not self.model.tracks:
            self.show_all()
        self._edits_changed()
        self.view.verticalScrollBar().setValue(scrolled)
        if neighbour is not None:
            home = self.model.group_of(neighbour) if not isinstance(neighbour, Group) else None
            if home is not None and not self.view.isExpanded(self.model.index_of(home)):
                neighbour = home                    # in a closed folder: nothing out of sight is chosen
            place = self.model.index_of(neighbour)
            self.view.selectionModel().setCurrentIndex(place, QItemSelectionModel.SelectionFlag.NoUpdate)
            if not isinstance(neighbour, Group):
                self.view.select_nodes([neighbour])
            self.view.scrollTo(place)
        self.update_editor()

    def _neighbour(self, leaving: list[logic.Track]):
        """Where the keyboard goes once these songs are gone, so Delete can be pressed again: the song after them in
        the same folder, else the one before. When their whole folder goes, the row after it; a folder there only gets
        the keyboard, it is not selected (the next Delete would take all its songs)."""
        ids = {id(track) for track in leaving}
        last = max(leaving, key=self.model.flat_position)

        def next_to(rows: list, at: int):
            stays = [n for n, node in enumerate(rows) if not (
                all(id(t) in ids for t in self.model.rows(node)) if isinstance(node, Group) else id(node) in ids)]
            after = next((n for n in stays if n > at), None)
            return rows[after] if after is not None else rows[stays[-1]] if stays else None

        group = self.model.group_of(last)
        if group is not None:
            found = next_to(self.model.rows(group), self.model.index_of(last).row())
            if found is not None:
                return found
        home = group if group is not None else last
        return next_to(self.model.rows(), self.model.index_of(home).row())

    def clear_list(self):
        if self.busy():
            self.status.setText(busy_note(texts.TOOL_NAME, 'songs'))
            return
        if any(t.changed for t in self.model.tracks):
            answer = self.ask_unsaved(texts.CLEAR_TITLE, texts.CLEAR_CONFIRM, texts.CLEAR_ANYWAY)
            if answer == 'save':
                self.save_as_chosen(self.model.tracks, all_saved=self.clear_list)
            if answer != 'drop':
                return
        self.history.forget(self.model.tracks)
        self.model.remove(list(self.model.tracks))
        self.show_all()
        self._edits_changed()
        self.update_editor()
        self.status.setText(texts.CLEARED)

    def _status_width(self) -> int:
        return status_width(self.view, (texts.STATUS_SAVED, texts.STATUS_UNSAVED, texts.STATUS_FAILED))

    # ----- ordering -----
    def sort_by_album(self):
        self.view.header().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.model.set_order(logic.album_order(self.model.tracks))

    def toggle_reorder(self):
        on = self.reorder_button.isChecked()
        self.view.reorder = on
        for shortcut in self.reorder_keys:
            shortcut.setEnabled(on)
        self.view.setSortingEnabled(not on)
        if on:
            self.view.header().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
            self.status.setText(texts.REORDER_ON.format(key=system.ALT_KEY))
        else:
            self.status.setText(texts.REORDER_OFF)

    def move_selected_to(self, target: int):
        moving = self.selected()
        if not moving or self.busy():
            return
        if not self.model.can_move(moving, target):
            self.status.setText(texts.CANNOT_MOVE)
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
        """Show the new order and number the moved songs' albums again, inside their own folder only: other folders,
        other albums and singles without numbers stay as they are."""
        beside = self.model.beside(moving[0])
        with self.editing(beside, texts.WHAT_ORDER, moved=len(moving)):
            self.model.set_order(order)
            numbered = logic.renumber(self.model.beside(moving[0]), moving)
        self.view.select_nodes(moving)
        self.update_editor()
        self.status.setText(texts.MOVED.format(count=len(moving)) + ' '
                            + (texts.NUMBERS_CHANGED.format(count=len(numbered)) if numbered else texts.NUMBERS_SAME))

    # ----- unsaved edits: one way in, and Undo -----
    @contextmanager
    def editing(self, tracks, what: str, *, group=None, moved: int = 0):
        """The one way to change unsaved edits: ``with self.editing(tracks, "Genre"): …change the tracks…``. The page
        is redrawn and the edit can be undone as one step, named ``what`` in "Undone: Genre on 200 songs". Edits in a
        row with the same ``group`` are one step (typing in one box) until something else happens. ``moved``: songs
        that also got another place in the list."""
        tracks = list(tracks)
        before = self.history.capture(tracks)
        order = list(self.model.tracks) if moved else None
        yield
        for track in self.history.record(what, before, group=group, moved=moved,
                                         order=(order, list(self.model.tracks)) if moved else None):
            track.edited()
        self.refresh()
        self._edits_changed()

    def undo(self):
        self._go_back(self.history.undo, texts.UNDONE, texts.NOTHING_TO_UNDO, 0)

    def redo(self):
        self._go_back(self.history.redo, texts.REDONE, texts.NOTHING_TO_REDO, 1)

    def _go_back(self, go, said, nothing: str, side: int):
        if self.busy():
            self.status.setText(busy_note(texts.TOOL_NAME, 'songs'))
            return
        step = go()
        if step is None:
            self.status.setText(nothing)
            return
        for track in step.tracks:
            track.edited()
        if step.order is not None:
            place = {id(track): n for n, track in enumerate(step.order[side])}      # songs added since stay behind
            self.model.set_order(sorted(self.model.tracks, key=lambda t: place.get(id(t), len(place))))
        if not all(map(self.model.is_shown, step.tracks)):
            self.show_all()                         # nothing changes out of sight
        self.refresh()
        self._edits_changed()
        self.update_editor()
        self.status.setText(said.format(what=step.what, count=step.count))

    # ----- unsaved edits after a crash (``recovery.py``) -----
    def _edits_changed(self):
        """Something was edited, saved or removed: the recovery file follows within ``KEEP_EDITS_MS``."""
        if not self._keep_timer.isActive():
            self._keep_timer.start()

    def _keep_edits(self):
        self._look_for_left_behind()
        if self._left_behind is None:               # what is in the file is not known yet: not written over
            return
        self.recovery.write_later(self._entries(), lambda error: self.ctx.log(texts.EDITS_NOT_KEPT.format(reason=error)))

    def _entries(self) -> list[dict]:
        """The unsaved edits of the list, after those of earlier crashes that nobody decided about yet (also when it is
        the same song: it has other edits now)."""
        groups = ((track, self.model.group_of(track)) for track in self.model.tracks if track.changed)
        mine = [entry_of(track, group.folder if group is not None else None) for track, group in groups]
        return [entry for entry in self._left_behind or [] if entry not in mine] + mine

    def showEvent(self, event):     # noqa: N802 (Qt's name)
        super().showEvent(event)
        self._look_for_left_behind()

    def _look_for_left_behind(self):
        """Once, when the page is first shown (not while the app starts)."""
        if self._left_behind is None:
            try:
                self._left_behind = self.recovery.read()
            except OSError as error:                # in use for a moment: again soon
                if not self._recovery_busy:
                    self.ctx.log(texts.EDITS_NOT_READ.format(reason=error))
                self._recovery_busy = True
                self._keep_timer.start()
                return
            self._show_left_behind()

    def _show_left_behind(self):
        left = self._left_behind
        self.recovery_strip.setVisible(bool(left))
        self.recovery_text.setText(texts.LEFT_BEHIND.format(count=self._songs_left_behind()) + (
            ' ' + texts.LEFT_BEHIND_COVERS if any(entry.get('cover') == 'new' for entry in left) else ''))

    def _songs_left_behind(self) -> int:
        return len({rename.key_of(entry['path']) for entry in self._left_behind})

    def bring_back_edits(self):
        """Read the songs again and make their edits again: one undo step."""
        if self.busy():
            self.status.setText(busy_note(texts.TOOL_NAME, 'songs'))
            return
        entries = list(self._left_behind)
        guard = self.ctx.guard()
        listed = media.Places((place, track) for track in self.model.tracks for place in track.places)

        def work(job):
            found, copies = [], recovery.saved_copies(guard)
            for number, entry in enumerate(entries):
                job.token.check()
                job.report(number / len(entries) * 100)
                found.append(recovery.find(entry, copies, listed.get(entry['path'])))
            return found

        self.job = self.ctx.jobs.submit(texts.JOB_BRING_BACK, 'Library', work,
                                        on_done=lambda found: self._brought_back(entries, found))
        self.set_busy(True)
        self.status.setText(texts.READING_TAGS)

    def _brought_back(self, entries, found):
        self.set_busy(False)
        if found is None:                           # cancelled: the offer stays
            self.status.setText('')
            return
        here = {id(track) for track in self.model.tracks}
        songs, left, missing, saved, older = {}, [], 0, 0, 0
        for entry, (track, why) in reversed(list(zip(entries, found))):                     # the newest edits first
            if track is not None and not track.changed and recovery.fits(entry, track):     # never over newer edits
                place = rename.key_of(entry['path'])
                newer, first = songs.get(place, (None, track))
                both = recovery.joined(entry, newer) if newer else entry
                if both is None:
                    left.append(entry)
                    older += 1
                else:
                    songs[place] = both, first
            elif why == recovery.SAVED:
                saved += 1
            else:                                   # they stay in the offer: only the owner forgets them
                left.append(entry)
                missing += why == recovery.NOT_REACHED
        pairs = list(reversed(songs.values()))
        left.reverse()
        self.show_all()
        by_folder: dict[str, list] = {}
        for entry, track in pairs:
            if id(track) not in here:
                by_folder.setdefault(entry['folder'], []).append(track)
        for folder, tracks in by_folder.items():
            self.model.add(tracks, Path(folder) if folder else None)
        self._left_behind = left
        self._show_left_behind()
        with self.editing([track for _, track in pairs], texts.WHAT_BROUGHT_BACK):
            for entry, track in pairs:
                recovery.bring_back(entry, track)
        self._edits_changed()                       # also when nothing could be brought back
        self.update_editor()
        said = ((texts.BROUGHT_BACK, len(pairs)), (texts.OLDER_EDITS, older), (texts.SAVED_ALREADY, saved),
                (texts.NOT_REACHED, missing), (texts.NOT_BROUGHT_BACK, len(left) - missing - older))
        self.status.setText(' '.join(text.format(count=count) for text, count in said if count))

    def forget_edits(self):
        if confirm(self, texts.FORGET_EDITS_TITLE, texts.FORGET_EDITS_CONFIRM.format(count=self._songs_left_behind())):
            self._left_behind = []
            self._show_left_behind()
            self._edits_changed()

    def shutdown(self):
        """The app closes normally: what is unsaved now was meant to go. Only an offer nobody answered stays."""
        self._keep_timer.stop()
        if self._left_behind is not None:
            try:
                self.recovery.write(self._left_behind)
            except OSError as error:
                self.ctx.log(texts.EDITS_NOT_KEPT.format(reason=error))

    # ----- editor -----
    def _field_box(self, key: str) -> QLineEdit:
        """One field's text box and its name (``field_labels``). Typing sets the field on every selected track."""
        name = label(texts.FIELD_LABELS[key])
        self.field_labels[key] = name
        box = FieldEdit()
        name.setBuddy(box)
        box.setAccessibleName(texts.FIELD_LABELS[key])
        box.setProperty('field', key)
        box.textEdited.connect(lambda text, key=key: self.field_edited(key, text))
        box.editingFinished.connect(lambda key=key: self._typed(key))
        box.undo_asked.connect(self.undo)
        box.redo_asked.connect(self.redo)
        box.song_asked.connect(lambda step, key=key: self.edit_next(step, key))
        box.can_undo, box.can_redo = lambda: bool(self.history.done), lambda: bool(self.history.undone)
        box.extend_menu = lambda menu, key=key: self._field_menu(key, menu)
        if key not in SMALL_FIELDS:             # no room in those: their right-click menu has it
            clear = add_box_button(box, QIcon(icons.line_icon('erase', theme.TEXT, 16)), texts.CLEAR_FIELD,
                                   texts.CLEAR_FIELD_TIP, lambda key=key: self.clear_field(key))
            self.clear_actions[key] = clear
            theme.bind(clear, lambda: clear.setIcon(QIcon(icons.line_icon('erase', theme.TEXT, 16))))
        # Shown on a field whose selected tracks had different values, once it was typed in: puts each track's own
        # value back.
        # A real button inside the box (v.8.4.0): Qt's own in-box action had no hover look (owner's button rule).
        keep = add_box_button(box, QIcon(icons.line_icon('undo', theme.TEXT, 16)), texts.KEEP_INDIVIDUAL,
                              texts.KEEP_INDIVIDUAL_TIP,
                              lambda key=key: self.keep_individual(key))
        self.keep_actions[key] = keep
        theme.bind(keep, lambda: keep.setIcon(QIcon(icons.line_icon('undo', theme.TEXT, 16))))
        return box

    def _field_menu(self, key: str, menu: QMenu):
        """The page's own lines in a box's right-click menu: for several songs, take the field off all of them, and
        give each its own value back once it was typed over."""
        chosen = self.selected()
        if len(chosen) < 2 or self.busy():
            return
        menu.addSeparator()
        clear = menu.addAction(texts.CLEAR_FIELD_MENU.format(field=texts.FIELD_LABELS[key], count=len(chosen)))
        clear.setEnabled(any(t.current.get(key) for t in chosen))
        clear.triggered.connect(lambda _=False: self.clear_field(key))
        if key in self.mixed:
            keep = menu.addAction(texts.KEEP_INDIVIDUAL)
            keep.setEnabled(not self.keep_actions[key].isHidden())
            keep.triggered.connect(lambda _=False: self.keep_individual(key))

    def update_editor(self, *_):
        self.history.close()                        # what is typed next is an undo step of its own
        chosen = self.selected()
        self.update_counts()
        has = bool(chosen) and not self.busy()
        self.editor_heading.setText(texts.EDITING.format(count=len(chosen)) if chosen else texts.SELECT_SONGS)
        self.head_line.fit()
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
            mixed = key in self.mixed
            box.setPlaceholderText((texts.MIXED_SHORTEST if key in SMALL_FIELDS else texts.MIXED_SHORT) if mixed else '')
            box.setToolTip(texts.MIXED_TEXT if mixed else self.next_tip if has else '')
            box.setCursorPosition(0)
            self._show_box_button(key, 'clear' if mixed else None)
            edited = value and any(t.current.get(key) != t.original.get(key) for t in chosen)
            self._show_problem(key, logic.value_problem(key, value, chosen) if edited else '')
        self.genre_presets.setEnabled(has)
        self.explicit_box.clear()
        able = [t for t in chosen if t.takes_explicit]
        holding = able or [t for t in chosen if t.can_explicit]     # greyed out, it still shows the mark a file has
        if holding:
            value = logic.shared_value(holding, 'explicit')
            if value == logic.KEEP_TEXT:
                self.explicit_box.addItem(texts.MIXED_TEXT, logic.KEEP_TEXT)
            self.explicit_box.addItem(texts.NONE_TEXT, '')           # each item holds the value it stands for
            for flag in ('Explicit', 'Clean'):
                self.explicit_box.addItem(texts.EXPLICIT_NAMES[flag], flag)
            self.explicit_box.setCurrentIndex(max(0, self.explicit_box.findData(value)))
        elif chosen:
            self.explicit_box.addItem(texts.NOT_APPLICABLE_WMA)
        self.explicit_box.setEnabled(has and bool(able))
        others = ', '.join(sorted({t.format for t in chosen if not t.takes_explicit}))
        note = (texts.EXPLICIT_ONLY_M4A if able else texts.EXPLICIT_GREYED).format(formats=others) if others else ''
        self.explicit_note.setText(note)
        self.explicit_box.setToolTip(note or texts.EXPLICIT_TIP)
        self.explicit_box.setAccessibleDescription(note)
        for widget in (self.revert_button, self.clear_meta_button,
                       self.cover_button, self.cover_more, self.remove_cover_button, self.remove_cover_small):
            widget.setEnabled(has)
        self.loading = False
        self._mark_edited(chosen)
        self.update_cover(chosen)

    def _show_box_button(self, key: str, which: str | None):
        """The small button inside a mixed field's box: 'clear' (Remove this field) until it is edited, then 'keep'
        (Keep individual values)."""
        self.keep_actions[key].setVisible(False)
        if key in self.clear_actions:
            self.clear_actions[key].setVisible(which == 'clear')
        if which == 'keep':                         # last: showing one makes room for it beside the text
            self.keep_actions[key].setVisible(True)

    def _mark_edited(self, chosen):
        """A field with unsaved edits on a selected track says so in words (its name gets " •" and screen readers hear
        "edited, not saved"), not only through the amber row colour (UX-13)."""
        for key, name in self.field_labels.items():
            edited = any(t.current.get(key, '') != t.original.get(key, '') for t in chosen)
            name.setText(texts.FIELD_LABELS[key] + (EDITED_MARK if edited else ''))
            name.setToolTip(texts.EDITED_TIP if edited else '')
            self.boxes[key].setAccessibleName(texts.FIELD_LABELS[key] + (texts.EDITED_NAME if edited else '')
                                              + (texts.MULTIPLE_NAME if key in self.mixed else ''))
            set_role(name, 'warning' if edited else None)

    def keep_individual(self, key: str):
        """Put back each selected track's own value for a field whose tracks had different values."""
        chosen = self.selected()
        with self.editing(chosen, texts.FIELD_LABELS[key], group=('field', key)):
            logic.apply_edit(chosen, key, logic.KEEP_TEXT, self.snapshot)
        self.loading = True
        self.boxes[key].setText('')
        self.loading = False
        self._show_box_button(key, 'clear')
        self._mark_edited(chosen)
        self._check(key, chosen, finished=True)

    def update_cover(self, chosen):
        if not chosen:
            self.cover_preview.setPixmap(QPixmap())
            self.cover_preview.setText('')
            self._say_cover(texts.NO_TRACK_SELECTED, '')
            self._cover_request += 1                # an answer still on its way belongs to no selection now
            return
        self._cover_request += 1
        request, first, several = self._cover_request, chosen[0].snapshot(), len(chosen) > 1
        side, ratio = self.cover_preview.width() - 8, self.devicePixelRatioF()
        if first.cover is None or first.cover is not logic.KEEP and len(first.cover) < QUICK_COVER:
            data, caption = logic.preview_cover(first)      # a small change in memory: nothing to wait for
            self._cover_ready(request, *cover_view(data, side, ratio), caption, several)
            return
        self.cover_preview.setPixmap(QPixmap())
        self.cover_preview.setText('…')
        self._say_cover(texts.READING_COVER, '')

        def read():                                 # the file may be on a slow drive: never on the window's thread
            try:
                data, caption = logic.preview_cover(first)
            except OSError:
                data, caption = None, texts.PREVIEW_UNAVAILABLE
            picture, facts = cover_view(data, side, ratio)
            try:
                self._cover_relay.ready.emit(request, picture, facts, caption, several)
            except RuntimeError:                    # the window closed meanwhile
                pass
        threading.Thread(target=read, name='cover preview', daemon=True).start()

    def _cover_ready(self, request: int, picture: QImage | None, facts: str, caption: str, several: bool):
        """Show a cover (``cover_view``), unless the selection changed since it was asked for (a late answer is
        dropped)."""
        if request != self._cover_request:
            return
        if several:
            caption = texts.FIRST_TRACK.format(caption=caption[0].lower() + caption[1:])
        if picture is not None and not picture.isNull():
            self.cover_preview.setPixmap(QPixmap.fromImage(picture))
        else:
            self.cover_preview.setPixmap(QPixmap())
            self.cover_preview.setText(texts.NO_COVER if picture is None else texts.PREVIEW_UNAVAILABLE_BOX)
        self._say_cover(caption, facts)

    def _say_cover(self, caption: str, facts: str):
        """What stands under the cover. A low page has no room for the picture's facts there: the tooltip has them."""
        self.cover_caption.setText(caption)
        self.cover_facts.setText(facts)
        self.cover_facts.setVisible(bool(facts) and not self._low)
        self.cover_preview.setToolTip(facts)

    def resizeEvent(self, event):   # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self._fit_page(low=self.height() < LOW_PAGE, narrow=self.scroll.width() < NARROW_PAGE)

    def eventFilter(self, watched, event):      # noqa: N802 (Qt's name)
        if event.type() == QEvent.Type.Resize:      # the scroll area: also when a side column comes or goes
            self._fit_page(low=self.height() < LOW_PAGE, narrow=self.scroll.width() < NARROW_PAGE)
        return False

    def _fit_page(self, low: bool, narrow: bool):
        """A small window: a smaller cover and smaller gaps, so the fields fit under the list and beside each other."""
        if narrow != self._narrow:
            self._narrow = narrow
            self.editor_layout.setSpacing(16 if narrow else 24)
            self.remove_cover_button.setVisible(not narrow)
            self.remove_cover_small.setVisible(narrow)
            for col, width in self._name_widths.items():
                self.editor_grid.setColumnMinimumWidth(col, width if narrow else max(width, LABEL_WIDTH))
            self.editor_grid.setColumnMinimumWidth(2, 4 if narrow else 16)      # between the two columns of fields
            for words in (self.cover_caption, self.cover_facts):
                words.setFixedWidth(NARROW_COVER_TEXT if narrow else COVER_SIZE)
        if low != self._low:
            first, self._low = self._low is None, low
            self.cover_preview.setFixedSize(*[SMALL_COVER if low else COVER_SIZE] * 2)
            if not first:
                self.update_cover(self.selected())      # drawn again, sharp at its new size

    def field_edited(self, key: str, text: str):
        """Typing sets this one field on every selected track (an emptied box removes the tag, and the status line
        says so). Clicking into or leaving a field changes nothing."""
        if self.loading:
            return
        if key in self.mixed and not text and not self.boxes[key].isUndoAvailable():
            self.keep_individual(key)       # Undo brought the box back to "Several values": that is not "remove them"
            return
        self._set_field(key, text, group=('field', key))

    def clear_field(self, key: str):
        """Take this field off every selected song, also when their values differ (the box is empty then, so there is
        nothing in it to erase)."""
        self.boxes[key].setText('')
        self._set_field(key, '')

    def _set_field(self, key: str, text: str, group=None):
        chosen = self.selected()
        with self.editing(chosen, texts.FIELD_LABELS[key], group=group):
            logic.apply_edit(chosen, key, text, self.snapshot)
        if key in self.mixed:
            self._show_box_button(key, 'keep')
        self._mark_edited(chosen)
        self._check(key, chosen, finished=False)

    def _typed(self, key: str):
        """The person left the box (or pressed Enter): a value that was only begun is now a problem."""
        chosen = self.selected()
        if not self.loading and any(t.current.get(key, '') != t.original.get(key, '') for t in chosen):
            self._check(key, chosen, finished=True)

    def _check(self, key: str, chosen: list[logic.Track], finished: bool):
        """Say what an edit of this field will do when it is saved, if that is not plain to see: a value the file
        cannot hold (the box turns red too), or an emptied box that removes the tag from these songs."""
        text = self.boxes[key].text()
        problem = logic.value_problem(key, text, chosen, finished)
        self._show_problem(key, problem)
        edited = [t for t in chosen if t.original.get(key) and not t.current.get(key)]
        if not problem and not text and edited:
            problem = texts.FIELD_REMOVED.format(field=texts.FIELD_LABELS[key], count=len(edited))
        self._say_while_typing(problem)

    def _edit_next_here(self, step: int):
        key = next((key for key, box in self.boxes.items() if box.hasFocus()), None)
        if key is not None:
            self.edit_next(step, key)

    def edit_next(self, step: int, key: str):
        """Ctrl+Down / Ctrl+Up in a box: choose the next or previous song of the list and stay in the same box."""
        chosen, tracks = self.selected(), self.model.shown_tracks
        if not chosen or self.busy():
            return
        position = {id(track): place for place, track in enumerate(tracks)}
        places = [position[id(track)] for track in chosen]
        place = max(places) + 1 if step > 0 else min(places) - 1
        if not 0 <= place < len(tracks):
            self.status.setText(texts.LAST_SONG if step > 0 else texts.FIRST_SONG)
            return
        self._typed(key)                            # says so if what was typed here cannot be saved
        track = tracks[place]
        group = self.model.group_of(track)
        if group is not None:
            self.view.expand(self.model.index_of(group))
        index = self.model.index_of(track)
        self.view.selectionModel().setCurrentIndex(index, QItemSelectionModel.SelectionFlag.NoUpdate)
        self.view.select_nodes([track])
        self.view.scrollTo(index)
        self.boxes[key].setFocus()
        self.boxes[key].selectAll()

    def _show_problem(self, key: str, problem: str):
        box = self.boxes[key]
        if bool(box.property('error')) != bool(problem):
            box.setProperty('error', bool(problem))
            box.style().unpolish(box)
            box.style().polish(box)
        box.setAccessibleDescription(problem)

    def _say_while_typing(self, note: str):
        """Show a note about the text being typed; '' takes the last one back once it is no longer true."""
        if note:
            self.status.setText(note)
        elif self._typing_note and self.status.text() == self._typing_note:
            self.status.setText('')
        self._typing_note = note

    def genre_preset(self, genre: str):
        """A genre picked from the presets list beside the Genre box."""
        self.boxes['genre'].setText(genre)
        self._set_field('genre', genre)

    def explicit_chosen(self, _index):
        if self.loading:
            return
        chosen, value = self.selected(), self.explicit_box.currentData() or ''
        with self.editing(chosen, texts.FIELD_LABELS['explicit']):
            logic.apply_edit(chosen, 'explicit', value, self.snapshot)
        self._mark_edited(chosen)

    def tidy_names(self):
        """Tidy names…: better titles and artists for the selected songs (or all), looked at first (``tidy_ui.py``), then
        ordinary unsaved edits."""
        songs = self.wanted()
        if not songs or self.busy():
            return
        dialog = TidyDialog(self, songs, all_shown=not self.finding)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        chosen = dialog.chosen() if accepted else []
        dialog.deleteLater()
        if not chosen:
            return
        with self.editing([track for track, _changes in chosen], texts.WHAT_TIDY):
            for track, changes in chosen:
                track.current.update(changes)
        self.update_editor()
        self.status.setText(texts.TIDIED.format(count=len(chosen)))

    def rename_files(self):
        """Rename files…: the files of the selected songs (or all) get names from their tags. Only files the app made
        (``rename.py``), after a window that shows every name (``rename_ui.py``), in the background."""
        songs = self.wanted()
        if not songs or self.busy():
            return
        dialog = RenameDialog(self, self.ctx, songs, self.name_pattern)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        self.name_pattern = dialog.pattern.currentData()
        chosen = dialog.chosen() if accepted else []
        dialog.deleteLater()
        if not chosen:
            return
        guard, items, outcomes = self.ctx.guard(), [(track.path, name) for track, name in chosen], []

        def work(job):
            def report(done, total, name):
                job.report(done / total * 100, texts.RENAME_PROGRESS.format(done=done, total=total, name=name))
            for outcome in rename.rename_many(items, guard, job.token, report):
                outcomes.append(outcome)                # also read after Cancel: those files have their new names
                if isinstance(outcome, Exception):
                    job.log(str(outcome))
            job.token.check()
            job.report(100, texts.RENAMED.format(count=sum(isinstance(one, Path) for one in outcomes)))

        self.job = self.ctx.jobs.submit(texts.JOB_RENAME.format(count=len(items)), 'Library', work,
                                        on_done=lambda _result: self._renamed(chosen, items, outcomes))
        self.set_busy(True)
        self.status.setText(texts.RENAMING.format(count=len(items)))

    def _renamed(self, chosen, items, outcomes):
        """The list follows the files, also those renamed before Cancel or a problem."""
        new_path, tracks = {}, []
        for (track, _name), (old, _new), outcome in zip(chosen, items, outcomes):
            if isinstance(outcome, Path):
                new_path[rename.key_of(old)] = track.path = outcome
                tracks.append(track)
        for track in self.model.tracks:                 # an edited copy knows the file it was made from
            if track.source is not None:
                track.source = new_path.get(rename.key_of(track.source), track.source)
        self._look_for_left_behind()
        for entry in self._left_behind or []:           # and so do the edits a crash left, still waiting in the offer
            for what in ('path', 'source'):
                entry[what] = str(new_path.get(rename.key_of(entry[what]), entry[what]))
        self.history.forget(tracks)
        self._edits_changed()
        self.set_busy(False)
        self.refresh()
        failed = [str(outcome) for outcome in outcomes if not isinstance(outcome, Path)]
        said = texts.RENAMED.format(count=len(tracks))
        left = len(items) - len(outcomes)
        if left:
            said += ' ' + texts.RENAME_LEFT.format(count=left)
            if self.job is not None and self.job.error and self.job.state != 'Cancelled':
                said += ' ' + self.job.error
        both = sum(os.path.lexists(old) and not rename.same_name(old, new) for (old, _), new in zip(items, outcomes)
                   if isinstance(new, Path))
        if both:
            said += ' ' + texts.RENAME_BOTH.format(count=both)
        self.status.setText(said + (' ' + texts.RENAME_NOT.format(count=len(failed)) if failed else ''))
        if failed:
            info(self, texts.RENAME_WINDOW_TITLE, texts.RENAME_NOT.format(count=len(failed)) + '\n\n'
                 + '\n'.join(failed[:15]))

    def number_tracks(self):
        chosen = self.selected()
        if chosen:
            with self.editing(chosen, texts.WHAT_NUMBERS):
                logic.number_tracks(chosen)
            self.update_editor()
            self.status.setText(texts.NUMBERED.format(count=len(chosen)))

    def revert_selected(self):
        chosen = self.selected()
        with self.editing(chosen, texts.REVERT):
            for track in chosen:
                track.revert()
        self.update_editor()

    def clear_metadata(self):
        chosen = self.selected()
        if not chosen or not confirm(self, texts.CLEAR_META_TITLE, texts.CLEAR_META_CONFIRM.format(count=len(chosen))):
            return
        with self.editing(chosen, texts.CLEAR_META_TITLE):
            logic.clear_metadata(chosen)
        self.update_editor()
        self.status.setText(texts.CLEAR_META_QUEUED.format(count=len(chosen)))

    def set_cover(self):
        if not self.selected():
            return
        path, _ = QFileDialog.getOpenFileName(self, texts.CHOOSE_COVER_ART, '', core_texts.IMAGES_FILTER)
        if not path:
            return
        try:
            image = Path(path).read_bytes()
        except OSError as error:
            QMessageBox.warning(self, texts.COVER_ART_TITLE, str(error))
            return
        self.use_cover(image)

    def paste_cover(self):
        """Ctrl+V in the list, or Paste under the cover: the picture that was copied goes to the selected songs."""
        if not self.selected():
            self.status.setText(texts.SELECT_FOR_COVER)
            return
        self._use_picture_in(self.copied(), texts.NO_PICTURE_COPIED)

    @staticmethod
    def copied():
        """What was copied last. A separate method so tests need no real clipboard."""
        return QApplication.clipboard().mimeData()

    def _use_picture_in(self, mime, without: str):
        try:
            image = picture_in(mime)
        except OSError as error:
            self.status.setText(texts.PICTURE_UNREADABLE.format(reason=error.strerror or error))
            return
        if image is None:
            self.status.setText(without)
        else:                                       # a moment later: a drop must not wait for a question about its size
            QTimer.singleShot(0, lambda: self.use_cover(image))

    def crop_cover(self):
        """Cut each selected song's cover to the square in its middle: unsaved edits, like any other new cover."""
        chosen = self.selected()
        if not chosen or self.busy():
            return
        copies, guard = [track.snapshot() for track in chosen], self.ctx.guard()
        self.job = self.ctx.jobs.submit(texts.JOB_CROP.format(count=len(chosen)), 'Library',
                                        lambda job: logic.crop_covers(copies, guard, job.token),
                                        on_done=lambda made: self._cropped(chosen, made))
        self.set_busy(True)
        self.status.setText(texts.PREPARING_COVER)

    def _cropped(self, chosen: list[logic.Track], made):
        self.set_busy(False)
        if made is None:                            # cancelled or failed
            self.status.setText((self.job.error if self.job is not None else '') or texts.COVER_NOT_CHANGED)
            return
        cut = [(track, image) for track, image in zip(chosen, made) if isinstance(image, bytes)]
        failed = [str(one) for one in made if isinstance(one, Exception)]
        with self.editing([track for track, _image in cut], texts.WHAT_CROP):
            for track, image in cut:
                logic.set_cover([track], image)
        self.update_cover(self.selected())
        said = texts.CROPPED.format(count=len(cut)) if cut else texts.NOTHING_TO_CROP if not failed else ''
        self.status.setText(' '.join([said, *failed[:3]]).strip())

    def use_cover(self, image: bytes):
        """Give the selected songs this picture, wherever it came from. JPEG and PNG go in as they are, anything else
        becomes a JPEG; a very large one is offered to be made smaller, since every song gets its own copy of it."""
        chosen = self.selected()
        if not chosen:
            return
        if self.busy():
            self.status.setText(busy_note(texts.TOOL_NAME, 'songs'))
            return
        side = None
        if len(image) > logic.COVER_LARGE:
            answer = self.ask_large_cover(image, len(chosen))
            if answer is None:
                return
            side = logic.COVER_SIDE if answer == 'smaller' else None
        if side is None and logic.cover_fits(image):
            self._cover_made(chosen, image)
            return
        guard = self.ctx.guard()
        self.job = self.ctx.jobs.submit(
            texts.JOB_COVER, 'Library', lambda job: logic.make_cover(image, guard, side, job.token),
            on_done=lambda made: self._cover_made(chosen, made))
        self.set_busy(True)
        self.status.setText(texts.PREPARING_COVER)

    def ask_large_cover(self, image: bytes, count: int) -> str | None:
        """'smaller', 'as_is' or None (cancel). A separate method so tests can answer it."""
        width, height = picture_size(image)
        box = QMessageBox(QMessageBox.Icon.Question, texts.LARGE_COVER_TITLE, texts.LARGE_COVER.format(
            count=count, size=logic.size_text(len(image)), width=width, height=height, side=logic.COVER_SIDE), parent=self)
        smaller = box.addButton(texts.MAKE_SMALLER, QMessageBox.ButtonRole.AcceptRole)
        as_is = box.addButton(texts.USE_AS_IT_IS, QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(smaller)
        box.exec()
        return {id(smaller): 'smaller', id(as_is): 'as_is'}.get(id(box.clickedButton()))

    def _cover_made(self, chosen: list[logic.Track], image: bytes | None):
        if self.busy():
            self.set_busy(False)
        if image is None:                           # cancelled, or not a picture
            reason = self.job.error if self.job is not None else ''
            self.status.setText(reason or texts.COVER_NOT_CHANGED)
            if reason:
                QMessageBox.warning(self, texts.COVER_ART_TITLE, reason)
            return
        with self.editing(chosen, texts.COVER):
            logic.set_cover(chosen, image)
        self.update_cover(self.selected())
        self.status.setText(texts.COVER_QUEUED.format(count=len(chosen)))

    def remove_cover(self):
        chosen = self.selected()
        with self.editing(chosen, texts.COVER):
            count = logic.remove_cover(chosen)
        self.update_cover(chosen)
        self.status.setText(texts.COVERS_REMOVED.format(count=count) if count else texts.NO_COVER_TO_REMOVE)

    def context_menu(self, point):
        index = self.view.indexAt(point)
        menu = self.row_menu(self.model.node_at(index)) if index.isValid() else QMenu(self)
        self.buttons.add_lines(menu, without=(self.play_button, self.send_button, self.remove_button) if index.isValid()
                               else ())                 # "Minimal"
        if not menu.isEmpty():
            menu.exec(self.view.viewport().mapToGlobal(point))
        menu.deleteLater()

    def row_menu(self, node) -> QMenu:
        """The right-click menu of a song's or a folder's row."""
        shown = node.folder if isinstance(node, Group) else node.path          # a folder row shows its folder
        menu = QMenu(self)
        play = QAction(texts.MENU_PLAY, menu)
        play.triggered.connect(lambda: self.play_selected(True))
        menu.addAction(play)
        queue = QAction(texts.MENU_QUEUE, menu)
        queue.triggered.connect(lambda: self.play_selected(False))
        menu.addAction(queue)
        add_send_menu(menu, self.ctx.bus, 'library', self.send_selected, enabled=not self.busy())
        menu.addSeparator()
        reveal = QAction(texts.MENU_REVEAL.format(manager=file_manager_name()), menu)
        reveal.triggered.connect(lambda: show_file(shown, self))
        menu.addAction(reveal)
        remove = QAction(texts.MENU_REMOVE, menu)
        remove.triggered.connect(self.remove_selected)
        remove.setEnabled(not self.busy())
        menu.addAction(remove)
        add_details_action(menu, lambda: self.show_row_details(node))
        return menu

    def show_row_details(self, node=None):
        """The Details window of a row: everything the list says about a song, also in hidden columns, and in full why it
        could not be saved. For a folder: the songs in it that could not be saved."""
        node = node or self.model.node_at(self.view.currentIndex())
        if node is None:
            self.status.setText(texts.SELECT_FOR_DETAILS)
        elif isinstance(node, Group):
            show_details(self, folder_title(node.folder), node.title(), '\n\n'.join(
                [str(node.folder), *(f'{t.path.name}: {t.problem or t.status}' for t in node.failed_tracks())]))
        else:
            show_details(self, node.path.name, self.model.data(self.model.index_of(node, STATUS_COLUMN),
                                                               Qt.ItemDataRole.ToolTipRole) or node.path.name,
                         details_text(node))

    # ----- saving -----
    def save_as_chosen(self, tracks, then=None, all_saved=None):
        """The main save, and every "save first" (closing, clearing, exporting, sending): into copies, or into the songs
        themselves when Settings says so. ``then`` and ``all_saved``: see ``save``."""
        if self.to_originals() and any(t.changed for t in tracks):
            self.save_to_original(tracks, then, all_saved)
        else:
            self.save(tracks, then, all_saved=all_saved)

    def save_to_original(self, tracks=None, then=None, all_saved=None):
        """These songs' edits (None: the selected ones') go into the files themselves, after a question (default No) that
        "Don't ask again" ends. No: nothing is saved, and what was to follow does not happen."""
        if self.busy():
            return
        todo = [t for t in (self.selected() if tracks is None else tracks) if t.changed]
        if not todo:
            self.status.setText(texts.SAVE_ORIGINAL_NOTHING)
            return
        # A song saved before stands for its copy in Tagged: that copy is written then, and the question says so.
        made = rename.made_by_app(self.ctx.guard())
        own = sum(rename.key_of(t.path) in made for t in todo)
        title, question = texts.SAVE_ORIGINAL_TITLE, texts.SAVE_ORIGINAL_CONFIRM.format(count=len(todo) - own)
        if own:
            note = texts.SAVE_ORIGINAL_OWN.format(count=own, folder=safety.TAGGED)
            question = f'{note}\n\n{question}'
            if own == len(todo):
                title, question = texts.SAVE_ORIGINAL_OWN_TITLE, note + texts.SAVE_ORIGINAL_OWN_CONFIRM.format(count=own)
        settings = self.ctx.settings
        if settings.get(ASK_ORIGINALS) is False or confirm(
                self, title, question, never=texts.SAVE_ORIGINAL_NEVER,
                on_never=lambda: settings.set(ASK_ORIGINALS, False)):
            self.save(todo, then, to_original=True, all_saved=all_saved)

    def save(self, tracks, then=None, to_original: bool = False, all_saved=None):
        """Save the changed tracks. ``then()`` runs afterwards (the exports use it), unless saving was
        cancelled, nothing saved, or the person chose not to go on after a failure. ``all_saved()`` only runs when
        nothing went wrong at all (closing the app). ``to_original``: into the files themselves
        (``save_to_original`` asked first)."""
        if self.busy():
            return
        todo = [t for t in tracks if t.changed]
        if not todo:
            self.status.setText(texts.NOTHING_TO_SAVE)
            if then is not None:
                then()
            return
        pairs = [(t, t.snapshot()) for t in todo]
        guard = self.ctx.guard()
        folders = None
        if self.keep_folders_box.isChecked():
            groups = [self.model.group_of(t) for t in todo]
            folders = [group.folder if group is not None else None for group in groups]
        outcomes = []       # filled by the job; also read after Cancel, so files already saved are not lost

        def work(job):
            def report(done, total, name):
                job.report(done / total * 100, texts.SAVE_PROGRESS.format(done=done, total=total, name=name))

            outcomes.extend(logic.save_many([copy for _, copy in pairs], guard, cancel=job.token, log=job.log,
                                            report=report, to_original=to_original, folders=folders))
            job.token.check()
            failed = sum(not isinstance(r, logic.Saved) for r in outcomes)
            job.report(100, (texts.SAVE_DONE_FAILED if failed else texts.SAVE_DONE).format(
                count=len(outcomes) - failed, failed=failed))
            return outcomes

        self.job = self.ctx.jobs.submit(texts.JOB_SAVE.format(count=len(todo)), 'Library', work,
                                        on_done=lambda results: self._saved(pairs, results, outcomes, then,
                                                                            to_original, all_saved))
        self.set_busy(True)
        self.status.setText(texts.SAVING.format(count=len(todo)))

    def _saved(self, pairs, results, partial=(), then=None, to_original: bool = False, all_saved=None):
        self._edits_changed()
        self.history.forget([track for (track, _), outcome in zip(pairs, results or partial)
                             if isinstance(outcome, logic.Saved)])          # Undo is only about what is not saved yet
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
            own = sum(isinstance(r, logic.Saved) and r.own for r in partial)
            if own:
                self.status.setText(texts.SAVE_STOPPED.format(count=saved)
                                    + texts.SAVE_ORIGINAL_OWN_SAVED.format(count=own, folder=safety.TAGGED))
            else:
                self.status.setText((texts.SAVE_ORIGINAL_STOPPED if to_original and saved else texts.SAVE_STOPPED)
                                    .format(count=saved))
            return
        errors = []
        for (track, _), outcome in zip(pairs, results):
            if isinstance(outcome, logic.Saved):
                logic.apply_saved(track, outcome)
            else:
                track.status, track.problem = texts.STATUS_FAILED, str(outcome)
                errors.append(f'{track.path.name}: {outcome}')
        self.refresh()
        self.update_editor()
        done = len(results) - len(errors)
        if to_original:
            replaced = [r.replaced for r in results if isinstance(r, logic.Saved) and r.replaced is not None]
            in_bin = sum(r.in_recycle_bin for r in replaced)
            kept = len(replaced) - in_bin
            own = sum(isinstance(r, logic.Saved) and r.own for r in results)
            words = texts.SAVE_ORIGINAL_SONGS if own or errors else texts.SAVE_ORIGINAL_RESULT
            self.status.setText(words.format(count=len(results), done=done, failed=len(errors))
                                + (texts.SAVE_ORIGINAL_OWN_SAVED.format(count=own, folder=safety.TAGGED) if own else '')
                                + (texts.SAVE_ORIGINAL_IN_BIN.format(count=in_bin) if in_bin else '')
                                + (texts.SAVE_ORIGINAL_KEPT.format(count=kept, folder=safety.ORIGINALS) if kept else ''))
        else:
            self.status.setText(texts.SAVE_RESULT.format(count=len(results), done=done, folder=safety.TAGGED,
                                                         failed=len(errors)))
        if then is not None:
            if errors and not confirm(self, texts.EXPORT_SAVE_FAILED_TITLE,
                                      texts.EXPORT_SAVE_FAILED.format(errors='\n\n'.join(errors[:15])),
                                      default_no=False):
                return
            then()
        elif errors:
            QMessageBox.warning(self, texts.SAVE_ERRORS_TITLE,
                                texts.SAVE_ERRORS.format(errors='\n\n'.join(errors[:30])))
        elif all_saved is not None:
            all_saved()

    # ----- exports -----
    def export(self, target: logic.ExportTarget):
        """Ask for the folder name, cover, Explicit and which tracks FIRST; only after the person confirms are the
        ticked tracks' unsaved edits saved (unticked tracks are never touched), then they are exported (UX-01).
        Cancelling the window saves nothing and keeps every edit."""
        if self.busy():
            return
        tracks = self.wanted()
        if not tracks:
            self.status.setText(texts.ADD_FILES_FIRST)
            return
        dialog = ExportDialog(self, self.ctx, target, tracks, explicit=self.explicit_choice,
                              names=self.export_names, pattern=self.name_pattern, square=self.square_covers)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            unsaved = sum(t.changed for t in tracks)
            self.status.setText(texts.EXPORT_CANCELLED_EDITS.format(target=target.name, count=unsaved) if unsaved
                                else texts.EXPORT_CANCELLED.format(target=target.name))
            return
        choice = dialog.choice()
        self.explicit_choice = choice.explicit
        self.export_names, self.name_pattern = choice.names, choice.names or self.name_pattern
        self.square_covers = choice.square if target is logic.APPLE else self.square_covers
        changed = [t for t in choice.tracks if t.changed]
        if changed:     # save just these; a file that cannot be saved is named and left out (save asks first)
            self.save_as_chosen(changed, then=lambda: self._export_saved(target, choice))
        else:
            self._run_export(target, choice)

    def _export_saved(self, target: logic.ExportTarget, choice: ExportChoice):
        ready = [t for t in choice.tracks if not t.changed]    # a file that could not be saved is left out
        if not ready:
            self.status.setText(texts.EXPORT_STOPPED.format(target=target.name))
            return
        self._run_export(target, dataclasses.replace(choice, tracks=ready))

    def _run_export(self, target: logic.ExportTarget, choice: ExportChoice):
        copies = [t.snapshot() for t in choice.tracks]
        guard = self.ctx.guard()

        def work(job):
            def report(done, total, name):
                job.report(message=texts.EXPORT_PROGRESS.format(number=done + 1, total=total, name=name))
            results, path = logic.export_many(copies, target, guard, explicit=choice.explicit, cancel=job.token,
                                              log=job.log, report=report, progress=lambda p: job.report(p),
                                              folder_name=choice.name, album=choice.name, cover=choice.cover,
                                              names=choice.names, square=choice.square)
            failed = sum(bool(r.error) for r in results)
            job.report(100, (texts.EXPORT_DONE_FAILED if failed else texts.EXPORT_DONE).format(
                count=len(results) - failed, failed=failed))
            return results, path

        self.job = self.ctx.jobs.submit(texts.EXPORT_JOB.format(target=target.name, name=choice.name, count=len(copies)),
                                        'Library', work,
                                        on_done=lambda result: self._exported(target, result, choice))
        self.set_busy(True)
        self.status.setText(texts.EXPORTING.format(count=len(copies), target=target.name, name=choice.name))

    def _exported(self, target, result, choice: ExportChoice | None = None):
        self.set_busy(False)
        job = self.job
        cancelled = job is not None and job.state == 'Cancelled'
        if result is None and cancelled and job.result:
            result = job.result         # Cancel keeps the finished files: export_many still returned them (UX-03)
        if result is None:
            if cancelled:
                self.status.setText(texts.EXPORT_CANCELLED_EARLY.format(target=target.name))
            else:
                self.status.setText(texts.EXPORT_FAILED.format(
                    target=target.name, reason=(job.error if job else '') or core_texts.INTAKE_UNKNOWN))
            return
        results, report = result
        done = [r for r in results if r.path]
        failed = [r for r in results if r.error]
        asked = len(choice.tracks) if choice is not None else len(results)
        folder = done[0].path.parent if done else None
        where = str(Path(target.subfolder, folder.name)) if folder else target.subfolder     # this system's separator
        if cancelled:
            self.status.setText(texts.EXPORT_CANCELLED_RESULT.format(
                target=target.name, done=len(done), where=where, failed=len(failed), left=asked - len(results),
                report=report.name))
        else:
            self.status.setText(texts.EXPORT_RESULT.format(target=target.name, done=len(done), where=where,
                                                           failed=len(failed), report=report.name))
        box = QMessageBox(self)
        box.setWindowTitle((texts.BOX_TITLE_CANCELLED if cancelled else texts.BOX_TITLE).format(target=target.name))
        text = (texts.BOX_CANCELLED.format(count=len(done), where=where, left=asked - len(results)) if cancelled
                else texts.BOX_DONE.format(count=len(done), where=where))
        if failed:
            text += ('\n\n' + texts.BOX_FAILED.format(count=len(failed)) + '\n'
                     + '\n'.join(f'{r.source.name}: {r.error}' for r in failed[:15]))
        if target is logic.SPOTIFY and choice is not None and choice.explicit:
            text += '\n\n' + texts.BOX_SPOTIFY_EXPLICIT
        box.setText(text)
        open_button = box.addButton(texts.OPEN_EXPORT_FOLDER, QMessageBox.ButtonRole.AcceptRole)
        report_button = box.addButton(texts.OPEN_REPORT, QMessageBox.ButtonRole.ActionRole)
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
            self.status.setText(texts.SELECT_TO_PLAY)
            return
        paths = [t.path for t in chosen]
        text = play_note(paths, self.ctx.bus.play_files(paths, now=now), now=now)
        unsaved = sum(t.changed for t in chosen)
        if unsaved:
            text += ' ' + texts.PLAY_UNSAVED.format(count=unsaved)
        self.status.setText(text)

    def send_to_convert(self):
        """The button: the selected songs, or all."""
        self._hand_over(self.wanted(), 'converter')

    def send_selected(self, target: str):
        """The right-click menu's "Send to"."""
        self._hand_over(self.selected(), target)

    def _hand_over(self, tracks, target: str):
        """Send these songs to another tool. It reads the files on disk, so unsaved edits are never sent silently: the
        person chooses to save them first or to send the saved files without them (UX-18)."""
        unsaved = [t for t in tracks if t.changed]
        if unsaved:
            answer = self.ask_unsaved_to_send(len(unsaved), target)
            if answer is None:
                return
            if answer == 'save':
                self.save_as_chosen(unsaved, then=lambda: self._send(tracks, target))
                return
        self._send(tracks, target)

    def ask_unsaved_to_send(self, count: int, target: str) -> str | None:
        """'save', 'as_is' or None (cancel). A separate method so tests can answer it."""
        box = QMessageBox(QMessageBox.Icon.Question, texts.UNSAVED_EDITS_TITLE,
                          texts.UNSAVED_TO_SEND.format(count=count, tool=core_texts.SEND_TARGETS[target]), parent=self)
        save = box.addButton(texts.SAVE_AND_SEND, QMessageBox.ButtonRole.AcceptRole)
        as_is = box.addButton(texts.SEND_SAVED, QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(save)
        box.exec()
        return {id(save): 'save', id(as_is): 'as_is'}.get(id(box.clickedButton()))

    def _send(self, tracks, target: str):
        left_out = sum(t.changed for t in tracks)
        self.status.setText(send_files(self.ctx.bus, target, [t.path for t in tracks],
                                       texts.EDITS_NOT_SENT.format(count=left_out) if left_out else ''))

    def has_unsaved(self) -> bool:
        """``can_close`` will ask: a window hidden in the tray comes forward first (v.8.10.0)."""
        return any(t.changed for t in self.model.tracks)

    def ask_unsaved(self, title: str, text: str, drop: str) -> str | None:
        """Unsaved edits would be lost: 'save', 'drop' (the button says ``drop``) or None (cancel, also when the
        window is closed). A separate method so tests can answer it."""
        box = QMessageBox(QMessageBox.Icon.Warning, title, text, parent=self)
        save = None if self.busy() else box.addButton(self._save_all_words()[0], QMessageBox.ButtonRole.AcceptRole)
        lose = box.addButton(drop, QMessageBox.ButtonRole.DestructiveRole)
        cancel = box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(save or cancel)
        box.setEscapeButton(cancel)
        box.exec()
        clicked = box.clickedButton()
        return 'drop' if clicked is lose else 'save' if save is not None and clicked is save else None

    def can_close(self) -> bool:
        """Asked by the window before the app closes. After Save the window closes by itself, unless a song failed."""
        unsaved = sum(t.changed for t in self.model.tracks)
        if not unsaved:
            return True
        question = texts.CLOSE_CONFIRM_ORIGINALS if self.to_originals() else texts.CLOSE_CONFIRM
        answer = self.ask_unsaved(texts.UNSAVED_CHANGES_TITLE, question.format(count=unsaved),
                                  texts.CLOSE_ANYWAY)
        if answer == 'save':
            self.save_as_chosen(self.model.tracks, all_saved=getattr(self.window(), 'close_again', self.window().close))
        return answer == 'drop'
