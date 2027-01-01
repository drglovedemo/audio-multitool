"""Python's collector of unused objects, only on the window's thread (v.9.2.0).

Most objects are freed the moment nobody uses them. Only those that refer to each other in a circle wait for the collector, and Python starts that on whatever
thread happens to make the next object: often a background job's. Was one of them a Qt object (an event filter, say), it was then deleted there, in the middle of
what the window's thread was doing with it, and the whole app ended without a word. That was rare (about one in seventy runs of the tests on a Mac), on
both systems, and as old as the app. So the collector does not start by itself any more; ``start`` has the window's thread ask it a few times a second,
by the same rules as Python's own. The command line does without all this: it has no Qt.
"""
from __future__ import annotations

import gc
import time

LOOK_MS = 250               # so often it is looked whether there is anything to do (it takes no time when there is not)
WHOLE_EVERY_S = 60.0        # looking through everything takes 20 ms and more, and holds up every thread: at most this often

_whole_at = 0.0


def tidy():
    """Free unused circles of objects if enough was made since the last time. Only ever on the window's thread."""
    global _whole_at
    (young, middle, old), (most_young, most_middle, most_old) = gc.get_count(), gc.get_threshold()
    if old > most_old and time.monotonic() - _whole_at > WHOLE_EVERY_S:
        gc.collect(2)
        _whole_at = time.monotonic()
    elif middle > most_middle:
        gc.collect(1)
    elif young > most_young:
        gc.collect(0)


def start(parent):
    """From now on only the thread of ``parent`` (a QObject: the app) tidies up. Returns the timer, which is the parent's."""
    from PySide6.QtCore import QTimer
    gc.disable()
    timer = QTimer(parent)
    timer.timeout.connect(tidy)
    timer.start(LOOK_MS)
    return timer
