"""BPM & Key tab: a list of songs with their tempo, key and Camelot code."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QKeySequence
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QHBoxLayout, QHeaderView, QInputDialog, QMenu,
                               QStackedLayout, QVBoxLayout, QWidget)

from core import media, motion, playlist, safety, theme
from core import texts as core_texts
from core.bus import busy_note, intake_note, play_note
from core.buttonlayout import ButtonLayout, Groups
from core.details import add_details_action, add_details_key, show_details, tree_item_text
from core.errors import Cancelled, MultitoolError
from core.folders import group_by_folder
from core.columns import Columns
from core.flow import FlowRow
from core.foldertree import SORT_ROLE, FolderTree, GroupItem
from core.intake import not_added, show_skipped
from core.rowshift import shifts
from core.sendto import add_send_menu, send_files
from core.toolkit import Context
from core.widgets import (ElideMiddleDelegate, EmptyState, TagDelegate, add_shortcut, button, drop_menu, fade_new_rows,
                          footer, label, open_folder, page, show_file)

from . import logic, memory, setlist, tagging, texts
from .mixbar import MixBar
from .setview import SetView, tour_buttons
from .tag_window import TagSaver

MIX_KEYS = 'Ctrl+Shift+M'
LONGEST_NAME = 32           # letters of a set's name over the page
SETS = 'dj_sets'            # the smaller page (``tool.py``)
PAGE_MARGIN = 28            # px left and right of the page
COLUMN_KEYS = ['File', 'BPM', 'Key', 'Camelot', 'Notes']     # remembered under these, whatever the language
FILE, BPM, KEY, CAMELOT, NOTES = range(len(COLUMN_KEYS))


class _Cell:
    """One cell of a song row. The list sorts by a cell's SORT_ROLE value (numbers as numbers, keys in
    Camelot order); the row's own calls all take the column, so this remembers it."""

    def __init__(self, song, column: int):
        self.song, self.column = song, column

    def setText(self, text):
        self.song.setText(self.column, text)

    def setToolTip(self, text):
        self.song.setToolTip(self.column, text)

    def setForeground(self, colour):
        self.song.setForeground(self.column, colour)

    def setData(self, role, value):
        self.song.setData(self.column, role, value)


class CamelotDelegate(TagDelegate):
    """A Camelot code as a square chip (style tile): semi-bold, on the panel shade with a 1 px outline. A code the
    analysis is unsure of keeps its dim words (the row's colour)."""

    def paint(self, painter, option, index):
        from PySide6.QtGui import QFont, QFontMetrics
        from PySide6.QtWidgets import QStyleOptionViewItem
        opt = QStyleOptionViewItem(option)
        font = QFont(option.font)
        font.setWeight(QFont.Weight.DemiBold)
        font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 104)
        opt.font = font
        opt.fontMetrics = QFontMetrics(font)
        painter.save()
        painter.setFont(font)
        super().paint(painter, opt, index)
        painter.restore()


class _Relay(QObject):
    result = Signal(int, object)        # entry id, Result or MultitoolError (from the analysis thread)
    started = Signal(int)               # entry id: it is being listened to
    known = Signal(object)              # {entry id: Result}: songs analyzed before
    stamps = Signal(object)             # {entry id: its file's stamp from before it was read}


class _Entry:
    def __init__(self, entry_id: int, path: Path):
        self.id = entry_id
        self.path = path                # moves to the copy in Tagged once the tags are saved there
        self.source = path              # the file that was added
        self.stamp: memory.Stamp | None = None      # the file as it was when it was analyzed
        self.result: logic.Result | None = None
        self.error = ''
        self.in_tags: tagging.InTags | None = None      # the BPM and key its own tags hold
        self.saved = ''                 # said in Notes once its tags are saved, or …
        self.not_saved = ''             # … why they are not


class AnalyzerTab(QWidget):
    under_shown = Signal(str)           # which one shows now: '' (the songs) or SETS, for the sidebar (app/underpages.py)

    def __init__(self, ctx: Context, parent=None, store=None):
        """``store``: where the DJ set is remembered (``SetView``)."""
        super().__init__(parent)      # the window builds it inside its page stack (v.8.6.1)
        page(self)
        self.ctx = ctx
        self.entries: dict[int, _Entry] = {}
        self._next_id = 0
        self.job = None
        self._busy = False
        self._queued: set[int] = set()      # songs waiting for, or in, the running analysis
        self._failure = ''
        self.last_saved: Path | None = None     # the newest file saved from here, for Open folder
        self.relay = _Relay()
        self.relay.result.connect(self._show_result)
        self.relay.known.connect(self._show_known)
        self.relay.started.connect(self._show_started)
        self.relay.stamps.connect(self._keep_stamps)
        self.tag_saver = TagSaver(self)
        self._late: set[int] = set()        # songs with news that is not in the list yet
        self._refresh = QTimer(self)        # results are shown a few times a second, not one by one: each time the
        self._refresh.setSingleShot(True)   # whole list is sorted again (CONV-10)
        self._refresh.setInterval(250)
        self._refresh.timeout.connect(self._show_late)

        self.pages = QStackedLayout(self)   # the list of songs, or the DJ set made of them (setview.py, v.8.26.0)
        self.list_page = QWidget()
        self.pages.addWidget(self.list_page)
        across = QHBoxLayout(self.list_page)        # the page, and beside it the column of the "Side column" button layout
        across.setContentsMargins(0, 0, 0, 0)
        across.setSpacing(0)
        page_box = QVBoxLayout()            # the page, then the bottom strip behind a line (style tile, v.8.5.0)
        page_box.setContentsMargins(0, 0, 0, 0)
        page_box.setSpacing(0)
        across.addLayout(page_box, 1)
        layout = QVBoxLayout()
        layout.setContentsMargins(PAGE_MARGIN, 8, PAGE_MARGIN, 16)
        layout.setSpacing(12)
        page_box.addLayout(layout, 1)
        # The buttons; ``ButtonLayout`` (below) puts them in ``top`` and ``actions``, or where Settings says (v.8.16.0)
        top = FlowRow(spacing=6)            # wraps on a narrow window (wider Windows text, UX-11)
        self.add_files_button = button(texts.ADD_FILES, self.add_files, icon='add_file')
        add_shortcut(self, 'Ctrl+O', self.add_files, shown_on=self.add_files_button)
        self.add_folder_button = button(texts.ADD_FOLDER, self.add_folder, icon='add_folder')
        self.remove_button = button(texts.REMOVE, self.remove_selected, 'ghost', texts.REMOVE_TIP, icon='remove')
        self.clear_button = button(texts.CLEAR, self.clear_list, 'ghost', texts.CLEAR_TIP, icon='clear')
        range_pair = QWidget()              # the label and its menu stay together; a page setting: on the right
        range_row = QHBoxLayout(range_pair)
        range_row.setContentsMargins(0, 0, 0, 0)
        range_row.setSpacing(8)
        range_name = label(texts.RANGE_LABEL, 'dim')
        range_row.addWidget(range_name)
        self.range_box = QComboBox()
        self.range_box.setAccessibleName(texts.RANGE_LABEL)
        for name in logic.RANGES:
            self.range_box.addItem(texts.RANGE_NAMES.get(name, name), name)     # the saved name is the item's key
        self.range_box.setCurrentIndex(max(0, self.range_box.findData(logic.options()['bpm_range'])))
        self.range_box.setToolTip(texts.RANGE_TIP)
        self.range_box.currentIndexChanged.connect(self._range_changed)
        range_name.setBuddy(self.range_box)
        range_row.addWidget(self.range_box, 1)
        layout.addLayout(top)

        self.table = FolderTree(list(texts.COLUMNS), texts.LIST_NAME)
        self.table.setSortingEnabled(True)
        self.columns = Columns(self.table, list(texts.COLUMNS), widths={BPM: 70, KEY: 100, CAMELOT: 84, NOTES: 190},
                               identity=(FILE,), weights={FILE: 1.5, NOTES: 1}, right=(BPM,), sorts=True,
                               key=('analyzer', 'hidden_columns'), keys=COLUMN_KEYS)        # (added order until a click)
        self.table.setItemDelegateForColumn(FILE, ElideMiddleDelegate(self.table))   # long names: …middle…
        self.table.setItemDelegateForColumn(CAMELOT, CamelotDelegate(self.table))    # codes as small square chips
        fade_new_rows(self.table)                                                 # added songs fade in
        self.table.headerItem().setToolTip(CAMELOT, texts.CAMELOT_TIP)
        self.table.itemDoubleClicked.connect(self._reveal)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        add_details_key(self.table, self.show_row_details)
        add_shortcut(self.table, 'Delete', self.remove_selected, what=texts.REMOVE_TIP).setContext(
            Qt.ShortcutContext.WidgetWithChildrenShortcut)      # only while the list has the keyboard
        EmptyState(self.table, texts.EMPTY_HINT, 'analyzer')
        self.mix_bar = MixBar(self.table, self.shown_result, self._set_enabled)
        add_shortcut(self.table, MIX_KEYS, self.toggle_mix, shown_on=self.mix_bar.all_button)
        layout.addWidget(self.mix_bar)
        layout.addWidget(self.table, 1)

        # The bottom strip: what to do with the results on the left, the main key on the right, the status under.
        strip, foot = footer(PAGE_MARGIN)
        actions = FlowRow(spacing=6)        # wraps on a narrow window
        # What Copy and CSV leave out, shown before they are used (UX-16); hidden when every song has a result.
        self.scope = label('', 'dim', wrap=True)
        self.scope.setVisible(False)
        layout.addWidget(self.scope)
        self.status = label('', 'dim')
        self.status.setWordWrap(True)
        self.play_button = button(texts.PLAY, lambda: self.play_selected(True), None, texts.PLAY_TIP, icon='play')
        self.open_button = button(texts.OPEN_FOLDER, self.open_reports_folder, None, texts.OPEN_FOLDER_TIP,
                                  icon='folder_open')
        self.copy_button = button(texts.COPY, self.copy_results, None, texts.COPY_TIP, icon='copy')
        self.save_button = button(texts.SAVE, self.save_csv, None, texts.SAVE_TIP, icon='csv')
        self.playlist_button = button(texts.SAVE_PLAYLIST, self.ask_playlist_name, None, texts.SAVE_PLAYLIST_TIP,
                                      icon='list_view')
        self.set_button = button(texts.MAKE_SET, self.open_set, None, texts.MAKE_SET_TIP, icon='list_music')
        self.tags_button = button(texts.SAVE_TAGS, self.save_tags, None, texts.SAVE_TAGS_TIP, icon='save')
        self.cancel_button = button(texts.CANCEL, self.cancel, 'danger', icon='close')
        self.cancel_button.setVisible(False)
        self.start_button = button(texts.ANALYZE, self.start, 'primary', texts.ANALYZE_TIP, icon='analyzer')
        self.table.itemSelectionChanged.connect(self._set_enabled)
        foot.addLayout(actions)
        foot.addWidget(self.status)
        page_box.addWidget(strip)
        self.set_view = SetView(ctx, self._for_a_set, store=store)
        self.set_view.pick_wanted.connect(self._choose_more)
        self.set_view.files_wanted.connect(self._files_for_set)
        self._for_set: list | None = None   # files and folders that go into the set as soon as they are analyzed
        self.set_view.changed.connect(self._set_enabled)
        self._set_name = self.set_view.set.name
        self.set_view.changed.connect(self._name_changed)
        self.pages.currentChanged.connect(lambda _index: self.under_shown.emit(self.shown_under()))
        self.pages.addWidget(self.set_view)
        self.buttons = ButtonLayout(self.list_page, ctx.settings, 'analyzer', Groups(
            add=[self.add_files_button, self.add_folder_button], edit=[self.remove_button, self.clear_button],
            results=[self.play_button, self.set_button, self.open_button, self.copy_button, self.save_button, self.playlist_button,
                     self.tags_button], plain=[self.play_button, self.open_button],
            short={self.copy_button: texts.COPY_SHORT, self.save_button: texts.SAVE_SHORT,
                   self.playlist_button: texts.SAVE_PLAYLIST_SHORT, self.tags_button: texts.SAVE_TAGS_SHORT},
            narrow_foot=[[self.copy_button, self.save_button, self.playlist_button, self.tags_button], [self.play_button, self.open_button]],
            help=tour_buttons(ctx), own=[range_pair], choices={range_pair: self.range_box}, finish=[self.cancel_button, self.start_button],
            needed=[self.cancel_button], longest=texts.ANALYZE_SELECTED.format(count=999)),
            across=across, top=top, foot=actions, foot_box=foot, status=self.status, margins=2 * PAGE_MARGIN)
        self._set_enabled()

    # ----- state -----
    def busy(self) -> bool:
        return self._busy

    def _set_busy(self, busy):
        self._busy = busy
        self._set_enabled()

    def _set_enabled(self):
        entries = list(self.entries.values())
        filtered = self.mix_bar.entry is not None
        ready = sum(1 for e in entries if e.result)
        failed = sum(1 for e in entries if not e.result and e.error)
        unfinished = len(entries) - ready - failed
        shown = sum(1 for e in entries if e.result and not self.mix_bar.hides(e))
        for widget in (self.add_files_button, self.add_folder_button, self.remove_button, self.clear_button):
            widget.setEnabled(not self._busy)
        # The button says what it will analyze (UX-16): the selection, or what has no result yet.
        selected = len(self._selected_ids())
        if selected:
            self.start_button.setText(texts.ANALYZE_SELECTED.format(count=selected))
        else:
            remaining = failed + unfinished
            self.start_button.setText(texts.ANALYZE_COUNT.format(count=remaining) if remaining else texts.ANALYZE)
        self.start_button.setEnabled(not self._busy and bool(selected or failed + unfinished))
        say = self.buttons.say
        number = texts.COUNT_SUFFIX.format(count=shown) if shown else ''
        say(self.copy_button, texts.COPY_COUNT.format(count=shown) if shown else texts.COPY, texts.COPY_SHORT + number)
        say(self.save_button, texts.SAVE_COUNT.format(count=shown) if shown else texts.SAVE, texts.SAVE_SHORT + number)
        self.copy_button.setEnabled(bool(shown))
        self.save_button.setEnabled(bool(shown) and not self._busy)
        self.playlist_button.setEnabled(bool(entries) and not self._busy)      # with "Show songs that mix" at least one
        to_tag = len(self._to_tag())
        say(self.tags_button, texts.SAVE_TAGS_COUNT.format(count=to_tag) if to_tag else texts.SAVE_TAGS,
            texts.SAVE_TAGS_SHORT + (texts.COUNT_SUFFIX.format(count=to_tag) if to_tag else ''))
        self.tags_button.setEnabled(bool(to_tag) and not self._busy)
        in_set = sum(entry.result is not None for entry in self._chosen_for_set())
        say(self.set_button, texts.MAKE_SET_COUNT.format(count=in_set) if in_set else texts.MAKE_SET,
            tip=texts.MAKE_SET_TIP if ready else texts.SET_NEEDS)
        self.set_button.setEnabled(not self._busy and bool(ready))
        note = (texts.SCOPE_SHOWN.format(count=shown) if filtered else
                logic.scope_note(ready, failed, unfinished) if ready else '')
        self.scope.setText(note)
        self.scope.setVisible(bool(note))
        self.cancel_button.setVisible(self._busy)
        self.buttons.fit()

    # ----- rows -----
    def _selected_ids(self) -> list[int]:
        """The selected songs (a selected folder counts as all its songs that are shown), in the order shown."""
        return [entry.id for entry in self.table.selected_payloads() if not self.mix_bar.hides(entry)]

    def shown_result(self, entry) -> logic.Result | None:
        """A song's result in the BPM range chosen on the page."""
        return logic.in_range(entry.result, self.range_box.currentData()) if entry.result else None

    def _fill_row(self, song, entry_id: int):
        """Show an entry's result in the current BPM range (sorting paused by the caller)."""
        entry = self.entries[entry_id]
        result = self.shown_result(entry)
        cells = [_Cell(song, c) for c in range(len(COLUMN_KEYS))]
        for cell in cells[BPM:]:
            cell.setForeground(QColor(theme.LIST_TEXT))
            cell.setToolTip('')
        if result is None:
            from_tags = self._fill_from_tags(cells, entry)
            state = entry.error or (texts.STATUS_WAITING if entry_id in self._queued else texts.STATUS_NOT_DONE)
            note = f'{state} · {texts.FROM_TAGS}' if from_tags else state
            cells[NOTES].setText(note)
            cells[NOTES].setToolTip(entry.error or (note if from_tags else ''))
            cells[NOTES].setForeground(QColor(theme.ERROR if entry.error else theme.LIST_DIM))
            return
        cells[BPM].setText(result.bpm_text() or '—')
        cells[BPM].setData(SORT_ROLE, (0, result.bpm) if result.bpm is not None else (1, 0.0))
        cells[KEY].setText(logic.shown_key(result.key) or '—')
        cells[CAMELOT].setText(result.camelot or '—')
        for column in (KEY, CAMELOT):
            cells[column].setData(SORT_ROLE, logic.camelot_order(result.camelot))
        if not result.bpm_sure:                    # an unsure tempo, and the note saying so, in the warning colour
            cells[BPM].setForeground(QColor(theme.WARNING))
        if not result.key_sure:
            for column in (KEY, CAMELOT):
                cells[column].setForeground(QColor(theme.LIST_DIM))
        notes = [*filter(None, (entry.not_saved, entry.saved)), *result.notes()]
        cells[NOTES].setText(' · '.join(notes))
        cells[NOTES].setToolTip('\n'.join(notes))
        cells[NOTES].setForeground(QColor(theme.ERROR if entry.not_saved else theme.LIST_DIM if result.bpm_sure
                                          else theme.WARNING))

    @staticmethod
    def _name_row(song, path: Path):
        song.setText(FILE, path.name)
        song.setToolTip(FILE, str(path))
        song.setData(FILE, SORT_ROLE, path.name.casefold())

    @staticmethod
    def _fill_from_tags(cells, entry) -> bool:
        """A song without a result: the BPM and key its own tags hold, dim. True when there are any."""
        found = entry.in_tags or tagging.InTags()
        name, code = tagging.parse_key(found.key)
        bpm = found.tempo
        cells[BPM].setText(logic.bpm_text(bpm) if bpm else '')
        cells[BPM].setData(SORT_ROLE, (0, bpm) if bpm else (1, 0.0))
        cells[KEY].setText(logic.shown_key(name) or found.key)
        cells[CAMELOT].setText(code)
        for column in (KEY, CAMELOT):
            cells[column].setData(SORT_ROLE, logic.camelot_order(code))
        if found:
            for cell in cells[BPM:NOTES]:
                cell.setForeground(QColor(theme.LIST_DIM))
                cell.setToolTip(texts.FROM_TAGS_TIP)
        return bool(found)

    def _refresh_rows(self, ids=None):
        self.table.setSortingEnabled(False)
        for entry_id in self.entries if ids is None else ids:
            entry = self.entries.get(entry_id)
            if entry is not None:
                self._fill_row(self.table.song_for(entry), entry_id)
        self.table.setSortingEnabled(True)

    def _range_changed(self, *_):
        logic.save_options(bpm_range=self.range_box.currentData())
        self._refresh_rows()
        self.mix_bar.refresh()

    # ----- adding files -----
    def accept_files(self, paths) -> str | None:
        """Songs sent or dropped here. Returns None when they are being added, or why not (busy)."""
        return self.load(paths)

    def add_files(self):
        if self._busy:                              # Ctrl+O while busy: say so instead of opening the picker
            self.status.setText(busy_note(texts.TOOL_NAME, 'songs'))
            return
        files = self._choose_files()
        if files:
            self.load(files)

    def add_folder(self):
        if self._busy:
            self.status.setText(busy_note(texts.TOOL_NAME, 'songs'))
            return
        folder = self._choose_folder()
        if folder:
            self.load(folder)

    def _choose_files(self) -> list[str]:
        extensions = ' '.join('*' + e for e in sorted(logic.MEDIA_EXTENSIONS))
        return QFileDialog.getOpenFileNames(self, texts.ADD_FILES_TITLE, '', texts.AUDIO_FILTER.format(extensions=extensions))[0]

    def _choose_folder(self) -> list[str]:
        folder = QFileDialog.getExistingDirectory(self, texts.ADD_FOLDER_TITLE)
        return [folder] if folder else []

    def load(self, paths) -> str | None:
        """Add files and folders to the list, then analyze the new songs. Returns None, or why not (busy)."""
        if self._busy:
            note = busy_note(texts.TOOL_NAME, 'songs')
            self.status.setText(note)
            return note

        known = media.Places((place, True) for e in self.entries.values() for place in (e.path, e.source))

        def work(job):
            folder_of, in_tags = {}, {}
            files, skipped = logic.collect(paths, folder_of=folder_of)
            fresh = [path for path in files if path not in known]
            for number, path in enumerate(fresh):
                job.token.check()
                if number % 10 == 0:
                    job.report(number / len(fresh) * 100, texts.READING_OF.format(number=number + 1, total=len(fresh)))
                try:
                    in_tags[path] = tagging.read(path)
                except (MultitoolError, OSError) as error:      # the analysis says it if the song itself is damaged
                    job.log(f'{path.name}: {error}')
            return fresh, skipped, folder_of, in_tags, len(files) - len(fresh)

        if self._for_set is None:
            self._show_page(self.list_page)     # (songs dropped on the DJ set: they are analyzed in the list first)
        self.job = self.ctx.jobs.submit(texts.JOB_FIND.format(count=len(paths)), 'BPM & Key',
                                        work, on_done=self._loaded)
        self._set_busy(True)
        self.status.setText(core_texts.INTAKE_READING)
        return None

    def _loaded(self, found):
        self._set_busy(False)
        if found is None:
            self.status.setText(not_added(self.job))
            self._give_to_set()
            return
        fresh, skipped, folder_of, in_tags, already = found
        self.mix_bar.show_all()                 # so the added songs are seen
        new_ids = []
        self.table.setSortingEnabled(False)
        for folder, found_here in group_by_folder(folder_of, fresh):
            group = self.table.group_for(folder) if folder else None
            for path in found_here:
                entry_id = self._next_id
                self._next_id += 1
                entry = self.entries[entry_id] = _Entry(entry_id, path)
                entry.in_tags = in_tags.get(path)
                song = self.table.add_song([''] * len(COLUMN_KEYS), entry, group)
                self._name_row(song, path)
                song.setTextAlignment(BPM, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self._fill_row(song, entry_id)
                new_ids.append(entry_id)
        self.table.setSortingEnabled(True)
        self._set_enabled()
        if new_ids:
            self.analyze(new_ids)
        else:                   # nothing new: already in the list, nothing usable, or nothing found
            self.status.setText(intake_note(0, already, len(skipped), what='song'))
            self._give_to_set()
        show_skipped(self, skipped)             # last, and without waiting: the analysis is running already (CROSS-3)

    # ----- analyzing -----
    def start(self):
        selected = self._selected_ids()
        ids = selected or [i for i, e in self.entries.items() if e.result is None]
        if not ids:
            self.status.setText(texts.ALL_HAVE_RESULT)
            return
        if selected:
            self.analyze(ids, again=True)       # chosen on purpose: really analyzed, also when the result is known
        else:
            self.analyze(ids)

    def analyze(self, ids: list[int], again: bool = False):
        """Find the results of these songs: remembered from before (PRODUCT-10; not with ``again``) or analyzed now."""
        if self._busy or not ids:
            return
        paths = [self.entries[i].path for i in ids]
        relay = self.relay
        for entry_id in ids:
            entry = self.entries[entry_id]
            entry.result, entry.stamp = None, None
            entry.error = entry.saved = entry.not_saved = ''
        self._queued = set(ids)
        self._failure = ''
        self._refresh_rows(self._queued)

        def work(job):
            done = []
            relay.stamps.emit({entry_id: memory.stamp(path) for entry_id, path in zip(ids, paths)})

            def known(results):
                relay.known.emit({ids[index]: result for index, result in results.items()})
                done.extend(results)

            def finished(index, outcome):
                relay.result.emit(ids[index], outcome)
                done.append(index)
                job.report(len(done) / len(paths) * 100,
                           texts.JOB_PROGRESS.format(done=len(done), total=len(paths), name=paths[index].name))

            return memory.analyze_many(paths, again=again, cancel=job.token, on_known=known, on_result=finished,
                                       on_start=lambda index: relay.started.emit(ids[index]),
                                       on_problem=lambda error: job.log(texts.NOT_REMEMBERED.format(reason=error)))

        self.job = self.ctx.jobs.submit(texts.JOB_ANALYZE.format(count=len(paths)), 'BPM & Key', work,
                                        on_done=lambda counts: self._analyzed(counts, len(paths)),
                                        on_failed=self._failed)
        self._set_busy(True)
        self.status.setText(texts.ANALYZING.format(count=len(paths)))

    def _keep_stamps(self, stamps: dict):
        for entry_id, stamp in stamps.items():
            if entry_id in self.entries:
                self.entries[entry_id].stamp = stamp

    def _show_known(self, results: dict):
        """Every remembered result at once (one by one, thousands of them would keep the window busy)."""
        for entry_id, result in results.items():
            if entry_id in self.entries:
                self.entries[entry_id].result = result
        self._queued -= results.keys()
        if self._for_set is not None:
            self.set_view.comes([self._set_song(self.entries[entry_id]) for entry_id in results if entry_id in self.entries])
        self._refresh_rows(results)
        self._tell_set(results)
        self._set_enabled()

    def _show_started(self, entry_id):
        if self._for_set is not None and entry_id in self.entries:
            self.set_view.comes([self._set_song(self.entries[entry_id])])

    def _show_result(self, entry_id, outcome):
        entry = self.entries.get(entry_id)
        if entry is None:
            return
        if isinstance(outcome, logic.Result):
            entry.result = outcome
        elif not isinstance(outcome, Cancelled):
            entry.error = str(outcome)
        if self._for_set is not None:
            self.set_view.comes([self._set_song(entry)])
        self._queued.discard(entry_id)
        self._late.add(entry_id)
        if not self._busy:
            self._show_late()
        elif not self._refresh.isActive():
            self._refresh.start()

    def _show_late(self):
        self._refresh.stop()
        late, self._late = self._late, set()
        if late:
            self._refresh_rows(late)
            self._tell_set(late)
            self._set_enabled()

    def _analyzed(self, counts, total):
        self._set_busy(False)
        self._show_late()
        queued, self._queued = self._queued, set()
        self._refresh_rows(queued)
        self.mix_bar.refresh()
        self._give_to_set()
        if counts is None:
            self.status.setText(self._failure or texts.STOPPED)
            return
        count, known = counts
        failed = total - count - known
        if known == total:
            self.status.setText(texts.ALL_KNOWN.format(count=known) + self._invitation())
            return
        self.status.setText(texts.ANALYZED.format(count=count)
                           + (texts.ANALYZED_KNOWN.format(count=known) if known else '')
                           + (texts.ANALYZED_FAILED.format(count=failed) if failed else '') + self._invitation())

    def _invitation(self) -> str:
        """Until somebody made a first DJ set: the next step after an analysis."""
        ready = sum(logic.can_mix(entry.result) for entry in self.entries.values() if entry.result is not None)
        return texts.SET_INVITE if ready > 1 and not logic.options()['set_made'] else ''

    def _failed(self, message):
        self._failure = message
        self.status.setText(message)

    # ----- a job of the page's own parts (tag_window.py) -----
    @property
    def failure(self) -> str:
        """Why the last job failed ('' when it did not)."""
        return self._failure

    def run_job(self, title: str, work, on_done):
        """Run ``work(job)`` in the background with the page busy; ``on_done`` gets its result (None: cancelled or
        failed) and calls ``job_ended`` first."""
        self._failure = ''
        self.job = self.ctx.jobs.submit(title, 'BPM & Key', work, on_done=on_done, on_failed=self._failed)
        self._set_busy(True)

    def job_ended(self):
        self._set_busy(False)

    def cancel(self):
        if self.job is not None:
            self.job.cancel()

    # ----- list actions -----
    @shifts
    def remove_selected(self):
        if self._busy:                          # the Delete key: the button is dimmed too
            return
        gone = [self.entries[i] for i in self._selected_ids()]
        if self.mix_bar.entry in gone:
            self.mix_bar.show_all()
        self.table.remove_payloads(gone)
        for entry in gone:
            del self.entries[entry.id]
        self.mix_bar.refresh()
        self._set_enabled()

    @shifts
    def clear_list(self):
        self.mix_bar.show_all()
        self.table.clear_all()
        self.entries.clear()
        self._set_enabled()

    def _context_menu(self, point):
        hit = self.table.itemAt(point)
        menu = QMenu(self)
        if hit is not None:
            play = QAction(texts.PLAY_MENU, menu)
            play.triggered.connect(lambda: self.play_selected(True))
            menu.addAction(play)
            queue = QAction(texts.ADD_TO_QUEUE, menu)
            queue.triggered.connect(lambda: self.play_selected(False))
            menu.addAction(queue)
            add_send_menu(menu, self.ctx.bus, 'analyzer', self.send_selected)
            if self._has_set() and not self._busy:
                menu.addSeparator()
                menu.addAction(texts.SET_MENU_ADD, self.add_to_set)
                menu.addAction(texts.SET_MENU_NEW, self.make_set)
        if hit is not None and not isinstance(hit, GroupItem):
            menu.addSeparator()
            menu.addAction(self._mix_action(hit.payload, menu))
            if hit.payload.result is not None and not self._busy:
                self._add_corrections(menu, hit.payload)
            menu.addSeparator()
            add_details_action(menu, lambda: self.show_row_details(hit))
        self.buttons.add_lines(menu, without=(self.play_button,) if hit is not None else ())      # "Minimal"
        if not menu.isEmpty():
            menu.exec(self.table.viewport().mapToGlobal(point))

    # ----- putting a result right (v.8.42.0); it is remembered (memory.py) -----
    def _add_corrections(self, menu: QMenu, entry):
        result = self.shown_result(entry)
        if result.bpm:
            speeds = menu.addMenu(texts.RIGHT_BPM)
            for bpm in logic.speeds(result.bpm):
                self._choice(speeds, f'{logic.bpm_text(bpm)} BPM', bpm == result.bpm, lambda _=False, bpm=bpm: self.put_right(entry, bpm=bpm))
        if result.key:
            keys = menu.addMenu(texts.RIGHT_KEY)
            for key in dict.fromkeys(filter(None, (result.key, result.key_alternative, logic.relative_key(result.key)))):
                self._choice(keys, f'{logic.camelot_of(key)}  {logic.shown_key(key)}', key == result.key, lambda _=False, key=key: self.put_right(entry, key=key))
        if result.bpm_chosen or result.key_chosen:
            menu.addAction(texts.LET_APP_DECIDE, lambda: self.let_app_decide(entry))

    @staticmethod
    def _choice(menu: QMenu, words: str, on: bool, do):
        action = menu.addAction(words.replace('&', '&&'), do)
        action.setCheckable(True)
        action.setChecked(on)

    def put_right(self, entry, *, bpm: float | None = None, key: str = ''):
        """The person says how it is: shown, used and saved like that from now on."""
        try:
            memory.choose(entry.path, bpm=bpm, key=key)
        except OSError as error:
            self.status.setText(texts.NOT_REMEMBERED.format(reason=error))
        entry.result = logic.with_choice(entry.result, bpm, key)
        self._refresh_rows([entry.id])
        self._tell_set([entry.id])
        self.mix_bar.refresh()
        self._set_enabled()

    def _tell_set(self, ids):
        """Songs that are in the DJ set too have another result now: the set shows and saves that one."""
        results = {self.entries[i].path: self.shown_result(self.entries[i]) for i in ids if i in self.entries and self.entries[i].result is not None}
        self.set_view.new_results(results)

    def let_app_decide(self, entry):
        try:
            memory.forget_choice(entry.path)
        except OSError as error:
            self.status.setText(texts.NOT_REMEMBERED.format(reason=error))
            return
        self.analyze([entry.id], again=True)

    def _mix_action(self, entry, menu) -> QAction:
        action = QAction(texts.MIX_MENU, menu)
        action.setShortcut(QKeySequence(MIX_KEYS))
        action.setEnabled(entry.result is not None and logic.can_mix(entry.result))
        action.triggered.connect(lambda: self.mix_bar.show_for(entry))
        return action

    def toggle_mix(self):
        """From the keyboard: only the songs that mix with the current one, or every song again."""
        song = self.table.currentItem()
        entry = None if song is None or isinstance(song, GroupItem) else song.payload
        if self.mix_bar.entry is not None and entry in (None, self.mix_bar.entry):
            self.mix_bar.show_all()
        elif entry is None or entry.result is None or not logic.can_mix(entry.result):
            self.status.setText(texts.MIX_NEEDS)
        else:
            self.mix_bar.show_for(entry)

    def show_row_details(self, song=None):
        """The Details window of a song's row (the current row when none is given): its result, every note in full
        and, for a song that could not be analyzed, the whole reason, without hovering."""
        song = self.table.currentItem() if song is None else song
        if song is None or isinstance(song, GroupItem):
            return None
        entry = song.payload
        state = texts.DETAILS_FAILED if entry.error else texts.DETAILS_DONE if entry.result else song.text(NOTES)
        summary = texts.DETAILS_SUMMARY.format(name=entry.path.name, state=state)
        details = tree_item_text(song, texts.COLUMNS)           # File: its full path
        if entry.in_tags:
            values = ', '.join(filter(None, (entry.in_tags.bpm and f'{entry.in_tags.bpm} BPM', entry.in_tags.key)))
            details += '\n' + texts.DETAILS_IN_TAGS.format(values=values)
        return show_details(self, texts.DETAILS_TITLE, summary, details)

    def play_selected(self, now: bool = True):
        """Play (or only queue) the selected songs in the Player."""
        ids = self._selected_ids()
        if not ids:
            self.status.setText(texts.SELECT_FIRST)
            return
        paths = [self.entries[i].path for i in ids]
        self.status.setText(play_note(paths, self.ctx.bus.play_files(paths, now=now), now=now))

    def send_selected(self, target: str):
        """Hand the selected songs to another tool (after Save to tags: the saved copies)."""
        self.status.setText(send_files(self.ctx.bus, target, [self.entries[i].path for i in self._selected_ids()]))

    def _reveal(self, song, _column=0):
        if not isinstance(song, GroupItem):         # a folder row opens and closes
            show_file(song.payload.path, self)

    def open_reports_folder(self):
        """Where the last songs or CSV really went (also after the output folder changed, UX-17), else the current Reports."""
        last = self.last_saved
        open_folder(last.parent if last is not None and last.is_file() else self.ctx.guard().folder(safety.REPORTS), self)

    def shown_results(self) -> list[logic.Result]:
        """Results in the table's current order and BPM range (only of the songs shown, with the mix bar)."""
        return [self.shown_result(entry) for entry in self.table.payloads()
                if entry.result is not None and not self.mix_bar.hides(entry)]

    # ----- Save to tags (tag_window.py) -----
    def _to_tag(self) -> list:
        """The songs Save to tags is about: the selected ones, else every one shown; only those with a result."""
        entries = [self.entries[i] for i in self._selected_ids()] or [
            entry for entry in self.table.payloads() if not self.mix_bar.hides(entry)]
        return [entry for entry in entries if entry.result is not None]

    def save_tags(self):
        self.tag_saver.start(self._to_tag())

    def songs_saved(self, entries: list, last: Path | None):
        """These songs were saved (or not: their notes say it); a new copy in Tagged takes the place of the song."""
        self.table.setSortingEnabled(False)
        for entry in entries:
            self._name_row(self.table.song_for(entry), entry.path)
        self._refresh_rows([entry.id for entry in entries])
        self.mix_bar.refresh()
        self._set_enabled()
        if last is not None:
            self.last_saved = last

    def copy_results(self):
        results = self.shown_results()
        if results:
            QApplication.clipboard().setText(logic.as_text(results))
            left = len(self.entries) - len(results)
            note = texts.COPIED_SHOWN if self.mix_bar.entry else texts.COPIED_LEFT.format(left=left) if left else ''
            self.status.setText(texts.COPIED.format(count=len(results)) + note + texts.COPIED_END)

    def save_csv(self):
        results = self.shown_results()
        if not results or self._busy:
            return
        guard = self.ctx.guard()
        left = len(self.entries) - len(results)
        self._saved_count = len(results)
        self._saved_note = (texts.SAVED_SHOWN if self.mix_bar.entry else
                            texts.SAVED_LEFT.format(left=left) if left else '')
        self.job = self.ctx.jobs.submit(texts.JOB_SAVE, 'BPM & Key', lambda job: logic.save_csv(results, guard),
                                        on_done=self._saved, on_failed=self._failed)
        self._set_busy(True)

    def _saved(self, path):
        self._set_busy(False)
        if path is not None:
            self.status.setText(texts.SAVED.format(count=self._saved_count, name=path.name, folder=safety.REPORTS)
                                + self._saved_note)
            self.last_saved = path

    # ----- the DJ set (setview.py) -----
    def _has_set(self) -> bool:
        return bool(self.set_view.set.everything())

    def _chosen_for_set(self) -> list:
        """The selected songs, else every one shown. Without a result they are in it too, and it says why they have no place."""
        entries = [self.entries[i] for i in self._selected_ids()] or [
            entry for entry in self.table.payloads() if not self.mix_bar.hides(entry)]
        return entries if any(entry.result is not None for entry in entries) else []

    def _set_song(self, entry) -> setlist.SetSong:
        found, tags = self.shown_result(entry), entry.in_tags
        names = {'title': tags.title, 'artist': tags.artist} if tags is not None and tags.title else {}
        if found is None:
            return setlist.song(entry.path, logic.Result(entry.path), why='failed' if entry.error else 'not_done', **names)
        return setlist.song(entry.path, found, **names)

    def _for_a_set(self) -> list[setlist.SetSong]:
        return [self._set_song(entry) for entry in self.table.payloads() if entry.result is not None]

    def open_set(self):
        """The button. With a set there it asks: a new one, or these songs into that one."""
        if not self._has_set() or not self.set_button.isVisible():
            self.make_set()
            return
        menu = QMenu(self)
        menu.aboutToHide.connect(menu.deleteLater)
        menu.addAction(texts.SET_MENU_ADD, lambda: self.add_to_set(all_shown=True))
        menu.addAction(texts.SET_MENU_NEW, self.make_set)
        drop_menu(menu, self.set_button, up=True)

    # ----- the smaller page in the sidebar -----
    def shown_under(self) -> str:
        return SETS if self.pages.currentWidget() is self.set_view else ''

    def under_title(self) -> str:
        """What stands over the page: the set's own name, if it has one ('': the page's)."""
        name = self.set_view.set.name if self.shown_under() == SETS else ''
        return name if len(name) <= LONGEST_NAME else name[:LONGEST_NAME - 1].rstrip() + '…'

    def _name_changed(self):
        name = self.set_view.set.name
        if name != self._set_name:
            self._set_name = name
            if self.shown_under() == SETS:
                self.under_shown.emit(SETS)

    def heading_menu(self, menu: QMenu):
        """Behind the set's name (app/headingmenu.py)."""
        self.set_view.fill_menu(menu)

    def show_under(self, key: str):
        """The sidebar: the DJ sets, or the songs ('')."""
        if key == SETS:
            self._show_page(self.set_view)
            self.set_view.opened()
            self.set_view.table.setFocus()
        elif self.pages.currentWidget() is self.set_view:
            self.show_list()

    # ----- songs from the computer straight into the set -----
    def _files_for_set(self, folder: bool):
        if self._busy:
            self.set_view.say(busy_note(texts.TOOL_NAME, 'songs'))
            return
        self._for_set = []
        try:
            self._for_set = self._choose_folder() if folder else self._choose_files()
            chosen = bool(self._for_set)
            if chosen:
                self.set_view.expect()          # the page is there at once, the songs come as they are listened to
                self.load(self._for_set)
        finally:
            if not self._for_set:
                self._for_set = None

    def _give_to_set(self):
        """The files chosen for the set were read and analyzed, or not: those that have a result go in."""
        wanted, self._for_set = self._for_set, None
        if wanted is None:
            return
        places = [os.path.normcase(os.path.realpath(path)) for path in wanted]

        def chosen(entry) -> bool:
            path = os.path.normcase(os.path.realpath(entry.source))
            return any(path == place or path.startswith(place.rstrip(os.sep) + os.sep) for place in places)
        inside = {one.path for one in self.set_view.set.everything()}
        new = [self.set_view.as_seen(self._set_song(entry)) for entry in map(lambda song: song.payload, self.table.songs()) if chosen(entry) and entry.path not in inside]
        self.set_view.arrived(bool(new))
        if not new:
            self.set_view.say(texts.SET_NOTHING_NEW)
        elif self.set_view.set.everything():
            self.set_view.add(new)
        else:
            logic.save_options(set_made=True)
            self.set_view.make(new)

    def make_set(self):
        chosen = self._chosen_for_set()
        if self._busy or not chosen:
            self.status.setText(texts.SET_NEEDS)
            return
        logic.save_options(set_made=True)
        self._show_page(self.set_view)
        self.set_view.make([self._set_song(entry) for entry in chosen])

    def add_to_set(self, all_shown: bool = False):
        """The selected songs that are not in the set yet; ``all_shown``: without a selection every one in the list. Then the set is shown."""
        inside = {one.path for one in self.set_view.set.everything()}
        entries = self._chosen_for_set() if all_shown else [self.entries[i] for i in self._selected_ids()]
        new = [self._set_song(entry) for entry in entries if entry.path not in inside]
        if new and not self.set_view.busy:
            self.set_view.add(new)
            if all_shown:
                self._show_page(self.set_view)
        self.status.setText(texts.SET_ADDED.format(count=len(new)) if new else texts.SET_HAS_THEM)

    def show_list(self):
        self._show_page(self.list_page)
        self.table.setFocus()

    def _choose_more(self):
        self.show_list()
        self.status.setText(texts.SET_PICK_MORE if self._has_set() else texts.SET_PICK)

    def _show_page(self, which: QWidget):
        if self.pages.currentWidget() is not which:
            with motion.blend(self):
                self.pages.setCurrentWidget(which)

    # ----- Save playlist… -----
    def ask_playlist_name(self):
        """Ask for the playlist file's name, without waiting."""
        dialog = QInputDialog(self)
        dialog.setWindowTitle(texts.PLAYLIST_TITLE)
        dialog.setLabelText(texts.PLAYLIST_LABEL)
        dialog.setTextValue(core_texts.PLAYLIST_NAME)
        dialog.setOkButtonText(texts.PLAYLIST_SAVE)
        dialog.setCancelButtonText(texts.CANCEL)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.textValueSelected.connect(self.save_playlist)
        dialog.open()
        return dialog

    def save_playlist(self, name: str):
        """The songs shown, in the order shown (also those without a result), as "Playlists"/name.m3u8."""
        paths = [entry.path for entry in self.table.payloads() if not self.mix_bar.hides(entry)]
        if self._busy or not paths:
            self.status.setText(texts.PLAYLIST_NOT_SAVED + (texts.TRY_LATER if self._busy else ''))
            return
        guard = self.ctx.guard()

        def work(job):
            lines = tagging.playlist_lines(paths, job.token, lambda count: job.report(count / len(paths) * 100))
            return playlist.save(guard, name, lines)

        def saved(path):
            self.job_ended()
            if path is None:
                self.status.setText(self._failure or texts.PLAYLIST_NOT_SAVED)
                return
            self.status.setText(texts.PLAYLIST_SAVED.format(count=len(paths), name=path.name, folder=safety.PLAYLISTS)
                                + (texts.SAVED_SHOWN if self.mix_bar.entry else ''))
            self.last_saved = path

        self.run_job(texts.JOB_PLAYLIST, work, saved)
        self.status.setText(texts.PLAYLIST_SAVING)
