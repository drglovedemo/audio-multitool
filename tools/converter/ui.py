"""Convert tab: file list, audio stream choice, presets or Advanced encoder/container, rate control."""
from __future__ import annotations

import os
from collections import Counter
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QMenu, QMessageBox, QPlainTextEdit, QVBoxLayout, QWidget)

from core import jobs, media, safety, theme
from core import texts as core_texts
from core.bus import busy_note, intake_note, play_note
from core.buttonlayout import ButtonLayout, Groups
from core.details import add_details_action, add_details_key, show_details, tree_item_text
from core.errors import MultitoolError
from core.folders import group_by_folder
from core.columns import Columns
from core.flow import FlowRow
from core.foldertree import FolderTree, GroupItem
from core.intake import not_added, show_skipped
from core.rowshift import shifts
from core.sendto import add_send_menu, send_files
from core.toolkit import Context
from core.widgets import (PROGRESS_ROLE, STATUS_ROLE, ElideMiddleDelegate, EmptyState, StatusDelegate, add_shortcut,
                          button, confirm, divider, fade_new_rows, footer, label, open_folder, page, set_role,
                          show_file)

from core.encode import replaces_source

from . import logic, texts

COLUMN_KEYS = ['Source file', 'Audio stream', 'Status / output']      # remembered under these, whatever the language
STATUS = 2
PAGE_MARGIN = 28            # px left and right of the page


class _Relay(QObject):
    status = Signal(int, str)       # row, text (from the conversion thread)
    output = Signal(object, object)  # Item, the file just made for it (from the conversion thread)


class ConverterTab(QWidget):
    def __init__(self, ctx: Context, parent=None):
        super().__init__(parent)      # the window builds it inside its page stack (v.8.6.1)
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
        self._refresh = QTimer(self)        # finished files update the buttons a few times a second, not one by one
        self._refresh.setSingleShot(True)
        self._refresh.setInterval(250)
        self._refresh.timeout.connect(self._refresh_buttons)
        opts = logic.options()

        across = QHBoxLayout(self)          # the page, and beside it the column of the "Side column" button layout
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
        self.capabilities_button = button(texts.CAPABILITIES, self.show_capabilities, 'ghost', texts.CAPABILITIES_TIP,
                                          icon='info')      # the page's own tool, quiet on the right (redesign step 6)
        layout.addLayout(top)

        self.table = FolderTree(list(texts.COLUMNS), texts.LIST_NAME)
        self.table.setItemDelegateForColumn(0, ElideMiddleDelegate(self.table))           # long names: …middle…
        self.table.setItemDelegateForColumn(STATUS, StatusDelegate(self.table))    # each row's own bar, with its words
        fade_new_rows(self.table)                                                         # added files fade in
        self.columns = Columns(self.table, list(texts.COLUMNS), widths={1: 260, STATUS: 240}, identity=(0,),
                               weights={0: 1.2, STATUS: 1}, key=('converter', 'hidden_columns'),
                               keys=COLUMN_KEYS)            # Status: room for its text and bar
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self.table.itemDoubleClicked.connect(self._reveal)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        add_details_key(self.table, self.show_row_details)
        add_shortcut(self.table, 'Delete', self.remove_selected, what=texts.REMOVE_TIP).setContext(
            Qt.ShortcutContext.WidgetWithChildrenShortcut)      # only while the list has the keyboard
        EmptyState(self.table, texts.EMPTY_HINT, 'file_audio')
        layout.addWidget(self.table, 1)

        self.stream_row = QWidget()
        stream_row = QHBoxLayout(self.stream_row)
        stream_row.setContentsMargins(0, 0, 0, 0)
        stream_row.addWidget(label(texts.STREAM_PROMPT))
        self.stream_box = QComboBox()
        self.stream_box.setAccessibleName(texts.STREAM_NAME)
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
        # with dim names), not a titled box around a box. v.8.5.0: no box at all, a line above it (style tile).
        box = QFrame()
        box.setObjectName('FormatStrip')
        box.setAccessibleName(texts.FORMAT_NAME)
        self.form = box
        form = QVBoxLayout(box)
        form.setContentsMargins(0, 4, 0, 0)
        form.setSpacing(8)
        self.preset = QComboBox()
        self.preset.setMinimumWidth(170)
        self.preset.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)   # filled after the page is shown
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
        self.rate.addItems([self._shown(value) for value in logic.RATES])
        self.rate.setCurrentText(self._shown(opts['rate']))
        self.channels = QComboBox()
        self.channels.setEditable(True)
        self.channels.addItems([self._shown(value) for value in logic.CHANNELS])
        self.channels.setCurrentText(self._shown(opts['channels']))
        self.bits = QComboBox()
        self.bits.addItems([self._shown(value) for value in logic.BITS])
        self.bits.setCurrentText(self._shown(opts['bits']))
        for combo in (self.rate, self.channels, self.bits):
            combo.setMinimumWidth(120)          # room for “Preserve”
        self.rates = opts['rates']              # rate control and its number, remembered per format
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
        for key, text, control in (('preset', texts.FIELD_PRESET, self.preset), ('mode', texts.FIELD_MODE, self.mode),
                                   ('amount', texts.FIELD_BITRATE, self.amount), ('bits', texts.FIELD_BITS, self.bits),
                                   ('rate', texts.FIELD_RATE, self.rate), ('channels', texts.FIELD_CHANNELS, self.channels)):
            basic.addWidget(pair(key, text, control))
        self.keep_folders = QCheckBox(texts.KEEP_FOLDERS)
        self.keep_folders.setToolTip(texts.KEEP_FOLDERS_TIP)
        self.keep_folders.setChecked(bool(opts['keep_folders']))
        self.keep_folders.toggled.connect(self._keep_folders_changed)
        basic.addWidget(self.keep_folders)
        form.addLayout(basic)
        self.advanced = QWidget()
        advanced = QVBoxLayout(self.advanced)
        advanced.setContentsMargins(0, 4, 0, 0)
        advanced.setSpacing(6)
        advanced.addWidget(label(texts.ADVANCED_HEADING, 'section'))
        advanced_row = FlowRow(spacing=16)
        for key, text, control in (('encoder', texts.FIELD_ENCODER, self.encoder), ('muxer', texts.FIELD_CONTAINER, self.muxer),
                                   ('extension', texts.FIELD_EXTENSION, self.extension)):
            advanced_row.addWidget(pair(key, text, control))
        advanced.addLayout(advanced_row)
        form.addWidget(self.advanced)
        self.note = label('', 'dim', wrap=True)
        self.note.setVisible(False)
        form.addWidget(self.note)
        self.preset.setToolTip(texts.PRESET_TIP)
        layout.addWidget(divider())
        layout.addWidget(box)
        self.preset.activated.connect(self._apply_preset)
        self.encoder.activated.connect(self._encoder_changed)
        for combo in (self.muxer, self.bits):
            combo.activated.connect(self._form_changed)
        self.mode.activated.connect(self._mode_changed)
        for widget in (self.rate, self.channels):
            widget.currentTextChanged.connect(self._form_changed)
        for edit in (self.extension, self.amount):
            edit.textEdited.connect(self._form_changed)
        self._saved_choice = opts

        # The bottom strip: what to do with the results on the left, the main key on the right, the status under.
        strip, foot = footer(PAGE_MARGIN)
        actions = FlowRow(spacing=6)        # wraps on a narrow window
        self.status = label(texts.STATUS_CHECKING, 'dim')
        self.status.setWordWrap(True)
        self.open_button = button(texts.OPEN_FOLDER, self.open_results_folder, None, texts.OPEN_FOLDER_TIP,
                                  icon='folder_open')
        self.play_button = button(texts.PLAY, lambda: self.play_outputs(True), None, texts.PLAY_TIP, icon='play')
        self.play_button.setEnabled(False)
        self.send_button = button(texts.SEND_ALL, self.send_to_library, None, texts.SEND_TIP, icon='library')
        self.send_button.setEnabled(False)
        self.recheck_button = button(texts.RECHECK, lambda: self.discover(refresh=True), None, texts.RECHECK_TIP,
                                     icon='refresh')
        self.recheck_button.setVisible(False)
        self.cancel_button = button(texts.CANCEL, self.cancel, 'danger', icon='close')
        self.cancel_button.setVisible(False)
        # "Convert next to originals" (v.8.8.0): a normal key before the main one; it always asks first
        self.beside_button = button(texts.CONVERT_BESIDE, lambda: self.start(beside=True), None,
                                    texts.CONVERT_BESIDE_TIP, icon='folder')
        self.start_button = button(texts.CONVERT, self.start, 'primary', texts.CONVERT_TIP, icon='converter')
        foot.addLayout(actions)
        foot.addWidget(self.status)
        page_box.addWidget(strip)
        self.buttons = ButtonLayout(self, ctx.settings, 'converter', Groups(
            add=[self.add_files_button, self.add_folder_button], edit=[self.remove_button, self.clear_button],
            results=[self.open_button, self.play_button, self.send_button], own=[self.capabilities_button],
            finish=[self.recheck_button, self.cancel_button, self.beside_button, self.start_button],
            needed=[self.recheck_button, self.cancel_button],
            short={self.beside_button: texts.CONVERT_BESIDE_SHORT}, longest=texts.CONVERT_SELECTED.format(count=999)),
            across=across, top=top, foot=actions, foot_box=foot, status=self.status, margins=2 * PAGE_MARGIN)

        self._set_enabled()
        self.discover()

    # ----- FFmpeg capabilities -----
    def discover(self, refresh=False):
        if self._busy:
            return
        self._say(texts.STATUS_CHECKING)
        self.job = self.ctx.jobs.submit(texts.JOB_CHECK, 'Convert',
                                        lambda job: logic.get_engine(refresh), on_done=self._discovered,
                                        ask_before_close=False)
        self._set_busy(True)

    def _discovered(self, engine):
        self._set_busy(False)
        if engine is None:
            self.engine = None
            self._say(texts.FFMPEG_NOT_CHECKED, error=True)
            self._set_enabled()
            return
        self.engine = engine
        self._filling = True
        self.encoder.clear()
        self.encoder.addItems(sorted(engine.encoders))
        self.muxer.clear()
        self.muxer.addItems(sorted(engine.muxers))
        self.preset.clear()
        for name in logic.preset_names(engine):
            self.preset.addItem(texts.PRESET_NAMES.get(name, name), name)      # shown name; the English one is the key
        opts = self._saved_choice
        self._select(self.preset, opts['preset'] if self.preset.findData(opts['preset']) >= 0 else 'FLAC')
        self.encoder.setCurrentText(opts['encoder'])
        self.muxer.setCurrentText(opts['muxer'])
        self._filling = False
        self._apply_preset()
        self._say('')

    def show_capabilities(self):
        if self.engine is None:
            self.discover(refresh=True)
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(texts.CAPABILITIES_TITLE)
        dialog.setMinimumSize(480, 320)
        dialog.resize(760, 560)
        box = QVBoxLayout(dialog)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(12)
        box.addWidget(label(texts.CAPABILITIES_NOTE, 'dim', wrap=True))
        text = QPlainTextEdit(logic.capabilities_text(self.engine))
        text.setReadOnly(True)
        text.setAccessibleName(texts.CAPABILITIES_TITLE)
        text.setTabChangesFocus(True)
        box.addWidget(text, 1)
        foot = QHBoxLayout()
        foot.addWidget(button(texts.RECHECK, lambda: (dialog.accept(), self.discover(refresh=True)), None,
                              texts.CAPABILITIES_AGAIN_TIP, icon='refresh'))
        foot.addStretch()
        close = button(core_texts.CLOSE, dialog.reject)
        close.setDefault(True)
        foot.addWidget(close)
        box.addLayout(foot)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()
        return dialog

    # ----- form -----
    @staticmethod
    def _shown(value: str) -> str:
        """A saved or built-in choice as the boxes show it (only "Preserve" has another name in Spanish)."""
        return texts.PRESERVE if value == logic.PRESERVE else value

    @staticmethod
    def _kept(text: str) -> str:
        """What the person typed or picked as the code knows it: "Preserve" (either language) → ``logic.PRESERVE``."""
        return logic.PRESERVE if text.strip().casefold() in (logic.PRESERVE.casefold(), texts.PRESERVE.casefold()) else text

    @staticmethod
    def _select(combo: QComboBox, key: str):
        """Pick the item whose key (the English name kept as item data) is ``key``."""
        index = combo.findData(key)
        if index >= 0:
            combo.setCurrentIndex(index)

    def choice(self) -> logic.Choice:
        return logic.Choice(preset=self.preset.currentData() or '', encoder=self.encoder.currentText(),
                            muxer=self.muxer.currentText(), extension=self.extension.text(),
                            rate=self._kept(self.rate.currentText()), channels=self._kept(self.channels.currentText()),
                            bits=self._kept(self.bits.currentText()), mode=self.mode.currentData() or '',
                            amount=self.amount.text())

    def _apply_preset(self, *_):
        preset = self.preset.currentData() or ''
        self._filling = True
        if preset != logic.ADVANCED and preset:
            encoder, muxer, extension = logic.preset_format(preset, self._kept(self.bits.currentText()))
            self.encoder.setCurrentText(encoder)
            self.muxer.setCurrentText(muxer)
            self.extension.setText(extension)
        self._fill_modes()
        self._filling = False
        self._form_changed()

    def _rate_key(self) -> str:
        return logic.rate_key(self.preset.currentData() or '', self.encoder.currentText())

    def _fill_modes(self):
        """The rate controls of the encoder, with the one (and its number) last used for this format."""
        encoder = self.encoder.currentText()
        self.mode.clear()
        for mode in logic.modes_for(encoder):
            self.mode.addItem(texts.MODE_NAMES.get(mode, mode), mode)
        wanted, amount = logic.rate_for(self.rates, self._rate_key(), encoder)
        self._select(self.mode, wanted)
        self.amount.setText(amount)

    def _mode_changed(self, *_):
        """Each rate control has its own number: 320 kbps is no quality value."""
        _mode, amount = logic.rate_for(self.rates, self._rate_key(), self.encoder.currentText(),
                                       self.mode.currentData() or '')
        self.amount.setText(amount)
        self._form_changed()

    def _encoder_changed(self, *_):
        self._filling = True
        self._fill_modes()
        self._filling = False
        self._form_changed()

    def _form_changed(self, *_):
        if self._filling:
            return
        if self.preset.currentData() in logic.PCM_PRESETS:
            self._filling = True
            self.encoder.setCurrentText(logic.preset_format(self.preset.currentData(),
                                                            self._kept(self.bits.currentText()))[0])
            self._filling = False
        choice = self.choice()
        note = logic.note_for(choice)
        self.note.setText(note)
        set_role(self.note, 'dim')
        self.note.setVisible(bool(note))
        if self.engine is not None:
            if self.mode.count() > 1 and choice.preset != logic.CAR:
                numbers = {} if choice.mode == logic.DEFAULT else {choice.mode: choice.amount}
                self.rates[self._rate_key()] = {**(self.rates.get(self._rate_key()) or {}), 'mode': choice.mode, **numbers}
            logic.save_options(rates=self.rates, keep_folders=self.keep_folders.isChecked(),
                               **{key: getattr(choice, key) for key in logic.DEFAULTS if key != 'keep_folders'})
        self._set_enabled()

    def _keep_folders_changed(self, on):
        logic.save_options(keep_folders=on)
        self._update_start_text()

    def _set_enabled(self):
        ready = self.engine is not None and not self._busy
        advanced = self.preset.currentData() == logic.ADVANCED
        pcm = self.preset.currentData() in logic.PCM_PRESETS
        car = self.preset.currentData() == logic.CAR
        modes = self.mode.count() > 1 and not car
        self.form.setEnabled(ready)
        for widget in (self.encoder, self.muxer, self.extension):
            widget.setEnabled(advanced)
        self.bits.setEnabled(pcm)
        self.mode.setEnabled(self.mode.count() > 1)
        self.amount.setEnabled(self.mode.currentData() != logic.DEFAULT)
        # Only what applies is shown (UX-15): MP3 shows rate control (and the number when it is not the default),
        # FLAC and WAV do not; PCM bit depth only for WAV/AIFF; the encoder fields only for Advanced; nothing for Car.
        self.advanced.setVisible(advanced)
        self.fields['bits'][0].setVisible(pcm)
        self.fields['mode'][0].setVisible(modes)
        self.fields['amount'][0].setVisible(modes and self.mode.currentData() != logic.DEFAULT)
        for key in ('rate', 'channels'):
            self.fields[key][0].setVisible(not car)
        self.fields['amount'][1].setText(logic.amount_label(self.encoder.currentText(), self.mode.currentData() or ''))
        self.amount.setAccessibleName(self.fields['amount'][1].text())
        self.recheck_button.setVisible(self.engine is None and not self._busy)
        self.start_button.setEnabled(ready and bool(self.items))
        self.beside_button.setEnabled(ready and bool(self.items))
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
        """The main button says what it will do: "Convert 3 files", "Convert 1 selected file" (redesign step 6)."""
        count = len(self._to_convert()) if self.items else 0
        words = texts.CONVERT_SELECTED if self._selected_rows() else texts.CONVERT_COUNT
        self.start_button.setText(words.format(count=count) if count else texts.CONVERT)
        self.buttons.fit()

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
            self._say(busy_note(texts.TOOL_NAME))
            return
        extensions = ' '.join('*' + e for e in sorted(logic.MEDIA_EXTENSIONS))
        files, _ = QFileDialog.getOpenFileNames(self, texts.ADD_FILES_TITLE, '',
                                                texts.MEDIA_FILTER.format(extensions=extensions))
        if files:
            self.load(files)

    def add_folder(self):
        if self._busy:
            self._say(busy_note(texts.TOOL_NAME))
            return
        folder = QFileDialog.getExistingDirectory(self, texts.ADD_FOLDER_TITLE)
        if folder:
            self.load([folder])

    def load(self, paths) -> str | None:
        """Add files and folders (inspected in the background). Returns None, or why nothing is added (busy)."""
        if self._busy:
            note = busy_note(texts.TOOL_NAME)
            self._say(note)
            return note
        known = media.Places((i.path, True) for i in self.items)

        def work(job):
            folder_of = {}
            files, skipped = logic.collect(paths, folder_of=folder_of)
            fresh = [f for f in files if f not in known]
            items, failed = logic.inspect_many(
                fresh, cancel=job.token,
                report=lambda done, total: job.report(done / max(1, total) * 100,
                                                      texts.INSPECTED.format(done=done, total=total)))
            job.report(100, texts.ADDED_FILES.format(count=len(items)))
            return group_by_folder(folder_of, items, lambda item: item.path), skipped + failed, len(files) - len(fresh)

        self.job = self.ctx.jobs.submit(texts.JOB_INSPECT.format(count=len(paths)), 'Convert', work,
                                        on_done=self._loaded)
        self._set_busy(True)
        self._say(core_texts.INTAKE_READING)
        return None

    def _say(self, text: str, error: bool = False):
        self.status.setText(text)
        set_role(self.status, 'error' if error else 'dim')

    def _loaded(self, result):
        self._set_busy(False)
        if result is None:
            self._say(not_added(self.job), error=self.job is not None and self.job.state != jobs.CANCELLED)
            return
        groups, skipped, already = result
        added = sum(len(found) for _folder, found in groups)
        for folder, found in groups:
            group = self.table.group_for(folder) if folder else None
            for item in found:
                item.folder = folder
                self.items.append(item)
                song = self.table.add_song([item.path.name, self._stream_text(item), texts.STATUS_READY], item, group)
                song.setToolTip(0, str(item.path))
        self._set_enabled()
        self._say(intake_note(added, already, len(skipped)) + texts.IN_LIST.format(count=len(self.items)),
                  error=not added and bool(skipped))
        show_skipped(self, skipped)

    @staticmethod
    def _stream_text(item):
        chosen = next((n for n, s in enumerate(item.streams, 1) if s['index'] == item.stream_index), 1)
        several = len(item.streams) > 1
        extra = texts.STREAM_MORE.format(count=len(item.streams) - 1) if several else ''
        return logic.describe(item.streams[chosen - 1], chosen if several else None) + extra

    @staticmethod
    def _stream_names(item) -> list[str]:
        """Each audio stream of a file for the choice above the format: with its number when there are several."""
        several = len(item.streams) > 1
        return [logic.describe(stream, number if several else None) for number, stream in enumerate(item.streams, 1)]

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
        for name, stream in zip(self._stream_names(item), item.streams):
            self.stream_box.addItem(name, stream['index'])
        self.stream_box.setCurrentIndex(max(0, self.stream_box.findData(item.stream_index)))

    def _stream_chosen(self, index):
        rows = self._selected_rows()
        if len(rows) == 1 and index >= 0:
            item = self.items[rows[0]]
            item.stream_index = self.stream_box.itemData(index)
            self._song(rows[0]).setText(1, self._stream_text(item))

    @shifts
    def remove_selected(self):
        if self._busy:                              # the Delete key: the button is dimmed too
            return
        gone = self.table.selected_payloads()
        self.table.remove_payloads(gone)
        ids = {id(item) for item in gone}
        self.items = [item for item in self.items if id(item) not in ids]
        self._set_enabled()

    @shifts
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
        count = texts.COUNT_SUFFIX.format(count=len(paths)) if paths else ''
        self.buttons.say(self.send_button, (texts.SEND_SELECTED if selection else texts.SEND_ALL) + count)
        self.send_button.setEnabled(bool(paths))
        self.play_button.setEnabled(bool(paths))

    def _context_menu(self, point):
        hit = self.table.itemAt(point)
        shown = [] if hit is None else hit.songs() if isinstance(hit, GroupItem) else [hit]
        menu = QMenu(self)
        if any(song.payload.output for song in shown):      # only a finished song can be played
            play = QAction(texts.PLAY_MENU, menu)
            play.triggered.connect(lambda: self.play_outputs(True))
            menu.addAction(play)
            queue = QAction(texts.ADD_TO_QUEUE, menu)
            queue.triggered.connect(lambda: self.play_outputs(False))
            menu.addAction(queue)
            add_send_menu(menu, self.ctx.bus, 'converter', self.send_selected)
        if hit is not None and not isinstance(hit, GroupItem):
            add_details_action(menu, lambda: self.show_row_details(hit))
        self.buttons.add_lines(menu, without=(self.play_button, self.send_button))      # "Minimal"
        if not menu.isEmpty():
            menu.exec(self.table.viewport().mapToGlobal(point))

    def show_row_details(self, song=None):
        """The Details window of a file's row (the current row when none is given): its whole status (a long
        ffmpeg error or warning), where the result went and the notes about it, without hovering."""
        song = self.table.currentItem() if song is None else song
        if song is None or isinstance(song, GroupItem):
            return None
        item = song.payload
        lines = [tree_item_text(song, texts.COLUMNS)]
        if item.output:
            lines.append(texts.DETAILS_SAVED_AS.format(path=item.output))
        if item.notices:
            lines.append(texts.DETAILS_NOTES + '\n' + '\n'.join(item.notices))
        return show_details(self, texts.DETAILS_TITLE, f'{item.path.name}: {song.text(2)}', '\n\n'.join(lines))

    def play_outputs(self, now: bool = True):
        """Play (or only queue) the converted files of the selected rows, or all converted files in the list."""
        paths, _selection = self.result_paths(existing=False)       # the Bus names the ones moved or deleted
        if not paths:
            self._say(texts.NOTHING_TO_PLAY)
            return
        self._say(play_note(paths, self.ctx.bus.play_files(paths, now=now), now=now))

    def send_selected(self, target: str):
        """Hand the finished files of the selected rows to another tool."""
        rows = [self.items[row] for row in self._selected_rows()]
        self._say(send_files(self.ctx.bus, target, [item.output for item in rows if item.output]))

    def _reveal(self, song, _column=0):
        if isinstance(song, GroupItem):
            return                                  # a folder row opens and closes
        show_file(song.payload.output or song.payload.path, self)

    # ----- converting -----
    def start(self, beside: bool = False):
        """Convert into "Converted"; ``beside`` ("Convert next to originals", after a question): into each file's own
        folder, the selected files or every file (a file converted into "Converted" before still counts)."""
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
            self._say(texts.CHECK_SETTING, error=True)
            return
        except MultitoolError as error:
            QMessageBox.warning(self, texts.CHECK_SETTINGS_TITLE, str(error))
            return
        rows = self._to_convert(settings)   # nothing selected: every file not yet converted with exactly these settings
        if beside:
            rows = self._selected_rows() or list(range(len(self.items)))
        if not rows:
            self._say(texts.ALL_CONVERTED)
            return
        items = [self.items[r] for r in rows]
        if beside:
            paths = [item.path for item in items]
            same = sum(replaces_source(p, settings.extension) for p, count in Counter(paths).items() if count == 1)
            question = (texts.CONVERT_BESIDE_CONFIRM.format(count=len(items))
                        + (texts.CONVERT_BESIDE_REPLACES.format(count=same) if same else '') + texts.CONVERT_BESIDE_ASK)
            if not confirm(self, texts.CONVERT_BESIDE_TITLE, question):
                return
        guard = self.ctx.guard()
        keep_folders = self.keep_folders.isChecked()
        engine = self.engine
        relay = self.relay

        def work(job):
            def status(index, text):
                relay.status.emit(rows[index], text)
                if text.startswith((texts.STATUS_CONVERTING, texts.STATUS_DONE)):
                    job.report(message=texts.JOB_PROGRESS.format(number=index + 1, total=len(items),
                                                                 name=items[index].path.name))
            outputs = logic.convert_many(items, settings, guard, engine=engine, cancel=job.token, on_status=status,
                                         on_output=lambda index, path: relay.output.emit(
                                             (items[index], settings, keep_folders), path),
                                         progress=lambda p: job.report(p), log=job.log, beside=beside,
                                         keep_folders=keep_folders)
            done = sum(1 for o in outputs if o)
            job.report(100, texts.JOB_DONE.format(done=done, total=len(items)))
            return list(zip(rows, outputs))

        for row in rows:
            self._song(row).setText(2, texts.STATUS_WAITING)
            self._song(row).setForeground(2, QColor(theme.LIST_TEXT))
            self._song(row).setData(STATUS, PROGRESS_ROLE, 0)
            self._song(row).setData(STATUS, STATUS_ROLE, None)
        self.running = items
        self.job = self.ctx.jobs.submit(texts.JOB_CONVERT.format(count=len(items), extension=settings.extension.upper()), 'Convert',
                                        work, on_done=lambda result: self._converted(result, beside))
        self._set_busy(True)
        self._say(texts.CONVERTING_FILES.format(count=len(items)))

    @staticmethod
    def _progress(text: str, before):
        """A row's bar from its status: 0 while waiting, the percent while converting (kept while ffmpeg cannot say),
        none once the file is done, failed or cancelled."""
        if text == texts.STATUS_WAITING:
            return 0
        if text.startswith(texts.STATUS_CONVERTING):
            number = text.removeprefix(texts.STATUS_CONVERTING).strip().rstrip('%')
            return float(number) if number.replace('.', '', 1).isdigit() else (before or 0)
        return None

    @staticmethod
    def _kind(text: str) -> str | None:
        """A row's status look (``core.widgets.STATUS_LOOKS``): an icon and its colour beside the words."""
        if text.startswith(texts.STATUS_FAILED):
            return 'failed'
        if text.startswith(texts.STATUS_WARNING):
            return 'warning'
        if text.startswith(texts.STATUS_DONE):
            return 'done'
        return None

    def _already_made(self, item, settings) -> bool:
        if item.folder is not None and item.made_folders != self.keep_folders.isChecked():
            return False                            # it would go to another folder now
        return item.made_with == settings and item.output is not None and item.output.is_file()

    def _output_made(self, made, path):
        """A file finished (even if Cancel comes later): its row can Play, Send and Show it from now on."""
        item, item.made_with, item.made_folders = made
        item.output = path
        if not self._refresh.isActive():
            self._refresh.start()

    def _refresh_buttons(self):
        self._update_result_buttons()
        self._update_start_text()

    def _row_status(self, row, text):
        if 0 <= row < len(self.items):
            song = self._song(row)
            song.setText(2, text)
            song.setToolTip(2, text)
            song.setData(STATUS, PROGRESS_ROLE, self._progress(text, song.data(STATUS, PROGRESS_ROLE)))
            song.setData(STATUS, STATUS_ROLE, self._kind(text))
            if text.startswith(texts.STATUS_FAILED):
                song.setForeground(2, QColor(theme.ERROR))
            elif text.startswith(texts.STATUS_WARNING):
                song.setForeground(2, QColor(theme.WARNING))

    def _converted(self, result, beside: bool = False):
        self._set_busy(False)
        if result is None:
            self._stopped()
            return
        made = sum(1 for _row, output in result if output)
        failed = len(result) - made
        self._update_result_buttons()
        if beside:
            replaced = sum(1 for row, output in result if output and output == safety.resolve(self.items[row].path))
            text = (texts.CONVERTED_BESIDE.format(count=made)
                    + (texts.CONVERTED_REPLACED.format(count=replaced, folder=safety.ORIGINALS) if replaced else ''))
        else:
            text = texts.CONVERTED_INTO.format(count=made, folder=safety.CONVERTED)
        self._say(text + (texts.CONVERTED_FAILED.format(count=failed) if failed else ''), error=bool(failed and not made))

    def _stopped(self):
        """After Cancel (or a failure of the whole job): say how each file of the run ended. Files that were
        finished keep their output, so their rows still Play, Send and Show them (UX-03)."""
        saved = failed = not_done = 0
        for item in getattr(self, 'running', []):
            song = self.table.song_for(item)
            text = song.text(2) if song is not None else ''
            if text.startswith((texts.STATUS_DONE, texts.STATUS_WARNING)):
                saved += 1
            elif text.startswith(texts.STATUS_FAILED):
                failed += 1
            else:
                not_done += 1
                if song is not None:
                    song.setText(2, texts.STATUS_NOT_CONVERTED if text == texts.STATUS_WAITING else texts.STATUS_CANCELLED)
                    song.setToolTip(2, song.text(2))
                    song.setData(STATUS, PROGRESS_ROLE, None)
        self._update_result_buttons()
        cancelled = self.job is not None and self.job.state == 'Cancelled'
        reason = texts.STOPPED_CANCELLED if cancelled else texts.STOPPED_WITH.format(
            reason=(self.job.error if self.job else '') or texts.STOPPED_FAILED)
        self._say(texts.STOPPED_SUMMARY.format(reason=reason, saved=saved, failed=failed, not_done=not_done),
                  error=not cancelled)

    def cancel(self):
        if self.job is not None:
            self.job.cancel()

    def open_results_folder(self):
        """The folder the newest converted file in the list really went to (also after the output folder was changed
        in Settings, UX-17), or the current output's "Converted" folder when there is none. With several album folders:
        the folder they are all in."""
        made = [item.output.parent for item in self.items if item.output is not None and item.output.is_file()]
        if not made:
            open_folder(self.ctx.guard().folder(safety.CONVERTED), self)
            return
        top = next((folder for folder in (made[-1], *made[-1].parents) if folder.name == safety.CONVERTED), None)
        together = [folder for folder in made if top is not None and folder.is_relative_to(top)]
        open_folder(Path(os.path.commonpath(together)) if together else made[-1], self)

    def send_to_library(self):
        """Send the converted files shown in the list (the selected rows', or all) to Library & Tags."""
        files, _selection = self.result_paths()
        if files:
            refusal = self.ctx.bus.send('library', files)
            if refusal:
                self._say(refusal, error=True)
