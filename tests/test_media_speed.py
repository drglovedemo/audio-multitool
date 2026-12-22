"""v.8.6.1 speed round: fewer ffprobe runs and a faster folder scan must give exactly the answers of before."""
import os
import sys

import pytest

from conftest import ffmpeg, make_tone
from core import media
from core.errors import MediaError


def damaged(folder, name='damaged.flac'):
    """A FLAC cut off at 60 %: its header still says 10 s, but only about 6 s can be decoded."""
    whole = make_tone(folder / ('whole-' + name), seconds=10)
    data = whole.read_bytes()
    (folder / name).write_bytes(data[:int(len(data) * 0.6)])
    return folder / name


@pytest.fixture
def lengths(tmp_path):
    """Files whose stated length is real, guessed from the bitrate, or longer than what decodes."""
    raw = tmp_path / 'raw.aac'
    ffmpeg('-f', 'lavfi', '-i', 'sine=duration=3', '-c:a', 'aac', '-f', 'adts', raw)
    no_header = tmp_path / 'noheader.mp3'
    ffmpeg('-f', 'lavfi', '-i', 'sine=duration=3', '-c:a', 'libmp3lame', '-write_xing', '0', no_header)
    return {'flac': make_tone(tmp_path / 'a.flac'), 'mp3': make_tone(tmp_path / 'a.mp3'), 'raw aac': raw,
            'mp3 without a length header': no_header, 'damaged': damaged(tmp_path)}


def test_stated_length_from_the_first_probe_matches_its_own_run(lengths):
    for name, path in lengths.items():
        probed = media.probe_source(path)
        assert probed.info == media.probe(path, chapters=True), name     # v.8.10.0: chapters too
        assert probed.stated_length(0) == media.stated_length(path, 0), name


def test_a_length_guessed_from_the_bitrate_is_never_stated(lengths):
    for name in ('raw aac', 'mp3 without a length header'):
        probed = media.probe_source(lengths[name])
        assert probed.length_guessed and probed.stated_length(0) is None, name
    assert media.probe_source(lengths['damaged']).stated_length(0) == pytest.approx(10, abs=0.1)


def test_a_probe_is_current_only_while_the_file_is_unchanged(tmp_path):
    path = make_tone(tmp_path / 'a.flac')
    probed = media.probe_source(path)
    assert probed.current(path)
    os.utime(path, ns=(probed.signature[1] + 5_000_000_000,) * 2)
    assert not probed.current(path)
    path.unlink()
    assert not probed.current(path)


def test_decoded_audio_is_one_run_of_probe_and_decoded_samples(lengths, tmp_path):
    for name, path in lengths.items():
        samples, stream = media.decoded_audio(path)
        first = media.first_audio(media.probe(path))
        assert samples == media.decoded_samples(path), name
        assert (stream['codec_name'], int(stream['sample_rate']), int(stream['channels'])) == (
            first['codec_name'], int(first['sample_rate']), int(first['channels'])), name
    gain = make_tone(tmp_path / 'gain.flac', seconds=1, metadata={'REPLAYGAIN_TRACK_GAIN': '-3 dB'})
    assert media.decoded_audio(gain)[0] == 44100          # side data after nb_samples is ignored


def test_decoded_audio_still_fails_without_audio(tmp_path):
    picture = tmp_path / 'red.png'
    ffmpeg('-f', 'lavfi', '-i', 'color=c=red:s=16x16', '-frames:v', 1, picture)
    with pytest.raises(MediaError):
        media.decoded_audio(picture)
    junk = tmp_path / 'junk.mp3'
    junk.write_bytes(b'not audio at all' * 100)
    with pytest.raises(MediaError):
        media.decoded_audio(junk)


def test_folder_files_matches_resolving_every_file(tmp_path):
    for rel in ('B/2.mp3', 'a/1.MP3', 'a/sub/3.flac', 'a/._hidden.mp3', 'a/notes.txt', 'C d/é 4.ogg'):
        (tmp_path / 'Music' / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / 'Music' / rel).write_bytes(b'x')
    folder, found = media.folder_files(tmp_path / 'Music', media.MEDIA_EXTENSIONS)
    expected = sorted((p for p in (tmp_path / 'Music').rglob('*') if p.is_file() and not p.name.startswith('._')
                       and p.suffix.lower() in media.MEDIA_EXTENSIONS), key=lambda p: str(p).casefold())
    assert folder == (tmp_path / 'Music').resolve()
    assert found == [p.resolve() for p in expected]
    # The same file through a folder and by name counts once.
    files, _ = media.collect([tmp_path / 'Music', tmp_path / 'Music' / 'a' / '1.MP3'])
    assert len(files) == 4


def test_a_linked_file_is_resolved_to_its_target(tmp_path):
    (tmp_path / 'Music').mkdir()
    target = make_tone(tmp_path / 'real.mp3', seconds=0.2)
    try:
        os.symlink(target, tmp_path / 'Music' / 'link.mp3')
    except (OSError, NotImplementedError):
        pytest.skip('this account may not make links' if sys.platform == 'win32' else 'no links here')
    files, _ = media.collect([tmp_path / 'Music', target])
    assert files == [target.resolve()]          # found once, under its real path


@pytest.mark.skipif(sys.platform != 'win32', reason='junctions are a Windows thing')
def test_a_junction_is_followed_to_its_real_folder(tmp_path):
    """Files reached through a junction get their real path, so adding both counts each file once (as before)."""
    import subprocess
    real = tmp_path / 'Real'
    real.mkdir()
    (real / 'x.mp3').write_bytes(b'x')
    (tmp_path / 'Top').mkdir()
    (tmp_path / 'Top' / 'y.mp3').write_bytes(b'x')
    made = subprocess.run(['cmd', '/c', 'mklink', '/J', str(tmp_path / 'Top' / 'J'), str(real)], capture_output=True,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if made.returncode:
        pytest.skip('could not make a junction here')
    loop = subprocess.run(['cmd', '/c', 'mklink', '/J', str(real / 'Back'), str(tmp_path / 'Top')], capture_output=True,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert not loop.returncode
    files, _ = media.collect([tmp_path / 'Top', real])
    assert sorted(files) == sorted([(real / 'x.mp3').resolve(), (tmp_path / 'Top' / 'y.mp3').resolve()])
