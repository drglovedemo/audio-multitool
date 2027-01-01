"""DJ sets, the smaller page under BPM & Key in the sidebar (v.8.26.0; a page of its own, v.8.42.0). The app puts the chosen songs in a good
order for mixing; the person moves, pins, swaps and takes out, listens to a change, plays the set and saves it as a folder. The
songs themselves are only read, and a speed chosen here counts only here. The set is remembered for the next start.

``setlist.py`` holds the set, ``setorder.py`` finds the order (in the background), ``setrows.py`` shows it as a chain, ``energyline.py`` its energy,
``songpanel.py`` what can be done with a song, ``swappanel.py`` the songs that fit better, ``emptyset.py`` the page before there is a set,
``live/`` plays it like a DJ,
``setstore.py`` remembers it, ``setsave.py`` and ``savewindow.py`` save it, ``transition.py`` makes the change to listen to.
One line at the bottom always says what to do next.
"""
from __future__ import annotations

from dataclasses import replace

from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QInputDialog, QMenu, QStackedLayout, QTreeWidgetItem, QVBoxLayout, QWidget

from core import icons, motion, safety, theme, widgets
from core.bus import missing_note, play_note
from core.buttonlayout import ButtonLayout, Groups
from core.flow import FlowRow
from core.clip import ClipPlayer, good_rate
from core.errors import MultitoolError
from core.widgets import MenuButton, add_shortcut, Segmented, button, expanding, footer, label, open_folder, page, set_icon, set_role, set_words

from . import logic, memory, savewindow, setlist, setorder, setsave, setstore, swappanel, tagging, texts, transition
from .emptyset import EmptySet
from .energyline import EnergyLine
from .live.column import Column
from .live.deck import SetPlayer
from .live.knobs import How
from .live.mixcard import holds_keyboard
from .live.mixplace import MixPlace, give_keyboard
from .live.panel import SetPlayerPanel
from .setrows import SONG_ROLE, SetRows
from .shapebox import ShapeBox
from .songpanel import SongPanel

PAGE_MARGIN = 28
LINE_FROM = 560                 # px the page is high at least when the energy's line shows: below, the songs need the room
PIN_KEYS, SWAP_KEYS, ORDER_KEYS = 'Ctrl+P', 'Ctrl+E', 'Ctrl+R'
LISTEN_KEYS, SAVE_KEYS, HOW_KEYS = 'Ctrl+T', 'Ctrl+S', 'Ctrl+D'
TOUR_KEY = 'analyzer'           # the tour is asked for by the tool's id (tool.py, tour.py)
ARRIVE_MS = 70                  # between two songs that join the list while their folder is read
KEEP_MS = 700                   # a changed set is remembered this long after the last change
UP_KEYS, DOWN_KEYS, UNDO_KEYS = 'Alt+Up', 'Alt+Down', 'Ctrl+Z'
CLASH = 0.6                     # more hard changes than this share: the songs do not go together at all


def tour_buttons(ctx) -> list:
    """The quiet button that starts the guided tour of DJ sets, on both views of the page; none where the app has no tours."""
    if ctx.tours is None:
        return []
    return [button(texts.TOUR_NAME, lambda: ctx.tours.start(TOUR_KEY), 'ghost', texts.TOUR_TIP, icon='question')]


def length_words(seconds: float) -> str:
    minutes = round(seconds / 60)
    if minutes < 60:
        return texts.SET_LENGTH.format(minutes=max(1, minutes))
    return texts.SET_LENGTH_HOURS.format(hours=minutes // 60, minutes=minutes % 60)


class SetView(QWidget):
    pick_wanted = Signal()      # to the list of songs, to choose some for this set
    files_wanted = Signal(bool) # songs from the computer for this set (True: a folder)
    changed = Signal()          # the set became empty, or is not any more

    def __init__(self, ctx, others=lambda: [], parent=None, store: setstore.Store | None = None):
        """``others()``: the page's songs with a result, as ``setlist.SetSong``s: Swap offers those not in the set. ``store``: where the
        set is remembered (the guided tour's example gives one that keeps nothing)."""
        super().__init__(parent)
        page(self)
        self.ctx, self.others = ctx, others
        self.set = setlist.SetList()
        self.busy = False
        self.coming: list[setlist.SetSong] = []         # songs from the computer that are being listened to, in that order: seen already, not in the set yet
        self._expecting = False
        self._arrive = QTimer(self)             # they join the list one after the other, not all at once
        self._arrive.setInterval(ARRIVE_MS)
        self._arrive.timeout.connect(self._next_arrives)
        self._waiting: list[setlist.SetSong] = []
        self._hearing, self._settling = 0, None
        self._speeds_changed = False            # … since the set was ordered last
        self.store = store or setstore.Store()
        self.set.songs, self.set.aside = self.store.current()       # as it was when the app closed
        self._restored = bool(self.set.everything())    # … its files were not looked for yet
        self.set.name, self.set.whole = self.store.name, self.store.whole
        self.last_saved: Path | None = None     # the folder this set was saved in, or opened from
        self._keep = QTimer(self)
        self._keep.setSingleShot(True)
        self._keep.setInterval(KEEP_MS)
        self._keep.timeout.connect(self._remember)
        self.clip = ClipPlayer(self)
        self.clip.ended.connect(self._clip_ended)
        self._before_swap: QWidget | None = None        # what had the keyboard when the better songs were shown
        self._listening = 0                     # counts the changes asked for: only the newest is played

        self.front = QStackedLayout(self)       # the set, or, without one, how to make it
        self.work = QWidget()
        page(self.work)
        self.front.addWidget(self.work)
        across = QHBoxLayout(self.work)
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
        self.add_button = MenuButton(texts.SET_ADD, None, texts.SET_ADD_TIP)
        self.new_button = button(texts.SET_NEW, self.new_set, 'ghost', texts.SET_NEW_TIP, icon='plus')
        self.clear_button = button(texts.SET_CLEAR, self.clear_list, 'ghost', texts.SET_CLEAR_TIP, icon='clear')
        self.undo_button = button(texts.SET_UNDO, self.undo, 'ghost', texts.SET_UNDO_NONE, icon='undo')
        self.saved_button = MenuButton(texts.SAVED_SETS, 'ghost', texts.SAVED_SETS_TIP)
        self.shape_box = ShapeBox()
        self.shape_box.setCurrentIndex(max(0, self.shape_box.findData(logic.options()['set_shape'])))
        self.shape_box.currentIndexChanged.connect(self._shape_chosen)
        self.order_button = button(texts.SET_ORDER, self.order_again, None, texts.SET_ORDER_TIP, icon='sort')
        self.summary = label('', 'dim', wrap=True)
        self.parts_box = Segmented(list(texts.SET_PARTS.items()), 'dj')      # how much of each song is played
        self.parts_box.setAccessibleName(texts.SET_PARTS_NAME)
        self.parts_box.setToolTip(texts.SET_PARTS_TIP)
        self.parts_box.on_change(self._parts_chosen)
        self.about = QWidget()
        about = QHBoxLayout(self.about)
        about.setContentsMargins(0, 0, 0, 0)
        about.setSpacing(12)
        about.addWidget(self.summary, 1)
        about.addWidget(self.parts_box)
        head = QVBoxLayout()                    # (close together: in a low window every pixel is wanted below)
        head.setSpacing(4)
        head.addWidget(self.about)
        layout.addLayout(head)

        self.line = EnergyLine()
        self.line.chosen.connect(lambda number: (self.table.go_to([number]), self.table.setFocus()))
        head.addWidget(self.line)
        self.table = SetRows()
        self.table.speed_chosen.connect(self.count_as)
        self.table.moved.connect(self.move)
        self.table.listen_wanted.connect(self.listen)
        self.table.how_wanted.connect(lambda number: self.transition.show(number))
        self.table.itemSelectionChanged.connect(self._selected)
        self.table.itemDoubleClicked.connect(self._double_clicked)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._menu)
        self.pin_button = button(texts.SET_PIN, self.pin, None, texts.SET_PIN_TIP, icon='pin')
        self.swap_button = button(texts.SET_SWAP, self.swap, None, texts.SET_SWAP_TIP, icon='converter')
        self.out_button = button(texts.SET_OUT, self.take_out, None, texts.SET_OUT_TIP, icon='remove')
        self.listen_button = button(texts.PANEL_LISTEN, self.listen, None, texts.LISTEN_TIP, icon='speaker')
        self.aside = button('', self._show_aside, 'ghost', texts.ASIDE_SHOW_TIP, icon='question')       # what could not be placed, always in sight
        self.song = SongPanel(self.swap_button, self.listen_button, self.pin_button, self.out_button, self.aside)
        self.song.speed_chosen.connect(self.count_as)
        self.panel = swappanel.SwapPanel()
        self.panel.chosen.connect(self._swap_with)
        self.panel.closed.connect(self.close_swap)
        self.player = SetPlayer(ctx, self)
        self.player.how = self.set.how
        self.player.changed.connect(self._player_changed)
        self.player.said.connect(self._say)
        self.player.lost.connect(lambda number: (self.set.know({number: {'missing': True}}), self.refresh()))
        self.deck = SetPlayerPanel(self.player)
        self.beside = Column(self.song, self.panel, self.deck)
        self.transition = MixPlace(self, self.table, self.beside, self.player)         # the card for one transition
        self.transition.card.how_chosen.connect(self.set_how)
        self.transition.card.listen_wanted.connect(lambda number: self.listen(self.set.place(number)))
        self.deck.mix_wanted.connect(lambda: self.transition.show(self.player.number if self.player.number is not None else -1))
        self.deck.moved.connect(self.transition.follow_sound)
        body = QHBoxLayout()
        body.setSpacing(16)
        body.addWidget(self.table, 1)
        body.addWidget(self.beside)
        layout.addLayout(body, 1)

        strip, foot = footer(PAGE_MARGIN)
        actions = FlowRow(spacing=6)
        self.save_button = button(texts.SAVE_SET, self.save_set, 'primary', texts.SAVE_SET_TIP, icon='save')
        self.folder_button = button(texts.SAVESET_OPEN, self._open_saved, None, texts.SAVESET_OPEN_TIP, icon='folder_open')
        self.folder_button.setVisible(False)            # until a set was saved
        self.play_button = button(texts.SET_PLAY, self.play, None, texts.SET_PLAY_TIP, icon='play')
        says = QWidget()                        # what to do next, one line, never a list of rules; under it what just happened
        said = QVBoxLayout(says)
        said.setContentsMargins(0, 0, 0, 0)
        said.setSpacing(2)
        hint = QHBoxLayout()
        hint.setSpacing(8)
        self.hint_sign = label('')
        self.hint = expanding(label('', wrap=True))
        self.hint_button = button('', self._do_hint, 'ghost')
        hint.addWidget(self.hint_sign)
        hint.addWidget(self.hint, 1)
        hint.addWidget(self.hint_button)
        said.addLayout(hint)
        self._hint_key, self._to_do = '', None
        self.status = label('', 'dim', wrap=True)
        said.addWidget(self.status)
        foot.addLayout(actions)
        foot.addWidget(says)
        page_box.addWidget(strip)
        self.buttons = ButtonLayout(self.work, ctx.settings, 'analyzer', Groups(
            add=[self.add_button], edit=[self.new_button, self.clear_button, self.saved_button], results=[self.folder_button],
            help=tour_buttons(ctx), own=[self.undo_button, self.shape_box, self.order_button], choices={self.shape_box: self.shape_box},
            finish=[self.play_button, self.save_button], narrow_top=[[self.undo_button], [self.new_button, self.clear_button], [self.order_button], [self.saved_button]],
            short={self.saved_button: texts.SAVED_SHORT}, narrow_foot=[[self.play_button]]),
            across=across, top=top, foot=actions, foot_box=foot, status=says, margins=2 * PAGE_MARGIN, one_line=True)
        self.empty_undo = button(texts.SET_UNDO, self.undo, None, icon='undo')
        self.first = first = MenuButton(texts.EMPTY_CHOOSE, 'primary', texts.SET_ADD_TIP)
        saved = MenuButton(texts.SAVED_SETS, None, texts.SAVED_SETS_TIP)
        self.empty = EmptySet([first, saved, self.empty_undo], tour_buttons(ctx))
        page(self.empty)
        self.front.addWidget(self.empty)
        for key in (self.saved_button, saved):
            key.menu.aboutToShow.connect(lambda menu=key.menu: self._fill_saved(menu))
        for key in (self.add_button, first):
            key.add_action(texts.SET_ADD_LIST, self.pick_wanted.emit)
            key.add_action(texts.SET_ADD_FILES, lambda: self.files_wanted.emit(False))
            key.add_action(texts.SET_ADD_FOLDER, lambda: self.files_wanted.emit(True))

        add_shortcut(self, UNDO_KEYS, self.undo, what=texts.SET_UNDO)
        add_shortcut(self, 'Escape', lambda: self.transition.close() if self.transition.open else self.close_swap(), what=texts.SWAP_CLOSE_WHAT)
        add_shortcut(self, ORDER_KEYS, self.order_again, shown_on=self.order_button)
        add_shortcut(self, SAVE_KEYS, self.save_set, shown_on=self.save_button)
        add_shortcut(self, LISTEN_KEYS, self.listen, shown_on=self.listen_button)
        for keys, slot, shown_on, what in ((PIN_KEYS, self.pin, self.pin_button, ''), (SWAP_KEYS, self.swap, self.swap_button, ''),
                                           ('Delete', self.take_out, None, texts.SET_OUT), ('Return', self.play_here, None, texts.SET_PLAY_HERE),
                                           ('Enter', self.play_here, None, texts.SET_PLAY_HERE),
                                           (HOW_KEYS, self.show_how, None, texts.MIX_NAME),
                                           (UP_KEYS, lambda: self.step(-1), None, texts.SET_UP),
                                           (DOWN_KEYS, lambda: self.step(1), None, texts.SET_DOWN)):
            add_shortcut(self.table, keys, slot, shown_on=shown_on, what=what).setContext(Qt.ShortcutContext.WidgetShortcut)
        self.deck.shortcuts(self)
        theme.bind(self, self._draw_hint_sign)
        ctx.bus.playing.connect(self._show_playing)
        self.refresh()
        self._show_playing(*ctx.bus.playing_now)
        QApplication.instance().aboutToQuit.connect(self._leave)

    # ----- which set it is -----
    def new_set(self):
        """An empty set without a name, here on the page. The one before comes back with Undo."""
        self._empty(self.set.begin_new)

    def clear_list(self):
        """Every song out of this set. Undo brings them back."""
        self._empty(self.set.clear)

    def _empty(self, change):
        if self.busy:
            return
        self.clip.stop()
        self.player.stop()
        self.close_swap()
        change()
        self._speeds_changed = self._restored = False
        self.refresh('')
        self.first.setFocus()

    def ask_name(self) -> QInputDialog:
        """Ask what the set is called, without waiting."""
        dialog = QInputDialog(self)
        dialog.setWindowTitle(texts.SET_RENAME_TITLE)
        dialog.setLabelText(texts.SET_RENAME_LABEL)
        dialog.setTextValue(self.set.name)
        dialog.setOkButtonText(texts.SET_RENAME_DO)
        dialog.setCancelButtonText(texts.CANCEL)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.textValueSelected.connect(self.rename)
        dialog.open()
        return dialog

    def rename(self, name: str):
        if not self.busy and self.set.rename(name):
            self.refresh('')

    def fill_menu(self, menu: QMenu):
        """The menu behind the set's name."""
        for words, slot, on in ((texts.SET_RENAME, self.ask_name, True), (texts.SET_NEW, self.new_set, bool(self.set.everything() or self.set.name)),
                                (texts.SET_CLEAR, self.clear_list, bool(self.set.everything())), (texts.SAVE_SET, self.save_set, bool(len(self.set))),
                                (texts.SET_TO_PLAYER, self.play_in_player, bool(len(self.set)))):
            menu.addAction(words, slot).setEnabled(on and not self.busy)
        menu.addSeparator()
        self._add_saved(menu)

    # ----- making a set, and ordering it again: in the background -----
    def make(self, songs: list[setlist.SetSong]):
        """A new set of these songs. The one before comes back with Undo."""
        self.close_swap()
        self._restored, shape = False, self.shape()

        def work(job):
            looked = _look(songs, job.token)
            job.token.check()
            looked = _with_energy(looked, shape, job)
            placed = [one for one in looked if one.can_be_placed]
            return looked, setlist.propose(placed, shape, _mixes(placed, False, job.token))      # (at once; ``_hear_songs`` makes it better soon)

        def done(found):
            self.player.stop()                  # it is another set
            self.coming = []
            self.set.start(*found)
            words = self._and_aside(texts.SET_MADE.format(count=len(self.set)))
            self._speeds_changed = False
            with self.table.shifting():
                self.refresh(words)
                self.table.scrollToTop()
            self.table.setFocus()               # the arrow keys and Alt+arrow work at once
            self._settling = _by_hand(self.set.songs)
            self._find_energy()
        self._run(len(songs), work, done)

    # ----- songs from the computer: seen while they are listened to -----
    def expect(self):
        """Files were chosen: from now on they show up here."""
        self.close_swap()
        self.transition.close()
        self._expecting, self.coming, self._waiting = True, [], []
        self._set_busy(True)
        self.refresh(texts.SET_FROM_FILES)

    def comes(self, songs):
        """These songs are being listened to now, or were: then they have a result."""
        if not self._expecting:
            return
        known = {one.path: number for number, one in enumerate(self.coming)}
        found = False
        for song in songs:
            waits = next((n for n, one in enumerate(self._waiting) if one.path == song.path), None)
            if song.path in known:
                self.coming[known[song.path]] = replace(song, id=self.coming[known[song.path]].id)
                found = True
            elif waits is not None:
                self._waiting[waits] = replace(song, id=self._waiting[waits].id)
            elif self.set.find(song.path) is None:
                self._waiting.append(song)
        if found:
            self._show_coming()
        if self._waiting and not self._arrive.isActive():
            self._next_arrives()
            self._arrive.start()

    def _next_arrives(self):
        if not self._waiting:
            self._arrive.stop()
            return
        many = max(1, len(self._waiting) // 12)     # (hundreds that are known already do not take a minute)
        self.coming += self._waiting[:many]
        del self._waiting[:many]
        self._show_coming(joins=True)

    def _show_coming(self, joins: bool = False):
        bar = self.table.verticalScrollBar()
        at_end = bar.value() >= bar.maximum() - 2
        if joins:
            with self.table.shifting():
                self._show_songs()
        else:
            self._show_songs()
        if joins and at_end and bar.maximum() > bar.value():        # who looks at the end goes along
            motion.tween(self.table, 'follow', bar.value(), bar.maximum(), lambda value: bar.setValue(round(value)), duration=motion.QUICK)
        done = sum(one.why != 'not_done' for one in self.coming)
        self._say(texts.SET_LISTENING.format(done=done, total=len(self.coming) + len(self._waiting)) if self.coming else texts.SET_FROM_FILES, quiet=True)

    def as_seen(self, song: setlist.SetSong) -> setlist.SetSong:
        """The same song as the one that is seen already: it glides to its place."""
        seen = next((one for one in (*self.coming, *self._waiting) if one.path == song.path), None)
        return replace(song, id=seen.id) if seen is not None else song

    def arrived(self, more: bool):
        """All were listened to. ``more``: they are put in order next, and stay in sight until then."""
        if not self._expecting:
            return
        self._arrive.stop()
        self.coming += self._waiting
        self._expecting, self._waiting = False, []
        self._set_busy(False)
        if more:
            self._show_songs()
        else:
            self._coming_over()

    def _coming_over(self):
        """They are in the set now, or will never be."""
        if self.coming or not self.set.everything():
            self.coming = []
            self.refresh()

    def order_again(self):
        if self.busy or len(self.set) < 2:
            return
        songs, shape, whole = self.set.songs, self.shape(), self.set.whole

        def work(job):
            known = _with_energy(songs, shape, job)
            return known, _best_order(known, shape, whole, job)

        def done(found):
            known, order = found
            self.set.know({one.id: {'found': one.found} for one in known if one.found.energy is not None})
            better = self.set.order(order)
            self._speeds_changed = False
            with self.table.shifting():
                self.refresh(texts.SET_ORDERED if better else texts.SET_ORDERED_SAME)
            self.table.setFocus()
        self._run(len(songs), work, done)

    def _parts_chosen(self, which: str):
        if self.set.play_whole(which == 'whole'):
            self.refresh('')

    def shape(self) -> str:
        return self.shape_box.currentData()

    def _shape_chosen(self, *_):
        logic.save_options(set_shape=self.shape())
        self.order_again()

    def _bring_up_to_date(self):
        """Songs whose result is from an older version of the app are heard again, quietly; the set can be used meanwhile. Then the energies."""
        paths = sorted({one.path for one in self.set.songs if not one.missing and memory.outdated(one.found)})
        if not paths:
            self._find_energy()
            return
        results = {}

        def work(job):
            def finished(index, outcome):
                if isinstance(outcome, logic.Result):
                    results[paths[index]] = outcome
                job.report(len(results) / len(paths) * 100)
            memory.analyze_many(paths, cancel=job.token, on_known=lambda known: [finished(*each) for each in known.items()], on_result=finished)
            return True

        def done(_result):
            shown = {path: logic.in_range(result, logic.options()['bpm_range']) for path, result in results.items()}
            before = [(one.id, one.result.bpm, one.result.camelot) for one in self.set.songs]
            if self.set.new_results(shown):
                if before != [(one.id, one.result.bpm, one.result.camelot) for one in self.set.songs]:
                    self._speeds_changed = True         # the order was made with the old ones
                self.refresh()
            self._find_energy()
        self.ctx.jobs.submit(texts.JOB_AGAIN.format(count=len(paths)), 'BPM & Key', work, on_done=done, ask_before_close=False)

    def _hear_songs(self):
        """A set from before v.9.1.0, or songs that were added: until this is done their transitions are at their ends."""
        songs, asked, shape, whole, settling = self.set.songs, self._hearing + 1, self.shape(), self.set.whole, self._settling == _by_hand(self.set.songs)
        self._hearing = asked

        def work(job):
            from .live import chain
            planner = chain.planner()
            if planner.knows(songs):
                return None
            planner.learn(songs, cancel=job.token, on_song=lambda share: job.report(share * 90))
            return setlist.propose(songs, shape, _mixes(songs, whole, job.token)) if settling else []

        def done(news):
            if news and asked == self._hearing and settling and self._settling == _by_hand(self.set.songs) and not self.busy and not self.player.active and shape == self.shape():
                self._settling = None
                self.set.settle(news)                       # nobody touched the new set yet: its songs glide to where they mix best
                with self.table.shifting():
                    self.refresh(self._and_aside(texts.SET_SETTLED))
            if news is not None and asked == self._hearing:
                self.player.plan_again()
                self.transition.refresh()
        if songs:
            self.ctx.jobs.submit(texts.JOB_HEAR.format(count=len(songs)), 'BPM & Key', work, on_done=done, ask_before_close=False)

    def _find_energy(self):
        """The energy of songs that were analyzed before the app knew it, and how the songs are built (for the transitions): found quietly, the set can be used
        meanwhile."""
        self._hear_songs()
        wanted = {one.path for one in self.set.songs if one.energy is None and not one.missing}
        if not wanted:
            return

        def done(energy):
            if energy:
                self.set.know({one.id: {'found': replace(one.found, energy=energy[one.path])} for one in self.set.everything()
                               if one.path in energy and one.energy is None})
                self.refresh()
        self.ctx.jobs.submit(texts.ENERGY_FINDING.format(count=len(wanted)), 'BPM & Key', lambda job: memory.fill_energy(
            sorted(wanted), cancel=job.token, on_song=lambda count: job.report(count / len(wanted) * 100)), on_done=done,
            ask_before_close=False)

    def add(self, songs: list[setlist.SetSong]):
        """More songs from the page, each where it fits best."""
        def done(looked):
            self.coming = []
            self.set.add(looked)
            self._find_energy()
            with self.table.shifting():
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
                self._coming_over()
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

    # ----- remembered for the next start -----
    def opened(self):
        """The page is shown: a set from the last start is looked at once, for files that are gone."""
        if not self._restored:
            return
        self._restored = False
        songs = self.set.everything()

        def done(there):
            self.set.know({one.id: {'missing': not here} for one, here in zip(songs, there or ()) if one.missing == here})
            self.refresh()
            self._bring_up_to_date()
        self.ctx.jobs.submit(texts.JOB_SET.format(count=len(songs)), 'BPM & Key', lambda job: [one.path.is_file() for one in songs],
                             on_done=done, ask_before_close=False)

    def _remember(self):
        try:
            if self.store.keep(self.set.songs, self.set.aside, self.set.name, self.set.whole):
                self.store.save()
        except OSError as error:
            self.ctx.log(texts.SET_NOT_KEPT.format(reason=error))

    def _leave(self):
        """The app closes."""
        try:
            self.clip.stop()
            self.player.close()
            self._remember()
        except RuntimeError:                    # the window is gone already
            pass

    # ----- saving it as a folder -----
    def save_set(self):
        if self.busy or not len(self.set):
            return
        guard = self.ctx.guard()
        window = savewindow.SaveWindow(self, self.set.songs, len(self.set.aside), guard.root, self.set.name, self.set.whole)
        accepted = window.exec() == QDialog.DialogCode.Accepted
        window.deleteLater()
        if accepted and window.as_mix:
            self.save_mix(window.name, window.songs_there, window.kind, window.small)
        elif accepted and not self.busy:
            self.save_as(window.name, window.plan.items, window.key_style)

    def save_mix(self, name: str, songs: list, kind: str, small: bool = False):
        """The set as one file (v.9.1.0). It takes a while, so the page stays free: what is made is the set as it is now."""
        guard, hows, whole = self.ctx.guard(), [self.set.how(*pair) for pair in zip(songs, songs[1:])], self.set.whole
        failed, made = [], []

        def work(job):
            from . import mixfile
            made.append(mixfile.make(songs, hows, name, kind, guard, small=small, whole=whole, cancel=job.token, progress=lambda share, song: job.report(share * 100, song)))
            return made[0]

        def done(_result):
            if not made:
                self._say(failed[0] if failed else texts.SAVESET_STOPPED, error=bool(failed))
                return
            self.last_saved = made[0].folder
            self.folder_button.setVisible(True)
            self._say(texts.MIXFILE_DONE.format(folder=f'{safety.DJ_SETS}/{made[0].folder.name}'))
        self._say(texts.MIXFILE_MAKING)
        self.ctx.jobs.submit(texts.MIXFILE_JOB.format(count=len(songs)), 'BPM & Key', work, on_done=done, on_failed=lambda message: failed.append(str(message)))

    def save_as(self, name: str, items: list, key_style: str):
        guard = self.ctx.guard()
        failed, made = [], []

        def work(job):
            saved = setsave.save(items, name, guard, key_style=key_style, cancel=job.token, progress=lambda done, total, song: job.report(
                done / total * 100, texts.SAVESET_PROGRESS.format(done=done, total=total, name=song)))
            for line in (*saved.notes, *(f'{song.name}: {why}' for song, why in saved.failed)):
                job.log(line)
            made.append(saved)              # (Cancel pressed at the very end: the job says cancelled, the set is there)
            return saved

        def done(_result):
            saved = made[0] if made else None
            self._set_busy(False)
            if saved is None:
                self._say(failed[0] if failed else texts.SAVESET_STOPPED, error=bool(failed))
                return
            self.last_saved, self.set.name = saved.folder, name
            self.store.add(name, saved.folder, saved.files, self.set.whole)
            try:
                self.store.save()
            except OSError as error:
                self.ctx.log(texts.SET_NOT_KEPT.format(reason=error))
            words = texts.SAVESET_DONE.format(count=len(saved.files), folder=f'{safety.DJ_SETS}/{saved.folder.name}')
            if saved.failed:
                words += texts.SAVESET_FAILED.format(count=len(saved.failed), first=f'{saved.failed[0][0].name} ({saved.failed[0][1]})')
            if saved.notes:
                words += texts.SAVESET_NOTES.format(count=len(saved.notes))
            self.refresh()
            self._say(words, error=bool(saved.failed))
        self._set_busy(True)
        self._say(texts.SAVESET_SAVING.format(count=len(items)))
        self.ctx.jobs.submit(texts.SAVESET_JOB.format(count=len(items)), 'BPM & Key', work, on_done=done,
                             on_failed=lambda message: failed.append(str(message)))

    def _open_saved(self):
        if self.last_saved is not None:
            open_folder(self.last_saved, self)

    def _fill_saved(self, menu: QMenu):
        menu.clear()
        self._add_saved(menu)

    def _add_saved(self, menu: QMenu):
        saved = self.store.saved()
        for name, when, folder, count in saved[:20]:
            action = menu.addAction(texts.SAVED_LINE.format(name=name, count=count).replace('&', '&&'))
            action.setToolTip(f'{when.replace("T", " ")}\n{folder}')
            action.setEnabled(not self.busy)
            action.triggered.connect(lambda _=False, name=name, folder=folder: self.open_saved(name, folder))
        if not saved:
            menu.addAction(texts.SAVED_NONE).setEnabled(False)

    def open_saved(self, name: str, folder: Path):
        """A set that was saved before, in its own order. Undo brings the one before back."""
        def work(job):
            songs = self.store.open(folder)
            return [replace(one, missing=not one.path.is_file()) for one in songs]

        def done(songs):
            if not songs or all(one.missing for one in songs):
                self._say(texts.SAVED_GONE.format(name=name), error=True)
                return
            self.player.stop()
            self.set.put(songs, name=name, whole=self.store.was_whole(folder))
            self.last_saved, self._speeds_changed = folder, False
            self.refresh(texts.SAVED_OPENED.format(name=name))
            self._bring_up_to_date()
        self.close_swap()
        self._run(1, work, done)

    # ----- listening to one change -----
    def new_results(self, results: dict):
        """From the list of songs: {path: result}."""
        if results and self.set.new_results(results):
            self.refresh()

    def listen(self, number: int | None = None):
        """The change after song ``number`` (counted from 0), or after the selected one; again: stop."""
        number = None if number is False else number         # (a button's click says False, and the first change is 0)
        if self.clip.playing and number in (None, self.table.heard):
            self.clip.stop()
            return
        if number is None:
            number = self.set.place(self.table.current_id() or 0)
        if self.busy or number is None or number + 1 >= len(self.set):
            self._say(texts.LISTEN_NEEDS)
            return
        self.clip.stop()
        one, other = self.set.songs[number], self.set.songs[number + 1]
        self._listening += 1
        asked, failed, how, songs, whole = self._listening, [], self.set.how(one, other), self.set.songs[:number], self.set.whole
        before = songs, [self.set.how(*pair) for pair in zip(songs, self.set.songs[1:])]

        def done(clip):
            if asked != self._listening or not self.isVisible():
                return
            if clip is None:
                self._say(failed[0] if failed else '', error=bool(failed))
                return
            self.ctx.bus.hush.emit()
            try:
                self.clip.play(clip.samples, clip.rate, clip.seconds)
            except MultitoolError as error:
                self._say(str(error), error=True)
                return
            self.table.set_heard(self.set.place(one.id))
            self._say(texts.LISTEN_PLAYING.format(one=one.name, other=other.name) + ('' if clip.matched else texts.LISTEN_LOOSE))
            self._show_listening()
        self._say(texts.LISTEN_PREPARING)
        self.ctx.jobs.submit(texts.LISTEN_JOB, 'BPM & Key', lambda job: transition.make(one, other, how, before=before, whole=whole, rate=good_rate(), cancel=job.token),
                             on_done=done, on_failed=lambda message: failed.append(str(message)), ask_before_close=False)

    def _clip_ended(self):
        self.table.set_heard(None)
        self._say('')
        self._show_listening()

    def _show_listening(self):
        playing = self.clip.playing
        set_icon(self.listen_button, 'pause' if playing else 'speaker')
        set_words(self.listen_button, texts.LISTEN_STOP if playing else texts.PANEL_LISTEN)
        self._set_enabled()

    def hideEvent(self, event):             # noqa: N802 (Qt's name)
        super().hideEvent(event)
        self.clip.stop()

    # ----- playing -----
    def play(self, begin: int = 0):
        """The set as one mix, from song number ``begin`` on (``live/``)."""
        if self.busy or not len(self.set):
            return
        self.clip.stop()
        gone = {one.id for one in self.set.songs if not one.path.exists()}
        self.set.know({one.id: {'missing': one.id in gone} for one in self.set.songs if one.missing != (one.id in gone)})
        words = missing_note([one.path for one in self.set.songs if one.id in gone])
        if self.set.aside:
            words += texts.SET_LEFT_OUT.format(count=len(self.set.aside))
        self.refresh(words.strip())
        self.player.play(self.set.songs, begin or 0)

    def play_in_player(self):
        """The set in the Player, in this order, one song after the other."""
        songs = self.set.songs
        if self.busy or not songs:
            return
        self.clip.stop()
        paths = [str(one.path) for one in songs]
        missing = set(self.ctx.bus.play_in_order(paths))
        self.set.know({one.id: {'missing': str(one.path) in missing} for one in songs if one.missing != (str(one.path) in missing)})
        words = play_note(paths, [path for path in paths if path in missing])
        if self.set.aside:
            words += texts.SET_LEFT_OUT.format(count=len(self.set.aside))
        self.refresh(words)

    def _show_playing(self, path: str, _running: bool = True):
        """The song that is heard is marked in the set: the set player's, else the one in the Player, whoever started it."""
        if self.player.active:
            path = str(self.player.song.path) if self.player.song is not None else ''
        self.table.set_playing(path)
        self.line.set_playing(next((one.id for one in self.set.songs if self.table.is_playing(one)), None))

    def _player_changed(self):
        """Another song, another state."""
        self._show_playing(*self.ctx.bus.playing_now)
        if self.player.active != self.beside.playing:
            now = self.window().focusWidget()
            pressed = now is self.play_button if self.player.active else now is not None and holds_keyboard(self.deck)
            with motion.blend(self):
                self.beside.open(self.player.active)
            self._set_enabled()
            if pressed:                             # Play is off while the set plays, and the player is gone afterwards: each hands the keyboard to the other
                (self.deck.play_button if self.player.active else self.play_button).setFocus(Qt.FocusReason.OtherFocusReason)
        elif self.player.active:
            self.beside.fit()                       # (the last song has no key for a transition)

    def set_how(self, number: int, how: How):
        """How this song goes into the next one."""
        if not self.busy and self.set.set_how(number, how):
            self.refresh('')                    # (the player hears of it there, as after Undo)

    def show_how(self):
        """The card for the way from the current song into the next one."""
        place = self.set.place(self.table.current_id() or 0)
        if self.busy or place is None or place + 1 >= len(self.set):
            self._say(texts.LISTEN_NEEDS)
            return
        self.transition.show(place)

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
            self._before_swap = self.window().focusWidget()
            with motion.blend(self):
                self.song.setVisible(False)
                self.panel.setVisible(True)
                self.beside.fit()
                self._fill_swap(number)
        else:
            self._fill_swap(number)
        (self.panel.buttons or [self.panel.close_button])[0].setFocus()

    def close_swap(self):
        if not self.panel.isVisibleTo(self):
            return
        back = holds_keyboard(self.panel)
        with motion.blend(self):
            self.panel.setVisible(False)
            self.song.setVisible(True)
            self.beside.fit()
            self._show_song()
        if back:
            give_keyboard(self._before_swap, self.table)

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
        self.table.setFocus()                   # (on the new song, which is shown next)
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

    def resizeEvent(self, event):           # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self._show_line()

    def _show_line(self):
        self.line.setVisible(self.line.known() and self.height() >= LINE_FROM)

    # ----- showing it -----
    def _show_songs(self) -> list:
        """The list as it is now, with the songs that are only on their way; returns the changes."""
        changes = self.set.changes()
        self.table.show_set((*self.set.songs, *self.coming), self.set.aside, changes, [self.set.how(*pair) for pair in zip(self.set.songs, self.set.songs[1:])])
        return changes

    def refresh(self, words: str | None = None):
        """Show the set as it is now; ``words``: what just happened, for the line at the bottom (None: leave it)."""
        changes = self._show_songs()
        self.player.show_set(self.set.songs, self.set.whole)
        self.parts_box.set_value('whole' if self.set.whole else 'dj')
        self.transition.refresh()
        if not len(self.set) and self.player.active:        # its page would be out of sight
            self.player.stop()
        counts = {fit: sum(change.fit == fit for change in changes) for fit in (setorder.GOOD, setorder.POSSIBLE, setorder.HARD, setorder.UNKNOWN)}
        parts = [texts.SET_SONGS.format(count=len(self.set))]
        if self.set.seconds():
            parts.append(length_words(self.set.seconds()))
        if changes:
            said = {setorder.GOOD: texts.SET_GOOD, setorder.POSSIBLE: texts.SET_POSSIBLE, setorder.HARD: texts.SET_HARD,
                    setorder.UNKNOWN: texts.SET_UNKNOWN}
            parts.append(texts.SET_CHANGES.format(counts=', '.join(
                said[fit].format(count=count) for fit, count in counts.items() if count or fit == setorder.GOOD)))
        self.summary.setText('  ·  '.join(parts))
        self.about.setVisible(bool(self.set.everything()))
        self._show_hint(counts, len(changes))
        self.line.show_set(self.set.songs)
        self.line.set_playing(next((one.id for one in self.set.songs if self.table.is_playing(one)), None))
        self._show_line()
        aside = self.set.aside
        self.song.show_aside(bool(aside))
        if aside:
            words_aside = texts.ASIDE_TITLE.format(count=len(aside)) + ': ' + ', '.join(one.name for one in aside)
            self.aside.ensurePolished()
            set_words(self.aside, self.aside.fontMetrics().elidedText(words_aside, Qt.TextElideMode.ElideRight, swappanel.WIDTH - 96).replace('&', '&&'))
        self.front.setCurrentWidget(self.work if self.set.everything() or self.coming or self._expecting else self.empty)
        self.empty.show_again(logic.options()['set_made'] or bool(self.store.saved()))
        self.folder_button.setVisible(self.last_saved is not None and self.last_saved in {folder for name, _when, folder, _count in self.store.saved()
                                                                                        if name == self.set.name})
        what = self.set.last_change
        self.empty_undo.setVisible(bool(what))
        self.undo_button.setToolTip(texts.SET_UNDO_TIP.format(what=texts.SET_UNDO_WHAT[what]) if what else texts.SET_UNDO_NONE)
        if words is not None:
            self._say(words)
        self._selected()
        self._keep.start()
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
        self._to_do = next(((words, do) for on, words, do in (
            (bool(unsure) and key == 'question', texts.HINT_SHOW, self.show_next_unsure), (key == 'sort', texts.SET_ORDER, self.order_again),
            (key == 'warning', texts.HINT_SHOW, self.show_next_hard)) if on), None)
        self.hint_button.setText(self._to_do[0] if self._to_do else '')
        self.hint_button.setVisible(self._to_do is not None)
        self._draw_hint_sign()

    def _do_hint(self):
        if self._to_do is not None:
            self._to_do[1]()

    def show_next_hard(self):
        """The song after the next hard change: the one to swap, or to listen to."""
        hard = [n + 1 for n, change in enumerate(self.set.changes()) if change.fit == setorder.HARD]
        if hard:
            here = self.set.place(self.table.current_id() or 0)
            self.table.go_to([self.set.songs[next((n for n in hard if here is None or n > here), hard[0])].id])
            self.table.setFocus()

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
        self.close_swap()
        self.table.go_to([self.set.aside[0].id])
        self.table.scrollToBottom()
        self.table.setFocus()

    def _show_song(self):
        """The panel for what is selected."""
        ids, changes = [number for number in self.table.selected_ids() if self.set.get(number)], self.set.changes()
        one = self.set.get(ids[0]) if ids else None
        place = self.set.place(one.id) if one is not None else None
        self.song.show_for(place, one, changes[place - 1] if place else None, changes[place] if place is not None and place < len(changes) else None,
                           len(ids), texts.PANEL_NONE)
        self.line.mark(ids)

    def _selected(self):
        self._show_song()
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
        self.table.setEnabled(free or self._expecting)      # (it can be scrolled while songs come)
        self.undo_button.setEnabled(free and bool(self.set.last_change))
        self.order_button.setEnabled(free and len(self.set) > 1)
        self.new_button.setEnabled(free)
        self.clear_button.setEnabled(free and bool(self.set.everything()))
        self.pin_button.setEnabled(free and bool(placed))
        self.swap_button.setEnabled(free and len(placed) == 1 and len(self.set) > 1)
        self.out_button.setEnabled(free and bool(ids))
        self.play_button.setEnabled(free and bool(len(self.set)) and not self.player.active)      # (its own keys are in sight then)
        self.save_button.setEnabled(free and bool(len(self.set)))
        self.saved_button.setEnabled(free)
        self.add_button.setEnabled(free)
        self.shape_box.setEnabled(free)
        self.listen_button.setEnabled(self.clip.playing or free and len(placed) == 1 and placed[0] is not self.set.songs[-1])
        unpin = bool(placed) and all(one.pinned for one in placed)
        set_words(self.pin_button, texts.SET_UNPIN if unpin else texts.SET_PIN)
        self.buttons.fit()

    def _and_aside(self, words: str) -> str:
        """With how many songs could not be placed, if there are any."""
        return words + texts.SET_MADE_ASIDE.format(count=len(self.set.aside)) if self.set.aside else words

    def _say(self, words: str, error: bool = False, quiet: bool = False):
        """``quiet``: a number that counts up; a screen reader does not read it out each time."""
        set_role(self.status, 'error' if error else 'dim')
        self.status.setText(words)
        self.status.setVisible(bool(words))
        if words and not quiet and self.isVisible():
            widgets.tell_reader(self.status, words, urgent=error)

    def say(self, words: str):
        """From the page: songs for this set are being read."""
        self._say(words)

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
            line(texts.LISTEN_MENU, lambda: self.listen(place), LISTEN_KEYS, place is not None and place + 1 < len(self.set))
            if place is not None and place + 1 < len(self.set):
                line(texts.MIX_NAME + '…', lambda: self.transition.show(place))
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
        self.buttons.add_lines(menu)
        if not menu.isEmpty():
            menu.exec(self.table.viewport().mapToGlobal(point))

    def changeEvent(self, event):           # noqa: N802 (Qt's name)
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange and self.panel.isVisibleTo(self):
            self._selected()


def _with_energy(songs, shape: str, job) -> list[setlist.SetSong]:
    """The songs with their energy, where the set's shape needs it now (else it is found later, ``_find_energy``)."""
    wanted = [one.path for one in songs if one.energy is None and not one.missing and one.can_be_placed]
    if shape not in setorder.GROUPS['energy'] or not wanted:
        return list(songs)
    energy = memory.fill_energy(wanted, cancel=job.token, on_song=lambda count: job.report(count / len(wanted) * 100))
    return [replace(one, found=replace(one.found, energy=energy[one.path])) if one.path in energy and one.energy is None else one for one in songs]


def _by_hand(songs) -> list[tuple]:
    """All that somebody can have changed about these songs."""
    return [(one.id, one.pinned, one.times, one.decided, one.into) for one in songs]


def _best_order(songs, shape: str, whole: bool, job) -> list[int]:
    """The best order for these songs, by how they really go into each other: those not heard yet are listened to first."""
    from .live import chain                 # (numpy: not while the app starts)
    chain.planner().learn(songs, cancel=job.token, on_song=lambda share: job.report(share * 90))
    return setlist.propose(songs, shape, _mixes(songs, whole, job.token))


def _mixes(songs, whole: bool, cancel) -> dict:
    """How well the songs go into each other, as far as they were listened to."""
    from .live import chain
    results = [one.result for one in songs]

    def likely(number: int) -> list[int]:
        return sorted((other for other in range(len(songs)) if other != number), key=lambda other: (setorder.cost(results[number], results[other]), other))
    return chain.planner().points(songs, likely, whole, cancel=cancel)


def _look(songs, cancel) -> list[setlist.SetSong]:
    """The songs with their titles, artists and lengths from their tags, and whether their files are there."""
    looked = []
    for one, (path, artist, title, seconds) in zip(songs, tagging.playlist_lines([one.path for one in songs], cancel)):
        looked.append(replace(one, title=title, artist=artist, seconds=seconds, missing=not path.exists()))
    return looked
