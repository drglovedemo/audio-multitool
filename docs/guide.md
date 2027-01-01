# User guide

How every part of Audio Multitool works. To install it, see the [front page](../README.md#install).

[Tools](#tools) · [Keyboard shortcuts](#keyboard-shortcuts) · [Output folder](#output-folder) · [Settings](#settings) · [Look and language](#look-and-language) ·
[First start and updates](#first-start-and-updates) · [Browser sign-in for downloads](#browser-sign-in-for-downloads) ·
[Right-click menu](#the-right-click-menu-windows) · [Open songs with the app](#open-audio-files-with-audio-multitool-instead-of-vlc) · [Problems](#if-something-goes-wrong)

**Your original files stay as they are** unless you choose otherwise: only the **Save to original** buttons (Library & Tags, BPM & Key) and Convert's **Convert next to originals** work in your own folders. They ask first (Library & Tags until you tick "Don't ask again") and keep the old version (Recycle Bin or Trash, else `Originals backup`). Everything else goes into the output folder. Saving tags again can update a copy the app created, provided no other program has changed it since; otherwise, a new copy is saved.

**New here?** **Show me around** (at the end of setup, or in Settings → General) is a two-minute tour of every tool. **How DJ sets work** (on the
BPM & Key and DJ sets pages, or in Settings → General) shows everything around DJ sets with a few made-up songs; your own songs and set are not touched.
In a tour, Enter or → goes on, ← goes back and Esc closes it; then everything is where you left it.

## Tools

### Download

Downloads audio (or video) from YouTube, SoundCloud, Bandcamp, Mixcloud, TikTok and 1,000+ other sites via yt-dlp. Handles playlists; YouTube playlists and albums download several songs at a time (Settings → Files → Downloads at the same time). **Formats:** songs as M4A or MP3 (Automatic, whichever needs no conversion), MP3 from 128 to 320 kbps, M4A, WAV, FLAC, Opus or the original; videos as MP4 or MKV, from 360p to 4K. WAV and FLAC are larger, but never better than what the site has. Songs you downloaded before are skipped; **Download skipped again** gets them anyway, and **Retry failed** tries the failed ones again, both exactly as first asked for. You can add links while others download, cancel one link by right-click, and **Continue** what was cancelled or left when the app closed. **Tidy names and covers** turns "Artist - Song (Official Video)" into a clean artist and title. These never skip: if the old file is still there, the new one is saved next to it as "name (1)".

**Download as album:** In Download's ▾ menu. Puts a set, a playlist or several single links into one folder in `Albums`, numbered (`01 - Artist - Title`) and tagged as one album (album, track number, album artist), with an optional cover embedded in every song. You pick the tracks, their order and the album name first.

**SoundCloud artwork:** Under More options → Get SoundCloud artwork…. Saves only the full-size cover art from SoundCloud tracks, sets or profiles into `Artwork`.

### Library & Tags

Edits tags for MP3, M4A, AAC, FLAC, Ogg, Opus, WAV, AIFF and WMA: title, artist, album, track, year, genre, BPM, key, explicit flag (M4A), cover art. Can sort, reorder and number tracks, with Undo (Ctrl+Z). **Save selected** writes a tagged copy into `Tagged`; **Save to original** writes into the song itself (it asks first). Settings → Files can make the main button **Save all changes to originals**. **Names** has *Tidy names…* (cleans titles and artists, showing every change first) and *Rename files…* (only files the app made). **Find** (Ctrl+F) and the chooser beside it show only some songs, for example those without a cover.

**Export for Apple Music:** Saves your changes, then asks for a name, an optional cover for every song and "Mark as Explicit". Makes AAC 256 kbps `.m4a` files (copied without re-encoding if already AAC) in a new folder in `Apple Export`, one folder per export, even for a single song.

**Export for Spotify:** Same window. MP3 320 kbps (copied if already MP3), ID3v2.3 tags, one square cover, in a new folder in `Spotify Export`. Spotify does not show an Explicit badge for local files.

### Convert

Converts between formats with ffmpeg: presets (also **Car or phone**, MP3 320) or custom encoder, sample rate, channels and bit depth. Tags and covers come along. **Keep album folders** gives each album its own folder; **Convert next to originals** puts the new file beside the song.

### BPM & Key

Finds each song's tempo (BPM), key (e.g. A minor) and Camelot code (e.g. 8A, for DJ mixing), fully offline. Shows when a result is unsure ("could also be 85 BPM"). Is one wrong? Right-click the song → **Right BPM** or **Right key**; the app remembers it. It has a BPM range setting like DJ software, and can copy the list or save it as a CSV file in `Reports`. **Save to tags** writes the BPM and key into the songs' tags (tagged copies, or your originals after a question; it shows first what would be replaced). **Save playlist…** saves the songs shown, in that order, as a playlist file in `Playlists`.

**How DJ sets work**, at the top right of the page, shows all of the following step by step with example songs.

### DJ sets

A DJ set is a list of songs in a good order for mixing, and the app can play it like a DJ: each song goes over into the next, on the beat.

**In four steps:** (1) open the page with the arrow beside BPM & Key in the side menu; (2) press **Add songs** and choose files or a folder; (3) press **Play the set**; (4) keep it with **Save set…**.

**Make a DJ set…** on BPM & Key does the same with the songs selected there (or all with a result), and **Add songs** can take them from there too. The app listens to every new song once, which takes a few seconds: its speed and key, where its parts begin and where somebody sings. Between every two songs the page says how the change will be:

| Word | What it means |
|---|---|
| **Good** | The keys fit (same key, one step, or 8A with 8B) and the tempo changes by at most 6% |
| **Possible** | Two key steps up, or keys that fit with a tempo change of up to 10% |
| **Hard** | Anything else |

These limits are the app's own choice, not an official rule: trust your ears. Half and double tempo count as the same speed (87 and 174).

- **Move** songs by dragging them, or with Alt+Up / Alt+Down. **Undo** takes back every step.
- **Pin** songs that must keep their place; **Order again** works around them.
- **Click a song** to see what can be done with it, in the panel at the right.
- **Find a better song…** shows songs that fit better in the place of the selected one.
- **Unsure BPM:** the song shows both speeds. Click the right one, then Order again. It counts only in this set.
- **Not placed:** songs without a BPM or key stand at the end of the list. Drag one into the set to use it anyway.
- **Play the set** plays it as one mix, in the player that opens at the bottom right. Double-click a song to begin there. **Play in the Player**, in the menu behind the set's name, plays the songs one after the other instead.
- **Listen** (or the sign between two songs) plays just that change, exactly as it will be in the set.

**The set's player** goes from song to song on the beat. The next song comes in at the speed of the one that ends (its pitch stays) and then glides to its own speed.

**Each transition** can be done in its own way. Click **Auto** at the end of the line between two songs, or the key at the bottom of the player:

| Preset | What happens |
|---|---|
| **Auto** | The app tries every good place and preset, takes the best, and says why |
| **Bass swap** | The next song comes in without its bass; halfway the basses change over |
| **Filter out** | The song gets thinner from the bass up, until it is gone |
| **Open up** | The next song starts muffled and opens up |
| **Layers** | Highs, middle and bass move over one by one |
| **Drop** | The bass goes, a beat of silence, then the next song with everything |
| **Echo out** | The last beat echoes away under the next song. Works between any two speeds |
| **Fade** / **Cut** | One gets softer while the other gets louder / straight over, on the beat |

- **Length:** drag it to 4, 8, 16, 32 or 64 beats, or double-click to let the app choose. It ends where the songs have no more room.
- **DJ cut / Whole songs**, above the list, counts for the whole set. **DJ cut:** each song is left where the next one fits best, often before its end, as a DJ would. **Whole songs:** every song is played to its end.
- **The dot** marks the preset the app suggests, the one Auto takes; the words below say why. It knows beats, phrases, parts, voices, keys and loudness, not taste. It can be wrong about where somebody sings, most of all in music other than rap: trust your ears.
- **A grey preset** does not work for these two songs, and says why: it needs a clear beat, their speeds are too far apart, or the next song has no bass to drop into.
- The key at the top of the card makes it bigger, in the list between the two songs, or small again. **Listen** plays just this transition (and pauses the set).

While the set plays:

- **Mix now** goes into the next song at the next bar; the **Next** key goes at once.
- **Low, Mid, High:** drag up or down (Shift: finer). All the way down takes that part of the sound away. **Filter:** down leaves only the low sounds, up only the high ones. Double-click: back to the middle.
- Click the shape of the song to go to that place. The lighter part at its end is where the next song comes in.
- Starting the Player pauses the set, and the other way round.

**More on this page:**

- **Order:** choose one of nine ways, then press **Order again**:

  | By speed | By how songs mix | By energy |
  |---|---|---|
  | **Slow to fast** | **Smoothest mixes** | **Energy rises** |
  | **Fast to slow** | **Around the keys:** step by step | **Peak near the end** |
  | | **Mix up the artists:** the same one never twice in a row, where that can be | **Waves:** up and down, about every six songs |
  | | | **Strong start and finish:** calmer in the middle |

- **Energy:** the line over the songs shows the energy of the whole set; click it to go to a song. Energy (1 to 10) is the app's own estimate from how loud, busy and bright a song is.
- **Save set… → Songs in a folder** makes a new folder in `DJ Sets` with numbered copies (BPM and key in their tags), a playlist and a track list to print. For a USB stick, copy the whole folder. In your DJ program, open the playlist, or sort the folder by name. Players for the stage open MP3, AAC, WAV, AIFF, FLAC and ALAC; other songs can be turned into MP3s while saving.
- **Save set… → One mix** makes the whole set one audio file, just as **Play the set** sounds (without the EQ and filter knobs): M4A, MP3, WAV, FLAC and more, in the best quality or smaller. Each song is a **chapter** in it, so players that know chapters can jump from song to song (WAV and WavPack cannot hold chapters). Beside it lies a **track list** with the time at which each song begins, ready to paste under an upload. The app looks the finished file over before it saves it. You can go on working meanwhile; Activity shows how far it is.
- **Saved sets** opens one again. The set's name stands over the page; the arrow behind it has **Rename…** and the rest.
- **New set** starts an empty one, **Clear list** takes every song out of this one. Undo brings back what was there.

The set is still there after a restart. To add songs later, press **Add songs**, or right-click them on BPM & Key and choose **Add to the DJ set**.

### Player

Plays songs, and the sound of videos, from a list: play/pause, previous/next, a seek bar, volume, shuffle and repeat, with the cover and tags of the song playing. **Edit tags** opens the song in Library & Tags. It only plays files; it never changes them. The **Play** and **Add to queue** buttons and right-click entries in Download, Library & Tags, Convert and BPM & Key send songs here without switching pages.

A live **equalizer** (plus or minus 12 dB per band) works while a song plays: sliders, ready-made presets (Flat, Bass boost, Bass cut, Vocal, Treble boost, Loudness), an on/off switch and Reset. Press **Adjust bands** to see the sliders. The key at the end of that row chooses where the sound plays. It starts with ten bands (31 Hz to 16 kHz); **Add band** and **Remove** (the band you last clicked) let you have 3 to 20, and you can type any frequency from 20 Hz to 20 kHz in the box under a slider (62, 1.5k, 1500 or 1.5 kHz all work). **Standard bands** goes back to the ten. The **Limiter** keeps loud parts from distorting; you can switch it off (the app asks first). It changes only what you hear, never the files.

When the app starts, your last list is back with the song paused where you left it (a switch in Settings → Player turns this off).

**Right-click** a song to play it next, move it, edit its tags, show its file or see its **File info** (file type, codec, bit rate, sample rate, bit depth, size…); **Undo** puts back what Remove or Clear took away. The **⋯** button has Find, *Save the list as a playlist* (`.m3u8`) and the **sleep timer**; Add files also opens `.m3u8` and `.m3u` playlists. On Windows the keyboard's media keys work the Player from any program.

**Big view** (Ctrl+B) shows the cover as large as the window allows, with the title, artist and album in large text; the song list and the equalizer are hidden until you press **List view**. The visualizer moves on both sides of it.

The **visualizer** beside the cover can be bars, a wave or dots, in the skin's color, the colors of the cover, or one or two of your own; its movement can be changed too, it can stay as low next to the cover as further out, and it can be off (Settings → Player, with a preview). The Player remembers which view you used.

**Mini player** (Ctrl+Shift+M, or the tray icon's menu) opens a small window that stays on top of other windows, also while the main window is minimised or in the tray: cover, title and artist, previous / play-pause / next, a seek bar and the volume, and a button back to the full window. Drag it by any empty spot to move it; × closes it. It opens where you left it.

If you unplug your headphones or change the sound output, the music moves to the computer's new output; if there is none left, it pauses and **Play** carries on from the same place.

### Songs from one tool to another, and folders

Files can be passed between tools with the **Send to** buttons. They send what the list shows: the selected rows, or every row if none is selected (most buttons say which). If the other tool is busy, nothing is sent and the app says so.

In Library & Tags, Convert, BPM & Key and Player, **Add folder…** creates a collapsed folder row. Click its arrow to show the songs, or select the folder row to work with all its songs. In the Player, expand the added folder and then its subfolders to browse your music. Selecting a subfolder selects the songs inside it, including songs in deeper folders. The arrow beside **Player** in the sidebar (**Recently opened folders**) reopens one of the last five folders added to the Player.

## Keyboard shortcuts

On a Mac, use **Cmd** where this says Ctrl. Hover over a button to see its shortcut, or press **F1** for the whole list
(also in Settings → General → Keyboard shortcuts).

| Keys | What it does |
|---|---|
| Ctrl+1 … Ctrl+5 | Player, Download, Library & Tags, Convert, BPM & Key |
| Ctrl+6 | Settings |
| Ctrl+O | Add files… (Library & Tags, Convert, BPM & Key, Player) |
| Space | Play / pause (Player) |
| Left / Right | Back / forward 5 seconds (Player) |
| Enter | Play the selected song (Player), or the DJ set from there; opens or closes a selected folder |
| Ctrl+B | Big view / List view (Player) |
| Ctrl+L | Go to the song that plays, in the list (Player) |
| Ctrl+M (Mac: ⌃M) | Mute / sound on (Player) |
| Ctrl+F | Find in the list; Esc closes it (Library & Tags, Player). In Settings: find a setting |
| Alt+Up / Alt+Down | Move the selected songs up / down (Player, DJ set) |
| Ctrl+Shift+M | Show only the songs that mix with the selected one (BPM & Key) |
| Ctrl+P / Ctrl+E / Ctrl+R / Ctrl+T | Pin / Find a better song… / Order again / Listen (DJ sets) |
| Ctrl+D | How the song goes into the next one: choose the transition (DJ sets) |
| Ctrl+K / Ctrl+Enter | Play or pause the set / Mix now (DJ sets) |
| Ctrl+Z / Ctrl+Y | Undo / redo an edit (Library & Tags). In the Player Ctrl+Z puts back what Remove or Clear took off the list, in a DJ set it takes back the last step |
| Ctrl+Up / Ctrl+Down | Previous / next song while editing (Library & Tags) |
| Ctrl+J (Mac: ⌘J) | Show or hide Activity |
| Ctrl+Shift+B (Mac: ⇧⌘B) | Side menu: only icons, or icons and names |
| Ctrl+I (Mac: ⌘I) | File info: the selected song's codec, bit rate, sample rate… (Player) |
| Ctrl+Shift+M | Mini player: open / close (Player). In the mini player: Space, Left / Right, Ctrl+Left / Ctrl+Right (previous / next song), Up / Down (volume), Esc (close) |
| Tab | Move to the next button or list (nothing on the screen marks the one you are on) |
| Esc | Close Activity, when you are inside it; close a guided tour |
| Enter or Right / Left | Next / back in a guided tour |
| F11 (Windows) | Enter or leave fullscreen |
| F1 | The list of all keyboard shortcuts |
| Delete | Take the selected songs or files off the list (Library & Tags, Convert, BPM & Key, Player); nothing is deleted |
| Ctrl+I | Details of the selected row: the full message, ready to copy (Download, Convert, BPM & Key, Activity) |
| Ctrl+S | Save all changes (Library & Tags); Save set… (DJ set) |

Space and Left / Right work for the control you have moved onto with Tab. For example, Space presses a button, and Left / Right move a slider (volume, equalizer, seek bar) or open and close a folder in the list. In the seek bar, Left / Right move 5 seconds, Page Up / Page Down 30 seconds, and Home goes to the start.

## Output folder

By default this is `Music\Audio Multitool` (Windows) or `Music/Audio Multitool` (Mac) in your user folder. You can change it in Settings → Files, where you also find a list of every file the app has made. Inside it:

`Downloads` · `Videos` · `Albums` · `Artwork` · `Tagged` · `Converted` · `Apple Export` · `Spotify Export` · `Playlists` · `DJ Sets` · `Reports`

## Settings

Settings opens with six sections: **General** (language, updates, keyboard shortcuts, setup, guided tours), **Look** (light or dark, button layout, animations,
skins), **Player**, **Files** (output folder, your originals, downloading), **Windows** or **Mac** (opening songs, starting and closing) and
**Advanced** (ffmpeg and the other programs, files at once, tests). Under each name you see how things stand. Click one to open it; **All
settings** or Esc goes back. Or type in **Find a setting** (Ctrl+F, ⌘F on a Mac): the settings that have your words appear, ready to be changed.

**Button layout** (in Look) decides where the buttons stand: around the list, all in a bar over it, in a column beside it, or only the main ones. Click a
picture to use it on every page, or open the row and choose for each page.

The mouse wheel only scrolls: it never changes a drop-down by accident.

## Look and language

**Look:** eight skins, each light or dark. **Settings → Look → Skin** shows a small picture of each (Hi-fi silver, Monochrome,
Tag desk, Playlist 98, Jukebox, Pocket synth, Two-ink print, Tracker 87); **Appearance**, at the top of the same section, has System (follows Windows or macOS), Light and
Dark. Both change at once, no restart. The setup window also asks for a skin the first time the app starts.

**Language:** English or Español (México). The first time the app starts, a small window asks which one you want
(your computer's language is picked to begin with). Change it later in **Settings → General → Language**; the new language
shows after a restart (**Restart now** does it). Every page is translated: the setup window, Settings,
updates, the sidebar, the five tools and the messages. (The technical log stays in English.)

## First start and updates

**First start on a new computer:** a small window asks for the language (English or Español (México)). Then the setup window
goes through the look, where the buttons stand and a few switches; everything can be changed later in Settings. The app needs three free
programs, **ffmpeg** (with ffprobe), **yt-dlp** and **Deno**: the window lists them last. If any is missing, press **Install all** (or
**Install** on one row) and wait until each row says **✓ Installed**, then **Continue**. Each program is downloaded from
its publisher, checked, and kept in the app's own folder (`%APPDATA%\Audio Multitool\programs` on Windows,
`~/Library/Application Support/Audio Multitool/programs` on a Mac); no admin password is needed and nothing else on the
computer changes. Downloads are about 190 MB on Windows and 135 MB on a Mac. Programs that are already installed (for
example with winget or Homebrew) are used as they are. Later starts open the window only when a program is missing.
Later: Settings → Advanced → **Install**, or Settings → General → **Run setup again** (it starts with the language again; there another
language needs a restart, which setup offers).
**Show me around**, beside Continue, closes setup and begins the tour.

**Updating by itself (version 8.34 and later):** the app looks for a new version every day, a few seconds after it starts, downloads and tests it
in the background and then shows a strip at the bottom: **Restart now** or **Later**. It never restarts by itself. Settings → General:
**Look for updates automatically** says how often (every start, every day, every 7 days, every month, never), **When the app finds an update** whether it downloads it
or just tells you.

**Updating by hand:** Settings → General → **Updates** → **Check for updates**. When a newer version is
published, the group shows what is new; nothing is downloaded until you press **Update**. The app downloads it, checks it and test-starts it in the
background (Activity shows the progress; **Cancel** leaves nothing behind), then asks **Restart to finish the
update?** → **Restart now**: the app closes and opens again as the new version within a few seconds. If anything goes
wrong, the old version is put back and the next start says why. If you choose **Later**, press **Restart now** in Settings →
General → **Updates** whenever you like, also after closing and opening the app; nothing is downloaded twice. Settings, installed programs, music and the output
folder are not touched. With **Just tell me** a found update only
shows as **New version** in the bottom bar. Updating needs a folder it may change (the ones above are fine; Program Files or
`/Applications` on a Mac account without admin rights are not): there it offers **Open the releases page** instead.
**Version 7.35 and older have no Update button:** update them once by hand: quit the app (tray icon → Quit), delete the
old folder (Windows) or app (Mac), and install the new download as above. Your settings stay.

## Browser sign-in for downloads

Leave **Settings → Files → Use sign-in from browser** set to **None** for links that do not need an account.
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

## The right-click menu (Windows)

**Settings → Windows → Right-click menu** puts the app into Explorer's right-click menu, on songs and on folders (up to 100 at once). Open the row and switch on
what you want, or press **All on**: **Add to queue** (nothing that plays is interrupted), **Play**, **Library & Tags**, **Convert** and **BPM & Key**. The last two
also show on videos: they use the sound. More than two stand together under “Audio Multitool”; **Group them in one submenu** changes that. On Windows 11
they are under **Show more options** (or Shift + right-click).

## Open audio files with Audio Multitool (instead of VLC)

You can make Audio Multitool the app that opens your audio files. Double-clicking a song, or choosing several and opening them together, plays them in the Player: the first starts at once and the others queue after it, in name order. If the app is already open, the songs go to that window (it never opens a second one). Only audio files are offered: .mp3, .m4a, .m4b, .aac, .flac, .ogg, .oga, .opus, .wav, .aif, .aiff, .wma, .wv, .ape, .tta, .ac3, .eac3, .dts, .mka, .caf, .amr, .au, .w64, .mpc and .alac. Videos are not, so they keep opening in VLC.

On Windows, if some songs from a selection arrive late, they join the queue in name order and the current song keeps playing. Once the selection starts playing, double-click another song to play it.

**Settings → Windows (or Mac) → Open audio files with Audio Multitool → Set up**, or the switch in setup.

- **Windows** lets only you choose the app for a type that has one. Its Default apps page opens, with a small window beside it that shows which types are
  done. If there is a **Set default** button at the top of Windows' page, one press does them all; otherwise click a type and choose Audio Multitool. Types
  that no app opens yet are done at once.
- **Mac:** the app asks macOS to open every audio type with it. macOS may ask you to confirm for types another app has now; the first "no" ends it.
- Settings always says which types open with the app now. To undo: **Remove** (Windows), or choose another app there.

If you move or rename the project folder or recreate `.venv`, press **Set up** again (as with the shortcut).

## If something goes wrong

**Activity → Log** (Ctrl+J, on a Mac ⌘J) shows what the app did, with times; **Copy** copies it and **Open file** opens the log
file, which also has the earlier runs. The file is `activity.log` in `%APPDATA%\Audio Multitool` (Windows) or
`~/Library/Application Support/Audio Multitool` (Mac). If the app cannot start at all, it says why and writes
`start-error.log` in the same folder. These files hold the names and folders of your songs and the links of your downloads, stay on your computer and are never
sent anywhere.

**To report a problem,** see [how to report something](../CONTRIBUTING.md#report-a-problem). Before you show somebody the log, cut out your name and your links: it says
there how.
