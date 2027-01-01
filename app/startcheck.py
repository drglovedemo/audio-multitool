"""A start-up check (V7.15), only when the ``AUDIO_MULTITOOL_CHECK`` environment variable names a file: once the window
is up, write a report of what loaded to that file and quit. ``packager/check.py`` uses it to prove that a packaged build
starts on a computer without Python and that every part of the app is inside it, and to time the start. Nothing sets
that variable in normal use, so normally this module is not even imported.
"""
from __future__ import annotations

import importlib
import json
import os
import pkgutil
import sys
import time
import traceback
from pathlib import Path

ENV = 'AUDIO_MULTITOOL_CHECK'
PACKAGES = ('app', 'core', 'tools')
# Imported only when needed (never at start-up), so a packaging mistake would only show when that part is used.
LATER = ('numpy', 'scipy.signal', 'PySide6.QtMultimedia')


def requested() -> str:
    return os.environ.get(ENV, '')


def module_names() -> list[str]:
    """Every module of the app that this copy can find (tests and ``__main__`` left out, as in ``packager.recipe``)."""
    names = []
    for package in PACKAGES:
        names.append(package)
        found = pkgutil.walk_packages(importlib.import_module(package).__path__, package + '.', onerror=lambda name: None)
        names += [m.name for m in found if '.tests' not in m.name and not m.name.endswith('.__main__')]
    return sorted(set(names))


def report(window) -> dict:
    """What loaded: the time the window was up, every module (and failures), the tools' pages, a little real work."""
    shown_at = time.time()
    failed = {}
    names = module_names()
    for name in names + list(LATER):
        try:
            importlib.import_module(name)
        except Exception:
            failed[name] = traceback.format_exc(limit=4)
    from .window import ToolError
    work = {}
    try:                                          # numpy and scipy's compiled parts really run, not only import
        import numpy
        from scipy.signal import sosfilt
        work['eq_filter'] = float(sosfilt([[1, 0, 0, 1, 0, 0]], numpy.ones(4))[-1])
    except Exception:
        failed['eq_filter'] = traceback.format_exc(limit=4)
    try:
        from PySide6.QtMultimedia import QMediaDevices
        work['sound_outputs'] = len(QMediaDevices.audioOutputs())
    except Exception:
        failed['sound_outputs'] = traceback.format_exc(limit=4)
    try:                                          # Qt's parts for pictures really load: covers and icons would be missing without a word
        from PySide6.QtGui import QImageReader
        work['picture_kinds'] = sorted(bytes(kind).decode() for kind in QImageReader.supportedImageFormats())
    except Exception:
        failed['picture_kinds'] = traceback.format_exc(limit=4)
    try:                                          # the setup window can be made, and https downloads can be checked
        from core import system
        from .setup.window import SetupWindow
        setup = SetupWindow(window.settings_page.installs, window)
        work['setup_rows'] = len(setup.rows)
        setup.deleteLater()
        work['https_certificates'] = system.ssl_context().cert_store_stats()['x509_ca']
    except Exception:
        failed['setup'] = traceback.format_exc(limit=4)
    from core import __version__
    window.build_all()                            # every page, also those still waiting (v.8.6.2)
    return {'shown_at': shown_at, 'version': __version__, 'packaged': bool(getattr(sys, 'frozen', False)),
            'python': sys.version.split()[0], 'imported': names, 'failed': failed, 'work': work,
            'tools': sorted(window.tool_widgets), 'tool_errors': len(window.findChildren(ToolError))}


def finish(window, path: str) -> None:
    """Write the report (or what went wrong making it) and end the event loop."""
    from PySide6.QtCore import QCoreApplication
    try:
        data = report(window)
    except Exception:
        data = {'shown_at': time.time(), 'failed': {'report': traceback.format_exc()}}
    Path(path).write_bytes(json.dumps(data, indent=1).encode())
    QCoreApplication.exit(0)
