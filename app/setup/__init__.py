"""First-time setup and Settings → Programs installs (V7.3): finds which of ffmpeg/ffprobe, yt-dlp and deno are
missing and installs them per user into the app's own programs folder (``core.programs``), from their official
publishers.

- ``texts.py``    every text (one place, for a later translation)
- ``sources.py``  where each program comes from on Windows and on a Mac with Apple silicon (no Qt)
- ``install.py``  download, checksum, unpack, signature (Mac ffmpeg), test start, move in (no Qt)
- ``runner.py``   runs installs as background jobs; tells the window and Settings when anything changes
- ``window.py``   the setup window
"""
