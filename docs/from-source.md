# Run Audio Multitool from source

For everyone who wants to change the code or use the command-line tools. The ready-made app needs none of this:
[download it](https://github.com/drglovedemo/audio-multitool/releases/latest).

## Setup (Windows)

1. Install **Python 3.15** from [python.org](https://www.python.org/) (the version in `.python-version`; GitHub's checks use the same). Enable **Add Python to PATH** if the installer offers it.
2. Get the project: on [its GitHub page](https://github.com/drglovedemo/audio-multitool) click **Code → Download ZIP** and extract it (or `git clone https://github.com/drglovedemo/audio-multitool.git`). Open the project folder in File Explorer. Click the address bar, type `powershell`, and press Enter. Create the project's private Python environment and install its packages:
   ```powershell
   py -3.15 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
   ```
   These commands use this project's packages without affecting other projects. You do not need to activate the environment. `requirements-lock.txt` installs exactly the package versions that were tested together.
3. Install the external programs:
   ```powershell
   winget install Gyan.FFmpeg
   winget install yt-dlp.yt-dlp
   winget install DenoLand.Deno
   ```
   - **ffmpeg + ffprobe**: reading and converting audio
   - **yt-dlp**: downloading
   - **Deno**: helps yt-dlp with YouTube

   (Or skip this step: the app's **Set up programs** window installs any missing program into its own folder. The
   tests below still need ffmpeg and yt-dlp installed this way.)
4. Close and reopen PowerShell from the project folder so it sees the newly installed programs. Create the double-click shortcuts using this project's Python:
   ```powershell
   .\.venv\Scripts\python.exe -m app.shortcut --desktop
   ```
   Double-click **Audio Multitool.lnk** in the project folder or on the Desktop. This shortcut uses the private environment; double-clicking `run.pyw` directly may use a different Python. If you move or rename the project folder or recreate `.venv`, run the shortcut command again.
5. Check everything works: in the app, Settings → Advanced → Run tests. Settings → Advanced lets you choose program locations if they were not found automatically.

To start with the console visible (to see errors), run this from the project folder:

```powershell
.\.venv\Scripts\python.exe -m app.main
```

## Setup (Mac)

1. Install [Homebrew](https://brew.sh/) if you don't have it, then in Terminal:
   ```bash
   brew install python@3.15 ffmpeg yt-dlp deno
   ```
   Use Python 3.15 (the version in `.python-version`; GitHub's checks use the same). Available audio formats depend on the installed ffmpeg: Convert only offers presets it supports. The Mac build checked for this project lacks `libvorbis`, so it does not offer Ogg Vorbis.
2. Get the project: on [its GitHub page](https://github.com/drglovedemo/audio-multitool) click **Code → Download ZIP** and open the zip (or `git clone https://github.com/drglovedemo/audio-multitool.git`). In Terminal, type `cd ` (with a space), drag the project folder from Finder into Terminal, and press Enter. Then set up its own Python environment:
   ```bash
   python3.15 -m venv .venv
   .venv/bin/python -m pip install -r requirements-lock.txt
   ```
3. Make the double-click app:
   ```bash
   .venv/bin/python -m app.shortcut --desktop
   ```
   This creates **Audio Multitool.app** (in the project folder and on the Desktop). Double-click it, or drag it to the Dock. If you move or rename the project folder or recreate `.venv`, run this command again. If the app doesn't start, look at `~/Library/Logs/Audio Multitool.log`.
4. Check everything works: in the app, Settings → Advanced → Run tests.

To start with the console visible (to see errors): `.venv/bin/python -m app.main`.

When setting up another computer, repeat its setup steps to create a new `.venv` and launcher;
do not copy those from the other computer. Your music and settings are kept separately from git.

## The ready-made app and this version

Both use the same settings, download history and output folder. Builds of unreleased changes: **Actions** → **Build apps** → a green run →
**Artifacts** (signed in to GitHub; kept 30 days).

**What is different from the source version:** Settings → Advanced → Run tests is off (GitHub tested the build), and
the command-line tools are not included. Start with Windows and "Open with" work, but only one copy can have them: press
**Set up** (or turn Start with Windows off and on) in the copy you want to use. Details: [docs/packaging.md](packaging.md).

## Command line

Download, Library & Tags, Convert and BPM & Key also run without the window. From the project folder on Windows:

```powershell
.\.venv\Scripts\python.exe -m tools.downloader --help
.\.venv\Scripts\python.exe -m tools.library --help
.\.venv\Scripts\python.exe -m tools.converter --help
.\.venv\Scripts\python.exe -m tools.analyzer --help
```

On a Mac, replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`. The Player is available in the app only.

## Project layout

```
app/      the window: sidebar, Activity log, Settings
packager/ builds the packaged app (PyInstaller); see docs/packaging.md
core/     shared code: settings, safe output, ffmpeg/yt-dlp runner, tags, jobs, parallel runs, theme
tools/    one folder per tool (downloader, library, converter, analyzer = BPM & Key, player)
          each has logic.py (the work), ui.py (its page) and tests/
          the first four also have cli.py and __main__.py for command-line use
```

Tools never import from each other, so each one can be changed on its own. Colours all come from one palette in `core/theme.py`.

## Tests

From the project folder on Windows:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest -q --online -m online   # only real-download tests
```

On a Mac:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q --online -m online   # only real-download tests
```

The ordinary run skips online tests; add `--online` without `-m online` to run everything, including real downloads. Tests need ffmpeg, ffprobe and yt-dlp on PATH, even if you set their paths in the app. They use temporary settings and test sounds, leaving your music and real settings alone. Allow roughly a minute on the Mac; timing varies by computer.

GitHub also runs the offline tests on Windows and macOS for every push and pull request (the repository's **Actions** tab shows the result). How the tests work: [docs/tests.md](tests.md).
