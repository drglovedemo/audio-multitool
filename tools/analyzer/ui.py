"""BPM & Key tab: a list of songs with their tempo, key and Camelot code."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QHBoxLayout, QHeaderView, QMenu, QMessageBox,
                               QVBoxLayout, QWidget)

from core import safety, theme
from core.bus import busy_note, intake_note, play_note
from core.details import add_details_action, add_details_key, show_details, tree_item_text
from core.errors import Cancelled
from core.folders import group_by_folder
from core.columns import Columns
from core.flow import FlowRow
from core.foldertree import SORT_ROLE, FolderTree, GroupItem
from core.toolkit import Context
from core.widgets import (EmptyHint, TagDelegate, add_shortcut, button, fade_new_rows, label, open_folder, page,
                          show_file)

from . import logic

COLUMNS = ['File', 'BPM', 'Key', 'Camelot', 'Notes']
FILE, BPM, KEY, CAMELOT, NOTES = range(len(COLUMNS))
WAITING, NOT_DONE = 'Waiting', 'Not analyzed'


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


class _Relay(QObject):
    result = Signal(int, object)        # entry id, Result or MultitoolError (from the analysis thread)


class _Entry:
    def __init__(self, entry_id: int, path: Path):
        self.id = entry_id
        self.path = path
        self.result: logic.Result | None = None
        self.error = ''


class AnalyzerTab(QWidget):
    def __init__(self, ctx: Context):
        super().__init__()
        page(self)
        self.ctx = ctx
        self.entries: dict[int, _Entry] = {}
        self._next_id = 0
        self.job = None
        self._busy = False
        self._queued: set[int] = set()      # songs waiting for, or in, the running analysis
        self._failure = ''
        self.relay = _Relay()
        self.relay.result.connect(self._show_result)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 8, 28, 16)
        layout.setSpacing(12)
        top = FlowRow()                     # wraps on a narrow window (wider Windows text, UX-11)
        self.add_files_button = button('Add files…', self.add_files)
        add_shortcut(self, 'Ctrl+O', self.add_files, shown_on=self.add_files_button)
        top.addWidget(self.add_files_button)
        self.add_folder_button = button('Add folder…', self.add_folder)
        top.addWidget(self.add_folder_button)
        self.remove_button = button('Remove', self.remove_selected, 'ghost', 'Take the selected songs off the list.')
        top.addWidget(self.remove_button)
        self.clear_button = button('Clear', self.clear_list, 'ghost', 'Empty the list. Nothing is deleted.')
        top.addWidget(self.clear_button)
        top.add_stretch()                   # BPM range is a page setting: on the right (redesign step 6)
        range_pair = QWidget()                # the label and its menu stay together when the row wraps
        range_row = QHBoxLayout(range_pair)
        range_row.setContentsMargins(0, 0, 0, 0)
        range_name = label('BPM range', 'dim')
        range_row.addWidget(range_name)
        self.range_box = QComboBox()
        self.range_box.setAccessibleName('BPM range')
        self.range_box.addItems(list(logic.RANGES))
        self.range_box.setCurrentText(logic.options()['bpm_range'])
        self.range_box.setToolTip('Automatic shows each song at the speed it most likely feels like.\n'
                                  'A range halves or doubles every BPM to fit (85 or 170 becomes 85 in 70–140),\n'
                                  'like the BPM range setting in DJ software.')
        self.range_box.currentTextChanged.connect(self._range_changed)
        range_name.setBuddy(self.range_box)
        range_row.addWidget(self.range_box)
        top.addWidget(range_pair)
        layout.addLayout(top)

        self.table = FolderTree(COLUMNS, 'BPM and key results')
        self.table.setSortingEnabled(True)
        self.table.header().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)   # added order until a click
        self.columns = Columns(self.table, COLUMNS, widths={BPM: 90, KEY: 120, CAMELOT: 90, NOTES: 220},
                               identity=(FILE,), key=('analyzer', 'hidden_columns'))
        self.table.setItemDelegateForColumn(CAMELOT, TagDelegate(self.table))     # codes as small outlined tags
        fade_new_rows(self.table)                                                 # added songs fade in
        self.table.headerItem().setToolTip(
            CAMELOT, 'DJ key code. Songs with the same code, or one step apart (8A–9A) or on the same number '
                     '(8A–8B), mix well.')
        self.table.itemDoubleClicked.connect(self._reveal)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        add_details_key(self.table, self.show_row_details)
        EmptyHint(self.table, 'Add songs to analyze them automatically — or drop them on this window.')
        layout.addWidget(self.table, 1)

        actions = FlowRow(align='right')    # wraps on a narrow window; the status line sits under it
        # What Copy and CSV leave out, shown before they are used (UX-16); hidden when every song has a result.
        self.scope = label('', 'dim', wrap=True)
        self.scope.setVisible(False)
        layout.addWidget(self.scope)
        self.status = label('', 'dim')
        self.status.setWordWrap(True)
        self.play_button = button('Play', lambda: self.play_selected(True), 'ghost',
                                  'Play the selected songs in the Player (right-click for Add to queue).')
        actions.addWidget(self.play_button)
        actions.addWidget(button('Open folder', self.open_reports_folder, 'ghost',
                                 'Open the folder of the last saved list, or the “Reports” folder.'))
        self.copy_button = button('Copy results', self.copy_results, 'ghost',
                                  'Copy the list (in its current order) to paste into Excel, Numbers or a document.')
        actions.addWidget(self.copy_button)
        self.save_button = button('Save as CSV', self.save_csv, 'ghost',
                                  'Save the list as a spreadsheet file in the “Reports” folder.')
        actions.addWidget(self.save_button)
        self.cancel_button = button('Cancel', self.cancel, 'danger')
        actions.addWidget(self.cancel_button)
        self.start_button = button('Analyze', self.start, 'primary',
                                   'Analyzes the selected songs, or every song that has no result yet.\n'
                                   'Songs you add are analyzed automatically.')
        self.table.itemSelectionChanged.connect(self._set_enabled)
        actions.addWidget(self.start_button)
        layout.addLayout(actions)
        layout.addWidget(self.status)
        self._set_enabled()

    # ----- state -----
    def busy(self) -> bool:
        return self._busy

    def _set_busy(self, busy):
        self._busy = busy
        self._set_enabled()

    def _set_enabled(self):
        entries = list(self.entries.values())
        ready = sum(1 for e in entries if e.result)
        failed = sum(1 for e in entries if not e.result and e.error)
        unfinished = len(entries) - ready - failed
        for widget in (self.add_files_button, self.add_folder_button, self.remove_button, self.clear_button):
            widget.setEnabled(not self._busy)
        # The button says what it will analyze (UX-16): the selection, or what has no result yet.
        selected = len(self._selected_ids())
        if selected:
            self.start_button.setText(f'Analyze {selected} selected song{"" if selected == 1 else "s"}')
        else:
            remaining = failed + unfinished
            self.start_button.setText(f'Analyze {remaining} song{"" if remaining == 1 else "s"}' if remaining
                                      else 'Analyze')
        self.start_button.setEnabled(not self._busy and bool(selected or failed + unfinished))
        self.copy_button.setText(f'Copy results ({ready})' if ready else 'Copy results')
        self.save_button.setText(f'Save as CSV ({ready})' if ready else 'Save as CSV')
        self.copy_button.setEnabled(bool(ready))
        self.save_button.setEnabled(bool(ready) and not self._busy)
        note = logic.scope_note(ready, failed, unfinished) if ready else ''
        self.scope.setText(note)
        self.scope.setVisible(bool(note))
        self.cancel_button.setVisible(self._busy)

    # ----- rows -----
    def _selected_ids(self) -> list[int]:
        """The selected songs (a selected folder counts as all its songs), in the order shown."""
        return [entry.id for entry in self.table.selected_payloads()]

    def _fill_row(self, song, entry_id: int):
        """Show an entry's result in the current BPM range (sorting paused by the caller)."""
        entry = self.entries[entry_id]
        result = logic.in_range(entry.result, self.range_box.currentText()) if entry.result else None
        cells = [_Cell(song, c) for c in range(len(COLUMNS))]
        for cell in cells[BPM:]:
            cell.setForeground(QColor(theme.TEXT))
            cell.setToolTip('')
        if result is None:
            cells[BPM].setText('')
            cells[BPM].setData(SORT_ROLE, (1, 0.0))
            cells[KEY].setText('')
            cells[KEY].setData(SORT_ROLE, logic.camelot_order(''))
            cells[CAMELOT].setText('')
            cells[CAMELOT].setData(SORT_ROLE, logic.camelot_order(''))
            cells[NOTES].setText(entry.error or (WAITING if entry_id in self._queued else NOT_DONE))
            cells[NOTES].setToolTip(entry.error)
            cells[NOTES].setForeground(QColor(theme.ERROR if entry.error else theme.DIM))
            return
        cells[BPM].setText(result.bpm_text() or '—')
        cells[BPM].setData(SORT_ROLE, (0, result.bpm) if result.bpm is not None else (1, 0.0))
        cells[KEY].setText(result.key or '—')
        cells[CAMELOT].setText(result.camelot or '—')
        for column in (KEY, CAMELOT):
            cells[column].setData(SORT_ROLE, logic.camelot_order(result.camelot))
        if not result.bpm_sure:                    # an unsure tempo, and the note saying so, in the warning colour
            cells[BPM].setForeground(QColor(theme.WARNING))
        if not result.key_sure:
            for column in (KEY, CAMELOT):
                cells[column].setForeground(QColor(theme.DIM))
        notes = result.notes()
        cells[NOTES].setText(' · '.join(notes))
        cells[NOTES].setToolTip('\n'.join(notes))
        cells[NOTES].setForeground(QColor(theme.DIM if result.bpm_sure else theme.WARNING))

    def _refresh_rows(self, ids=None):
        self.table.setSortingEnabled(False)
        for song in self.table.songs():
            entry_id = song.payload.id
            if ids is None or entry_id in ids:
                self._fill_row(song, entry_id)
        self.table.setSortingEnabled(True)

    def _range_changed(self, text):
        logic.save_options(bpm_range=text)
        self._refresh_rows()

    # ----- adding files -----
    def accept_files(self, paths) -> str | None:
        """Songs sent or dropped here. Returns None when they are being added, or why not (busy)."""
        return self.load(paths)

    def add_files(self):
        if self._busy:                              # Ctrl+O while busy: say so instead of opening the picker
            self.status.setText(busy_note('BPM & Key', 'songs'))
            return
        files, _ = QFileDialog.getOpenFileNames(
            self, 'Add songs', '',
            'Audio and video files (' + ' '.join('*' + e for e in sorted(logic.MEDIA_EXTENSIONS)) + ');;All files (*.*)')
        if files:
            self.load(files)

    def add_folder(self):
        if self._busy:
            self.status.setText(busy_note('BPM & Key', 'songs'))
            return
        folder = QFileDialog.getExistingDirectory(self, 'Add the songs in this folder (and subfolders)')
        if folder:
            self.load([folder])

    def load(self, paths) -> str | None:
        """Add files and folders to the list, then analyze the new songs. Returns None, or why not (busy)."""
        if self._busy:
            note = busy_note('BPM & Key', 'songs')
            self.status.setText(note)
            return note

        def work(job):
            folder_of = {}
            files, skipped = logic.collect(paths, folder_of=folder_of)
            return files, skipped, folder_of

        self.job = self.ctx.jobs.submit(f'Find songs in {len(paths)} item(s)', 'BPM & Key',
                                        work, on_done=self._loaded)
        self._set_busy(True)
        return None

    def _loaded(self, found):
        self._set_busy(False)
        if found is None:
            return
        files, skipped, folder_of = found
        known = {str(e.path).casefold() for e in self.entries.values()}
        new_ids = []
        self.table.setSortingEnabled(False)
        fresh = [path for path in files if str(path).casefold() not in known]
        for folder, found_here in group_by_folder(folder_of, fresh):
            group = self.table.group_for(folder) if folder else None
            for path in found_here:
                entry_id = self._next_id
                self._next_id += 1
                entry = self.entries[entry_id] = _Entry(entry_id, path)
                song = self.table.add_song([''] * len(COLUMNS), entry, group)
                song.setText(FILE, path.name)
                song.setToolTip(FILE, str(path))
                song.setData(FILE, SORT_ROLE, path.name.casefold())
                song.setTextAlignment(BPM, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self._fill_row(song, entry_id)
                new_ids.append(entry_id)
        self.table.setSortingEnabled(True)
        self._set_enabled()
        if skipped:
            QMessageBox.information(self, 'Skipped', '\n'.join(skipped[:40]))
        if new_ids:
            self.analyze(new_ids)
        else:                   # nothing new: already in the list, nothing usable, or nothing found
            self.status.setText(intake_note(0, len(files), len(skipped), what='song'))

    # ----- analyzing -----
    def start(self):
        ids = self._selected_ids() or [i for i, e in self.entries.items() if e.result is None]
        if not ids:
            self.status.setText('Every song already has a result. Select songs to analyze them again.')
            return
        self.analyze(ids)

    def analyze(self, ids: list[int]):
        if self._busy or not ids:
            return
        paths = [self.entries[i].path for i in ids]
        relay = self.relay
        for entry_id in ids:
            self.entries[entry_id].result = None
            self.entries[entry_id].error = ''
        self._queued = set(ids)
        self._failure = ''
        self._refresh_rows(self._queued)

        def work(job):
            logic.check_ready()
            done = []

            def finished(index, outcome):
                relay.result.emit(ids[index], outcome)
                done.append(index)
                job.report(len(done) / len(paths) * 100, f'{len(done)} of {len(paths)}: {paths[index].name}')

            outcomes = logic.analyze_many(paths, cancel=job.token, on_result=finished)
            return sum(1 for o in outcomes if isinstance(o, logic.Result))

        self.job = self.ctx.jobs.submit(f'Find BPM and key of {len(paths)} song(s)', 'BPM & Key', work,
                                        on_done=lambda count: self._analyzed(count, len(paths)),
                                        on_failed=self._failed)
        self._set_busy(True)
        self.status.setText(f'Analyzing {len(paths)} song(s)…')

    def _show_result(self, entry_id, outcome):
        entry = self.entries.get(entry_id)
        if entry is None:
            return
        if isinstance(outcome, logic.Result):
            entry.result = outcome
        elif not isinstance(outcome, Cancelled):
            entry.error = str(outcome)
        self._queued.discard(entry_id)
        self._refresh_rows({entry_id})
        self._set_enabled()

    def _analyzed(self, count, total):
        self._set_busy(False)
        queued, self._queued = self._queued, set()
        self._refresh_rows(queued)
        if count is None:
            self.status.setText(self._failure or 'Analysis stopped. Click Analyze to finish the remaining songs.')
            return
        failed = total - count
        self.status.setText(f'Analyzed {count} song(s).' + (f' {failed} could not be read — see Notes.' if failed else ''))

    def _failed(self, message):
        self._failure = message
        self.status.setText(message)

    def cancel(self):
        if self.job is not None:
            self.job.cancel()

    # ----- list actions -----
    def remove_selected(self):
        gone = self.table.selected_payloads()
        self.table.remove_payloads(gone)
        for entry in gone:
            del self.entries[entry.id]
        self._set_enabled()

    def clear_list(self):
        self.table.clear_all()
        self.entries.clear()
        self._set_enabled()

    def _context_menu(self, point):
        hit = self.table.itemAt(point)
        if hit is None:
            return
        menu = QMenu(self)
        play = QAction('Play', menu)
        play.triggered.connect(lambda: self.play_selected(True))
        menu.addAction(play)
        queue = QAction('Add to queue', menu)
        queue.triggered.connect(lambda: self.play_selected(False))
        menu.addAction(queue)
        if not isinstance(hit, GroupItem):
            menu.addSeparator()
            add_details_action(menu, lambda: self.show_row_details(hit))
        menu.exec(self.table.viewport().mapToGlobal(point))

    def show_row_details(self, song=None):
        """The Details window of a song's row (the current row when none is given): its result, every note in full
        and, for a song that could not be analyzed, the whole reason, without hovering."""
        song = self.table.currentItem() if song is None else song
        if song is None or isinstance(song, GroupItem):
            return None
        entry = song.payload
        summary = f'{entry.path.name}: ' + ('could not be analyzed' if entry.error else
                                             'analyzed' if entry.result else song.text(NOTES))
        return show_details(self, 'BPM & Key details', summary, tree_item_text(song, COLUMNS))  # File: its full path

    def play_selected(self, now: bool = True):
        """Play (or only queue) the selected songs in the Player."""
        ids = self._selected_ids()
        if not ids:
            self.status.setText('Select the songs to play first.')
            return
        paths = [self.entries[i].path for i in ids]
        self.status.setText(play_note(paths, self.ctx.bus.play_files(paths, now=now), now=now))

    def _reveal(self, song, _column=0):
        if not isinstance(song, GroupItem):         # a folder row opens and closes
            show_file(song.payload.path, self)

    def open_reports_folder(self):
        """Where the last CSV really went (also after the output folder changed, UX-17), else the current Reports."""
        last = getattr(self, 'last_report', None)
        open_folder(last.parent if last is not None and last.is_file() else self.ctx.guard().folder(safety.REPORTS), self)

    def shown_results(self) -> list[logic.Result]:
        """Results in the table's current order and BPM range."""
        bpm_range = self.range_box.currentText()
        results = []
        for entry in self.table.payloads():
            result = entry.result
            if result is not None:
                results.append(logic.in_range(result, bpm_range))
        return results

    def copy_results(self):
        results = self.shown_results()
        if results:
            QApplication.clipboard().setText(logic.as_text(results))
            left = len(self.entries) - len(results)
            self.status.setText(f'Copied {len(results)} result(s)' + (f' ({left} without a result left out)' if left else '')
                                + '. Paste them into a spreadsheet or document.')

    def save_csv(self):
        results = self.shown_results()
        if not results or self._busy:
            return
        guard = self.ctx.guard()
        self._saved_count = len(results)
        self.job = self.ctx.jobs.submit('Save BPM and key list', 'BPM & Key', lambda job: logic.save_csv(results, guard),
                                        on_done=self._saved, on_failed=self._failed)
        self._set_busy(True)

    def _saved(self, path):
        self._set_busy(False)
        if path is not None:
            left = len(self.entries) - self._saved_count
            self.status.setText(f'Saved {self._saved_count} result(s) in “{path.name}” in {safety.REPORTS}.'
                                + (f' {left} without a result left out.' if left else ''))
            self.last_report = path
