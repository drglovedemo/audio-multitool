"""Convert's list and its Capabilities window in plain words (v.8.10.0, VIS-13, VIS-14)."""
import pytest
from PySide6.QtWidgets import QPlainTextEdit, QPushButton

from core import language
from core import texts as core_texts
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.converter import logic, texts
from tools.converter.ui import ConverterTab


def stream(codec, fmt='', rate='44100', channels=2, **more):
    return {'index': 0, 'codec_name': codec, 'sample_fmt': fmt, 'sample_rate': rate, 'channels': channels, **more}


@pytest.mark.parametrize('found, words', [
    (stream('flac', 's16', bits_per_raw_sample='16'), 'FLAC · 44.1 kHz · stereo · 16-bit'),
    (stream('flac', 's32', '96000', bits_per_raw_sample='24'), 'FLAC · 96 kHz · stereo · 24-bit'),
    (stream('aac', 'fltp', '48000', 6), 'AAC · 48 kHz · 5.1'),
    (stream('mp3', 'fltp', '22050', 1), 'MP3 · 22.05 kHz · mono'),
    (stream('pcm_f32le', 'flt', bits_per_sample=32), 'PCM · 44.1 kHz · stereo · 32-bit float'),
    (stream('opus', 'fltp', '48000', 4, tags={'language': 'spa'}), 'Opus · 48 kHz · 4 channels · spa'),
    (stream('dsd_lsbf_planar', 'u8p', '2822400', bits_per_sample=1), 'DSD · 2822.4 kHz · stereo'),
    ({'index': 0}, 'unknown format')])
def test_a_stream_in_plain_words(found, words):
    assert logic.describe(found) == words
    assert logic.describe(found, 2) == 'Stream 2 · ' + words


def test_a_stream_in_spanish():
    language.use(language.SPANISH)
    try:
        assert logic.describe(stream('flac', 's16', bits_per_raw_sample='16')) == 'FLAC · 44.1 kHz · estéreo · 16 bits'
        assert logic.describe(stream('opus', channels=4), 1) == 'Flujo 1 · Opus · 44.1 kHz · 4 canales'
    finally:
        language.use(language.ENGLISH)


@pytest.fixture
def tab(qtbot, isolated_settings):
    widget = ConverterTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    qtbot.waitUntil(lambda: not widget.busy() and widget.engine is not None, timeout=20000)
    return widget


@pytest.mark.gui
def test_the_stream_number_is_only_there_when_it_matters(tab, tmp_path):
    one = logic.Item(tmp_path / 'a.flac', [stream('flac', 's16', bits_per_raw_sample='16')], 0)
    assert tab._stream_text(one) == 'FLAC · 44.1 kHz · stereo · 16-bit'
    two = logic.Item(tmp_path / 'b.mkv', [stream('aac'), {**stream('ac3', channels=6), 'index': 3}], 3)
    assert tab._stream_text(two) == 'Stream 2 · AC-3 · 44.1 kHz · 5.1  (+1 more)'
    assert tab._stream_names(two) == ['Stream 1 · AAC · 44.1 kHz · stereo', 'Stream 2 · AC-3 · 44.1 kHz · 5.1']


@pytest.mark.gui
def test_the_capabilities_window_explains_itself_and_closes(tab):
    assert '=' not in tab.engine.encoders and tab.encoder.itemText(0) != '='       # FFmpeg's legend is no encoder
    dialog = tab.show_capabilities()
    text = dialog.findChild(QPlainTextEdit).toPlainText()
    can_read = text[text.index(texts.CAPS_DECODERS):]
    assert '=: ' not in text and '  flac: ' in text and ' = ' not in can_read and 'h264' not in can_read    # audio only
    assert text.index(texts.CAPS_ENCODERS) < text.index(texts.CAPS_CONTAINERS) < text.index(texts.CAPS_DECODERS)
    close = next(b for b in dialog.findChildren(QPushButton) if b.text() == core_texts.CLOSE)
    assert close.isDefault() and dialog.height() <= 600
    close.click()
    assert not dialog.isVisible()
