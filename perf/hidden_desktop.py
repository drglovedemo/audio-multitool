"""Start a program on an invisible Windows desktop: the real Windows drawing, and nothing on the screen (Windows only).

A desktop made with CreateDesktop is a separate surface the user never sees; windows opened there cannot take the focus.
``run`` returns a ``Program`` with poll/wait/terminate like subprocess."""
from __future__ import annotations

import ctypes
import subprocess
import time
from ctypes import wintypes

NAME = 'multitool-perf'
UNICODE_ENVIRONMENT, NO_WINDOW = 0x400, 0x08000000
_kernel = ctypes.WinDLL('kernel32', use_last_error=True)
_user = ctypes.WinDLL('user32', use_last_error=True)
_user.CreateDesktopW.restype = wintypes.HANDLE
_user.CreateDesktopW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                                 ctypes.c_void_p]
_desktop = None


class STARTUPINFO(ctypes.Structure):
    _fields_ = [('cb', wintypes.DWORD), ('r', wintypes.LPWSTR), ('desktop', wintypes.LPWSTR), ('title', wintypes.LPWSTR),
                *[(n, wintypes.DWORD) for n in ('x', 'y', 'w', 'h', 'cx', 'cy', 'fill', 'flags')],
                ('show', wintypes.WORD), ('cb2', wintypes.WORD), ('r2', ctypes.c_void_p),
                ('stdin', wintypes.HANDLE), ('stdout', wintypes.HANDLE), ('stderr', wintypes.HANDLE)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [('process', wintypes.HANDLE), ('thread', wintypes.HANDLE), ('pid', wintypes.DWORD),
                ('tid', wintypes.DWORD)]


class Program:
    def __init__(self, info):
        self.handle, self.pid = info.process, info.pid
        _kernel.CloseHandle(wintypes.HANDLE(info.thread))

    def poll(self):
        code = wintypes.DWORD()
        _kernel.GetExitCodeProcess(wintypes.HANDLE(self.handle), ctypes.byref(code))
        return None if code.value == 259 else code.value

    def wait(self, timeout=60):
        end = time.time() + timeout
        while self.poll() is None:
            if time.time() > end:
                raise TimeoutError(self.pid)
            time.sleep(0.005)
        return self.poll()

    def terminate(self):
        if self.poll() is None:
            _kernel.TerminateProcess(wintypes.HANDLE(self.handle), 1)


def take_turn():
    """Wait until no other timing run is busy; the turn ends with this process. Two at once would slow each other."""
    _kernel.CreateMutexW.restype = wintypes.HANDLE
    mutex = _kernel.CreateMutexW(None, False, 'multitool-perf-turn')
    _kernel.WaitForSingleObject(wintypes.HANDLE(mutex), 0xFFFFFFFF)


def run(args, env: dict, cwd=None) -> Program:
    global _desktop
    if _desktop is None:
        _desktop = _user.CreateDesktopW(NAME, None, None, 0, 0x10000000, None)
        if not _desktop:
            raise ctypes.WinError(ctypes.get_last_error())
    env = {k: v for k, v in env.items() if k != 'PYTHONDONTWRITEBYTECODE'}      # a real start has its code compiled
    info = STARTUPINFO(cb=ctypes.sizeof(STARTUPINFO), desktop=NAME)
    made = PROCESS_INFORMATION()
    block = ctypes.create_unicode_buffer('\0'.join(f'{k}={v}' for k, v in sorted(env.items())) + '\0\0')
    line = ctypes.create_unicode_buffer(subprocess.list2cmdline([str(a) for a in args]))
    if not _kernel.CreateProcessW(None, line, None, None, False, UNICODE_ENVIRONMENT | NO_WINDOW, block,
                                  str(cwd) if cwd else None, ctypes.byref(info), ctypes.byref(made)):
        raise ctypes.WinError(ctypes.get_last_error())
    return Program(made)
