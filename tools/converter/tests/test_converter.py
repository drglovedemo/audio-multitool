"""Convert tool: form → settings, batches, stream choice, cover art (rest of the older Audio Converter's checks)."""
import pytest

from conftest import ffmpeg, snapshot
from core import media, safety, tags
from core.errors import Cancelled, ConversionError
from core.proc import CancelToken
from tools.converter import logic, texts


@pytest.fixture(scope='module')
def engine():
    return logic.get_engine()


def audio(path):
    return media.first_audio(media.probe(path))


def test_presets_and_pcm_bit_depth():
    assert logic.build_settings(logic.Choice(preset='FLAC')).encoder == 'flac'
    wav = logic.build_settings(logic.Choice(preset='WAV / PCM', bits='24'))
    aiff = logic.build_settings(logic.Choice(preset='AIFF / PCM', bits='32'))
    assert (wav.encoder, wav.extension) == ('pcm_s24le', 'wav') and aiff.encoder == 'pcm_s32be'
    mp3 = logic.build_settings(logic.Choice(preset='MP3', mode=logic.BITRATE_MODE, amount='256', rate='44100',
                                            channels='2'))
    assert (mp3.bitrate, mp3.rate, mp3.channels, mp3.quality) == (256, 44100, 2, None)
    q = logic.build_settings(logic.Choice(preset='Ogg Vorbis', mode=logic.QUALITY_MODE, amount='6.5'))
    assert q.quality == 6.5 and q.bitrate is None
    adv = logic.build_settings(logic.Choice(preset=logic.ADVANCED, encoder='tta', muxer='tta', extension='.tta'))
    assert (adv.encoder, adv.muxer, adv.extension) == ('tta', 'tta', 'tta')


@pytest.mark.parametrize('choice, message', [
    (logic.Choice(rate='fast'), 'Sample rate must be a number'),
    (logic.Choice(preset='MP3', mode=logic.BITRATE_MODE, amount=''), 'Type a bitrate'),
    (logic.Choice(preset='MP3', mode=logic.BITRATE_MODE, amount='500'), 'MP3 must be between 8 and 320 kbps'),
    (logic.Choice(preset='Opus', mode=logic.BITRATE_MODE, amount='900'), 'between 6 and 510 kbps'),
    (logic.Choice(preset='MP3', mode=logic.QUALITY_MODE, amount='192'), '0 to 9'),
    (logic.Choice(rate='0'), 'above 0'),
    (logic.Choice(channels='0'), 'between 1 and 64'),
    (logic.Choice(preset='Nope'), 'Unknown preset'),
    (logic.Choice(preset=logic.ADVANCED, encoder='', muxer='flac'), 'Choose an encoder'),
])
def test_form_mistakes_are_explained(choice, message):
    with pytest.raises(ConversionError, match=message):
        logic.build_settings(choice)


def test_modes_and_notes():
    assert logic.modes_for('flac') == [logic.DEFAULT]
    assert logic.modes_for('libmp3lame') == [logic.DEFAULT, logic.BITRATE_MODE, logic.QUALITY_MODE]
    assert 'lower is better' in logic.note_for(logic.Choice(preset='MP3', mode=logic.QUALITY_MODE))


@pytest.mark.parametrize('preset, mode, amount', [
    ('MP3', logic.BITRATE_MODE, '320'), ('AAC / M4A', logic.BITRATE_MODE, '256'), ('Ogg Vorbis', logic.QUALITY_MODE, '6'),
    ('Opus', logic.BITRATE_MODE, '160'), ('FLAC', logic.DEFAULT, '')])
def test_formats_start_with_good_quality(preset, mode, amount):
    encoder = logic.PRESETS[preset][0]
    assert logic.rate_for({}, preset, encoder) == (mode, amount)
    logic.build_settings(logic.Choice(preset=preset, mode=mode, amount=amount))        # accepted as it is


def test_the_note_says_what_the_choice_gives():
    assert '2.4 MB per minute' in logic.note_for(logic.Choice(preset='MP3', mode=logic.BITRATE_MODE, amount='320'))
    assert '128 kbps' in logic.note_for(logic.Choice(preset='MP3'))
    assert 'own bit depth' in logic.note_for(logic.Choice(preset='WAV / PCM'))
    assert 'reduced to 16' in logic.note_for(logic.Choice(preset='WAV / PCM', bits='16'))


def test_choices_saved_before_v8_10_keep_working():
    old = {'encoder': 'libmp3lame', 'muxer': 'mp3', 'extension': 'mp3', 'rate': 'Preserve', 'channels': 'Preserve'}

    def saved(**values):
        from core import settings
        settings.current()._data['converter'] = {**old, **values}
        return logic.options()

    chosen = saved(preset='MP3', mode=logic.BITRATE_MODE, amount='192', bits='24')
    assert logic.rate_for(chosen['rates'], 'MP3', 'libmp3lame') == (logic.BITRATE_MODE, '192') and chosen['bits'] == '24'
    assert logic.rate_for(chosen['rates'], 'Opus', 'libopus') == (logic.BITRATE_MODE, '160')
    never = saved(preset='MP3', mode=logic.DEFAULT, amount='192', bits='16')
    assert logic.rate_for(never['rates'], 'MP3', 'libmp3lame') == (logic.BITRATE_MODE, '320')
    assert never['bits'] == logic.PRESERVE                                            # 16 was never on the page
    assert saved(preset='WAV / PCM', mode=logic.DEFAULT, amount='192', bits='16')['bits'] == '16'     # it was
    wrong = saved(preset='MP3', mode=logic.QUALITY_MODE, amount='192', bits='16')     # what Quality used to start with
    assert logic.rate_for(wrong['rates'], 'MP3', 'libmp3lame') == (logic.QUALITY_MODE, '0')


@pytest.mark.parametrize('preset', ['WAV / PCM', 'AIFF / PCM'])
def test_wav_and_aiff_keep_the_songs_own_bit_depth(engine, sources, tmp_path, guard, preset):
    deep = ffmpeg('-i', sources / 'tone.wav', '-c:a', 'pcm_s24le', tmp_path / 'deep.wav') and tmp_path / 'deep.wav'
    ffmpeg('-i', sources / 'tone.wav', '-c:a', 'pcm_f32le', tmp_path / 'float.wav')
    items = [logic.inspect(p) for p in (sources / 'tone.wav', tmp_path / 'deep.wav', tmp_path / 'float.wav',
                                        sources / 'tone.mp3')]
    outputs = logic.convert_many(items, logic.build_settings(logic.Choice(preset=preset)), guard, engine=engine)
    order = logic.PCM_PRESETS[preset]
    assert [audio(p)['codec_name'] for p in outputs] == [f'pcm_{kind}{order}' for kind in ('s16', 's24', 'f32', 's16')]
    [cd] = logic.convert_many(items[1:2], logic.build_settings(logic.Choice(preset=preset, bits='16')), guard, engine=engine)
    assert audio(cd)['codec_name'] == f'pcm_s16{order}'


def test_fewer_bits_are_dithered(engine, tmp_path, guard):
    """A very quiet tone: without dither its rounding errors are harmonics, i.e. the same error in every period."""
    import wave
    import numpy as np
    quiet = tmp_path / 'quiet.wav'
    ffmpeg('-f', 'lavfi', '-i', 'sine=frequency=1000:sample_rate=48000:duration=2', '-af', 'volume=-65dB', '-c:a',
           'pcm_s24le', quiet)
    [out] = logic.convert_many([logic.inspect(quiet)], logic.build_settings(logic.Choice(preset='WAV / PCM', bits='16')),
                               guard, engine=engine)
    with wave.open(str(out)) as made:
        samples = np.frombuffer(made.readframes(-1), '<i2')
    periods = samples[:48000].reshape(-1, 48)
    assert not (periods == periods[0]).all()


def test_a_compressed_song_does_not_get_better(engine, sources, guard):
    notes = {}
    item = logic.inspect(sources / 'tone.mp3')
    for amount in ('320', '32'):
        logic.convert_many([item], logic.build_settings(logic.Choice(preset='AAC / M4A', mode=logic.BITRATE_MODE,
                                                                     amount=amount)), guard, engine=engine,
                           on_status=lambda i, text, amount=amount: notes.__setitem__(amount, text))
    assert 'larger file, not a better one' in notes['320'] and 'loses a little quality' in notes['32']


def test_options_are_remembered():
    logic.save_options(preset='Opus', mode=logic.BITRATE_MODE, amount='160')
    saved = logic.options()
    assert (saved['preset'], saved['amount'], saved['rate']) == ('Opus', '160', 'Preserve')


def test_collect_and_inspect(sources, tmp_path):
    (sources / 'readme.txt').write_text('x')
    files, skipped = logic.collect([sources, tmp_path / 'gone.wav'])
    names = {f.name for f in files}
    assert 'tone.flac' in names and 'readme.txt' not in names and 'red.jpg' not in names
    assert skipped == ['gone.wav (not found)']
    item = logic.inspect(sources / 'tone.m4a')
    assert item.stream_index == item.streams[0]['index'] and logic.describe(item.streams[0]).startswith('AAC · ')
    video = tmp_path / 'silent.mkv'
    ffmpeg('-f', 'lavfi', '-i', 'color=c=blue:s=32x32:d=0.1', '-c:v', 'ffv1', video)
    with pytest.raises(ConversionError, match='no audio'):
        logic.inspect(video)


def test_batch_continues_after_a_bad_file(engine, sources, guard):
    before = snapshot(sources)
    bad = sources / 'not audio.txt'
    bad.write_text('not audio')
    items = [logic.Item(bad), logic.inspect(sources / 'tone.wav'), logic.inspect(sources / 'tone.mp3')]
    statuses = {}
    outputs = logic.convert_many(items, logic.build_settings(logic.Choice(preset='FLAC')), guard, engine=engine,
                                 on_status=lambda i, text: statuses.__setitem__(i, text))
    assert outputs[0] is None and statuses[0].startswith('Failed')
    assert all(p.parent == guard.root / safety.CONVERTED for p in outputs[1:])
    assert [audio(p)['codec_name'] for p in outputs[1:]] == ['flac', 'flac']
    assert statuses[1].startswith('Done → tone.flac') and 'cannot restore' in statuses[2]
    bad.unlink()
    assert snapshot(sources) == before


def test_second_audio_stream_can_be_chosen(engine, sources, tmp_path, guard):
    multi = tmp_path / 'two streams.mka'
    ffmpeg('-i', sources / 'tone.wav', '-f', 'lavfi', '-i', 'sine=sample_rate=48000:duration=1',
           '-map', '0:a', '-map', '1:a', '-c:a', 'flac', multi)
    item = logic.inspect(multi)
    assert len(item.streams) == 2
    item.stream_index = item.streams[1]['index']
    [out] = logic.convert_many([item], logic.build_settings(logic.Choice(preset='FLAC')), guard, engine=engine)
    assert audio(out)['sample_rate'] == '48000' and audio(out)['channels'] == 1


def test_cover_art_kept_or_reported(engine, sources, tmp_path, guard):
    covered = tmp_path / 'covered.mp3'
    ffmpeg('-i', sources / 'tone.mp3', '-i', sources / 'red.jpg', '-map', '0:a', '-map', '1:v', '-c', 'copy',
           '-disposition:v:0', 'attached_pic', covered)
    item = logic.inspect(covered)
    [flac] = logic.convert_many([item], logic.build_settings(logic.Choice(preset='FLAC')), guard, engine=engine)
    assert media.cover_streams(media.probe(flac))
    statuses = {}
    [wav] = logic.convert_many([item], logic.build_settings(logic.Choice(preset='WAV / PCM')), guard, engine=engine,
                               on_status=lambda i, text: statuses.__setitem__(i, text))
    assert tags.read_tags(wav).cover_count == 1 and 'Cover' not in statuses[0]      # v.8.10.0: a WAV holds one too
    ac3 = logic.build_settings(logic.Choice(preset=logic.ADVANCED, encoder='ac3', muxer='ac3', extension='ac3'))
    [out] = logic.convert_many([item], ac3, guard, engine=engine,
                               on_status=lambda i, text: statuses.__setitem__(i, text))
    assert out and 'Cover art is not supported' in statuses[0]


def test_advanced_encoder_and_rejections(engine, sources, guard):
    item = logic.inspect(sources / 'tone.wav')
    adv = logic.build_settings(logic.Choice(preset=logic.ADVANCED, encoder='tta', muxer='tta', extension='tta'))
    [out] = logic.convert_many([item], adv, guard, engine=engine)
    assert audio(out)['codec_name'] == 'tta'
    bad = logic.build_settings(logic.Choice(preset=logic.ADVANCED, encoder='flac', muxer='mp3', extension='mp3'))
    statuses = {}
    assert logic.convert_many([item], bad, guard, engine=engine,
                              on_status=lambda i, text: statuses.__setitem__(i, text)) == [None]
    assert 'rejected' in statuses[0]
    with pytest.raises(ConversionError):
        logic.convert_many([item], logic.build_settings(logic.Choice(preset=logic.ADVANCED, encoder='nope',
                                                                     muxer='flac', extension='flac')),
                           guard, engine=engine)


def test_cancel_stops_the_batch(engine, sources, guard):
    token = CancelToken()
    items = [logic.inspect(sources / 'tone.wav')] * 2

    def status(index, text):
        if text.startswith('Done'):
            token.cancel()

    with pytest.raises(Cancelled):
        logic.convert_many(items, logic.build_settings(logic.Choice(preset='FLAC')), guard, engine=engine,
                           cancel=token, on_status=status, workers=1)
    assert len(list((guard.root / safety.CONVERTED).glob('*.flac'))) == 1
    assert not list((guard.root / safety.CONVERTED).glob('.multitool-*'))


def test_cancel_stops_a_parallel_batch(engine, sources, guard):
    """Several at once: Cancel stops the running conversions and never starts the rest."""
    token = CancelToken()
    items = [logic.inspect(sources / 'tone.wav')] * 6
    started = []

    def status(index, text):
        if text == 'Converting 0%':
            started.append(index)
        if text.startswith('Done'):
            token.cancel()

    with pytest.raises(Cancelled):
        logic.convert_many(items, logic.build_settings(logic.Choice(preset='FLAC')), guard, engine=engine,
                           cancel=token, on_status=status, workers=2)
    made = list((guard.root / safety.CONVERTED).glob('*.flac'))
    assert 1 <= len(made) <= 2 and len(started) <= 3
    assert not list((guard.root / safety.CONVERTED).glob('.multitool-*'))


def test_parallel_batch_matches_one_at_a_time(engine, sources, guard):
    """Same outputs, same names, same order as converting one file at a time."""
    files = ['tone.wav', 'tone.mp3', 'tone.flac', 'tone.ogg', 'tone.m4a', 'tone.opus']
    items, skipped = logic.inspect_many([sources / f for f in files], workers=4)
    assert not skipped and [i.path.name for i in items] == files
    settings = logic.build_settings(logic.Choice(preset='MP3'))
    outputs = logic.convert_many(items, settings, guard, engine=engine, workers=4)
    assert [p.name for p in outputs] == ['tone.mp3'] + [f'tone ({n}).mp3' for n in range(1, 6)]
    by_name = {p.name: p for p in outputs}
    for number, item in enumerate(items):
        name = 'tone.mp3' if number == 0 else f'tone ({number}).mp3'
        assert next(e for e in guard.entries() if e['path'].endswith(name))['source'] == str(item.path)
    assert all(audio(p)['codec_name'] == 'mp3' for p in by_name.values())


def test_inspect_many_reports_unreadable(sources, tmp_path):
    bad = tmp_path / 'bad.mp3'
    bad.write_bytes(b'not audio')
    items, skipped = logic.inspect_many([sources / 'tone.flac', bad, sources / 'tone.wav'], workers=3)
    assert [i.path.name for i in items] == ['tone.flac', 'tone.wav']
    assert len(skipped) == 1 and skipped[0].startswith('bad.mp3: ')


def test_capabilities_text(engine):
    text = logic.capabilities_text(engine)
    assert 'flac' in text and 'Audio encoders' in text


# ---------- V3.1: damaged sources and honest notices ----------

def damaged_flac(folder):
    """A FLAC cut off at 60 %: its header still says 10 s, but only about 6 s can be decoded."""
    good = folder / 'whole.flac'
    ffmpeg('-f', 'lavfi', '-i', 'sine=frequency=440:duration=10', '-c:a', 'flac', good)
    data = good.read_bytes()
    damaged = folder / 'damaged.flac'
    damaged.write_bytes(data[:int(len(data) * 0.6)])
    return good, damaged


def test_damaged_source_is_kept_with_a_warning(engine, tmp_path, guard):
    good, damaged = damaged_flac(tmp_path)
    items = [logic.inspect(damaged), logic.inspect(good)]
    statuses = {}
    outputs = logic.convert_many(items, logic.build_settings(logic.Choice(preset='MP3')), guard, engine=engine,
                                 on_status=lambda i, text: statuses.__setitem__(i, text))
    assert all(p is not None and p.is_file() for p in outputs)          # the file is kept
    assert statuses[0].startswith(texts.STATUS_WARNING)
    assert 'shorter than the original; the source file may be damaged.' in statuses[0]
    assert statuses[1].startswith('Done → whole.mp3') and 'shorter' not in statuses[1]


def test_no_internal_sample_format_notice_but_real_bit_depth(engine, sources, tmp_path, guard):
    notices = []
    settings = logic.build_settings(logic.Choice(preset='MP3'))
    engine.convert(sources / 'tone.wav', guard, safety.CONVERTED, settings, notice=notices.append)
    assert not [n for n in notices if 'Sample format' in n or 'fltp' in n]
    deep = tmp_path / 'deep.flac'
    ffmpeg('-f', 'lavfi', '-i', 'sine=duration=1', '-c:a', 'flac', '-sample_fmt', 's32', deep)
    notices.clear()
    engine.convert(deep, guard, safety.CONVERTED, logic.build_settings(logic.Choice(preset='WAV / PCM', bits='16')),
                   notice=notices.append)
    assert 'Bit depth: 24 → 16 bit' in notices


def test_a_batch_reads_each_source_once_when_added(engine, sources, guard, monkeypatch):
    """v.8.6.1: the probe made when files are added is reused by Convert while the files are unchanged."""
    calls = []
    real = media.probe_source
    monkeypatch.setattr(media, 'probe_source', lambda path, **kw: calls.append(path.name) or real(path, **kw))
    items, _ = logic.inspect_many([sources / 'tone.wav', sources / 'tone.flac'], workers=2)
    outputs = logic.convert_many(items, logic.build_settings(logic.Choice(preset='MP3')), guard, engine=engine,
                                 workers=2)
    assert all(outputs) and sorted(calls) == ['tone.flac', 'tone.wav']
