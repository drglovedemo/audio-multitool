# Packaged app, locked versions and the Python version (V7.15)

How the app is built into a program that runs without Python, why it is done this way, and how the exact package
versions are kept. Owner-facing download and start steps are in README.md ("Packaged app").

## 1. One Python version, exact package versions

- **`.python-version`** holds the one Python version (major.minor) for the PC, the Mac and GitHub: **3.15**. GitHub's
  workflows read it (`python-version-file`); README's setup steps name it.
  Chosen on 10 December 2026: on the owner's PC the source version opened its window in ~0.7 s on 3.15 and ~0.95 s on
  3.14 (fresh environments in the same folder, `packager/check.py --times 5`); packaged builds were alike (0.64 vs 0.69 s).
  Every package has ready-made 3.15 downloads (wheels) for Windows and Mac (checked on PyPI).
- **`requirements.txt`** stays the human-readable list (what the app needs and why, minimum versions).
- **`requirements-lock.txt`** pins every package, including the ones those bring along, at the versions tested together.
  Installs use it: `python -m pip install -r requirements-lock.txt`. It is pip's own format (no extra tool); the one
  Windows-only package (`colorama`, used by pytest) has a `sys_platform` marker, so the same file works on the Mac.
  No hashes (`--require-hashes`): they would need a separate tool to keep up for both systems.
- **`packager/requirements-build.txt`** = the lock + PyInstaller and its helpers (pinned; `pefile`/`pywin32-ctypes` on
  Windows, `macholib` on the Mac).
- `tests/test_packaging.py` checks that every package in requirements.txt is locked at a version that fits, that every
  line is an exact pin, and that both workflows and README use the pin and the lock.

**Updating the locked versions** (for example a new PySide6):
1. Make a fresh environment with the pinned Python: Windows `py -3.15 -m venv %TEMP%\lock-venv`, Mac
   `python3.15 -m venv /tmp/lock-venv`.
2. Install the wanted versions from requirements.txt (raise its minimums if needed) plus
   `pyinstaller pyinstaller-hooks-contrib`, then `python -m pip freeze`.
3. Copy the versions into `requirements-lock.txt` and `packager/requirements-build.txt` (keep the markers on the
   system-only packages), run the tests locally, push, and wait for GitHub's tests **and** builds on both systems.

## 2. Choosing the packaging tool

| Tool | Verdict |
|---|---|
| **PyInstaller** (chosen) | The most used tool for PySide6 apps; its hooks know Qt's plugins (sound output, platforms). Makes a Windows folder with an `.exe` and a real Mac `.app` with our own Info.plist (needed for "Open with"); ad-hoc signs the Mac app, which Apple Silicon requires. Builds in ~2 min. |
| Briefcase | Makes installers (MSI, DMG), but wants its own project layout and start-up code; more to change for little gain. |
| Nuitka / pyside6-deploy | Compiles to C: builds of 20+ minutes, more ways to break, more antivirus warnings; start-up was already fast. |

**One folder, not one file:** a one-file build unpacks itself to a temp folder on every start (slow, and leaves copies
behind if it crashes). **Measured start (window up, off-screen, owner's PC):** packaged 0.64 s (3.15) / 0.69 s (3.14)
vs source 0.84 s with the owner's `.venv`. The packaged copy does not import anything earlier than the source version:
the same lazy imports (numpy, scipy only when used) stay lazy inside the build.
Size: ~250 MB unpacked on Windows (Qt 116 MB, scipy 48 MB, numpy 27 MB); downloads: Windows 107 MB, Mac 70 MB.
GitHub (first build): window up in 0.88 s (Windows) and 0.97 s (macOS), off-screen.

## 3. External programs: not bundled

ffmpeg/ffprobe, yt-dlp and deno stay separate programs, found on PATH or set in Settings → Programs, exactly as in the
source version (`core/proc.exe`). Reasons for not bundling ffmpeg:
- **Licence:** the usual ffmpeg builds (gyan.dev, BtbN, Homebrew's) are GPL; handing them out inside the app means
  shipping their licence and offering their source code. LGPL-only builds avoid part of that but leave out GPL
  parts (such as the x264/x265 video encoders) that the owner's current ffmpeg has.
- **Size:** +150–250 MB per system (two programs on Windows; on the Mac Homebrew's ffmpeg uses ~40 shared libraries).
- **Updates:** a bundled ffmpeg is only updated with a new build of the app; winget/Homebrew keep it current today.
- Both computers already have all three programs; Settings shows a clear message with the install command if one is
  missing. **Update yt-dlp** keeps working because yt-dlp is still its own program.
On a Mac, an app opened from Finder gets no Homebrew PATH; `system.add_program_dirs` already adds `/opt/homebrew/bin`
and friends, the same as for the source version's `.app`.

## 4. What is different inside a packaged copy

`app/launch.py` answers "what starts this copy": the source version's `.venv` pythonw.exe + `run.pyw`, or the packaged
program (`sys.frozen`, set by PyInstaller).
- **Start with Windows** (`app/autostart.py`) writes `"…\Audio Multitool.exe" --background`.
- **Open with**: Windows (`app/fileassoc.py`) writes `"…\Audio Multitool.exe" "%1"` and uses the program's own icon
  (built in; no `assets\*.ico`). The Mac app declares the audio types in its own Info.plist (`packager/recipe.py`
  `info_plist`, same `document_types()` as the source `.app`) and **Set up** registers the running app with
  `lsregister` instead of making a second `.app`.
- The source and packaged copies use the **same names** in the registry and the same single-copy socket, so whichever
  copy set up Start with Windows or Open with last is the one used; the other copy's Settings then says "set up for
  another copy" (state `moved`), and turning it on again there switches back.
- **Settings, history, logs, output folder**: the same places as the source version (ARCHITECTURE.md section 10);
  nothing is stored next to the program, so replacing the folder with a newer build keeps everything.
- **Run tests** is off (Settings → Advanced says why): a build has no Python and no test files. Each build is instead
  started by GitHub with its start-up check.
- Single running copy and file hand-over (`app/handover.py`, `app/single.py`) are unchanged: a one-folder build is one
  process, like `pythonw.exe`. Mac: `argv_emulation=False`, so Finder's open-file events reach Qt as before.
- The Mac bundle id is `local.audio-multitool.packaged` (the source `.app` uses `local.audio-multitool`), so macOS
  keeps their permissions (Full Disk Access for Safari sign-in) apart.
- Version: window title from `core.__version__`; also the Windows program's Properties (version file from
  `recipe.windows_version_text`, which also makes Task Manager say "Audio Multitool") and the Mac's Get Info.
- The command-line tools (`python -m tools.…`) exist only in the source version.

## 5. Files

| File | What it does |
|---|---|
| `packager/recipe.py` | Name, version, every app module (PyInstaller is told about all of them: tools are found by name at run time), excluded packages, Mac Info.plist, Windows version text |
| `packager/audio_multitool.spec` | PyInstaller's recipe (one folder; Mac: `.app` bundle) |
| `packager/build.py` | Makes the icon (drawn by `core/theme.py`), runs PyInstaller, Mac: checks the signature and zips with `ditto`, then runs the start-up check |
| `packager/check.py` | Starts a build (or the source version) with temporary settings and `AUDIO_MULTITOOL_CHECK`; fails if any module, tool page, numpy/scipy or Qt Multimedia did not load; times the start |
| `app/startcheck.py` | Inside the app: writes that report once the window is up and quits (only when the variable is set) |
| `.github/workflows/build.yml` | Builds on `windows-latest` and `macos-latest` for every push to `main` or a `codex/` branch (not doc-only pushes) and on request (Actions → Build apps → Run workflow); keeps the downloads 30 days |

**Building on your own computer** (not needed; GitHub does it): from the project folder,
`.\.venv\Scripts\python.exe -m pip install -r packager\requirements-build.txt` then
`.\.venv\Scripts\python.exe packager\build.py` (Mac: `.venv/bin/python`). The result is in `dist/`.

## 6. Mac: Apple's warning, signing and notarization

The Mac app is **ad-hoc signed** (PyInstaller does this; `build.py` verifies it with `codesign --verify --deep
--strict`). That satisfies Apple Silicon, which refuses unsigned code, but it is not a Developer ID signature, so
Gatekeeper blocks the first start of a downloaded copy.
- **macOS 15 (Sequoia) and later:** the old right-click → Open shortcut no longer skips the check. Double-click the app
  once (it is refused), then System Settings → Privacy & Security → "Audio Multitool was blocked…" → **Open Anyway**
  (asks for your password). Needed once per downloaded copy. Steps are in README.md.
- **macOS 14 and earlier:** right-click (Control-click) the app → Open → Open.
- Or, in Terminal, remove the download mark: `xattr -dr com.apple.quarantine "/Applications/Audio Multitool.app"`.
- **To open without any warning** the app needs a Developer ID certificate (Apple Developer Program, US$99 a year) and
  notarization (Apple scans the signed app; `xcrun notarytool` in the workflow, using an app-specific password stored
  as a GitHub secret). Not done: it needs a paid account, which was not bought.
- Start the app from Applications, not from Downloads: macOS runs apps from a quarantined download folder from a
  hidden read-only copy ("App Translocation"), which works but makes the "Open with" registration point at that copy.

**Windows:** the program is not signed either. Built on GitHub and downloaded with a browser, Windows SmartScreen may
say "Windows protected your PC" on the first start: **More info → Run anyway**. Unblocking the downloaded zip first
(right-click → Properties → Unblock) avoids it. Antivirus programs sometimes flag PyInstaller programs (false
positives); none was seen with Windows Defender on the owner's PC (a local build), but a GitHub build was not tried.

## 7. Not checked automatically

- A real double-click start of the downloaded builds on each computer (GitHub only starts them off-screen).
- Mac: everything about the packaged `.app` on a real Mac (Gatekeeper, Dock icon, Finder "Open with", menu bar name,
  sound output, Homebrew programs found from Finder). Only GitHub's macOS machine built and started it.
- Start with Windows from the packaged program at a real sign-in; "Open with" a selection of songs in Explorer.
- Antivirus and SmartScreen reactions to the GitHub-built Windows program.
