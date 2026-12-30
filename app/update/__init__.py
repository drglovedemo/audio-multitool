"""Self-update of the packaged app (V7.45): finds a newer release on GitHub, downloads and tests it next to the app,
and replaces the app after it closes. The source version is updated with git and only says so.

- ``texts.py``     every text (one place, for a later translation)
- ``releases.py``  the release list, version numbers, which download fits this computer, once a day (no Qt)
- ``where.py``     where this copy of the app is (small: loaded while the window is built)
- ``prepare.py``   can it be replaced, download, checksum, unpack, test start (no Qt; loaded when used)
- ``swap.py``      the finishing step: helper script that replaces the app after it closes, and its report (no Qt)
- ``runner.py``    the state for the window: checks on a thread, the update job, restart
- ``panel.py``     Settings → General → Updates and the restart question
"""
