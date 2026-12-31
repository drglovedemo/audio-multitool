"""The downloaded app moves itself to where programs belong: ``%LOCALAPPDATA%\\Programs`` on Windows, Applications on a Mac.

- ``texts.py``     every text
- ``place.py``     where that is, and what the place this copy stands in says about it (no Qt)
- ``files.py``     which files are the app's own, and whether all of them are whole (no Qt)
- ``note.py``      the note beside the settings that carries a move over the restart, and what a crash left of one (no Qt)
- ``work.py``      copying, comparing, trying out, putting in place and starting there, with the way back (no Qt)
- ``arrive.py``    what the new copy does: entries that lead to the old place, then the old folder (no Qt)
- ``entries.py``   the Start menu, Explorer, "Open with" and "Start with Windows" follow
- ``mover.py``     the state for the window: the job, the restart, what is said afterwards
- ``panel.py``     the line in the window and the row in Settings

The order that keeps a working copy at every moment: the new one is copied into a temporary folder beside its place, compared file by file, started once
hidden, and only then renamed into its place. The old folder is touched by the new copy alone, once that runs. (docs/packaging.md, 5.)
"""
