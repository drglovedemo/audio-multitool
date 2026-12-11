"""Convert tab: file list, audio stream choice, presets or Advanced encoder/container, rate control."""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu,
                               QMessageBox, QPlainTextEdit, QVBoxLayout, QWidget)

from core import safety, theme
from core.bus import busy_note, intake_note, play_note
from core.details import add_details_action, add_details_key, show_details, tree_item_text
from core.errors import MultitoolError
from core.folders import group_by_folder
from core.columns import Columns
from core.flow import FlowRow
from core.foldertree import FolderTree, GroupItem
from core.toolkit import Context
from core.widgets import (PROGRESS_ROLE, EmptyHint, ProgressCellDelegate, add_shortcut, button, fade_new_rows, label,
                          open_folder, page, set_role, show_file)

from . import logic

COLUMNS = ['Source file', 'Audio stream', 'Status / output']
STATUS = 2


class _Relay(QObject):
    status = Signal(int, str)       # row, text (from the conversion thread)
    output = Signal(object, object)  # Item, the file just made for it (from the conversion thread)


class ConverterTab(QWidget):
    def __init__(self, ctx: Context):
        super().__init__()
        page(self)
        self.ctx = ctx
        self.engine = None
        self.items: list[logic.Item] = []
        self.job = None
        self._busy = False
        self._filling = False
        self.relay = _Relay()
        self.relay.status.connect(self._row_status)
        self.relay.output.connect(self._output_made)
        opts = logic.options()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 8, 28, 16)
        layout.setSpacing(12)
        top = FlowRow()                     # wraps on a narrow window (wider Windows text, UX-11)
        self.add_files_button = button('Add files…', self.add_files)
        add_shortcut(self, 'Ctrl+O', self.add_files, shown_on=self.add_files_button)
        top.addWidget(self.add_files_button)
        self.add_folder_button = button('Add folder…', self.add_folder)
        top.addWidget(self.add_folder_button)
        self.remove_button = button('Remove', self.remove_selected, 'ghost', 'Take the selected files off the list.')
        top.addWidget(self.remove_button)
        self.clear_button = button('Clear', self.clear_list, 'ghost', 'Empty the list. Nothing is deleted.')
        top.addWidget(self.clear_button)
        top.add_stretch()                   # the page's own tool, quiet on the right (redesign step 6)
        top.addWidget(button('Capabilities', self.show_capabilities, 'ghost',
                             'Every audio encoder and container your FFmpeg offers.'))
        layout.addLayout(top)

        self.table = FolderTree(COLUMNS, 'Files to convert')
        self.table.setItemDelegateForColumn(STATUS, ProgressCellDelegate(self.table))     # each row's own thin bar
        fade_new_rows(self.table)                                                         # added files fade in
        self.columns = Columns(self.table, COLUMNS, widths={1: 260, STATUS: 240}, identity=(0,),
                               key=('converter', 'hidden_columns'))      # Status: room for its text and bar
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self.table.itemDoubleClicked.connect(self._reveal)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        add_details_key(self.table, self.show_row_details)
        EmptyHint(self.table, 'Add audio or video files to convert — or drop them on this window.')
        layout.addWidget(self.table, 1)

        self.stream_row = QWidget()
        stream_row = QHBoxLayout(self.stream_row)
        stream_row.setContentsMargins(0, 0, 0, 0)
        stream_row.addWidget(label('This file has several audio streams. Convert:'))
        self.stream_box = QComboBox()
        self.stream_box.setAccessibleName('Audio stream to convert')
        self.stream_box.setMinimumWidth(420)
        self.stream_box.activated.connect(self._stream_chosen)
        stream_row.addWidget(self.stream_box)
        self.path_label = label('', 'dim')
        stream_row.addWidget(self.path_label, 1)
        self.stream_row.setVisible(False)
        layout.addWidget(self.stream_row)

        # ----- format -----
        # UX-15: the preset and the controls that apply to it; the encoder, container and extension only under
        # "Advanced options" (shown with the Advanced preset). Each label sits with its control in a row that wraps,
        # so nothing is cut off on a small window. Redesign step 6: one labelled strip ("Convert to", then the rest
        # with dim names), not a titled box around a box.
        box = QFrame()
        box.setProperty('role', 'panel')
        box.setAccessibleName('Output format')
        self.form = box
        form = QVBoxLayout(box)
        form.setContentsMargins(12, 10, 12, 10)
        form.setSpacing(8)
        self.preset = QComboBox()
        self.preset.setMinimumWidth(170)
        self.encoder = QComboBox()
        self.muxer = QComboBox()
        for combo in (self.encoder, self.muxer):
            combo.setEditable(False)
            combo.setMaxVisibleItems(20)
            combo.setMinimumWidth(150)
        self.extension = QLineEdit(opts['extension'])
        self.extension.setMaximumWidth(100)
        self.rate = QComboBox()
        self.rate.setEditable(True)
        self.rate.addItems(logic.RATES)
        self.rate.setCurrentText(opts['rate'])
        self.channels = QComboBox()
        self.channels.setEditable(True)
        self.channels.addItems(logic.CHANNELS)
        self.channels.setCurrentText(opts['channels'])
        for combo in (self.rate, self.channels):
            combo.setMinimumWidth(120)          # room for “Preserve”
        self.bits = QComboBox()
        self.bits.addItems(logic.BITS)
        self.bits.setCurrentText(opts['bits'])
        self.mode = QComboBox()
        self.amount = QLineEdit(opts['amount'])
        self.amount.setMaximumWidth(90)
        self.fields: dict[str, tuple[QWidget, QLabel, QWidget]] = {}     # Choice attribute -> (pair, label, control)

        def pair(key: str, text: str, control: QWidget) -> QWidget:
            holder = QWidget()
            row = QHBoxLayout(holder)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(8)
            name = label(text, 'strong' if key == 'preset' else 'dim')
            name.setBuddy(control)
            control.setAccessibleName(text)
            row.addWidget(name)
            row.addWidget(control)
            self.fields[key] = (holder, name, control)
            return holder

        basic = FlowRow(spacing=16)
        for key, text, control in (('preset', 'Convert to', self.preset), ('mode', 'Rate control', self.mode),
                                   ('amount', 'Bitrate (kbps)', self.amount), ('bits', 'PCM bit depth', self.bits),
                                   ('rate', 'Sample rate (Hz)', self.rate), ('channels', 'Channels', self.channels)):
            basic.addWidget(pair(key, text, control))
        form.addLayout(basic)
        self.advanced = QWidget()
        advanced = QVBoxLayout(self.advanced)
        advanced.setContentsMargins(0, 4, 0, 0)
        advanced.setSpacing(6)
        advanced.addWidget(label('Advanced options', 'section'))
        advanced_row = FlowRow(spacing=16)
        for key, text, control in (('encoder', 'Audio encoder', self.encoder), ('muxer', 'Container', self.muxer),
                                   ('extension', 'Extension', self.extension)):
            advanced_row.addWidget(pair(key, text, control))
        advanced.addLayout(advanced_row)
        form.addWidget(self.advanced)
        self.note = label('', 'dim', wrap=True)
        self.note.setVisible(False)
        form.addWidget(self.note)
        self.preset.setToolTip('Pick a common format, or Advanced to use any encoder and container FFmpeg offers.\n'
                               'A quarter-second test conversion checks the settings before the full file.\n'
                               'Sample rate and channels are kept when the format supports them; changes are '
                               'reported.')
        layout.addWidget(box)
        self.preset.activated.connect(self._preset_changed)
        self.encoder.activated.connect(self._encoder_changed)
        for combo in (self.muxer, self.bits, self.mode):
            combo.activated.connect(self._form_changed)
        for widget in (self.rate, self.channels):
            widget.currentTextChanged.connect(self._form_changed)
        for edit in (self.extension, self.amount):
            edit.textEdited.connect(self._form_changed)
        self._saved_choice = opts

        actions = FlowRow(align='right')    # wraps on a narrow window; the status line sits under it
        self.status = label('Checking FFmpeg…', 'dim')
        self.status.setWordWrap(True)
        self.recheck_button = button('Check FFmpeg again', lambda: self.discover(refresh=True), None,
                                     'Look for FFmpeg again, for example after setting its path in Settings.')
        self.recheck_button.setVisible(False)
        actions.addWidget(self.recheck_button)
        actions.addWidget(button('Open folder', self.open_results_folder, 'ghost',
                                 'Open the folder of the converted files in this list, or the “Converted” folder.'))
        self.play_button = button('Play', lambda: self.play_outputs(True), 'ghost',
                                  'Play the converted files in the Player: the selected ones, or all of them '
                                  '(right-click for Add to queue).')
        self.play_button.setEnabled(False)
        actions.addWidget(self.play_button)
        self.send_button = button('Send to Library', self.send_to_library, 'ghost',
                                  'Open the converted files in Library & Tags: those of the selected rows, or all of '
                                  'them. Only files shown in the list are sent.')
        self.send_button.setEnabled(False)
        actions.addWidget(self.send_button)
        self.cancel_button = button('Cancel', self.cancel, 'danger')
        self.cancel_button.setVisible(False)
        actions.addWidget(self.cancel_button)
        self.start_button = button('Convert', self.start, 'primary',
                                   'Converts the selected files into the “Converted” folder. With nothing selected, '
                                   'every file not yet converted with these settings.')
        actions.addWidget(self.start_button)
        layout.addLayout(actions)
        layout.addWidget(self.status)

        self._set_enabled()
        self.discover()

    # ----- FFmpeg capabilities -----
    def discover(self, refresh=False):
        if self._busy:
            return
        self._say('Checking FFmpeg…')
        self.job = self.ctx.jobs.submit('Check FFmpeg encoders', 'Convert',
                                        lambda job: logic.get_engine(refresh), on_done=self._discovered,
                                        ask_before_close=False)
        self._set_busy(True)

    def _discovered(self, engine):
        self._set_busy(False)
        if engine is None:
            self.engine = None
            self._say('FFmpeg could not be checked. Set its path in Settings, then click Check FFmpeg again.',
                      error=True)
            self._set_enabled()
            return
        self.engine = engine
        self._filling = True
        self.encoder.clear()
        self.encoder.addItems(sorted(engine.encoders))
        self.muxer.clear()
        self.muxer.addItems(sorted(engine.muxers))
        self.preset.clear()
        self.preset.addItems(list(engine.presets()) + [logic.ADVANCED])
        opts = self._saved_choice
        self.preset.setCurrentText(opts['preset'] if self.preset.findText(opts['preset']) >= 0 else 'FLAC')
        self.encoder.setCurrentText(opts['encoder'])
        self.muxer.setCurrentText(opts['muxer'])
        self._filling = False
        self._apply_preset(keep_mode=True)
        self._say('')

    def show_capabilities(self):
        if self.engine is None:
            self.discover(refresh=True)
            return
        dialog = QDialog(self)
        dialog.setWindowTitle('Installed FFmpeg capabilities')
        dialog.resize(900, 700)
        text = QPlainTextEdit(logic.capabilities_text(self.engine))
        text.setReadOnly(True)
        box = QVBoxLayout(dialog)
        box.addWidget(text)
        again = button('Check FFmpeg again', lambda: (dialog.accept(), self.discover(refresh=True)), None,
                       'Use after changing the program paths in Settings.')
        box.addWidget(again, 0, Qt.AlignmentFlag.AlignRight)
        dialog.exec()

    # ----- form -----
    def choice(self) -> logic.Choice:
        return logic.Choice(preset=self.preset.currentText(), encoder=self.encoder.currentText(),
                            muxer=self.muxer.currentText(), extension=self.extension.text(),
                            rate=self.rate.currentText(), channels=self.channels.currentText(),
                            bits=self.bits.currentText(), mode=self.mode.currentText(), amount=self.amount.text())

    def _apply_preset(self, keep_mode=False):
        preset = self.preset.currentText()
        self._filling = True
        if preset != logic.ADVANCED and preset:
            encoder, muxer, extension = logic.preset_format(preset, self.bits.currentText())
            self.encoder.setCurrentText(encoder)
            self.muxer.setCurrentText(muxer)
            self.extension.setText(extension)
        self._fill_modes(keep_mode)
        self._filling = False
        self._form_changed()

    def _fill_modes(self, keep=False):
        wanted = self.mode.currentText() if keep or not self.mode.count() else logic.DEFAULT
        if keep and not self.mode.count():
            wanted = self._saved_choice['mode']
        modes = logic.modes_for(self.encoder.currentText())
        self.mode.clear()
        self.mode.addItems(modes)
        self.mode.setCurrentText(wanted if wanted in modes else logic.DEFAULT)

    def _preset_changed(self, *_):
        self._apply_preset()

    def _encoder_changed(self, *_):
        self._filling = True
        self._fill_modes()
        self._filling = False
        self._form_changed()

    def _form_changed(self, *_):
        if self._filling:
            return
        if self.preset.currentText() in logic.PCM_PRESETS:
            self._filling = True
            self.encoder.setCurrentText(logic.preset_format(self.preset.currentText(), self.bits.currentText())[0])
            self._filling = False
        choice = self.choice()
        note = logic.note_for(choice)
        self.note.setText(note)
        set_role(self.note, 'dim')
        self.note.setVisible(bool(note))
        if self.engine is not None:
            logic.save_options(**{key: getattr(choice, key) for key in logic.DEFAULTS})
        self._set_enabled()

    def _set_enabled(self):
        ready = self.engine is not None and not self._busy
        advanced = self.preset.currentText() == logic.ADVANCED
        pcm = self.preset.currentText() in logic.PCM_PRESETS
        self.form.setEnabled(ready)
        for widget in (self.encoder, self.muxer, self.extension):
            widget.setEnabled(advanced)
        self.bits.setEnabled(pcm)
        self.mode.setEnabled(self.mode.count() > 1)
        self.amount.setEnabled(self.mode.currentText() != logic.DEFAULT)
        # Only what applies is shown (UX-15): MP3 shows rate control (and the number when it is not the default),
        # FLAC and WAV do not; PCM bit depth only for WAV/AIFF; the encoder fields only for Advanced.
        self.advanced.setVisible(advanced)
        self.fields['bits'][0].setVisible(pcm)
        self.fields['mode'][0].setVisible(self.mode.count() > 1)
        self.fields['amount'][0].setVisible(self.mode.count() > 1 and self.mode.currentText() != logic.DEFAULT)
        self.fields['amount'][1].setText(logic.amount_label(self.encoder.currentText(), self.mode.currentText()))
        self.amount.setAccessibleName(self.fields['amount'][1].text())
        self.recheck_button.setVisible(self.engine is None and not self._busy)
        self.start_button.setEnabled(ready and bool(self.items))
        for widget in (self.remove_button, self.clear_button, self.stream_box, self.add_files_button,
                       self.add_folder_button):
            widget.setEnabled(not self._busy)
        self.cancel_button.setVisible(self._busy)
        self._update_result_buttons()
        self._update_start_text()

    def _to_convert(self, settings=None) -> list[int]:
        """The rows Convert works on: the selected ones, or every file not yet converted with these settings."""
        rows = self._selected_rows()
        if rows:
            return rows
        if settings is None:
            try:
                settings = logic.build_settings(self.choice())
            except MultitoolError:          # Convert itself will say what to fix; count every file meanwhile
                return list(range(len(self.items)))
        return [row for row, item in enumerate(self.items) if not self._already_made(item, settings)]

    def _update_start_text(self):
        """The main button says what it will do: "Convert 3 files" (redesign step 6)."""
        count = len(self._to_convert()) if self.items else 0
        self.start_button.setText(f'Convert {count} file{"" if count == 1 else "s"}' if count else 'Convert')

    def _set_busy(self, busy):
        self._busy = busy
        self._set_enabled()

    def busy(self) -> bool:
        return self._busy

    # ----- files -----
    def accept_files(self, paths) -> str | None:
        """Files sent or dropped here. Returns None when they are being added, or why not (busy)."""
        return self.load(paths)

    def add_files(self):
        if self._busy:                              # Ctrl+O while busy: say so instead of opening the picker
            self._say(busy_note('Convert'))
            return
        files, _ = QFileDialog.getOpenFileNames(self, 'Add audio or video files', '',
                                                'Media files (' + ' '.join('*' + e for e in sorted(logic.MEDIA_EXTENSIONS))
                                                + ');;All files (*.*)')
        if files:
            self.load(files)

    def add_folder(self):
        if self._busy:
            self._say(busy_note('Convert'))
            return
        folder = QFileDialog.getExistingDirectory(self, 'Add the audio files in this folder (and subfolders)')
        if folder:
            self.load([folder])

    def load(self, paths) -> str | None:
        """Add files and folders (inspected in the background). Returns None, or why nothing is added (busy)."""
        if self._busy:
            note = busy_note('Convert')
            self._say(note)
            return note
        known = {str(i.path).casefold() for i in self.items}

        def work(job):
            folder_of = {}
            files, skipped = logic.collect(paths, folder_of=folder_of)
            fresh = [f for f in files if str(f).casefold() not in known]
            items, failed = logic.inspect_many(
                fresh, cancel=job.token,
                report=lambda done, total: job.report(done / max(1, total) * 100, f'Inspected {done} of {total}'))
            job.report(100, f'Added {len(items)} file(s)')
            return group_by_folder(folder_of, items, lambda item: item.path), skipped + failed, len(files) - len(fresh)

        self.job = self.ctx.jobs.submit(f'Inspect {len(paths)} item(s)', 'Convert', work,
                                        on_done=self._loaded)
        self._set_busy(True)
        return None

    def _say(self, text: str, error: bool = False):
        self.status.setText(text)
        set_role(self.status, 'error' if error else 'dim')

    def _loaded(self, result):
        self._set_busy(False)
        if result is None:
            return
        groups, skipped, already = result
        added = sum(len(found) for _folder, found in groups)
        for folder, found in groups:
            group = self.table.group_for(folder) if folder else None
            for item in found:
                self.items.append(item)
                song = self.table.add_song([item.path.name, self._stream_text(item), 'Ready'], item, group)
                song.setToolTip(0, str(item.path))
        self._set_enabled()
        self._say(intake_note(added, already, len(skipped)) + f' {len(self.items)} in the list.',
                  error=not added and bool(skipped))
        if skipped:
            QMessageBox.information(self, 'Skipped files', '\n'.join(skipped[:40]))

    @staticmethod
    def _stream_text(item):
        stream = next((s for s in item.streams if s['index'] == item.stream_index), item.streams[0])
        extra = f'  (+{len(item.streams) - 1} more)' if len(item.streams) > 1 else ''
        return logic.describe(stream) + extra

    def _selected_rows(self) -> list[int]:
        """Positions in ``items`` of the selected songs (a selected folder counts as all its songs)."""
        position = {id(item): row for row, item in enumerate(self.items)}
        return sorted(position[id(item)] for item in self.table.selected_payloads())

    def _song(self, row: int):
        return self.table.song_for(self.items[row])

    def _selection_changed(self):
        self._update_result_buttons()
        self._update_start_text()
        rows = self._selected_rows()
        self.stream_box.clear()
        item = self.items[rows[0]] if len(rows) == 1 else None
        self.stream_row.setVisible(bool(item and len(item.streams) > 1))
        if item is None:
            self.path_label.setText('')
            return
        self.path_label.setText(str(item.path))
        for stream in item.streams:
            self.stream_box.addItem(logic.describe(stream), stream['index'])
        self.stream_box.setCurrentIndex(max(0, self.stream_box.findData(item.stream_index)))

    def _stream_chosen(self, index):
        rows = self._selected_rows()
        if len(rows) == 1 and index >= 0:
            item = self.items[rows[0]]
            item.stream_index = self.stream_box.itemData(index)
            self._song(rows[0]).setText(1, self._stream_text(item))

    def remove_selected(self):
        gone = self.table.selected_payloads()
        self.table.remove_payloads(gone)
        ids = {id(item) for item in gone}
        self.items = [item for item in self.items if id(item) not in ids]
        self._set_enabled()

    def clear_list(self):
        self.table.clear_all()
        self.items.clear()          # their results go too: Send and Play only ever use files shown in the list
        self._set_enabled()

    # ----- results shown in the list (UX-02) -----
    def result_paths(self, existing: bool = True) -> tuple[list, bool]:
        """The converted files that Play and Send use: those of the selected rows when any of them has one, else
        those of every row in the list (``existing``: only files still on disk). Also says whether that is the
        selection. Nothing from rows that were removed or cleared ever comes back."""
        rows = self._selected_rows()
        chosen = [self.items[row] for row in rows if self.items[row].output]
        selection = bool(chosen)
        if not selection:
            chosen = [item for item in self.items if item.output]
        return [item.output for item in chosen if not existing or item.output.is_file()], selection

    def _update_result_buttons(self):
        paths, selection = self.result_paths()
        count = f' ({len(paths)})' if paths else ''
        self.send_button.setText(f'Send selected to Library{count}' if selection else f'Send all to Library{count}')
        self.send_button.setEnabled(bool(paths))
        self.play_button.setEnabled(bool(paths))

    def _context_menu(self, point):
        hit = self.table.itemAt(point)
        if hit is None:
            return
        shown = hit.songs() if isinstance(hit, GroupItem) else [hit]
        menu = QMenu(self)
        if any(song.payload.output for song in shown):      # only a finished song can be played
            play = QAction('Play', menu)
            play.triggered.connect(lambda: self.play_outputs(True))
            menu.addAction(play)
            queue = QAction('Add to queue', menu)
            queue.triggered.connect(lambda: self.play_outputs(False))
            menu.addAction(queue)
        if not isinstance(hit, GroupItem):
            add_details_action(menu, lambda: self.show_row_details(hit))
        if not menu.isEmpty():
            menu.exec(self.table.viewport().mapToGlobal(point))

    def show_row_details(self, song=None):
        """The Details window of a file's row (the current row when none is given): its whole status (a long
        ffmpeg error or warning), where the result went and the notes about it, without hovering."""
        song = self.table.currentItem() if song is None else song
        if song is None or isinstance(song, GroupItem):
            return None
        item = song.payload
        lines = [tree_item_text(song, COLUMNS)]
        if item.output:
            lines.append(f'Saved as: {item.output}')
        if item.notices:
            lines.append('Notes:\n' + '\n'.join(item.notices))
        return show_details(self, 'Convert details', f'{item.path.name}: {song.text(2)}', '\n\n'.join(lines))

    def play_outputs(self, now: bool = True):
        """Play (or only queue) the converted files of the selected rows, or all converted files in the list."""
        paths, _selection = self.result_paths(existing=False)       # the Bus names the ones moved or deleted
        if not paths:
            self._say('Nothing converted yet to play. Convert the files first.')
            return
        self._say(play_note(paths, self.ctx.bus.play_files(paths, now=now), now=now))

    def _reveal(self, song, _column=0):
        if isinstance(song, GroupItem):
            return                                  # a folder row opens and closes
        show_file(song.payload.output or song.payload.path, self)

    # ----- converting -----
    def start(self):
        if self._busy or self.engine is None or not self.items:
            return
        try:
            settings = logic.build_settings(self.choice())
            self.engine.validate(settings)
        except logic.FieldProblem as error:          # point at the field: message under the form, focus on it
            self.note.setText(str(error))
            set_role(self.note, 'error')
            self.note.setVisible(True)
            control = self.fields.get(error.field, (None, None, None))[2]
            if control is not None and control.isVisible():
                control.setFocus(Qt.FocusReason.OtherFocusReason)
            self._say('Check the setting marked under “Convert to”.', error=True)
            return
        except MultitoolError as error:
            QMessageBox.warning(self, 'Check the settings', str(error))
            return
        rows = self._to_convert(settings)   # nothing selected: every file not yet converted with exactly these settings
        if not rows:
            self._say('Every file in the list is already converted with these settings. Select files to convert '
                      'them again.')
            return
        items = [self.items[r] for r in rows]
        guard = self.ctx.guard()
        engine = self.engine
        relay = self.relay

        def work(job):
            def status(index, text):
                relay.status.emit(rows[index], text)
                if text.startswith(('Converting', 'Done')):
                    job.report(message=f'{index + 1} of {len(items)}: {items[index].path.name}')
            outputs = logic.convert_many(items, settings, guard, engine=engine, cancel=job.token, on_status=status,
                                         on_output=lambda index, path: relay.output.emit((items[index], settings), path),
                                         progress=lambda p: job.report(p), log=job.log)
            done = sum(1 for o in outputs if o)
            job.report(100, f'Converted {done} of {len(items)}')
            return list(zip(rows, outputs))

        for row in rows:
            self._song(row).setText(2, 'Waiting')
            self._song(row).setForeground(2, QColor(theme.TEXT))
            self._song(row).setData(STATUS, PROGRESS_ROLE, 0)
        self.running = items
        self.job = self.ctx.jobs.submit(f'Convert {len(items)} file(s) to {settings.extension.upper()}', 'Convert',
                                        work, on_done=self._converted)
        self._set_busy(True)
        self._say(f'Converting {len(items)} file(s)…')

    @staticmethod
    def _progress(text: str, before):
        """A row's bar from its status: 0 while waiting, the percent while converting (kept while ffmpeg cannot say),
        none once the file is done, failed or cancelled."""
        if text == 'Waiting':
            return 0
        if text.startswith('Converting'):
            number = text.removeprefix('Converting').strip().rstrip('%')
            return float(number) if number.replace('.', '', 1).isdigit() else (before or 0)
        return None

    @staticmethod
    def _already_made(item, settings) -> bool:
        return item.made_with == settings and item.output is not None and item.output.is_file()

    def _output_made(self, made, path):
        """A file finished (even if Cancel comes later): its row can Play, Send and Show it from now on."""
        item, settings = made
        item.output, item.made_with = path, settings
        self._update_result_buttons()
        self._update_start_text()

    def _row_status(self, row, text):
        if 0 <= row < len(self.items):
            song = self._song(row)
            song.setText(2, text)
            song.setToolTip(2, text)
            song.setData(STATUS, PROGRESS_ROLE, self._progress(text, song.data(STATUS, PROGRESS_ROLE)))
            if text.startswith('Failed'):
                song.setForeground(2, QColor(theme.ERROR))
            elif text.startswith(logic.WARNING_STATUS):
                song.setForeground(2, QColor(theme.WARNING))

    def _converted(self, result):
        self._set_busy(False)
        if result is None:
            self._stopped()
            return
        made = sum(1 for _row, output in result if output)
        failed = len(result) - made
        self._update_result_buttons()
        self._say(f'Converted {made} file(s) into “{safety.CONVERTED}”.'
                  + (f' {failed} failed (right-click a row → Details…).' if failed else ''), error=bool(failed and not made))

    def _stopped(self):
        """After Cancel (or a failure of the whole job): say how each file of the run ended. Files that were
        finished keep their output, so their rows still Play, Send and Show them (UX-03)."""
        saved = failed = not_done = 0
        for item in getattr(self, 'running', []):
            song = self.table.song_for(item)
            text = song.text(2) if song is not None else ''
            if text.startswith(('Done', logic.WARNING_STATUS)):
                saved += 1
            elif text.startswith('Failed'):
                failed += 1
            else:
                not_done += 1
                if song is not None:
                    song.setText(2, 'Not converted (cancelled)' if text == 'Waiting' else 'Cancelled')
                    song.setToolTip(2, song.text(2))
                    song.setData(STATUS, PROGRESS_ROLE, None)
        self._update_result_buttons()
        cancelled = self.job is not None and self.job.state == 'Cancelled'
        reason = 'Cancelled' if cancelled else f'Stopped: {(self.job.error if self.job else "") or "the job failed"}'
        self._say(f'{reason}: {saved} saved, {failed} failed, {not_done} not converted.', error=not cancelled)

    def cancel(self):
        if self.job is not None:
            self.job.cancel()

    def open_results_folder(self):
        """The folder the newest converted file in the list really went to (also after the output folder was changed
        in Settings, UX-17), or the current output's "Converted" folder when there is none."""
        made = [item.output for item in self.items if item.output is not None and item.output.is_file()]
        open_folder(made[-1].parent if made else self.ctx.guard().folder(safety.CONVERTED), self)

    def send_to_library(self):
        """Send the converted files shown in the list (the selected rows', or all) to Library & Tags."""
        files, _selection = self.result_paths()
        if files:
            refusal = self.ctx.bus.send('library', files)
            if refusal:
                self._say(refusal, error=True)
