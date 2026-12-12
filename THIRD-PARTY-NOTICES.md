# Third-party notices

Audio Multitool is free software under the **GNU General Public License, version 3 or (at your option) any later
version** (see `LICENSE`). Its source code is public at https://github.com/drglovedemo/audio-multitool; anyone who
receives the packaged app can get the matching source there (each release is tagged `V<version>`).

The packaged app (the zip on GitHub's Releases page) contains these programs and libraries. Each keeps its own licence.

| Part | Used for | Licence |
|---|---|---|
| Python | runs the app | Python Software Foundation License |
| PySide6 / Qt 6 (shiboken6) | the windows and sound output | used under GPL-3.0 (offered by Qt as LGPL-3.0, GPL-2.0 or GPL-3.0) |
| mutagen | reading and writing song tags | GPL-2.0-or-later |
| numpy | BPM & Key and the equalizer | BSD-3-Clause (plus small parts under 0BSD, MIT, Zlib, CC0) |
| scipy | the equalizer's filters | BSD-3-Clause |
| PyInstaller (build tool, its small start-up program is in the app) | makes the packaged app | GPL-2.0-or-later with an exception that allows any licence for the app |

Exact versions: `requirements-lock.txt`. Each package's own licence text is in its folder inside the app
(`_internal`), in the `*.dist-info` folders.

**Not part of the app.** ffmpeg, ffprobe, yt-dlp and Deno are not in the zip. On first start the app downloads them
from their publishers into its own folder (`docs/packaging.md`, "Licences"); they stay under their own licences (the
usual ffmpeg builds are GPL).

GPL-2.0-or-later (mutagen, PyInstaller) and GPL-3.0 can be combined; that is why this project uses
GPL-3.0-or-later.
