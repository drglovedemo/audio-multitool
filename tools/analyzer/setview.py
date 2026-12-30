"""The DJ set on the BPM & Key page (v.8.26.0): a view that takes the list's place. The app puts the chosen songs in a good
order for mixing; the person moves, pins, swaps and takes out, and plays the set. Nothing is written: a set lives until the
app closes, and a speed chosen here counts only here.

``setlist.py`` holds the set, ``setorder.py`` finds the order (in the background), ``setrows.py`` and ``swappanel.py`` show them.
One line over the list always says what to do next.
"""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QHBoxLayout, QMenu, QTreeWidgetItem, QVBoxLayout, QWidget

from core import icons, motion, theme
from core.bus import play_note
from core.buttonlayout import ButtonLayout, Groups
from core.flow import FlowRow
from core.widgets import EmptyState, add_shortcut, button, expanding, footer, label, page, set_role, set_words

from . import logic, setlist, setorder, swappanel, tagging, texts
from .setrows import SONG_ROLE, SetRows, why_aside

PAGE_MARGIN = 28
LEAST_LIST = 430                # px the list keeps beside the Swap panel; with less, the panel takes its place
PIN_KEYS, SWAP_KEYS, ORDER_KEYS = 'Ctrl+P', 'Ctrl+E', 'Ctrl+R'
UP_KEYS, DOWN_KEYS, UNDO_KEYS = 'Alt+Up', 'Alt+Down', 'Ctrl+Z'
CLASH = 0.6                     # more hard changes than this share: the songs do not go together at all


def length_words(seconds: float) -> str:
    minutes = round(seconds / 60)
    if minutes < 60:
        return texts.SET_LENGTH.format(minutes=max(1, minutes))
    return texts.SET_LENGTH_HOURS.format(hours=minutes // 60, minutes=minutes % 60)


class SetView(QWidget):
    back = Signal()             # to the list of songs
    new_wanted = Signal()       # … to choose songs for another set
    changed = Signal()          # the set became empty, or is not any more

    def __init__(self, ctx, others=lambda: [], parent=None):
        """``others()``: the page's songs with a result, as ``setlist.SetSong``s: Swap offers those not in the set."""
        super().__init__(parent)
        page(self)
        self.ctx, self.others = ctx, others
        self.set = setlist.SetList()
        self.busy = False
        self._speeds_changed = False            # … since the set was ordered last

        across = QHBoxLayout(self)
        across.setContentsMargins(0, 0, 0, 0)
        across.setSpacing(0)
        page_box = QVBoxLayout()
        page_box.setContentsMargins(0, 0, 0, 0)
        page_box.setSpacing(0)
        across.addLayout(page_box, 1)
        layout = QVBoxLayout()
        layout.setContentsMargins(PAGE_MARGIN, 8, PAGE_MARGIN, 12)
        layout.setSpacing(10)
        page_box.addLayout(layout, 1)
        top = FlowRow(spacing=6)
        layout.addLayout(top)
        self.back_button = button(texts.SET_BACK, self.back.emit, 'ghost', texts.SET_BACK_TIP, icon='back')
        self.new_button = button(texts.SET_NEW, self.new_wanted.emit, 'ghost', texts.SET_NEW_TIP, icon='plus')
        self.undo_button = button(texts.SET_UNDO, self.undo, 'ghost', texts.SET_UNDO_NONE, icon='undo')
        self.order_button = button(texts.SET_ORDER, self.order_again, None, texts.SET_ORDER_TIP, icon='sort')

        self.summary = label('', 'dim', wrap=True)
        layout.addWidget(self.summary)
        hint = QHBoxLayout()                    # what to do next: one line, never a list of rules
        hint.setSpacing(8)
        self.hint_sign = label('')
        self.hint = expanding(label('', wrap=True))
        self.hint_button = button(texts.HINT_BPM_SHOW, self.show_next_unsure, 'ghost')
        hint.addWidget(self.hint_sign, 0, Qt.AlignmentFlag.AlignTop)
        hint.addWidget(self.hint, 1)
        hint.addWidget(self.hint_button)
        layout.addLayout(hint)
        self._hint_key = ''

        self.table = SetRows()
        EmptyState(self.table, texts.SET_EMPTY, 'list_music')
        self.table.speed_chosen.connect(self.count_as)
        self.table.moved.connect(self.move)
        self.table.itemSelectionChanged.connect(self._selected)
        self.table.itemDoubleClicked.connect(self._double_clicked)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._menu)
        self.panel = swappanel.SwapPanel()
        self.panel.chosen.connect(self._swap_with)
        self.panel.closed.connect(self.close_swap)
        body = QHBoxLayout()
        body.setSpacing(12)
        body.addWidget(self.table, 1)
        body.addWidget(self.panel)
        layout.addLayout(body, 1)
        self.aside = button('', self._show_aside, None, texts.ASIDE_SHOW_TIP, icon='question')     # what could not be placed, always in sight
        self.aside.setVisible(False)
        layout.addWidget(self.aside, 0, Qt.AlignmentFlag.AlignLeft)

        strip, foot = footer(PAGE_MARGIN)
        actions = FlowRow(spacing=6)
        self.pin_button = button(texts.SET_PIN, self.pin, None, texts.SET_PIN_TIP, icon='pin')
        self.swap_button = button(texts.SET_SWAP, self.swap, None, texts.SET_SWAP_TIP, icon='converter')
        self.out_button = button(texts.SET_OUT, self.take_out, None, texts.SET_OUT_TIP, icon='remove')
        self.play_button = button(texts.SET_PLAY, self.play, 'primary', texts.SET_PLAY_TIP, icon='play')
        self.status = label('', 'dim', wrap=True)
        foot.addLayout(actions)
        foot.addWidget(self.status)
        page_box.addWidget(strip)
        self.buttons = ButtonLayout(self, ctx.settings, 'analyzer', Groups(
            add=[self.back_button], edit=[self.new_button], results=[self.pin_button, self.swap_button, self.out_button],
            own=[self.undo_button, self.order_button], finish=[self.play_button]),
            across=across, top=top, foot=actions, foot_box=foot, status=self.status, margins=2 * PAGE_MARGIN)

        add_shortcut(self, UNDO_KEYS, self.undo, what=texts.SET_UNDO)
        add_shortcut(self, 'Escape', self.close_swap, what=texts.SWAP_CLOSE_WHAT)
        add_shortcut(self, ORDER_KEYS, self.order_again, shown_on=self.order_button)
        for keys, slot, shown_on, what in ((PIN_KEYS, self.pin, self.pin_button, ''), (SWAP_KEYS, self.swap, self.swap_button, ''),
                                           ('Delete', self.take_out, None, texts.SET_OUT), ('Return', self.play_here, None, texts.SET_PLAY_HERE),
                                           ('Enter', self.play_here, None, texts.SET_PLAY_HERE),
                                           (UP_KEYS, lambda: self.step(-1), None, texts.SET_UP),
                                           (DOWN_KEYS, lambda: self.step(1), None, texts.SET_DOWN)):
            add_shortcut(self.table, keys, slot, shown_on=shown_on, what=what).setContext(Qt.ShortcutContext.WidgetShortcut)
        theme.bind(self, self._draw_hint_sign)
        self.refresh()

    # ----- making a set, and ordering it again: in the background -----
    def make(self, songs: list[setlist.SetSong]):
        """A new set of these songs. The one before comes back with Undo."""
        self.close_swap()

        def work(job):
            looked = _look(songs, job.token)
            placed = [one for one in looked if one.can_be_placed]
            job.token.check()
            return looked, setlist.propose(placed)

        def done(found):
            self.set.start(*found)
            words = texts.SET_MADE.format(count=len(self.set))
            if self.set.aside:
                words += texts.SET_MADE_ASIDE.format(count=len(self.set.aside))
            self._speeds_changed = False
            self.refresh(words)
            self.table.scrollToTop()
            self.table.setFocus()               # the arrow keys and Alt+arrow work at once
        self._run(len(songs), work, done)

    def order_again(self):
        if self.busy or len(self.set) < 2:
            return
        songs = self.set.songs

        def done(order):
            better = self.set.order(order)
            self._speeds_changed = False
            self.refresh(texts.SET_ORDERED if better else texts.SET_ORDERED_SAME)
            self.table.setFocus()
        self._run(len(songs), lambda job: setlist.propose(songs), done)

    def add(self, songs: list[setlist.SetSong]):
        """More songs from the page, each where it fits best."""
        def done(looked):
            self.set.add(looked)
            self.refresh(texts.SET_ADDED.format(count=len(looked)))
            self.table.go_to([one.id for one in looked])
        self._run(len(songs), lambda job: _look(songs, job.token), done)

    def _run(self, count: int, work, done):
        """``work(job)`` in the background; until ``done(result)`` nothing can be changed."""
        self._set_busy(True)
        self._say(texts.SET_ORDERING.format(count=count))
        failed = []

        def finished(result):
            self._set_busy(False)
            if result is not None:
                done(result)
            else:
                self._say(failed[0] if failed else '', error=bool(failed))
        self.ctx.jobs.submit(texts.JOB_SET.format(count=count), 'BPM & Key', work, on_done=finished,
                             on_failed=lambda message: failed.append(str(message)), ask_before_close=False)

    def _set_busy(self, on: bool):
        self.busy = on
        self._set_enabled()

    # ----- what the person does -----
    def move(self, ids: list[int], to: int):
        if not self.busy and self.set.move(ids, to):
            self.refresh('')
            self.table.go_to(ids)

    def step(self, by: int):
        ids = self.table.selected_ids()
        if not self.busy and ids and self.set.step(ids, by):
            self.refresh('')
            self.table.go_to(ids)

    def pin(self):
        ids = [number for number in self.table.selected_ids() if self.set.place(number) is not None]
        if self.busy or not ids:
            self._say(texts.SET_CHOOSE_FIRST)
            return
        self.set.pin(ids, not all(self.set.get(number).pinned for number in ids))
        self.refresh('')

    def take_out(self):
        ids = self.table.selected_ids()
        if self.busy or not ids:
            return
        places = [self.set.place(number) for number in ids if self.set.place(number) is not None]
        self.set.take_out(ids)
        self.refresh('')
        if places and len(self.set):                # so Delete, Delete, Delete works
            self.table.go_to([self.set.songs[min(places[0], len(self.set) - 1)].id])

    def count_as(self, number: int, bpm: float):
        if self.busy:
            return
        before = self.set.get(number).result.bpm
        if self.set.count_as(number, bpm):
            self._speeds_changed = self._speeds_changed or self.set.get(number).result.bpm != before
            self.refresh('')

    def undo(self):
        if self.busy:
            return
        what = self.set.undo()
        if what:
            if what in ('speed', 'order', 'new'):
                self._speeds_changed = False
            self.refresh(texts.SET_UNDONE.format(what=texts.SET_UNDO_WHAT[what]))

    # ----- playing -----
    def play(self, begin: int = 0):
        """The set in the Player, in this order, from song number ``begin`` on."""
        songs = self.set.songs[begin or 0:]
        if self.busy or not songs:
            return
        paths = [str(one.path) for one in songs]
        missing = set(self.ctx.bus.play_in_order(paths))
        self.set.know({one.id: {'missing': str(one.path) in missing} for one in songs if one.missing != (str(one.path) in missing)})
        words = play_note(paths, [path for path in paths if path in missing])
        if self.set.aside:
            words += texts.SET_LEFT_OUT.format(count=len(self.set.aside))
        self.refresh(words)

    def play_here(self):
        place = self.set.place(self.table.current_id() or 0)
        if place is not None:
            self.play(place)

    def _double_clicked(self, item: QTreeWidgetItem, _column: int = 0):
        song = item.data(0, SONG_ROLE)
        place = self.set.place(song.id) if song is not None else None
        if place is not None:
            self.play(place)

    # ----- a better song for a place -----
    def swap(self):
        """Show the songs that fit better in the place of the current one."""
        number = next((n for n in [self.table.current_id(), *self.table.selected_ids()] if n is not None and self.set.place(n) is not None), None)
        if self.busy or number is None:
            self._say(texts.SET_CHOOSE_FIRST)
            return
        if not self.panel.isVisibleTo(self):
            with motion.blend(self):
                self.panel.setVisible(True)
                self._fill_swap(number)
                self._fit_panel()
        else:
            self._fill_swap(number)
        (self.panel.buttons or [self.panel.close_button])[0].setFocus()

    def close_swap(self):
        if not self.panel.isVisibleTo(self):
            return
        with motion.blend(self):
            self.panel.setVisible(False)
            self._fit_panel()
        self.table.setFocus()

    def _fill_swap(self, number: int):
        place, changes = self.set.place(number), self.set.changes()
        song = self.set.songs[place]
        self.panel.song_id = number
        self.panel.show_for(place + 1, song, changes[place - 1] if place else None, changes[place] if place < len(changes) else None,
                            self.set.better_for(number, self.others()))

    def _swap_with(self, better: setlist.Better):
        place = self.set.place(self.panel.song_id)
        if place is None or not self.set.swap(self.panel.song_id, better.song):
            return
        self.close_swap()
        self.refresh(texts.SET_SWAPPED.format(name=better.song.name, number=place + 1))
        self.table.go_to([better.song.id])
        if better.number is None:
            self._read_names([better.song])

    def _read_names(self, songs):
        """The title and artist of songs that came straight from the page."""
        def done(looked):
            if looked:
                self.set.know({one.id: {'title': one.title, 'artist': one.artist, 'seconds': one.seconds, 'missing': one.missing} for one in looked})
                self.refresh()
        self.ctx.jobs.submit(texts.JOB_SET.format(count=len(songs)), 'BPM & Key', lambda job: _look(songs, job.token), on_done=done,
                             ask_before_close=False)

    def _fit_panel(self):
        """Beside the list while it has room, else in its place."""
        shown = self.panel.isVisibleTo(self)
        room = self.width() - (self.buttons.column.width() if self.buttons.column.isVisibleTo(self) else 0) - 2 * PAGE_MARGIN
        beside = room - swappanel.WIDTH - 12 >= LEAST_LIST
        self.panel.setMinimumWidth(swappanel.WIDTH if beside else 0)
        self.panel.setMaximumWidth(swappanel.WIDTH if beside else 16777215)
        self.table.setVisible(not shown or beside)
        self.table.show_reasons(not shown)

    def resizeEvent(self, event):           # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        if self.panel.isVisibleTo(self):
            self._fit_panel()

    # ----- showing it -----
    def refresh(self, words: str | None = None):
        """Show the set as it is now; ``words``: what just happened, for the line at the bottom (None: leave it)."""
        changes = self.set.changes()
        self.table.show_set(self.set.songs, self.set.aside, changes)
        counts = {fit: sum(change.fit == fit for change in changes) for fit in (setorder.GOOD, setorder.POSSIBLE, setorder.HARD, setorder.UNKNOWN)}
        parts = [texts.SET_SONGS.format(count=len(self.set))]
        if self.set.seconds():
            parts.append(length_words(self.set.seconds()))
        if changes:
            parts.append(texts.SET_CHANGES.format(counts=', '.join(
                texts.SET_COUNTS[fit].format(count=count) for fit, count in counts.items() if count or fit == setorder.GOOD)))
        self.summary.setText('  ·  '.join(parts))
        self.summary.setVisible(bool(self.set.everything()))
        self._show_hint(counts, len(changes))
        aside = self.set.aside
        self.aside.setVisible(bool(aside))
        if aside:
            names = ', '.join(f'{one.name} ({why_aside(one)})' for one in aside[:2]) + (' …' if len(aside) > 2 else '')
            words_aside = f'{texts.ASIDE_TITLE.format(count=len(aside))}:  {names}'
            set_words(self.aside, self.fontMetrics().elidedText(words_aside, Qt.TextElideMode.ElideRight, 640).replace('&', '&&'))
        what = self.set.last_change
        self.undo_button.setToolTip(texts.SET_UNDO_TIP.format(what=texts.SET_UNDO_WHAT[what]) if what else texts.SET_UNDO_NONE)
        if words is not None:
            self._say(words)
        if self.panel.isVisibleTo(self):
            self._selected()
        self._set_enabled()
        self.changed.emit()

    def _show_hint(self, counts: dict, changes: int):
        unsure, keys = self.set.to_decide(), sum(one.unsure_key for one in self.set.songs)
        if not self.set.everything():
            key, words = '', ''
        elif len(self.set) < 2:
            key, words = 'info', texts.SET_ONE
        elif unsure:
            key, words = 'question', texts.HINT_BPM.format(count=len(unsure))
        elif self._speeds_changed:
            key, words = 'sort', texts.HINT_ORDER
        elif counts[setorder.HARD] > CLASH * changes and changes > 2:
            key, words = 'warning', texts.HINT_CLASH.format(hard=counts[setorder.HARD], all=changes)
        elif counts[setorder.HARD]:
            key, words = 'warning', texts.HINT_HARD.format(count=counts[setorder.HARD])
        elif keys:
            key, words = 'question', texts.HINT_KEY.format(count=keys)
        else:
            key, words = 'check', texts.HINT_READY
        self._hint_key = key
        self.hint.setText(words)
        self.hint.setVisible(bool(words))
        self.hint_sign.setVisible(bool(words))
        self.hint_button.setVisible(len(unsure) > 1 and key == 'question')
        self._draw_hint_sign()

    def _draw_hint_sign(self):
        if self._hint_key:
            colour = {'check': 'ok', 'info': 'muted', 'sort': 'muted'}.get(self._hint_key, 'warning')
            self.hint_sign.setPixmap(icons.line_icon(self._hint_key, theme.PALETTE[colour], 16))

    def show_next_unsure(self):
        """The next song whose BPM is still to be looked at, after the current one."""
        unsure = [one.id for one in self.set.to_decide()]
        if unsure:
            here = self.set.place(self.table.current_id() or 0)
            later = [number for number in unsure if here is None or self.set.place(number) > here]
            self.table.go_to([(later or unsure)[0]])
            self.table.setFocus()

    def _show_aside(self):
        self.table.go_to([self.set.aside[0].id])
        self.table.scrollToBottom()
        self.table.setFocus()

    def _selected(self):
        self._set_enabled()
        if self.panel.isVisibleTo(self) and not self.busy:      # the panel follows the song that is clicked
            ids = self.table.selected_ids()
            number = ids[0] if len(ids) == 1 else self.table.current_id()
            if number is not None and self.set.place(number) is not None:
                self._fill_swap(number)
            elif self.set.place(self.panel.song_id) is None:
                self.close_swap()

    def _set_enabled(self):
        free, ids = not self.busy, self.table.selected_ids()
        placed = [self.set.get(number) for number in ids if self.set.place(number) is not None]
        self.table.setEnabled(free)
        self.undo_button.setEnabled(free and bool(self.set.last_change))
        self.order_button.setEnabled(free and len(self.set) > 1)
        self.new_button.setEnabled(free)
        self.pin_button.setEnabled(free and bool(placed))
        self.swap_button.setEnabled(free and len(placed) == 1 and len(self.set) > 1)
        self.out_button.setEnabled(free and bool(ids))
        self.play_button.setEnabled(free and bool(len(self.set)))
        unpin = bool(placed) and all(one.pinned for one in placed)
        self.buttons.say(self.pin_button, texts.SET_UNPIN if unpin else texts.SET_PIN)
        self.buttons.fit()

    def _say(self, words: str, error: bool = False):
        set_role(self.status, 'error' if error else 'dim')
        self.status.setText(words)

    def _menu(self, point):
        item = self.table.itemAt(point)
        song = item.data(0, SONG_ROLE) if item is not None else None
        menu = QMenu(self)

        def line(words: str, slot, keys: str = '', on: bool = True):
            action = QAction(words.replace('&', '&&'), menu)
            if keys:
                action.setShortcut(QKeySequence(keys))
            action.setEnabled(on and not self.busy)
            action.triggered.connect(lambda _=False: slot())
            menu.addAction(action)
        if song is not None:
            place = self.set.place(song.id)
            line(texts.SET_PLAY_HERE, lambda: self.play(place), on=place is not None)
            menu.addSeparator()
            line(texts.SET_UNPIN if song.pinned else texts.SET_PIN, self.pin, PIN_KEYS, place is not None)
            line(texts.SET_SWAP, self.swap, SWAP_KEYS, self.swap_button.isEnabled())
            if song.found.bpm is not None:
                for bpm in sorted({song.found.bpm / 2, song.found.bpm, song.found.bpm * 2} - {song.result.bpm}):
                    line(texts.SET_COUNT_AS.format(bpm=logic.bpm_text(bpm)), lambda bpm=bpm: self.count_as(song.id, bpm))
            menu.addSeparator()
            line(texts.SET_UP, lambda: self.step(-1), UP_KEYS)
            line(texts.SET_DOWN, lambda: self.step(1), DOWN_KEYS)
            menu.addSeparator()
            line(texts.SET_OUT, self.take_out, 'Delete')
        self.buttons.add_lines(menu, without=(self.pin_button, self.swap_button, self.out_button) if song is not None else ())
        if not menu.isEmpty():
            menu.exec(self.table.viewport().mapToGlobal(point))

    def changeEvent(self, event):           # noqa: N802 (Qt's name)
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange and self.panel.isVisibleTo(self):
            self._selected()


def _look(songs, cancel) -> list[setlist.SetSong]:
    """The songs with their titles, artists and lengths from their tags, and whether their files are there."""
    looked = []
    for one, (path, artist, title, seconds) in zip(songs, tagging.playlist_lines([one.path for one in songs], cancel)):
        looked.append(replace(one, title=title, artist=artist, seconds=seconds, missing=not path.exists()))
    return looked
