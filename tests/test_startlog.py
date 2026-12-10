"""Start-up timing log (core/startlog.py) and the Python that "Open with" and the shortcut start (V6.9)."""
from pathlib import Path

from app import shortcut
from core import settings, startlog


def reset(monkeypatch):
    monkeypatch.setattr(startlog, '_started', None)
    monkeypatch.setattr(startlog, '_steps', [])
    monkeypatch.setattr(startlog, '_done', False)


def test_nothing_is_written_unless_begun(monkeypatch):
    reset(monkeypatch)
    startlog.note('Qt loaded')
    startlog.finish('first sound')
    assert not (settings.config_path().parent / startlog.FILE_NAME).exists()


def test_one_line_per_start_in_order_and_kept_short(monkeypatch):
    log = settings.config_path().parent / startlog.FILE_NAME
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_bytes(b''.join(b'old %d\n' % i for i in range(startlog.KEEP + 5)))
    reset(monkeypatch)
    startlog.begin()
    startlog.note('Qt loaded')
    startlog.note('Qt loaded')                  # a step is noted once
    startlog.finish('first sound')
    startlog.finish('no sound yet')             # only the first finish counts
    startlog.note('late')
    lines = log.read_bytes().decode().splitlines()
    assert len(lines) == startlog.KEEP
    last = lines[-1]
    assert last.count('Qt loaded') == 1 and 'first sound' in last
    assert 'no sound yet' not in last and 'late' not in last
    assert last.index('Python running') < last.index('Qt loaded') < last.index('first sound')
    assert b'\r\n' not in log.read_bytes()


def test_pythonw_prefers_the_projects_own_python(monkeypatch, tmp_path):
    venv = tmp_path / '.venv' / 'Scripts'
    venv.mkdir(parents=True)
    (venv / 'pythonw.exe').write_bytes(b'')
    monkeypatch.setattr(shortcut, 'ROOT', tmp_path)
    assert shortcut.pythonw() == venv / 'pythonw.exe'
    monkeypatch.setattr(shortcut, 'ROOT', tmp_path / 'elsewhere')
    assert shortcut.pythonw() != venv / 'pythonw.exe'
    assert isinstance(shortcut.pythonw(), Path)
