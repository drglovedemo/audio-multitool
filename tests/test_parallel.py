"""Working on several files at once: same results, order, errors and Cancel as one at a time."""
import json
import struct
import threading
import time

import pytest

from core import parallel, tags
from core.errors import Cancelled, TagError
from core.proc import CancelToken
from core.safety import MANIFEST, OutputGuard


def test_results_keep_order_and_errors_dont_stop_others():
    def fn(index, value):
        time.sleep(0.02 * (5 - index))      # later items finish first
        if value == 'bad':
            raise TagError('bad file')
        return value.upper()

    outcomes = parallel.run_all(fn, ['a', 'b', 'bad', 'd', 'e'], workers=4)
    assert outcomes[:2] == ['A', 'B'] and outcomes[3:] == ['D', 'E']
    assert isinstance(outcomes[2], TagError)


def test_runs_at_most_workers_at_once():
    lock, running, peak = threading.Lock(), [0], [0]

    def fn(index, value):
        with lock:
            running[0] += 1
            peak[0] = max(peak[0], running[0])
        time.sleep(0.03)
        with lock:
            running[0] -= 1
        return value

    assert parallel.run_all(fn, range(12), workers=3) == list(range(12))
    assert peak[0] == 3


def test_cancel_leaves_the_rest_unstarted():
    token = CancelToken()
    started = []

    def fn(index, value):
        started.append(index)
        if index == 1:
            token.cancel()
        time.sleep(0.02)
        token.check()
        return value

    outcomes = parallel.run_all(fn, range(10), workers=2, cancel=token)
    assert len(started) <= 3
    assert all(isinstance(o, Cancelled) or o is parallel.NOT_RUN or o == i for i, o in enumerate(outcomes))
    assert outcomes[-1] is parallel.NOT_RUN


def test_a_bug_is_raised_not_hidden():
    def fn(index, value):
        if index == 2:
            raise ZeroDivisionError('bug')
        return value

    with pytest.raises(ZeroDivisionError):
        parallel.run_all(fn, range(6), workers=3)
    with pytest.raises(ZeroDivisionError):
        parallel.run_all(fn, range(6), workers=1)


def test_one_worker_is_a_plain_loop():
    seen = []
    parallel.run_all(lambda i, v: seen.append(threading.current_thread()), range(3), workers=1)
    assert set(seen) == {threading.current_thread()}


def test_name_order_publishes_same_names_in_list_order():
    order = parallel.NameOrder(['a.mp3', 'b.mp3', 'a.mp3', 'a.mp3'])
    published = []

    def fn(index, value):
        try:
            time.sleep({0: 0.15, 1: 0.0, 2: 0.0, 3: 0.05}[index])
            with order.turn(index):
                published.append(index)
        finally:
            order.finish(index)

    parallel.run_all(fn, range(4), workers=4)
    # b.mp3 never waits; the a.mp3 items publish 0, then 2, then 3, although 0 finishes last.
    assert published.index(1) == 0
    assert [i for i in published if i != 1] == [0, 2, 3]


def test_workers_from_settings(isolated_settings):
    assert parallel.file_workers() == parallel.auto_files()
    assert 2 <= parallel.auto_files() <= 8
    isolated_settings.set('parallel_files', 3)
    isolated_settings.set('parallel_downloads', 1)
    assert parallel.file_workers() == 3 and parallel.download_workers() == 1
    isolated_settings.set('parallel_files', 'nonsense')
    assert parallel.file_workers() == parallel.auto_files()


def test_progress_is_the_average_of_items():
    seen = []
    meter = parallel.Progress(4, seen.append)
    meter.set(0, 100)
    meter.set(1, 50)
    meter.set(2, None)
    assert seen == [25.0, 37.5]


# ---------- the manifest is cached, but never stale ----------

def test_manifest_cache_sees_outside_changes(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    with guard.workspace('Tagged') as temp:
        (temp / 'a.txt').write_text('a')
        made = guard.finalize(temp / 'a.txt', guard.folder('Tagged'), 'a.txt')
    assert guard.is_own(made)
    # Another copy of the app (or a person) rewrites the manifest: the change is seen at once.
    manifest = guard.root / MANIFEST
    manifest.write_text(json.dumps({}), 'utf-8')
    assert not guard.is_own(made)
    other = OutputGuard(tmp_path / 'Out')
    guard.record(made, kind='test')
    assert other.is_own(made) and guard.is_own(made)


def test_manifest_copies_are_independent(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    with guard.workspace('Tagged') as temp:
        (temp / 'a.txt').write_text('a')
        guard.finalize(temp / 'a.txt', guard.folder('Tagged'), 'a.txt')
    with guard._lock:
        guard._load().clear()
    assert len(guard.entries()) == 1


def test_records_from_many_threads_are_all_kept(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')

    def make(index, _):
        with guard.workspace('Tagged') as temp:
            (temp / 'x.txt').write_text(str(index))
            return guard.finalize(temp / 'x.txt', guard.folder('Tagged'), 'x.txt')

    paths = parallel.run_all(make, range(20), workers=8)
    assert len({p.name for p in paths}) == 20
    assert len(guard.entries()) == 20 and all(guard.is_own(p) for p in paths)


# ---------- WAV / AIFF text chunks are read without reading the audio ----------

def _riff(chunks):
    body = b'WAVE' + b''.join(cid + struct.pack('<I', len(data)) + data + (b'\x00' if len(data) & 1 else b'')
                              for cid, data in chunks)
    return b'RIFF' + struct.pack('<I', len(body)) + body


def test_legacy_text_after_a_large_data_chunk(tmp_path, monkeypatch):
    info = b'INFO' + b'INAM' + struct.pack('<I', 5) + b'Song\x00' + b'\x00' + b'IART' + struct.pack('<I', 4) + b'Band'
    path = tmp_path / 'big.wav'
    path.write_bytes(_riff([(b'fmt ', b'\x00' * 16), (b'data', b'\x01' * 3_000_001), (b'LIST', info)]))
    reads = []
    real_open = open

    class Counting:
        def __init__(self, handle):
            self.handle = handle

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.handle.close()

        def read(self, size=-1):
            data = self.handle.read(size)
            reads.append(len(data))
            return data

        def __getattr__(self, name):
            return getattr(self.handle, name)

    monkeypatch.setattr(tags, 'open', lambda *a, **k: Counting(real_open(*a, **k)), raising=False)
    assert tags.read_legacy_text(path) == {'title': 'Song', 'artist': 'Band'}
    assert sum(reads) < 1000


def test_legacy_text_ignores_broken_files(tmp_path):
    path = tmp_path / 'cut.wav'
    path.write_bytes(_riff([(b'fmt ', b'\x00' * 16)]) + b'LIST' + struct.pack('<I', 999))
    assert tags.read_legacy_text(path) == {}
    path.write_bytes(b'not a wav file at all')
    assert tags.read_legacy_text(path) == {}
