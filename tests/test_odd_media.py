"""Damaged and uncommon files through what each page really does with a file: Library reads it and saves a tagged copy, BPM & Key listens to it,
a DJ set too, Convert makes a WAV of it, the Player loads and decodes it. Either that works or there is a plain message (MultitoolError); never another
error, a wait without end, or a changed source. What is tested for one page alone is in that page's own tests."""
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

import pytest

from conftest import NO_WINDOW, ROOT, ffmpeg, make_tone
from core import encode, media, safety, tags
from core.errors import MultitoolError
from core.sound import stream
from tools.analyzer import logic as analyzer
from tools.analyzer.live import heard
from tools.converter import logic as converter
from tools.library import logic as library
from tools.player import logic as player


def cut(source: Path, target: Path, share: float):
    data = source.read_bytes()
    target.write_bytes(data[:int(len(data) * share)])


@pytest.fixture(scope='module')
def odd(tmp_path_factory, fixture_dir):
    """Every odd file, made once; the tests only read them."""
    folder = tmp_path_factory.mktemp('odd')
    (folder / 'empty.mp3').write_bytes(b'')
    (folder / 'text.mp3').write_bytes(b'These are only words, no music at all.\r\n' * 200)
    for name, share in (('mp3', 0.5), ('m4a', 0.5), ('flac', 0.5), ('wav', 0.5), ('ogg', 0.5)):
        cut(fixture_dir / f'tone.{name}', folder / f'cut.{name}', share)
    cut(fixture_dir / 'tone.flac', folder / 'only the beginning.flac', 0.002)
    for made, name in (('flac', 'really flac.mp3'), ('mp3', 'really mp3.flac'), ('m4a', 'really m4a.wav')):
        shutil.copy(fixture_dir / f'tone.{made}', folder / name)
    wav = (fixture_dir / 'tone.wav').read_bytes()
    at = wav.index(b'data')
    (folder / 'no sound in it.wav').write_bytes(wav[:at] + b'data' + bytes(4))
    for name in ('flac', 'm4a'):
        ffmpeg('-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-frames:a', '0', '-t', '0', *({'m4a': ['-c:a', 'aac']}.get(name, [])), folder / f'nothing.{name}')
    ffmpeg('-f', 'lavfi', '-i', 'color=c=red:s=64x64:d=0.5', '-c:v', 'mpeg4', folder / 'only a picture.mp4')
    shutil.copy(fixture_dir / 'red.jpg', folder / 'a photo.mp3')
    make_tone(folder / '8 kHz.wav', rate=8000, channels=1, seconds=5)
    make_tone(folder / '192 kHz.flac', rate=192000, seconds=5)
    make_tone(folder / '5.1.flac', channels=6, seconds=5)
    make_tone(folder / '24 bit.flac', seconds=5, extra=['-sample_fmt', 's32'])
    make_tone(folder / 'float.wav', seconds=5, extra=['-c:a', 'pcm_f32le'])
    ffmpeg('-i', folder / 'float.wav', '-c:a', 'aac', '-f', 'matroska', '-live', '1', folder / 'no length.mka')
    return folder


def same_bytes(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def decoded(path: Path) -> int:
    """How many bytes the Player gets to play."""
    decoder, size, end = stream.Decoder(path, 44100).start(), 0, time.monotonic() + 20
    while not decoder.finished:
        assert time.monotonic() < end, 'the decoder does not come to an end'
        if got := decoder.read(1 << 16):
            size += len(got)
        else:
            time.sleep(0.002)
    if decoder.error is not None:
        raise decoder.error
    return size


def tagged(path: Path, guard) -> Path:
    track = library.load_track(path)
    track.current['title'] = 'New title'
    return library.save_track(track, guard).path


def to_wav(path: Path, guard) -> Path:
    settings = encode.EncodeSettings(*encode.PRESETS['WAV / PCM'])
    said = []
    made = converter.convert_many([converter.inspect(path)], settings, guard, on_status=lambda _n, text: said.append(text))[0]
    if made is None:
        raise MultitoolError(said[-1])
    return made


def outcome(action):
    """What came out, or the MultitoolError. Any other error fails the test."""
    try:
        return action()
    except MultitoolError as error:
        text = str(error)
        assert text.strip() and 'Traceback' not in text and '.multitool-' not in text, text     # (nor the app's own temporary files)
        return error


NOTHING_TO_HEAR = ['empty.mp3', 'text.mp3', 'cut.m4a', 'only the beginning.flac', 'a photo.mp3', 'only a picture.mp4', 'nothing.m4a']
HALF = ['cut.mp3', 'cut.flac', 'cut.wav', 'cut.ogg', 'no sound in it.wav', 'nothing.flac']
ANOTHER_NAME = ['really flac.mp3', 'really mp3.flac', 'really m4a.wav']
UNCOMMON = ['8 kHz.wav', '192 kHz.flac', '5.1.flac', '24 bit.flac', 'float.wav', 'no length.mka']


@pytest.mark.parametrize('name', NOTHING_TO_HEAR + HALF + ANOTHER_NAME + UNCOMMON)
def test_every_page_takes_an_odd_file_or_says_why_not(odd, guard, name):
    path = odd / name
    before = same_bytes(path)
    got = {'tagged': outcome(lambda: tagged(path, guard)), 'bpm': outcome(lambda: analyzer.analyze(path)), 'set': outcome(lambda: heard.listen(path).seconds),
           'wav': outcome(lambda: to_wav(path, guard)), 'load': outcome(lambda: player.load_track(path)), 'play': outcome(lambda: decoded(path))}
    assert same_bytes(path) == before
    refused = {what for what, result in got.items() if isinstance(result, MultitoolError)}
    if name in NOTHING_TO_HEAR:
        assert refused >= {'tagged', 'bpm', 'set', 'wav', 'play'}, got
        assert not [made for made in guard.root.rglob('*') if made.is_file() and not made.name.startswith('.')]
    elif name in ANOTHER_NAME:                      # what a file is counts, not its name
        assert refused <= {'bpm'}, got              # (2 s: too short for a tempo)
        assert media.container(got['tagged']) == media.container(path) and media.container(got['wav']) == 'wav'
    elif name in UNCOMMON:
        assert refused == ({'tagged'} if name.endswith('.mka') else set()), got         # (Matroska has no tags the app can write)
        assert got['play'] == pytest.approx(5 * 44100 * stream.FRAME_BYTES, rel=0.02) and got['set'] == pytest.approx(5, abs=0.1)
        assert media.duration(media.probe(got['wav'])) == pytest.approx(5, abs=0.1)


@pytest.fixture(scope='module')
def ten_hours(tmp_path_factory):
    path = tmp_path_factory.mktemp('long') / 'ten hours.flac'           # silence: 1 MB
    ffmpeg('-f', 'lavfi', '-i', 'anullsrc=r=8000:cl=mono', '-t', 36000, '-c:a', 'flac', '-compression_level', 0, '-frame_size', 16384, path)
    return path


def test_a_recording_of_ten_hours(ten_hours):
    """Its length is known at once, its tempo is looked for at a few places, and the Player begins near its end at once."""
    path = ten_hours
    end = time.monotonic() + 60
    assert player.load_track(path).length == library.load_track(path).duration == 36000
    samples, places = analyzer.decode(path)
    assert places == analyzer.PLACES and len(samples) == places * analyzer.PLACE_SECONDS * 22050
    decoder = stream.Decoder(path, 44100, 35990.0).start()
    while not decoder.finished and time.monotonic() < end:
        if not decoder.read(1 << 20):
            time.sleep(0.002)
    assert decoder.error is None and decoder.decoded_bytes == pytest.approx(10 * 44100 * stream.FRAME_BYTES, rel=0.02)


def sparse(path: Path, size: int):
    """A file of that size that takes up next to nothing on the drive."""
    with open(path, 'r+b') as handle:
        if os.name == 'nt':
            import ctypes
            import msvcrt
            done = ctypes.c_ulong()
            if not ctypes.windll.kernel32.DeviceIoControl(ctypes.c_void_p(msvcrt.get_osfhandle(handle.fileno())), 0x900C4, None, 0, None, 0, ctypes.byref(done), None):
                pytest.skip('this drive cannot hold such a file')          # (FSCTL_SET_SPARSE)
        handle.seek(size - 1)               # (truncate would write every zero on Windows)
        handle.write(b'\0')


def test_a_file_over_4_gb(tmp_path):
    """RF64: a WAV whose sizes do not fit the usual header."""
    path, size = tmp_path / 'big.wav', 5_000_000_000
    size -= size % 4
    head = b'RF64' + struct.pack('<I', 0xFFFFFFFF) + b'WAVE' + b'ds64' + struct.pack('<IQQQI', 28, size - 8, size - 80, (size - 80) // 4, 0)
    head += b'fmt ' + struct.pack('<IHHIIHH', 16, 1, 2, 44100, 176400, 4, 16) + b'data' + struct.pack('<I', 0xFFFFFFFF)
    path.write_bytes(head)
    sparse(path, size)
    seconds = (size - 80) / 176400
    assert media.duration(media.probe(path)) == pytest.approx(seconds, abs=1)
    assert player.load_track(path).length == pytest.approx(seconds, abs=1)
    assert isinstance(outcome(lambda: library.load_track(path)), MultitoolError)        # (mutagen does not know RF64)
    assert converter.inspect(path).streams and analyzer.decode(path)[1] == analyzer.PLACES
    assert path.stat().st_size == size
    path.unlink()


@pytest.mark.parametrize('name', ["-i Ünï ♫ 漢字 עברית \U0001f600 it's 100% [a] #1 & $HOME %TEMP%.mp3", 'x' * 200 + '.mp3', 'half \ud83d smile.mp3'])
def test_names_nobody_expects(tmp_path, fixture_dir, guard, name):
    path = tmp_path / 'In' / name
    path.parent.mkdir()
    try:
        shutil.copy(fixture_dir / 'tone.mp3', path)
    except (OSError, UnicodeEncodeError):
        pytest.skip('this drive does not take such a name')
    before = same_bytes(path)
    got = [outcome(action) for action in (lambda: tagged(path, guard), lambda: to_wav(path, guard), lambda: player.load_track(path).length, lambda: decoded(path))]
    assert same_bytes(path) == before
    if '\ud83d' not in name:                        # FFmpeg itself cannot be given half a character
        assert not [one for one in got if isinstance(one, MultitoolError)], got
        assert tags.read_tags(got[0]).fields['title'] == 'New title'


CONVERT = """
import sys
from core import encode
from core.safety import current_guard
print('begun', flush=True)
encode.Engine().discover().convert(sys.argv[1], current_guard(), 'Converted', encode.EncodeSettings(*encode.PRESETS['WAV / PCM']))
print('done', flush=True)
"""


def test_the_app_ends_in_the_middle_of_a_conversion(ten_hours, guard, sources):
    """As in Task Manager: nothing that looks finished is left, the source is whole, and the next start clears up."""
    path = ten_hours
    before = same_bytes(path)
    app = subprocess.Popen([sys.executable, '-c', CONVERT, str(path)], cwd=ROOT, stdout=subprocess.PIPE, text=True, creationflags=NO_WINDOW,
                           env=dict(os.environ, QT_QPA_PLATFORM='offscreen', PYTHONPATH=str(ROOT)))
    folder, end = guard.root / safety.CONVERTED, time.monotonic() + 30
    try:
        while not [part for part in folder.glob('.multitool-*/*') if part.stat().st_size]:
            assert app.poll() is None and time.monotonic() < end
            time.sleep(0.005)
    finally:
        app.kill()
        said = app.communicate()[0]
    assert 'begun' in said and 'done' not in said
    assert same_bytes(path) == before and not [made for made in folder.iterdir() if not made.name.startswith('.')]
    end = time.monotonic() + 10
    while time.monotonic() < end:                   # FFmpeg ends with it, a moment later
        if guard.sweep_workspaces(max_age=-1):
            break
        time.sleep(0.05)
    assert not list(folder.glob('.multitool-*')) and guard.entries() == []
    assert to_wav(sources / 'tone.flac', guard).is_file()          # and the next conversion is as usual
