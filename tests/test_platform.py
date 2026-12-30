"""The parts that differ between Windows and Mac: settings folder, program folders, Finder, cancel, icons, launcher."""
import os
import shlex
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from core import icons, proc, system, theme, widgets

posix_only = pytest.mark.skipif(os.name == 'nt', reason='process groups are for Mac/Linux')


def test_mac_settings_folder(monkeypatch):
    monkeypatch.setattr(system, 'IS_MAC', True)
    assert system.app_data_dir('Audio Multitool') == Path.home() / 'Library' / 'Application Support' / 'Audio Multitool'


def test_windows_settings_folder(monkeypatch):
    monkeypatch.setattr(system, 'IS_MAC', False)
    monkeypatch.setenv('APPDATA', 'X:/Roaming')
    assert system.app_data_dir('Audio Multitool') == Path('X:/Roaming') / 'Audio Multitool'


def test_program_folders_added_to_path_on_mac(monkeypatch, tmp_path):
    folder = tmp_path / 'brewbin'
    folder.mkdir()
    monkeypatch.setattr(system, 'IS_MAC', True)
    monkeypatch.setattr(system, 'MAC_PROGRAM_DIRS', (str(folder), str(tmp_path / 'missing')))
    monkeypatch.setenv('PATH', '/usr/bin')
    system.add_program_dirs()
    system.add_program_dirs()                       # twice: no duplicates
    parts = os.environ['PATH'].split(os.pathsep)
    assert str(folder) in parts and parts.count(str(folder)) == 1
    assert str(tmp_path / 'missing') not in parts   # only folders that exist


def test_path_untouched_off_mac(monkeypatch, tmp_path):
    monkeypatch.setattr(system, 'IS_MAC', False)
    monkeypatch.setenv('PATH', '/usr/bin')
    system.add_program_dirs()
    assert os.environ['PATH'] == '/usr/bin'


def test_show_in_finder(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(system, 'IS_MAC', True)
    monkeypatch.setattr(subprocess, 'Popen', lambda args, *a, **k: calls.append(args))
    song = tmp_path / 'song.mp3'
    song.write_bytes(b'x')
    assert widgets.show_file(song) and widgets.open_folder(tmp_path) and widgets.show_file(tmp_path)
    assert calls == [['open', '-R', str(song)], ['open', str(tmp_path)], ['open', str(tmp_path)]]


def test_show_in_explorer(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(system, 'IS_MAC', False)
    monkeypatch.setattr(system, 'IS_WINDOWS', True)
    monkeypatch.setattr(subprocess, 'Popen', lambda args, *a, **k: calls.append(args))
    monkeypatch.setattr(widgets.os, 'startfile', lambda path: calls.append(['startfile', path]), raising=False)
    song = tmp_path / 'song.mp3'
    song.write_bytes(b'x')
    assert widgets.show_file(song) and widgets.open_folder(tmp_path)
    assert calls == [['explorer', '/select,', str(song)], ['startfile', str(tmp_path)]]


def test_points_scaled_for_mac():
    assert theme.scale_points('a { font-size: 10pt; } b { font-size: 8.5pt; }', 1.5) == \
        'a { font-size: 15.0pt; } b { font-size: 12.8pt; }'
    assert theme.scale_points('font-size: 10pt', 1.0) == 'font-size: 10pt'


def test_every_sidebar_icon_is_drawn(qapp):
    for key in ('downloader', 'library', 'converter', 'analyzer', 'settings'):
        pixmap = icons.line_icon(key, '#ffffff')
        assert pixmap is not None and not pixmap.isNull()
        assert any(pixmap.toImage().pixelColor(x, y).alpha() for x in range(36) for y in range(36))   # not blank
    assert icons.line_icon('nothing', '#ffffff') is None


def test_sidebar_icons_are_lucide_on_every_system(qapp):
    """One icon set everywhere (v.8.5.0): no Windows icon font, so a Mac shows the same icons."""
    assert not widgets.glyph_icon('library', '#888888', '#ffffff').isNull()
    assert not hasattr(theme, 'icon_font_family') and not hasattr(theme, 'ICON_FONT')


@posix_only
def test_cancel_stops_the_whole_process_tree(tmp_path):
    """Cancelling must also stop what the program started (yt-dlp starts ffmpeg)."""
    marker = tmp_path / 'child.pid'
    script = f"sleep 60 & echo $! > '{marker}'; wait"
    token = proc.CancelToken()
    threading.Timer(1.0, token.cancel).start()
    with pytest.raises(proc.Cancelled):
        proc.stream(['sh', '-c', script], cancel=token)
    child = int(marker.read_text())
    for _ in range(40):
        try:
            os.kill(child, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    os.kill(child, 9)
    pytest.fail('the program started by the cancelled program was still running')


def test_launcher_script_quotes_paths():
    from app import shortcut
    script = shortcut.launcher_script("/a b/it's/python")
    assert script.startswith('#!/bin/sh\n')
    exec_line = next(line for line in script.splitlines() if line.startswith('exec '))
    words = shlex.split(exec_line)                  # what the shell will really see
    assert words[1] == "/a b/it's/python" and words[2].endswith('run.pyw') and words[3] == '$@'
    assert words[4:6] == ['>>', str(shortcut.LOG_FILE)]


@pytest.mark.skipif(sys.platform == 'win32', reason='Windows cannot make a program file')
def test_mac_app_is_built(qapp, tmp_path):
    from app import shortcut
    bundle = shortcut.create_mac(tmp_path)
    assert (bundle / 'Contents' / 'Resources' / 'AppIcon.icns').stat().st_size > 1000
    assert (bundle / 'Contents' / 'Resources' / 'Assets.car').is_file()
    assert b'CFBundleIconName' in (bundle / 'Contents' / 'Info.plist').read_bytes()
    launcher = bundle / 'Contents' / 'MacOS' / 'AudioMultitool'
    assert os.access(launcher, os.X_OK)
    assert b'<string>Audio Multitool</string>' in (bundle / 'Contents' / 'Info.plist').read_bytes()


def test_mac_hidden_copies_are_not_songs(tmp_path):
    from core import media
    from tools.library import logic as library
    (tmp_path / 'a.mp3').write_bytes(b'x')
    (tmp_path / '._a.mp3').write_bytes(b'x')          # the invisible copy Macs leave on some drives
    assert [p.name for p in media.collect([tmp_path])[0]] == ['a.mp3']
    assert [p.name for p in library.collect([tmp_path])[0]] == ['a.mp3']


def test_https_context_always_has_certificates_and_checks_them():
    """python.org Python on a Mac has no certificates of its own: artwork downloads failed (V3.35 fix)."""
    import ssl
    from core import system
    context = system.ssl_context()
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    if system.IS_MAC:
        assert context.cert_store_stats()['x509_ca'] > 0
