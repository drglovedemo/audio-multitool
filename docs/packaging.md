# Packaged app, first-time setup, self-update, locked versions and the Python version (V7.15, V7.3, V7.45)

How the app is built into a program that runs without Python, why it is done this way, and how the exact package
versions are kept. User-facing download and start steps are in README.md ("Install") and `docs/guide.md`.

## 1. One Python version, exact package versions

- **`.python-version`** holds the one Python version (major.minor) for Windows and the Mac: **3.15**. The Mac's workflow
  reads it (`python-version-file`); the setup steps in `docs/from-source.md` name it.
  Chosen on 10 December 2026: on a Windows PC the source version opened its window in ~0.7 s on 3.15 and ~0.95 s on
  3.14 (fresh environments in the same folder, `packager/check.py --times 5`); packaged builds were alike (0.64 vs 0.69 s).
  Every package has ready-made 3.15 downloads (wheels) for Windows and Mac (checked on PyPI).
- **`requirements.txt`** stays the human-readable list (what the app needs and why, minimum versions).
- **`requirements-lock.txt`** pins every package, including the ones those bring along, at the versions tested together.
  Installs use it: `python -m pip install -r requirements-lock.txt`. It is pip's own format (no extra tool); the one
  Windows-only package (`colorama`, used by pytest) has a `sys_platform` marker, so the same file works on the Mac.
  **No hashes, on purpose** (`--require-hashes`): a file on PyPI can never be replaced by another one under the same name, so an exact version
  already is an exact file; and with hashes an install would fail on every system whose files are not in the list.
- **`packager/requirements-build.txt`** = the lock + PyInstaller and its helpers (pinned; `pefile`/`pywin32-ctypes` on
  Windows, `macholib` on the Mac).
- `tests/test_packaging.py` checks that every package in requirements.txt is locked at a version that fits, that every
  line is an exact pin, and that the Mac's workflow and `docs/from-source.md` use the pin and the lock.
- **`packager/requirements-quality.txt`** pins the programs of `packager/quality.py` (ruff, pyright, pip-audit). They live in `build/quality-env`, never in
  the app or its `.venv`.

**Updating the locked versions** (for example a new PySide6):
1. Make a fresh environment with the pinned Python: Windows `py -3.15 -m venv %TEMP%\lock-venv`, Mac
   `python3.15 -m venv /tmp/lock-venv`.
2. Install the wanted versions from requirements.txt (raise its minimums if needed) plus
   `pyinstaller pyinstaller-hooks-contrib`, then `python -m pip freeze`.
3. Copy the versions into `requirements-lock.txt` and `packager/requirements-build.txt` (keep the markers on the
   system-only packages). Then all tests and a build on both systems: Windows on the PC (`packager/run_tests.py`,
   `packager/windows_build.py --anyway`), the Mac on GetMac (`gh workflow run Mac --ref <branch>`).

**Keeping them safe and fresh**

| When | What |
|---|---|
| Before each release, and about once a month | `python packager/quality.py --online`: does a locked package have a known security hole? |
| Every three months, or at once for a security fix | Raise **one group at a time**, so that it is clear what broke: PySide6 with shiboken6; numpy with scipy; mutagen; PyInstaller; the test and checking programs. Steps as above |
| ffmpeg, yt-dlp, Deno | They are not in the app. Everybody updates them in the app: Settings → Advanced → **Update**. yt-dlp needs it most often |

`quality.py --online` knows Python packages only. It does not see the Qt inside PySide6, Python itself, ffmpeg, yt-dlp or Deno: read their own news now and then.

**When a security hole is reported** (by that check, or by a person: [SECURITY.md](../SECURITY.md)):
1. **Is it in the app at all,** or only in a program for building and testing? `requirements-lock.txt` names both; what goes into the app is the part "App".
2. **Can something from outside reach it:** a song, a picture, a link, a playlist, a download?
3. Yes to both: fix it at once and release. Otherwise: with the next release. Either way write one line in `CHANGELOG.md` when users are affected.

## 2. Choosing the packaging tool

| Tool | Verdict |
|---|---|
| **PyInstaller** (chosen) | The most used tool for PySide6 apps; its hooks know Qt's plugins (sound output, platforms). Makes a Windows folder with an `.exe` and a real Mac `.app` with our own Info.plist (needed for "Open with"); ad-hoc signs the Mac app, which Apple Silicon requires. Builds in ~2 min. |
| Briefcase | Makes installers (MSI, DMG), but wants its own project layout and start-up code; more to change for little gain. |
| Nuitka / pyside6-deploy | Compiles to C: builds of 20+ minutes, more ways to break, more antivirus warnings; start-up was already fast. |

**One folder, not one file:** a one-file build unpacks itself to a temp folder on every start (slow, and leaves copies
behind if it crashes). **Measured start (window up, off-screen, a Windows PC):** packaged 0.64 s (3.15) / 0.69 s (3.14)
vs source 0.84 s with a normal `.venv`. The packaged copy does not import anything earlier than the source version:
the same lazy imports (numpy, scipy only when used) stay lazy inside the build.
Size: ~200 MB unpacked on Windows (v.9.2.0; 253 MB before: `recipe.NEEDLESS_FILES` says what is left out and why); downloads: Windows 89 MB, Mac 76 MB. Most of it is
Qt, then scipy with its maths library and numpy with the same one again. scipy cannot be cut down: `scipy.signal` loads nearly all of it.

## 3. External programs: not bundled, installed on first start (V7.3)

ffmpeg/ffprobe, yt-dlp and deno stay separate programs (`core/proc.exe` finds them: a path set in Settings → Advanced,
then the app's own programs folder, then PATH). Since V7.3 the app installs missing ones itself (section 3.1). Reasons for
not bundling ffmpeg:
- **Licence:** the usual ffmpeg builds (gyan.dev, BtbN, Homebrew's) are GPL; handing them out inside the app means
  shipping their licence and offering their source code. LGPL-only builds avoid part of that but leave out GPL
  parts (such as the x264/x265 video encoders) that the usual ffmpeg has.
- **Size:** +150–250 MB per system (two programs on Windows; on the Mac Homebrew's ffmpeg uses ~40 shared libraries).
- **Updates:** a bundled ffmpeg is only updated with a new build of the app; winget/Homebrew keep it current today.
- **Update yt-dlp** keeps working because yt-dlp is still its own program (also the app-installed one).
  Since v.8.10.0 Download's button does what Settings → Advanced → Update does (section 3.1): the app's own copy is swapped
  only after the new one was checked. `yt-dlp -U` is left for a path the user set in Settings (`docs/tools.md` 8.1).
On a Mac, an app opened from Finder gets no Homebrew PATH; `system.add_program_dirs` already adds `/opt/homebrew/bin`
and friends, the same as for the source version's `.app`.

### 3.1 First-time setup (`app/setup/`, V7.3)

**Decided (10 December 2026):** the setup window opens at start-up *whenever* a needed program (ffmpeg +
ffprobe, yt-dlp, deno) is missing, not only the first time; nothing missing = no window. Settings → Advanced has an
Install button per missing program, Settings → General has Run setup again. Programs are installed per user into `programs` next to
settings.json (no admin rights, no winget/Homebrew), not into the app's zip. Every text is in `app/setup/texts.py`, its Spanish beside it.

**How it works:** `MainWindow.offer_setup` runs 250 ms after the window is shown (never for a hidden tray start or the
packaged check) and opens `SetupWindow` if `core.programs.missing()` lists anything. Installs are background jobs
(`app/setup/runner.py`, tool "Setup" in Activity), one per group. `app/setup/install.py` (no Qt): pin the "latest"
address to the exact version (first redirect, same site, https), read that version's published SHA-256, download into a
hidden `.setup-…` folder inside `programs` (`core.net`: IPv6 and IPv4 race, certificates checked with `system.ssl_context`; at most 400 MB), compare,
take only the needed program out of the zip under the app's own name, `chmod 755` (Mac), check the publisher's signature
(Mac ffmpeg), start it with its version option, then move it in (`os.rename` on Windows, `os.link` on a Mac: both refuse
to replace a file). A failure or Cancel deletes the temporary folder and anything this install already moved in.
**Repair and update (v.8.10.0):** Settings → Advanced and the setup window offer **Reinstall** for a copy of the app's own
that does not start, and Settings offers **Update** for one that works. Both take the same path as an install, same sources,
mirror and checks (`install(..., replace=True)`); the old copy is only touched after the new one was downloaded, checked and
started: it is renamed into `.setup-old-…`, the new one moves in, then the old one is deleted. If moving in fails, it is put
back; if the app ends in between, the next start (`programs.put_back_unfinished`) puts it back. On Windows a yt-dlp folder in use (a download) cannot be renamed, so it is left alone and the message says so. Update
first compares the version in the pinned download address with what the copy answers, and downloads nothing when it is the
same. Copies the user installed (PATH, or a path in Settings) are never changed.
After an install, a Settings path that no longer exists is cleared (and logged), so the new copy is used. Programs the
app starts get the programs folder first on their PATH (`proc._env`), so yt-dlp finds an app-installed deno.

**Sources (checked 10–11 December 2026):**

| Program | Windows | Mac (Apple silicon) | Checked with |
|---|---|---|---|
| yt-dlp | GitHub release `yt-dlp_win.zip` (~24 MB; v.8.6.2: the folder build, unpacked whole into `programs\yt-dlp\`, because the one-file `yt-dlp.exe` unpacks itself on every start: ~2.2 s against ~0.65 s per start; an older `programs\yt-dlp.exe` is still found, after the folder; `yt-dlp -U` updates the folder) | GitHub release `yt-dlp_macos` (~37 MB) | `SHA2-256SUMS` of that release |
| deno | GitHub release `deno-x86_64-pc-windows-msvc.zip` (~44 MB) | `deno-aarch64-apple-darwin.zip` (~40 MB) | `<file>.sha256sum` (Windows: PowerShell "Hash :" format) |
| ffmpeg + ffprobe | Gyan's GitHub releases (`GyanD/codexffmpeg`, the copy winget uses) `ffmpeg-<version>-essentials_build.zip` (~119 MB; V7.35: first, much faster); if GitHub cannot be reached: the same file from gyan.dev (`ffmpeg-release-essentials.zip`, linked from ffmpeg.org) | ffmpeg.martin-riedl.de release `ffmpeg.zip` + `ffprobe.zip` (~29 MB each) | `<file>.sha256`; GitHub copy: the SHA-256 GitHub lists for the release file (same value); Mac also the code signature, team `KU3N25YGLU` |

**gyan.dev turned GitHub's machines away** (every request answered "503 Service Unavailable", seen twice on 11
December 2026; plain Apache, no Cloudflare), while a home connection gets through. Someone on a VPN or a
work network might be turned away too, and it was slow when tried. So since V7.35 the installer takes the
build from Gyan's GitHub releases first (11 December 2026), and gyan.dev only when GitHub cannot be
reached (an HTTP error, no connection, a cut-off download; never after a wrong checksum). From GitHub: the GitHub API
lists the release file (`ffmpeg-<version>-essentials_build.zip`) and its SHA-256, which equals gyan.dev's published one.
The log says when this happens. Both ways were installed for real on a Windows PC (online tests).

**Mac ffmpeg research:** ffmpeg.org's only Mac link, evermeet.cx, has Intel builds only and its author says he does not
plan Apple silicon ones (Intel programs need Rosetta, which a new Mac does not have and which needs an admin to install).
Homebrew needs admin rights and the command line. Martin Riedl's build server publishes Apple silicon release builds
(ffmpeg 9.1) with a SHA-256 per file and documented "latest" addresses for scripts; its programs are signed with his
Apple Developer ID ("Developer ID Application: Martin Riedl (KU3N25YGLU)", checked in the downloaded ffprobe), and it
has LAME, Opus and libvorbis (Homebrew's ffmpeg lacks libvorbis). It is one person's server and not linked from
ffmpeg.org, so the installer checks more there than on Windows: the checksum and a valid signature from that team
(`codesign --verify --strict` and `codesign -d`), so a changed file on his server is refused even with a matching
checksum. Intel Macs and Linux get no downloads: the window shows the Homebrew/package-manager command instead.
Downloaded by Python, the programs get no quarantine mark (Mac) or "downloaded from the internet" mark (Windows), so
Gatekeeper and SmartScreen do not ask; a virus scanner still sees them when they first start.

**Licences:** the app does not hand out these programs; each install downloads them from their publisher onto the
user's computer, as a browser download would (GPL builds of ffmpeg included). Nothing of them is added to the app's zip.
What the zip does carry: `LICENSE` (GPL-3.0) and `THIRD-PARTY-NOTICES.md` (the libraries inside and their licences), added by
`recipe.licence_datas()` in `packager/audio_multitool.spec`.
Also each library's own licence text (`recipe.library_licence_datas()`: the `*.dist-info` licence files of PySide6, its
Essentials/Addons parts, shiboken6, mutagen, numpy, scipy and PyInstaller, plus Python's `licenses/python/LICENSE.txt`).
`packager/build.py` then checks the built folder (`recipe.built_licence_problems()`) and fails the build if any is
missing; `tests/test_packaging.py` checks the recipe. A new library in `requirements.txt` must be added to
`recipe.LICENCE_LIBRARIES` (a test reminds you). Not shipped: Qt's own third-party notices (FreeType, libpng ...); the Qt wheels
carry them only as large SBOM files (3.4 MB) in their `dist-info/sboms`, which are left out.

**Trying it as a new user on Windows** (when all three programs are on PATH, normally no window opens):
quit the app (tray → Quit); in PowerShell run
`Rename-Item "$env:APPDATA\Audio Multitool" "Audio Multitool (real)"`, then
`$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"` and start the app from that same window
(`& "$env:LOCALAPPDATA\Programs\Audio Multitool\Audio Multitool.exe"`, or `.\.venv\Scripts\pythonw.exe run.pyw`
in the project folder). Afterwards quit it, then
`Rename-Item "$env:APPDATA\Audio Multitool" "Audio Multitool (setup test)"` and
`Rename-Item "$env:APPDATA\Audio Multitool (real)" "Audio Multitool"`; move the test folder to the Recycle Bin by hand.
On a Mac Homebrew's programs are always found (`add_program_dirs`), so there the window only shows with
Run setup again; the Mac job (`-f what=downloads`) installs all three on a real Apple silicon Mac instead.

**Tests:** `tests/test_setup.py` (fake downloads: lookup order, checksum formats, wrong checksum, cancel, a program
that does not start, no overwrite, zip problems, http refused, the mirror, the window and Settings buttons); `--online`
runs real installs (and one through the mirror). On a Mac: `gh workflow run Mac -f what=downloads`; on Windows `python -m pytest --online -k real_install tests/test_setup.py`. Do both after a change to the setup.

### 3.2 Self-update (`app/update/`, V7.45)

**Decided (11 December 2026):** an **Update** button in Settings → General → Updates, plus a quiet check at most
once a day a few seconds after start-up that shows a small note in the bottom bar. Only the packaged app updates
itself; the source version says it is updated with git. Every text is in `app/update/texts.py`, its Spanish beside it.

**What the check proves, and what not:** the download comes over https from this project's releases, and its SHA-256 must be the one GitHub lists for it. That
proves a whole and unchanged download. It does **not** prove who made the file: the sum comes from the same GitHub account as the file, so somebody who
gets into that account could publish both. The releases are not signed with a key of their own. What stands against that is how well the account is
guarded (two-step sign-in), and GitHub's setting for releases that cannot be changed afterwards.

**Shaky connections (V7.7, after a first real update timed out):** `prepare.GitHub` tries the release list
and the download twice more (after `RETRY_WAITS_S` 2 and 5 s; Cancel works while it waits) when the connection fails,
is cut off or the server has a 5xx error; never for a 4xx answer. Each failed try writes a log line with the system's
own text; the message shown is plain (`install.plain_reason`: timed out, address not found, dropped, refused, no
answer), also in the setup window.

**Where versions come from:** GitHub's API list `https://api.github.com/repos/drglovedemo/audio-multitool/releases`
(not `/releases/latest`, which skips pre-releases; every release up to v.8.8.0 is one, later ones are stable). Drafts and tags that are not
`V<version>` are skipped, and so is a release without this computer's zip (`Audio-Multitool-<version>-windows.zip`,
`…-mac.zip`) or without GitHub's SHA-256 for it (`digest`). Versions compare in hundredths up to 7.75 and as semver from 8.0.0 (`releases.version_key`:
7.4 > 7.35). Intel Macs and Linux get no updates (there is no build for them).

**The quiet check** (`runner.Updates.quiet_check`, 5 s after the window is up, on a thread): only when the last check
(`update_checked` in settings.json) is a day old or more (or in the future: the clock was turned back). While the app stays
open (close to tray), it looks every `AGAIN_MS` (3 hours) whether a day has passed (v.8.10.0). Problems only
go to Activity → Log. A newer release it finds is kept in settings.json (`update_found`), so the note and the Update
button show at the next start without asking again. Never in the tests or the start-up check (both skip `main()`'s
start-up steps).

**How often, and what then (v.8.34.0):** `update_every` (`releases.EVERY`: start, day, week = 7 days, month = 30 days, never) replaces the fixed day above;
`start` checks once per start and never on the `AGAIN_MS` timer. `update_then`: `ready` (the default, also for those who had the app before) or `tell`.
With `ready`, `Updates.get_ready` runs after every check of its own that found a release (not after **Check for updates**, which only shows what it found, v.8.36.0): `cannot_write` on a thread (cannot be replaced: it only tells, with
the releases page), then the job below with `quiet` (the bottom bar says nothing about it) and without a question at closing. Ready:
`ready_quietly` → `MainWindow.show_restart_strip` (`panel.RestartStrip`: above the bottom bar, no focus, no window). A failure goes to the log and waits for
the next check. `update_under_way` holds the version meanwhile; it is still there at the next start when the app was closed in the middle, which then
goes on, also with `never`. Cancel clears it. The Update button works as before, with its question in a window.

**Update** (a Job, tool "Updates"; `prepare.prepare`):
1. `cannot_write`: the folder must be replaceable: a hidden folder can be made next to it and a file inside it.
   Otherwise (Program Files, a Mac app run from its download place) the group says why and offers the releases page.
2. A hidden temporary folder `.Audio Multitool-update-…` NEXT TO the app (same drive, so the swap is a rename).
3. Download with `app.setup.install.Web` (https only, certificates checked, at most 400 MB); only from
   `https://github.com/drglovedemo/audio-multitool/releases/download/`. SHA-256 must equal GitHub's `digest`.
4. Unpack: Windows with `zipfile`, every name inside `Audio Multitool/` (no `..`, no absolute path, at most 1.5 GB);
   Mac with `ditto -x -k` (keeps the app's links and signature), then `codesign --verify --deep --strict`.
5. Start the new copy once with `AUDIO_MULTITOOL_CHECK` (temporary settings inside the temporary folder, off-screen,
   its own single-copy name; `child_env` drops what PyInstaller set up for the running copy and sets
   `PYINSTALLER_RESET_ENVIRONMENT=1`). Its report must give the expected version, no failed part, no broken tool page.
Failure or Cancel deletes the temporary folder. Success asks **Restart to finish the update?** (does not wait);
**Later** keeps **Restart now** in the group.

**Closed without Restart now (v.8.10.0):** only **Restart now** installs an update; closing the app does not. The
prepared folder holds `ready.json` (the release, the app folder it is for, one fingerprint over every file). A few seconds after the
next start `prepare.find_ready` looks for it on a thread: same version and checksum as the release found, same app
folder, no `old`/`failed`/`started` in it (a finishing step got far), not one file changed, and the very folder this account's app
made: `update-ready.json` beside settings.json says which one that is, with the folder's number on the drive. (Where another account may make folders
beside the app, it could otherwise put a ready-looking copy there.) Then **Restart now** shows at
once, without a question and without a second start-up test; otherwise the folder is swept and Update downloads again.
A newer or withdrawn release found by the daily check puts the prepared one aside. Installing silently at an ordinary
close was left out on purpose: nobody would be there to see a version that does not start.

**Restart now** (`MainWindow.restart_for_update`, `swap.py`): writes `update-running.json` next to settings.json and
starts the helper on its own (Windows: `powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File finish-update.ps1`, with
`CREATE_NO_WINDOW`, out of the app's job; any letters in the folder's name are fine, also ’ and [ ]; Mac: `/bin/sh finish-update.sh` in its own session), then closes like Quit (the usual
questions about running jobs come; if the window stays open, the helper is stopped again) and quits. The helper:
waits for the old process (60 s) → renames the app folder/`.app` into the temporary folder (`old`; retries 30 s: a
virus scanner may hold a file) → moves the new copy into its place → starts it (Windows: the same `.exe` path; Mac: the
program inside the `.app`, run directly) → waits up to 90 s for the new copy's marker (`swap.confirm_started`, called
by `Updates.startup` right after the window is up) → deletes the temporary folder with the old copy. Old copy gone
early, new copy not starting, or a rename failing: the old copy goes back and is started again. It writes
`update-result.txt` (code, versions, its log) before starting a copy; the next start logs it and, unless it is `ok`,
shows it in the group and the bottom bar. A copy that started but did not confirm: the old copy stays in the
temporary folder; leftovers older than 10 minutes are deleted at a later start (`prepare.sweep`, not while
`update-running.json` is recent). Same path, so Start with Windows, "Open with" and shortcuts keep working; the single
copy rule is not in the way, as the old copy has ended. If power fails exactly between the two renames, the app folder
is missing and the old copy is in the `.Audio Multitool-update-…\old` folder next to it: rename it back.

**Trying it without publishing anything** (`AUDIO_MULTITOOL_UPDATE_SOURCE`, testing only): a folder holding a
`releases.json` in GitHub's format whose `browser_download_url`s are file names in that folder, and those zips. Set the
variable (and, to keep real settings apart, `AUDIO_MULTITOOL_CONFIG` and `AUDIO_MULTITOOL_INSTANCE`) in a PowerShell
window and start the packaged app from it; the log says the test folder is used. Section 7 says what was checked this way.

**Tests:** `tests/test_update.py`: versions, fake release lists (newer, older, drafts, missing zips, missing checksums),
once a day, wrong checksum, no checksum, cancel, unsafe zips, the new copy's start check (a stand-in program), the
environment for a new copy, unwritable folders, leftovers, the helper itself on a fake app folder (swap, roll back after
a crash, app does not close, folder in use on Windows), Settings → General → Updates, the bottom-bar note, Restart now and Later.
`--online` reads the real release list.

### 3.3 The app moves itself to its place (`app/moving/`, v.8.42.0, as in Video Multitool)

`%LOCALAPPDATA%\Programs\Audio Multitool` on Windows, `/Applications` (or `~/Applications`) on a Mac. Setup's options offer it, switched on for a new
copy, unless the app is on a stick or another drive (`place.standing`); others get one line in the window, once, and a row in Settings. The source
version never moves.

1. **Get ready** (`work.prepare`, a job): enough room; a hidden folder beside the place, with the updates' prefix; every file of the app's own is copied,
   compared by checksum and written to the disk; the copy is started once with its start check. Until here nothing has changed.
2. **Close** as Quit does, with the usual questions (`MainWindow.restart_for_move`). Not while a job runs.
3. **Put in place** (`work.put_in_place`): what is there is looked at once more; an older copy with anybody else's file in its folder stops the move. An
   older copy is renamed into the hidden folder, the new one into its place. `app-move.json` beside the settings says how far it is (`note.py`).
4. **Start there** (`work.start_there`): the old copy waits until the new one says that it runs. If that one ends without a word, everything is renamed
   back and the old copy opens again with the reason.
5. **The new copy** (`arrive.settle`) waits for the old one to end, lets the entries follow (`entries.py`: Start menu, desktop shortcut, Explorer's menu,
   "Open with", Start with Windows; only those that led to the old place or nowhere) and moves the old folder to the Recycle Bin, and an older copy that
   was here too (`work.finish`). The note goes last: after a crash the next start does it again. Setup goes on at the programs.

- **What is the app's own** is written down by the build: `_internal/app-files.json`, every file with its checksum (`files.write_list`). A file that is
  not in it, or not as it was built, keeps the old folder where it is. On a Mac the app's signature answers that.
- **After a power cut** at any step one whole copy is there; `work.recover` puts an older copy back that was set aside. `tests/test_moving.py` cuts at
  every single step.
- **A copy as new or newer** is there: it is opened instead, and offers to take this one away.
- **A second start** while the app moves waits for the new copy (`app.main.wait_while_moving`).
- On a Mac a download runs from a random read-only place; `launch.original_bundle` asks macOS where it really is. If macOS does not say, the app says that
  the old copy can be deleted by hand.
- **To try a build without touching this computer:** `AUDIO_MULTITOOL_TRIAL` names a folder that stands in for Programs, Downloads, the desktop, the Start
  menu, the registry and the Recycle Bin (`app/trial.py`). All tests run with it.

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
- **Run tests** is off (Settings → Advanced says why): a build has no Python and no test files. Instead, each build is
  started once with its start-up check by whatever built it (`packager/check.py`).
- Single running copy and file hand-over (`app/handover.py`, `app/single.py`) work the same: a one-folder build is one
  process, like `pythonw.exe`. On Windows the hand-over comes earlier (section 4.1). Mac: `argv_emulation=False`, so Finder's open-file events reach Qt as before.
- The Mac bundle id is `local.audio-multitool.packaged` (the source `.app` uses `local.audio-multitool`), so macOS
  keeps their permissions (Full Disk Access for Safari sign-in) apart.
- Version: window title from `core.__version__`; also the Windows program's Properties (version file from
  `recipe.windows_version_text`, which also makes Task Manager say "Audio Multitool") and the Mac's Get Info.
- The command-line tools (`python -m tools.…`) exist only in the source version.

### 4.1 The Windows program's first steps (v.8.13.4)

PyInstaller runs its own preparations ("runtime hooks") before `run.pyw`. Measured on a Windows PC, milliseconds after
the program was started: its starter program and Python are ready at 56; then `pyi_rth_inspect` until 105,
`pyi_rth_pyside6` until 211 (it imports QtCore), `pyi_rth_pkgutil` until 214, `pyi_rth_multiprocessing` until 236. For a
normal start most of that is only moved (the app needs QtCore, inspect and subprocess anyway). For a double-clicked song
while the app is open, all of it was wasted. So:

- **`packager/hooks/first_hand_over.py`** runs first (`recipe.first_hooks()`, PyInstaller puts a spec's own
  `runtime_hooks` before its own): `handover.first` gives the files to the running copy and the program ends there. When no
  copy runs (or on any error) nothing has changed: the preparations follow and `app.main` asks again, then `single.claim`.
- It ends with `os._exit`: after `sys.exit` PyInstaller's starter program needed another ~55 ms.
- **`pyi_rth_multiprocessing` is left out** (`recipe.NEEDLESS_HOOKS`): it only serves programs that start themselves again
  as `multiprocessing` workers. The app has none (a test checks); one that did would need the hook back.
- Windows only: a Mac opens songs in the running copy itself, and the Mac app was not timed.

Measure with `perf/warm_open.py` (double-click while open) and `perf/cold_start.py` (app closed), old and new build
taking turns (medians, December 2026): double-click while open 295 → 63 ms (20 runs each); app closed, "Python running"
250 → 220 ms and first sound 1475 → 1460 ms (12 runs each). Of the 63 ms about 55 are Python and PyInstaller's starter
program starting at all; the hand-over itself takes about 6.

## 5. Files

| File | What it does |
|---|---|
| `packager/recipe.py` | Name, version, every app module (PyInstaller is told about all of them: tools are found by name at run time), excluded packages, the start-up scripts (section 4.1), Mac Info.plist, Windows version text |
| `packager/hooks/first_hand_over.py` | The Windows program's first step (section 4.1) |
| `packager/audio_multitool.spec` | PyInstaller's recipe (one folder; Mac: `.app` bundle) |
| `packager/build.py` | Makes the icon (drawn by `core/theme.py`), runs PyInstaller, Mac: checks the signature and zips with `ditto`, then runs the start-up check |
| `packager/check.py` | Starts a build (or the source version) with temporary settings and `AUDIO_MULTITOOL_CHECK`; fails if any module, tool page, numpy/scipy or Qt Multimedia did not load; times the start |
| `app/startcheck.py` | Inside the app: writes that report once the window is up and quits (only when the variable is set) |
| `packager/release.py` | Publishes the GitHub release of the version on `main` (section 5.1) |
| `.github/workflows/mac.yml` | All Mac tests and the Mac app, on GetMac, only on request; keeps the download 30 days |
| `packager/windows_build.py` | The Windows app, on the maintainer's PC |
| `packager/mac_build.py` | The Mac app on a Mac of one's own, when GetMac is down |
| `packager/run_tests.py` | All tests, in parts beside each other |
| `packager/quality.py` | Looks for mistakes, missing names, private data and secrets in the code; `--online`: known security holes of the packages; `--look <folder or zip>`: private data and secrets in something that goes out |

### 5.1 Releases

Merging into `main` makes no release: a GitHub release `V<version>` is published by hand, so several changes can share
one. Between releases they share **one upcoming version** and one CHANGELOG entry. The self-update (section 3.2) reads
these releases, so the names and the zip layout below must not change.

Since 30 December 2026 nothing runs on GitHub's own machines (its Macs kept a build waiting for 20 minutes): Windows is tested and built on
the maintainer's PC, the Mac on GetMac (getmac.io, a rented Apple M4, label `getmac`; its minutes are limited, so a run is started by hand).

**What a release has to prove.** `packager/run_tests.py` writes `dist/tests.json` after a complete green run, with the version, git's number for the tested files (the *tree*),
Python's version, and how many tests passed, were left out or needed a second try. It writes none when something was not committed, changed during the run, is ignored by git
beside the code, comes from other packages than the locked ones, was left out, or when a part stopped early. `release.py` refuses without that record for exactly the target's files
(it also looks in git's other work folders of the project). It is a guard against mistakes, not against somebody who writes the file by hand. The Mac job fails when its run would
leave no such record.

**What is tried on a finished app** (`packager/check.py`, for each build): every module and page loads, numpy and scipy calculate, pictures of every kind (JPEG, PNG, WebP, SVG) can be shown,
there are certificates for https, sound outputs are seen where the computer has some, every font, skin and icon is the source's, Qt's Spanish words are there, and Python is the wanted one.
Not tried: real sound, and a start with a double click.

0. **Before all that:** `python packager/quality.py --online` (section 1), and what only a person can try: [release-checks.md](release-checks.md).
1. **Windows tests:** commit on a branch; `python packager/run_tests.py` on the PC (a few minutes, all tests in parts).
2. **Merge** with `--no-ff` once they pass, push `main`.
3. **The Mac:** `gh workflow run Mac --ref main` runs all Mac tests and, if they pass, builds the app. (A run of the branch counts too, when its
   files are the same as `main`'s.) Find it with `gh run list -w Mac -L 1`.
4. **Release:** `python packager/release.py <mac-run-id>` in the project folder on the PC, with `main` checked out. It builds the Windows app
   itself (`packager/windows_build.py`: an environment of its own with exactly the locked packages, the start-up check, no names of this
   computer in the app), unless that was done from the same files. It refuses a Mac run that did not test, and any app built from different files
   (it compares git trees). It zips the Windows folder as `Audio-Multitool-<version>-windows.zip` with `Audio Multitool/` at the top, takes the Mac
   zip as built, uses the CHANGELOG entries since the last published version as the notes, tags the target commit (a `V<version>` tag that is
   already on that commit is fine; on another commit the script stops) and uploads both zips as a **draft**, which only the maintainer sees. When GitHub's
   checksums are those of the files here, the draft becomes a normal release, and it is checked that the self-update finds the new version on both systems.
   Otherwise the draft is deleted and nothing was ever public.

**Without tests** (only when the maintainer asks for it, for a tiny fix): `gh workflow run Mac --ref main -f what=build`, then
`python packager/release.py <mac-run-id> --untested`. The next release's tests cover it.

**On the owner's MacBook (the backup, when GetMac is down):** when `main` holds the release, on the Mac in the project folder: `git switch main &&
git pull`, then `python3.15 packager/mac_build.py` (Python from python.org, not Homebrew's: the script says so). It runs all tests (`--no-tests`: they passed there on these
files already, and the record says so; `--untested`: the maintainer wants none), builds in `build/mac-env`, starts the app once, looks for names of the computer in it and uploads it as the draft `mac-build-<version>`, which nobody else
sees. Then on the PC `python packager/release.py --macbook`: the same checks; it removes the draft. Never register the MacBook as a GitHub
runner: the project is public.

**Pull requests:** no code of others runs anywhere by itself. Read it first; then test it like a branch of one's own ([CONTRIBUTING.md](../CONTRIBUTING.md)).

### 5.2 The pictures in README.md

`python design/preview.py` makes all of `docs/screenshots/` again, hidden and silent; `--only player,library` some of them. The front page shows
Monochrome only. `--skins` makes `docs/skins/` (every page in every skin, about 4 MB) for `docs/skins.md`: for a release, when pages changed visibly. Do it when a
change shows in one of them, and look through them before each release. The songs come from `design/preview-music/` (a folder per album,
songs with tags and covers; git ignores it, so another computer needs its own). A picture that would show a name or folder of the
computer is not saved. Look at each one before committing it: no links, no private names. `tests/test_front_page.py` checks that README
shows exactly these pictures.

**Building on your own computer** (`packager/windows_build.py` and the Mac run do it for a release, section 5.1): from the project folder,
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

**Windows:** the program is not signed either. Downloaded with a browser, Windows SmartScreen may
say "Windows protected your PC" on the first start: **More info → Run anyway**. Unblocking the downloaded zip first
(right-click → Properties → Unblock) avoids it. Antivirus programs sometimes flag PyInstaller programs (false
positives); none was seen with Windows Defender on a Windows PC.

**Oldest systems:** see [platforms.md](platforms.md). The Mac app's `Info.plist` does not name the oldest macOS it needs (`LSMinimumSystemVersion`), so an older
Mac gives no clear message.

## 7. Not checked automatically

The short list for a person, before a release: [release-checks.md](release-checks.md). In full:
- A real double-click start of the downloaded builds on each computer (they are only started off-screen).
- Mac: what a person sees of the packaged `.app` (Gatekeeper, Dock icon, Finder "Open with", menu bar name,
  sound output, Homebrew programs found from Finder). The rented Mac builds it and starts it hidden.
- Windows 10, Windows on Arm, macOS 14 and 15.
- Start with Windows from the packaged program at a real sign-in; "Open with" a selection of songs in Explorer.
- Antivirus and SmartScreen reactions to the Windows program.
- Self-update on a real Mac (the tests run the helper script on a fake app folder; the whole update was tried on
  Windows only, from a local 7.45 build to a test 7.5 build: section 3.2), and a virus scanner other than Windows
  Defender holding the app's files during the swap.
- The setup window on a really fresh PC or Mac (no programs anywhere), and a virus scanner's reaction to programs the
  app downloaded. Real installs run on a Windows PC and, on request, on GetMac (`-f what=downloads`).
