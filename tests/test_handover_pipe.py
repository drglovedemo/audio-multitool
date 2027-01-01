"""Windows: a pipe's name belongs to whoever takes it first, on the whole computer. What a start of the app gives to a pipe that another
account (or a service) opened under the app's name."""
from __future__ import annotations

import contextlib
import ctypes
import json
import os
import threading
import uuid

import pytest

from app import handover, single
from core import system

pytestmark = pytest.mark.skipif(not system.IS_WINDOWS, reason='named pipes are Windows\' own')
IDENTIFICATION = 1          # SECURITY_IMPERSONATION_LEVEL: the other side may see who asks; 2 (impersonation): it may act as them


class Listener:
    """Somebody listening under ``name``: keeps what it was sent, and how far it could act as the one who sent it."""

    def __init__(self, name: str):
        import _winapi
        self.got, self.level = b'', None
        self.pipe = _winapi.CreateNamedPipe(rf'\\.\pipe\{name}', _winapi.PIPE_ACCESS_DUPLEX, _winapi.PIPE_WAIT, 1, 4096, 4096, 0, 0)
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self):
        import _winapi
        with contextlib.suppress(OSError):      # it was quicker: connected already, or gone again
            _winapi.ConnectNamedPipe(self.pipe)
        try:
            self.got = _winapi.ReadFile(self.pipe, 4096)[0]
            self.level = self._level()
            _winapi.WriteFile(self.pipe, b'ok\n')
        except OSError:                         # it left without a word
            pass
        finally:
            _winapi.CloseHandle(self.pipe)

    def _level(self) -> int:
        from ctypes import wintypes
        advapi, kernel = ctypes.WinDLL('advapi32', use_last_error=True), ctypes.WinDLL('kernel32')
        kernel.GetCurrentThread.restype = wintypes.HANDLE
        token, level, size = wintypes.HANDLE(), wintypes.DWORD(), wintypes.DWORD()
        assert advapi.ImpersonateNamedPipeClient(wintypes.HANDLE(self.pipe))
        try:
            opened = advapi.OpenThreadToken(wintypes.HANDLE(kernel.GetCurrentThread()), 0x8, True, ctypes.byref(token))
        finally:
            advapi.RevertToSelf()
        assert opened
        assert advapi.GetTokenInformation(token, 9, ctypes.byref(level), 4, ctypes.byref(size))      # TokenImpersonationLevel
        kernel.CloseHandle(token)
        return level.value


@pytest.fixture
def name():
    return f'AudioMultitoolTest-{uuid.uuid4().hex[:12]}'


def test_the_running_copy_gets_the_files_but_may_not_act_as_the_sender(name):
    there = Listener(name)
    assert handover.send(['C:/Music/a.mp3'], name)
    there.thread.join(5)
    assert json.loads(there.got)['files'] == ['C:/Music/a.mp3']
    assert there.level == IDENTIFICATION


def test_a_pipe_of_another_sign_in_gets_nothing(name, monkeypatch):
    """Another account that is signed in, or a service: each has a session of its own."""
    there = Listener(name)
    monkeypatch.setattr(handover, '_session', lambda: 4242)
    assert not handover.send(['C:/Music/a.mp3'], name)
    there.thread.join(5)
    assert there.got == b''


def test_the_second_way_with_qt_tells_another_sign_in_nothing_either(name, monkeypatch, qapp):
    there = Listener(name)
    monkeypatch.setattr(handover, '_session', lambda: 4242)
    assert not single.send(name, ['C:/Music/a.mp3'])
    there.thread.join(5)
    assert there.got == b''


def test_the_second_way_still_reaches_the_running_copy(name, qapp):
    there = Listener(name)
    assert single.send(name, ['C:/Music/a.mp3'])
    there.thread.join(5)
    assert json.loads(there.got)['files'] == ['C:/Music/a.mp3']


def test_this_programs_own_session_is_known():
    own = ctypes.c_ulong()
    assert ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(own)) and handover._session() == own.value
