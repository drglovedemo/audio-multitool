# Audio Multitool

One app (Windows and Mac) for downloading, tagging, converting and playing audio, with a live equalizer and offline BPM and key detection. It replaces four separate tools (YouTube Downloader, SoundCloud Downloader, Audio Converter and Audio Tagger).

**Your original files stay as they are** unless you choose otherwise: only the **Save to original** buttons (Library & Tags, BPM & Key) and Convert's **Convert next to originals** work in your own folders. They ask first (Library & Tags until you tick "Don't ask again") and keep the old version (Recycle Bin or Trash, else `Originals backup`). Everything else goes into the output folder. Saving tags again can update a copy the app created, provided no other program has changed it since; otherwise, a new copy is saved.

For setup and everyday use, read this file. [CHANGELOG.md](CHANGELOG.md) lists changes;
[ARCHITECTURE.md](ARCHITECTURE.md) explains the code and maintenance rules.

**Look:** eight skins, each light or dark. **Settings → App → Skin** shows a small picture of each (Hi-fi silver, Monochrome,
Tag desk, Playlist 98, Jukebox, Pocket synth, Two-ink print, Tracker 87); **Appearance**, below it, has System (follows Windows or macOS), Light and
Dark. Both change at once, no restart. The setup window also asks for a skin the first time the app starts.

**Language:** English or Español (México). The first time the app starts, a small window asks which one you want
(your computer's language is picked to begin with). Change it later in **Settings → App → Language**; the new language
shows after a restart (**Restart now** does it). Every page is translated: the setup window, Settings,
updates, the sidebar, the five tools and the messages. (File-safety messages and technical log lines stay in English.)

## Tools

| Tool | What it does |
|---|---|
| **Download** | Downloads audio (or video) from YouTube, SoundCloud, Bandcamp, Mixcloud, TikTok and 1,000+ other sites via yt-dlp. Handles playlists; YouTube playlists and albums download several songs at a time (Settings → Downloads → Downloads at once). Audio default: M4A if available, else MP3. Songs you downloaded before are skipped; **Download skipped again** gets them anyway, and **Retry failed** tries the failed ones again, both exactly as first asked for. You can add links while others download, cancel one link by right-click, and **Continue** what was cancelled or left when the app closed. **Tidy names and covers** turns "Artist - Song (Official Video)" into a clean artist and title. These never skip: if the old file is still there, the new one is saved next to it as "name (1)". |
| ↳ Download as album | In Download's ▾ menu. Puts a set, a playlist or several single links into one folder in `Albums`, numbered (`01 - Artist - Title`) and tagged as one album (album, track number, album artist), with an optional cover embedded in every song. You pick the tracks, their order and the album name first. |
| ↳ SoundCloud artwork | Under More options → Get SoundCloud artwork…. Saves only the full-size cover art from SoundCloud tracks, sets or profiles into `Artwork`. |
| **Library & Tags** | Edits tags for MP3, M4A, AAC, FLAC, Ogg, Opus, WAV, AIFF and WMA: title, artist, album, track, year, genre, BPM, key, explicit flag (M4A), cover art. Can sort, reorder and number tracks, with Undo (Ctrl+Z). **Save selected** writes a tagged copy into `Tagged`; **Save to original** writes into the song itself (it asks first). Settings → Files can make the main button **Save all changes to originals**. **Names** has *Tidy names…* (cleans titles and artists, showing every change first) and *Rename files…* (only files the app made). **Find** (Ctrl+F) and the chooser beside it show only some songs, for example those without a cover. |
| ↳ Export for Apple Music | Saves your changes, then asks for a name, an optional cover for every song and "Mark as Explicit". Makes AAC 256 kbps `.m4a` files (copied without re-encoding if already AAC) in a new folder in `Apple Export`, one folder per export, even for a single song. |
| ↳ Export for Spotify | Same window. MP3 320 kbps (copied if already MP3), ID3v2.3 tags, one square cover, in a new folder in `Spotify Export`. Spotify does not show an Explicit badge for local files. |
| **Convert** | Converts between formats with ffmpeg: presets (also **Car or phone**, MP3 320) or custom encoder, sample rate, channels and bit depth. Tags and covers come along. **Keep album folders** gives each album its own folder; **Convert next to originals** puts the new file beside the song. |
| **BPM & Key** | Finds each song's tempo (BPM), key (e.g. A minor) and Camelot code (e.g. 8A, for DJ mixing), fully offline. Shows when a result is unsure ("could also be 85 BPM"), has a BPM range setting like DJ software, and can copy the list or save it as a CSV file in `Reports`. **Save to tags** writes the BPM and key into the songs' tags (tagged copies, or your originals after a question; it shows first what would be replaced). **Save playlist…** saves the songs shown, in that order, as a playlist file in `Playlists`. |
| **Player** | Plays songs, and the sound of videos, from a list: play/pause, previous/next, a seek bar, volume, shuffle and repeat, with the cover and tags of the song playing. **Edit tags** opens the song in Library & Tags. It only plays files; it never changes them. The **Play** and **Add to queue** buttons and right-click entries in Download, Library & Tags, Convert and BPM & Key send songs here without switching pages. A live **equalizer** (plus or minus 12 dB per band) works while a song plays: sliders, ready-made presets (Flat, Bass boost, Bass cut, Vocal, Treble boost, Loudness), an on/off switch and Reset. Press **Adjust bands** to see the sliders. The key at the end of that row chooses where the sound plays. It starts with ten bands (31 Hz to 16 kHz); **Add band** and **Remove** (the band you last clicked) let you have 3 to 20, and you can type any frequency from 20 Hz to 20 kHz in the box under a slider (62, 1.5k, 1500 or 1.5 kHz all work). **Standard bands** goes back to the ten. The **Limiter** keeps loud parts from distorting; you can switch it off (the app asks first). It changes only what you hear, never the files. When the app starts, your last list is back with the song paused where you left it (a switch in Settings turns this off). **Right-click** a song to play it next, move it, edit its tags, show its file or see its **File info** (file type, codec, bit rate, sample rate, bit depth, size…); **Undo** puts back what Remove or Clear took away. The **⋯** button has Find, *Save the list as a playlist* (`.m3u8`) and the **sleep timer**; Add files also opens `.m3u8` and `.m3u` playlists. On Windows the keyboard's media keys work the Player from any program. **Big view** (Ctrl+B) shows the cover as large as the window allows, with the title, artist and album in large text; the song list and the equalizer are hidden until you press **List view**. The Player remembers which view you used. **Mini player** (Ctrl+Shift+M, or the tray icon's menu) opens a small window that stays on top of other windows, also while the main window is minimised or in the tray: cover, title and artist, previous / play-pause / next, a seek bar and the volume, and a button back to the full window. Drag it by any empty spot to move it; × closes it. It opens where you left it. If you unplug your headphones or change the sound output, the music moves to the computer's new output; if there is none left, it pauses and **Play** carries on from the same place. |
| **Settings** | Output folder, program locations, **Use sign-in from browser** (for videos that need you signed in), speed (how many files and downloads run at once), **Use animations**, **Start and close** (close button keeps the app in the tray; Start with Windows, Windows only), **Open audio files with Audio Multitool**, a list of every file the app has created, and **Advanced → Run tests** to check that every tool works on this computer. |

Files can be passed between tools with the **Send to** buttons. They send what the list shows: the selected rows, or every row if none is selected (most buttons say which). If the other tool is busy, nothing is sent and the app says so.

In Library & Tags, Convert, BPM & Key and Player, **Add folder…** creates a collapsed folder row. Click its arrow to show the songs, or select the folder row to work with all its songs. In the Player, expand the added folder and then its subfolders to browse your music. Selecting a subfolder selects the songs inside it, including songs in deeper folders. The arrow beside **Player** in the sidebar reopens one of the last five folders added to the Player.

## Browser sign-in for downloads

Leave **Settings → Use sign-in from browser** set to **None** for links that do not need an account.
For a link that needs sign-in, first sign in to that site in the selected browser.

On Windows, Brave, Chrome and Edge can lock their sign-in data while running. If the download
says the data is locked:

1. Exit the selected browser completely, then retry the download.
2. If it still says locked, save any work in that browser, press **Ctrl+Shift+Esc** to open
   Task Manager, and end any remaining processes for that browser. Retry with the browser closed.
3. For a public link, select **None** and retry. If sign-in is needed, sign in to the site in
   Firefox, then select **Firefox** in the app instead.

An **encrypted** sign-in error is a different problem; closing the browser may not fix it.
Try signing in with Firefox and selecting it instead. The app does not bypass browser protections.
To read a failed download's full error message, right-click its row and choose **Details…** (or select it and
press Ctrl+I). The Details window can copy the message and, for sign-in problems, has an **Open Settings** button.

## Keyboard shortcuts

On a Mac, use **Cmd** where this says Ctrl. Hover over a button to see its shortcut, or press **F1** for the whole list
(also in Settings → App → Keyboard shortcuts).

| Keys | What it does |
|---|---|
| Ctrl+1 … Ctrl+5 | Download, Library & Tags, Convert, BPM & Key, Player |
| Ctrl+6 | Settings |
| Ctrl+O | Add files… (Library & Tags, Convert, BPM & Key, Player) |
| Space | Play / pause (Player) |
| Left / Right | Back / forward 5 seconds (Player) |
| Enter | Play the selected song (Player); opens or closes a selected folder |
| Ctrl+B | Big view / List view (Player) |
| Ctrl+M (Mac: ⌃M) | Mute / sound on (Player) |
| Ctrl+F | Find in the list; Esc closes it (Library & Tags, Player) |
| Alt+Up / Alt+Down | Move the selected songs up / down (Player) |
| Ctrl+Z / Ctrl+Y | Undo / redo an edit (Library & Tags). In the Player Ctrl+Z puts back what Remove or Clear took off the list |
| Ctrl+Up / Ctrl+Down | Previous / next song while editing (Library & Tags) |
| Ctrl+J (Mac: ⌘J) | Show or hide Activity |
| Ctrl+Shift+B (Mac: ⇧⌘B) | Side menu: only icons, or icons and names |
| Ctrl+I (Mac: ⌘I) | File info: the selected song's codec, bit rate, sample rate… (Player) |
| Ctrl+Shift+M | Mini player: open / close (Player). In the mini player: Space, Left / Right, Ctrl+Left / Ctrl+Right (previous / next song), Up / Down (volume), Esc (close) |
| Tab | Move to the next button or list; the one you are on gets an outline |
| Esc | Close Activity, when you are inside it |
| F11 (Windows) | Enter or leave fullscreen |
| F1 | The list of all keyboard shortcuts |
| Delete | Take the selected songs or files off the list (Library & Tags, Convert, BPM & Key, Player); nothing is deleted |
| Ctrl+I | Details of the selected row: the full message, ready to copy (Download, Convert, BPM & Key, Activity) |
| Ctrl+S | Save all changes (Library & Tags) |

Space and Left / Right work for the control you have moved onto with Tab. For example, Space presses a button, and Left / Right move a slider (volume, equalizer, seek bar) or open and close a folder in the list. In the seek bar, Left / Right move 5 seconds, Page Up / Page Down 30 seconds, and Home goes to the start.

## Output folder

By default this is `Music\Audio Multitool` (Windows) or `Music/Audio Multitool` (Mac) in your user folder. You can change it in Settings. Inside it:

`Downloads` · `Videos` · `Albums` · `Artwork` · `Tagged` · `Converted` · `Apple Export` · `Spotify Export` · `Playlists` · `Reports`

## If something goes wrong

**Activity → Log** (Ctrl+J, on a Mac ⌘J) shows what the app did, with times; **Copy** copies it and **Open file** opens the log
file, which also has the earlier runs. The file is `activity.log` in `%APPDATA%\Audio Multitool` (Windows) or
`~/Library/Application Support/Audio Multitool` (Mac). If the app cannot start at all, it says why and writes
`start-error.log` in the same folder. These files hold the names and folders of your songs, stay on your computer and are never
sent anywhere.

## Packaged app (no Python needed)

GitHub builds a ready-to-run copy for Windows and for Macs with Apple silicon (M1 or newer) from every change. It needs
no Python and no `.venv`. It uses the same settings, download history and output folder as the source version.

**First start on a new computer:** a setup window opens a moment after the app starts and first asks for the language
(English or Español (México)); press **Continue**. The app needs three free programs, **ffmpeg** (with ffprobe),
**yt-dlp** and **Deno**: the window lists them next. If any is missing, press **Install all** (or
**Install** on one row) and wait until each row says **✓ Installed**, then **Continue**. Each program is downloaded from
its publisher, checked, and kept in the app's own folder (`%APPDATA%\Audio Multitool\programs` on Windows,
`~/Library/Application Support/Audio Multitool/programs` on a Mac); no admin password is needed and nothing else on the
computer changes. Downloads are about 190 MB on Windows and 135 MB on a Mac. Programs that are already installed (for
example with winget or Homebrew) are used as they are. Later starts open the window only when a program is missing.
Later: Settings → Programs → **Install** or **Run setup again** (it starts with the language again).

**Download:** https://github.com/drglovedemo/audio-multitool/releases → the top release → under **Assets**, click
`Audio-Multitool-<version>-windows.zip` or `Audio-Multitool-<version>-mac.zip` (no GitHub account needed). Every
version is published there. Builds of unreleased changes: **Actions** → **Build apps** → a green run → **Artifacts**
(signed in to GitHub; kept 30 days).

**Windows**
1. Right-click the downloaded Windows zip → **Properties** → tick **Unblock** → OK. (This stops the
   "Windows protected your PC" warning.)
2. Right-click it → **Extract All…** → type `%LOCALAPPDATA%\Programs` as the folder → **Extract**. (The zip holds an
   `Audio Multitool` folder, so the program ends up in `%LOCALAPPDATA%\Programs\Audio Multitool`.)
3. Double-click **Audio Multitool.exe** in that folder. If Windows still says "Windows protected your PC": **More info →
   Run anyway**. The setup that opens the first time can put the app in the Start menu and in Windows search
   (also later: Settings → App).

**Mac**
1. Double-click the downloaded `Audio-Multitool-<version>-mac.zip` (Safari may already have opened it; from Actions
   there is one more zip inside to open). Drag **Audio Multitool.app** to **Applications**.
2. Double-click it in Applications. The app is not signed by Apple (that needs a paid Apple Developer account), so macOS
   refuses it the first time: click **Done**. Open **System Settings → Privacy & Security**, scroll down to
   "Audio Multitool was blocked…", click **Open Anyway** and enter your password. After that it opens normally.
   (On macOS 14 or older: right-click the app → **Open** → **Open** instead.)

**Updating (version 7.45 and later):** Settings → **Updates** → **Check for updates**. When a newer version is
published, the group shows what is new; press **Update**. The app downloads it, checks it and test-starts it in the
background (Activity shows the progress; **Cancel** leaves nothing behind), then asks **Restart to finish the
update?** → **Restart now**: the app closes and opens again as the new version within a few seconds. If anything goes
wrong, the old version is put back and the next start says why. If you choose **Later**, press **Restart now** in Settings →
**Updates** whenever you like, also after closing and opening the app; nothing is downloaded twice. Settings, installed programs, music and the output
folder are not touched. The app also checks quietly once a day, a few seconds after it starts, and then shows
**Update available** in the bottom bar. It needs a folder it may change (the ones above are fine; Program Files or
`/Applications` on a Mac account without admin rights are not): there it offers **Open the releases page** instead.
**Version 7.35 and older have no Update button:** update them once by hand: quit the app (tray icon → Quit), delete the
old folder (Windows) or app (Mac), and install the new download as above. Your settings stay.

**What is different from the source version:** Settings → Advanced → Run tests is off (GitHub tested the build), and
the command-line tools are not included. Start with Windows and "Open with" work, but only one copy can have them: press
**Set up** (or turn Start with Windows off and on) in the copy you want to use. Details: [docs/packaging.md](docs/packaging.md).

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
5. Check everything works: in the app, Settings → Advanced → Run tests. Settings → Programs lets you choose program locations if they were not found automatically.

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

## Open audio files with Audio Multitool (instead of VLC)

You can make Audio Multitool the app that opens your audio files. Double-clicking a song, or choosing several and opening them together, plays them in the Player: the first starts at once and the others queue after it, in name order. If the app is already open, the songs go to that window (it never opens a second one). Only audio files are offered: .mp3, .m4a, .m4b, .aac, .flac, .ogg, .oga, .opus, .wav, .aif, .aiff, .wma, .wv, .ape, .tta, .ac3, .eac3, .dts, .mka, .caf, .amr, .au, .w64, .mpc and .alac. Videos are not, so they keep opening in VLC.

On Windows, if some songs from a selection arrive late, they join the queue in name order and the current song keeps playing. Once the selection starts playing, double-click another song to play it.

Neither Windows nor macOS lets an app make itself the default. You set it up once in the app, then choose it yourself:

**Windows**
1. In the app: **Settings → Open audio files with Audio Multitool → Set up**. Windows' Default apps page opens.
2. In File Explorer, right-click an audio file (for example an .mp3) → **Open with** → **Choose another app** → **Audio Multitool** → **Always**. Repeat for each file type you want (.flac, .wav…).
3. To undo: **Settings → Remove** in the app, then pick another app in step 2.

**Mac**
1. In the app: **Settings → Open audio files with Audio Multitool → Set up**. This makes **Audio Multitool.app** in the project folder again, now able to open audio files.
2. In Finder, select an audio file, press **⌘I** (Get Info) → **Open with** → choose **Audio Multitool** → **Change All…** → **Continue**. Repeat for each file type you want.
3. To undo: choose another app in step 2.

If you move or rename the project folder or recreate `.venv`, press **Set up** again (as with the shortcut).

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

GitHub also runs the offline tests on Windows and macOS for every push and pull request (the repository's **Actions** tab shows the result). How the tests work: [docs/tests.md](docs/tests.md).

## Licence

Audio Multitool is free software under the **GNU General Public License, version 3 or later** (`LICENSE`). The
code is public on purpose (GitHub gives public projects unlimited automatic testing time). The parts it is built on and
their licences are in `THIRD-PARTY-NOTICES.md`; the packaged app carries both files.
