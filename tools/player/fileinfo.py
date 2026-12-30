"""File info (v.8.25.0): the technical side of one song, in a window of its own: right-click → File info, or Ctrl+I.

``facts`` turns what ffprobe says into words (no window needed); ``FileInfo`` shows them. The file is read on a helper thread, so a
slow disk never holds the Player up, and it is only read.
"""
from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QDialog, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout

from core import media, texts as core_texts
from core.widgets import button, keep_until_closed, label

from . import logic, texts

KEYS = 'Ctrl+I'
CODECS = {'mp3': 'MP3', 'aac': 'AAC', 'alac': 'ALAC (Apple Lossless)', 'flac': 'FLAC', 'opus': 'Opus', 'vorbis': 'Vorbis',
          'wavpack': 'WavPack', 'ape': "Monkey's Audio", 'wmav2': 'WMA', 'wmalossless': 'WMA Lossless', 'ac3': 'Dolby Digital (AC-3)',
          'eac3': 'Dolby Digital Plus (E-AC-3)'}
LOSSLESS = {'alac', 'flac', 'wavpack', 'ape', 'wmalossless', 'tta', 'tak', 'truehd', 'mlp'}
CONTAINERS = {'mov': 'MPEG-4', 'ogg': 'Ogg', 'matroska': 'Matroska', 'asf': 'Windows Media', 'aiff': 'AIFF', 'mpegts': 'MPEG-TS'}
PICTURES = {'mjpeg': 'JPEG', 'png': 'PNG', 'bmp': 'BMP', 'gif': 'GIF', 'webp': 'WebP'}
Facts = list[tuple[str, list[tuple[str, str]]]]         # (heading, [(what, value)])


def _number(value) -> float:
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return 0.0


def _tag(part: dict, name: str) -> str:
    return next((str(value) for key, value in (part.get('tags') or {}).items() if key.lower() == name), '')


def size_text(count: int) -> str:
    big = f'{count / 1048576:.1f} MB' if count >= 1048576 else f'{max(1, round(count / 1024))} KB'
    return texts.INFO_SIZE_VALUE.format(size=big, count=f'{count:,}')


def codec_text(stream: dict) -> str:
    codec = stream.get('codec_name') or ''
    name = CODECS.get(codec) or ('PCM' if codec.startswith('pcm_') else codec.upper())
    profile = str(stream.get('profile') or '')
    return f'{name} ({profile})' if codec == 'aac' and profile and profile != 'unknown' else name


def lossless(stream: dict) -> bool:
    codec = stream.get('codec_name') or ''
    return codec in LOSSLESS or codec.startswith('pcm_')


def bitrate_text(info: dict, stream: dict) -> str:
    """The sound's own bit rate; where the file does not state it (FLAC, Ogg), the whole file's, as "about"."""
    own, whole = _number(stream.get('bit_rate')), _number((info.get('format') or {}).get('bit_rate'))
    if own:
        return texts.INFO_KBPS.format(count=round(own / 1000))
    return texts.INFO_KBPS_ABOUT.format(count=round(whole / 1000)) if whole else ''


def channels_text(stream: dict) -> str:
    count = int(_number(stream.get('channels')))
    return {1: texts.INFO_MONO, 2: texts.INFO_STEREO}.get(count) or str(stream.get('channel_layout') or count or '')


def facts(path: Path, info: dict) -> Facts:
    """What there is to say about the file; a value nobody knows is left out."""
    stat = path.stat()
    form = info.get('format') or {}
    kind, container = path.suffix.lstrip('.').upper(), CONTAINERS.get(str(form.get('format_name') or '').split(',')[0], '')
    file = [(texts.INFO_NAME, path.name), (texts.INFO_FOLDER, str(path.parent)),
            (texts.INFO_TYPE, f'{kind} ({container})' if container and kind and container.upper() != kind else kind or container),
            (texts.INFO_SIZE, size_text(stat.st_size)),
            (texts.INFO_CHANGED, datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M'))]
    groups = [(texts.INFO_FILE, file)]
    streams = media.audio_streams(info)
    if streams:
        stream = streams[0]
        rate = _number(stream.get('sample_rate'))
        depth = int(_number(stream.get('bits_per_raw_sample')) or _number(stream.get('bits_per_sample')))
        exact = lossless(stream)
        groups.append((texts.INFO_SOUND, [
            (texts.INFO_CODEC, codec_text(stream)), (texts.INFO_QUALITY, texts.INFO_LOSSLESS if exact else texts.INFO_LOSSY),
            (texts.INFO_BITRATE, bitrate_text(info, stream)),
            (texts.INFO_SAMPLE_RATE, f'{rate / 1000:g} kHz' if rate else ''),
            (texts.INFO_BIT_DEPTH, texts.INFO_BITS.format(count=depth) if depth and exact else ''),
            (texts.INFO_CHANNELS, channels_text(stream)), (texts.INFO_LENGTH, logic.time_text(media.duration(info))),
            (texts.INFO_ENCODER, _tag(stream, 'encoder') or _tag(form, 'encoder'))]))
    covers = [stream for stream in media.cover_streams(info) if stream.get('width')]
    cover = texts.INFO_NO_COVER
    if covers:
        kind = PICTURES.get(covers[0].get('codec_name'), str(covers[0].get('codec_name') or '').upper())
        cover = f'{covers[0]["width"]} × {covers[0].get("height")} px, {kind}'
    groups.append((texts.INFO_PICTURE, [(texts.INFO_COVER, cover)]))
    return [(name, [(what, value) for what, value in lines if value]) for name, lines in groups]


def as_text(found: Facts) -> str:
    return '\n\n'.join('\n'.join([name, *(f'{what}: {value}' for what, value in lines)]) for name, lines in found)


class FileInfo(QDialog):
    ready = Signal(object)              # the facts, or the words for what went wrong (from the helper thread)

    def __init__(self, parent, path: Path):
        super().__init__(parent)
        self.path, self.found = Path(path), []
        self.values: list[QLabel] = []
        self.setWindowTitle(texts.INFO_TITLE)
        self.setMinimumWidth(480)
        self.resize(540, 460)
        column = QVBoxLayout(self)
        column.setContentsMargins(20, 16, 20, 16)
        column.setSpacing(10)
        self.note = label(texts.INFO_READING, 'dim', wrap=True)
        column.addWidget(self.note)
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(18)
        self.grid.setVerticalSpacing(5)
        self.grid.setColumnStretch(1, 1)
        column.addLayout(self.grid)
        column.addSpacing(6)
        column.addStretch()
        foot = QHBoxLayout()
        self.copy_button = button(core_texts.COPY_DETAILS, self.copy)
        self.copy_button.setEnabled(False)
        foot.addWidget(self.copy_button)
        foot.addStretch()
        close = button(core_texts.CLOSE, self.reject)
        close.setDefault(True)
        foot.addWidget(close)
        column.addLayout(foot)
        self.ready.connect(self.fill)
        threading.Thread(target=self._read, name='file info', daemon=True).start()

    def _read(self):
        try:
            answer = facts(self.path, media.probe(self.path))
        except Exception as problem:                # a damaged or missing file, or no ffprobe: said in the window
            answer = str(problem)
        try:
            self.ready.emit(answer)
        except RuntimeError:                        # the window was closed meanwhile
            pass

    def fill(self, answer):
        if isinstance(answer, str):
            self.note.setText(texts.INFO_FAILED.format(name=self.path.name, reason=answer))
            return
        self.found = answer
        self.copy_button.setEnabled(True)
        row = 0
        for name, lines in answer:
            heading = label(name, 'heading')
            if row:
                self.grid.setRowMinimumHeight(row, 10)
                row += 1
            self.grid.addWidget(heading, row, 0, 1, 2)
            for what, value in lines:
                row += 1
                top = Qt.AlignmentFlag.AlignTop
                self.grid.addWidget(label(what, 'dim'), row, 0, top)
                shown = label(value.replace('\\', '\\\u200b').replace('/', '/\u200b') if what == texts.INFO_FOLDER else value, wrap=True)
                shown.setTextFormat(Qt.TextFormat.PlainText)
                shown.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                shown.setAccessibleName(f'{what}: {value}')
                shown.setAlignment(top)             # (an alignment in the grid would leave it one line of room)
                self.grid.addWidget(shown, row, 1)
                self.values.append(shown)
            row += 1
        for shown in self.findChildren(QLabel):     # now, not at the next event: the height below counts only what is shown
            shown.setVisible(shown is not self.note)
            shown.ensurePolished()                  # (its real font)
        self._fit()
        self.resize(self.width(), self.minimumHeight())
        QTimer.singleShot(0, self, self._fit)       # again with the widths the lines really got

    def _fit(self):
        """Never lower than its lines need: a long folder takes two or three."""
        if self.found:
            self.layout().activate()
            for shown in self.values:               # (Qt's grid itself is a line short now and then)
                shown.setMinimumHeight(shown.heightForWidth(shown.width()))
            self.layout().activate()
            self.setMinimumHeight(max(self.layout().totalHeightForWidth(self.width()), self.layout().totalMinimumSize().height()))

    def resizeEvent(self, event):                   # noqa: N802
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            QTimer.singleShot(0, self, self._fit)   # (not inside a resize: the lines have their old widths still)

    def copy(self):
        QGuiApplication.clipboard().setText(as_text(self.found))
        self.copy_button.setText(core_texts.COPIED)


def show(parent, path: Path) -> FileInfo:
    dialog = FileInfo(parent, path)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    keep_until_closed(dialog).open()
    return dialog
