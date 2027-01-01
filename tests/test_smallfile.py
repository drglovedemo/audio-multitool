"""The app's own small files are replaced whole or not at all (core/smallfile.py)."""
import json
import os
import threading

import pytest

from core import smallfile


def beside(path):
    return sorted(other.name for other in path.parent.iterdir() if other.is_file() and other != path)


def test_odd_names_come_back_and_readable_text_stays_readable():
    plain, odd = {'folder': 'Música ♫'}, {'folder': 'half \ud83d', 'other': 'Música'}
    assert 'Música ♫'.encode() in smallfile.to_json(plain)
    assert json.loads(smallfile.to_json(plain, indent=2)) == plain
    assert json.loads(smallfile.to_json(odd).decode('utf-8')) == odd


def test_the_folder_is_made_and_nothing_else_is_left(tmp_path):
    path = tmp_path / 'new' / 'list.json'
    smallfile.write(path, b'one')
    smallfile.write(path, b'two', to_disk=True)
    assert path.read_bytes() == b'two' and beside(path) == []


@pytest.mark.parametrize('step', ['replace', 'fsync'])
def test_a_failed_write_leaves_the_old_file_and_nothing_else(tmp_path, monkeypatch, step):
    path = tmp_path / 'list.json'
    path.write_bytes(b'old')

    def refuse(*args):
        raise OSError(28, 'No space left on device')
    monkeypatch.setattr(os, step, refuse)
    with pytest.raises(OSError):
        smallfile.write(path, b'new', patience=0.1, to_disk=True)
    assert path.read_bytes() == b'old' and beside(path) == []


def test_a_busy_file_is_tried_again_for_as_long_as_asked(tmp_path, monkeypatch):
    path, real, refused = tmp_path / 'list.json', os.replace, []

    def busy(source, target):
        if len(refused) < 3:
            refused.append(1)
            raise PermissionError(13, 'in use')
        return real(source, target)
    monkeypatch.setattr(os, 'replace', busy)
    with pytest.raises(PermissionError):
        smallfile.write(path, b'1')
    assert len(refused) == 1 and not path.exists()
    smallfile.write(path, b'2', patience=10)
    assert len(refused) == 3 and path.read_bytes() == b'2' and beside(path) == []


def test_two_writers_at_once_never_mix_their_files(tmp_path):
    """Two threads (the results of BPM & Key) or two copies of the app: one of them wins, whole."""
    path, problems = tmp_path / 'list.json', []
    contents = {letter * 200_000 for letter in (b'a', b'b', b'c')}

    def work(data):
        try:
            for _ in range(15):
                smallfile.write(path, data, patience=10)
                assert smallfile.patiently(path.read_bytes, 10) in contents
        except BaseException as error:
            problems.append(error)
    threads = [threading.Thread(target=work, args=(data,)) for data in contents]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert not problems and path.read_bytes() in contents and beside(path) == []


def test_what_an_ended_run_left_behind_is_cleared_later(tmp_path):
    path = tmp_path / 'list.json'
    old, fresh, other = (tmp_path / name for name in ('list.json.0badcafe.tmp', 'list.json.feedbeef.tmp', 'another.json.0badcafe.tmp'))
    for left in (old, fresh, other):
        left.write_bytes(b'half')
    for left in (old, other):
        os.utime(left, (1_000_000_000, 1_000_000_000))
    smallfile.write(path, b'new')
    assert beside(path) == [other.name, fresh.name]     # (the fresh one may belong to another copy of the app)


def test_of_the_lists_only_the_newest_is_written(tmp_path):
    kept = smallfile.ListFile(tmp_path / 'list.json', lambda entry: 'n' in entry, 'a list')
    kept.write([{'n': 1}])
    kept.write([{'n': 2}, {'x': 1}])
    kept._write([{'n': 1}], 1)              # a slow thread arriving late
    assert kept.read() == [{'n': 2}]
    kept.write([])
    assert not kept.path.exists() and kept.read() == []
    kept.path.write_text('[' * 100_000)
    assert kept.read() == []
