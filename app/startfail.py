"""The app could not start (v.8.10.0): started by double-click there is no console, so without this nothing at all would
show. Write ``start-error.log`` next to settings.json and say it in the system's own message box, which works even when Qt
or a package is missing. Only Python's own modules are used here, and everything but this file is loaded only when needed.
"""
from __future__ import annotations

import os
import sys

LOG = 'start-error.log'             # next to settings.json; each failed start replaces it
SOURCE_FIX = r'.\.venv\Scripts\python.exe' if os.name == 'nt' else '.venv/bin/python'
FALLBACK = 'Audio Multitool could not start.\n\n{error}\n\n{log}'      # when even the texts cannot be loaded


def run(start) -> int:
    """``start()`` and its answer; an unexpected error becomes the message box and exit code 1."""
    try:
        return start()
    except Exception as error:
        report(error)
        return 1


def report(error: Exception):
    log = _write_log(error)
    try:
        _use_language()
        from . import texts
        title, text = texts.START_FAILED_TITLE, message(error, log)
    except Exception:                   # a damaged copy of the app: say it in English
        title, text = 'Audio Multitool', FALLBACK.format(error=_reason(error), log=log or '')
    if sys.stderr is not None:
        print(text, file=sys.stderr)
    if not _hidden():
        _box(title, text)


def message(error: Exception, log) -> str:
    """What happened, the most likely fix, and where the details are."""
    from . import launch, texts
    if isinstance(error, ImportError):
        if launch.packaged():
            from .update.releases import RELEASES_PAGE
            fix = texts.START_FIX_PACKAGED.format(page=RELEASES_PAGE)
        else:
            fix = texts.START_FIX_SOURCE.format(folder=launch.ROOT,
                                                command=f'{SOURCE_FIX} -m pip install -r requirements-lock.txt')
    else:
        fix = texts.START_FIX_OTHER.format(settings=_settings_file())
    parts = [texts.START_FAILED.format(reason=_reason(error)), fix]
    if log is not None:
        parts.append(texts.START_LOG.format(log=log))
    return '\n\n'.join(parts)


def _reason(error: Exception) -> str:
    return f'{type(error).__name__}: {error}'


def _settings_file():
    from core import settings
    return settings.config_path()


def _write_log(error: Exception):
    """Where the details were written, or None if they could not be."""
    try:
        import platform
        import time
        import traceback

        import core
        path = _settings_file().with_name(LOG)
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [time.strftime('%Y-%m-%d %H:%M:%S'),
                 f'Audio Multitool {core.shown_version()}, Python {platform.python_version()}, {platform.platform()}', '',
                 ''.join(traceback.format_exception(error))]
        path.write_bytes('\n'.join(lines).encode('utf-8', 'replace'))
        return path
    except Exception:
        return None


def _use_language():
    """The language chosen in settings.json (read directly: a wrong value in it may be what stopped the app), else the
    computer's."""
    import json
    import locale

    from core import language
    code = None
    try:
        code = json.loads(_settings_file().read_text('utf-8')).get(language.SETTING)
    except (OSError, ValueError, AttributeError):
        pass
    if code not in language.LANGUAGES:
        if os.name == 'nt':
            import ctypes
            name = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), '')
        else:
            name = locale.getlocale()[0] or ''
        code = language.from_system([name])
    language.use(code)


def _hidden() -> bool:
    """The start-up check of a build (app/startcheck.py) and the tests: nobody is there to press OK."""
    return bool(os.environ.get('AUDIO_MULTITOOL_CHECK')) or os.environ.get('QT_QPA_PLATFORM') == 'offscreen'


def _box(title: str, text: str):
    try:
        if os.name == 'nt':
            import ctypes
            error_icon, to_front = 0x10, 0x10000
            ctypes.windll.user32.MessageBoxW(None, text, title, error_icon | to_front)
        elif sys.platform == 'darwin':
            import subprocess
            script = ['on run argv', 'display dialog (item 1 of argv) with title (item 2 of argv) buttons {"OK"} '
                      'default button 1 with icon stop', 'end run']
            subprocess.run(['osascript', *(part for line in script for part in ('-e', line)), text, title], check=False)
    except Exception:               # the log file still says it
        pass
