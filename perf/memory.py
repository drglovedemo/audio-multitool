"""What this process uses of the computer now: memory, threads, and on Windows handles and window objects. No package is needed."""
from __future__ import annotations

import os
import subprocess
import sys
import threading


def now() -> dict[str, float]:
    """``MB``: memory of its own (Windows: private bytes, all that is set aside for it, also what was never used; Mac and Linux: what it has in memory).
    ``threads``: all of them (Mac and Linux: Python's). Windows also ``ram`` (MB really in memory), ``handles``, and what it asked of the screen: ``gdi``
    and ``user``."""
    if sys.platform != 'win32':
        size = subprocess.run(['ps', '-o', 'rss=', '-p', str(os.getpid())], capture_output=True, text=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
        return {'MB': round(int(size) / 1024, 1), 'threads': threading.active_count()}
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD),
                    *((name, ctypes.c_size_t) for name in ('PeakWorkingSetSize', 'WorkingSetSize', 'QuotaPeakPagedPoolUsage', 'QuotaPagedPoolUsage',
                                                          'QuotaPeakNonPagedPoolUsage', 'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage',
                                                          'PrivateUsage'))]
    class Process(ctypes.Structure):
        _fields_ = [('size', wintypes.DWORD), ('usage', wintypes.DWORD), ('pid', wintypes.DWORD), ('heap', ctypes.c_void_p), ('module', wintypes.DWORD),
                    ('threads', wintypes.DWORD), ('parent', wintypes.DWORD), ('base', wintypes.LONG), ('flags', wintypes.DWORD), ('name', ctypes.c_wchar * 260)]
    kernel, user = ctypes.WinDLL('kernel32'), ctypes.WinDLL('user32')
    kernel.GetCurrentProcess.restype = wintypes.HANDLE          # a 64-bit handle; the default int return cut it short and the call failed (0 MB)
    me, counters, handles = wintypes.HANDLE(kernel.GetCurrentProcess()), Counters(), wintypes.DWORD()
    counters.cb = ctypes.sizeof(Counters)
    kernel.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    kernel.K32GetProcessMemoryInfo(me, ctypes.byref(counters), counters.cb)
    kernel.GetProcessHandleCount(me, ctypes.byref(handles))
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    every, one = wintypes.HANDLE(kernel.CreateToolhelp32Snapshot(2, 0)), Process(size=ctypes.sizeof(Process))
    more = kernel.Process32FirstW(every, ctypes.byref(one))
    while more and one.pid != os.getpid():
        more = kernel.Process32NextW(every, ctypes.byref(one))
    kernel.CloseHandle(every)
    return {'MB': round(counters.PrivateUsage / 2**20, 1), 'ram': round(counters.WorkingSetSize / 2**20, 1), 'threads': one.threads, 'handles': handles.value,
            'gdi': user.GetGuiResources(me, 0), 'user': user.GetGuiResources(me, 1)}
