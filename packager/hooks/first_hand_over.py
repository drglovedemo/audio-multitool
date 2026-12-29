"""The packaged Windows program's very first step (v.8.13.4): when the app is already open, give it the double-clicked song
and quit. PyInstaller runs this before its own preparations, which load Qt and took most of such a start's time.
Anything else, also an error here, leaves the normal start as it was: ``app.main`` hands over the same way, and
``app/startfail.py`` tells the user about a start that fails. Named by ``packager/recipe.py`` (``first_hooks``).

``os._exit``, not ``sys.exit``: nothing is open or unwritten here, and PyInstaller's starter program needs another 55 ms
to end after ``sys.exit`` (of 120 ms in all)."""


def _first():
    import os
    import sys
    try:
        from app import handover
        done = handover.first(sys.argv[1:])
    except Exception:
        return
    if done:
        os._exit(0)


_first()
del _first
