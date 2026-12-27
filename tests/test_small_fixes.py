"""v.8.5.1 small fixes: a failure setting the Mac menu name is logged (old audit #10), and every GitHub workflow asks
for the least access (read-only code)."""
import ctypes
import logging
from pathlib import Path

from core import system

WORKFLOWS = Path(__file__).resolve().parent.parent / '.github' / 'workflows'


def test_a_failed_mac_menu_name_is_logged_not_hidden(monkeypatch, caplog):
    monkeypatch.setattr(system, 'IS_MAC', True)

    def broken(*args, **kwargs):
        raise OSError('no objc here')
    monkeypatch.setattr(ctypes.cdll, 'LoadLibrary', broken)
    with caplog.at_level(logging.WARNING, logger='core.system'):
        system.set_mac_app_name('Audio Multitool')                 # still returns normally: the name is cosmetic
    assert 'Audio Multitool' in caplog.text and 'no objc here' in caplog.text


def test_the_menu_name_does_nothing_and_logs_nothing_off_a_mac(monkeypatch, caplog):
    monkeypatch.setattr(system, 'IS_MAC', False)
    with caplog.at_level(logging.WARNING, logger='core.system'):
        system.set_mac_app_name('Audio Multitool')
    assert caplog.text == ''


# The only right to change anything: restarting runs that GitHub cancelled for want of a machine
MAY_WRITE = {'restart-lost-jobs.yml': ['  actions: write']}


def test_every_workflow_has_read_only_permissions():
    files = sorted(WORKFLOWS.glob('*.yml'))
    assert files
    for workflow in files:
        lines = workflow.read_text(encoding='utf-8').splitlines()
        assert 'permissions:' in lines, f'{workflow.name} has no permissions block'
        block = lines[lines.index('permissions:') + 1:][:2]
        assert block[0] == '  contents: read', workflow.name
        writes = [line for line in lines if 'write' in line and not line.lstrip().startswith('#')]
        assert writes == MAY_WRITE.get(workflow.name, []), workflow.name
