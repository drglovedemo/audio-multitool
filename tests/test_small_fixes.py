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


def test_every_workflow_has_read_only_permissions():
    files = sorted(WORKFLOWS.glob('*.yml'))
    assert files
    for workflow in files:
        lines = workflow.read_text(encoding='utf-8').splitlines()
        assert 'permissions:' in lines, f'{workflow.name} has no permissions block'
        block = lines[lines.index('permissions:') + 1:][:2]
        assert block[0] == '  contents: read', workflow.name
        writes = [line for line in lines if 'write' in line and not line.lstrip().startswith('#')]
        assert writes == [], workflow.name


def test_nothing_runs_on_githubs_own_machines_or_by_itself():
    """The owner's rule (30 December 2026): Windows on the owner's PC, the Mac on GetMac, whose minutes are limited."""
    for workflow in WORKFLOWS.glob('*.yml'):
        lines = [line.strip() for line in workflow.read_text(encoding='utf-8').splitlines() if not line.lstrip().startswith('#')]
        assert {line for line in lines if line.startswith('runs-on:')} == {'runs-on: getmac'}, workflow.name
        assert not {'push:', 'pull_request:', 'pull_request_target:', 'schedule:', 'workflow_run:'} & set(lines), workflow.name
