# Update log

Newest first. The version number is also in `core/__init__.py` and shows in the window title.

**How the number goes up** (semver, from v.8.0.0; versions up to 7.75 counted in hundredths)
- **PATCH** (8.0.0 → 8.0.1): a bug fix or tweak, nothing new
- **MINOR** (8.0.1 → 8.1.0): a new feature or noticeable change that breaks nothing
- **MAJOR** (8.1.0 → 9.0.0): a breaking change (old settings or data stop working, or a feature is removed)
- A bump resets the numbers to its right to 0. Shown as `v.8.0.0` in the app and here; git tags stay `V8.0.0` (older
  copies' updaters read only that form).
- Between releases, changes share one upcoming version and one entry; a release is made only on request.

---

## v.9.2.1 — 1 January 2027

Faint marks are easier to see. Nothing else changes.

- **Playlist 98 (dark):** the pointers of the knobs in DJ sets are dark on their light knobs, and a closed folder with the playing song in it has brighter words.
- **Tracker 87 and Two-ink print (light):** the edge and the check mark of a chosen card, the chosen song in a DJ set and the line for a transition's length are dark blue.
- **Monochrome (light and dark) and Hi-fi silver (light):** the ring around a knob and the part of the wave still to come are a little stronger.

## v.9.2.0 — 1 January 2027

A version for reliability: the whole app was gone through, tested harder and put right where something could go wrong. It looks as before.

**New**
- **DJ sets without the mouse.** Ctrl+D (⌘D on a Mac) opens the transition after the chosen song, and the keyboard stays where it was when something closes. Screen readers say what each
  transition, its length and the place in the song are, and read the messages of the page.
- **A mix saved as one file is checked before you get it:** it can be read, is as long as it should be, and every song and chapter is in its place. If not, nothing is saved and the app says why.
  It takes a moment, also for long sets.

**Lighter**
- **The Windows app is about 55 MB smaller,** and the app sets about 1.5 GB less memory aside on a computer with many processor threads. Closed export and album windows no longer stay in memory.

**Put right**
- **In very rare cases the app could close by itself, without a message,** on Windows and on the Mac, since the first version. The cause is found and gone.
- **DJ sets: a song you replaced with another version gets new transitions.** With the same BPM and key the old ones stayed, and did not fit any more.
- **Settings are always saved.** One folder with a damaged character in its name was enough, and nothing was remembered any more until the next start, not even the volume. The same for the list
  of unfinished downloads.
- **A wrong value in the settings file** no longer keeps the app from opening: the usual one is taken, and the app says which it was.
- **Updates also work in a folder with ’ or [ ] in its name.** If yours is in such a folder, download this version by hand once.
- **The time over the playback bar can be read** in the light looks of Tracker and Two-ink.
- **Cancelled work says "Cancelled"** and no longer "Cancelling…" for good. Closing the export window stops its work, and "Checking…" in Settings always ends.
- **A cut-off Ogg file** is refused in plain words.
- **A mix as AIFF that would get larger than 4 GB** is refused at once, not after all the work.

**Safer**
- An update that was made ready earlier is only used if the app itself made it. On Windows, files you open are only handed to a copy of the app of the same sign-in.
- On a Mac older than macOS 14.4 the system says that the app needs a newer one, instead of an app that does not open.

## v.9.1.2 — 31 December 2026

- **Spanish: two pages have shorter names,** Biblioteca and BPM y tono. In Monochrome the old ones were cut off or ran into the arrow.
- **Echo out sounds cleaner.** The echoes fall on the next song's beat, even at another speed, get darker as they fade, and are gone before they stop. The next song's first drum is
  whole, its start is no longer skipped, and no piece of a cut-off drum repeats.
- **Another song chosen while paused starts clean.** A moment of the old song was heard first. The same after moving to another place in a pause.

## v.9.1.1 — 31 December 2026

- **Cut really cuts now.** It switches right before the beat, so the next song's first drum is whole and nothing of the song before is heard under it.
- **Cut no longer skips the start of a song.** Songs that begin with something before their first full bar lost up to a bar of it. Cut also only goes into the middle of a song
  whose bars the app is sure of.
- **Drop only lands on bass.** The next song's bass has to hit on that very beat and go on, best where it comes in after a calm part. Where a song has no such place, Drop
  cannot be chosen, and the card says why. It may take 32 beats now, so a whole intro can lead up to it, and the drum it lands on is no longer clipped.
- Your songs are listened to once more for this, in the background.
- A new set keeps saying how many songs could not be placed; "Listened to every song" took that note away.
- **The time over the playback bar** stands right above the bar now and follows the mouse smoothly, only sideways. Also in the mini player and the DJ set's player.
- **Resizing the cover and the song list is smooth.** Both jumped to another size when the mouse went, for example, right and up at once. On a Mac a list
  that is scrolled half-way into a row stays there.
- **Compact and Roomy are gone from Settings and from the setup.** The corner at the top left of the list does it, to any size.
- **Another skin is there about three times as fast.** What you see changes first, the pages you don't see right after.
- **The Mac's icon is Monochrome now:** white and grey on black, as on Windows.
- **The highlight in the side menu no longer jumps from button to button.** It fades in softly everywhere, as it did for Settings.

## v.9.1.0 — 31 December 2026

**DJ sets: the app now listens to every song like a DJ.**

- **It knows how a song is built:** its bars, its phrases of eight, its calm and full parts, and where somebody sings or raps.
- **Each transition gets its best place.** For every two songs the app tries many ways out of the one and into the other, with every preset and length, and takes the one where the
  voices stay apart, no line is cut in half, nothing sags and the new song lands on a phrase. The card says why.
- **DJ cut or Whole songs:** a new set leaves each song where the next one fits best, often before its end. "Whole songs" plays them out. Sets from before stay as they were.
- **All presets are reworked.** Never two basses at once, also not in Fade; in the bass swap only one voice is in front; the same trick is not done again and again.
- **A song that is sped up or slowed down no longer sounds robotic.**
- **"Order again" and new sets go by how well songs really mix,** not only by BPM and key, and put the same artist apart where it costs nothing.
- **A DJ set can be saved as one file.** Save set → One mix: M4A, MP3, WAV, FLAC and more, with every transition, the songs as chapters where the format can hold them, and a list
  with their times.
- **Better BPM for some rap songs** that came out at two thirds of their speed (99 instead of 149). Your songs are analyzed again once.

## v.9.0.1 — 31 December 2026

- **Adding a folder to a DJ set is there at once.** Each song joins the list as soon as the app begins to listen to it, its BPM and key follow, and at the end the songs glide
  into their order. Listening itself is about 40 % faster, also on BPM & Key.
- **The song that plays is filled now, and the song you clicked has the outline.** It was the other way round.
- **Auto now uses the suggested transition,** and says why. Until now it only looked at the BPM and the keys. Transitions you chose yourself stay as they are.
- **No more pops when a DJ set is put in order while music plays,** in the set's player or in the Player.
- "Order again" moves the songs to their new places smoothly.

## v.9.0.0 — 31 December 2026

- **Choose how each transition sounds.** Click "Auto" between two songs, or the key at the bottom of the set's player:
  - **Bass swap** (was Blend), **Filter out**, **Open up**, **Layers**, **Drop**, **Echo out**, **Fade** and **Cut**, each with a picture of what is heard of both songs: highs on
    top, bass at the bottom. In none but a plain Fade do two basses clash.
  - **Length:** the app chooses it, and for each transition you can take 4, 8, 16, 32 or 64 beats. A double click gives it back to the app.
  - **A suggestion** for these two songs, with the reason. Presets that cannot work are grey and say why.
  - **Two sizes:** small beside the player, or big between the two songs in the list, where a line moves through the picture while you hear it. The key at the top of the card
    goes from one to the other.
  - Your choices stay with the set, and Undo takes them back.
- **Six new ways to order a DJ set:** Fast to slow, Smoothest mixes, Around the keys, Mix up the artists, Waves, and Strong start and finish.
- **The energy of a song means more.** Loud modern songs nearly all got an 8; now a calm one is a 5 and a hard one a 9. The songs in your sets get the new number by themselves.
- **Fixed in the set's player:**
  - Another sound output (headphones plugged in) could send the set back to an earlier song. It goes on where it was.
  - "Mix now" soon after a transition could drift off the beat, and "Next" in the middle of one jumped. Both are smooth now.
  - Several quick clicks in the song's shape could make the set stop after that song.
- Tests: when one passes only on its second try, the test runner says what went wrong the first time.

## v.8.44.0 — 31 December 2026

- **Play the set is a live set now.** It has a player of its own at the bottom right of the DJ sets page:
  - **Songs go over into each other on the beat.** The next one comes in at the speed of the one that ends, its pitch unchanged, and then glides to its own.
  - **Low, Mid, High and Filter knobs.** All the way down takes a band out completely. Double-click a knob to put it back.
  - **Mix now** goes into the next song at the next bar. The shape of the song shows where the mix would come by itself.
  - **You choose how each change is made:** at the end of every line between two songs, or in the player. *Blend* is long, *Fade* short, *Cut* straight over.
    *Auto* takes a blend where songs fit, and a fade or a cut where they don't. Without a clear beat the app only fades.
  - Songs are brought to about the same loudness.
  - The keyboard's media keys work it while it plays (Windows). To hear the set in the Player as before: the menu behind the set's name.
- **Listen to the change** plays exactly the mix you will get in the set.
- **The song that plays is marked in the DJ set,** and on the line of the energy. The list goes along with it, unless you are looking somewhere else.
- **No more 220 BPM:** such a song is counted at 110. It is analyzed again once.

## v.8.43.0 — 31 December 2026

- **New set starts an empty set right on the DJ sets page.** It used to jump to BPM & Key without saying why. Undo brings the old one back.
- **New: Clear list** (DJ sets) takes every song out. The set keeps its name, and Undo brings the songs back.
- **A DJ set has a name:** it stands over the page, with a menu behind it to rename it, start a new one or open a saved one. Saving a set names it too.
- **Sets from before v.8.42.0 get the better BPM and key.** Their songs still showed what the older version had heard, so many looked unsure. They are
  analyzed again once, quietly, when you open the page. Speeds you chose yourself stay.
- **Playlist 98:** the small arrows on quiet buttons can be seen again.

## v.8.42.0 — 31 December 2026

- **DJ sets have a page of their own**, under BPM & Key: the arrow beside BPM & Key shows it. A set is a chain now: a card per song, and between
  two songs how well one goes into the next. Hard changes stand out as a broken line.
  - Click a song, and a panel shows what can be done with it: **Find a better song…** (was Swap…), Listen, Pin, Take out.
  - The **energy** of the whole set is a line over the songs. Click it to go to a song.
  - **Add songs** takes them from BPM & Key or straight from your files and folders; those are analyzed first.
  - The line at the bottom says what to do next and has a button that does it.
  - Before there is a set, the page shows how to make one.
- **BPM and key are far less often unsure.** The app listens to the drums to tell 70 from 140, checks whether a song keeps the same tempo in all its
  parts, and lets six parts of a song vote on its key. Trap at 70 counts as 140. Songs are analyzed again once when you add them.
- **Is a BPM or key wrong?** Right-click the song → **Right BPM** or **Right key**. The app remembers it for that song.
- **Choosing another language in setup needs no restart.** The language is the very first question now, and the whole app opens in it.
- **"Make a DJ set…" keeps its name** in every window width, as the messages call it. Play and Open folder give up their words first.
- **The app moves itself to where programs belong:** your Programs folder on Windows, Applications on a Mac. Setup offers it; if you use the app already,
  one line asks once, and Settings has a row for it. The new copy is compared file by file and tried out first; only when it runs does the old folder go
  to the Recycle Bin, and only if nothing of yours is in it. The Start menu, Explorer's menu and the other entries follow.
- **Open audio files with Audio Multitool, in as few steps as Windows allows.** Set up registers every type; types no app opens yet are done at once. For
  the rest, Windows' own page opens, where one press can do them all, and a small window beside it counts along. In setup it is a switch now.
  On a Mac the app asks macOS itself, and macOS may ask you to confirm. Settings says which types open with the app.
- **The right-click menu in Explorer has a line for each page** (Settings → Windows → Right-click menu): Add to queue as before, and Play, Library &
  Tags, Convert and BPM & Key. Switch on the ones you want, or all of them; more than two stand together in one submenu, unless you choose
  otherwise. Each shows only on files its page can use, and on folders. Up to 100 files go together.
- **All eight skins on every page:** [docs/skins.md](docs/skins.md), linked from the front page.
- **Monochrome is the skin a new copy begins with.** If you use the app already, it looks as before.
- **Setup:** the line about yt-dlp is no longer cut off while it is being installed.
- **In Spanish** a DJ set with one such change says "1 posible, 1 difícil".

## v.8.41.0 — 31 December 2026

- **Show me around:** a guided tour of every tool, in nine short steps. The real buttons light up one after another, and a card says what
  each tool is for and what to press first. Setup offers it on its last step, beside Continue; later it is in Settings → General. If you chose
  another language in setup, the app restarts first and then begins the tour in that language.
- **How DJ sets work:** a tour of everything around DJ sets, on the BPM & Key page and in Settings → General. It shows a small example with
  made-up songs: what the codes mean, making a set, fixing it, listening to it and saving it. Your own songs and your set stay as they are,
  and it can run while songs are being analyzed.
- **Next** (or Enter, or →) goes on, ← goes back, Esc closes. Afterwards everything is where you left it. A tour never starts by itself.
- **Same height next to the cover** (Settings → Player) levels the bars beside the cover a little more: with a strong bass they still stood out.

## v.8.40.0 — 30 December 2026

- **The visualizer has one size,** the thick one, for bars, wave and dots. The choice between thin, normal and thick is gone from Settings.
- **Same height next to the cover** (Settings → Player; was "Smaller visualizer next to the cover") now does what it should: only the tall
  bars right beside the cover come down to the size of the others, and the rest stays as it is. It used to make the whole visualizer
  smaller. Still off unless you switch it on.

## v.8.39.0 — 30 December 2026

- **Setup asks about the visualizer too:** a switch among the options, on unless you turned it off. Its shape and colors stay in
  Settings → Player. The small **i** beside it says where it shows.
- **The line above the Player's list no longer says which song is next:** the list shows it.
- **Bigger rows, bigger letters.** The words in the Player's list now grow as much as the rows and covers when you drag the grip in its corner.
- **The visualizer stays with the cover** when the window or the cover gets another size, and grows with it into the big view and back. It
  used to follow a moment later, and to fall flat on the way.
- **How many songs and minutes there are** stands under the list on the right now.
- **New: Smaller visualizer next to the cover** (Settings → Player), for a calmer look. Off unless you switch it on.

## v.8.38.0 — 30 December 2026

- **Download in the format you want.** Songs: Automatic (as until now), MP3 (best, 320, 256, 192 or 128 kbps), M4A, WAV, FLAC, Opus, or the original as
  the site has it. Videos: MP4 or MKV, from 360p to 4K and the best there is. Resting the mouse on a format says what it is good for.
- **WAV files get their cover too.**
- **MP4 videos up to 1080p play on more devices.** They used to come as AV1, which many older TVs, phones and video editors cannot open; now they
  come as H.264 where the site has it. They are larger for it. MKV takes the site's best, whatever it is.
- **Another format is no repeat.** A song you have as M4A is no longer skipped when you ask for it as MP3 or WAV. (Songs of a SoundCloud
  set still are: **Download skipped again** gets them.)

## v.8.37.0 — 30 December 2026

- **The visualizer is yours to change** (Settings → Player). Its switch is now a list: Off, Bars, Wave or Dots. Three more choices under it:
  **color** (the skin's, the colors of the song's cover, one color of your own, or a gradient of two), **size** and **movement**. A moving
  preview shows each choice at once, also without music. It looks as before until you change something.
- **Colors of the cover:** the strongest two or three, made lighter or darker where they would not be seen. They change with the song; a
  black-and-white cover gives greys, and a song without a cover the skin's color.
- **The Player is the first page now**, also in the list of keys: Ctrl+1 is the Player, Ctrl+2 Download, and so on. The app still opens
  where you left it.
- **On the Player page:** opening Activity no longer makes the cover twitch, and Ctrl+I in Activity's list shows the job's details there too.
- **Smaller tooltips.** The space around their words was counted twice; now it is a third of that.

## v.8.36.0 — 30 December 2026

- **Big view opens and closes with a real movement.** The cover grows out of its place into the large one, and shrinks back; the rest fades.
  Pressing the button again half-way turns it round. Off with **Animations**.
- **The visualizer is in Big view too**, on both sides of the large cover.
- **Check for updates only checks now.** With “Get it ready” (now “Download it”) chosen, the button also began to download what it found. That is now only for
  what the app finds by itself; after pressing the button, **Update** is yours to press.

- **Far fewer words, on every page and in every window.** Settings say what they do in their title, and most explanations under them are gone;
  tooltips and questions are a short line. What stays: anything about your own files, and what a title cannot say. In Settings a few names
  changed with it, for example “Keep running in the tray when I close the window” and “When the app finds an update” → “Download it”.

## v.8.35.3 — 30 December 2026

- **No more outline around the first button.** Opening a page or a group of settings put a thick outline around a button nobody had touched
  (**All settings**, **Add files…**). That outline is gone everywhere: buttons, switches, check boxes, sliders, lists and text boxes,
  in every style. The Tab key still works as before, but no longer shows where it is.
- **The switch for the moving bars is now called Visualizer** (Settings → Player), so it is easier to find. It was named “Bars beside the
  cover that move with the music”.

## v.8.35.2 — 30 December 2026

- **Windows: drop-downs and menus really open without a jitter now.** Each one opened twice: Windows' own slide showed it first, then it vanished
  and faded in a little lower and wider. Now it appears once, and faster.

## v.8.35.1 — 30 December 2026

- **Drop-downs and menus open without a jitter.** They made four tiny jumps downwards while they appeared; now they fade in right where they
  belong.

## v.8.35.0 — 30 December 2026

- **Bars that move with the music, beside the Player's cover**, like those in the logo: the bass next to the cover, the treble at the edges. They
  show the real sound after the equalizer, so more bass moves the bass bars higher; the volume does not change them. Paused, they sink
  to a thin line. With the cover at a side they stand on the other side of the song's name; where there is no room there are none.
- They are on from the start. The switch is in Settings → Player (**Bars beside the cover**), and they also need **Animations** switched on. While the
  Player is not on the screen they do nothing at all.

## v.8.34.0 — 30 December 2026

- **Updates get themselves ready.** When there is a new version, the app now downloads and tests it in the background and then asks you to
  restart, in a strip at the bottom that covers nothing and does not take the keyboard. It never restarts by itself; **Later** puts the
  strip away. A download that fails is noted in Activity's log and tried again at the next check.
- **Two new settings** in Settings → General: **Look for updates** (every time the app starts, every day, every 7 days, every month, never) and
  **When there is an update** (get it ready, or just tell me, as until now). **Check for updates** always works.
- Closing the app while it gets an update ready is no problem: it goes on at the next start.

## v.8.33.0 — 30 December 2026

- **The Player's list in any size.** Above the covers, left of the word "Title", there is a small grip with two lines. Drag it down for
  bigger rows and covers, up for smaller ones; a double-click brings back the size chosen in Settings (Compact or Roomy). With the
  keyboard: Tab to the grip, then the arrow keys, and Enter for the usual size. The app remembers the size.
- The letters, the note on songs without a cover and the moving marks grow a little with the rows.

## v.8.32.0 — 30 December 2026

- **Mac: a new icon that belongs in the Dock.** It is made of layers, so macOS gives it its own glass, edge light and depth, and it follows your
  icon style: light, dark, clear or tinted. The sound bars and the dot stay. While the app runs the Dock keeps this icon; it no longer
  changes with the skin (the logo inside the app still does). Windows looks as before.

## v.8.31.0 — 30 December 2026

- **A folder you open near the bottom of the Player's list moves up so you see its songs,** in the same movement as it opens and only as far as
  needed. If it is longer than the list, its own row stays at the top. Closing one, searching and the start of the app do not scroll.

## v.8.30.0 — 30 December 2026

- **Pictures of the button layouts in Settings → Look.** Four cards show what each layout looks like; a click gives it to every page. Open the row
  to choose for each page: beside every drop-down is a small picture of what that page has now, and its list shows one for each choice.
- **Drop-down lists come out of their own box,** right under it (or over it when there is no room below), instead of covering it. Menus behind "…" and
  arrows never cover their button either.
- **The mouse wheel no longer changes a drop-down by accident,** anywhere in the app: it scrolls the page. A number box follows it only after you
  clicked into it.
- The small arrow beside Player in the side menu says what its menu is: **Recently opened folders**.
- The top edge of Activity no longer wobbles by a pixel as it closes.

## v.8.29.0 — 30 December 2026

- **Settings is tidy now.** It opens with an overview of six sections (General, Look, Player, Files, Windows or Mac, Advanced), and each says in a
  few words how things stand in it. Click one to open it; **All settings**, Esc or another click on Settings in the side menu brings you back.
- **Find a setting:** type a word, also "dark mode" or "cookies", and the settings that fit appear, ready to change right there. Ctrl+F
  (⌘F on a Mac) goes to the search.
- Nothing was removed and your settings stay as they are. The programs (ffmpeg, yt-dlp) are under Advanced; if one is missing, the overview says so in
  red. The button layout is one row now, which opens to choose for each page. "Run setup again" is under General.

## v.8.28.0 — 30 December 2026

- **The Player's list moves smoothly.** A song you add fades in, a song you take out fades away, and the others glide to their new places;
  the same for Undo, Clear, Play next and songs you move. Songs you take out of Convert and BPM & Key do it too.
- **Covers go softly over into the next song's.** The fade is slower and more even, no longer dips to grey on the way, and goes on from
  what you see when you skip quickly. The small cover in the side menu showed the empty square for a moment between two songs: not any more.
- All of it is off when Animations are off in Settings or your computer asks for less motion.

## v.8.27.0 — 30 December 2026

- **Save a DJ set as a folder.** **Save set…** copies the songs, numbered in the order of the set (01 - 8A - 128 - Artist - Title), with BPM,
  key and track number in their tags, a playlist that works wherever the folder goes, and a track list to print. It goes into `DJ Sets`;
  copy the folder to a USB stick or open it in any DJ program. Songs that DJ players may not open (Opus, Ogg…) can become MP3s. Your own
  files stay as they are.
- **Sets are remembered.** Your set is there again after a restart, and **Saved sets** opens one you saved before.
- **Listen to one change:** click the sign between two songs, or **Listen**. You hear the end of the first, both together with their beats
  matched, and the beginning of the next. The Player pauses meanwhile.
- **Energy from 1 to 10 for every song,** the app's own estimate from how loud, busy and bright it is. A set can now go from slow to fast, let
  the energy rise, or build up to a peak near the end.
- **The outline in the side menu no longer flies across the empty gap to Settings.** It fades out in its old place and in at the new one;
  between the tools it slides as before.

## v.8.26.0 — 30 December 2026

- **New: DJ sets, in BPM & Key.** **Make a DJ set…** puts the selected songs, or all of them, in a good order for mixing: keys that fit,
  small steps in tempo, slow to fast. Between every two songs it says how the change will be, good, possible or hard, and why
  ("same key, +2 BPM").
  - Drag songs to move them, **pin** the ones that must stay, take songs out, and **Order again** any time. **Undo** takes back every step.
  - **Swap…** shows which songs fit better in one place, from the set and from the rest of your list.
  - A song whose BPM the app is not sure of shows both speeds (87 or 174): click the right one. Songs without a BPM or key are not left
    out silently: they wait at the end of the list, with the reason, and can be dragged in.
  - **Play the set** plays it in the Player in exactly this order, also with shuffle on. Double-click a song to begin there.
  - Your files stay as they are.
- **The small arrow on the Player's button in the side menu turns like a folder's arrow:** it points right, and down while its menu is
  open. Its color under the mouse no longer flickers through other shades (Monochrome, Jukebox and Tracker 87), and it stays easy to
  see in Playlist 98 and Two-ink print.
- **Fixed: installing ffmpeg could stand at 0% for minutes, and Cancel seemed to hang.** On a network whose IPv6 does not work, the app
  waited half a minute for every address that never answers. Now it tries the next one after a moment and uses the first that answers.
  It says "Connecting…" until the download begins, and Cancel works at once. The same for the app's own updates and cover pictures.
- **In Spanish, keys have their Spanish names** in BPM & Key: La menor, Fa# menor, Sib mayor. The Camelot codes (8A) stay the same, and
  so does what Save to tags writes, because DJ programs read those.

## v.8.25.3 — 30 December 2026

- **Text is sharper and a little sturdier on Windows.** On usual screens some lines of the letters fell between two rows of pixels and
  turned gray. They stand on the rows now, and plain text is one step heavier. On a Mac nothing changes.

## v.8.25.2 — 30 December 2026

- **Fixed: a folder in the Player's list could show as two.** Opening a song from Explorer or Finder while a song in the middle of a
  folder played cut the folder's row in half. The folder stays whole now: the opened song stands above it, plays at once, and then the
  music goes on in the folder where it was, also after a restart. The same for **Play next** and for Play from another page.
- **Fixed: opening a long folder had no animation.** When the list got its scroll bar, the slide was cut off at its first picture.
- **Fixed: some clicks on a folder's arrow did nothing.** A quick second click counts now, and the place to click is wider. The same in
  the lists of Library & tags, Convert and BPM & Key.
- **Opening a song that is already in the list** goes back to the folder afterwards too, if it stands on its own there.

## v.8.25.1 — 30 December 2026

- **Everything that folds open does so smoothly now:** the rows in Settings (Files created, Programs, Run tests), More options in Download,
  the equalizer's bands and Activity. Before, the rows around them jumped back and forth while they opened.
- **Folders in the Player's list open and close with a short animation**, and so do those in Library & Tags, Convert and BPM & Key.
- **The arrow beside a folder is clearer:** it lights up under the mouse and turns down when the folder is open.
- **The side menu goes over softly** into its narrow form and back.

## v.8.25.0 — 30 December 2026

- **New: a narrow side menu.** The button beside the app's name (or Ctrl+Shift+B, ⇧⌘B on a Mac) leaves only the icons, so the pages get
  more room. The name of each stands in its tooltip, a playing song keeps its cover and Play button there, and the app opens the way
  you left it.
- **New: File info.** Right-click a song in the Player → File info… (or Ctrl+I): file type, codec, bit rate, sample rate, bit depth,
  channels, size, folder, the size of its cover and more. **Copy details** copies it all.
- **Songs in the Player's list are no longer gray once the music has gone past them.** It looked as if they could not be played.

## v.8.24.0 — 29 December 2026

- **The equalizer is much stronger.** Until now the Player turned the whole song down by as much as you boosted, so "more bass" mostly
  meant "less of everything else". A boost now uses the room your volume leaves: at a low or middle volume it is heard in full and the
  rest of the song stays as loud as it was. **Boosts really get louder now, so start at a low volume.**
- **A new limiter** looks a few milliseconds ahead and turns loud moments down smoothly, instead of bending (distorting) them.
- **Moving a slider or choosing a preset turns the equalizer on**, if it was off.
- **The Player says when a boost has no room:** close to full volume the song still has to be turned down, and "Boost lowers the volume by
  … dB" then stands beside the equalizer. Turning the Player down and your computer or speakers up brings the full boost back.
- **More in the first-start setup:** light or dark under the skins, and a new step with pictures to choose the button layout and the
  height of the rows in the Player's list. It is also in Settings → Programs → Run setup again.
- **Fixed: muting while paused** let a tiny piece of sound out when you pressed Play again.
- **A damaged spot in a file** can no longer make a boosted song go quiet for seconds.

## v.8.23.1 — 29 December 2026

- **Fixed: "Roomy" did nothing in a list without folders.** It changed only folder rows. Now every row of the Player's list gets higher,
  with a bigger cover, songs too. The setting is now called "Rows in the Player's list" (Settings → App).

## v.8.23.0 — 29 December 2026

- **Folders in the Player's list show a cover:** the first one found in their songs. A folder at the top that holds other folders keeps
  its folder icon.
- **New: compact or roomy folders.** Settings → App → "Folders in the Player's list". Compact keeps the rows as low as before; Roomy
  has bigger covers, with the number of songs under the name.
- **The folder that is playing stands out:** while it is closed, its row has the same light tint as the playing song, with the moving marks
  on its cover.
- **A calmer list in the Monochrome skin:** the Player's list is one dark gray (white in light mode) with thin lines instead of black
  and gray stripes, and its outline is no longer bright white. The other lists' stripes are softer in dark mode.

## v.8.22.0 — 29 December 2026

- **Fixed: Windows' error sound when nothing went wrong.** The app played it for every message in the bar at the bottom, for example
  after "Save to original", whenever another program on the computer listened for screen-reader messages. Messages and the app's own
  boxes are silent now; a real problem is still shown in words. Screen readers hear every message as before.
- **Clicking the window while a question is open** brings the question to the front, instead of the error sound (Windows).
- **New: save into your original files with the main button.** Settings → Files → "Save tag edits into my original files" turns "Save
  all changes" (and Ctrl+S) into **Save all changes to originals**. Saving before you close, clear, export or send then does the same. The old
  versions go to the Recycle Bin (Trash on a Mac). It is off unless you turn it on; the setup offers it too.
- **New: "Don't ask again"** in the question before your original files are changed. Settings → Files turns the question back on.
- **Explicit is only for M4A files now.** For other files the box in Library & Tags is greyed out and a line says why: Apple Music
  does not read this mark from them. A mark such a file already has stays. With several kinds selected, only the M4A files change.

## v.8.21.0 — 29 December 2026

- **The playing song stands out more** in the Player's list: its whole row has a light tint, in every skin.
- **Songs that are already past are dimmed,** so you see at a glance where you are, also with Shuffle on.
- **New: Play next and Remove on the song under the mouse,** without the right-click menu. Undo (Ctrl+Z) brings a removed song back.
- **New: a taller list.** The small button at the right end of the line above the list hides the cover and the song's name, so about
  seven more songs fit; the same button brings them back. The app remembers it. (Not in the Side column layout, where the cover
  takes no room from the list.)

## v.8.20.0 — 29 December 2026

- **New: drag songs to put them in order** in the Player's list. A line shows where they will go, and the list scrolls when you hold them
  near its top or bottom. Several selected songs move together, and a folder moves whole. A song dropped among another folder's
  songs plays exactly there and stands on its own; dropped back in its own folder, it belongs to it again. **Esc** cancels, and
  **Undo** (Ctrl+Z) puts them back. Your files never move, only the list.
- **New: "Next: …" above the list** says which song comes next, also with Shuffle on.
- **New: how long the list is,** and how much is left: "9 songs · 35 min · 26 min left". Each folder shows its total too.
- **New: the list follows the playing song.** If you scroll away it stays where you are looking; the new target button (or **Ctrl+L**)
  goes back to the playing song and opens its folder.
- The search bar shares its line with these, so the list did not get smaller.

## v.8.19.0 — 29 December 2026

- **Fixed: clicks that did nothing (Windows).** The top third of Minimize, Maximize and Close (and the right edge of Close) resized the
  window instead of pressing the button, and the app got made-up extra clicks a little beside the real ones, so small buttons such as
  the arrow beside Player missed some. The cause was in the app's own window frame, not in your computer or mouse. Every button now
  counts up to its last pixel, on every page.
- **Fixed: a quick click while the mouse is already moving on counts,** on every button, also when you let go a little beside it.
- **Buttons that open a menu** open it as the mouse button goes down. Pressing the button again closes the menu.
- **New: the windows that open from the app look like the app (Windows).** The setup, questions, messages and lists have their title and
  Close button in the skin's own look, instead of Windows' title bar. On a Mac they stay as they were.

## v.8.18.0 — 29 December 2026

- **New: the app in the Start menu and in Windows search.** Settings → App → *Show in the Start menu and Windows search* adds a shortcut
  for you (no administrator rights); switching it off takes it out again. If you move the app's folder, Settings says so, and turning it
  on again puts it right. In the setup it starts switched on. On a Mac, Spotlight already finds the app in Applications.
- **New: the setup has a step for the options.** After the language and the skin you can switch on what you like: the Start menu, keeping
  the app in the tray, Start with Windows, "Add to queue" in the right-click menu, reopening the Player's last list, and opening audio
  files with the app. Nothing changes until you press Continue. If you already use the app: Settings → Programs → **Run setup again**.

## v.8.17.0 — 29 December 2026

- **New: Download and the Player have button layouts too,** in Settings → Button layout. Now every page has its own.
- **Download:** Classic, Top bar, Side column and Minimal, as on the other pages. The link box and the format stay where they are;
  the layout moves Open folder, Send to Library, Retry, Clear list and the Download button.
- **The Player has five of its own:**
  - **Classic:** as before, and what you get until you choose another.
  - **Top bar:** the equalizer joins the buttons at the top and the cover is smaller, so more of the list shows.
  - **Bottom bar:** the song's name, the play buttons, the equalizer and the volume along the bottom of the page.
  - **Side column:** a big cover with everything about the song in a column, beside the list, on the side you chose for the cover.
    In a small window the page shows Classic until there is room again.
  - **Minimal:** the cover, the play buttons, the volume and Add files. The rest, the equalizer too, is in the “…” menu.
  - Top bar and Side column each remember their own cover size. The big view and the mini player look the same in all five.
- **Use for all pages** gives the Player the same layout as the others; Bottom bar is only for the Player, so choose it there.

## v.8.16.2 — 29 December 2026

- **Fixed: the Player's cover flashed,** jumping between big and small without end while a song was shown: with a cover you had made
  bigger, and with the usual size in a lower window. It now keeps still, at the size you chose or the biggest that fits.

## v.8.16.1 — 29 December 2026

- **Top bar on a Mac:** at some window widths, choosing songs in BPM & Key made other buttons change their words ("Copy results"
  became "Copy"). They now stay as they are.

## v.8.16.0 — 28 December 2026

- **New: choose where the buttons are on the Library & Tags, Convert and BPM & Key pages,** each its own way, in Settings → Button
  layout. The page changes at once and the choice is remembered:
  - **Classic:** as before, and what you get until you choose another.
  - **Top bar:** every button in one bar over the list. In a narrow window some have shorter words or only their icon. Not for
    Library & Tags, which has too many buttons for one bar.
  - **Side column:** the buttons in a column beside the list, which gets the full height. In a narrow window the page shows
    Classic until there is room again.
  - **Minimal:** only Add files and the main button (Save all changes, Convert or Analyze). The rest, the BPM range too, is in the
    “…” menu and in the list’s right-click menu.
- **Use for all pages,** at the top of the same group, gives every page the same layout in one go. Library & Tags stays on Classic
  when you choose Top bar there.
- In every layout the main button stays in sight, Cancel appears beside it while something runs, and the shortcuts work.
- **Fixed: at some window sizes Library & Tags could get stuck** showing and hiding its scroll bar and its buttons’ words without
  end.

## v.8.15.0 — 28 December 2026

- **The Player's cover stands in the middle,** with the song's name above the play buttons, all in one line down the page.
- **New: put the cover where you like it.** Drag it sideways and it snaps to the left, the middle or the right. The same
  choice is in Settings → App → Cover on the Player page. At a side the song list has room for about three more songs.
- When the window is too low for a cover in the middle, it goes to the left until there is room again.
- **Edit tags, Big view and Mini player** moved up beside the add buttons. In a narrow window they show only their icons;
  Remove, Clear and Add folder follow when there is still too little room.

## v.8.14.1 — 28 December 2026

- **The mini player opens smoothly:** it fades in while it rises to its place, instead of popping up. (Not with animations
  switched off in Settings.)

## v.8.14.0 — 28 December 2026

- **New: resize the cover on the Player page.** Rest the mouse on it and drag its bottom right corner: the song list below gives
  or takes the room. The size is remembered; a double-click on the corner brings the usual one back. The cover stays clear
  of the play buttons and always leaves room for a few songs and the song's name.
- **The cover is bigger from the start:** it now fills the empty corner beside the play buttons. The list loses nothing.
- **Fixed: quick clicks that did nothing.** On computers where Windows sends every click twice, every second quick click on the
  same button was lost, in the whole app.
- **Fixed: Pause pressed quickly.** A second press that came before the sound had answered the first one did nothing. Now
  every press counts, and the button changes at once.
- **Sidebar:** a page opens as soon as the mouse button goes down, so a quick click while the mouse is already moving on
  is no longer lost.

## v.8.13.4 — 28 December 2026

**Faster** (measured on a Windows PC):
- **Opening a song while the app is closed:** the music starts about a second sooner on a PC with several sound outputs.
  At every start the app asked each output for its preferred format; some drivers take over half a second to answer, and
  the window froze meanwhile. Now only the output that plays is asked. Plugging in headphones no longer causes that pause.
- **The window appears sooner:** Settings is built just after it instead of before, and Windows' graphics check starts
  earlier, in the background.
- **Opening a song while the app is open** (downloaded Windows app): it reaches the app in about 0.06 s instead of 0.3 s.
- **Changing the skin, or light and dark:** 0.2-0.3 s instead of about 0.5 s; with Settings open 0.3 s instead of 0.8 s.
- **Fixed:** the Paste button on the Download page keeps the right size after a change of skin.

## v.8.13.3 — 28 December 2026

- **Fullscreen moves again** (F11 on Windows): the window grows to the whole screen, or returns to its place, while its old look
  goes over into the new one, with no empty moment. F11 again turns it round half-way; clicking, scrolling or typing ends
  the movement at once.
- **Easier to see:** the Tab key's ring on the open page in the sidebar, in Monochrome and in dark Jukebox.
- **Sidebar:** the page you choose no longer gets a grey outline before the sliding box reaches it.
- **Fixed: a rare fault when a background task ends.** Its result could be cleared away a moment too early. The app's own
  update could then say that it failed although it was ready.

(There was no 8.13.2; the number was skipped. Its change to the sidebar is in this version.)

## v.8.13.1 — 28 December 2026

- **Fixed: a flash when you change pages.** Every change passed through an empty page for a moment: black in the dark
  skins, pale in the light ones, and longer when you clicked through quickly. The page you leave now goes over straight into
  the next one, its title too. Clicking, scrolling or typing during the change works at once.
- **The same in the Player**, between the list and the big view.
- **Fullscreen** (F11 on Windows) no longer begins and ends with an empty window; it is simply there.

## v.8.13.0 — 27 December 2026

**Two new skins** (Settings → App → Skin), each with a light and a dark version and its own logo colours:
- **Two-ink print:** a poster in pink and blue ink on cream paper, with printed dots up the sidebar. Dark: the same
  poster on blue paper.
- **Tracker 87:** an 80s home computer with pixel letters and raised square keys. Light is grey and blue; dark is blue,
  white and orange.
- The skin cards now stand four in a row, in Settings and in the setup window.

## v.8.12.0 — 27 December 2026

- **The logo takes the colours of your skin**: in the window, the sidebar, the tray and the taskbar or Dock, as soon as
  you choose a skin. Each of the six has its own. Shortcuts and the program file keep the black and white logo.

## v.8.11.1 — 27 December 2026

- **New logo:** a white waveform with a grey dot on black, in the window, taskbar, tray, Dock and shortcuts.

## v.8.11.0 — 26 December 2026

**Player**
- **A search bar above the list**, always in sight: type part of a title, artist, album or file name, in any order, and
  only the songs that match stay. It says how many ("3 of 9 songs"). Enter plays the first one; Esc or the ✕ shows
  everything again. Ctrl+F jumps to it. Searching never changes the list or what plays next.
- **Small covers beside the titles**, with rounded corners. They are read as you scroll, so a big music folder opens as
  fast as before. A song without a cover shows a quiet square with a note; the playing song's bars move on its cover.
- In the smallest window the list may now shrink to about three songs, so the page still fits without scrolling.
- **Fixed:** after closing the equalizer's sliders, the page could keep a scroll bar although everything fitted.

## v.8.10.0 — 22 December 2026

A full check of the whole app, and the repairs and additions that came out of it. Nothing was taken away.

**Your files are safer**
- **Editing a song keeps everything else in it.** Changing one tag in an MP3 could silently drop others (sort order,
  mood, release date, DJ data). Now every save is read back and compared, and a song that cannot be saved safely is left
  alone with the reason. Several artists or genres stay separate; write them as "A; B".
- **Save to original survives a crash or power cut** at any moment, and closing the app waits until the song is in place.
  If something was interrupted earlier, the app tells you at the next start.
- **Unsaved edits come back** after a crash, and closing offers to save them.
- **Download never touches a file that was already there.** Two different songs with the same name are both kept.
- The list of files the app made can no longer be lost when it is busy for a moment.
- **Convert next to originals leaves the original alone** when the new file would hold less (a video, a second sound track,
  loop points, shorter sound): the result goes beside it and the row says why.
- **Save to original says which file it writes.** For a song you saved before, that is the app's copy in Tagged, not the
  original. A new or cropped cover replaces only the front cover.

**Download**
- **Add links while others download**, cancel one link, and **Continue** what was cancelled or was unfinished when the app
  closed. Links are found in ordinary pasted text. The playlist question comes once for all links.
- **Tidy names and covers** (on by default, a tick on the page): "Artist - Song (Official Video)" becomes a clean artist and title.
- Songs stand under their link in the playlist's order. Videos can be saved as best, up to 1080p or up to 720p.
- A link with more than 200 songs asks first and says how many. **Save a playlist file too** (More options) keeps a playlist's order.
- Sites that only offer picture and sound together now work for audio too. Error messages say what to do; an old yt-dlp is
  mentioned, with an Update button.

**Library & Tags**
- **Fast with thousands of songs selected**, and **Undo / Redo** (Ctrl+Z / Ctrl+Y) for edits.
- **Names → Tidy names…** cleans titles and artists, showing every change first. **Names → Rename files…** names the files
  the app made from their tags (never your own files). Tidy names can also fill in Album artist and number every album.
- **Find** (Ctrl+F) and a chooser: unsaved, failed, no cover, no artist, no album, same title.
- Covers: paste, drop on the picture, crop to square, more picture types. Ctrl+Up / Ctrl+Down go to the next song.
- BPM and key have their own boxes.

**Convert**
- **Tags and covers survive between all file types** (many were lost before).
- **Better sound by default:** MP3 320, AAC 256, Opus 160 kbps instead of about 128. **The files are bigger**; choose a lower
  number if you want them small. 24-bit music stays 24-bit in WAV and AIFF.
- New: **Car or phone (MP3 320)** and **Keep album folders**. Clear messages for a full drive, files over 4 GB and chapters.
- FLAC and WavPack also come out right with the newest FFmpeg.

**BPM & Key**
- **Save to tags** writes BPM and key into the songs, after showing what would change. BPM and key already in a song are shown.
- **Slow songs are recognised much better** (hip-hop and reggaeton were often shown at double speed), and long mixes are heard
  in ten places.
- **Show songs that mix with this**, **Save playlist…**, and results are remembered, so a song is not measured twice.

**Player**
- **No gap between songs**, and with the equalizer flat the sound is passed on untouched.
- **Opens with your last list**, paused where you left it (a switch in Settings turns this off).
- Right-click a song: play next, move, edit tags, show the file. Undo after Remove and Clear. Find (Ctrl+F).
- **Playlists** (`.m3u8`), a **sleep timer**, a mute button, and the keyboard's **media keys** on Windows.

**The whole app**
- **Reinstall and update yt-dlp, ffmpeg and deno** in Settings → Programs and setup. An update can no longer leave a
  program half replaced, and one that does not start is noticed soon after the app opens.
- The window remembers its size and place, and Activity its height. **F1** shows all keyboard shortcuts.
- Cancel answers at once instead of freezing the window. ffmpeg and yt-dlp no longer keep running if the app crashes.
- If the app cannot start, it says why. Activity keeps a log you can open or copy.
- **A damaged program file no longer closes the app** without a word (a fault in Windows itself, now avoided).
- List headers stand over their columns, columns remember their width, and Japanese, Chinese and Korean titles look right.
- "Send to" in the right-click menus of every page. Clearer words in English and Spanish, also about what happens to your
  originals. Nothing in the bottom bar is cut off in a small window, and its dots and colons look like dots and colons.

---

## v.8.9.0 — 21 December 2026

- **Skins: five new looks for the whole app.** Besides the usual **Hi-fi silver** there are now **Monochrome** (black and
  white, typewriter labels), **Tag desk** (Windows of the early 2000s: warm grey, blue outlines, coloured icons, more songs on
  screen), **Playlist 98** (a late-90s music player: green on black, steel keys), **Jukebox** (brushed metal and glossy
  blue) and **Pocket synth** (warm, rounded, a colour per tool). Each has a light and a dark version and its own fonts. Nothing moves: every button
  stays where it was.
- **Pick one in the setup window or in Settings.** The setup window has a new step after the language, and
  Settings → App → Skin shows the same cards, each with a small picture of the app. The whole app changes at once,
  without a restart, and remembers your choice.
- **Hi-fi silver looks the same as before**, with two small repairs: in the dark, the arrow on
  drop-down boxes is easier to see, and the loose line above Activity's Jobs and Log tabs is gone.

---

## v.8.8.2 — 20 December 2026

- **Clearer wording everywhere.** Messages count properly ("1 file", "6 files") instead of "file(s)", in
  English and Spanish. A missing program's row in Settings → Programs now says "Not found. Click Install, or choose
  its file with Browse…" instead of sending you to the page you are already on, and the status bar says "Install it"
  when only one program is missing. When a job finishes, the status bar shows just its result ("Read 12 files")
  instead of the job's name and result side by side.
- **Player: easier to read and use.** The song list gives the Album column room, so album names are no longer cut
  short, and the equalizer's Reset, Add band, Remove band and Standard bands buttons have icons like the app's other
  buttons, so they look clickable.

---

## v.8.8.1 — 20 December 2026

- **Player: the sound output is easy to find.** The output choice is now a key with a speaker and the output's name
  ("Windows default", or the speakers you chose), at the right end of the equalizer row, right under the volume. Click
  it to choose where the Player plays. A chosen output that is unplugged shows "(not connected)"; a very long name ends
  in "…" (point at the key for the whole name). Before, it was only a small speaker icon beside the volume.
- **The app is now called stable:** releases from this one on are normal
  releases, no longer marked "pre-release" on GitHub. Updating works as before.

---

## v.8.8.0 — 20 December 2026

- **Library & Tags: "Save to original".** A new button next to Save selected writes your edits into the songs' own
  files instead of making copies in "Tagged". It works on the selected songs that have edits and always asks first.
  Before changing a file the app checks it has not changed since it was loaded, makes the new version beside it and
  checks it (tags, cover, and that the sound is untouched), then moves the old version to the Recycle Bin (Trash on a
  Mac), so you can get it back from there. If anything goes wrong, the old version is put back. If the Recycle Bin
  cannot be used (some USB sticks and network drives), the old version is kept in the output folder's
  `Originals backup`. Every change is listed in the output folder's `.multitool-changes.jsonl`. The normal Save
  buttons still never touch your originals.
- **Convert: "Convert next to originals".** A new button beside Convert puts each converted file in the same folder
  as its original instead of "Converted". A name already taken there gets " (1)", so nothing is replaced, with one
  exception it asks about first: a file that already has the file type you convert to (an MP3 made smaller as MP3,
  say) is replaced by the re-encoded version, and its old version goes to the Recycle Bin the same safe way as
  "Save to original". A file listed twice in one batch (two of its sound streams) is never replaced.
- **Player: your own equalizer presets.** Set the sliders (and bands) the way you like, click the small "⋯" button
  beside the preset list and choose **Save as preset…**, then type a name. Your presets appear in the list under "Your
  presets", after the built-in ones; choosing one brings back its levels and its own bands (also non-standard ones).
  **Rename** and **Delete** (with a question first) are in the same "⋯" menu. The built-in presets cannot be renamed
  or deleted. Saving under the name of one of your presets replaces it.
- **Player: choose its own sound output.** Click the speaker next to the volume and pick where the Player plays,
  for example the speakers while Windows (and your game) stays on the headphones. "Follow the Windows default" keeps
  the old behaviour. The switch happens at once, at the same place in the song (while paused: at the next Play). If the
  chosen output is unplugged (or another app holds it on its own), the Player uses the Windows default for now and says
  so, and goes back to your choice when it is available again. The choice is remembered.

---

## v.8.7.2 — 20 December 2026

- **Player: shuffle really shuffles.** With shuffle on, Next (on the Player page, the sidebar panel, the mini player
  and the dock) no longer plays the song right after the current one in the list, unless there is no other choice
  (a list of two songs). Songs added while shuffling also land at random places, and songs sent with "Play" from
  another tool play the first one next and mix the rest in, instead of playing in list order.
- **Player: double-clicking a song that is already in the list plays it there.** Opening a song from Explorer (or
  Finder) that the Player already lists now plays that entry instead of adding another copy; the status line says
  "already in the list". Songs of the same selection that are not listed yet are still added after it. Add files, Add
  folder and the right-click "Add to queue" still add every song, as before.

---

## v.8.7.1 — 19 December 2026

- **Player: the volume slider jumps to where you click.** Click anywhere on the volume line (the Player page, the
  sidebar panel, the mini player) and the volume changes there at once; dragging still follows the pointer. Before, a
  click only stepped the volume 10 points toward the click. The clickable strip is also taller now (28 px, the height
  of the transport keys) so you no longer have to hit the thin line exactly.
- **Opening a song from Explorer brings the window forward again.** Double-click a song while the app is minimized
  (or in the tray) and the window pops up, restored to the size it had. Windows was refusing to let the running copy
  come to the front; the copy Explorer starts now gives it permission. New switch in Settings → App: "Bring the window
  forward when I open songs" (on by default). Off: the song still plays and the window stays where it is.
- **A second double-click always plays.** Double-clicking another song in Explorer a second or two after the first
  used to only add it to the queue. Now only songs Explorer opens together (copies started within 0.8 s of each other)
  count as one selection; a separate double-click plays at once.
- **Tests:** 34 downloader tests failed on a computer without yt-dlp installed; they no longer need it. Test helper
  programs start without a console window.

---

## v.8.7.0 — 18 December 2026

- **Add to queue from Explorer's right-click menu (Windows).** Turn on Settings → "Add to queue from the right-click
  menu", then right-click audio files or folders → Show more options → "Add to Audio Multitool queue". They join the
  end of the Player's queue (folders: the audio inside, sorted by name) without interrupting the song playing. Works
  on a selection of up to 100 items, and starts the app if it is closed. On Windows 11 the entry is under "Show more
  options" (or Shift+right-click): the short menu needs a signed app package. Turning the switch off removes it.

- **Downloads start faster on Windows.** Setup now installs yt-dlp's folder build (`yt-dlp_win.zip`, a `yt-dlp`
  folder inside the app's programs folder) instead of the single `yt-dlp.exe`, which unpacks itself on every start.
  One start on the Windows PC: ~2.2 s → ~0.65 s (first start after install ~2.8 → ~2.0 s). An album download starts
  yt-dlp once per track, so this adds up. "Update yt-dlp" still works (it updates the whole folder). An existing
  single-file `yt-dlp.exe` keeps working; to switch, delete `yt-dlp.exe` from the programs folder and click
  Settings → Programs → Run setup again. Mac unchanged.
- **Convert is faster:** no more short test conversion before each file; every check is now made on the finished file
  (sample rate, channels, length). About 140 ms less per MP3 and 110 ms less per FLAC on Windows (30 s song: 645 → 507 ms,
  390 → 280 ms). A cover the format refuses now costs one full conversion before it is redone without the cover.
- **Player:** holding an arrow key on the seek bar no longer starts a new FFmpeg for every step: steps closer than 80 ms
  are merged and the newest wins (30 steps in 1 s: 20 FFmpeg starts → 13). A single click still jumps at once.
- **The window appears sooner:** only the page you see first is built before it shows (the Player when you open songs);
  the other pages follow a moment later, one at a time, and a page you click before then is built at once. When you
  open songs, the other pages wait until the first sound plays, so they never compete with starting playback.

---

## v.8.6.1 — 17 December 2026

**Faster, especially on Windows (speed round).** Starting a helper program (FFmpeg, ffprobe) costs ~50 ms on Windows,
so the app now starts fewer of them. Every check on the results is still made. Times below are medians of 5 runs on the
Windows PC while other work was running, so they swing a lot; the program counts are exact.
- **Convert:** 4 helper-program runs per file instead of 7. The file's details are read once, when it is added, and
  reused while the file is unchanged; the "output is shorter than the original" check reads the result in one run
  instead of two. One 30 s song to MP3: 883 → 637 ms; to FLAC: 659 → 379 ms; a 30 s FLAC to M4A: 1.43 → 1.08 s.
- **Library export:** the window's "what will happen" summary reads several files at once (20 files: 1.74 → 0.62 s).
  One album cover chosen for all songs is prepared once instead of once per song, and each exported file is checked
  in one program run instead of two: 20 songs to Spotify with one cover: 122 → 64 program runs, 5.0 → 3.7 s.
- **Adding folders** (Convert, BPM & Key, Player, Library) finds the songs much faster: 2,000 files 716 → 50 ms.
- **Download: big playlists and albums no longer slow the window down.** The progress bars in the list are now drawn
  instead of being one small widget per row; they look exactly the same in light and dark. Measured on the Windows PC
  (hidden window, busy machine, median of 3): adding 1,250 rows took 29 s (13 to 26 ms a row, getting slower as the list
  grew) and now takes 0.4 s (under 0.6 ms a row); switching to dark with those rows took 5.0 s and now 1.9 s (1.6 s with
  an empty list).
- **Download: running downloads cost the window far less.** yt-dlp reports progress many times a second; each row now
  changes at most 10 times a second (Done, Failed and new songs still show at once). 1,000 progress reports over 4
  downloads used 2.3 s of the window's time, now 0.09 s.
- Not changed: the short test encode Convert makes before each file (it costs ~90 ms per file); dropping it needs your OK.
- **Player, big lists:** a song opened from Explorer/Finder (or another tool's Play) now starts at once; the list is
  updated after the play command, not before. Time to the play command at 2,000 songs: 480-575 ms → under 1 ms
  (300 songs: 70-185 ms → under 1 ms).
- **Player, song changes:** moving to the next song only redraws the two songs (and their folder rows) whose marks
  change: 95 ms → under 1 ms at 2,000 songs.
- **Player, adding songs:** songs added at the end (also the late part of a big selection opened from Explorer) join
  the list without redrawing it, and a full redraw is about 3-4 times quicker (2,000 songs: 450-620 ms → 115-220 ms;
  50 songs added to 2,000: 20 ms → 6-11 ms). Folders, open folders, play marks and order look exactly as before.
- **Player, covers:** big covers are read and shrunk to at most the screen's size on a helper thread; the window
  spends under 6 ms on one (3000 px JPEG: 60-180 ms before, PNG: 140-390 ms). While a cover is decoded the sound
  thread keeps its 5 ms rhythm (before, it could wait as long as the decode). Same for the mini player and the
  sidebar's now-playing panel, which show the same picture.
- **Player, not checked here:** covers on a real screen (compared by numbers only: the same within half a shade),
  and the Mac (GitHub's Mac tests only).
- **Start-up and page switching:** the window is ready sooner and switching pages in the sidebar is about twice as fast.
  Measured on the Windows PC (hidden window, median of 7 starts, before → after): building the window 522 → 380 ms,
  start to first picture 876 → 691 ms, switching pages 10-13 → 4-6 ms. Two hidden helpers (one for keyboard keys and
  double clicks, one for the Mac's "open these files") used to look at every single thing that happened in every part of
  the window; the key helper now watches only the window and the control you are using, and the file helper runs only
  on a Mac, where it is needed. Rows of buttons that wrap onto two lines no longer measure all their buttons again and
  again, and most pages are built in their place instead of being built and then moved (which styled them twice).
- **Opening the app with songs:** the window no longer freezes for a moment while it adds them. The check for FFmpeg and
  the other programs (a moment after start) now looks for them in the background; it used to wait for the songs being
  read. Longest freeze while 300 songs are added (Windows PC, hidden window, 4 runs each): ~130 ms → ~16 ms.
- **While something downloads or works:** the status line at the bottom no longer restyles its text at every progress
  step (over half of the time each step took).
- **settings.json** is no longer written twice at every start when nothing changed.
- **Buttons whose icon changes** (the update panel's button, per step of a download) no longer pile up a redraw for every
  icon they ever showed when the look switches between light and dark.
- **Not checked here:** the speed on a real screen and on the Mac (measured with a hidden window on Windows), and
  double clicks on a computer that sends each click twice (the automatic tests imitate it).
- **Player: Next, Previous and jumping within a song are much quicker on Windows.** To stop the old song, the Player
  used Windows' slow "stop this program and everything it started" command, and its sound engine waited for it. That
  stop now happens on a helper in the background, so the engine's pause went from about 300 ms to about 1 ms, and the
  new song or new place is heard after about 65 ms instead of about 360 ms. Later songs now start about as fast as the
  first one. Closing the app still waits until every old ffmpeg has stopped.
- **Player: rests when nothing is playing.** Stopped or paused, its sound engine no longer wakes up 200 times a
  second: 0 wake-ups and about 0% of a processor core instead of about 2.5-3%. While a song plays nothing changes.
- **Player: the first song starts at once with the equalizer on but flat.** It used to wait for the equalizer's maths library
  (scipy), which takes 1-1.4 s to load on Windows; a flat equalizer does not need it. First sound after pressing Play:
  about 0.1 s instead of about 1.7 s. With a band raised or lowered the first song still waits for it, as before. If you
  move a slider in the first second or so, while the library is still loading, the song plays on and the change is heard
  as soon as it has loaded.
- Player numbers: measured on the Windows PC with a stand-in sound card (no sound), before and after back to back,
  median of several runs. Not checked by ear yet.
- **Switching between light and dark is about 2.7 times faster** and no longer freezes the window for seconds: about
  0.35 s instead of 0.95 s on the Windows PC (hidden test window, fast cores; the same happens when Windows itself
  switches while Appearance is System). The window now repaints once at the end instead of piece by piece.
- The app's style sheet no longer sets the text font on every single part of the window; the font is set once for the
  whole app. While the window is built, Qt now handles 148 font changes instead of 3,078 (start-up a little faster,
  0-40 ms here). Menus, lists and tooltips keep the app's own font after a switch, as before. Nothing looks different
  (every page compared pixel by pixel in light, dark and Spanish).
- **Not checked here (light/dark):** a real Windows or Mac screen (only hidden windows), a switch while a song plays.

## v.8.6.0 — 16 December 2026

**Dark mode.** The new look is "Hi-fi graphite": the same layout in dark greys, with a silver main key and dark words on it.
- **Settings → App → Appearance:** System, Light or Dark. System follows Windows or macOS and changes with it while the
  app runs. The choice switches the whole window at once (no restart) and is remembered. Old settings files keep working
  and start on System.
- The status bar at the bottom gets a thin dim-green top line in the dark look so it does not melt into the window.
- Unsaved cells are a little warmer in the dark look so they show up better.
- The app icon (taskbar, Dock) stays the same in both looks.
- **Not checked here:** the real look on Windows and on a Mac, a switch while a song plays, and the computer's own title
  bar and native dialogs.

## v.8.5.4 — 16 December 2026

Number boxes in Settings are clear and easy to hit, and the sidebar's green dot is gone.
- "Downloads at once" and "Files at once" had tiny up/down arrows. They now show a round **−** button, the number and a
  round **+** button (28 px each). Holding a button keeps counting, the arrow keys and the mouse wheel still work, and
  a button greys out at the lowest or highest value. The saved settings and their ranges did not change.
- The small green dot beside the open page in the left sidebar is gone; the open page keeps its raised panel. It no
  longer overlaps the version number on the Settings entry.
- It is one shared control (`core/stepper.py`), so any future number box looks and works the same.
- **Not checked here:** the look and feel with a real mouse (hidden screenshots and simulated clicks only).

## v.8.5.3 — 16 December 2026

A small tidy-up after the v.8.5.1 review.
- Download page: the red "paste a link first" note goes back to the quiet look as soon as you type or paste a link.
- Docs: a broken link in `docs/look-and-feel.md` fixed.
- **Not checked here:** the note's change in the real window.

## v.8.5.2 — 16 December 2026

Fix for a visual glitch on Windows.
- Switching pages quickly in the left sidebar could leave the entry you had just left with a grey "mouse is on me"
  highlight. The sidebar now clears that highlight whenever a page is chosen and the mouse is not on that entry.
- **Not checked here:** the fix with a real mouse. Only a simulated lost "mouse left"
  message was tested.

## v.8.5.1 — 16 December 2026

A tidy-up after a check of the whole project. Nothing new to learn.
- Every download now includes the licence texts of the libraries it contains (Qt/PySide, scipy, numpy, mutagen,
  PyInstaller, Python), and the build stops if one is missing. (Qt's own third-party notices are not shipped: the Qt
  packages carry them only as very large files.)
- Download page: the "paste a link first" notes now show in red so they're hard to miss.
- A failure setting the Mac menu name is now logged instead of hidden.
- The GitHub checks now run with read-only access.
- Inside: the Player's sizes and font names now come from the one theme file, like the colours. The look is unchanged
  (before and after screenshots are identical).
- Docs: README no longer says the tool pages are untranslated; ARCHITECTURE.md is back to about 300 lines (long parts moved
  to `docs/`); `docs/layout.md` lists the `design/` files.
- **Not checked here:** the Mac menu-name log was only simulated, the red notes were judged by eye, and the Player look
  was compared only in hidden screenshots, not on a real Mac.

---

## v.8.5.0 — 15 December 2026

A complete new look, "Hi-fi silver", on every page and window.
- The app is now light: cool aluminium greys like 80s hi-fi, with black keys for each page's main button. The status
  bar at the bottom is a dark display with green dot-matrix letters, like the display of a cassette deck.
- New fonts made for the app (Schibsted Grotesk; the dot-matrix Doto in the display; Red Hat Mono for times). They
  come with the app, so Windows and the Mac look the same.
- New icons everywhere (Lucide), the same on Windows and the Mac (before, the sidebar used a Windows-only icon font).
- Buttons, text boxes, switches, check boxes, menus, lists and tables have the new look. Disabled buttons are flat and
  grey instead of a dashed outline. The open page in the sidebar has a small green light. Section titles are no longer
  in capitals.
- The app icon is now the display's dark glass with green level bars.
- Drop-down boxes show a small arrow, so they are easy to tell apart from text boxes.
- Player in the new look: square transport keys with new icons and a black play key; Shuffle and Repeat show a green
  icon on a pale green square while they are on; times in Red Hat Mono; Edit tags, Big view and Mini player have
  icons. The playing song's title and its moving level marks are green instead of amber.
- The equalizer's sliders now have fader caps like a mixing desk, with the dB numbers lined up above them.
- The Player panel in the sidebar is now a small dark display like the status bar: cover, title, the time
  ("1:12 / 3:05") in dot-matrix letters, a thin green progress line, the keys and the volume. The mini player
  window has the same dark display look.
- A song without a cover shows a quiet square with a disc icon (the sidebar used a music-note character before).
- Settings, the setup window and the update screens have the new look. "Found", "Not found" and test results show a
  small icon next to the words instead of ✓ and ✗; a program that is missing (or an install that failed) is shown on
  a light red background next to its Install or Try again button. Buttons there have icons (Open, Choose, Browse,
  Install, Check again, Run tests, Check for updates).
- The status bar is the slimmer dark display: a problem shows a warning sign and its words in a warm red, a running
  job shows its percentage, and the Activity button has its icon and is outlined while Activity is open (the ▾ sign is
  gone). In Activity, finished and failed jobs have a check mark or a warning sign.
- The message that pops up when the status bar is off has an icon instead of a dot and keeps short messages on one
  line.
- The window's own buttons (minimize, maximize, close) are a little lower in height; close turns red with a white
  cross under the mouse. The questions the window asks (close with running jobs, restart for an update) use the new
  icons instead of Windows' blue question mark.
- A tool that cannot start now shows a clear red-outlined box saying so, with the technical details below it in an
  even-width font; in the sidebar it has a warning sign.
- Library & Tags, Convert, BPM & Key and Download have the new look: icons on the buttons, each page's buttons in a
  strip at the bottom behind a thin line, and an empty list shows a quiet picture with its hint.
- Library & Tags: the tag editor sits under a thin line instead of in a box, with the field names lined up on the right
  and small boxes for Track, Disc and Year. Where the selected songs differ, a box says "Several values". Only the
  cells you changed are tinted, and the Status column says Unsaved (pencil), Saved (check) or Failed (triangle). Long
  file names lose their middle, so the file type stays readable. The list starts with fewer columns (Album Artist,
  Disc, Explicit and Cover are under Columns…; your own choice is kept).
- Convert: each file's progress is a bar across its row with the percentage readable inside it; done, failed and
  warning rows have an icon. BPM & Key: Camelot codes are bolder square chips. Download: Done and Failed rows have an
  icon, the Play buttons in the list have one too.

## v.8.4.2 — 12 December 2026

- If your settings file is ever damaged (for example cut off by a crash or a full disk), Audio Multitool no longer
  throws it away without a word. It keeps the old file next to the new one as `settings.broken-<date>.json`, starts
  with the standard settings and tells you once, in the bottom bar and in Activity (in Spanish too). If the file
  cannot be read at that moment (another program is using it), it is left alone and changes are not saved during that run.
- The project now has a licence, **GPL-3.0-or-later** (`LICENSE`), with a list of the parts it is built on
  (`THIRD-PARTY-NOTICES.md`). Both files are also inside the packaged app's folder. The code stays public on purpose.

## v.8.4.1 — 12 December 2026

- Fixed: on some computers every click reached the window twice, so a folder row in the Player (and in the other
  lists) opened and shut again at once and could only be opened by clicking many times. A click that arrives twice is
  now counted once.
- Double-clicking a song or a folder row still works on those computers (the repeated clicks confused the
  double-click timing, so the double-click is now rebuilt).

## v.8.4.0 — 11 December 2026

- Audio Multitool now speaks Spanish (Mexico). The first time it starts, a small window asks for the language:
  English or Español (México), each written in its own language. Your computer's language is picked to begin with.
  The rest of setup then shows in the language you chose. Started hidden in the tray? It asks the first time you open
  the window.
- Change the language any time in Settings → App → Language. The new language shows after a restart; Restart now
  closes the app and opens it again for you. Settings → Programs → Run setup again also starts with the language.
- In Spanish so far: the setup window, the whole Settings page (with Updates and Run tests), file error messages
  (disk full, file in use…), "program not found" messages, the sidebar's page names and the window buttons. Buttons
  that come from the system (Yes, No, Close, the right-click menu in text boxes) follow too. The tool pages, Activity
  and the tray menu follow in the lines below.
- "This is the newest version (checked …)" in Settings → Updates no longer shows a zero before a one-digit day.
- Every button now fades its colours when you point at it, like the main buttons already did: the small ▾ next to
  Player in the sidebar, the on/off switches, and the arrows that appear when Activity's tabs don't fit. The "Keep
  individual values" button inside Library & Tags' text boxes is now a proper rounded button that lights up under
  the mouse (before, it never changed).
- Choices shown side by side (like English | Español (México)) leave room for the chosen one's bolder text, so a
  long word is never cut off.
- The Download page is in Spanish too: its buttons, menus, the list's columns and row statuses, the summary line,
  the playlist question, the Download as album window, the SoundCloud artwork window, the plain explanations of
  download problems (private video, sign-in from the browser…) and the tool's tooltip in the sidebar.
- The app icon on a Mac was drawn too big: the dark square filled the whole icon, while macOS leaves an empty
  margin round every icon. It now has the usual margin in the Dock and in the app's icon file (Windows is unchanged).
  Remake the Mac app (`python -m app.shortcut`) to get the new icon file.
- Library & Tags is in Spanish too: the toolbar, the table's columns and statuses, the editor, the cover box, the Save
  and Export buttons, every message and question, the Export for Apple Music / Spotify window (with its preview of
  what will happen) and the tool's tooltip. The Details window (right-click → Details…) and the cover picker used by
  Download as album and the exports are in Spanish as well, and so are the short notes after adding files ("Added 3
  files…", "…is busy"), which Convert and BPM & Key use too. The lines written inside the export report file, the
  genre names (they are written into your files' tags) and the "Sent … to the Player" note stay in English for now.
- In Spanish the editor's cover caption wraps instead of making the page wider than a small window, and a few labels
  are short on purpose ("Artista álbum", "Deshacer", "Borrar metadatos…") so Library & Tags fits a 960 px window
  without sideways scrolling. Which columns you hid is still remembered when you change language.
- Convert is in Spanish too: the buttons, the list and its row statuses, the format choices (rate control, sample rate,
  channels, "Avanzado" options), the hints and problems under them, the Capabilities window's headings, the summary
  lines and the tool's tooltip. The messages from FFmpeg's engine (cover could not be copied, bit depth changed, output
  shorter than the original…) and the "not found / no audio stream" notes are in Spanish for every tool that shows
  them. The format names (MP3, FLAC…) and FFmpeg's own lines stay as they are.
- BPM & Key is in Spanish too ("BPM y tonalidad"): the toolbar and BPM range, the list's columns, every note about how
  sure a result is, the messages, the Details window and the tool's tooltip. Keys read "A menor" / "C mayor" in
  Spanish, and the copied list and the CSV file use the Spanish column names and notes (the file name stays English).
- The Player is in Spanish too ("Reproductor"): the page, the equalizer (its presets read Plano, Más graves, Voz…, the
  limiter question, the notes about bands, the screen-reader names), the mini player, the sidebar's now-playing panel
  and its recent-folders menu, and every message about a song or the sound output that cannot be played. The
  tooltips of the tools in the sidebar are in Spanish for every tool now.
- Activity is in Spanish too: the Trabajos / Registro tabs, each job's state (En curso, Listo, Falló, Cancelado), its
  progress and Cancel buttons, Cancelar todo / Quitar terminados, the bottom bar ("Actividad · 2 en curso", "Listo"),
  the pop-up messages, the question when you close the window with jobs running, the tray menu (Mostrar Audio
  Multitool, Salir), the "Sent … to the Player" notes after Play / Add to queue and the app's "Unexpected error" note.
  That finishes the Spanish translation of every page. Still in English on purpose: the messages of the output-folder
  protection (OutputGuard), the lines written to the technical log, and the lines inside the Library export report.

## v.8.3.2 — 11 December 2026

- Removed the bright outline around the main window on Windows 11. The window keeps its rounded corners and resizing.
- The Windows title bar uses the system's animations when you minimize, maximize, or restore the window.
- Press F11 on Windows for fullscreen. The page fades into place when you enter or leave, and the window returns to
  its previous size when you leave. The fade follows Settings → Animations and the system's reduced-motion setting.

(There was no 8.3.1; the number was skipped. These lines were shown under v.8.4.0 for a while by mistake.)

## v.8.3.0 — 11 December 2026

- The main window now extends to the top edge. On Windows, Minimize, Maximize or Restore, and Close match the app's
  colours. On Mac, the three coloured window buttons stay at the top left.
- Drag the top strip or the app name in the sidebar to move the window. Double-click either to enlarge or restore it.

## v.8.2.0 — 11 December 2026

- Text boxes, drop-down boxes and number boxes now fade their outline when you point at them, like the buttons do.
- Files you add to Library & Tags, Convert, BPM & Key, and new downloads on the Download page, fade into the list
  instead of popping in. When hundreds arrive at once, only the first ones fade and the rest simply appear.
- The Player's list shows three small amber level bars beside the song that is playing (instead of the play triangle).
  They move while it plays and stand still when you pause.
- The play controls (shuffle, previous, play, next, repeat) now sit exactly in the middle, under the cover and title.
  Before, the volume slider pushed them a little to the left.
- Tooltips (the small boxes that appear when you rest the mouse on something) have rounded corners.
- All the movement is off with Settings → Animations or the computer's Reduce motion setting.

## v.8.1.0 — 11 December 2026

- Redesign step 7: a new app icon: amber level bars and a light dot on a dark rounded square (Start menu, taskbar,
  shortcut, window, tray, Mac Dock). At 24 pixels and smaller it shows three thicker bars without the dot so it stays
  readable. It replaces the old disc with a note.
- Redesign step 6: Library & Tags, Convert and BPM & Key share one toolbar layout: Add files… and Add folder… first,
  quiet Remove and Clear, and the page's own tools (Sort by album, Reorder, Columns…, Capabilities, BPM range) on the
  right.
- Library & Tags: the editor's top line says what you are editing ("Editing 2 songs · 1 not saved yet") and holds
  Number tracks, Revert selected edits and Clear all metadata…. Edited rows get an amber edge on the left. Save selected
  and Save all changes stay dimmed until there is something to save (Ctrl+S still tells you "Nothing to save").
- Library & Tags: the fields stand in two tidy columns (Track, Disc and Year share a row), and Genre has a small ▾ list
  of presets beside it. The two Export buttons became one **Export for ▾** (Apple Music or Spotify) beside Play and Send
  to Convert. Comment and Format start hidden in the list (Columns… shows them), so the columns fit without scrolling
  sideways in the usual window size.
- Convert: the format choice is one strip starting with **Convert to**, and the main button says how many files it will
  convert ("Convert 3 files"). Each file shows its own thin progress bar while it converts.
- BPM & Key: Camelot codes show as small outlined tags, tempos the app is unsure of are pale yellow (with their note),
  and the main button says how many songs it will analyze ("Analyze 4 songs").
- Menus and drop-down lists have rounder corners, and the item under the mouse is clearly lit up.
- New animations (off with Settings → Animations or the computer's Reduce motion): a new page fades in and rises
  slightly, the sidebar's highlight slides to the page you pick, menus and drop-down lists fade in as they open, and
  buttons fade their colours when you point at them.

- Redesign step 5: the Download page is simpler. **Paste** now sits inside the corner of the link box, and Audio/Video,
  the format, **More options** and **Download** share one row. **Download as album** moved into the small arrow (▾) on
  the right of the Download button.
- Download → **More options** folds out the playlist choice, **Get SoundCloud artwork…** (it now opens a small window of
  its own) and Update yt-dlp. The app remembers whether More options was open.
- Under the list there is one **Open folder ▾** button (Output folder or Albums folder) instead of two, and Clear list
  sits on the right. Retry failed and Download skipped again still appear only when there is something to retry.

- Redesign step 4: Settings is one tidy column with five groups (Files, Programs, Downloads, App, Advanced). Each
  setting is a row with its name, a short explanation under it and its control on the right, in one frame per group
  instead of a box per setting. On/off settings (Animations, the tray, Start with Windows, online tests) are switches.
- Settings: Programs shows one line, "All four found" or what's missing; click it to see each program, its path,
  Install and Run setup again. It opens by itself when something is missing. "Files created in this output folder" and
  Run tests (under Advanced) also fold out when you click them.
- New setting **Status bar** (Settings → App, on by default). Turn it off to hide the bar at the bottom: messages then
  pop up for four seconds in the bottom-right corner, with an Activity button. Activity also opens and closes with
  Ctrl+J (Cmd+J on a Mac), with the bar on or off. The app remembers the choice.
- Fix: Activity no longer shows a Cancel button next to jobs that have already finished.

- Redesign step 3 adds the current song above Settings on every page except the Player. Click its cover or title to
  open the Player, or use Previous, Play/Pause, Next, seek and volume in place. The panel stays visible when paused.
- Settings shows the app version beside its name. The bottom bar now marks a new status message with a small amber
  dot that fades after four seconds.
- Fix: album covers and covers set in Library & Tags are recognised by their contents, so an unusual picture
  file is no longer misread.

- New look, step 1 of the redesign ("Studio amber"): a warm dark grey with amber instead of teal on blue-black. Amber
  now marks only what matters: the main button of a page, what is playing, progress, and the open page in the sidebar
  (a thin amber bar on its left, on a faint warm shade).
- Buttons come in three clear kinds: the main one (filled amber), normal ones (outlined; the outline gets brighter when
  you point at them) and quiet ones (no outline until you point at them, and no longer dim, so they don't look
  switched off). A button you can't use right now has a dashed outline instead.
- Check boxes show a real check mark that draws in quickly when you tick one, also in the track lists of "Download as
  album" and the export window. No movement with Animations off or the computer's Reduce motion.
- Drop-down lists open as a rounded list with a small amber check beside the current choice.
- Buttons, text boxes, number boxes and drop-down lists are all the same height.
- Selected rows have a quiet grey shade, warnings are pale yellow (amber is the main colour now) and "done" messages
  are green. Keyboard focus rings are light grey everywhere.
- Player: the equalizer row is now one **Equalizer** on/off switch, the preset list and **Adjust bands ›**. Adjust bands
  opens the sliders in a framed panel with the **Limiter** switch, Reset, Add band, Remove band and Standard bands beside
  them (in a row under them when the window is small). The › turns to point down while the sliders are open.
- Player: Edit tags, Big view and Mini player are quiet buttons on the same line as the song title, which now starts at
  the top next to the cover.
- Ready for the next steps: on/off switches for Settings.

---

## v.8.0.0 — 11 December 2026

- Version numbers now work like most programs: v.8.0.0, then v.8.0.1 for a fix, v.8.1.0 for something new. The window
  title and Settings → Updates show the new form.
- Nothing else changes.

---

## V7.75 — 11 December 2026

- Prepares the switch to a new version numbering: from the next update the app counts like most programs
  (8.0.0, 8.0.1, 8.1.0…). This version can already find and install those updates; older copies can't, so they
  update to this one first.

---

## V7.7 — 11 December 2026

- Updates cope better with a shaky internet connection: when the connection to GitHub drops or times out, the app
  quietly tries again twice (after 2 and 5 seconds) before it gives up.
- When it does give up, the message is short and plain, for example "Could not reach github.com (the connection timed
  out)". The technical details are only in Activity → Log. The same goes for installing programs in the setup window.
- The update notes no longer show a box instead of the Mac's Shift symbol.

---

## V7.65 — 11 December 2026

- The mini player has no title bar any more, and its corners are rounded.
- To move it, drag it by any empty spot (the cover and the song's name work too).
- Close it with the **×** in its top-right corner, with Esc, or with Ctrl+Shift+M (Shift+Cmd+M on a Mac).

---

## V7.55 — 11 December 2026

**A mini player.**

- The Player has a new **Mini player** button (next to Big view; shortcut **Ctrl+Shift+M**, **Shift+Cmd+M** on a Mac). It opens
  a small window with the song playing (cover, title, artist), **Previous / Play-Pause / Next**, a seek bar and the
  volume. It stays on top of other windows, also while the main window is minimised or closed to the tray.
- The tray icon's menu has **Mini player** too, so you can open it while the main window is hidden.
- The button with the arrow out of a box (**Show the full window**) brings the main window back on the Player's page
  and closes the mini player. Esc, the same shortcut, or its close button close it; the music keeps playing.
- Keys while the mini player is in front: **Space** play/pause, **Left / Right** 5 seconds back/forward,
  **Ctrl+Left / Ctrl+Right** previous/next song, **Up / Down** volume.
- It opens where you left it last time (if that place is still on a screen; otherwise near the bottom-right corner).
- It is built the first time you open it, so start-up is as fast as before (window up on your PC: 0.64 s before,
  0.63 s after).

---

## V7.45 — 11 December 2026

**The packaged app updates itself.**

- Settings has a new **Updates** group: it shows your version and has **Check for updates**. When a newer version has
  been published, it says so, shows what is new, and offers **Update**.
- **Update** downloads the new version from the app's GitHub releases page, checks it against the checksum GitHub
  lists for it, unpacks it next to the app and starts it once in the background to make sure it works. Progress shows
  in the group and under Activity; **Cancel** stops it and leaves nothing behind. Then the app asks **Restart to finish
  the update?** **Restart now** closes the app, swaps in the new version and opens it; **Later** keeps a
  **Restart now** button in Settings → Updates.
- If anything goes wrong while swapping (for example a virus scanner holds a file), the old version is put back and
  opened again, and the next start says what happened. Your settings, installed programs, music and output folder are
  never touched.
- A few seconds after start-up, at most once a day, the app quietly asks GitHub whether there is a newer version. If
  there is, a small note in the bottom bar says **Update available: …** (click it to go to Settings → Updates).
  Without internet nothing is shown (only a line in Activity → Log).
- If the app sits in a folder it cannot change (for example Program Files), it says so and offers **Open the releases
  page** to download the new version by hand.
- The source version (run from the project folder) is still updated with git; its Updates group only says so.
- Versions before 7.45 have no Update button: update them by hand once (README, "Packaged app").
- Start-up is as fast as before (window up, your PC: packaged 0.71–0.73 s, 7.35 0.69–0.72 s; source 0.87–0.94 s for
  both).

---

## V7.35 — 11 December 2026

- On Windows, Install now downloads ffmpeg from Gyan's GitHub page first: the same file as on gyan.dev (same
  checksum), but much faster. gyan.dev is now the backup, used only if GitHub cannot be reached.

---

## V7.3 — 11 December 2026

**The app installs the programs it needs.** A friend can now use the packaged app on a fresh Windows PC or Apple silicon
Mac without installing anything else first.

- When ffmpeg/ffprobe, yt-dlp or Deno is missing, a **Set up programs** window opens a moment after the app starts. It
  shows which programs are found and has an **Install** button for each missing one, plus **Install all**. If nothing is
  missing, no window appears.
- Install downloads the program from its publisher (yt-dlp and Deno from their GitHub pages; ffmpeg from gyan.dev on
  Windows, or the same file from Gyan's GitHub page when gyan.dev turns the computer away; from Martin Riedl's build
  server on a Mac). It checks the download against the checksum the publisher
  published and makes sure the program starts before keeping it. On a Mac it also checks that ffmpeg is signed by its
  maker. Cancel or any problem leaves nothing behind, and a plain message says what went wrong.
- Installed programs go into the app's own folder, next to its settings (`%APPDATA%\Audio Multitool\programs` on
  Windows, `~/Library/Application Support/Audio Multitool/programs` on a Mac). No admin password is needed and nothing
  else on the computer changes. The app looks for a program in this order: a path you set in Settings, that folder,
  then the programs installed on the computer. **Your own computers keep using the programs they already have.**
- Settings → Programs has an **Install** button next to each missing program and **Run setup again**.
- **Update yt-dlp** also updates a yt-dlp that the app installed.
- Start-up is as fast as before (window up in 0.57–0.61 s on your PC; 0.58 s before).

---

## V7.2 — 10 December 2026

- Fixed a rare crash in the part of the app that receives songs from a second copy (when you open songs while the app
  is already running). It could happen when that part was being closed while a hand-over connection was still being
  cleaned up. GitHub's Mac tests found it; it was not caused by the move to Python 3.15 (it happened on 3.14 too).
  In normal use that part stays open as long as the app, so you are unlikely to have met it.

---

## V7.15 — 10 December 2026

**A ready-to-run app for Windows and Mac**, no Python or setup needed (the programs ffmpeg, yt-dlp and Deno are still
needed, as before). GitHub builds it from every change: Actions → Build apps → Artifacts. Steps to download and start it
are in README.md under "Packaged app".

- Windows: a folder with **Audio Multitool.exe**. Mac: **Audio Multitool.app**. Both start as fast as the version you use
  now (measured on your PC: window up in 0.64 s).
- It uses the same settings, download history and output folder as the version you run from the project folder.
- Start with Windows, "Open with", the tray, one running copy and Update yt-dlp work in it. Only one copy of the app can
  have Start with Windows and "Open with": press Set up (or turn Start with Windows off and on) in the copy you use.
- Settings → Advanced → Run tests is off in the packaged app (it has no test files); GitHub checks every build instead.
- The Mac app is not signed by Apple (that needs a paid developer account): the first time, macOS blocks it and you
  allow it once in System Settings → Privacy & Security → Open Anyway.

**Exact package versions.** Installing the app's Python packages now uses `requirements-lock.txt`, the versions that were
tested together, so a new install can't pick up an untested version. The PC, the Mac and GitHub all use **Python 3.15**
(your PC already does; the Mac needs a new `.venv`, see README.md).

---

## V7.05 — 10 December 2026

New in Settings → **Start and close**:

- **Close button keeps the app running in the tray.** The window's close button (or Alt+F4) hides the window instead of closing the app, so songs you open later play almost at once. Click the tray icon to show the window again; right-click it for **Show** and **Quit**. Quit still asks first if jobs are running. Works on Windows and Mac (menu bar icon there).
- **Start with Windows** (Windows only). The app starts hidden in the tray when you sign in, so even the first song you double-click plays almost at once. Turning it off removes it from Windows' start-up list again. You can also see it in Task Manager → Startup apps.

---

## V6.95 — 10 December 2026

- `startup-times.log` now also shows how long each part of the window took to build (each tool's page, Settings, the style), so a slow cold start shows exactly which part was slow.

---

## V6.9 — 10 December 2026

Faster first start when you double-click a song while the app is closed.

- Double-clicking a song now starts the app with the project's own Python, the same one the desktop shortcut uses. Before, it used a second Python on your PC with its own copy of Qt (the window toolkit, ~0.7 GB). That copy was almost never in Windows' memory, so after the computer had been idle or restarted, Windows had to read it from disk and virus-scan it first.
- When the app opens with a song, it now wakes FFmpeg (the program that decodes your music) straight away in the background, while the window is still being built. On a cold computer, FFmpeg's first start waits for the virus scanner (about 0.7 s here; your FFmpeg is a 190 MB program); before, that wait came after the window appeared, while the Player said "Connecting to the sound output…".
- Each start with a song adds one line to `startup-times.log` (next to the app's settings, last 30 starts), saying how long each step took. If a start is still slow, that line shows which step it was.

---

## V6.8 — 7 December 2026

- The app no longer makes a Windows alert sound each time it opens. The cause was the "Ready" message at the bottom after start-up, which also sends a screen-reader alert; on a PC where any program listens for those (as on yours), Windows plays its alert sound for it. "Ready" is now shown quietly. Real messages, such as errors or a finished job, still send the alert for screen readers.

---

## V6.75 — 7 December 2026

No change to how the app works.

- ARCHITECTURE.md has a short "Start here" summary at the top, so a reader can get oriented without reading all 2,000 lines.

---

## V6.7 — 7 December 2026

No change to how the app works.

- Fixed an automatic test that sometimes failed on Windows only: it deleted a song file at a moment when Windows was still holding it for a second. The test now waits for Windows to let go. This was the main reason the GitHub test runs kept showing red.

---

## V6.65 — 7 December 2026

No change to how the app works.

- Project notes updated.

---

## V6.6 — 7 December 2026

No change to how the app works.

- Project notes updated.

---

## V6.55 — 7 December 2026

No change to how the app works.

- Project notes updated.

---

## V6.5 — 7 December 2026

No change to how the app works.

- The project notes were checked against the app and brought up to date: the newest download features, the test results, and the rule for when finished changes are merged.
- The README now mentions that YouTube playlists download several songs at a time.
- New rule in the project notes: changes that only touch notes and documents are not tested before they are saved.

---

## V6.45 — 7 December 2026

- **Downloads:** pictures saved with **Get artwork** no longer show a **Play** button (or Play / Add to queue in the right-click menu). Before, each saved image in the list had one, and clicking it did nothing useful because a picture cannot be played.

---

## V6.4 — 7 December 2026

YouTube playlists and albums download about twice as fast.

- A YouTube playlist or album is now downloaded several songs at a time, as many as **Settings → Speed → Downloads at once** (3 unless you changed it). A 16-song album took **16 s instead of 31 s** on the Mac.
- The songs are the same as before: the same playlist folder, file names, tags, covers and "3/16" numbers, and the download history still skips songs you already have. Retry failed, Download again and Cancel work as before.
- **Downloads at once** now counts every download in the app together, so pasting several playlists does not start dozens of downloads at the same time.
- Left as before (one song after another): YouTube Mixes (they change every time they are opened), channels, SoundCloud and other sites, and a playlist with two songs of the same title.
- Found while measuring: the yt-dlp program on the Mac was too old for YouTube (every song failed with "Access denied (403)"). It was updated. If YouTube downloads fail, use **More ▾ → Update yt-dlp** first.

---

## V6.3 — 7 December 2026

- Project notes updated. No change to the app.

---

## V6.25 — 7 December 2026

No change to how the app works.

- The speed audit (`PERFORMANCE_AUDIT.md`) now records what the remaining items found. Saving tags is slowest for FLAC files, because the check that proves the music itself was not changed takes 0.1-0.7 s per FLAC file; Convert spends up to 0.7 s per long file checking that the result is complete. Both could be made faster by changing how those checks work, which waits for your decision. Two smaller ideas were measured and dropped because they would not help noticeably.
- The Mac speed measurements were taken again with this version, so later changes can be compared with it.

---

## V6.2 — 7 December 2026

- With a very long list in the Player, adding songs no longer makes the window pause. Adding 10 songs to a list of 2,000 used to freeze the window for about 0.06 s (0.15 s at 5,000 songs); now it takes about 0.004 s (0.009 s). The new songs are added to the list instead of the whole list being drawn again.
- Not changed: filling an empty list with thousands of songs at once (those rows have to be made either way: about 0.07 s for 2,000), and removing songs, which still redraws the list. Measured on the Mac.

---

## V6.1 — 7 December 2026

- The window appears a little sooner: about 0.36 s after the app starts instead of 0.38 s (measured on the Mac), and a song opened with the app starts about 0.02 s sooner too.
- Why: while the window was being built, one part of the Settings page was briefly made into a separate, hidden window of its own. On Windows its Remove button was too. Now they are only shown once they are in the page.
- Also measured, but not changed because it would not help: making the Activity log and the Download tool load later (the time just moved elsewhere). Building the pages you do not see first after the window appears would show it about 0.09 s sooner, but is not done yet: see the notes for the owner.

---

## V6.05 — 7 December 2026

The first song after the app starts begins sooner, especially with the equalizer on.

- The Player now gets its sound engine ready in the background about a second after the window appears (or at once when the app was started to open songs), instead of at the first song. It does not open your speakers or headphones until a song plays, so Bluetooth headphones are not woken up early.
- **App open, first song you play or open:** about 0.13 s (before: 0.2 s with the equalizer off, **0.5 s with it on**). Later songs were already this fast and are unchanged.
- **App closed, opened with a song:** about 0.54 s to the first sound with the equalizer off (before: 0.6 s) and about 0.92 s with it on (before: 0.97 s). With the equalizer on, most of the wait is loading the equalizer's maths; starting that even earlier made the window appear 0.35 s later, so it was not done.
- With the equalizer on, its maths are loaded a second after start-up instead of at the first song, so the app uses about 100 MB more memory from then on even if you never play anything. With the equalizer off, about 10 MB more.
- The window appears just as fast as before. While the engine gets ready the window can pause for up to about 0.02 s once, which you should not notice.
- Opening five songs together still plays one and queues the others in name order. Measured on the Mac; still needs measuring on the Windows PC.

---

## V5.95 — 7 December 2026

Opening a song from Explorer or Finder while the app is already open is faster.

- The song now starts about **0.09 s** after you open it (before: about 0.2 s; the first song after the app started: 0.2 s instead of 0.35 s). Measured on the Mac by starting the app from the command line, as Explorer does on Windows.
- Why: each song Explorer opens starts a small extra copy of the app whose only job is to pass the song to the open window. That copy used to load the whole window toolkit first; now it passes the song straight away and quits after about 0.05 s (before: about 0.18 s).
- Opening five songs together still plays one and queues the other four in name order, without interruptions (checked with the songs started 0 to 300 ms apart, app open and closed).
- Starting the app itself is unchanged (about 0.6 s from start to the first sound on the Mac).
- On a Mac, Finder usually sends songs to the open window without starting a copy at all, so you will notice this most on Windows. It still needs measuring on the Windows PC.

---

## V5.85 — 7 December 2026

- Project notes updated. No change to the app.

---

## V5.8 — 7 December 2026

No change to how the app works.

- Added a speed audit (`PERFORMANCE_AUDIT.md`): how long starting the app, opening songs, each tool's work and playback take on the Mac, and a ranked list of what can still be made faster. The biggest remaining gains are in opening a song while the app is open, and in the first song after the app starts.
- Added the measuring tools used for it (`perf/` folder), so every speed-up can be measured before and after.

---

## V5.75 — 7 December 2026

Songs you open from Finder or Explorer start much sooner.

- **With the app already open**, a song starts about 0.2 s after you open it (before: about 0.7 s). **With the app closed**, about 0.65 s after the app starts (before: about 1.1 s). Measured on the Mac.
- Before, the app waited half a second to collect every song of a selection before playing any. Now the first song plays at once and the others join the queue in name order when they arrive, without interrupting it.
- Two things work a little differently: when you open several songs together, the one that plays first is whichever reaches the app first (the others still follow in name order), and a song you open less than half a second after the previous ones joins the queue instead of playing.

---

## V5.65 — 7 December 2026

- **Fixed:** if the Player could not read a song you opened from Explorer or Finder, every song you opened that way afterwards was ignored until you restarted the app. Now the error is shown and later songs open normally.

---

## V5.6 — 6 December 2026

- Adding a folder in the Player now keeps the subfolders that contain music. Expand each arrow to browse an artist or album, or select a subfolder to remove just its songs from the queue.

---

## V5.5 — 6 December 2026

- Updated the project guide to explain custom EQ bands, the optional limiter and how the controls fit smaller windows. Added the final Windows and Mac test results for the V5.4 playback fix.

---

## V5.4 — 6 December 2026

- On a busy Windows PC, songs opened together in Explorer can reach the Player several seconds apart. The songs that arrive late now join the queue without restarting playback. Once the first group reaches the Player, you can open another song to play it, even while the Player is reading the earlier files.

---

## V5.3 — 7 December 2026

A fix for opening many songs at once from Explorer.

- **Fixed:** when you select several songs in Explorer and open them, Windows starts the app once per song. On a busy or slow computer those can reach the app in parts. Before, a later part interrupted the song that had just started and the order got mixed up. Now songs arriving within two seconds of each other count as one selection: the first plays, and the rest join the queue in name order without interrupting it. (GitHub's Windows check found this.)
- One side effect: if you open another song within two seconds of the last one, it joins the queue instead of playing at once.

---

## V5.2 — 7 December 2026

A few quiet animations where things used to jump.

- **The cover fades** from one song's to the next, instead of blinking empty while the new one is read.
- **Big view and List view** fade in the part that appears.
- **Show / Hide equalizer** opens and closes the sliders smoothly, so the song list slides instead of jumping.
- **Presets, Reset and Standard bands** move the slider handles to their new places instead of making them jump (the sound changes at once; only the drawing moves). A slider you are dragging never moves by itself.
- **Activity** slides open and closed.
- The small **Pause/Play** control at the bottom fades in when a song starts while you are on another page.
- Every animation takes a fifth to a quarter of a second, slows down gently at the end and never bounces. Pressing a button again half-way turns it round from where it is.
- **Settings → Animations → Use animations** switches them all off. They are also off when your computer is set to reduce motion (macOS: Accessibility → Display → Reduce motion; Windows: Accessibility → Visual effects → Animation effects).

---

## V5.1 — 7 December 2026

Audio Multitool can be the app that opens your audio files, instead of VLC.

- **Settings → Open audio files with Audio Multitool → Set up** makes the app a choice in "Open with" for audio files (.mp3, .flac, .wav, .m4a, .ogg, .opus and the other audio types; not videos). Then you pick it once yourself: on Windows, right-click a song → Open with → Choose another app → Audio Multitool → Always; on a Mac, Get Info (⌘I) → Open with → Audio Multitool → Change All…. The README has the steps. Neither system lets an app make itself the default, and the app never changes a default on its own.
- **Opening songs plays them.** A song you open this way plays in the Player at once, and the Player comes to the front. If you open several together, the first plays and the rest queue after it in name order.
- **Only one window.** If the app is already open, the songs go to that window instead of opening a second one. Opening the app again just brings its window forward.
- `run.pyw song.mp3` (and the shortcut with a song) now plays the song in the Player; anything that isn't an audio file still goes to Library & Tags.
- On Windows, **Remove** in the same place takes the app off "Open with" again. If you move the project folder, press Set up again.
- Not checked on a real Windows computer yet: whether Windows' "Open with" list shows the name "Audio Multitool" (rather than "Python") and its icon.

---

## V5.0 — 7 December 2026

The equalizer can have your own bands, and its limiter can be switched off.

- **3 to 20 bands.** Under each slider there is now a box with its frequency. Type a new one (62, 62 Hz, 1.5k, 1500 or 1.5 kHz, from 20 Hz to 20 kHz) and press Enter: the band moves there, keeps its setting, and the sliders sort themselves from low to high again. A frequency the equalizer can't use, or one another band already has, is explained under the sliders and the old one comes back.
- **Add band** adds a band at 0 dB at a free frequency. **Remove** takes away the band you last clicked or typed in (its button says which, for example "Remove 1.5 kHz"). You can have 3 to 20 bands; at the limits the buttons are greyed and say why. These buttons show while the sliders are open. With many bands, the sliders scroll sideways inside the equalizer, so the page doesn't get wider.
- **Standard bands** goes back to the usual ten (31 Hz to 16 kHz), keeping roughly the same shape. **Presets** also work on your own bands: they follow the same curve at your frequencies. On the standard ten they are exactly as before. Reset still puts every slider at 0.
- **No clicks.** Adding, removing or moving a band while a song plays fades the change in over a twentieth of a second, like moving a slider.
- **Limiter.** The **Limiter** box (ticked by default) keeps loud parts from going past the maximum, where they would sound harshly distorted. It works only while the equalizer is on. Unticking it asks first; while it is off, an amber note says "Limiter off: loud parts can distort". Switching it on or off fades over a twentieth of a second, so it doesn't click either.
- If a band is too high for your current sound output (for example 20 kHz on an output running at 44.1 kHz), a note under the sliders says it is switched off there.
- Your bands and the limiter setting are remembered. Your current ten sliders carry over unchanged.

---

## V4.9 — 7 December 2026

The Player has a big "now playing" view.

- **Big view.** Press **Big view** next to Edit tags (or Ctrl+B, ⌘B on a Mac). The cover fills the free space as a large square and grows with the window. The title, artist and album each get their own line in large text. Long names wrap onto a second line and then end in "…"; point at them to read the whole name. The song list, the equalizer and the add/remove buttons are hidden. Play, pause, next, shuffle, repeat, the seek bar, volume, Edit tags and the status line stay. **List view** (or Ctrl+B again) brings everything back.
- **It stays sharp.** The cover is redrawn from the full-size picture every time the window changes size. A song without a cover shows a plain square of the same size.
- **An empty list is not a dead end.** In big view, Add files… and Add folder… stay visible while the list is empty, and dropping songs on the window still works.
- **Remembered.** The Player opens in the view you used last.
- **Fixed:** a song with a very long artist or album name made the Player page wider than a small window, so the list needed scrolling sideways. The line now ends in "…" instead.

---

## V4.8 — 7 December 2026

The ninth and last part of the UI audit: Convert is simpler, BPM & Key says exactly what it copies, and changing the output folder is safer.

- **Convert shows only what applies.** Pick a preset and you see just its settings: FLAC shows sample rate and channels; MP3 adds Rate control and, when you choose one, "Bitrate (kbps)" or "Quality (0 to 9, lower is better)" instead of the vague "Value"; WAV adds bit depth. The encoder, container and extension appear under **Advanced options** only when you choose the Advanced preset, which still offers everything FFmpeg can do.
- **Convert points at a wrong setting.** If a number isn't valid (for example a bitrate of "lots"), the message appears right under the form and the cursor jumps to that box, instead of a pop-up. If FFmpeg could not be found, a **Check FFmpeg again** button appears.
- **BPM & Key says what it will do.** The button reads **Analyze selected (2)** or **Analyze remaining (3)**; **Copy results (12)** and **Save as CSV (12)** show how many results they hold, and a line above them says what is left out ("2 that could not be analyzed are left out"), so a partial list is never mistaken for the whole batch.
- **Changing the output folder is checked and explained.** In Settings, a folder you type is checked first (a whole path, not a file, somewhere the app may write); if it can't be used, a red note says why and the old folder stays. When it changes, a note says that new jobs use it and nothing already made is moved. The list below is now called "Files created in this output folder".
- **Open folder follows your results.** In Download, Convert and BPM & Key, Open folder opens where the files in the list really are, even if you changed the output folder since.
- **Fits Windows too.** GitHub's Windows check showed that Windows' slightly wider text made Convert and BPM & Key too wide for the smallest window; their button rows now wrap like the others.

---

## V4.7 — 7 December 2026

The eighth part of the UI audit: everything fits a small window, and you decide how wide the table columns are.

- **Nothing is cut off on a small window any more.** On the smallest window (960 × 600) the Download page's buttons were squeezed until their words were cut off ("nload as al"). Its controls are now two rows: what to download, then the buttons. **Update yt-dlp** moved into a **More** menu next to Paste. Rows of buttons that can get long now wrap onto a second line instead of being squeezed.
- **Library & Tags fits too.** On a narrow window the editor shows two fields per row instead of three, its buttons sit underneath and wrap, and the page scrolls instead of squeezing the song list or making fields overlap.
- **Player with the equalizer open**: on a small window the page scrolls, and the song list keeps room for about five songs instead of shrinking to nothing.
- **Activity can be made taller.** Drag the line just above it (it shows when you point at it). On a small window it opens smaller so the page keeps its room.
- **Table columns are yours.** Drag any column's edge to make it wider or narrower. Right-click the column titles (or click **Columns…** in Library & Tags) to hide or show columns; the app remembers your choice, and **Reset columns** puts everything back. In Library & Tags, Title, Artist, Album and Album Artist share the free space instead of the last column taking it. Numbers (track, disc, year, BPM, length) line up on the right.
- Not checked here: Windows display scaling (125/150/200%) and macOS scaled resolutions on real screens.

---

## V4.6 — 7 December 2026

The seventh part of the UI audit: the Player and the hand-offs between tools.

- **Fixed: removing a different song from the Player's list no longer blanks "now playing".** Before, the song kept playing but the Player showed "Nothing playing", with no cover, length or seek bar. Removing the song that is playing still stops it, as before.
- **Pause the music from any page.** While a song plays (or is paused), the bar at the bottom of the window shows its title with **Pause / Play** and **Open Player**, so you don't have to go to the Player to stop it. It is hidden on the Player's own page.
- **Edit tags lands on the right song.** In the Player, Edit tags now opens Library & Tags with exactly that song selected, also when it was already in the list.
- **Send to Convert asks about unsaved edits.** Convert works from the files on disk, so if a track has unsaved tag edits you choose **Save edits and send** or **Send saved files** (the line at the bottom then says how many edits were left out). Before, the edits were silently missing from the converted file.

---

## V4.5 — 7 December 2026

The sixth part of the UI audit: clearer editing in Library & Tags, a look ahead before exporting, and covers you can trust.

- **No more "<keep>".** When the selected tracks have different values in a field, the box is now empty and says "Multiple values — unchanged" in grey. Clicking into it or out of it changes nothing. Typing sets that field on all selected tracks; emptying it removes that tag. Changed your mind? The little arrow in the box (**Keep individual values**) puts each track's own value back.
- **You can see what you edited without relying on colour.** A field you changed gets a dot after its name (for example "Title •"), and changed rows say **Unsaved** in the Status column, as well as being amber.
- **"Undo changes" is now "Revert selected edits"**, and its tip says exactly what it forgets (all fields, the cover and Clear all metadata, on the selected tracks).
- **The export window tells you what will happen before you export**: which files are already MP3 (or AAC for Apple) and are copied as they are, keeping their quality ("320 kbps" then only applies to the others), and which extra tags such as lyrics or ReplayGain are not carried over.
- **Spotify's square cover is shown before export.** A cover that isn't square is previewed cropped to the centre, with a note like "Cropped to the centred square (1200 × 1200 of 1600 × 1200)".
- **A picture that can't be used no longer confuses the cover.** Choosing a file that isn't an image (or can't be read) shows a clear message, and the preview keeps showing the cover that is still chosen.
- **Covers in Library & Tags load in the background**, so clicking quickly through songs never shows another song's cover and never freezes the window on a slow drive.
- When an export finishes, the message has **Open export folder** and **Open report**, and the folder name uses your system's own separator.

---

## V4.4 — 6 December 2026

The fifth part of the UI audit: exporting no longer saves anything before you say so.

- **Export for Apple Music / Spotify opens its window first.** Before, clicking Export saved your tag edits straight away, so pressing Cancel in the window still left them saved. Now Cancel really means nothing happened: no file is written and your edits are still waiting to be saved.
- **Only the ticked tracks are saved**, right after you confirm. Tracks you untick in the window keep their unsaved edits.
- **The window tells you.** When a ticked track has unsaved edits, an amber note says they will be saved, and the button reads **Save edits and export**.
- If a file cannot be saved, the app names it and asks whether to export the others, as before.

---

## V4.3 — 6 December 2026

The fourth part of the UI audit: downloading something again does what you first asked for, and never skips.

- **"Again" never skips a song.** Download again (right-click a link), **Retry failed** and **Download skipped again** always download. If the old file is still in the folder, the new one is saved next to it as "Song (1).m4a"; nothing is ever replaced. (A normal Download still skips songs you already have, so checking a playlist for new songs stays quick.)
- **They repeat your original request.** A whole playlist stays a whole playlist, and audio stays audio in the format you picked, even if you changed the Audio/Video switch, the format or the playlist setting since. Before, retrying a playlist link could fetch just one video, in whatever format was selected at that moment.
- **New: Retry failed.** It appears when songs failed, with how many ("Retry failed (2)"), and tries only those again: songs that worked are not downloaded twice (their row says "done in the earlier run"). Right-click a link → **Retry failed songs** does it for one link.
- **"Force download" is now called "Download skipped again"**, shows how many songs it will get, and also covers songs that were skipped because their file was already in the folder.
- Not checked here: real downloads from the internet (the tests use a stand-in for yt-dlp), and Windows on a real PC.

---

## V4.2 — 6 December 2026

The third part of the UI audit: buttons act on what you can see, Cancel no longer hides finished work, and a busy tool says so.

- **Send to Library only sends what the list shows.** In Download and Convert it used to send every file from earlier runs, even after **Clear**. Now it sends the selected rows, or every row in the list, and the button says which: "Send selected to Library (2)" or "Send all to Library (12)". After Clear there is nothing to send, so the button greys out. The same goes for Convert's **Play**.
- **Cancel in Convert keeps what was finished.** Each file is ready the moment it is converted, so after Cancel its row can still be played, sent and shown in Finder/Explorer. The line at the bottom says, for example, "Cancelled: 3 saved, 1 failed, 6 not converted." Files that never started say "Not converted (cancelled)".
- **Convert again picks up where it stopped.** With nothing selected, it skips files already converted with exactly the same settings. Select a file to convert it again anyway; change the format and everything is converted again.
- **A cancelled Apple Music / Spotify export says "cancelled"**, not "failed", and counts the files that were finished and kept.
- **A busy tool says no instead of seeming to accept.** Sending files to Convert or Library & Tags while it is working, or dropping files on it, now shows "Convert is busy. No files were added; try again when it finishes." in the tool you sent from (or at the bottom of the window). Nothing is queued for later. While a tool is busy its **Add files…** and **Add folder…** buttons are greyed out, ⌘O / Ctrl+O explains instead of opening a file window, and Download's **Clear list** waits for the downloads.
- **Adding files says what happened**: added, "already in the list", "could not be used (not audio or video)", or "no audio or video files were found there".
- Not checked here: real drag and drop from Finder or Explorer, and Windows on a real PC.

---

## V4.1 — 6 December 2026

The second part of the UI audit: problems are easier to read and to act on, and "Show in Finder / Explorer" no longer makes things up.

- **Showing a file that is gone no longer creates anything.** Before, double-clicking a file that had been moved or deleted (for example in Settings → Files created by the app) quietly made an empty *folder* with the song's name. Now the app says "“song.mp3” was moved or deleted" and offers **Open containing folder** when that folder still exists. The Open folder buttons work as before.
- **A Details window for every problem.** Right-click a row and choose **Details…**, or select it and press **⌘I** (Mac) / **Ctrl+I** (Windows), in Download, Convert, BPM & Key and Activity (where Enter and double-click work too). It shows the whole message, which you can select and **Copy**, so you no longer need to hover over a cut-off cell. For a browser sign-in problem it has an **Open Settings** button; for a missing program in Activity too.
- **Download says what really happened.** After a run the line at the bottom says, for example, "8 downloaded, 2 failed, 3 skipped (downloaded before)". When nothing could be downloaded it starts with "Nothing downloaded" and is shown in red, never as a success.
- **Download as album explains problems inside its own window.** It used to say "see Activity" while Activity was hidden behind it. Now the reason is shown in the window, with a **Details…** button for the full list.
- **Failed tests in Settings → Advanced** have a **Details…** button showing which tests failed and why, instead of pointing to the log.
- Not done yet: a "Retry failed" button (planned with the download-retry fix in a later part). Not checked here: Finder and Explorer opening for real (the tests record the command instead), screen readers, and Windows on a real PC.

---

## V4.0 — 6 December 2026

This is the first part of the UI audit: easier to read, easier to use with the keyboard, and better for screen readers. Nothing about how files are saved or converted changed.

- **Warnings are readable.** "Done, with a warning" in Convert was dark brown on a dark table (almost invisible); it is now amber. The grey instruction shown in empty lists ("Add songs to play them…") is brighter too.
- **Text boxes and drop-down lists have a clearer outline**, and the percentage inside a Download progress bar can be read (before, white text sat on bright teal).
- **You can see where the keyboard is.** Press **Tab** and the button, list, tick box or text box you are on gets a clear outline. Buttons only get it when you reach them with Tab, so nothing is left outlined after a mouse click, and the app no longer starts with an outlined button.
- **Keys go to the control you are using.** In the Player, **Space** and **Left / Right** still play, pause and skip. But when you have moved onto a button with Tab, Space now presses that button; on a slider (volume, equalizer, seek bar), Left / Right move that slider; on a folder row in the list, they open and close the folder. Before, the Player took those keys away from every control.
- **The Player's seek bar works with the keyboard.** Tab to it, then Left / Right move 5 seconds, Page Up / Page Down 30 seconds, Home goes back to the start. A screen reader says "1:05 of 3:40" instead of a long number.
- **Enter plays the song** you have selected in the Player's list (on a folder row it opens or closes the folder).
- **Activity works with the keyboard.** Opening it with the keyboard puts you inside its list; **Esc** closes it and puts you back where you were. With the mouse nothing moves.
- **Screen readers hear what each control is for**: the folder and program boxes in Settings ("ffmpeg program path", "Browse for ffmpeg"), the speed boxes, the test list, the album and export windows (track lists, Move up/down, cover preview), and each job's own Cancel button ("Cancel job: Convert 12 file(s) to MP3"). When a job finishes or a message appears, screen readers are told once; progress ticks are not announced.
- Not verified here: how this sounds in VoiceOver, NVDA or Narrator, and how it looks on Windows (including 125–200% scaling). Both still need a check on real computers.

---

## V3.9 — 6 December 2026

- Setup now uses a private Python environment on Windows as well as Mac, with the correct double-click launcher and commands for each computer.
- Corrected outdated Player roadmap notes and project instructions, and clarified how output copies, settings and command-line tools work.
- Updated the architecture guide's file list and testing notes so the project is easier to pick up. App features are unchanged.

---

## V3.85 — 6 December 2026

- A browser sign-in failure reported twice by yt-dlp now appears as one failed link, instead of two failed songs.
- When Brave or another browser locks its sign-in data, the error starts with what to do: close the browser completely and retry. It also explains using None for public links or signing in with Firefox instead. Hover over the error to read the full message.

---

## V3.8 — 6 December 2026

- **Add folder…** shows one collapsed row per folder in Library & Tags, Convert, BPM & Key and Player. Click the arrow beside a folder to show or hide its songs. Select the folder row to work with all its songs at once.
- The arrow on the right of **Player** in the sidebar remembers the last five folders you added there. Pick a folder to add its songs to the queue again. The menu is saved between launches.

---

## V3.7 — 6 December 2026

- **The Player copes better when the sound output changes or goes wrong.**
  - If your headphones or speakers are unplugged and the computer has no other sound output, the music **pauses** and keeps its place. The page says what happened; plug something in and press **Play** to carry on from the same spot.
  - If the new output cannot be opened, or stops working while a song plays, the Player first tries to reopen it by itself, without losing your place. Only if that keeps failing does it pause with a message.
  - Bluetooth headphones that take a moment to connect no longer make the sound jump back and forth between outputs.
  - Sound outputs that only take mono sound, 16-bit sound or an unusual sample rate now work too. High-resolution songs (88.2 or 96 kHz) always play at the right speed and pitch.
  - While it connects, the page names the output, for example "Connecting to “AirPods Pro”…".
- **Clearer messages for songs that cannot be played**: "could not be found (moved or deleted)", "is damaged or is not a sound file", "has no sound in it", "the app is not allowed to read it". The next song then plays, as before.
- Pressing **Next** twice quickly now always skips exactly two songs. Before, a song ending at that same moment could skip one more, or mark the wrong song as failed.
- The app's log (Activity → Log) now shows the Player's own notes: which output it plays on and in what format, output changes, and short dropouts when the computer is busy. Before, those notes were lost.
- Checked, with nothing to change: the app still opens just as fast (the sound code loads on the first Play), memory stays flat over long plays, and no ffmpeg is left running after songs end or are skipped.

---

## V3.65 — 6 December 2026

- **New: a live equalizer in the Player.** Under the seek bar there is now a row with **Show equalizer**, **EQ off / EQ on**, a list of presets and **Reset**. **Show equalizer** opens ten sliders (31 Hz up to 16 kHz, each from −12 to +12 dB). Drag them while a song plays and you hear the change right away, without clicks.
  - Presets: Flat, Bass boost, Bass cut, Vocal, Treble boost and Loudness. Moving a slider by hand changes the list to **Custom**; if the sliders match a preset again, its name comes back.
  - **EQ off** plays the song exactly as it is in the file. The sliders turn grey but you can still move them.
  - Loud songs with a big boost do not crackle: the equalizer lowers the level by what it adds, and a soft limiter catches the rest.
  - Up and Down arrow keys move the slider that has focus by 1 dB, Page Up and Page Down by 3 dB. Screen readers say for example "62 Hz, plus 3 dB".
  - Your sliders, the preset and on/off are remembered. On the very first play after you start the app, the song may take about half a second longer to begin while the equalizer loads.
  - The equalizer only changes what comes out of your speakers. Your files are never touched.
- The list of songs gets a little shorter while the sliders are open on a small window (the page still fits a 960×600 window).

---

## V3.55 — 6 December 2026

- **Play buttons in the other pages.** You can now play a song without leaving the page you are on: it goes to the Player (the page does not switch; open the Player to use pause, skip and volume).
  - **Download:** a small **Play** button at the end of each finished song's row, and on a playlist's or album's row to play all of it. Right-click a row for **Play** or **Add to queue**.
  - **Library & Tags:** **Play** button for the selected songs; right-click for **Play** or **Add to queue**. It plays the file as it is saved on disk, and says so if you have edits you have not saved yet.
  - **Convert:** **Play** button (the selected converted files, or all of them), and the same right-click menu. It is greyed out until something has been converted.
  - **BPM & Key:** **Play** button for the selected songs, and the right-click menu.
- **Play** puts the songs right after the one playing and starts the first; **Add to queue** puts them at the end without interrupting.
- If a song was moved or deleted, the page says so in plain words and nothing else happens.

## V3.45 — 6 December 2026

- **New: Player.** A fifth page in the sidebar, after BPM & Key. Add songs (**Add files…**, **Add folder…**, or drop them on the window) and play them: play/pause, previous and next, a seek bar (click or drag; hover to see the time), volume, shuffle and repeat. The song playing shows its cover, title, artist and album, and **Edit tags** opens it in Library & Tags. Videos from the `Videos` folder play too (sound only).
- Keys on the Player page: **Space** plays or pauses, **Left** and **Right** go 5 seconds back or forward, **Ctrl+O** adds files.
- The Player only reads your files; it never changes them. Volume, shuffle and repeat are remembered; the list is not (it starts empty each time).
- A song that cannot be played is named in a plain message and the next one starts. If the sound output goes away, it follows your computer's new output (for example when AirPods go into their case).
- **Settings moved from Ctrl+5 to Ctrl+6** (Cmd+6 on a Mac), because Ctrl+5 now opens the Player.
- Settings → Advanced → Run tests has a new "Player" set.
- At this version, the equalizer was still planned (added in V3.65). Play buttons in the other pages came in V3.55.

## V3.35 — 6 December 2026

- **Fixed on the Mac: SoundCloud artwork could not be downloaded.** The Python used on the Mac has no list of trusted websites of its own, so every secure image download was refused. The app now uses the list that comes with macOS. Security checks stay fully on. Windows was not affected.

## V3.3 — 6 December 2026

- **Keyboard shortcuts** (on a Mac use Cmd instead of Ctrl): **Ctrl+1 … Ctrl+4** switch between Download, Library & Tags, Convert and BPM & Key; **Ctrl+5** opens Settings; **Ctrl+O** adds files in Library & Tags, Convert and BPM & Key; **Ctrl+S** is "Save all changes" in Library & Tags. Hover over a button to see its shortcut.
- Screen readers (VoiceOver, Narrator) now get a name for boxes that have no label of their own, such as the Download format box and the tag fields.
- **The window fits smaller screens.** It opens no bigger than your screen and can be made as small as 960×600, so it works on a 1366×768 laptop. The Settings page now scrolls instead of squeezing its sections together, and the Convert page fits a narrower window.
- The Library "Track" column heading is no longer cut off.
- Lighter buttons such as "Open folder" and "Clear list" now have a faint outline and light up when you point at them, so they no longer look like plain text.
- After **Cancel** on the Download tab, songs that were half-way now say "Cancelled" instead of staying on "Downloading".
- On a Mac, the hint for a missing deno now says `brew install deno` (Windows still shows the winget command). The album folder is shown with the right kind of slash on each computer. Settings → Advanced no longer promises how long the tests take.
- The app's automatic tests now also run on GitHub, on a Windows and a Mac computer, every time a change is pushed.

## V3.2 — 6 December 2026

- **Exports now tell you which tags they leave out.** Apple Music and Spotify exports only carry the usual tags (title, artist, album, track, cover…). Other tags such as lyrics, composer or ReplayGain are not copied into the new format; the export report now lists them for each song, for example "Not carried over: composer, lyrics, ReplayGain".
- **Fixed: songs with ReplayGain tags could not be exported.** They failed with "No decoded audio". They now export normally.
- **New: Settings → Use sign-in from browser.** For videos that need you to be signed in (for example age-restricted YouTube videos), pick the browser you're signed in with: Chrome, Firefox, Edge or Brave (and Safari on a Mac). yt-dlp then uses that browser's sign-in while it downloads. The app stores only the browser's name. If it doesn't work, the message says why in plain words (browser not found, browser still open and locking its data, or on a Mac, Safari needing "Full Disk Access"). Leave it on None to download exactly as before.
- **Clearer message when yt-dlp changes.** If yt-dlp finishes without an error but the app can't tell what it did, the row now says "yt-dlp finished but the app could not understand its output. Try Update yt-dlp." instead of looking empty.
- Error messages from sites that use a curly apostrophe (’) are now recognised and shown in plain words like the others.

## V3.1 — 6 December 2026

- **A full disk or a protected folder no longer stops a whole batch.** If a file can't be written (the drive is full, the app isn't allowed to write there, the file is open in another program, the name is too long, or the drive is read-only), only that file fails, with a plain message naming it. The other files carry on, and files already saved still show as saved.
- **Cancelling a download no longer "loses" finished songs.** Songs that were already finished when you clicked Cancel (or when a download failed half-way) are now listed under Settings → Files created by the app, so the app treats them as its own. The same goes for albums.
- **Old temporary folders are cleaned up.** If the app ever crashed or was force-quit, it could leave hidden `.multitool-…` folders in the output folder. A few seconds after the app starts, it now removes those that are more than a day old, in the background. Folders still in use are never touched.
- **A file changed by another program is no longer replaced.** When you save tags on a file the app made earlier, the app first checks that the file is exactly as it left it. If another program changed it in the meantime, the app saves a new copy in `Tagged` instead of replacing it (the Activity log says so).
- **If the list of files the app created gets damaged, a copy is kept.** The app saves it as `.multitool-manifest.broken-<date and time>.json` in the output folder and starts a new list, and the log explains what happened.
- **Convert warns about damaged sources.** If a converted file comes out shorter than the original says it should be, the file is still saved, but its row says "Output is X s shorter than the original; the source file may be damaged." in amber.
- Convert no longer shows the confusing note "Sample format: s16 → fltp". It still tells you when the bit depth really changes (for example "Bit depth: 24 → 16 bit").
- SoundCloud artwork: a bad image link no longer stops the whole batch, and the app only ever opens web links (http/https) for artwork.

## V3.0 — 6 December 2026

- **New: Force download button** on the Download tab. When a song is skipped because it was downloaded before (for example one you deleted), a **Force download** button appears at the bottom, next to Send to Library. Click it to download those songs again. Only the links that had a skipped song are downloaded again; the button disappears once that's done, and it is greyed out while a download is running.
- Songs still in your Downloads folder are never replaced: they stay as they are and are marked "Skipped (file already exists)".
- The right-click **Download again** on a single link still works.

## V2.9 — 6 December 2026

- **The app now runs on a Mac as well as on Windows.** One set of files for both; the Windows version works exactly as before.
- **Mac start-up:** run `python -m app.shortcut` once and you get **Audio Multitool.app** in the project folder. Double-click it, or drag it to the Dock or the Applications folder. It shows the app's own icon and name. (`python -m app.shortcut --desktop` also puts one on the Desktop.) If the app ever fails to start, its messages are in `~/Library/Logs/Audio Multitool.log`.
- **On a Mac,** "Open folder" and "Show in Finder" open Finder, settings are kept in `~/Library/Application Support/Audio Multitool`, text is sized to look the same as on Windows, and the sidebar icons are drawn by the app (the Windows icon font doesn't exist on a Mac).
- **Cancel now stops everything on a Mac.** Cancelling a download also stops the ffmpeg that yt-dlp had started.
- The app finds ffmpeg, yt-dlp and deno in Homebrew's folders even when it is opened by double-click.
- **Update yt-dlp** now also works when yt-dlp was installed with pip (the usual way on a Mac): it updates through pip. If the app can't tell how yt-dlp was installed, it shows the exact command to run.
- Invisible `._song.mp3` copies that Macs leave on some drives are no longer picked up as songs when you add a folder.
- Where a button or hint mentions a key or program, it names the right one for the computer ("Option" instead of "Alt", "Finder" instead of "Explorer").
- The Ogg Vorbis preset only appears if ffmpeg has the `libvorbis` encoder. Homebrew's ffmpeg doesn't, so on this Mac Ogg Vorbis is simply not offered in Convert (Opus, FLAC, MP3 and the others work).
- Tests: new tests for the Mac-specific parts; the tests no longer need `libvorbis` and no longer fail on the Mac for a Windows-style test path.

## V2.8 — 6 December 2026

- **New section: BPM & Key** (in the sidebar, under Convert). Add songs or a whole folder, or drop them on the window, and each song gets its:
  - **BPM** (tempo), accurate to a tenth of a beat per minute.
  - **Key**, for example "A minor".
  - **Camelot code**, for example "8A": the code DJs use to mix songs that sound good together (same number or one step apart).
- **Works fully offline.** Everything is worked out on your computer; nothing is uploaded anywhere. Your songs are only read, never changed.
- Songs are analyzed as soon as you add them, several at a time (about a second per song). Click a column header to sort, for example by BPM or by Camelot code.
- **When the app isn't sure, it says so.** The Notes column shows, for example, "Could also be 85 BPM" (half or double speed is the most common mix-up with any BPM detector) or "Key unsure, could also be C major", and unsure values are greyed.
- **BPM range** (top right): Automatic, or a range such as 70–140. With a range, every BPM is halved or doubled to fit, like the BPM range setting in DJ software. The list updates at once.
- **Copy results** puts the list on the clipboard to paste into Excel or a document. **Save as CSV** saves it as a spreadsheet file in the `Reports` folder.
- Very long files (DJ mixes) are analyzed for their first 10 minutes, and the Notes column says so.
- Settings → Advanced → Run tests has a new **BPM & Key** test set.
- **Needs one new package, numpy.** Install it once with `python -m pip install -r requirements.txt`. Without it, the rest of the app works and BPM & Key tells you how to install it.

## V2.7 — 5 December 2026

- **New: Settings → Advanced → Run tests.** Runs the app's own automatic tests to check that the tools work on this computer: pick All tools, Download, Library & Tags, Convert, or App and shared parts. Progress shows in the bottom bar and under Activity (where you can also cancel), and the result appears under the button, with any failed tests listed. Tick **Include online tests** to also test a real download. The tests use test sounds in a temporary folder and never touch your settings, music or output folder. Needs `pytest` and `pytest-qt` (in `requirements.txt`).
- Closing the window right after starting no longer asks about a running job when the only one is Convert's quick FFmpeg check.

## V2.6 — 5 December 2026

- **The app opens about twice as fast.** The program versions (ffmpeg, ffprobe, yt-dlp) are no longer checked before the window appears. The Settings page checks them in the background, all at once, the first time you open it ("Checking…" for about a second). The window now appears in about half a second instead of about 1.5 s.

## V2.55 — 5 December 2026

- **New: Open Albums folder** button at the bottom of the Download tab, next to Open folder. It opens the `Albums` folder where Download as album saves its albums (and makes the folder if it isn't there yet).

## V2.5 — 5 December 2026

- **Export for Apple Music / Export for Spotify now save first, then ask.** Clicking either button:
  1. **Saves your changes** to the files being exported (no more "save first" step). If a file can't be saved, you're told which one, and you can export the others or stop.
  2. Opens a window, like the one for Download as album, where you **name the export** (it suggests the album the songs share, or the song's title for a single song), **choose an optional cover** embedded in every exported song, **tick or untick tracks**, and **Mark as Explicit**.
- **Every export gets its own new folder** in `Apple Export` (.m4a) or `Spotify Export` (.mp3), named after what you typed, even for a single song. Exporting with the same name again makes `Name (1)`, `Name (2)` and so on; nothing already there is touched. If nothing could be exported, no empty folder is left behind.
- Songs with no Album tag get the export's name as their album; a filled-in Album tag is kept.
- **"Mark as Explicit" moved** from the bottom of the Library & Tags tab into this window. It remembers your last choice.
- Popup windows now use the app's dark background instead of plain black.

## V2.4 — 5 December 2026

- **New: Download as album** (Download tab, next to Download). Paste a SoundCloud set, a YouTube playlist, several single links, or a mix, and click **Download as album**. A window lists every track it found:
  - **Choose the tracks** (tick or untick) and **their order** (drag them, or Move up / Move down). The number in front of each ticked track is its place in the album.
  - **Name the album.** The set's or playlist's title is filled in for you. The name is also the album's folder name.
  - **Album cover (optional):** a JPEG, PNG, WebP or other image, embedded in every song. Without one, each song keeps its own artwork from the site.
- Albums are saved in a new **Albums** folder in the output folder (made the first time), one folder per album. Songs are named `01 - Artist - Title` in album order and tagged with the album name, the track number (for example 3/12) and the album artist (the artist, or "Various Artists" when the songs are by different artists), so they show up as one album in Apple Music, Spotify and other players.
- An album always downloads every track you ticked, even ones in your download history, so it has no gaps. Files already in the album's folder are never replaced.
- Album tags are written the same safe way as in Library & Tags: on a copy, checked (tags as asked, one cover, audio unchanged), then swapped in. If tagging a song fails, the song is still kept and the row says why.

## V2.3 — 5 December 2026

**Everything is faster: the app now works on several files (and links) at the same time.** Measured on 36 test files (12 songs × MP3/FLAC/WAV, 90 s each): from 50 s to 11 s overall.

| Task | Before | Now |
|---|---|---|
| Save tags (36 files) | 5.3 s | 1.1 s |
| Export for Apple Music (12 FLAC) | 25.3 s | 5.7 s |
| Export for Spotify (12 FLAC) | 10.3 s | 2.3 s |
| Convert to MP3 (12 FLAC) | 7.1 s | 1.6 s |
| Add files to Convert (36 files) | 1.7 s | 0.35 s |

- **Download:** up to 3 links download at the same time. Songs sent in pieces (SoundCloud, many YouTube formats) now download 4 pieces at once. SoundCloud artwork for a set downloads up to 6 images at once.
- **Library & Tags / Convert:** saving, Apple Music and Spotify exports, converting and reading files all handle several files at once.
- **Nothing is skipped to get there.** Every file still gets every check (audio unchanged after tagging, full length after export, tags and cover as asked). Results, reports and file names come out exactly as before, in list order: if two files would get the same name, the first one in the list still gets the plain name. One failing file still never stops the others, and Cancel still stops everything at once.
- **New in Settings → Speed:** *Files at once* (Automatic = half your processor threads, 2 to 8) and *Downloads at once* (default 3; lower it if a site starts refusing downloads).
- **Fixed: Download tab could get stuck** with the Download button greyed out when a job ended immediately (for example when yt-dlp was missing).
- **Fixed: rare "Refusing to write outside the output folder" error.** Windows sometimes reports a busy folder under its long name (`\\?\C:\…`); the app now treats both names as the same folder.
- **Fixed: Cancel while saving tags forgot the files already saved**, so saving them again made a second copy. They now point at their saved copies.
- Large WAV/AIFF files load faster: only their tag chunks are read, not the whole file.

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
