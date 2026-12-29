"""Which computer the app runs on, and the few things that differ between Windows and macOS."""
from __future__ import annotations

import os
import sys
import time

_FIRST_IMPORTED = time.time()           # close to when this program started (core.system is imported first)

IS_WINDOWS = os.name == 'nt'
IS_MAC = sys.platform == 'darwin'

FILE_MANAGER = 'Finder' if IS_MAC else 'Explorer'     # the name shown on buttons and menus
ALT_KEY = 'Option' if IS_MAC else 'Alt'                # the key Qt calls Alt

# The command that installs deno (yt-dlp needs it for YouTube), shown when it is missing.
DENO_INSTALL = 'brew install deno' if IS_MAC else 'winget install DenoLand.Deno'

# macOS's Launch Services tool: registers an app's document types so Finder offers it in "Open with" (V5.1).
LSREGISTER = ('/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/'
              'lsregister')

# Trusted web certificates that come with macOS. Python from python.org has none of its own until its
# "Install Certificates" step is run, so every https download would fail with CERTIFICATE_VERIFY_FAILED.
MAC_CERTIFICATES = '/etc/ssl/cert.pem'


def ssl_context():
    """A normal, fully checking https context. If this Python has no trusted certificates (python.org
    Python on a Mac), the ones macOS ships are used instead; certificates are always checked."""
    import ssl
    context = ssl.create_default_context()
    if IS_MAC and not context.cert_store_stats()['x509_ca'] and os.path.isfile(MAC_CERTIFICATES):
        context.load_verify_locations(cafile=MAC_CERTIFICATES)
    return context


# Browsers yt-dlp can borrow a sign-in from (--cookies-from-browser): (yt-dlp's name, shown name).
# Safari only exists on a Mac.
COOKIE_BROWSERS = (('chrome', 'Chrome'), ('firefox', 'Firefox'), ('edge', 'Edge'), ('brave', 'Brave')) + \
    ((('safari', 'Safari'),) if IS_MAC else ())

# Programs installed with Homebrew or pip are not on the PATH of an app started from Finder.
MAC_PROGRAM_DIRS = ('/opt/homebrew/bin', '/opt/homebrew/sbin', '/usr/local/bin', '~/.local/bin')


def process_started() -> float:
    """When this program started (seconds since 1970). Windows: the process's creation time, so the copies Explorer
    starts for one selection of songs all report nearly the same moment, however slowly each then runs (V5.4).
    Elsewhere (a Mac opens a selection with one message, not copies): the time this module was first imported."""
    if IS_WINDOWS:
        try:
            import ctypes
            from ctypes import wintypes
            times = [wintypes.FILETIME() for _ in range(4)]
            kernel = ctypes.windll.kernel32
            kernel.GetCurrentProcess.restype = wintypes.HANDLE
            kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
            if kernel.GetProcessTimes(kernel.GetCurrentProcess(), *(ctypes.byref(t) for t in times)):
                created = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime     # 100 ns steps since 1601
                return created / 1e7 - 11644473600.0
        except (AttributeError, OSError):
            pass
    return _FIRST_IMPORTED


def app_data_dir(app_name: str):
    """Where settings and download history live (a ``Path``)."""
    from pathlib import Path        # not at the top, like logging below: app/handover.py must start fast (v.8.13.4)
    if IS_MAC:
        return Path.home() / 'Library' / 'Application Support' / app_name
    return Path(os.environ.get('APPDATA') or str(Path.home())) / app_name


def add_program_dirs() -> None:
    """On a Mac, add the usual program folders to PATH (for this app and the programs it starts).

    Without this, an app opened by double-click cannot find ffmpeg or deno, and yt-dlp cannot
    find deno either, because Finder starts apps with a minimal PATH.
    """
    if not IS_MAC:
        return
    from pathlib import Path
    current = os.environ.get('PATH', '').split(os.pathsep)
    wanted = [str(Path(sys.executable).parent)] + [os.path.expanduser(d) for d in MAC_PROGRAM_DIRS]
    missing = [d for d in wanted if d not in current and os.path.isdir(d)]
    if missing:
        os.environ['PATH'] = os.pathsep.join(current + missing)


def set_mac_app_name(name: str) -> None:
    """Show ``name`` in the Mac menu bar and Dock instead of "Python" (Python's own bundle name).

    Changes the app's name in memory only; nothing is written to disk. Failing only costs the name (it is logged).
    """
    if not IS_MAC:
        return
    try:
        import ctypes
        import ctypes.util
        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library('objc'))
        ctypes.cdll.LoadLibrary('/System/Library/Frameworks/Foundation.framework/Foundation')
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        send = objc.objc_msgSend

        def call(target, selector, *args):
            send.restype = ctypes.c_void_p
            send.argtypes = [ctypes.c_void_p, ctypes.c_void_p] + [ctypes.c_void_p] * len(args)
            return send(target, objc.sel_registerName(selector.encode()), *args)

        def string(text):
            return call(objc.objc_getClass(b'NSString'), 'stringWithUTF8String:', text.encode())

        bundle = call(objc.objc_getClass(b'NSBundle'), 'mainBundle')
        info = call(bundle, 'infoDictionary')
        if info:
            for key in ('CFBundleName', 'CFBundleDisplayName'):
                call(info, 'setObject:forKey:', string(name), string(key))
    except Exception as error:      # cosmetic only: the app runs fine under the name "Python", but say why
        import logging
        logging.getLogger(__name__).warning('Could not set the Mac menu-bar name to %r: %s', name, error)
