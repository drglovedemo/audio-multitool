"""Keep the hidden screenshot tool quiet (development tool, not part of the app).

``shots_qt.py`` draws on the normal Windows platform (so fonts look as in the app). There, Qt's Windows plugin plays the
Windows alert sound whenever a scene shows a warning or information box (``PlaySoundW``, "SystemExclamation" etc.)
and ``QApplication.beep()`` plays the default beep (``MessageBeep``). Running the pictures a few times in a row made the
owner's PC ding every few seconds. ``mute()`` replaces those two Windows calls with "do nothing" **in this process
only**; the app itself, other programs and the computer's sound settings are not touched. Mac and Linux: nothing to do.
"""
from __future__ import annotations

import os
import sys

muted_calls = 0          # how many sounds were swallowed (tests read it)
_keep = []               # the replacement functions must stay alive as long as the process


def _swallow(*_args):
    global muted_calls
    muted_calls += 1
    return 1             # TRUE: "the sound played", so callers carry on as normal


def mute() -> bool:
    """Silence MessageBeep and PlaySound for this process. Returns True if done; never raises."""
    if os.name != 'nt' or sys.maxsize <= 2 ** 32 or _keep:
        return bool(_keep)
    try:
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.LoadLibraryW.restype = wintypes.HMODULE
        kernel.LoadLibraryW.argtypes = [wintypes.LPCWSTR]
        kernel.GetProcAddress.restype = ctypes.c_void_p
        kernel.GetProcAddress.argtypes = [wintypes.HMODULE, ctypes.c_char_p]
        kernel.VirtualProtect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD,
                                          ctypes.POINTER(wintypes.DWORD)]
        kernel.FlushInstructionCache.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t]
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        targets = (('user32.dll', 'MessageBeep', ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.UINT)),
                   ('winmm.dll', 'PlaySoundW', ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p,
                                                                  wintypes.DWORD)),
                   ('winmm.dll', 'PlaySoundA', ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p,
                                                                  wintypes.DWORD)))
        for dll, name, proto in targets:
            address = kernel.GetProcAddress(kernel.LoadLibraryW(dll), name.encode())
            if not address:
                continue
            stub = proto(_swallow)
            _keep.append(stub)
            jump = ctypes.cast(stub, ctypes.c_void_p).value
            code = b'\x48\xb8' + jump.to_bytes(8, 'little') + b'\xff\xe0'   # mov rax, stub; jmp rax
            old = wintypes.DWORD()
            if not kernel.VirtualProtect(address, len(code), 0x40, ctypes.byref(old)):
                continue
            ctypes.memmove(address, code, len(code))
            kernel.VirtualProtect(address, len(code), old.value, ctypes.byref(old))
            kernel.FlushInstructionCache(kernel.GetCurrentProcess(), address, len(code))
        return bool(_keep)
    except Exception as error:   # a development tool: say so and go on with sound rather than stop
        print(f'note: could not mute Windows alert sounds ({error})', file=sys.stderr)
        return False
