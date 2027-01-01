# Supported systems, and how Windows and macOS differ (section 15)

## Which systems the app runs on

| | Needed | Tried |
|---|---|---|
| **Windows** | Windows 10 (version 1809 or newer) or Windows 11, 64-bit | All tests and the finished app on one Windows 11 PC (Intel processor). **Windows 10 was not tried.** |
| **Windows on Arm** | Windows 11; it runs the same download by translating it (emulation) | **Not tried.** There is no download made for Arm. |
| **Mac** | macOS 14.4 or newer, Apple silicon (M1 or newer) | All tests and a hidden start of the finished app on macOS 26 (Apple M4), before each release. **macOS 14 and 15 were not tried.** |
| **Intel Macs** | no download, no updates | The [source version](from-source.md) may run; not tried. |
| **Linux** | no download, no updates | Not made for it and not tried. |

**Where these limits come from:** the app is built with Qt 6.12 (the windows and the sound) and Python 3.15. Qt 6.12
[supports](https://doc.qt.io/qt-6.12/supported-platforms.html) Windows 10 from version 1809, Windows 11, and macOS from 14.4; it says that it is its last
version for Windows 10. Python 3.15 [needs](https://docs.python.org/3.15/using/windows.html) Windows 10 or newer. On an older system the app does not
start. Microsoft itself no longer updates the usual editions of Windows 10.

**Room:** about 250 MB for the app and a few hundred MB for ffmpeg, yt-dlp and Deno, which the app gets on its first start. The equalizer, BPM & Key and DJ
sets need no graphics card.

## 15. Windows and macOS: what differs

> Moved out of ARCHITECTURE.md on 10 December 2026 to keep that file short. Section numbers are the old ones.

One codebase for both (done in V2.9). Differences are kept in `core/system.py` (`IS_MAC`,
`IS_WINDOWS`, `FILE_MANAGER`, `ALT_KEY`, `COOKIE_BROWSERS`, `DENO_INSTALL`, `app_data_dir`, `add_program_dirs`,
`set_mac_app_name`, `LSREGISTER`) or guarded by `os.name`.

| Spot | Windows | macOS |
|---|---|---|
| Start | `run.pyw` / `.lnk` (`app/shortcut.py`) | `Audio Multitool.app` made by `app/shortcut.py` (needs `iconutil`) |
| Packaged app (V7.15, `docs/packaging.md`) | Folder with `Audio Multitool.exe` + `_internal`; unsigned (SmartScreen: More info → Run anyway) | `Audio Multitool.app`, ad-hoc signed, zipped with `ditto`; Gatekeeper: Privacy & Security → Open Anyway (macOS 15+). Own bundle id `local.audio-multitool.packaged` |
| `app/main.py` | AppUserModelID for the taskbar icon | `add_program_dirs()` + `set_mac_app_name()` |
| Opening audio files (V5.1, `app/fileassoc.py`) | ProgID + OpenWithProgids + Capabilities + RegisteredApplications under HKCU; Explorer starts one copy per file, which hand over through a named pipe | `CFBundleDocumentTypes` in the `.app` + `lsregister`; Finder sends open events (`QFileOpenEvent`) to the running app |
| `core/widgets.show_file` / `open_folder` | `explorer /select,` / `os.startfile` | `open -R <file>` / `open <folder>` |
| `core/proc` cancel | job object (`core/winjob`; also ends programs when the app dies), else `taskkill /T /F` | own process group (`start_new_session`) + `os.killpg` |
| Finding programs | Settings path, then `%APPDATA%\Audio Multitool\programs` (V7.3), then PATH | Settings path, then `~/Library/Application Support/Audio Multitool/programs`, then PATH plus `/opt/homebrew/bin`, `/usr/local/bin`, `~/.local/bin`, the running Python's `bin` (added to `os.environ['PATH']` at start, so yt-dlp finds deno too) |
| Setup downloads (V7.3, `app/setup/sources.py`) | ffmpeg essentials zip from Gyan's GitHub releases (gyan.dev when GitHub cannot be reached); GitHub `yt-dlp_win.zip` (folder build, into `programs\yt-dlp\`, v.8.6.2); GitHub deno x86_64 zip | Apple silicon only: Martin Riedl's ffmpeg + ffprobe zips (signature team checked with `codesign`); GitHub `yt-dlp_macos`; GitHub deno aarch64 zip. Intel Mac: Homebrew command shown instead |
| `core/settings.config_path` | `%APPDATA%` | `~/Library/Application Support` |
| `core/theme` | Segoe UI, pt sizes as written, icon font | system font, pt x 4/3, drawn icons (`core/icons.py`) |
| `downloader.logic.update_ytdlp` | `yt-dlp -U` on a spare copy (only for a path set in Settings, v.8.10.0) | same, but if yt-dlp says it came from pip, runs `<its Python> -m pip install -U yt-dlp` (Python read from the script's first line); otherwise shows the command |
| Folder scans (`core/media.collect`, `library.logic.collect`) | | skip `._*` AppleDouble files |
| Settings → program Browse filter | `*.exe` first | All files |
| Hint text | Alt, Explorer | Option, Finder |
| Shortcuts (`Ctrl+…` in code; F1 lists them all) | Ctrl+1…6, Ctrl+O, Ctrl+S, Ctrl+I (Details), Ctrl+B (Player big view); Space, Left, Right, Enter in the Player; Enter and Esc in Activity | Qt maps Ctrl to Cmd: ⌘1…6, ⌘O, ⌘S, ⌘I, ⌘B (tooltips use the native spelling); the others are plain keys |
| Enter in a list (Player) | Qt emits `activated` | Qt starts *renaming* instead: the Player uses its own Enter shortcut on the list |
| https downloads (`system.ssl_context`, used by artwork `fetch`) | Python's own certificates | if Python has none (python.org Python before "Install Certificates"), macOS's `/etc/ssl/cert.pem`; checking stays on |
| Missing-deno hint (`system.DENO_INSTALL`) | Install button (V7.3); the command `winget install DenoLand.Deno` only where nothing can be downloaded | Install button on Apple silicon; `brew install deno` elsewhere |
| Body text (`theme.app_font`, `skins.base.weight`, v.8.25.3) | vertical hinting, weight 500 (`Skin.windows_weight`): letters stand on the rows of pixels | Qt's defaults, weight 400 |
| Where all tests run | the owner's PC, `packager/run_tests.py` | GetMac, `.github/workflows/mac.yml` |
| Where the app is built | the owner's PC, `packager/windows_build.py`: the folder is the download | GetMac (Apple silicon): a `ditto` zip is the download |
| Settings → Files → Use sign-in from browser (`system.COOKIE_BROWSERS`) | Chrome, Firefox, Edge, Brave | the same + Safari (needs Full Disk Access for the program running the app) |
| `core/errors.file_problem` | `winerror` codes checked first | `errno` only (`getattr(error, 'winerror', None)` is `None`) |
| `core/safety.safe_filename`, `LONG_PREFIX` | Windows rules, `\\?\` handling | unchanged (stricter rules keep files portable; prefix code only runs on Windows) |
| Tests | Windows-only tests (long paths, the registry, job objects, the named pipe) | Mac-only tests (`test_mac_app_is_built`, `tests/test_moving_mac.py`) |
| Player sound output (`core/sound/output.py`, `QtBackend`) | Qt Multimedia over WASAPI. Whether unplugging headphones is an output change depends on the socket: a jack with plug detection can switch outputs, an audio interface's headphone socket does not (the interface stays the output). Expected, not yet checked: Explorer may refuse to delete a song while ffmpeg has it open | Qt Multimedia over CoreAudio. AirPods 48 kHz, built-in speakers 44.1 kHz, both float stereo; output names are in the system's language ("Altavoces del Mac"). A file deleted while it plays keeps playing to its end (the open file stays readable); the next Play or seek of it says it could not be found |

**Mac setup:** `brew install python@3.15 ffmpeg yt-dlp deno`, `python3.15 -m venv .venv`,
`.venv/bin/python -m pip install -r requirements-lock.txt`, `.venv/bin/python -m app.shortcut --desktop`,
then Settings → Advanced → Run tests (steps are in `docs/from-source.md`).

**Mac notes**
- Homebrew's ffmpeg has **no `libvorbis`**. Convert hides the Ogg Vorbis preset when the encoder
  is missing (`Engine.presets` filters by what ffmpeg has). `conftest.py` makes the test `.ogg`
  with ffmpeg's own `vorbis` encoder (`-strict -2`) in that case.
- The Dock/menu bar name is fixed in memory (`set_mac_app_name` edits the main bundle's
  `CFBundleName` through the Objective-C runtime with ctypes). It runs inside Python's own
  `Python.app`, so macOS knows it by Python's bundle id; the name and icon are the only things changed.
- The `.app` is not signed or notarized; it is made on the machine it runs on, so macOS opens it.
  The Python path inside it is fixed when it is made.
- Opening files from Finder (Open with, or dropped on the app icon) works since V5.1 (`app/single.py`). A packaged,
  standalone Mac app exists since V7.15; it is built on a rented Mac (`docs/packaging.md` 5.1).
