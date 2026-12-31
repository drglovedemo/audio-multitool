"""Windows: which app opens a type of file now, with the call Microsoft documents for it (``IApplicationAssociationRegistration::QueryCurrentDefault``).
Only read: Windows lets nobody but the person change it, on its own page. A type that no other app wants opens with this one as soon as it is registered
(``app/fileassoc.py``). No Qt. Windows only."""
from __future__ import annotations

import ctypes
from contextlib import contextmanager

_CLASS, _INTERFACE = '{591209C7-767B-42B2-9FBA-44EE4615F2C7}', '{4E530B0A-E611-4C77-A3AC-9031D022281B}'
_EXTENSION, _EFFECTIVE = 0, 1                       # AT_FILEEXTENSION, AL_EFFECTIVE
_RELEASE, _QUERY = 2, 3                             # their places in the interface


def _guid(text: str):
    from uuid import UUID
    return (ctypes.c_ubyte * 16)(*UUID(text).bytes_le)


@contextmanager
def _registration():
    ole = ctypes.OleDLL('ole32')
    entered = ctypes.windll.ole32.CoInitializeEx(None, 2) >= 0      # (negative: this thread is set up in another way already, which works as well)
    try:
        made = ctypes.c_void_p()
        ole.CoCreateInstance(_guid(_CLASS), None, 1, _guid(_INTERFACE), ctypes.byref(made))
        calls = ctypes.cast(ctypes.cast(made, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        try:
            yield made, calls
        finally:
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(calls[_RELEASE])(made)
    finally:
        if entered:
            ctypes.windll.ole32.CoUninitialize()


def opens_with(extensions) -> dict[str, str]:
    """{type: the ProgID that opens it now, '' for none}. All of them take about 10 ms. OSError when Windows does not answer at all."""
    found = {}
    with _registration() as (made, calls):
        ask = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))(calls[_QUERY])
        for extension in extensions:
            answer = ctypes.c_void_p()
            said = ask(made, extension, _EXTENSION, _EFFECTIVE, ctypes.byref(answer))
            found[extension] = ctypes.wstring_at(answer.value) if said == 0 and answer.value else ''
            ctypes.windll.ole32.CoTaskMemFree(answer)
    return found


# ----- Windows' own page: where its window is, so that ours does not cover it -----

def settings_window() -> tuple[int, int, int, int] | None:
    """Left, top, right, bottom of the Settings window in the screen's own pixels, or None while there is none to be seen."""
    from ctypes import wintypes
    user, kernel, found = ctypes.WinDLL('user32'), ctypes.WinDLL('kernel32'), []
    kernel.OpenProcess.restype = wintypes.HANDLE
    kind = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = user.EnumChildWindows.argtypes = None
    ours: dict[int, bool] = {}

    def is_settings(window) -> bool:
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(pid))
        if pid.value not in ours:
            ours[pid.value] = False
            if handle := kernel.OpenProcess(0x1000, False, pid):        # PROCESS_QUERY_LIMITED_INFORMATION
                name, length = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
                if kernel.QueryFullProcessImageNameW(wintypes.HANDLE(handle), 0, name, ctypes.byref(length)):
                    ours[pid.value] = name.value.lower().endswith('\\systemsettings.exe')
                kernel.CloseHandle(wintypes.HANDLE(handle))
        return ours[pid.value]

    def child(window, _):
        if is_settings(window):
            found.append(True)
            return False
        return True

    def each(window, _):
        if not user.IsWindowVisible(wintypes.HWND(window)) or user.IsIconic(wintypes.HWND(window)):
            return True
        name = ctypes.create_unicode_buffer(64)
        user.GetClassNameW(wintypes.HWND(window), name, 64)
        if name.value != 'ApplicationFrameWindow':          # the frame is another program's; what is in it is Settings'
            return True
        found.clear()
        user.EnumChildWindows(wintypes.HWND(window), kind(child), 0)
        if found:
            edges = wintypes.RECT()
            user.GetWindowRect(wintypes.HWND(window), ctypes.byref(edges))
            found[:] = [(edges.left, edges.top, edges.right, edges.bottom)]
            return False
        return True
    user.EnumWindows(kind(each), 0)
    return found[0] if found and isinstance(found[0], tuple) else None
