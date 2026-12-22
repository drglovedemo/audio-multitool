# Owner checks: everything only you can try by hand

Written 15 December 2026 for v.8.5.0 ("Hi-fi silver"). The automatic tests and Claude's hidden screenshots cannot
cover these: real mouse, real screens, real internet, real sound devices, a real Mac. Every item says what to do, what
"good" looks like, and what to tell Claude if it is wrong.

How to use it: do the **10-minute round** first (Windows part on the PC, Mac part on the MacBook). Tick the boxes
here, then paste the unticked ones with a few words into a chat. The long lists below are for when you have time.

Use the **packaged app** (the download from the Releases page) for every check unless an item says otherwise: that
is what other people get. Where an item came from an older note, the version is in brackets, for example *(V5.1)*.

---

## New in v.8.10.0 (22 December 2026): what tests cannot judge

Use copies of songs for the first try of anything that writes tags.

- [ ] **A. No gap between songs.** Play two songs of an album that run into each other (a live album, a mix).
  *Good:* no silence and no click at the change. *Tell Claude:* "gapless: <formats> <what you heard>".
- [ ] **B. Slow hip-hop and reggaeton.** BPM & Key with ten songs whose tempo you know, some between 75 and 100 BPM.
  *Good:* right, or marked as unsure with the right number beside it. *Tell Claude:* the songs that are wrong and their real BPM.
- [ ] **C. BPM and key in your DJ program.** BPM & Key → **Save to tags** on a copy, open it in the program you use.
  *Good:* the program shows both. *Tell Claude:* "tags: <program> shows <what>", and whether it wants Am or 8A.
- [ ] **D. Media keys.** Play music, go to another program, press play/pause and next on the keyboard.
  *Good:* they work the Player, also with another player open (then close that one). A switch is in Settings → App.
- [ ] **E. A real playlist download.** Ten songs; press Cancel halfway, then **Continue**; add another link meanwhile.
  *Good:* only the missing songs are fetched, names and covers are clean. Untick **Tidy names and covers** if you prefer the old names.
- [ ] **F. Save to original.** One copy of a song with a cover, Serato or Traktor data if you have it.
  *Good:* the new tags are there, cues are still there, the old version is in the Recycle Bin.
- [ ] **G. The app opens with your last list.** Quit from the tray in the middle of a song and start again.
  *Good:* same song, same place, paused. A switch in Settings → App turns it off.
- [ ] **H. Convert.** An album folder with **Keep album folders** and **Car or phone (MP3 320)**; listen in the car or on the phone.
  *Good:* folders, names, covers and tags are right.
- [ ] **I. On the Mac:** items A, C, E, G and the start of the app. Nothing of this version was tried by hand on a Mac.

---

## The 10-minute round

### On the Windows PC (about 5 minutes)

- [ ] **1. Start the newest download and look around.** Download `Audio-Multitool-<version>-windows.zip` from
  https://github.com/drglovedemo/audio-multitool/releases (top release → Assets). Right-click the zip →
  Properties → tick **Unblock** → OK. Right-click → Extract All… → `%LOCALAPPDATA%\Programs`. Double-click
  **Audio Multitool.exe**. Click through all pages in the sidebar.
  *Good:* it opens in a second or two, light silver look, green status display at the bottom, no cut-off text,
  no error box, the icon in the taskbar is the dark square with green bars.
  *Tell Claude:* "Windows start: <what you saw>", with a screenshot if something looks wrong.
- [ ] **2. Hover and keyboard look.** Move the mouse slowly over buttons, text boxes, drop-downs, switches,
  sidebar entries, list rows and the Player's keys. Then press **Tab** several times on a page.
  *Good:* things light up softly under the mouse (a short fade, no flicker); Tab shows a clear grey/black outline
  on the current control, and no outline is left on a button after you click it with the mouse.
  *Tell Claude:* "hover/focus: <which control> looks <wrong>".
- [ ] **3. Window buttons and title bar.** Click Minimize, Maximize, Restore. Drag the top strip to move the window.
  Double-click the top strip. Press **F11** twice. Right-click the top strip. Hover the red close button.
  *Good:* the buttons match the app's colours, the window moves smoothly, F11 fills the screen and comes back to the
  same size, the close button turns red with a white cross. No bright outline around the window.
  *Tell Claude:* "title bar: <button or action> did <wrong thing>".
- [ ] **4. Close to tray and tray menu.** Click the window's X (the app should hide, not quit). Find the icon near
  the clock (click the little ^ if hidden). Left-click it, then right-click it.
  *Good:* left-click shows the window; right-click lists Show, Mini player, Quit; Quit asks first only if a job is
  running; Mini player opens a small dark floating player.
  *Tell Claude:* "tray: <what was missing or wrong>".
- [ ] **5. Play real music.** Player page → **Add files…** → pick one MP3, one M4A and one FLAC from your own
  music (they are only read, never changed). Play, pause, seek by clicking the bar, change volume, Next/Previous,
  turn **Equalizer** on and pick a preset such as Bass boost, then switch it off.
  *Good:* sound starts at once, seeking is clean, EQ change is heard at once without clicks or dropouts.
  *Tell Claude:* "player: <format> <what you heard> on <headphones/speakers>".
- [ ] **6. Real download with real links.** Download page → paste a real YouTube video link (and later a
  SoundCloud one) → Download. Watch the row and the bottom bar. Then Open folder ▾.
  *Good:* the row reaches Done, the file is in the output folder, and the bottom line says what happened
  ("1 downloaded"). If YouTube says "403", press More ▾ → Update yt-dlp and retry.
  *Tell Claude:* "download: <link site> failed with <text>"; open the row's **Details…** and paste what it shows.
- [ ] **7. Drag and drop from Explorer.** Drag two or three music files from a File Explorer window onto the window
  while on Library & Tags (then again on Convert and the Player).
  *Good:* the rows fade into the list; the Player starts or queues them.
  *Tell Claude:* "drag and drop from Explorer on <page>: <what happened>".

### On the Mac (about 5 minutes)

- [ ] **8. First start of the downloaded app (Gatekeeper).** Download `Audio-Multitool-<version>-mac.zip` from the
  same Releases page. Double-click the zip (if another zip comes out, open that too). Drag **Audio Multitool.app**
  to Applications. Double-click it. macOS will refuse the first time (the app is not signed by Apple): open
  **System Settings → Privacy & Security**, scroll down, click **Open Anyway**, enter your password. (macOS 14 or
  older: right-click the app → Open → Open.)
  *Good:* after that it opens normally every time, the Dock shows the dark green-bar icon with the usual margin
  around it (not filling the whole square), the menu bar says "Audio Multitool". The setup window may appear on a
  new Mac: let it install the programs.
  *Tell Claude:* "Mac first start: <exact message or step where it stopped>".
- [ ] **9. Mac look and window.** Click through every page. Move the mouse over buttons, drop-downs and menus;
  open a drop-down and a right-click menu; press **⌘1…⌘5**, **⌘J**, **⌘I** on a row; drag the window by the top
  strip; click the three coloured window buttons at the top left.
  *Good:* same silver look as Windows, menus have rounded see-through corners with no square shadow, text is not
  cut off, the buttons, text boxes and drop-downs have the same height, the traffic-light buttons work.
  *Tell Claude:* "Mac look: <page/control> <problem>", with a screenshot (⇧⌘4).
- [ ] **10. Mac sound and menu-bar items.** In the Player add a song, play it, then switch the sound output (menu bar
  speaker icon → another output, or connect AirPods). Open the mini player from the Player page.
  *Good:* sound continues on the new output within a couple of seconds (Bluetooth can take about 2 s), the mini
  player floats on top, Esc closes it.
  *Tell Claude:* "Mac sound: <what happened when I switched to <device>>".

---

## Windows (more checks)

### Looks
- [ ] **Display scaling 100 / 125 / 150 / 200 %.** Right-click the desktop → Display settings → Scale. Pick each,
  sign out and in if Windows asks, start the app, open every page and Settings. Do it at least for 125 % and 200 %.
  *Good:* no cut-off words, no overlapping controls, crisp icons, the window buttons and drop-down arrows are the
  right size, nothing blurry. 960×600 window size (drag the window small) still fits without sideways scrolling.
  *Tell Claude:* "scaling <N> %: <page> <what is cut off or blurry>", with a screenshot. *(V5.0, V4.0; the title bar was only tried at 100 % and 150 %, V8.3.0)*
- [ ] **Light and dark Windows, light taskbar.** Settings → Personalization → Colors → switch Light/Dark mode;
  look at the app icon in the taskbar and tray. *Good:* the icon is readable on both.
  *Tell Claude:* "icon on light/dark taskbar is hard to see". *(V8.1.0)*
- [ ] **Animations feel.** Switch between pages, open a drop-down, add files to a list, play a song and look at the
  green level marks, press F11. Then turn **Settings → Animations → Use animations** off and repeat. Also try
  Windows' own switch (Settings → Accessibility → Visual effects → Animation effects off).
  *Good:* short and soft (a fifth of a second), nothing bounces or stutters; everything is instant with animations
  off. *Tell Claude:* "animation: <which> feels <too slow / jerky / too much>". *(V8.1.0, V8.2.0, V8.3.2, V8.5.0)*
- [ ] **Mouse on the sidebar player panel and mini player.** The small dark display above Settings, and the mini
  player: click Play, Next, drag the seek line, change volume with the mouse wheel and keys (Space, Ctrl+Right,
  Down, Esc in the mini player). *Good:* all react at once. *Tell Claude:* "mini player: <control> did nothing".
  *(V7.55: the mini player's real mouse clicks were never tried)*
- [ ] **Double-click works.** In the Player double-click a song and a folder row; click a folder row once.
  *Good:* one click toggles a folder once (not open-and-shut), double-click plays. *Tell Claude:* "double-click
  on <list> acts like <wrong>". *(V8.4.1: the fix was found with a trace on your PC; only you can confirm it.)*
- [ ] **Spanish.** Settings → App → Language → Español (México) → Restart now. *Good:* the app closes and opens
  again in Spanish, nothing cut off, tray menu says Mostrar Audio Multitool / Salir. Switch back the same way.
  *Tell Claude:* "Spanish: <where> is cut off or still English". *(V8.4.0: Restart now, the tray menu and mini
  player were never seen in Spanish)*

### System parts
- [ ] **"Open with" shows the right name and icon.** Right-click an .mp3 in Explorer → Open with → Choose another
  app. First press **Settings → Open audio files with Audio Multitool → Set up** in the app.
  *Good:* the list says **Audio Multitool** with its icon (not "Python" or a blank icon); picking it plays the song
  in the Player, and with the app already open it does not start a second window. **Remove** in Settings takes it
  off again. *Tell Claude:* "Open with shows '<name>' / no icon". *(V5.1; for the packaged app never checked)*
- [ ] **Start with Windows.** Settings → Start and close → turn **Start with Windows** on. Sign out and in (or
  restart). *Good:* the app is in the tray (not a window) a few seconds later; double-clicking a song then plays
  almost at once. Check Task Manager → Startup apps lists it. Turn it off again afterwards and confirm it is gone.
  *Tell Claude:* "start with Windows: <what happened>". *(V7.15: never tried at a real sign-in from the packaged .exe)*
- [ ] **SmartScreen and antivirus.** On the first start of a fresh download "Windows protected your PC" may appear:
  More info → Run anyway is expected. *Good:* nothing else (no antivirus quarantine, nothing deleted from the app
  folder). *Tell Claude:* "antivirus <name> blocked <file>". *(V7.15, V7.3: only Defender was ever tried)*
- [ ] **Setup downloads on a computer that has none of the programs** (only if you have such a PC or a test user
  account). Start the app; the setup window asks for the language, then installs ffmpeg, yt-dlp and deno
  (about 190 MB). *Good:* every row ends with a green check and Continue works. *Tell Claude:* "setup: <row> failed
  with <message>". *(V7.3: a really fresh computer was never tried)*
- [ ] **Explorer opens the right place.** Right-click a finished row → Show in Explorer; Open folder ▾ → Output
  folder. *Good:* Explorer opens with the file selected. *Tell Claude:* "Show in Explorer opened <wrong place>".
  *(V4.1)*
- [ ] **A song in use can be deleted?** Play a song from the Player, then try to delete that file in Explorer.
  *Expected:* Windows may refuse while the app has the file open; after Stop or Next it must work.
  *Tell Claude:* "file stays locked after <action>". *(docs/platforms.md: expected, not yet checked)*

### Update
- [ ] **In-app update from an older copy.** Download an *older* release zip (not the newest), extract it to
  `%LOCALAPPDATA%\Programs`, start it. Settings → Updates → **Check for updates** → **Update**. Watch Activity.
  When it asks "Restart to finish the update?" press **Restart now**.
  *Good:* the app closes, opens again within seconds with the newest version number (shown in Settings next to
  its name), your settings and output folder are unchanged. *Tell Claude:* "update <old> → <new>: stopped at
  <step>"; the file `update-result.txt` in the app's settings folder says why (open `%APPDATA%\Audio Multitool`).
  *(V7.45: tried end to end with a local test release only; the real GitHub download was only tried once on the
  PC, in V7.7, which timed out and was fixed; a clean run is not recorded.)*

### Sound
- [ ] **Switching sound devices on the PC.** Play a song and switch the output (Windows sound menu in the taskbar)
  between headphones, speakers and the audio interface; also unplug and replug headphones while playing and while
  paused. *Good:* playback follows the new output within a second, or says plainly that nothing can play. *Tell
  Claude:* "device switch from <A> to <B>: <what happened>". *(docs/platforms.md: owner's outputs are the DT 900 PRO X and the Behringer interface; the interface's headphone socket does not count as a change)*
- [ ] **Hi-res and odd files.** Play a 96 kHz FLAC/WAV, a file with no cover, and a file with a very long name.
  *Good:* right speed and pitch, a quiet square with a disc icon instead of a cover, the name loses its middle.
  *Tell Claude:* "file <type> plays too fast/slow / crackles".

---

## Mac (more checks)

- [ ] **Scaled resolutions and Retina.** System Settings → Displays → pick "More Space", "Default" and "Larger Text"
  in turn; open every page and Settings; also test on an external non-Retina monitor if you have one.
  *Good:* sharp text and icons, no cut-off words, the dark display fonts (dot-matrix numbers) readable.
  *Tell Claude:* "Mac resolution <name>: <page> <problem>", with a screenshot. *(V5.0, V4.0)*
- [ ] **Same-height controls and fonts.** On the Download and Library pages, compare button, text box and drop-down
  heights. *Good:* all equal. *Tell Claude:* "Mac: control heights differ on <page>". *(V8.1.0: GitHub's Mac draws
  text bigger than a real Mac, so a real look is the only proof.)*
- [ ] **Dock icon and app name.** *Good:* the icon has the usual empty margin; Dock, ⌘-Tab and the menu bar all say
  "Audio Multitool". If the icon is still the old big one, run the Mac app's **Set up** again. *Tell Claude:* "Mac
  icon: <what you see>". *(V8.1.0, V8.4.0)*
- [ ] **Open with and Finder drag.** In the app: Settings → Open audio files with Audio Multitool → **Set up**.
  Then in Finder: select an .mp3 → ⌘I → Open with → Audio Multitool → Change All… → Continue; double-click a song.
  Also drag two songs from a Finder window onto the app's window and onto its Dock icon.
  *Good:* the song plays in the Player; several songs queue in name order; no second window opens.
  *Tell Claude:* "Mac open with / Finder drag: <what happened>". *(V7.15: Gatekeeper, Open with and Dock were never tried on your Mac)*
- [ ] **Safari's extra zip and quarantine.** If Safari leaves a zip inside a zip, open both. *Good:* the app starts
  from Applications and from a Downloads folder alike (macOS may "translocate" a copy that was not moved to
  Applications; the updater then points you to the releases page). *Tell Claude:* "Mac: <message>".
- [ ] **In-app update from an older copy on the Mac.** Same steps as on Windows, with the older `-mac.zip` copied to
  Applications first. *Good:* after Restart now, the Mac app opens as the newest version in Applications (no second
  copy, no Gatekeeper question again). *Tell Claude:* "Mac update <old> → <new>: <step>". *(V7.45: only GitHub's
  Mac run and fakes; never done on a real Mac)*
- [ ] **Sound devices.** Switch between built-in speakers, AirPods and headphones while playing and while paused;
  seek and change the equalizer afterwards. *Good:* playback follows the new output (AirPods take ~2 s), and the
  music is neither too fast nor too slow. *Tell Claude:* "Mac output <A> to <B>: <what>". *(Phase 6 passed by
  you in December; recheck after a macOS update or with a new device)*
- [ ] **Sign-in from Safari.** Only if you use it: Settings → Use sign-in from browser → Safari. *Good:* a private
  video downloads, or you get a plain message about Full Disk Access. *Tell Claude:* "Safari sign-in: <message>".
- [ ] **Download with real links on the Mac.** Same as item 6 of the round, plus a YouTube album/playlist link.
  *Good:* several songs download at a time, files are tagged as one album with Download as album.
  *Tell Claude:* "Mac download: <link type> <message>". *(V6.4 was timed on a real album; the page itself with the
  newest look was only run with a fake downloader)*
- [ ] **The source version, only if you still use it.** Run `.venv/bin/python -m app.main` from the project folder
  in Terminal and confirm the same window opens. *Tell Claude:* paste the Terminal text if it fails.

---

## Both computers

### Looks and feel
- [ ] **Library & Tags, Convert, BPM & Key with real files.** Add 5–10 of your songs (they are never changed:
  results go to new folders). Edit a tag in Library & Tags (the edited cell is tinted, Status says Unsaved, then
  Saved). Convert two files to MP3. Analyze two songs in BPM & Key.
  *Good:* the rows fade in, bars fill across the row, Camelot chips look like small square tags, files appear in
  the output folder, your originals are unchanged. *Tell Claude:* "<page>: <what looked or worked wrong>".
- [ ] **Light look at your own eyes.** Look at the whole app for a minute. *Only you can judge:* is the silver look
  pleasant (not too bright or low-contrast), does anything look "made by AI", is the green status display
  readable. *Tell Claude:* "I don't like <what>" in plain words.
- [ ] **Equalizer fader caps.** Player → Equalizer → **Adjust bands ›**: drag a slider with the mouse, use the
  arrow keys, Add band, Remove band, Reset, Limiter on/off. *Good:* caps move smoothly, dB numbers stay lined up,
  the sound changes at once. *Tell Claude:* "EQ <control>: <problem>".
- [ ] **Window size.** Drag the window as small as it goes (960×600) on every page, with Activity open.
  *Good:* nothing cut off; the page scrolls instead of squashing. *Tell Claude:* "small window: <page> <problem>".

### Keyboard only and screen readers
- [ ] **Keyboard only.** Put the mouse away. Move through every page with **Tab / Shift+Tab**, use **Ctrl+1…5**
  (Mac ⌘1…5), Space, Enter, arrow keys, **Ctrl+J** for Activity, Esc to close it. *Good:* you can reach and use
  every control, the outline always shows where you are, Esc puts you back where you were. *Tell Claude:*
  "keyboard: stuck at <control> on <page>". *(V4.0 — the new look changed all focus rings)*
- [ ] **Windows: Narrator.** Press **Win+Ctrl+Enter** to start it, then Tab through Settings, the Player (play, seek
  bar, volume, equalizer sliders) and a Download row; Ctrl+I opens a row's Details. Press Win+Ctrl+Enter to stop.
  *Good:* every control says what it is ("Browse for ffmpeg", "Cancel job: Convert 1", the seek bar "1:05 of 3:40",
  the Switch says on/off, the window buttons are named). *Tell Claude:* "Narrator says '<text>' / nothing for
  <control>". *(V4.0, V4.1, V8.3.0: never heard on a real reader. NVDA can be tried too if installed.)*
- [ ] **Mac: VoiceOver.** Press **⌘F5** to start it; use **Ctrl+Option+Right** to move through the same places.
  *Good:* same as Narrator. *Tell Claude:* "VoiceOver says '<text>' / nothing for <control>". *(same notes)*

### Programs and internet
- [ ] **Fast clicking in the sidebar (v.8.5.2).** Click Download, Library & Tags, Convert, BPM & Key and Player quickly,
  one after the other, then move the mouse away. *Good:* no entry keeps a grey hover fill except the open page's own
  look. *Tell Claude:* "sidebar: <entry> stays grey". *(V8.5.2: only a lost "mouse left" message was simulated.)*
- [ ] **Licence files in the download (v.8.5.1).** Extract the zip; check that `LICENSE`, `THIRD-PARTY-NOTICES.md` and the
  `*.dist-info` folders (Windows: `_internal`; Mac: `Contents/Resources`, "Show Package Contents") hold readable licence
  texts. *Tell Claude:* "licence: <what is missing>".
- [ ] **Red paste notes (v.8.5.1, v.8.5.3).** Download page, empty link box, press **Start**, then the album button and the
  SoundCloud artwork box empty. *Good:* the note is red and readable; typing a link in the main box makes it quiet again.
  *Tell Claude:* "paste note: <what you saw>".
- [ ] **Player unchanged (v.8.5.1).** Player page, sidebar panel and mini player look as in v.8.5.0 (keys, seek line,
  volume, tooltips) on Windows and the Mac. *Tell Claude:* "player: <what differs>".
- [ ] **Mac menu name (v.8.5.1).** The menu bar says "Audio Multitool", not "Python". If wrong, send the log.

- [ ] **Download with different sites.** One YouTube video, one YouTube playlist, one SoundCloud link (also **More
  options → Get SoundCloud artwork…**), one link that needs a sign-in (to see the error message). *Good:* Done or
  a plain reason; Retry failed appears with a count when some failed. *Tell Claude:* "<site> link: <message>".
  *(V4.6, V6.4, V8.1.0: only a fake downloader was used for the page; the Windows PC was never run by Claude with real links)*
- [ ] **Update yt-dlp.** Download page → More ▾ → **Update yt-dlp**. *Good:* it says it updated or is current.
  *Tell Claude:* "Update yt-dlp: <text>".
- [ ] **Damaged settings file (optional).** With the app closed, open the settings folder (Windows `%APPDATA%\Audio
  Multitool`, Mac `~/Library/Application Support/Audio Multitool`), make a *copy* of `settings.json` somewhere
  safe, then open the original in a text editor, cut the second half off and save. Start the app. *Good:* it starts
  with standard settings, tells you once, and keeps the bad file as `settings.broken-<date>.json`. Put your good copy
  back afterwards. *Tell Claude:* "damaged settings: <what happened>". *(V8.4.2: the note's look was only seen in tests)*
- [ ] **Run tests button.** Settings → Advanced → **Run tests**. *Good:* plain results with no red. *Tell Claude:*
  paste the lines that fail (press **Details…**).

---

## Where each "not checked" came from

| Open item | Version / doc | Covered later? |
|---|---|---|
| "Open with" shows the name "Audio Multitool" and its icon | V5.1 | No: still open (round item "Open with") |
| Display scaling 125/150/200 %; macOS scaled resolutions | V5.0; V4.0 | Title bar/window buttons tried at 100 % and 150 % (V8.3.0, V8.3.2). Everything else open |
| Real downloads from the internet; Windows on a real PC | V4.6 | Partly: V6.4 timed a real 16-song YouTube album on the Mac, V7.3 installs were real. The page with real links, on Windows, open |
| Real drag and drop from Finder / Explorer | V4.2, tests V4.x | No: open |
| Finder / Explorer really opening; screen readers | V4.1 | No: open |
| VoiceOver, NVDA, Narrator; Windows 125–200 % | V4.0 | No: open |
| Real double-click of the downloaded builds; Gatekeeper, Finder "Open with", Dock; Start with Windows at a real sign-in; SmartScreen/antivirus | V7.15 (docs/tests.md) | No: open |
| A really fresh PC/Mac, your Mac, antivirus on the downloaded programs, setup window on a real screen | V7.3 (docs/tests.md) | The setup window ran for real on your PC with an emptied PATH; fresh Mac still open |
| Update on a real Mac; antivirus other than Defender; update from the real GitHub | V7.45 (docs/tests.md) | V7.7 fixed a time-out of the first real update; a clean run from the newest release is not recorded |
| Mini player: real mouse and keys, a real Mac | V7.55 (docs/tests.md) | No: open |
| Real Mac look: fonts, see-through menu corners, control heights, light taskbar, other scalings | V8.1.0 steps 1, 4–6 (docs/tests.md) | No: open |
| Hover by mouse; animations by eye in motion | V8.1.0, V8.2.0, V8.4.0, V8.5.0 | No: open |
| Dock icon on a Mac | V8.1.0 | No: open |
| Real title bar on Mac | V8.3.0 | No: open |
| Restart now after changing language; tray menu and mini player in Spanish; the Mac | V8.4.0 | No: open |
| Double-click and click fix on your real mouse | V8.4.1 | No: open (confirm once) |
| Real build with licence files inside; the note about a damaged settings file in the real window; the Mac | V8.4.2 | The Build run checks the licence files; the rest open |
| Hover/focus looks by mouse, real title bar and tray menu, animation feel, the Mac by hand | V8.5.0 | No: open (the 10-minute round) |
| Licence files in the real download; red paste notes' look; Player look on a real Mac; Mac menu name | V8.5.1 | No: open |
| Fast sidebar clicking with a real mouse | V8.5.2 | No: open |
| Dark mode on a real PC and a real Mac (see "Dark mode checks" below) | V8.6.0 | Hidden screenshots of every page and dialog in both looks; the rest open |
| Settings number boxes (− / +, hold to repeat, wheel) with a real mouse, on both computers | V8.5.4 | No: open |
| Unplugging devices, Windows output measurements; "Explorer may refuse to delete a song" | docs/platforms.md, docs/player-roadmap.md | Phase 6 listening check passed on both computers (6 December); Windows device switching and file lock open |

Sound checks of phases 0–6 (playing MP3/M4A/FLAC, seeking, EQ by ear, device changes, Bluetooth, a deleted song,
hi-res file) were already done by you on both computers (`docs/player-roadmap.md`); the sound items above are only
rechecks with the new look and after any new device or macOS/Windows update.

## Dark mode checks (v.8.6.0)

- [ ] **Look.** Settings -> App -> Appearance -> Dark. Click through every page, open the Player's equalizer, the mini
  player, the setup window, and a message box. Good: nothing glaring white, all words readable, the main key is silver with
  dark words. Tell Claude which page looks wrong. Only you can judge the mood ("does it feel right, does it look AI-made?").
- [ ] **Switch while a song plays.** Play a song, switch Light/Dark/Light. Good: sound never stops or skips; the list keeps its
  playing mark; the sidebar panel and mini player recolour.
- [ ] **System follows the computer.** Appearance = System, then change Windows (Settings -> Personalization -> Colors) or macOS
  (System Settings -> Appearance) between light and dark with the app open. Good: the app follows within a second.
- [ ] **Title bar, tray, native dialogs.** On Windows the app draws its own title bar (it follows the app's look). The tray
  menu and the file chooser (Choose... buttons) are the system's: they may stay light on Windows when the app is dark. On a
  Mac the title bar and system dialogs follow the chosen look (Qt 6.8+ is told the scheme). Tell Claude exactly what stays
  light on your computers.
- [ ] **Restart.** Quit and start again in Dark; the first screen must already be dark (no light flash).

---

## v.8.8.0 Player: own sound output and own EQ presets

Owner, 20 December 2026: tried the v.8.8.0 features on the Windows PC and the MacBook, and they work. (The busy-output
case was not reported separately.)

- [x] **Player on other speakers while gaming (Windows).** Windows output = headphones. In the Player click the output
  key ("Windows default", at the right of the equalizer row since v.8.8.1) and choose your speakers or interface. Good: the music moves there at once, at the same place in
  the song, while game and system sounds stay on the headphones. Restart the app: the choice is still ticked and the
  first song plays there.
- [x] **Unplug and plug back.** With a USB interface or Bluetooth speaker chosen, unplug it while music plays. Good: the
  music carries on from the Windows default with a note in the status line; plug it back in and the music moves back
  by itself. Tell Claude if it stops instead, or never moves back.
- [ ] **Busy output.** If another app uses the chosen output on its own (exclusive mode in a DAW), the Player should
  play on the default and say so, and try your output again a minute later or when a device is plugged in.
- [x] **Mac: is the chosen output remembered?** Choose AirPods or a USB output on the MacBook, then disconnect and
  reconnect it, and quit and restart the app. Good: it is still ticked and used. Untested by Claude (it depends on
  whether macOS keeps the same device id); if the tick is lost, tell Claude.
- [x] **Your EQ presets.** Set some sliders (and bands), "⋯" beside the preset list → Save as preset…, name it. Good: it
  appears under "Your presets"; choosing it brings the bands back; "⋯" offers Rename and Delete for it.
