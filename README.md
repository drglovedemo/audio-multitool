# Audio Multitool

**A free music toolbox for Windows and Mac: download songs, edit their tags and covers, convert them, find their BPM and key, and
play them with an equalizer.** One app instead of five, open source, without ads or accounts.

[![Latest version](https://img.shields.io/github/v/release/drglovedemo/audio-multitool?label=latest%20version&color=444)](https://github.com/drglovedemo/audio-multitool/releases/latest)
[![Licence: GPL-3.0 or later](https://img.shields.io/badge/licence-GPL--3.0--or--later-444)](LICENSE)
[![Systems: Windows 10 and 11, macOS 14.4 or newer on Apple silicon](https://img.shields.io/badge/systems-Windows%2010%2F11%20%C2%B7%20macOS%2014.4%2B%20%28Apple%20silicon%29-444)](docs/platforms.md)

**[Download for Windows or Mac](https://github.com/drglovedemo/audio-multitool/releases/latest)** · [How to install](#install) ·
[What's new](CHANGELOG.md) · [User guide](docs/guide.md) · [Website](https://geruiz.com/audio-multitool/) · [Report a problem](https://github.com/drglovedemo/audio-multitool/issues)

![The Player: the cover, title and artist of the song playing, the equalizer, and a list of albums with their covers](docs/screenshots/player.png)

## What it does

| Page | What you can do there |
|---|---|
| **Download** | Music (or video) from YouTube, SoundCloud, Bandcamp, Mixcloud, TikTok and 1,000+ other sites, whole playlists too, with yt-dlp: as MP3, M4A, WAV, FLAC or Opus, videos up to 4K. A set or playlist can become one numbered and tagged album. |
| **Library & Tags** | Edit title, artist, album, cover, genre, year, BPM and key of MP3, M4A, FLAC, Ogg, Opus, WAV, AIFF and WMA files, one song or hundreds at once. Ready-made exports for Apple Music and Spotify local files. |
| **Convert** | MP3, AAC, ALAC, FLAC, Opus, WAV and more, with presets or your own settings. Tags and covers come along. |
| **BPM & Key** | Finds tempo, musical key and Camelot code for DJ mixing, on your own computer. Shows which songs mix well and saves the results into the tags. |
| **DJ sets** | Puts songs in a good order for mixing and shows how well each change fits. Move, pin and swap songs, then play it as a live set: mixes on the beat with eight transitions to choose from, EQ and filter. Save it as a numbered folder for your DJ program, or as one file with the whole mix. |
| **Player** | Plays your files with a live equalizer (3 to 20 bands), big view, mini player, sleep timer and playlists. |

- **Your original files stay as they are** unless you press one of the buttons that say otherwise. Those ask first and keep the old version.
- **Offline:** apart from downloads and updates everything happens on your computer. Nothing about your music is sent anywhere.
- **Your look:** [eight skins](docs/skins.md), each light or dark. The app speaks English and Spanish (Mexico).

## What it looks like

These pictures show the **Monochrome** skin, the one a new copy begins with. **[See all eight skins on every page](docs/skins.md)**

| | |
|---|---|
| ![Download: a playlist being downloaded, some songs done, one running](docs/screenshots/download.png) **Download** | ![Library & Tags: a list of songs, and the title, artist, album and cover of the selected one](docs/screenshots/library.png) **Library & Tags** |
| ![Convert: songs being converted to MP3, some done, two running](docs/screenshots/convert.png) **Convert** | ![BPM & Key: songs with their tempo, key and Camelot code](docs/screenshots/bpm-key.png) **BPM & Key** |
| ![DJ sets: the transition between two songs as a picture, with presets, a length and the set's player beside it](docs/screenshots/dj-set.png) **DJ sets** | ![The equalizer: ten sliders under the song playing](docs/screenshots/equalizer.png) **Equalizer** in the Player, dark |

## Install

Get the zip for your computer from the **[latest release](https://github.com/drglovedemo/audio-multitool/releases/latest)**
(under **Assets**). No GitHub account and no Python needed.

**Windows 10 (version 1809 or newer) or 11, 64-bit**
1. Right-click the zip → **Properties** → tick **Unblock** → OK. (This stops the "Windows protected your PC" warning.)
2. Right-click it → **Extract All…** → **Extract**.
3. Double-click **Audio Multitool.exe** in the new `Audio Multitool` folder. If Windows still warns: **More info → Run anyway**. The app then offers to
   move itself to your Programs folder.

**Mac with Apple silicon (M1 or newer) and macOS 14.4 or newer**
1. Double-click the zip and drag **Audio Multitool.app** to **Applications**.
2. Open it. The app is not signed by Apple (that needs a paid account), so macOS refuses the first time: click **Done**, open
   **System Settings → Privacy & Security**, scroll down and click **Open Anyway**. (macOS 14: right-click the app → **Open**.)

There is no download for Intel Macs or Linux. What was tried on which system: [Supported systems](docs/platforms.md).

**The first start** asks for your language and your look, and installs the three free programs it needs (ffmpeg, yt-dlp and Deno)
with one click. **Updates** come from inside the app: Settings → General → Updates.

## More

| | |
|---|---|
| [User guide](docs/guide.md) | Every tool in detail, keyboard shortcuts, output folders, sign-in for downloads, opening songs with the app, problems |
| [Changelog](CHANGELOG.md) | What each version changed |
| [Report a problem, suggest something, help](CONTRIBUTING.md) | What to write, what to cut out of the log first, how to send in a change |
| [Security](SECURITY.md) | What the app protects and what not, and how to report a hole in private |
| [Run it from source](docs/from-source.md) | Python setup on Windows and Mac, command-line tools, tests |
| [Architecture](ARCHITECTURE.md) | How the code is built, for contributors |
| [Video Multitool](https://github.com/drglovedemo/video-multitool) | The sister app for video files: shrink, convert, trim, subtitles |

## Licence

Free software under the **GNU General Public License, version 3 or later** ([LICENSE](LICENSE)). The parts it is built on and their
licences are in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). Download only what you are allowed to.
The album covers in the pictures belong to their artists and labels.
