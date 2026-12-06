"""Player tab: a list of songs to play, with play/pause, previous/next, seek, volume, shuffle and repeat.

Playing only reads files. The sound engine (``output``, which loads Qt Multimedia) is imported on the
first Play, so the Player costs nothing at start-up. The page never waits for sound: decoding and
output run on their own threads, and what happens arrives here as signals.
"""
from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QImage, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
                               QSlider, QStyle, QTableWidget, QTableWidgetItem, QToolTip, QVBoxLayout, QWidget)

from core import icons, media, tags, theme
from core.toolkit import Context
from core.widgets import EmptyHint, add_shortcut, button, label, page, set_role

from . import logic
from .eq_ui import EqPanel

COLUMNS = ['', 'Title', 'Artist', 'Album', 'Length']
MARK, TITLE, ARTIST, ALBUM, LENGTH = range(len(COLUMNS))
SKIP_SECONDS = 5
RESTART_AFTER = 3.0                 # Previous restarts the song when it has played longer than this
COVER_SIZE = 96
NO_SONGS = 'Add songs to the list first.'


def icon(name: str, colour: str = theme.TEXT, size: int = 20) -> QIcon:
    """A transport icon drawn in code (core.icons), in one colour; greyed when disabled."""
    result = QIcon()
    result.addPixmap(icons.line_icon(name, colour, size), QIcon.Mode.Normal)
    result.addPixmap(icons.line_icon(name, theme.PALETTE['faint'], size), QIcon.Mode.Disabled)
    return result


class SeekSlider(QSlider):
    """A seek bar: a click jumps there, dragging moves, and hovering shows the time you would jump to.
    Positions are milliseconds. ``sought(ms)`` is emitted when the mouse is let go."""
    sought = Signal(int)

    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)         # Left/Right belong to the page (5 seconds)
        self.setRange(0, 0)

    def _value_at(self, x: float) -> int:
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), int(x), max(1, self.width()))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.maximum() > 0:
            self.setSliderDown(True)
            self.setSliderPosition(self._value_at(event.position().x()))
            event.accept()

    def mouseMoveEvent(self, event):
        if self.maximum() <= 0:
            return
        at = self._value_at(event.position().x())
        if self.isSliderDown():
            self.setSliderPosition(at)
        QToolTip.showText(event.globalPosition().toPoint(), logic.time_text(at / 1000), self)

    def mouseReleaseEvent(self, event):
        if self.isSliderDown():
            self.setSliderDown(False)
            self.sought.emit(self.sliderPosition())
            event.accept()


class _Relay(QObject):
    cover = Signal(object, object)          # the song, the picture bytes (or None)


class PlayerTab(QWidget):
    def __init__(self, ctx: Context):
        super().__init__()
        page(self)
        self.ctx = ctx
        self.queue = logic.Queue()
        self.audio = None                   # AudioOutput, created on the first Play
        self.state = 'stopped'
        self._failures = 0                  # songs in a row that could not be played
        self._failed: dict[int, str] = {}   # id(song) -> why it could not be played
        self._volume_timer = QTimer(self)
        self._volume_timer.setSingleShot(True)
        self._volume_timer.setInterval(400)
        self._volume_timer.timeout.connect(self._save_volume)
        self._eq_timer = QTimer(self)
        self._eq_timer.setSingleShot(True)
        self._eq_timer.setInterval(400)
        self._eq_timer.timeout.connect(self._save_eq)
        self.relay = _Relay()
        self.relay.cover.connect(self._show_cover)
        saved = logic.options()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 8, 28, 16)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.add_files_button = button('Add files…', self.add_files)
        add_shortcut(self, 'Ctrl+O', self.add_files, shown_on=self.add_files_button)
        top.addWidget(self.add_files_button)
        self.add_folder_button = button('Add folder…', self.add_folder)
        top.addWidget(self.add_folder_button)
        self.remove_button = button('Remove', self.remove_selected, 'ghost', 'Take the selected songs off the list.')
        top.addWidget(self.remove_button)
        self.clear_button = button('Clear', self.clear_list, 'ghost', 'Empty the list and stop. Nothing is deleted.')
        top.addWidget(self.clear_button)
        top.addStretch()
        layout.addLayout(top)

        # now playing
        now = QHBoxLayout()
        now.setSpacing(16)
        self.cover = QLabel()
        self.cover.setFixedSize(COVER_SIZE, COVER_SIZE)
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover.setProperty('role', 'panel')
        self.cover.setAccessibleName('Cover of the song playing')
        now.addWidget(self.cover)
        words = QVBoxLayout()
        words.setSpacing(2)
        self.title_label = label('Nothing playing', 'title')
        self.title_label.setAccessibleName('Song playing')
        self.title_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        words.addStretch()
        words.addWidget(self.title_label)
        self.detail_label = label('', 'dim')
        self.detail_label.setAccessibleName('Artist and album')
        words.addWidget(self.detail_label)
        words.addStretch()
        now.addLayout(words, 1)
        self.edit_button = button('Edit tags', self.edit_tags, 'ghost',
                                  'Open this song in Library & Tags to change its tags or cover.')
        now.addWidget(self.edit_button, 0, Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(now)

        # transport
        transport = QHBoxLayout()
        transport.setSpacing(4)
        self.shuffle_button = self._icon_button('shuffle', 'Shuffle', self.toggle_shuffle)
        self.previous_button = self._icon_button('previous', 'Previous song', self.previous)
        self.play_button = button('', self.toggle_play, 'primary')
        self.play_button.setFixedWidth(56)
        self.play_button.setIconSize(QSize(20, 20))
        self.play_button.setAccessibleName('Play')
        self.next_button = self._icon_button('next', 'Next song', self.next)
        self.repeat_button = self._icon_button('repeat', 'Repeat', self.cycle_repeat)
        transport.addStretch()
        for widget in (self.shuffle_button, self.previous_button, self.play_button, self.next_button,
                       self.repeat_button):
            transport.addWidget(widget)
        transport.addStretch()
        self.volume_icon = QLabel()
        self.volume_icon.setPixmap(icons.line_icon('speaker', theme.DIM, 18))
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setFixedWidth(110)
        self.volume_slider.setAccessibleName('Volume')
        self.volume_slider.setToolTip('Volume of the Player. Your computer\'s own volume still applies.')
        self.volume_slider.setValue(saved['volume'])
        self.volume_slider.valueChanged.connect(self._volume_changed)
        transport.addWidget(self.volume_icon)
        transport.addWidget(self.volume_slider)
        layout.addLayout(transport)

        # seek bar
        seek = QHBoxLayout()
        seek.setSpacing(10)
        self.elapsed_label = label('0:00', 'dim')
        self.elapsed_label.setMinimumWidth(52)
        self.elapsed_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.elapsed_label.setAccessibleName('Time played')
        self.seek_slider = SeekSlider()
        self.seek_slider.setAccessibleName('Position in the song')
        self.seek_slider.sliderMoved.connect(lambda ms: self.elapsed_label.setText(logic.time_text(ms / 1000)))
        self.seek_slider.sought.connect(lambda ms: self.seek(ms / 1000))
        self.total_label = label('', 'dim')
        self.total_label.setMinimumWidth(52)
        self.total_label.setAccessibleName('Length of the song')
        seek.addWidget(self.elapsed_label)
        seek.addWidget(self.seek_slider, 1)
        seek.addWidget(self.total_label)
        layout.addLayout(seek)

        # equalizer
        remembered = logic.eq_options()
        self.eq_panel = EqPanel(remembered['gains'], remembered['on'])
        self.eq_panel.changed.connect(self._eq_changed)
        layout.addWidget(self.eq_panel)

        # the list
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setAccessibleName('Songs to play')
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        from core.widgets import style_table
        style_table(self.table)
        self.table.setColumnWidth(MARK, 34)
        self.table.setColumnWidth(TITLE, 320)
        self.table.setColumnWidth(ARTIST, 200)
        self.table.setColumnWidth(LENGTH, 80)
        self.table.horizontalHeader().setSectionResizeMode(ALBUM, QHeaderView.ResizeMode.Stretch)
        self.table.setMinimumHeight(40)             # the list gives way when the equalizer is open on a small window
        self.table.setIconSize(QSize(14, 14))
        self.table.doubleClicked.connect(lambda index: self.play_row(index.row()))
        EmptyHint(self.table, 'Add songs to play them — or drop them on this window.')
        layout.addWidget(self.table, 1)

        self.status = label('', 'dim')
        layout.addWidget(self.status)

        add_shortcut(self, 'Space', self.toggle_play)
        add_shortcut(self, 'Left', lambda: self.skip(-SKIP_SECONDS))
        add_shortcut(self, 'Right', lambda: self.skip(SKIP_SECONDS))
        add_shortcut(self, 'Delete', self.remove_selected)

        self.queue.set_shuffle(saved['shuffle'])
        self.queue.set_repeat(saved['repeat'])
        self._update_buttons()

    # ----- small builders -----
    def _icon_button(self, name, text, slot):
        widget = button('', slot, 'icon', text)
        widget.setAccessibleName(text)
        widget.setIconSize(QSize(20, 20))
        widget.setProperty('icon_name', name)
        widget.setIcon(icon(name, theme.DIM))
        return widget

    def _say(self, text: str, error: bool = False):
        self.status.setText(text)
        set_role(self.status, 'error' if error else 'dim')

    # ----- adding songs -----
    def accept_files(self, paths):
        self.load(paths)

    def add_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, 'Add songs', '',
            'Audio and video files (' + ' '.join('*' + e for e in sorted(media.MEDIA_EXTENSIONS)) + ');;All files (*.*)')
        if files:
            self.load(files)

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, 'Add the songs in this folder (and subfolders)')
        if folder:
            self.load([folder])

    def play_files(self, paths, now: bool = True):
        """From another tool's Play / Add to queue button (through the Bus). ``now``: the songs go
        right after the one playing and the first one starts; otherwise they join the end of the list."""
        self.load(paths, play_now=now)

    def load(self, paths, play_now: bool = False):
        """Read the songs in the background, then put them in the list (at the end, or, with
        ``play_now``, right after the playing song, and start the first of them)."""
        self._say('Reading songs…')
        self.ctx.jobs.submit(f'Add {len(paths)} item(s) to the Player', 'Player',
                             lambda job: logic.load_many(paths, job.token),
                             on_done=lambda found: self._loaded(found, play_now),
                             on_failed=lambda error: self._say(str(error), error=True), ask_before_close=False)

    def _loaded(self, found, play_now: bool = False):
        if found is None:
            return
        tracks, notes = found
        if play_now and tracks:
            self.queue.play_next(tracks)
        else:
            self.queue.add(tracks)
        self._refill()
        if play_now and tracks:
            self.play_row(next(i for i, t in enumerate(self.queue.tracks) if t is tracks[0]))
        if tracks:
            self._say(f'Added {len(tracks)} song{"" if len(tracks) == 1 else "s"}.'
                      + (f' Not added: {"; ".join(notes[:3])}' if notes else ''), error=bool(notes))
        else:
            self._say('Nothing to play was found. ' + '; '.join(notes[:3]), error=True)

    # ----- the list -----
    def _refill(self):
        """Redraw the whole list from the queue."""
        tracks = self.queue.tracks
        self.table.setRowCount(len(tracks))
        for row, track in enumerate(tracks):
            cells = [track.title, track.artist, track.album, logic.time_text(track.length)]
            self._cell(row, MARK, '')
            for column, text in zip((TITLE, ARTIST, ALBUM, LENGTH), cells):
                self._cell(row, column, text)
            self.table.item(row, TITLE).setToolTip(str(track.path))
            self._mark_row(row, track)
        self._update_buttons()

    def _cell(self, row, column, text):
        item = self.table.item(row, column)
        if item is None:
            item = QTableWidgetItem()
            self.table.setItem(row, column, item)
        item.setText(text)
        return item

    def _mark_row(self, row, track):
        playing = track is self.queue.current
        mark = self.table.item(row, MARK)
        mark.setIcon(icon('play', theme.PRIMARY, 14) if playing else QIcon())
        why = self._failed.get(id(track))
        for column in range(TITLE, LENGTH + 1):
            cell = self.table.item(row, column)
            font = cell.font()
            font.setBold(playing)
            cell.setFont(font)
            cell.setForeground(QColor(theme.ERROR if why and column == TITLE else
                                      theme.DIM if column != TITLE and not playing else theme.TEXT))
        self.table.item(row, TITLE).setToolTip(why or str(track.path))

    def _mark_all(self):
        for row, track in enumerate(self.queue.tracks):
            self._mark_row(row, track)

    def _selected_rows(self) -> list[int]:
        return sorted({index.row() for index in self.table.selectionModel().selectedRows()})

    def remove_selected(self):
        rows = self._selected_rows()
        if not rows:
            return
        if self.queue.remove(rows):
            self._stop()
        self._refill()
        self._show_now_playing(None)

    def clear_list(self):
        self._stop()
        self.queue.clear()
        self._failed.clear()
        self._refill()
        self._show_now_playing(None)
        self._say('')

    # ----- playing -----
    def _ensure_output(self):
        """The sound engine, created on the first Play (it loads Qt Multimedia, so not at start-up)."""
        if self.audio is None:
            self.audio = self._create_output()
            self.audio.state_changed.connect(self._state_changed)
            self.audio.position_changed.connect(self._position_changed)
            self.audio.ended.connect(self._song_ended)
            self.audio.error.connect(self._error)
            self.audio.device_changed.connect(self._device_changed)
            self.audio.set_volume(self.volume_slider.value() / 100)
            self.audio.set_eq(*self.eq_panel.state())
            QApplication.instance().aboutToQuit.connect(self.shutdown)
        return self.audio

    def _create_output(self):
        from .output import AudioOutput
        return AudioOutput(self, log=self._engine_log)

    def _engine_log(self, text: str):
        """Notes from the sound thread (output changes, dropouts) for the app's log. Thread-safe: the log
        is shown through a Qt signal."""
        try:
            self.ctx.log(f'Player: {text}')
        except RuntimeError:                    # the window is closing
            pass

    def play_row(self, row: int):
        if 0 <= row < len(self.queue):
            self._failures = 0
            self.queue.select(row)
            self._start()

    def _start(self, start: float = 0.0):
        """Play the queue's current song from ``start`` seconds."""
        track = self.queue.current
        if track is None:
            return
        self._ensure_output().play(track.path, start)
        self._show_now_playing(track)
        self._position_changed(start)
        self._mark_all()
        self._update_buttons()

    def toggle_play(self):
        if not len(self.queue):
            self._say(NO_SONGS)
            return
        if self.state == 'playing':
            self.audio.pause()
        elif self.state == 'paused':
            self.audio.resume()
        elif self.queue.current is not None:
            self._failures = 0
            self._start()
        else:
            self._failures = 0
            if self.queue.next() is not None:
                self._start()

    def next(self):
        if not len(self.queue):
            return
        self._failures = 0
        if self.queue.next() is None:
            self._say('That was the last song.')
            return
        self._start()

    def previous(self):
        """Back to the start of the song if it has played a while, otherwise the song before."""
        if not len(self.queue):
            return
        self._failures = 0
        playing_a_while = self.audio is not None and self.audio.position > RESTART_AFTER
        if not (self.queue.current is not None and playing_a_while):
            self.queue.previous()               # at the very first song it stays: that song starts again
        self._start()

    def seek(self, seconds: float):
        track = self.queue.current
        if track is None or self.state not in ('playing', 'paused'):
            return
        if track.length:
            seconds = min(seconds, max(0.0, track.length - 0.5))
        self.audio.seek(max(0.0, seconds))
        self._position_changed(seconds)

    def skip(self, seconds: float):
        if self.audio is not None and self.state in ('playing', 'paused'):
            self.seek(self.audio.position + seconds)

    def _stop(self):
        if self.audio is not None:
            self.audio.stop()
        self._position_changed(0.0)

    # ----- what the engine tells us -----
    def _state_changed(self, state: str):
        self.state = state
        if state == 'playing':
            if self.status.text().startswith('Connecting'):
                self._say('')
        elif state == 'connecting':
            self._say('Connecting to the sound output…')
        self._update_buttons()

    def _device_changed(self, name: str):
        if self.state == 'connecting':
            self._say(f'Connecting to “{name}”…')

    def _position_changed(self, seconds: float):
        if not self.seek_slider.isSliderDown():
            self.seek_slider.setValue(int(seconds * 1000))
            self.elapsed_label.setText(logic.time_text(seconds) or '0:00')

    def _song_ended(self, path):
        track = self.queue.current
        if track is None or path != track.path:
            return                              # an older song's end, arriving just after Next was pressed
        self._failures = 0                      # a song played right to its end: the run of failures is over
        if self.queue.song_ended() is None:
            self._position_changed(0.0)
            self._say('')
            self._update_buttons()
            return
        self._start()

    def _error(self, message: str):
        self._say(message, error=True)
        self.ctx.log(f'Player: {message}')
        track = self.queue.current
        if track is None or not message.startswith(f'“{track.path.name}”'):
            return                              # the sound output or ffmpeg is the problem (skipping would not help),
                                                # or an older song's error arriving just after Next was pressed
        self._failed[id(track)] = message
        self._failures += 1
        self._mark_all()
        if self._failures >= len(self.queue) or self.queue.next() is None:
            return
        self._start()

    # ----- what is shown -----
    def _show_now_playing(self, track):
        if track is None:
            self.title_label.setText('Nothing playing')
            self.detail_label.setText('')
            self.cover.clear()
            self.total_label.setText('')
            self.seek_slider.setRange(0, 0)
            self.elapsed_label.setText('0:00')
        else:
            self.title_label.setText(track.title)
            self.detail_label.setText(' · '.join(part for part in (track.artist, track.album) if part))
            self.total_label.setText(logic.time_text(track.length))
            self.seek_slider.setRange(0, int((track.length or 0) * 1000))
            self.cover.clear()
            if track.has_cover:
                self._load_cover(track)
        self._update_buttons()

    def _load_cover(self, track):
        def work():
            try:
                found = tags.read_cover(track.path)
            except Exception:
                found = None
            try:
                self.relay.cover.emit(track, found[0] if found else None)
            except RuntimeError:                # the window closed meanwhile
                pass
        threading.Thread(target=work, name='player-cover', daemon=True).start()

    def _show_cover(self, track, data):
        if track is not self.queue.current:
            return
        image = QImage.fromData(data) if data else QImage()
        if image.isNull():
            self.cover.clear()
            return
        side = COVER_SIZE * self.devicePixelRatioF()
        pixmap = QPixmap.fromImage(image.scaled(int(side), int(side), Qt.AspectRatioMode.KeepAspectRatio,
                                                Qt.TransformationMode.SmoothTransformation))
        pixmap.setDevicePixelRatio(self.devicePixelRatioF())
        self.cover.setPixmap(pixmap)

    def _update_buttons(self):
        playing = self.state in ('playing', 'connecting')
        self.play_button.setIcon(icon('pause' if playing else 'play', theme.PALETTE['on_primary']))
        self.play_button.setAccessibleName('Pause' if playing else 'Play')
        self.play_button.setToolTip(('Pause' if playing else 'Play') + '\nShortcut: Space')
        has_songs = bool(len(self.queue))
        for widget in (self.play_button, self.previous_button, self.next_button, self.remove_button,
                       self.clear_button):
            widget.setEnabled(has_songs)
        self.edit_button.setEnabled(self.queue.current is not None)
        self.seek_slider.setEnabled(self.queue.current is not None and self.seek_slider.maximum() > 0)
        self._style_toggle(self.shuffle_button, self.queue.shuffle)
        self._style_toggle(self.repeat_button, self.queue.repeat != logic.REPEAT_OFF,
                           'repeat_one' if self.queue.repeat == logic.REPEAT_ONE else 'repeat')
        self.shuffle_button.setToolTip('Shuffle: ' + ('on' if self.queue.shuffle else 'off'))
        self.repeat_button.setToolTip({logic.REPEAT_OFF: 'Repeat: off', logic.REPEAT_ALL: 'Repeat: the whole list',
                                       logic.REPEAT_ONE: 'Repeat: this song'}[self.queue.repeat])
        self.shuffle_button.setAccessibleName('Shuffle, ' + ('on' if self.queue.shuffle else 'off'))
        self.repeat_button.setAccessibleName(
            {logic.REPEAT_OFF: 'Repeat, off', logic.REPEAT_ALL: 'Repeat, whole list',
             logic.REPEAT_ONE: 'Repeat, this song'}[self.queue.repeat])

    def _style_toggle(self, widget, on, name=None):
        widget.setIcon(icon(name or widget.property('icon_name'), theme.PRIMARY if on else theme.DIM))

    # ----- shuffle, repeat, volume -----
    def toggle_shuffle(self):
        self.queue.set_shuffle(not self.queue.shuffle)
        logic.save_options(shuffle=self.queue.shuffle)
        self._update_buttons()

    def cycle_repeat(self):
        modes = logic.REPEAT_MODES
        self.queue.set_repeat(modes[(modes.index(self.queue.repeat) + 1) % len(modes)])
        logic.save_options(repeat=self.queue.repeat)
        self._update_buttons()

    def _volume_changed(self, value: int):
        if self.audio is not None:
            self.audio.set_volume(value / 100)
        self._volume_timer.start()              # saved a moment after the slider stops moving

    def _save_volume(self):
        logic.save_options(volume=self.volume_slider.value())

    # ----- equalizer -----
    def _eq_changed(self, gains, on):
        if self.audio is not None:
            self.audio.set_eq(gains, on)
        self._eq_timer.start()                  # saved a moment after the sliders stop moving

    def _save_eq(self):
        logic.save_eq(self.eq_panel.on(), self.eq_panel.gains())

    # ----- other tools -----
    def edit_tags(self):
        track = self.queue.current
        if track is None:
            return
        if not Path(track.path).is_file():
            self._say(f'“{track.path.name}” is not there any more.', error=True)
            return
        self.ctx.bus.send('library', [track.path])

    # ----- closing -----
    def shutdown(self):
        """Stop the sound and end ffmpeg (the window calls this when it closes)."""
        self._volume_timer.stop()
        self._eq_timer.stop()
        self._save_volume()
        self._save_eq()
        if self.audio is not None:
            self.audio.close()

    def closeEvent(self, event):
        self.shutdown()
        super().closeEvent(event)
