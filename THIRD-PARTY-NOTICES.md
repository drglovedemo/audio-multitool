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
| Schibsted Grotesk, Doto, Red Hat Mono (fonts, in `assets/fonts`, static weights cut from the Google Fonts files; Doto changed: "." and ":" are plain dots, `design/doto_dots.py`) | every word of the app; the display strips; times | SIL Open Font License 1.1 (texts beside the fonts) |
| Arimo, Hanken Grotesk, Noto Sans (fonts, in `assets/fonts/skins`, static weights with Latin, Greek and Cyrillic letters cut from the Google Fonts files) | the skins Playlist 98, Pocket synth and Jukebox | SIL Open Font License 1.1 (texts beside the fonts) |
| Bricolage Grotesque, Workbench (fonts, in `assets/fonts/skins`, static weights cut from the Google Fonts files; Workbench's one weight is saved under four weight names) | the skins Two-ink print and Tracker 87 | SIL Open Font License 1.1 (texts beside the fonts) |
| IBM Plex Sans, IBM Plex Mono, Selawik, Silkscreen (fonts, in `assets/fonts/skins`, unchanged files) | the skins Monochrome, Tag desk and Playlist 98 | SIL Open Font License 1.1 (texts beside the fonts; Reserved Font Names "Plex" and "Selawik") |
| Lucide icons (drawn from `core/lucide.py`) | every icon | ISC License (Copyright (c) 2026 Lucide Icons and Contributors; parts from Feather, MIT, Copyright (c) 2013-present Cole Bemis; full text at the end) |
| PyInstaller (build tool, its small start-up program is in the app) | makes the packaged app | GPL-2.0-or-later with an exception that allows any licence for the app |

Exact versions: `requirements-lock.txt`. Each library's own licence text is in its `*.dist-info` folder inside the
app (Windows: `_internal`; Mac: `Contents/Resources`): `PySide6`, `PySide6_Essentials`, `PySide6_Addons`, `shiboken6`,
`mutagen`, `numpy`, `scipy` and `pyinstaller`. Python's own licence is `licenses/python/LICENSE.txt` in the same place.
The Qt packages carry at most Qt's commercial-licence placeholder (the Mac ones may carry none): Qt is used here
under the GPL-3.0, whose text is `LICENSE`. The build stops if any of these texts is missing (`packager/recipe.py`, `packager/build.py`).

**Not part of the app.** ffmpeg, ffprobe, yt-dlp and Deno are not in the zip. On first start the app downloads them
from their publishers into its own folder (`docs/packaging.md`, "Licences"); they stay under their own licences (the
usual ffmpeg builds are GPL).

GPL-2.0-or-later (mutagen, PyInstaller) and GPL-3.0 can be combined; that is why this project uses
GPL-3.0-or-later.

## Lucide icons licence (full text, as the ISC licence asks)

```
ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

---

The following Lucide icons are derived from the Feather project:

airplay, alert-circle, alert-octagon, alert-triangle, aperture, arrow-down-circle, arrow-down-left, arrow-down-right, arrow-down, arrow-left-circle, arrow-left, arrow-right-circle, arrow-right, arrow-up-circle, arrow-up-left, arrow-up-right, arrow-up, at-sign, calendar, cast, check, chevron-down, chevron-left, chevron-right, chevron-up, chevrons-down, chevrons-left, chevrons-right, chevrons-up, circle, clipboard, clock, code, columns, command, compass, corner-down-left, corner-down-right, corner-left-down, corner-left-up, corner-right-down, corner-right-up, corner-up-left, corner-up-right, crosshair, database, divide-circle, divide-square, dollar-sign, download, external-link, feather, frown, hash, headphones, help-circle, info, italic, key, layout, life-buoy, link-2, link, loader, lock, log-in, log-out, maximize, meh, minimize, minimize-2, minus-circle, minus-square, minus, monitor, moon, more-horizontal, more-vertical, move, music, navigation-2, navigation, octagon, pause-circle, percent, plus-circle, plus-square, plus, power, radio, rss, search, server, share, shopping-bag, sidebar, smartphone, smile, square, table-2, tablet, target, terminal, trash-2, trash, triangle, tv, type, upload, x-circle, x-octagon, x-square, x, zoom-in, zoom-out

The MIT License (MIT) (for the icons listed above)

Copyright (c) 2013-present Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
