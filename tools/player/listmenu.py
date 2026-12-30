"""What can be done with songs already in the Player's list (v.8.10.0): the right-click menu, Play next, moving songs,
Show in Explorer, Edit tags, and Undo after Remove, Clear and dragging.

**Moving** works on the rows as they are shown. A song moves among the rows of its own folder; past the first or last of
them it leaves the folder and stands on its own above or below it (its file stays where it is), so moving never splits a
folder's row in two. A selected folder row moves with all its songs. Whole rows are stepped over, open or closed.
**Dragging** (v.8.20.0, ``dragging.py``) goes exactly where the line is (``move_to``): in the middle of another folder the song
stands on its own there, between that folder's two parts, as with Play next. Back in its own folder, it belongs to it again.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QItemSelection, QItemSelectionModel
from PySide6.QtWidgets import QMenu

from core.foldertree import GroupItem
from core.rowshift import shifts
from core.sendto import add_send_menu
from core.widgets import file_manager_name, shortcut_text, show_file

from . import fileinfo, texts

UP_KEYS, DOWN_KEYS, UNDO_KEYS = 'Alt+Up', 'Alt+Down', 'Ctrl+Z'
MOST_UNDOS = 20
MOST_SELECTED = 200         # more songs than this put back are not selected again (slow, and no help)


@dataclass
class Removed:
    """Songs taken off the list, with what is needed to put them back."""
    before: tuple                   # the whole list as it was
    gone: list
    current: object = None          # the current song if it was one of them, its place and whether the list was over
    position: float = 0.0
    finished: bool = False
    own: bool = True                # see reopen.LastList.own
    open_folders: set = field(default_factory=set)


@dataclass
class Moved:
    """Songs dragged to another place, with what is needed to put them back."""
    before: tuple                   # the whole list as it was
    folders: list                   # (song, the folder it was shown in) for those that changed
    songs: list


class ListMenu:
    def __init__(self, tab):
        self.tab = tab
        self.undos: list[Removed | Moved] = []
        self.menu = QMenu(tab)
        self.send_menu = None
        self.info_window = None

    @property
    def table(self):
        return self.tab.table

    # ----- the menu -----
    def show(self, point):
        table = self.tab.table
        self.fill(self.menu)
        if self.menu.actions():
            self.menu.popup(table.viewport().mapToGlobal(point))

    def fill(self, menu: QMenu):
        """The entries for the selected songs (none selected: only what concerns the whole list)."""
        menu.clear()
        if self.send_menu is not None:          # (clear() leaves the submenu itself behind)
            self.send_menu.deleteLater()
            self.send_menu = None
        tab, songs = self.tab, self.tab.selected_tracks()

        def add(text, slot, keys='', enabled=True):
            action = menu.addAction(text + (f'\t{shortcut_text(keys)}' if keys else ''))
            action.triggered.connect(lambda _checked=False: slot())
            action.setEnabled(enabled)
            return action

        if songs:
            menu.setDefaultAction(add(texts.MENU_PLAY, lambda: tab.play_track(songs[0])))
            add(texts.MENU_PLAY_NEXT, self.play_next, enabled=any(t is not tab.queue.current for t in songs))
            menu.addSeparator()
            add(texts.MENU_TOP, self.move_to_top, enabled=self.can_move())
            add(texts.MENU_UP, lambda: self.move(-1), UP_KEYS, self.can_move())
            add(texts.MENU_DOWN, lambda: self.move(1), DOWN_KEYS, self.can_move())
            menu.addSeparator()
            add(texts.EDIT_TAGS, lambda: tab.send_to_library(songs))
            self.send_menu = add_send_menu(menu, tab.ctx.bus, 'player', tab.send_selected)
            add(texts.MENU_SHOW.format(manager=file_manager_name()), lambda: show_file(songs[0].path, tab),
                enabled=len(songs) == 1)
            add(texts.INFO_ACTION, self.file_info, fileinfo.KEYS, len(songs) == 1)
            menu.addSeparator()
            add(texts.REMOVE, tab.remove_selected, 'Delete')
        if self.undos:
            add(self.undo_words(), self.undo, UNDO_KEYS)

    def file_info(self):
        """The technical side of the selected song; with none selected (the shortcut), of the one playing."""
        songs = self.tab.selected_tracks() or [track for track in [self.tab.queue.current] if track is not None]
        if len(songs) == 1:
            self.info_window = fileinfo.show(self.tab, songs[0].path)

    # ----- what plays next -----
    @shifts
    def play_next(self):
        tab = self.tab
        songs = [t for t in tab.selected_tracks() if t is not tab.queue.current]
        if not songs:
            return
        before, current = tab.queue.tracks, tab.queue.current
        rows = self._chosen_rows()
        beside = {id(t) for t in songs if current is not None and tab.queue.beside(t, current)}
        tab.queue.bring_next(songs)
        if any(a is not b for a, b in zip(before, tab.queue.tracks)):
            for row in rows:                    # a song from the playing song's own folder stays in it
                if id(self._songs(row)[0]) not in beside:
                    self._on_its_own(row, {id(t) for t in songs})
            tab._refill()
            self.select(songs)
        else:
            tab._look_ahead()                   # shuffle: only the order of play changed
        tab._say(texts.WILL_PLAY_NEXT.format(count=len(songs), title=songs[0].title))

    # ----- moving -----
    def can_move(self) -> bool:
        return len(self.tab.queue) > 1 and not self.tab.finder.finding      # (steps over hidden rows would surprise)

    def _chosen_rows(self) -> list:
        """The selected rows, less those inside a selected folder row (they move with it), in the order shown."""
        table = self.tab.table
        chosen = {id(item): item for item in table.selectedItems()}

        def inside(item):
            above = item.parent()
            while above is not None:
                if id(above) in chosen:
                    return True
                above = above.parent()
            return False
        rows = [item for item in chosen.values() if not inside(item)]
        return sorted(rows, key=self._place)

    @staticmethod
    def _place(item) -> list[int]:
        place = []
        while item is not None:
            above = item.parent()
            place.append((above or item.treeWidget().invisibleRootItem()).indexOfChild(item))
            item = above
        return place[::-1]

    @staticmethod
    def _songs(item) -> list:
        return [song.payload for song in item.songs()] if isinstance(item, GroupItem) else [item.payload]

    def _on_its_own(self, row, only=None):
        """This row leaves the folder it is in: a song stands alone, a folder inside the folder becomes a row of its own.
        ``only``: id() of the songs that go, when the others in the row stay (they are hidden while finding)."""
        if row.parent() is not None:
            for song in self._songs(row):
                if only is None or id(song) in only:
                    song.folder = row.folder if isinstance(row, GroupItem) else None

    @shifts
    def move(self, step: int):
        """Move the selected rows one row up (-1) or down (+1)."""
        rows = self._chosen_rows() if self.can_move() else []
        root = self.tab.table.invisibleRootItem()
        parents = {id(item.parent()): item.parent() or root for item in rows}
        leaving, moved = [], False
        for parent in parents.values():
            chosen = {id(item) for item in rows}
            count = parent.childCount()
            places = [i for i in range(count) if id(parent.child(i)) in chosen]
            edge = 0 if step < 0 else count - 1
            stuck = []                          # the rows already at the end they move to
            for i in places if step < 0 else reversed(places):
                if i == edge:
                    stuck.append(i)
                    edge -= step
                    continue
                # the row in the way goes to the other side, so the moving rows keep their selection and stay open
                self._pass(parent, i + step, i)
                moved = True
            if stuck and parent is not root and self._beyond(parent, step):
                leaving += [parent.child(i) for i in sorted(stuck)]
        if leaving:
            self._leave(leaving, step)
        elif moved:
            self._moved()

    @staticmethod
    def _pass(parent, start: int, to: int):
        """Take the row at ``start`` out and put it in at ``to``."""
        neighbour = parent.child(start)
        folders, is_open = [neighbour], []
        for item in folders:                    # a row taken out forgets which of its folders were open
            is_open.append(item.isExpanded())
            folders += [item.child(i) for i in range(item.childCount()) if isinstance(item.child(i), GroupItem)]
        parent.takeChild(start)
        parent.insertChild(to, neighbour)
        for item, opened in zip(folders, is_open):
            item.setExpanded(opened)

    def _beyond(self, parent, step: int) -> bool:
        """Is there anything above (below) the folder that ``parent`` belongs to?"""
        top = self._top(parent)
        root = self.tab.table.invisibleRootItem()
        return 0 <= root.indexOfChild(top) + step < root.childCount()

    @staticmethod
    def _top(item):
        while item.parent() is not None:
            item = item.parent()
        return item

    def _moved(self):
        """The rows were moved in the list: the queue takes their order."""
        tab = self.tab
        tab.queue.reorder(tab.table.payloads(), tab.selected_tracks())
        if tab._as_redrawn():
            tab.rows_moved()
        else:                                   # two parts of one folder meet: they become one row again
            songs = tab.selected_tracks()
            tab._refill()
            self.select(songs)
        self._show_selected()

    def _leave(self, rows, step: int):
        """These rows leave their folder: they stand above (below) its row, on their own."""
        root = self.tab.table.invisibleRootItem()
        order = []
        for i in range(root.childCount()):
            top = root.child(i)
            going = [t for row in rows if self._top(row) is top for t in self._songs(row)]
            ids = {id(t) for t in going}
            staying = [t for t in self._songs(top) if id(t) not in ids]
            order += going + staying if step < 0 else staying + going
        for row in rows:
            self._on_its_own(row)
        self._take_order(order)

    @shifts
    def move_to_top(self):
        rows = self._chosen_rows() if self.can_move() else []
        if not rows:
            return
        first = self.tab.table.invisibleRootItem().child(0)
        if not all(row.parent() is first for row in rows):      # songs of the first folder only move up inside it
            for row in rows:
                self._on_its_own(row)
        going = [song for row in rows for song in self._songs(row)]
        ids = {id(t) for t in going}
        self._take_order(going + [t for t in self.tab.table.payloads() if id(t) not in ids])

    # ----- dragging -----
    def belongs(self, row, parent: GroupItem) -> bool:
        """Is this row in that folder, or does it come from it (and may go back in)?"""
        if row.parent() is parent:
            return True
        home = row.folder.parent if isinstance(row, GroupItem) else row.payload.path.parent
        return home == parent.folder

    @shifts
    def move_to(self, parent: GroupItem | None, at: int) -> bool:
        """The selected rows go before the row ``at`` of ``parent`` (None: the list itself). False if nothing changed."""
        rows = self._chosen_rows() if self.can_move() else []
        above = parent
        while above is not None and rows:       # a folder cannot go into itself
            if any(above is row for row in rows):
                return False
            above = above.parent()
        if not rows:
            return False
        tab, table = self.tab, self.tab.table
        inside = parent or table.invisibleRootItem()
        songs = table.payloads()
        position = {id(t): i for i, t in enumerate(songs)}
        if at < inside.childCount():
            place = position[id(self._songs(inside.child(at))[0])]
        else:
            place = position[id(self._songs(inside.child(inside.childCount() - 1))[-1])] + 1
        going = [t for row in rows for t in self._songs(row)]
        ids = {id(t) for t in going}
        order = ([t for t in songs[:place] if id(t) not in ids] + going + [t for t in songs[place:] if id(t) not in ids])
        was = [(t, t.folder) for t in going]
        for row in rows:
            if row.parent() is parent:
                continue
            if parent is not None and self.belongs(row, parent):
                for song in self._songs(row):
                    song.folder = self._top(parent).folder
            else:
                self._on_its_own(row)
        changed = [(t, folder) for t, folder in was if t.folder != folder]
        if not changed and all(a is b for a, b in zip(order, songs)):
            return False
        self._keep(Moved(tab.queue.tracks, changed, going))
        place = table.verticalScrollBar().value()
        self._take_order(order)
        table.verticalScrollBar().setValue(place)       # the rows land under the mouse: the list does not jump
        self._show_selected()
        tab._say(texts.MOVED.format(count=len(going), title=going[0].title)
                 + (' ' + texts.MOVED_SHUFFLE if tab.queue.shuffle else ''), action=self.undo_action())
        return True

    def _take_order(self, order):
        songs = self.tab.selected_tracks()
        self.tab.queue.reorder(order, songs)
        self.tab._refill()
        self.select(songs)

    def select(self, songs):
        """Select these songs again after a redraw (a folder row whose songs are all among them, instead of them)."""
        table = self.tab.table
        ids = {id(t) for t in songs}
        chosen = QItemSelection()
        first = None

        def look(parent):
            nonlocal first
            for i in range(parent.childCount()):
                item = parent.child(i)
                if item.isHidden():
                    continue
                if all(id(t) in ids for t in self._songs(item)):
                    index = table.indexFromItem(item)
                    chosen.select(index, index)
                    first = item if first is None else first
                elif isinstance(item, GroupItem):
                    if any(id(t) in ids for t in self._songs(item)):
                        item.setExpanded(True)
                    look(item)
        look(table.invisibleRootItem())
        flags = QItemSelectionModel.SelectionFlag
        if first is not None:
            table.setCurrentItem(first, 0, flags.NoUpdate)
            table.selectionModel().select(chosen, flags.ClearAndSelect | flags.Rows)
            table.scrollToItem(first)

    def _show_selected(self):
        item = self.tab.table.currentItem()
        if item is not None:
            self.tab.table.scrollToItem(item)

    # ----- undo -----
    def remember(self, before, gone, current=None):
        """Songs are about to go off the list (``current``: the current song if it is one of them)."""
        tab = self.tab
        self._keep(Removed(before, list(gone), current, tab.place_to_remember(), tab.queue.finished,
                           tab.last_list.own, set(tab._open_folders)))

    def _keep(self, step):
        self.undos.append(step)
        del self.undos[:-MOST_UNDOS]

    def undo_words(self) -> str:
        """What Undo would do now."""
        if not self.undos:
            return texts.UNDO_WHAT
        last = self.undos[-1]
        return texts.UNDO_MOVE if isinstance(last, Moved) else texts.UNDO_REMOVE.format(count=len(last.gone))

    @shifts
    def undo(self):
        """Put the songs removed last back where they were. If the music stopped with them, that song waits, paused."""
        if not self.undos:
            return
        tab, last = self.tab, self.undos.pop()
        if isinstance(last, Moved):
            self._move_back(last)
            return
        tab.queue.put_back(last.before, last.gone)
        tab.last_list.own = tab.last_list.own or last.own
        tab._open_folders |= last.open_folders
        waits = last.current is not None and tab.queue.current is None
        if waits:
            tab.queue.select(next(i for i, t in enumerate(tab.queue.tracks) if t is last.current))
            tab.queue.finished = last.finished
        tab._refill()
        if waits and last.finished:
            tab._show_now_playing(last.current)
        elif waits:
            tab._hold(last.position)
        if len(last.gone) <= MOST_SELECTED:
            self.select(last.gone)
        tab._say(texts.PUT_BACK.format(count=len(last.gone)), action=self.undo_action())

    def _move_back(self, last: Moved):
        """The list in the order it had before; songs added since stay after the others."""
        tab = self.tab
        for song, folder in last.folders:
            song.folder = folder
        now, known = {id(t) for t in tab.queue.tracks}, {id(t) for t in last.before}
        tab.queue.reorder([t for t in last.before if id(t) in now] + [t for t in tab.queue.tracks if id(t) not in known],
                          last.songs)
        tab._refill()
        if len(last.songs) <= MOST_SELECTED:
            self.select(last.songs)
        tab._say(texts.MOVED_BACK, action=self.undo_action())

    def undo_action(self):
        """The Undo beside the message while there is something to put back."""
        return (texts.UNDO, self.undo) if self.undos else None
