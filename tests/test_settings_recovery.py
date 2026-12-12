"""A damaged settings.json is kept (not destroyed by the next save) and the owner is told once (audit 12 Dec 2026)."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from app import texts
from app.window import MainWindow
from core import settings
from core.settings import DEFAULTS, Settings


def broken_files(folder: Path):
    return sorted(folder.glob('settings.broken-*.json'))


def test_missing_file_is_a_normal_first_start(tmp_path):
    path = tmp_path / 'settings.json'
    store = Settings(path)
    assert store.problem is None
    assert store.get('animations') == DEFAULTS['animations']
    assert not path.exists() and not broken_files(tmp_path)


def test_good_file_loads_without_a_problem(tmp_path):
    path = tmp_path / 'settings.json'
    path.write_text(json.dumps({'parallel_downloads': 7}), 'utf-8')
    store = Settings(path)
    assert store.problem is None and store.get('parallel_downloads') == 7
    assert not broken_files(tmp_path)


@pytest.mark.parametrize('content', [b'{"parallel_downloads": 7', b'', b'[1, 2, 3]', b'"just text"', b'\xff\xfe\x00bad'])
def test_damaged_file_is_kept_and_defaults_are_used(tmp_path, content):
    path = tmp_path / 'settings.json'
    path.write_bytes(content)
    store = Settings(path)
    kind, kept, _detail = store.problem
    assert kind == 'damaged' and kept is not None
    assert kept.read_bytes() == content                      # the old file is untouched, just under a new name
    assert not path.exists()
    assert store.get('parallel_downloads') == DEFAULTS['parallel_downloads']
    store.set('parallel_downloads', 5)                       # saving afterwards does not touch the kept copy
    assert json.loads(path.read_text('utf-8'))['parallel_downloads'] == 5
    assert kept.read_bytes() == content


def test_two_damaged_files_in_a_row_keep_both(tmp_path):
    path = tmp_path / 'settings.json'
    path.write_bytes(b'{one')
    first = Settings(path).problem[1]
    path.write_bytes(b'{two')
    second = Settings(path).problem[1]
    assert first != second and first.read_bytes() == b'{one' and second.read_bytes() == b'{two'
    assert len(broken_files(tmp_path)) == 2


def test_damaged_file_that_cannot_be_set_aside_is_not_overwritten(tmp_path, monkeypatch):
    path = tmp_path / 'settings.json'
    path.write_bytes(b'{broken')

    def refuse(*args, **kwargs):
        raise PermissionError('no')

    monkeypatch.setattr(os, 'replace', refuse)
    store = Settings(path)
    assert store.problem[0] == 'damaged' and store.problem[1] is None
    store.set('parallel_downloads', 9)                       # works in memory, but nothing is written
    assert store.get('parallel_downloads') == 9
    assert path.read_bytes() == b'{broken'


def test_unreadable_file_is_left_alone_and_not_overwritten(tmp_path, monkeypatch):
    path = tmp_path / 'settings.json'
    path.write_text(json.dumps({'parallel_downloads': 7}), 'utf-8')
    real = Path.read_bytes

    def locked(self, *args, **kwargs):
        if self.name == 'settings.json':
            raise PermissionError('in use')
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, 'read_bytes', locked)
    store = Settings(path)
    assert store.problem[0] == 'unreadable'
    store.set('animations', False)
    monkeypatch.setattr(Path, 'read_bytes', real)
    assert json.loads(path.read_text('utf-8')) == {'parallel_downloads': 7}
    assert not broken_files(tmp_path)


@pytest.mark.parametrize('problem, words', [
    (('damaged', Path('settings.broken-20261212-101500.json'), 'x'), 'settings.broken-20261212-101500.json'),
    (('damaged', None, 'x'), 'will not save changes'),
    (('unreadable', None, 'x'), 'could not be read right now'),
])
def test_window_tells_the_owner_once(qtbot, problem, words):
    window = MainWindow()
    qtbot.addWidget(window)
    qtbot.waitUntil(lambda: not any(job.active for job in window.jobs.jobs), timeout=5000)   # a running job's words win
    window.settings.problem = problem
    window.report_settings_problem()
    assert words in window.bottom_bar.text.text()
    assert window.settings.problem is None                   # said once
    window.bottom_bar.show_message('other')
    window.report_settings_problem()
    assert window.bottom_bar.text.text() == 'other'


def test_texts_exist_in_both_languages():
    from app import texts_es_mx
    for name in ('SETTINGS_DAMAGED', 'SETTINGS_DAMAGED_NOT_KEPT', 'SETTINGS_UNREADABLE'):
        english, spanish = getattr(texts, name), getattr(texts_es_mx, name)
        assert english and spanish and english != spanish
        assert ('{name}' in english) == ('{name}' in spanish)
