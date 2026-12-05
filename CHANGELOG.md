# Update log

Newest first. The version number is also in `core/__init__.py` and shows in the window title.

**How the number goes up**
- **+0.05**: a tiny fix, usually a couple of lines (1.0 → 1.05)
- **+0.1**: a noticeable change or new feature in one part of the app (1.05 → 1.15)
- **+1**: a big change to major parts of the app (1.15 → 2.15)

---

## V1.3 — 5 December 2026

- **Fixed: songs you downloaded before showed "100%, 0 downloaded" with no explanation.** The app keeps a download history (including your old downloaders' history) and skips songs already in it. A newer yt-dlp changed the wording of its "skipped" message, so the app missed it. Skipped songs now show their title and "Skipped: downloaded before", and the link says "… downloaded before".
- **New: Download again.** Right-click a link's row and choose **Download again** to get it even if it's in the history. Existing files are never replaced: if the song is still in your Downloads folder, it's left as it is and marked "file already exists".

## V1.2 — 5 December 2026

- **SoundCloud artwork now works for DRM-protected tracks and albums.** Before, the whole track was skipped because its audio is protected. Now the tool reads the track's public details and saves just the artwork. The audio is never touched.

## V1.15 — 5 December 2026

- **SoundCloud artwork:** a cover shared by the tracks of a set is now named after the set (for example `Soulhack.jpg`) instead of after its first track.
- **Desktop shortcut icon fixed for real.** The icon file now lives in the project's `assets` folder. Before, it was written to AppData, which Windows could not see (the error was "Windows can't find the file %APPDATA%\Audio Multitool\Audio Multitool.ico").

## V1.1 — 5 December 2026

- **New: SoundCloud artwork** (Download tab). Paste a SoundCloud track, set or profile link and click **Get artwork**. You get only the cover art, at the full size the artist uploaded, with no audio. Images are saved in a new **Artwork** folder; a set gets its own subfolder.
  - When tracks in a set share the same cover, it is saved once.
  - If a track has no artwork, SoundCloud gives the artist's profile picture instead, and the status says so.
  - Other sites' links are ignored here; use the normal Download box for those.

## V1.0 — 5 December 2026

First release: one app that replaces the four separate audio tools (YouTube Downloader, SoundCloud Downloader, Audio Converter and Audio Tagger).

- **Download:** audio or video from YouTube, SoundCloud, Bandcamp, Mixcloud, TikTok and 1,000+ other sites. Handles playlists. Audio default: M4A if available, else MP3.
- **Library & Tags:** edit tags and cover art for MP3, M4A, AAC, FLAC, Ogg, Opus, WAV, AIFF and WMA. Sort, reorder and number tracks.
- **Export for Apple Music:** AAC 256 kbps `.m4a`, with an optional Explicit flag.
- **Export for Spotify:** MP3 320 kbps, ID3v2.3, one square cover.
- **Convert:** any format to any format with ffmpeg, using presets or custom settings.
- **Settings:** output folder, program locations, and a list of every file the app has made.
- Original files are never changed. Everything goes into the app's own output folder.
- Sidebar layout with one colour palette, a slim Activity bar, and a desktop shortcut with the app icon.
- 144 automatic tests.
