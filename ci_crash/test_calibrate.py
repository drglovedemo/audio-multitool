"""Diagnosis only: how each kind of death looks. Chosen with DIE=..."""
import os, pytest
def test_die(qtbot):
    kind = os.environ['DIE']
    if kind == 'segv':
        import faulthandler; faulthandler._sigsegv()
    if kind == 'abort':
        os.abort()
    if kind == 'qfatal':
        from PySide6.QtCore import qFatal; qFatal('calibration fatal')
    if kind == 'thread':
        from PySide6.QtCore import QThread
        t = QThread(); t.start(); del t
        import time; time.sleep(1)
