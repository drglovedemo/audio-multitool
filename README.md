# Audio Multitool

One app (Windows and Mac) for downloading, tagging and converting audio, and finding the BPM and key of songs. It replaces four separate tools (YouTube Downloader, SoundCloud Downloader, Audio Converter and Audio Tagger).

**Your original files are never changed.** Everything the app makes is written as a new file in its own output folder.

## Tools

| Tool | What it does |
|---|---|
| **Download** | Downloads audio (or video) from YouTube, SoundCloud, Bandcamp, Mixcloud, TikTok and 1,000+ other sites via yt-dlp. Handles playlists. Audio default: M4A if available, else MP3. Songs you downloaded before are skipped; the **Force download** button gets them again. |
| ↳ Download as album | Puts a set, a playlist or several single links into one folder in `Albums`, numbered (`01 - Artist - Title`) and tagged as one album (album, track number, album artist), with an optional cover embedded in every song. You pick the tracks, their order and the album name first. |
| ↳ SoundCloud artwork | Saves only the full-size cover art from SoundCloud tracks, sets or profiles into `Artwork`. |
| **Library & Tags** | Edits tags for MP3, M4A, AAC, FLAC, Ogg, Opus, WAV, AIFF and WMA: title, artist, album, track, year, genre, explicit flag, cover art. Can sort, reorder and number tracks. |
| ↳ Export for Apple Music | Saves your changes, then asks for a name, an optional cover for every song and "Mark as Explicit". Makes AAC 256 kbps `.m4a` files (copied without re-encoding if already AAC) in a new folder in `Apple Export`, one folder per export, even for a single song. |
| ↳ Export for Spotify | Same window. MP3 320 kbps (copied if already MP3), ID3v2.3 tags, one square cover, in a new folder in `Spotify Export`. Spotify does not show an Explicit badge for local files. |
| **Convert** | Converts between formats with ffmpeg: presets or custom encoder, sample rate, channels and bit depth. |
| **BPM & Key** | Finds each song's tempo (BPM), key (e.g. A minor) and Camelot code (e.g. 8A, for DJ mixing), fully offline. Shows when a result is unsure ("could also be 85 BPM"), has a BPM range setting like DJ software, and can copy the list or save it as a CSV file in `Reports`. |
| **Player** | Plays songs, and the sound of videos, from a list: play/pause, previous/next, a seek bar, volume, shuffle and repeat, with the cover and tags of the song playing. **Edit tags** opens the song in Library & Tags. It only plays files; it never changes them. The **Play** and **Add to queue** buttons and right-click entries in Download, Library & Tags, Convert and BPM & Key send songs here without switching pages. A **10-band equalizer** (31 Hz to 16 kHz, plus or minus 12 dB) works live while a song plays: sliders, ready-made presets (Flat, Bass boost, Bass cut, Vocal, Treble boost, Loudness), an on/off switch and Reset. Press **Show equalizer** to see the sliders. It changes only what you hear, never the files. If you unplug your headphones or change the sound output, the music moves to the computer's new output; if there is none left, it pauses and **Play** carries on from the same place. |
| **Settings** | Output folder, program locations, **Use sign-in from browser** (for videos that need you signed in), speed (how many files and downloads run at once), a list of every file the app has created, and **Advanced → Run tests** to check that every tool works on this computer. |

Files can be passed between tools with the **Send to** buttons.

In Library & Tags, Convert, BPM & Key and Player, **Add folder…** creates a collapsed folder row. Click its arrow to show the songs, or select the folder row to work with all its songs. The arrow beside **Player** in the sidebar reopens one of the last five folders added to the Player.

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
Hover over a failed download's status to read its full error message.

## Keyboard shortcuts

On a Mac, use **Cmd** where this says Ctrl. Hover over a button to see its shortcut.

| Keys | What it does |
|---|---|
| Ctrl+1 … Ctrl+5 | Download, Library & Tags, Convert, BPM & Key, Player |
| Ctrl+6 | Settings |
| Ctrl+O | Add files… (Library & Tags, Convert, BPM & Key, Player) |
| Space | Play / pause (Player) |
| Left / Right | Back / forward 5 seconds (Player) |
| Ctrl+S | Save all changes (Library & Tags) |

## Output folder

By default this is `Music\Audio Multitool` (Windows) or `Music/Audio Multitool` (Mac) in your user folder. You can change it in Settings. Inside it:

`Downloads` · `Videos` · `Albums` · `Artwork` · `Tagged` · `Converted` · `Apple Export` · `Spotify Export` · `Reports`

## Setup (Windows)

1. Install **Python 3.12 or newer** from [python.org](https://www.python.org/).
2. Install the Python packages:
   ```powershell
   python -m pip install -r requirements.txt
   ```
3. Install the external programs and make sure they're on your PATH (or point to them in Settings):
   ```powershell
   winget install Gyan.FFmpeg
   winget install yt-dlp.yt-dlp
   winget install DenoLand.Deno
   ```
   - **ffmpeg + ffprobe**: reading and converting audio
   - **yt-dlp**: downloading
   - **Deno**: helps yt-dlp with YouTube
4. Start the app by double-clicking `run.pyw`, or create shortcuts:
   ```powershell
   python -m app.shortcut --desktop
   ```

## Setup (Mac)

1. Install [Homebrew](https://brew.sh/) if you don't have it, then in Terminal:
   ```bash
   brew install python ffmpeg yt-dlp deno
   ```
   (Python 3.12 or newer. Homebrew's ffmpeg has no Ogg Vorbis encoder, so Convert doesn't offer Ogg Vorbis; everything else works.)
2. In Terminal, go to the project folder and set up its own Python environment:
   ```bash
   cd path/to/audio-multitool
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```
3. Make the double-click app:
   ```bash
   .venv/bin/python -m app.shortcut --desktop
   ```
   This creates **Audio Multitool.app** (in the project folder and on the Desktop). Double-click it, or drag it to the Dock. If you move or rename the project folder, run this command again. If the app doesn't start, look at `~/Library/Logs/Audio Multitool.log`.
4. Check everything works: in the app, Settings → Advanced → Run tests.

To start with the console visible (to see errors): `.venv/bin/python -m app.main`.

## Command line

Each tool also runs without the window:

```powershell
python -m tools.downloader --help
python -m tools.library --help
python -m tools.converter --help
python -m tools.analyzer --help
```

## Project layout

```
app/      the window: sidebar, Activity log, Settings
core/     shared code: settings, safe output, ffmpeg/yt-dlp runner, tags, jobs, parallel runs, theme
tools/    one folder per tool (downloader, library, converter, analyzer = BPM & Key, player)
          each has logic.py (the work), ui.py (its page), cli.py and tests/
```

Tools never import from each other, so each one can be changed on its own. Colours all come from one palette in `core/theme.py`.

## Tests

```powershell
python -m pytest -q
python -m pytest -q --online -m online   # also tests a real download
```

The tests take about 25 seconds on the Mac and need ffmpeg and yt-dlp installed. GitHub also runs them on a Windows and a Mac computer every time a change is pushed (the **Actions** tab of the repository shows the result).

On a Mac use the project's own Python: `.venv/bin/python -m pytest -q` (the same goes for the `python -m tools...` commands above: use `.venv/bin/python`).
