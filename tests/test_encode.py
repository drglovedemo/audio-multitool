"""Converter engine checks (ported from audio-converter-codex/verify.py)."""
import threading
import time
from pathlib import Path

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


# ---------- v.8.6.1: fewer program runs, same checks ----------

def damaged(folder):
    """A FLAC cut off at 60 %: its header still says 10 s, but only about 6 s can be decoded."""
    whole = make_tone(folder / 'whole.flac', seconds=10)
    data = whole.read_bytes()
    (folder / 'damaged.flac').write_bytes(data[:int(len(data) * 0.6)])
    return folder / 'damaged.flac'


def test_the_result_check_still_refuses_a_rate_or_channel_count_it_did_not_get(engine, tmp_path, sources, guard,
                                                                              monkeypatch):
    """No trial encode since V8.6.2: the finished file is checked instead, whichever way it is read back."""
    real_probe, real_decoded = media.probe, media.decoded_audio

    def wrong(stream):
        stream.update(sample_rate='22050', channels=1)

    def probe(path, **kw):
        info = real_probe(path, **kw)
        if str(path).endswith('converted.mp3'):
            for stream in media.audio_streams(info):
                wrong(stream)
        return info

    def decoded(path, cancel=None):
        samples, stream = real_decoded(path, cancel)
        wrong(stream)
        return samples, stream

    monkeypatch.setattr(media, 'probe', probe)
    monkeypatch.setattr(media, 'decoded_audio', decoded)
    from conftest import ffmpeg
    raw = tmp_path / 'raw.aac'          # no stated length: read back with probe
    ffmpeg('-f', 'lavfi', '-i', 'sine=duration=1', '-c:a', 'aac', '-f', 'adts', raw)
    for source in (sources / 'tone.wav', raw):
        for asked in ({'rate': 44100}, {'channels': 2}):
            with pytest.raises(ConversionError, match='does not work with this format'):
                engine.convert(source, guard, 'Converted', preset('MP3', **asked))
    assert list(guard.folder('Converted').iterdir()) == []


def test_a_rejected_cover_is_retried_without_it(engine, sources, guard, monkeypatch):
    from core import encode
    real_run, runs = encode.run_ffmpeg, []

    def run(args, **kw):
        runs.append(list(args))
        if '-disposition:v:0' in args:
            from core.errors import ProcessFailed
            raise ProcessFailed('cover refused')
        return real_run(args, **kw)

    monkeypatch.setattr(encode, 'run_ffmpeg', run)
    monkeypatch.setattr(media, 'cover_streams', lambda info: [{'index': 0}])
    notices = []
    out = engine.convert(sources / 'tone.wav', guard, 'Converted', preset('MP3'), notice=notices.append)
    assert len(runs) == 2 and '-t' not in runs[0] and '-disposition:v:0' not in runs[1]
    assert any('cover' in n.lower() for n in notices)
    assert audio(out)['codec_name'] == 'mp3'
    assert [p.name for p in guard.folder('Converted').iterdir()] == [out.name]


def test_an_encoder_failure_without_a_cover_is_still_refused(engine, sources, guard, monkeypatch):
    from core import encode
    from core.errors import ProcessFailed
    monkeypatch.setattr(encode, 'run_ffmpeg', lambda args, **kw: (_ for _ in ()).throw(ProcessFailed('no')))
    with pytest.raises(ConversionError):
        engine.convert(sources / 'tone.wav', guard, 'Converted', preset('MP3'))
    assert list(guard.folder('Converted').iterdir()) == []


def test_a_short_result_is_still_found_with_one_probe_less(engine, tmp_path, guard):
    warnings = []
    engine.convert(damaged(tmp_path), guard, 'Converted', preset('MP3'), warning=warnings.append)
    assert len(warnings) == 1 and 'shorter' in warnings[0]


def test_a_probe_made_when_added_is_used_only_while_the_file_is_unchanged(engine, tmp_path, guard, monkeypatch):
    calls = []
    real = media.probe_source
    monkeypatch.setattr(media, 'probe_source', lambda path, **kw: calls.append(path) or real(path, **kw))
    source = make_tone(tmp_path / 'song.flac', seconds=2)
    added = media.probe_source(source)
    warnings = []
    engine.convert(source, guard, 'Converted', preset('MP3'), probed=added, warning=warnings.append)
    assert len(calls) == 1 and not warnings                     # reused: no second probe
    # The file changes after it was added (now a 10 s FLAC that decodes ~6 s): it is read again, and the stale
    # 2 s length can't hide the missing audio.
    source.write_bytes(damaged(tmp_path).read_bytes())
    engine.convert(source, guard, 'Converted', preset('MP3'), probed=added, warning=warnings.append)
    assert len(calls) == 2 and len(warnings) == 1 and 'shorter' in warnings[0]


def test_a_guessed_source_length_is_not_used_but_the_result_is_still_read(engine, tmp_path, guard, monkeypatch):
    from conftest import ffmpeg
    raw = tmp_path / 'raw.aac'
    ffmpeg('-f', 'lavfi', '-i', 'sine=duration=3', '-c:a', 'aac', '-f', 'adts', raw)
    decoded, probed = [], []
    real_decoded, real_probe = media.decoded_audio, media.probe
    monkeypatch.setattr(media, 'decoded_audio', lambda path, cancel=None: decoded.append(path) or real_decoded(path, cancel))
    monkeypatch.setattr(media, 'probe', lambda path, **kw: probed.append(Path(path).name) or real_probe(path, **kw))
    warnings = []
    engine.convert(raw, guard, 'Converted', preset('MP3'), warning=warnings.append)
    assert not decoded and not warnings and 'converted.mp3' in probed


# ---------- v.8.10.0: tags survive a conversion ----------

@pytest.mark.parametrize('fmt', ['ogg', 'opus'])
def test_ogg_and_opus_tags_reach_every_other_format(engine, sources, guard, fmt):
    """Ogg files keep their tags on the audio stream; copying "file to file" made a nameless MP3 out of them."""
    from core import tags
    for name in ('MP3', 'FLAC', 'AAC / M4A', 'WAV / PCM', 'AIFF / PCM'):
        out = engine.convert(sources / f'tone.{fmt}', guard, 'Converted', preset(name))
        fields = tags.read_tags(out).fields
        assert (fields['title'], fields['album'][:7]) == ('Fixture Title', 'Fixture'), name


def test_aiff_keeps_every_tag_and_the_cover(engine, sources, tmp_path, guard):
    from conftest import ffmpeg
    from core import tags
    covered = tmp_path / 'covered.mp3'
    ffmpeg('-i', sources / 'tone.mp3', '-i', sources / 'red.jpg', '-map', '0:a', '-map', '1:v', '-c', 'copy',
           '-disposition:v:0', 'attached_pic', '-metadata', 'genre=House', '-metadata', 'date=2020', covered)
    notices = []
    out = engine.convert(covered, guard, 'Converted', preset('AIFF / PCM'), notice=notices.append)
    info = tags.read_tags(out)
    assert info.fields['artist'] == 'Fixture Artist' and info.fields['track'] == '3/12'
    assert info.fields['genre'] == 'House' and info.fields['date'] == '2020' and info.cover_count == 1
    assert not any('cover' in n.lower() for n in notices)
