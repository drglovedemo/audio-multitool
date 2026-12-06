"""Converter engine checks (ported from audio-converter-codex/verify.py)."""
import threading
import time

import pytest

from conftest import make_tone, snapshot
from core import media
from core.encode import PRESETS, EncodeSettings, Engine
from core.errors import Cancelled, ConversionError
from core.proc import CancelToken


@pytest.fixture(scope='module')
def engine():
    return Engine().discover()


def preset(name, **kw):
    enc, mux, ext = PRESETS[name]
    return EncodeSettings(enc, mux, ext, **kw)


def audio(path):
    return media.first_audio(media.probe(path))


def test_every_preset_converts(engine, sources, guard):
    before = snapshot(sources)
    expected = {'MP3': 'mp3', 'AAC / M4A': 'aac', 'FLAC': 'flac', 'WAV / PCM': 'pcm_s16le', 'ALAC / M4A': 'alac',
                'Ogg Vorbis': 'vorbis', 'Opus': 'opus', 'AIFF / PCM': 'pcm_s16be', 'WavPack': 'wavpack'}
    for name in engine.presets():
        out = engine.convert(sources / 'tone.wav', guard, 'Converted', preset(name))
        assert audio(out)['codec_name'] == expected[name], name
        assert guard.is_own(out)
    assert snapshot(sources) == before


def test_bitrate_quality_rate_channels(engine, sources, guard):
    mp3 = engine.convert(sources / 'tone.wav', guard, 'Converted', preset('MP3', bitrate=192))
    assert abs(int(audio(mp3)['bit_rate']) - 192000) < 2000
    q = engine.convert(sources / 'tone.wav', guard, 'Converted', preset('MP3', quality=2))
    assert audio(q)['codec_name'] == 'mp3'
    flac = engine.convert(sources / 'tone.wav', guard, 'Converted', preset('FLAC', rate=48000, channels=1))
    assert audio(flac)['sample_rate'] == '48000' and audio(flac)['channels'] == 1


def test_lossy_to_lossless_notice_and_metadata(engine, sources, guard):
    notices = []
    out = engine.convert(sources / 'tone.mp3', guard, 'Converted', preset('FLAC'), notice=notices.append)
    assert any('cannot restore' in n for n in notices)
    tags_out = {k.lower(): v for k, v in media.probe(out)['format'].get('tags', {}).items()}
    assert tags_out.get('title') == 'Fixture Title'


def test_collisions_get_numbers(engine, sources, guard):
    names = [engine.convert(sources / 'tone.wav', guard, 'Converted', preset('FLAC')).name for _ in range(3)]
    assert names == ['tone.flac', 'tone (1).flac', 'tone (2).flac']


def test_invalid_settings_rejected(engine, sources, guard):
    with pytest.raises(ConversionError):
        engine.convert(sources / 'tone.wav', guard, 'Converted', EncodeSettings('flac', 'flac', 'bad.ext'))
    with pytest.raises(ConversionError):
        engine.convert(sources / 'tone.wav', guard, 'Converted', preset('FLAC', bitrate=100))
    with pytest.raises(ConversionError):
        engine.convert(sources / 'tone.wav', guard, 'Converted', preset('MP3', quality=42))
    with pytest.raises(ConversionError):
        engine.convert(sources / 'tone.wav', guard, 'Converted', EncodeSettings('libopus', 'wav', 'wav'))


def test_no_audio_rejected(engine, sources, guard):
    with pytest.raises(Exception):
        engine.convert(sources / 'red.jpg', guard, 'Converted', preset('FLAC'))


def test_unicode_and_spaces(engine, tmp_path, guard):
    source = make_tone(tmp_path / 'Source with spaces música 日本語.wav')
    out = engine.convert(source, guard, 'Converted', preset('Opus'))
    assert out.name == 'Source with spaces música 日本語.opus'


def test_cancel_cleans_up(engine, tmp_path, guard):
    long = make_tone(tmp_path / 'long.wav', seconds=1200, rate=22050, channels=1)
    token = CancelToken()
    threading.Timer(1.0, token.cancel).start()
    started = time.time()
    with pytest.raises(Cancelled):
        engine.convert(long, guard, 'Converted', preset('Opus'), cancel=token)
    assert time.time() - started < 30
    folder = guard.folder('Converted')
    assert list(folder.iterdir()) == []


def test_decoded_samples_ignores_side_data(tmp_path):
    """ffprobe prints "1024,AVReplayGain" per frame for a file with ReplayGain tags (V3.2 fix)."""
    from conftest import make_tone
    from core import media
    plain = make_tone(tmp_path / 'plain.flac', seconds=1)
    gain = make_tone(tmp_path / 'gain.flac', seconds=1, metadata={'REPLAYGAIN_TRACK_GAIN': '-3 dB'})
    assert media.decoded_samples(gain) == media.decoded_samples(plain) == 44100
