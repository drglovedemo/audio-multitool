# The tools in detail (section 8)

> Moved out of ARCHITECTURE.md on 10 December 2026 to keep that file short. Section numbers are the old ones;
> the map of which file holds which section is at the end of ARCHITECTURE.md.

## 8. The tools (`tools/`)

Every tool package has `tool.py` (the `ToolSpec`), `logic.py` (work, no Qt), `ui.py` (the page
widget, constructed with `Context`) and `tests/`. Download, Library & Tags, Convert and BPM & Key
also have `cli.py` + `__main__.py`; the Player is GUI-only and has extra sound/EQ modules.

A tool page can implement:
- `accept_files(paths) -> str | None`: receives "Send to" and drag-and-drop; returns None when it takes the files, or
  `busy_note(...)` while busy (V4.2). Library, Convert and BPM & Key also grey out Add files…/Add folder… while busy, and
  Ctrl+O then says so instead of opening a file picker.
- `can_close() -> bool`: asked before the window closes.
- `warm_up()` (V6.05): get ready for the first use once the window is up (`MainWindow.warm_up`, section 5). Must return at
  once: slow work goes to a thread. Only the Player has one.

### 8.1 Download (`tools/downloader`)

**Settings section `downloader`:** `mode` (audio/video), `format` (audio rule), `audio_quality` (of an MP3), `video_format` (mp4/mkv),
`playlist` (ask / just the video / whole playlist), `video_quality` (best, 2160 … 360), `archives_imported`,
`playlist_file` (off).

**Formats (v.8.38.0).** `AUDIO_RULES`: `m4a_else_mp3` (Automatic, the usual one), `mp3` (`MP3_QUALITY`), `m4a`, `wav`, `flac`, `opus`, `original`;
`VIDEO_FORMATS`: `mp4`, `mkv`. yt-dlp leaves sound that has the format already as it is, so a quality only counts where it converts.
- **MP4 up to 1080 lines** prefers H.264 (`quality_args`: `res`, `fps`, then `vcodec:h264`); yt-dlp's own order gave AV1. Above that YouTube has no H.264.
- **WAV:** yt-dlp cannot embed a cover and would drop the song, so the picture is left beside it and `tidy.add_cover` puts it in, on a checked copy.
- **Another format is no repeat:** `copy_history(without=)` leaves out songs whose files are all of another format (`Earlier.only_other`: by the id in
  the link, or by the link itself when it is the song). Songs of a SoundCloud set cannot be told that way (their id is in no link) and are skipped as before.
- `suffixes(request)`: the endings a format can have; `original` can be any, so for it every file counts.
Tried with real downloads, 30 December 2026: all seven from YouTube, WAV, Opus and MP3 320 from SoundCloud, both video formats.

**Download history (archives):** `download-archive.txt` and `video-archive.txt` next to
settings.json. yt-dlp skips anything listed (`--download-archive`). On first run the old
YouTube/SoundCloud downloaders' archives are merged in (read-only). A normal Download skips songs in the history and
songs whose file is already in the folder (both count as `Result.skipped`; see "Saving a finished song").

**The "again" buttons (V4.3, UX-10; the rule: an "again" download never skips).** The page keeps each link's
`Request` (`requests[index]`) and `Result` (`results[index]`), so these reuse exactly what was first asked for (audio or
video, format, whole playlist or one video), whatever the controls say now:
- Right-click → **Download again (even if downloaded before)** = `logic.again(request)`: the whole link again.
- **Retry failed (N)** (links in `failed_links`) and **Download skipped again (N)** (links in `skipped_links`; was "Force
  download" until V4.2) = `logic.retry(request, result)`: the same, but leaving out the songs that run finished
  (`Request.done`, yt-dlp archive names "youtube <id>" taken from `Item.archive_id`). Right-click → **Retry failed songs**
  does it for one link. The buttons show only while there is something to do, greyed out while downloads run
  (`_update_force_button`).
- An "again" request has `use_history=False` and **`new_copy=True`**: a song whose file is still there is saved next to it as
  "name (1).ext". A retry's `done` list is written to `<workspace>/finished-before.txt` and passed as `--download-archive`
  (never the long-term history); its archive lines are counted as `Result.already` ("done in the earlier run"), not as
  skipped (`OutputParser(done=…)`). What an "again" download saves is added to the history too (v.8.10.0).

- **Continue cancelled (N)** (v.8.10.0; links in `unfinished_links`): Cancel raises `Stopped`, a `Cancelled` that carries the
  `Result` so far (parts of a playlist are merged, an album fills `missing`). The page counts those songs, and
  `logic.proceed(request, result)` asks for the rest: the same request, history included, with the saved songs in `done`.

**Adding links while others download (`run.py`, v.8.10.0).** `Run` is a list of links that grows: one Job works through it, at
most `download_workers()` at a time. While it runs the main button reads **Add** and is enabled when the box holds a link;
`_run` calls `Run.add`, or starts a second job in `_job_finished` when the last link had just ended. A link that is already
under way (`logic.asked_for`) is not added twice. A problem in one link never stops the others. Right-click → **Cancel this
link**: `Run.drop` for one that waits, else its own `LinkToken`, which the job's token also stops.

**Links that were not finished (`unfinished.py`, v.8.10.0).** `unfinished-downloads.json` next to settings.json holds what was
asked for (links, choices, archive names of the saved songs) of every link that runs, waits or was cancelled; written on a
helper thread at most once a second and when the app closes, removed when nothing is left or the list is cleared. The page
reads it when it is first shown and offers **Continue** / **Forget them** in a `notice.Notice` above the list; nothing starts by
itself. An album's chosen cover is not kept (the message says so); artwork is not remembered. A file that is in use when it
should be read is read again a second later, and is neither written over nor removed until then.

**Very many songs (`large.py`, v.8.10.0).** Before a YouTube playlist or channel or a SoundCloud profile or set starts, a job
counts its songs (yt-dlp's quick list; songs in the history do not count; it stops at 1,000). Links with more than 200 are
asked about in one question: all, only the other links, or Cancel, which puts the links back into the box. Songs, videos and
other sites start at once. A link that cannot be counted downloads without a question. It is a second question after "just the
video or the whole playlist?", because only that answer says what to count; "again" and Continue never ask.

**Playlist file (v.8.10.0).** More options → **Save a playlist file (.m3u8) too** (off): when a link that is a playlist ends,
`publish.save_playlist` writes its songs in order, also those an earlier download saved, to "Playlists" (`core/playlist.py`,
through the guard, never over another file). A problem with it shows in the summary line and never costs a song. Not for a link
that was cancelled, nor for Download as album.

**An old yt-dlp (v.8.10.0).** After a failure an update may solve (`logic.update_may_help`), `programs.seen_version` (or, when none
is noted, one quiet job) tells yt-dlp's age; from `OLD_DAYS` a second `Notice` offers Update yt-dlp, which refuses while
downloads run.

**Saving a finished song (`publish.py`, v.8.10.0).** yt-dlp never sees the real folder: after "has already been downloaded"
it still writes tags and the cover into the file it found (another song of that name, or one corrected by hand). Every run
gets an empty `<workspace>/finished`, with one folder per song in front of the template (`SONG_FOLDER`, so equal names never
meet there either). At `MT_FILE` (yt-dlp is done with that file) `Publisher.save` puts the song into the real folder with
`guard.finalize`, before the next song: Cancel or a crash loses nothing that was finished. When the name is taken:
- **the same song** (same link, when the link contains the song's id; or the same sound, `media.audio_fingerprint`; a video:
  the same bytes): the file there stays exactly as it is, the new download is dropped, "Skipped (file already exists)";
- **another song** (also when in doubt), or an "again" download: saved as "name (1).ext".

One lock covers "is the name free? save it", so links and playlist parts running together cannot collide. A song that cannot
be saved has failed (`NOT_SAVED`), never "Done". **The history** works on a copy (`<workspace>/history.txt`,
`copy_history`): yt-dlp marks songs in the copy, and `add_to_history` adds a song to the real file only once its own file
exists. Price: when the history is missing, songs already in the folder are downloaded once more, then dropped and
remembered. **Albums** use the same path (without the history); a reused album folder keeps its songs untouched, and a track
that is there already under its number is not even downloaded (`_in_album`). Only files saved by this run get album tags.
**Tidy names and covers (`tidy.py`, v.8.10.0; More options, on at first; `Request.tidy`/`Album.tidy`, CLI `--no-tidy`).** Songs
only, on a copy in the temp folder before `Publisher.save`; every tag is read back and the sound compared, and any problem leaves
the song as it came. Only what is certain: the artist comes out of "Artist - Title" when the channel (or the site's artist) has that
name; brackets go only when every word in them is advertising ("Official Video", "HD", "Lyrics"), so remix, live, feat. and
remaster stay; a release date the site gives replaces the upload date; a 16:9 cover is cropped to its middle square only for
YouTube videos in the Music category. An album's chosen cover is left alone. A song saved earlier under its untidied name is still
recognised (`save(untidied=)`).

**Album retry (v.8.10.0):** `Result.missing` holds the numbers of the tracks that did not make it; Retry failed (button and
right-click) runs `retry_album(album, result)`: the same album with `Album.only`, so numbers and total stay. The page keeps the
`Album` in `requests` like a `Request`; `ui.fetch` runs either. Cancel still tags the songs that were finished (tagging never
gets the cancel token). A retry reads the album artist from the whole folder, but does not change the songs already there.
Tests: `test_publish.py`.

**`logic.py`:**
- `parse_urls(text)` = `core.links.find(text).urls`: links are found in ordinary text, one video counts once. Lines without a
  link stay in the box and are counted in the message (`_take_links`).
- `is_video_in_playlist(url)`: `watch?v=X&list=Y` links → the UI asks "just this video or the
  whole playlist?", once for all of them (`_playlist_choices`), or for each.
- `Request` (url, mode, audio_rule, playlist, thumbnail, use_history, folder, template, `new_copy`, `done`; V4.3; `quality`).
  `again(request, done=)`, `retry(request, result)`, `finished_songs(result)`: see "The again buttons" above.
- `build_command(request, home, temp)`: yt-dlp args. Key choices:
  - `AUDIO_RULES['m4a_else_mp3']`: best M4A audio if available, else MP3 V0. Every rule ends in `/b` (v.8.10.0): sites that
    only offer picture and sound together work too; the AAC of an MP4 is taken out as M4A, not re-encoded. `original` turns WAV/AIFF
    into FLAC (lossless): yt-dlp cannot embed a cover in them and dropped the finished song.
  - `_ytdlp()` starts every yt-dlp command (downloads, listing, artwork): `--ignore-config`, so a personal `yt-dlp.conf`
    never changes how the app downloads, and the sign-in from Settings (v.8.10.0: for listing and artwork too).
  - `VIDEO_FORMATS`: MP4 is MP4 video + M4A audio. `VIDEO_QUALITY` (v.8.10.0) adds `-S lang,res:1080` and so on: the largest picture up to
    that size, else the smallest there is; `lang` first keeps the original language.
  - Output template "playlist/artist or uploader - title.ext" (`AUDIO_TEMPLATE`; playlists get a subfolder). Artist, title
    and playlist are cut at 80, 140 and 150 characters: a name over 255 fails (v.8.10.0). No artist or uploader: "title.ext".
  - `--no-overwrites --no-post-overwrites`, `-P home:<workspace>/finished -P temp:<workspace>`,
    `--concurrent-fragments 4`, `--embed-metadata`, thumbnail embedded as JPG,
    `--ffmpeg-location`. (Measured V6.4: `--concurrent-fragments` changes nothing for YouTube audio, 28 s with 1 or 4.)
  - `items=` (V6.4): `--playlist-items <part>` for one part of a playlist (below).
  - Machine-readable output via `--print` / `--progress-template` with prefixes:
    `MT_ITEM` (an item starts), `MT_PROGRESS`, `MT_PP` (post-processing), `MT_FILE` (final path).
    `_in_order` (v.8.10.0) handles the lines of both outputs one by one in the order they came: yt-dlp goes on while a song is
    being saved, and an error it reports meanwhile belongs to a later one.
  - `--match-filters !is_live` (v.8.10.0): a stream that is on now is not downloaded (it may never end); its row says why.
  - `--cookies-from-browser <name>` only when Settings has a browser (`cookies_browser()`, which
    ignores names not in `system.COOKIE_BROWSERS`). yt-dlp reads the cookies itself.
- `Earlier` (`publish.py`, v.8.10.0) finds a skipped song's file in the app's list of created files (by the id in its link, or by
  the link when only one file came from it). It goes into `Item.there`, never `Item.file` (`finished_songs` relies on that);
  the row then has File, Play and Show in Explorer.
- `OutputParser`: turns those lines into `Item` updates (title, status, %, speed, ETA, file),
  recognizes "already in archive" / "already downloaded" messages, and maps known errors
  (private, members-only, bot check, age-restricted, DRM, geo-blocked, 403/404…) to friendly text (`ERRORS`: patterns
  tried in order, without the "[site] id:" in front and without links). Those a sign-in can solve name the setting, so
  Details offers Open Settings (v.8.10.0).
  `friendly_error` turns typographic apostrophes (’ ‘ ʼ) into `'` before matching. Sign-in
  problems (`COOKIE_ERRORS`: browser data not found, database locked, Safari needing Full Disk
  Access on macOS, encrypted data) are checked first, also on non-`ERROR:` lines (Safari's
  PermissionError). Every logged line passes `hide_cookies` (a `Cookie:`/`Set-Cookie:` value
  becomes `[hidden]`), so sign-in data never reaches the log.
  V3.85: repeated browser errors with the same friendly message and no current track create
  only one failed row/error; raw lines are still logged. Errors on separate current tracks
  still count separately. The locked-data message leads with closing the browser, mentions
  Windows background processes, and offers None for public links or Firefox for sign-in.
  This does not unlock the database or silently retry without the chosen sign-in.
- **A playlist in parts at the same time (V6.4).** `download` first asks `_split_plan`: only when `split_candidate`
  (a YouTube link with one `list=` starting with `SPLIT_LISTS` = `PL` (playlists) or `OLAK5uy_` (albums); a song link
  inside one only with `PLAYLIST_ALL`; never `PLAYLIST_VIDEO`, Mixes `RD…` (they change each time), channels, SoundCloud
  or other sites) and "Downloads at the same time" is 2 or more, it lists the playlist (`list_tracks`, ~1 s) and `split_parts`
  makes W = min(Downloads at the same time, songs) parts `k::W` (part k: songs k, k+W, k+2W…; yt-dlp's own `--playlist-items`
  slices, so every song is in exactly one part whatever the count). No split (one go, exactly as before) for fewer
  than 2 songs, any listing error (logged), or two songs with the same title (casefolded): in one go they are
  saved in the playlist's order ("name", "name (1)"). Each part is one `_download_part` (the old body of `download`: its own temp workspace, own
  `OutputParser` and `Result`, own archive copy, own `Publisher`); `download`
  runs them with `run_all`, merges the Results (items, files, errors, skipped, already, first non-zero exit code) and
  raises `Stopped` (or the first other error) after all parts stopped. **Every part sees the whole playlist**, so
  yt-dlp itself names the playlist folder, and tags and numbers are the same as in one go (checked on a real 16-song
  album: identical names, tags, covers and audio fingerprints; 31.1 s → 15.6 s with 3 parts). `ITEM_PRINT` carries
  `playlist_count` and `Item.n_entries` prefers it: with `--playlist-items`, yt-dlp's `n_entries` counts only the part.
  Several yt-dlp share `download-archive.txt` (yt-dlp locks it for each line it adds).
- **`SLOTS` (V6.4):** at most `download_workers()` yt-dlp downloads (and listings for a split) run at once in the whole
  app (`_Slots.use(cancel)`, a condition variable; the limit is read at every start; Cancel while waiting raises
  `Cancelled`). Needed because links already run `download_workers()` at a time on the page and each can now have
  parts. Only a running yt-dlp holds a slot (never a thread waiting for its parts), so it cannot deadlock. Tests:
  `tools/downloader/tests/test_parts.py` (removing the cap fails them: 4 ran at once with a limit of 2).
- If yt-dlp exits 0 but there is no `MT_FILE`, no recognised skip and no error, `download` adds
  `UNREADABLE` ("yt-dlp finished but the app could not understand its output. Try Update yt-dlp."):
  yt-dlp's output format has probably changed.
- `download(request, guard, on_update, log, cancel) → Result`: runs yt-dlp via `proc.stream`
  in a workspace and saves every finished song at once (`Publisher`, above); albums use `download` per track.
- Update yt-dlp (v.8.10.0): `Context.update_program` first, the app's own installer (`docs/packaging.md` 3.1). Only for a
  path the user set in Settings, or a system without downloads, `update_ytdlp()`: `yt-dlp -U` on a spare copy beside it,
  which must start before it takes the old one's place in one step (a folder build updates itself in place and cannot be
  cancelled), with a pip-update fallback when the executable's shebang
  identifies its Python; otherwise a plain message gives the manual update command (see section 15).
- **SoundCloud artwork** (`artwork`, `best_artwork`, `artwork_candidates`, `fetch`): reads
  track/set/profile info with yt-dlp (works even for DRM tracks), downloads the largest
  cover (`original` first), up to 6 at once, saved in order into `Artwork`. A cover shared by a
  set is named after the set. `fetch` only opens `http`/`https` links (`ValueError` otherwise);
  `best_artwork` skips a link that raises `OSError` or `ValueError` and tries the next one.
- **Download as album** (`list_tracks`, `list_album`, `album_tracks`, `Album`, `AlbumTrack`,
  `download_album`, `tag_album_file`, `album_cover`): lists the tracks behind one or more
  links without downloading, then (after the user picks tracks, order, name and cover in
  `AlbumDialog`) downloads them into `Albums/<name>` (an **existing folder of that name is reused**, as the
  album window says: new songs are added, songs already there are left untouched) as
  `01 - Artist - Title.ext`, several at a time, ignoring the history, then tags each song
  (album, track n/total, album artist = the shared artist or "Various Artists", cover)
  on a copy, verifies, and swaps it in. **Names (v.8.10.0):** SoundCloud lists a set's tracks after the fifth only as numbers;
  those show as "Track 6 (reading its name…)" (`AlbumTrack.named` False) and `read_names` fills them in while the window is
  open, without holding up Download album.

**Run summary and Details (V4.1, UX-09):** `logic.run_summary(saved, skipped, failed, artwork=, unfinished=)` is the line
shown when a run ends ("8 downloaded, 2 failed, 3 skipped (downloaded before)."; "Nothing downloaded: 2 failed." when nothing
was saved, then drawn in the error colour by `_say`; cancelled links are counted as "not finished"). The tab counts per run
(`run_links`, `run_done`, `run_counts`, filled in `_on_url_done`). Right-click → **Details…** or ⌘I/Ctrl+I on a row
(`show_row_details`) shows every cell in full, the link and the saved file; when the text names `BROWSER_SETTING`
(`logic.is_sign_in_problem`) it offers **Open Settings** (`bus.show_tool('settings')`). Sign-in data is already hidden
from the log lines a job keeps (`hide_cookies` runs before `job.log`). The album window shows a failed listing's error
itself (not "see Activity", which is behind it) and has a **Details…** button (`show_problem_details`) listing every
problem and the reading job's log lines; a Details window opened from it is its child, so it appears on top.

**Open folder (V4.8, UX-17)** opens the folder of the newest download in the list (where it really went), else the current
Downloads/Videos folder.

**`ui.py` (`DownloaderTab`, layout since redesign step 5, v.8.1.0):** the link box (`LinkBox`, a QPlainTextEdit with
**Paste** inside its top-right corner; the viewport stops short of it). One `FlowRow` under it: Audio|Video, the format
list, the quiet **More options ›** (`FoldButton`), then after `add_stretch()` Cancel (while running) and the main
**Download** with its ▾ (`widgets.SplitButton`; the ▾ menu holds **Download as album**, `album_action`). In a narrow
window the row wraps; Download stays on the right. **More options** folds out a `panel` (opens by height, 200 ms, via
`set_more_open`; open/closed is remembered as `more_open` in the downloader's settings section): the playlist list,
**Get SoundCloud artwork…** (opens `artwork_ui.ArtworkDialog`, a small window built on first use with the link box, Open
folder (Artwork) and Get artwork; it closes once the artwork job starts, or shows why not) and Update yt-dlp. Under the
list one `FlowRow`: **Open folder ▾** (`widgets.MenuButton`, opens upwards: Output folder = `open_results_folder`, Albums
folder = `open_albums`), Send to Library, Retry failed and Download skipped again (hidden until needed), and Clear list on
the right; the summary line under them. `_set_busy` greys Get artwork and Clear list while a job runs. In Video mode the
quality list stands in the format list's place. An empty link box names a new link on the clipboard (`_offer_clipboard`; not on
a Mac, where macOS may ask for permission each time) and leaves taking it to Paste.
And a table (`COLUMNS`: Title/link, Status, Progress, Speed,
ETA, File, and an unlabelled Play-button column) where each link is a bold row and its songs stand under it in the playlist's order
(`rows.RowMap` keeps title cells, not row numbers, so rows can be put in between; v.8.10.0). A link with one song is one row
(`single`). `columns.list_columns` sets up `core.columns.Columns`:
under 900 px Speed and File step aside, so the title keeps its room; widths and hidden columns are remembered.
Updates reach
the table through `_Relay` signals (`item`, `url_done`). Rows are keyed by the `Item` object
(`id(item)`), so code feeding the table must keep its items alive (a `Result` does).
**Long lists stay fast (v.8.6.1, speed round).** The Progress column has no widgets: each row's cell holds a number
(`progress.BAR_ROLE`: 0-100, `BUSY`, or `BLANK` after Cancel stopped a busy bar that had a number) and
`progress.ProgressDelegate` paints the bar with Qt's own progress-bar drawing through one hidden `QProgressBar`
(`template`), so the style sheet gives the old look in light and dark (read at paint time). A busy bar slides as Qt's did
(half-width chunk, 8 px × 30 steps a second); its timer runs only while a busy bar is on screen. `progress.set_value` /
`progress.stop` change a cell; screen readers get the percentage (`AccessibleTextRole`). yt-dlp's progress lines
(`--newline`: one report each) are calmed: `_on_report` keeps a downloading song's newest report in `_waiting` and
`_show_waiting` shows them every `UPDATE_EVERY` (0.1 s), so a row changes at most 10 times a second; a new song, a step,
Done, Failed or a file shows at once, and `_on_url_done` / `_job_finished` show what waited first. The worker's
`on_update` moves the overall bar (`parallel.Progress`) at most every `UPDATE_EVERY` too (100% always). A playlist's own
row averages `song_progress[index]` (finished songs count 100) instead of reading every row.
A song's Play button appears when it is saved; the disk is only looked at when it is pressed (v.8.10.0).
**Send to Library (V4.2, UX-02)** uses only rows shown in the list: `result_paths()` = the selected rows' files (a link's row:
every file its download made, `link_files[index]`; a song's row: its File cell), else every link's files; still on disk,
each once; never artwork. The button says "Send selected to Library (N)" / "Send all to Library (N)" and is greyed out with
nothing to send; Clear list empties `link_files` (Clear list is greyed out while downloads run).
After **Cancel**, `_mark_cancelled` sets every row still waiting or mid-way (any status not in
Done, Downloaded, Skipped…, Failed, Same cover, Cancelled) to "Cancelled" and stops
its busy bar (V3.3). An album's File cell shows `Albums/<name>` with the system's own separator.

### 8.2 Library & Tags (`tools/library`)

**`logic.py`:**
- `Track`: path, `original` fields, `current` fields, cover (`KEEP` / None / bytes),
  `clear_all`, `can_explicit`, format; `changed`, `changes()`, `revert()`, `snapshot()` (an
  independent copy for a background job). v.8.10.0: `source` is the file that was added (`path` moves to the copy in Tagged);
  `places` = both, so adding a folder again or Edit tags in the Player finds the row; `edited()` drops a "Failed" status.
- Loading: `collect(paths)` (files + folders recursively, supported extensions only),
  `load_track(path)`. The UI loads in a Job. Within each added folder, tracks start in
  `album_order` (album artist, album, disc, track, path).
- Editing helpers: `shared_value` (returns the `KEEP_TEXT` sentinel when selected tracks differ; since V4.5 the editor never
  shows it as text), `apply_edit` (the sentinel restores each track's own value from the snapshot), `clear_metadata`, `set_cover`,
  `remove_cover` (leaves songs without a cover alone), `renumber(tracks, moved)` (only the moved songs' albums; the page
  passes the songs of their folder; singles without a number are skipped) / `number_tracks` (1, 2, 3… keeping `/12` totals),
  `move_block`, sorting (`sort_by_column`: blanks last in both directions, Track = disc then track, file names by
  `core.folders.natural_key`; `column_key`, `track_order` also reads leading numbers in file names). `GENRES` presets.
- **Values a file can hold (v.8.10.0):** `value_problem` says while typing why a track number, year or genre could not be
  saved ("3/" and "20" only count once the box is left); `shown_date` shows 20240531 as 2024-05-31 without marking the song
  unsaved; `export_fields` simplifies such values for an export (with a line in the report) instead of failing the song.
- **Covers (v.8.10.0):** `cover_fits` (JPEG/PNG go in as they are), `make_cover` (anything else → JPEG, also smaller; slow),
  `crop_covers` (each song's own cover cut to its centred square at full size, one cut per picture; slow). `has_cover`:
  will the song have one once saved. `Track.problem` keeps the whole reason of a failed save (status tooltip, Details).
- **Saving** (`save_track`, `save_many`, `apply_saved`): copy the file into a `Tagged`
  workspace → read tags + audio fingerprint → `tags.write_tags` → verify fields, cover and
  fingerprint → publish. A file the app made (`guard.is_own`) and that is unchanged since
  (`guard.unchanged_since_recorded`) is replaced in place (checked again right before, `replace_own(loaded=)`); anything else, including an own file
  another program changed, becomes a new copy in `Tagged\` (with a log line). Afterwards the track points at the saved copy, so
  further edits update that copy instead of making another.
  **Keep folders in Tagged (v.8.10.0, setting `library.keep_folders`, off by default, a checkbox beside the status line):**
  `save_many(folders=…)` gets the added folder of each song, and `tagged_parts` turns it into folders inside `Tagged\`: the
  added folder's name and the ones inside it. Loose songs go directly into Tagged; a folder inside Tagged is not nested
  again; names starting with `.multitool-` get a `_` (the clean-up sweep deletes those); too deep paths are shortened.
- **Export** (`ExportTarget`, `APPLE`, `SPOTIFY`, `export_track`, `export_many`,
  `write_report`, `prepare_cover`, `output_rate`, `default_export_name`):
  - Apple: AAC 256 kbps `.m4a` (`ipod` muxer); audio already AAC → copied, not re-encoded.
  - Spotify: MP3 320 kbps, ID3v2.3, no ID3v1, one square JPEG cover ≤ 1000 px; already-MP3
    files are byte-copied.
  - Sample rate kept where allowed (hi-res → 44.1/48 kHz), >2 channels → stereo, lossy
    source noted. Tags written fresh from the track's current (even unsaved) values; optional
    album name, cover for every song and Explicit.
  - Tags outside the app's fields (lyrics, composer, ReplayGain…) are **not** copied across formats;
    `tags.other_tags` lists them per file as the note "Not carried over: …" (in `Exported.notes`
    and the report). Not listed after *Clear all metadata*.
  - Each export goes into a **new** folder `Apple Export/<name>` or `Spotify Export/<name>`
    (even a single song), plus a text report `<Target> export report <date>.txt` in the
    export subfolder. Length is checked against the source (`LENGTH_TOLERANCE` 0.1 s); the output's codec, rate and
    length come from one ffprobe run (`media.decoded_audio`, v.8.6.1).
  - **One album cover, prepared once (v.8.6.1):** `export_many` shares a `PreparedCovers` between its tracks: the same image
    (by SHA-256, and the target's shape) is probed and re-encoded once per batch, kept in memory for that batch only; a
    failure is not remembered. Every file is still checked for exactly one cover.
  - v.8.10.0: `square=True` crops covers for Apple Music too, at any size (`prepare_cover(limit=None)`; Spotify always gets
    a square of at most 1000 px); `names=<pattern>` names the files from their tags (`export_name`, `rename.file_name`; a
    song without the tags the pattern needs keeps its own name). Both are ticks in the window, off at first.
  - **Preview (V4.5, UX-14):** `export_facts(track)` (ffprobe codec + `tags.other_tags`; slow, so the export window runs it on
    a helper thread, several files at a time with `export_facts_many` since v.8.6.1: 20 files 1.74 → 0.62 s on Windows) and `export_preview(target, facts)`: "1 of 3 are already MP3: they are copied as they are and keep their
    current quality. The other 2 become MP3 320 kbps." and "Not carried over (no place for them in the export): Lyrics (1
    song), ReplayGain (2 songs)." The window shows it for the ticked tracks before anything is written.

**`history.py`** (v.8.10.0, no Qt): undo and redo of unsaved edits. A `Step` holds only the values that changed;
`History` joins typing in one box into one step (`group`, ended by `close()`), keeps at most 200 steps / 64 MB, and
`forget`s songs that were saved or removed. It never touches a file.

**`recovery.py`** (v.8.10.0, no Qt): `RecoveryFile` keeps the unsaved edits in `library-unsaved.json` beside settings.json
(text only, no new cover pictures), written on a helper thread within 2 s of an edit, removed when nothing is unsaved or the
app closes normally. After a crash the page, when first shown (not at start-up), offers **Bring them back** / **Forget
them**; `find` only accepts a song whose tags are still the ones the edits were made on, and leaves out one whose edits were
saved before the crash (in the file itself or in a copy in Tagged, `saved_copies`; only a clear yes counts). Edits that were
not brought back (drive not connected, tags changed) stay in the file and in the offer until the user forgets them, and a
file that cannot be read just now is never written over. Edits of one song from two crashes are both kept and come back as
one (`joined`); where they contradict each other the newer ones come back and the older ones stay in the offer. "Rename files…" gives waiting
edits the new name too.

**`tidy.py`, `tidy_ui.py`** (v.8.10.0): **Names ▾ → Tidy names…** for the selected songs, or all shown. `propose(fields,
file name, Options)` returns only the fields that would change: extras out of titles ("(Official Video)", "- Topic",
"VEVO"; the rules Download uses too are in `core/tidynames.py`), "Artist - Title" split, empty tags filled from the file's
name (`from_file_name`; "99 Problems" and "7 rings" are no track numbers), capitals (off at first), find and replace.
Also off at first: the Artist into an empty Album artist, and `number_albums` (1, 2, 3… per album and disc in the list's
order, with totals as a choice; not while Find hides songs). Number tracks still counts the selected rows straight through.
`Proposal.sure` is False when the Artist tag says somebody else: that row starts without a tick. The window
(`TidyDialog`) shows before and after and changes nothing; the page makes the ticked rows one undoable, unsaved edit.
A title is never left empty; versions (Live, Remaster, Remix) are never taken for a title.

**`rename.py`, `rename_ui.py`** (v.8.10.0): **Names ▾ → Rename files…**: "Artist - Title", "01 - Title", "01 - Artist -
Title". Rules: only files on the app's list (`made_by_app`), never safety copies of originals (`BACKUP`: they are found
again by name), only while they are exactly as recorded (`unchanged_since_recorded`), in their own folder, never over
another file (" (1)"), through `guard.rename_own` with the list entry's own source and kind (Download looks links up there).
`plan` works out every name first, in order, with a reason for each file that stays; unsaved songs stay (save first).
`rename_many` runs in a job; `_renamed` then updates `path`, any `source` with the old name, and forgets their undo steps.
A file another program has open keeps its old name as well, and the page says so. The Player's list and playlists are not
updated.

**`find.py`** (v.8.10.0): the Find box and chooser over the list (Ctrl+F; Esc shows everything). Finding hides rows in the
**model** (`TrackModel.show_only`): `tracks` is always every song, `shown_tracks` / `rows()` / `is_shown` are the ones with a
row. "The selected songs (or all)" is `LibraryTab.wanted()` = never a hidden song; only Save all changes saves hidden
ones, and its button and tooltip say how many. A song edited out of the match stays until the next search. Adding songs,
undoing a hidden song's edit and bringing edits back end the search. Reorder and Number tracks are off meanwhile.
"Failed" is `Track.failed` (the last save); "Same title" is `same_titles` (extras like "(Official Video)" do
not count, "(Live)" does). The choices' words stay short: the box is as wide as the longest, and the page must fit 960 px.

**`core/narrow.py`** (v.8.10.0, `OneLine`; shared with the Player since v.8.15.0): keeps a row of buttons on one line by dropping words in steps (icon alone, or short
words); the full words are the accessible name and the tooltip's first line. Texts of such a button are set with `say`,
never `setText` (the toolbar and the bottom row: through `self.buttons.say`, `core/buttonlayout.py`). It measures the scroll area with
`SCROLL_BAR` kept free, never what is inside it: up to v.8.15.0 the bar and the words could take turns for ever here.

**`pictures.py`** (v.8.10.0): the bytes of a copied or dropped picture (`picture_in(QMimeData)`): one picture file, the
JPEG/PNG as it was copied, else a PNG, or a JPEG above 1400 px.

**`ui.py`:**
- **Every edit goes through `LibraryTab.editing(tracks, what, group=, moved=)`** (v.8.10.0): `with self.editing(songs,
  "Genre"): …change the tracks…` records the undo step, drops "Failed", redraws and updates the recovery file. A new edit
  action that skips it cannot be undone or recovered. Ctrl+Z, Ctrl+Y / Ctrl+Shift+Z (in the text boxes too, `FieldEdit`)
  and two icon buttons; the status line names the step ("Undone: Genre on 200 songs.").
- **Thousands of songs (v.8.10.0):** `selected()` reads the selection's blocks of rows and is kept until something moves;
  `TrackModel.refresh()` only redraws (`redraw`; `dataChanged` over many rows makes Qt measure each one); select with
  `TrackView.select_nodes(nodes)`, which makes blocks; `set_order` puts the selection aside (`reordering` / `reordered`).
  `tests/test_big_lists.py` counts the questions Qt asks the model for 2,000 songs, so a slow way back in fails a test.
- **Layout (V4.7, UX-11/12):** the page sits in a frameless `QScrollArea` (`self.scroll`), so on a small window or with
  Activity open it scrolls instead of squeezing the list (at least `LIST_HEIGHT`, 128 px) or overlapping the editor. v.8.10.0: at 960×600
  every row of buttons is one line, the fields are in sight and nothing scrolls sideways, in both languages (`_fit_page`:
  smaller cover and gaps; `tests/test_layout.py`). The top buttons are a `FlowRow` (Find and the counts are in a row of
  their own under it; since redesign step 6 Sort by album, Reorder and Columns… sit quiet on the right after
  `add_stretch()`). **Editor (redesign step 6):** a header line (`editor_heading` "Editing 2 songs", `editor_hint` "· 1 not
  saved yet") with Number tracks, Revert selected edits and Clear all metadata… on its right; the fields in two columns of
  name + box (`editor_cells`: Title | Artist, Album | Album Artist, Track + Disc + Year | Genre with its ▾ presets
  `MenuButton`, Comment | Explicit, BPM | Key in small boxes), the boxes sharing the width equally above a minimum; the cover on the right. Under the
  list and editor one `FlowRow`: Play, Send to Convert, **Export for ▾** (Apple Music / Spotify) left, Save selected and
  Save all changes right (dimmed until there is something to save, `_update_saves`); the status line under it.
  **Columns…** (and right-clicking the header) shows/hides columns (`core.columns.Columns`, remembered in
  `library.hidden_columns`); every column can be dragged; Title, Artist, Album and Album Artist share the spare width
  (at least `MIN_IDENTITY`, 110 px); Track, Disc and Year are right-aligned.
- `TrackModel` (QAbstractItemModel over folders and tracks) and `TrackView` (QTreeView). `COLUMNS` are File,
  Title, Artist, Album, Album Artist, Track, Disc, Year, Genre, Comment (hidden), BPM and Key (hidden, v.8.10.0), Explicit, Cover, Format (hidden since
  step 6) and Status.
  Folder rows show track counts and summaries of unsaved changes and failures. Sorting and reordering keep tracks
  within their folders. Reorder mode supports dragging and Alt+Up/Down. `ChangedRowDelegate` marks unsaved rows with a warm
  tint (`TrackView.drawRow` adds a 3 px amber edge at the row's left, step 6), and
  (V4.5, UX-13) their Status cell says **Unsaved**, so the state is not told by colour alone.
- Shortcuts (V3.3): **Ctrl+O** = Add files…, **Ctrl+S** = the main save; v.8.10.0: **Ctrl+Down / Ctrl+Up** in a box = the
  same box of the next / previous song (`edit_next`), undo and redo as above, **Ctrl+I** = Details of a song or folder
  (`details_text`), Ctrl+F, Ctrl+V. After removing songs the next one in the same
  folder is chosen (`_neighbour`; never a folder), and nothing can be removed while a job runs. Fixed-width columns are
  at least `header_width` wide ("Track" used to be cut off). Editor fields carry accessible names.
- `LibraryTab`: add files/folder, editor panel (`FIELD_ORDER` boxes in `editor_cells` + genre presets +
  explicit combo), cover preview with Set / ▾ (Paste picture, Crop to square; also right-click, Ctrl+V in the list, or a picture
  dropped on it) / Remove, Names ▾, Number tracks, Sort by album, Reorder,
  Revert selected edits (was "Undo changes"; every unsaved edit of the selected tracks), Clear all metadata, Save selected /
  Save all changes, Export for ▾ Apple Music / Spotify, Send to Convert, context menu. **Send to Convert (V4.6, UX-18)**: Convert
  reads files on disk, so when a song to send has unsaved edits `ask_unsaved_to_send` offers **Save edits and send**
  (saved first, then the saved copies are sent), **Send saved files** (sent as on disk; the status line says how many edits
  were not included) or Cancel. "Send to ▸" in the right-click menu asks the same (`_hand_over`, v.8.10.0).
  **Mixed values (V4.5, UX-13):** where the selected tracks differ the box is empty with the placeholder "Multiple values —
  unchanged" (`MIXED_TEXT`; the old literal `<keep>` is gone; the Explicit menu shows the same words). Focusing or leaving a
  box changes nothing; typing sets that one field on every selected track; emptying it removes the tag. Once a mixed field
  was typed in, an undo icon in the box (**Keep individual values**, `keep_actions`) puts each track's own value back; before
  that an eraser (**Remove this field**, `clear_actions`, v.8.10.0) takes the field off all of them (the small boxes have it
  in their right-click menu, `_field_menu`). Emptying a box says in the status line how many songs lose the tag. A
  field with unsaved edits on a selected track gets " •" after its name in the warning colour, and "edited, not saved" in
  its accessible name (`_mark_edited`).
  **Cover preview (V4.5, UX-19):** `update_cover` reads the file's cover on a helper thread (`_CoverRelay`), shows "Reading
  the cover…" meanwhile, and drops any answer that is not for the newest request (`_cover_request`), so fast clicking never
  shows another track's cover. A small pending cover in memory is shown at once. v.8.10.0: the picture is decoded there
  too, at the size it is shown (`cover_view`, `small_picture`), with "3000 × 3000, 4.1 MB" under it (`cover_facts`). **Every
  new cover goes through `use_cover(image)`**, wherever it came from: it asks about pictures over 2 MB and converts in a job.
  **Where the main save writes (v.8.22.0):** `save_as_chosen` is behind the main button, Ctrl+S and every "save first" (closing,
  Clear, Export, Send). With `SAVE_TO_ORIGINALS` (Settings → Files, the setup) it goes to `save_to_original(tracks, then, all_saved)`,
  else to `save`. The question there has "Don't ask again" (`confirm(never=…)`, `ASK_ORIGINALS`); No also stops what was to
  follow. `_show_save_choice` gives the buttons their words. **Explicit (v.8.22.0):** `Track.takes_explicit` (M4A / MP4) decides
  whether the box can be used, `explicit_note` says why not; `can_explicit` still means "the format can hold it".
  `can_close()` and Clear ask with `ask_unsaved`: Save all changes (the app then closes by itself, unless a song failed),
  without saving, or Cancel. `explicit_choice` remembers "Mark as
  Explicit" for the next export (in memory only).
- **Export flow (V4.4, UX-01):** click Export → `ExportDialog` **first** (name suggested by `default_export_name`,
  `CoverPicker`, tick/untick tracks, Mark as Explicit, Crop covers to a square (Apple), Name files from tags; v.8.10.0: the
  words beside the key say what is missing while Export is grey, and `PathLine` shortens a path in its middle; while a ticked track has unsaved edits a warning-coloured note says
  so and the button reads **Save edits and export**) → only after it is confirmed, the **ticked** tracks with edits are
  saved (`save(changed, then=_export_saved)`; a file that cannot be saved is named and the person chooses whether to export
  the rest) → `export_many` as a Job with the tracks that are saved. Cancel saves nothing and keeps every edit; unticked
  tracks are never saved by an export. (Before V4.4 every edit was saved before the window even opened.) **Cancel (V4.2, UX-03):** `export_many` still returns the finished files, but a
  cancelled Job hands `None` to `on_done`; `_exported` then takes `job.result` and says "Spotify export cancelled: 1
  exported…, 0 failed, 2 not exported" (a whole-job failure says "failed: <reason>", not "see Activity").

### 8.3 Convert (`tools/converter`)

**Settings section `converter`:** preset, encoder, muxer, extension, rate, channels, bits,
mode, amount… (`DEFAULTS`: FLAC), `rates` (v.8.10.0: rate control and its numbers **per format**, `rate_for`).

**Car or phone (MP3 320)** (v.8.10.0, `CAR`, first in "Convert to"): MP3 at 320 kbps, every other field hidden and ignored.
**Keep album folders** (v.8.10.0, a tick, off, remembered as `keep_folders`): songs added through a folder go to
`Converted/<that folder's name>/<its subfolders>` (`album_folders`, `Engine.convert(folders=…)`); files added one by one stay in
`Converted`; no effect with "Convert next to originals". Two added folders of the same name get "Hits" and "Hits (1)"; a
folder converted before is found again through the record of made files (`OutputGuard.recorded_sources`). An album folder is
made when its first song is finished. Changing the tick counts the songs of added folders as not yet converted. **Open
folder** opens the folder all albums are in.

**Starting values (v.8.10.0):** MP3 320, AAC 256, Opus 160 kbps, Ogg Vorbis quality 6 (`START_MODE`, `START_AMOUNT`); FFmpeg's
own ~128 kbps is still there as "Encoder default" and the note under the form states it. A bitrate or quality saved by an
older version stays for its format; its "Encoder default" does not (`options`). WAV/AIFF start with bit depth **Preserve**
(`EncodeSettings.keep_depth` → `encode.pcm_keeping_depth` per file: 16, 24, 32 or float as the source; lossy sources 16);
going down to 16 bit is dithered (triangular). Numbers out of range are a `FieldProblem`. A lossy source gets a note that
converting again loses a little, or that a bitrate above its own only makes the file larger; a bitrate the encoder cannot
use at that sample rate is lowered with a note (`encode.bitrate_limit`).

**`logic.py`:** `get_engine()` (cached `encode.Engine`, rediscovered when program paths change),
`Choice` (form values) → `build_settings` → `EncodeSettings` (messages a person can act on),
`preset_format` (WAV/AIFF follow bit depth), `modes_for` (bitrate/quality/default),
`note_for` (hint text), `Item`/`inspect`/`inspect_many` (ffprobe each file, pick audio stream; `Item.probed` keeps that
probe so converting the unchanged file doesn't read it again, v.8.6.1),
`collect`, `convert_many` (parallel, `NameOrder`, failures don't stop others, outputs in
order; V4.2 `on_output(index, path)` reports each file as soon as it is published, so a later Cancel cannot hide it),
`capabilities_text`. `Item.made_with` = the `EncodeSettings` its `output` was made with.

`convert_many` passes `warning` separately: such a row says `Done, with a warning → name: …`
(`texts.STATUS_WARNING`) and the UI draws it in the amber `WARNING` text colour (V4.0; `CHANGED` is only a row tint); failures stay red.

**Form (V4.8, UX-15):** each label sits with its control in a `FlowRow` (nothing cut off on a small window). Shown are only the
controls that apply (`_set_enabled`): Preset, Sample rate, Channels always; Rate control when the encoder has more than one; the
number when it is not "Encoder default", labelled by `logic.amount_label` ("Bitrate (kbps)" or "Quality (0 to 9, lower is
better)", not "Value"); PCM bit depth for WAV/AIFF; Audio encoder, Container and Extension under **Advanced options** only with
the Advanced preset. A setting that cannot be used raises `logic.FieldProblem` (with `.field`): the message appears under the
form in the error colour and the field gets the focus (other problems still open a message box). **Check FFmpeg again** appears
when FFmpeg could not be checked. **Open folder** opens the folder of the newest converted file in the list (where it really
went, also after the output folder changed, UX-17), else the current Converted folder. The top and action rows wrap.

**`ui.py` (`ConverterTab`):** file tree (Source, Audio, Status/output), preset combo or
**Advanced** (any encoder + container), rate control, sample rate/channels/bit depth, Convert,
Cancel, Open folder, Send to Library, plus Add files…/Add folder…/Remove/Clear for the list, and
**Capabilities** (a window listing the audio formats this ffmpeg can write and read, with a line saying what it is for,
**Check FFmpeg again** and Close). The Audio column says "FLAC · 44.1 kHz · stereo · 16-bit" (`logic.describe`: no bit depth for
lossy audio; "Stream 2" first only when a file has several). Delete removes the selected files (list focused, not busy);
afterwards nothing is selected, because Convert then means every file. On construction it starts the "Check FFmpeg encoders"
job (`ask_before_close=False`). **Ctrl+O** = Add files…. Right-click → **Details…** / ⌘I/Ctrl+I on a file's row
(`show_row_details`, V4.1) shows its whole status (a long ffmpeg error or warning), where the output went and its notes.
**V4.2:** each finished file reaches the page at once (`_Relay.output` → `_output_made`), so after **Cancel** its row keeps Play,
Send and Show, and `_stopped` says "Cancelled: 3 saved, 1 failed, 6 not converted." (rows never started say "Not converted
(cancelled)"). **Convert** with nothing selected skips files already converted with exactly these settings
(`_already_made`); a selected file is always converted again. Play/Send use only rows in the list (`result_paths`: the
selected rows' outputs, else all; Clear and Remove take their results with them); Send reads "Send selected to Library (N)"
or "Send all to Library (N)". Form columns have a 160 px minimum (was
220, which made the page too wide for a 1366×768 screen); every form control has an accessible name.

### 8.4 BPM & Key (`tools/analyzer`)

Finds tempo, key and Camelot code. **Fully offline**: ffmpeg decodes, numpy computes, nothing
goes over the network. Analyzing only reads; written are an optional CSV and, when asked, the songs' tags (**Save to tags**).

**Settings section `analyzer`:** `bpm_range` (`Automatic` or `'70–140'` etc., en dash; `RANGES`), `key_style` (`name` = Am,
`camelot` = 8A: how Save to tags writes a key).

**`dsp.py`** (numpy only, mono float32 at `RATE` = 22050 Hz):
- **Tempo** (`estimate_tempo → Tempo(bpm, strength, alternative)`):
  1. `onset_curves`: STFT 1024/hop 256 (86 frames/s) → 36 log-spaced bands, `log1p(100·E)`,
     positive frame-to-frame increase. Summed separately for **low (<200 Hz), middle
     (200–2500) and high (>2500)** regions, each normalized so they get an equal say
     (otherwise hi-hats outvote the kick and slow songs come out doubled). `MIN_FLUX`: a
     steady tone has no onsets → no BPM.
  2. Coarse score on a 0.25-BPM grid, 50–220: `sqrt(repeat × fourier) × prior`. `repeat` =
     autocorrelation at the beat length (also high at half tempo); `fourier` = average
     12-s-window Fourier tempogram (also high at double tempo); both high only at the beat.
     `prior` = log-Gaussian around 120 BPM (1 octave). `strength` = repeat at the winner;
     below `NO_BEAT` (0.1) → no BPM.
  3. Refine ±1.5 BPM in 0.01 steps with `_pulse`: one zero-padded 2²⁰-point FFT of the whole
     onset curve, magnitudes at the tempo and its 2nd–4th multiples. Within 0.05 of a whole
     number → snapped (most produced music is at whole BPMs).
  4. `alternative`: half or double tempo whose score is ≥ `ALSO_RATIO` (0.4) of the winner's
     and inside 70–185 → shown as "Could also be …".
  5. **Half or double?** (`_octave`, v.8.42.0; before: `_half_speed`) First the drums (`_drums`): the snare (heard in the middle and high sounds at once, not
     in the low ones) plays on every second beat, so at the right speed its pattern repeats after two beats. After four and hardly after two = these are half
     beats; well after two, or a steady kick on every one = real beats; a dembow has a sign of its own. Then where songs usually are: a half-speed beat
     is shown at half speed down to `HALF_LOW` (80), below that at double (75 counts as 150: trap), and without any sign up to 160 the upper one of a pair
     whose lower one is under 85. 165-180 without a sign stays unsure. `Tempo.octave_sure` says that it is clear; the other one is kept in `alternative`.
     **Measured** with dice-rolled drum songs (`patterns.random_style`; the limits were found on 550, then checked on 400 others): shown right 385 of 400,
     sure about 386, 377 of those right. Before: sure about a quarter, as reliable. On 17 real songs: BPM sure 14 (was 5), key sure 12 (was 11).
  6. `_changes` (v.8.10.0): a song of a minute or more is heard in 3–8 parts of at least 20 s; each finds its own
     tempo within 10 % of the song's (parts without a clear beat, and one that agrees with no neighbour, have no say).
     Fastest 2.5 % above the slowest → `Tempo.changes`, the note "Tempo changes (118–130 BPM)", an unsure BPM, and the
     middle part's tempo as the BPM. A jump of more than 10 % is not seen.
- **Key** (`estimate_key → Key(tonic, minor, score, margin, runner_up, tuning_cents)`):
  STFT 16384/hop 4096 (1.35 Hz bins), 52–2000 Hz. `estimate_tuning`: weighted circular mean of
  the 60 strongest spectral peaks' offset from equal temperament (A = 440 Hz). `chroma`: bins
  folded into 12 pitch classes with a triangular weight (0 at a quarter-tone), √magnitude.
  `key_scores`: Pearson correlation with the 24 rotated **Sha'ath (KeyFinder) profiles**
  (`MAJOR_PROFILE`, `MINOR_PROFILE`). `margin` = best − second best.
- Speed: ~1 s for a 10-minute song (all FFTs; profiled).

**`logic.py`:** `check_ready`/`_dsp` (import `dsp` lazily; a missing numpy becomes a
`MultitoolError` with the install command), `decode` (ffmpeg → `-map 0:a:0 -ac 1 -ar 22050
-f f32le -t 600` via `proc.run(text=False)`; "no audio" / unreadable → `MediaError`; a mono mix that is (almost)
silent is read again from the left side alone, for opposite-phase stereo; **a file of 11 minutes or more** is read as one
minute at each of 10 places spread over it (`_read_places`, never more than 600 s in memory), its tempo is the one
most places agree on (`dsp.estimate_mix_tempo`) and the note says so; if its length is unknown or wrong, the first
10 minutes as before. `song_length` reads the length with mutagen (1 ms), else ffprobe),
`analyze_samples` (too short < 4 s, silent RMS < 1e-4 → `MediaError`), `analyze`,
`analyze_many` (`parallel.run_all`, `on_result` per file as it finishes), `Result` (raw BPM as
found; `bpm_sure`, `key_sure` from `SURE_*` thresholds: a clear beat, or 60 % of the song's parts have exactly this tempo (`beat_steady`: a weak beat of a made song
keeps it all the same), and no doubt between half and double; a clear key, or five of six parts that have it by themselves (`key_votes`); `notes()` / `status()` in plain
language), `fold` / **`in_range`** (applies the BPM range at display time, so changing the
range needs no new analysis), `key_name` (DJ spellings: Db major, C# minor…), `camelot`
(C major = 8B, A minor = 8A: `(7·tonic + 8 or 5) mod 12`), `shown_key` / `short_key` (A minor / Am; in Spanish La menor / Lam), `camelot_order`, `bpm_text`
(128 / 127.5), `as_text` (tab-separated for the clipboard), `save_csv` (UTF-8 with BOM for
Excel, via `guard.workspace(REPORTS)` → `finalize`, `BPM and key <date>.csv`).

**Putting a result right (v.8.42.0):** right-click a song → **Right BPM** (half, as it is, double) or **Right key** (found, runner-up, relative). It is
remembered in `bpm-key-chosen.json` by the song's path (`memory.choose`), counts more than a BPM range and any later analysis (`logic.with_choice`), and
**Let the app decide** takes it back. **Checking by ear:** `tests/earcheck.py FOLDER` makes an offline page with a piece of each song, clicks at every speed
it could have and chords of the keys it could be in; `--judge` compares the copied answers with the app.

**`memory.py` (v.8.10.0, no Qt):** results are remembered in `bpm-key-results.json` next to settings.json, per full path
with the file's size and change time, so a known song shows its result at once ("Analyzed 4 songs. 96 were known from
before."). `memory.analyze_many` looks songs up, analyzes the rest and saves, all on the job's thread; selecting songs and
pressing Analyze (`again=True`) really analyzes them. Up to 20,000 songs (longest ago out first); failed and cancelled songs
are not kept; a damaged file is ignored and replaced. **Raise `ANALYSIS_VERSION` whenever `dsp.py` or `logic.py` would give
other results**, so old ones are forgotten. When the app itself changes a song's file (tags), call `Remembered.add` with
the new `stamp`, then `save`. The command line does not use it.

**Scope (V4.8, UX-16):** the empty list says "Add songs to analyze them automatically". The main button says what it will do:
**Analyze selected (N)** or **Analyze remaining (N)** (songs without a result), greyed out when there is nothing to do. **Copy
results (N)** / **Save as CSV (N)** count the results they hold, and a dim line above the buttons (`logic.scope_note`) says what
they leave out ("Copy and CSV include the 12 songs with a result; 2 that could not be analyzed are left out."); the status
after Copy/Save says it again. Copy and CSV use the BPM range shown and include the uncertainty notes. **Open folder** opens
where the last list or song was saved (`last_saved`), else the current Reports folder. The top and action rows wrap.

**`ui.py` (`AnalyzerTab`):** Add files/folder, Remove, Clear, **BPM range** combo, and a sortable
tree (`COLUMNS`: File, BPM, Key, Camelot, Notes). The tree uses `SORT_ROLE` to sort BPM as numbers
and keys in Camelot order. The page uses the entry on each song row to read and update it.
Added order is kept until a header is clicked. The page also has Open folder (Reports), Copy results, Save as
CSV, Cancel, Analyze (**Ctrl+O** = Add files…). **Added songs are analyzed automatically**; Analyze re-runs the selected
songs, or every song without a result. Unsure values are drawn in the dim colour, errors in the
error colour. Results arrive per song through `_Relay.result`; during an
analysis the list shows them together every 250 ms (`_show_late`), because each time it is sorted again. Files left out are
named in a box that does not wait (`core.intake.show_skipped`): the analysis starts behind it. Delete removes the selected songs. Right-click → **Details…** / ⌘I/Ctrl+I on a song's row
(`show_row_details`, V4.1) shows the whole result and reason.

**BPM and key from the tags (v.8.10.0):** adding songs also reads the BPM and key their own tags hold (`tagging.read`, in the
same background job). Until the app has its own result the row shows them dim, with "values from its tags" in Notes;
Details always says what the tags hold. `tagging.parse_key` reads "Am", "F# minor", "8A", "08A" and Open Key "1m"; anything
else is shown as it stands. They are not results: Copy, CSV and the mix bar do not use them.

**Save to tags (v.8.10.0, `tagging.py` without Qt, `tag_window.py`):** for the selected songs with a result, else all shown.
1. A job reads each song's tags again (`look`) and refuses songs that changed since the analysis (`memory.stamp`), cannot be
   read, or are of a kind without a place for tags (.mkv).
2. `TagWindow` shows what `plan` would write, live: key style, **Include unsure results** (off; a sure BPM is still written
   beside an unsure key), **Replace a different BPM or key already in the tags** (off, with a line "BPM 120 → 128" per song),
   how many songs hold exactly this already, and which cannot be saved. A choice nobody needs is hidden.
3. `save_many` writes through `core.tagsave.save_song`: a copy in Tagged, the app's own file updated in place, or with **Save to
   original** (asks first, default No) the file itself, its old version in the Recycle Bin. Its `check` compares the file's
   stamp and the BPM and key in its tags with what the window showed, so nothing is replaced unseen. The BPM is the one
   shown in the page's BPM range; M4A holds whole BPM only and the window says so.
4. The results are remembered for the saved files (`Remembered.add` with the new stamp, also after Cancel). The row then stands
   for the saved copy (`_Entry.path`; `source` keeps the added file, so neither is added twice), so saving again updates it.

**Save playlist… (v.8.10.0, PRODUCT-6):** asks for a name and writes all songs shown, in the order shown (also those without a
result), as `Playlists/<name>.m3u8` through `core.playlist.save`; artist, title and length come from the songs
(`tagging.playlist_lines`), else the file name.

**The DJ set (v.8.26.0, saving and listening v.8.27.0, its own player v.8.44.0): `live/`, `setorder.py`, `setlist.py`, `setstore.py`, `setsave.py`, `transition.py` (no Qt), `setview.py`,
`setrows.py`, `energyline.py`, `songpanel.py`, `swappanel.py`, `emptyset.py`, `savewindow.py`.** The page is a
`QStackedLayout`: the list of songs (`list_page`) or the set (`set_view`), each with its own `ButtonLayout` under the same setting. Since v.8.42.0 the
set is a smaller page in the sidebar (`ToolSpec.under`, `app/underpages.py`): `show_under(key)`, `shown_under()`, the signal `under_shown`.
- **Songs from the computer** (`files_wanted` → `_files_for_set`): they are read and analyzed in the list like any others, then `_give_to_set` puts those
  with a result in the set. With a set there, **Make a DJ set…** asks: a new one, or add to it.
- **A change** (`setorder.change(one, other)`): *good* = keys that fit (same code, one step, the other letter) within `GOOD_WITHIN` (the
  6 % of `logic.mixes`; a test holds the two together); *possible* = two steps up within 6 %, or keys that fit within
  `POSSIBLE_WITHIN` (10 %); else *hard*; *unknown* without a BPM or key. The nearer of half, same and double speed counts. The limits are
  the app's own; no official numbers were found.
- **The order** (`propose`): every change costs something (`FIT_COST`, `KEY_COST`, tempo), and so does a song away from where "slow to
  fast" would have it (`OUT_OF_PLACE`). It begins by speed, then moves up to three songs or swaps two while that helps, and shakes the
  best order a fixed number of times. The same songs always give the same order. Pinned songs, and songs without a BPM or key that somebody
  put in, stay at their places. About 0.4 s for 25 to 200 songs, so it runs in a background job.
- **The set** (`SetList`): songs that never change, only get replaced (`SetSong`), so a step of Undo is the set before it. A speed chosen by
  hand is `SetSong.times`: the remembered analysis is not touched. `know` holds what is no step (titles, a file that is gone).
- **The chain** (`SetRows`, design "B"): a `QTreeWidget` of one column whose rows are painted whole (`drawRow`): a card (`CARD` px) and under it the link
  into the next song (`LINK` px). `card`, `link`, `key_place`, `bpm_place` and `choices` say where things are, for clicks, dragging and the tour. A row's
  text says all of it, for screen readers. Songs not placed follow after a line that says so. Dragging: `core/rowdrag.py`.
- **Find a better song…** (`better_for`): songs that lower the cost of the whole set at that place, from the set (the two change places) or from the page. The
  panel takes the place of the song's own, in the same width.
- **Which set it is (v.8.43.0):** `SetList.name` ('' for a new one) is part of every step of Undo and is remembered with the set. *New set* (`begin_new`) empties
  set and name, *Clear list* (`clear`) only the songs; both stay on the page. The name is the page's heading (`AnalyzerTab.under_title`), and
  `app/headingmenu.py` shows a menu behind it, which `SetView.fill_menu` fills.
- **Songs whose result is from an older version** (`memory.outdated`: nothing of what v.8.42.0 hears) are analyzed again when the page is first shown or a saved
  set is opened (`_bring_up_to_date`, quietly); a speed chosen by hand stays (`SetList.new_results`).
- **One line at the bottom says what to do next** (`_show_hint`): unsure speeds, Order again, hard changes, unsure keys, or that all is well. Its button
  does it (`_do_hint`).
- **The panel for a song** (`SongPanel`) holds `SetView`'s own keys and shows only those that fit what is selected. **The energy** (`EnergyLine`) shows when
  two songs have one and the page is at least `LINE_FROM` px high. Without a set `EmptySet` stands in its place (`SetView.front`).
- **Play** opens the set's own player (below). *Play in the Player* (the menu behind the name) goes through `Bus.play_in_order` → the Player's `play_set`:
  exactly this order, also with shuffle on, in place of the set sent before.
- **Songs from the computer are seen while they are listened to (v.9.0.1):** `SetView.expect` shows the page at once, `comes` takes each song when its analysis begins and again
  with its result (`memory.analyze_many`'s `on_start`, `on_result`), one joins every `ARRIVE_MS`. They are only in `coming`, not in the set, until `arrived`; then `make` or `add` puts
  them in, with the same ids, so the rows glide (`SetRows` is a `ShiftingRows`).
- **What is heard is marked** (filled; an outline is what was clicked; `SetRows.set_playing`, `EnergyLine.set_playing`): the set player's song, else the Player's (`Bus.playing`).
- **Energy (v.8.27.0, new in v.9.0.0):** `dsp.estimate_energy`, 1 to 10: how hard new sounds hit, weighted as the ear hears them, up to 30 % less where few of them start. Our own
  measure, there is no standard. The one before was mostly loudness: 16 of 17 loud modern songs got 7.5 to 8.4, and a loud held chord 8.0; now they spread from 4.5 to 9.4, and both
  halves of a song agree (0.93, was 0.48). It comes from the same look at the spectrogram as the tempo (`dsp.first_pass`), which is most of the work. Never compared with people's ears. It is part of an analysis; `memory.ENERGY_VERSION` stands beside each, and one from another version is only
  found again (`memory.fill_energy`), without a new BPM and key.
- **The nine orders** (`setorder.SHAPES`, in the `GROUPS` of the box, `shapebox.py`): a price for each place (`tempo`, `falling_tempo`: the speed it should have; `rising`, `peak`, `waves`, `ends`:
  the energy, `_height`) or for each pair of songs (`keys`: round the wheel, `_wheel_cost`; `artists`: `SAME_ARTIST`, just under a hard change; `smooth`: none of both). Hard changes stay
  the dearest, so in a small mixed set several orders can look alike. `curve` is the outline in the box.
- **Remembered (`setstore.py`):** `dj-sets.json` next to settings.json holds the set being worked on (0.7 s after each change, and at the end) and the
  last 50 saved ones. A saved set opens from the original songs, or from its copies where those are gone. A damaged file is set aside.
- **Save set… (`setsave.py`, `savewindow.py`):** every copy is made and checked in a work folder of the guard (`tagsave.edit_copy`: tags as asked, the
  others kept, sound untouched), then all get their places in a new folder one after another, in the set's order: some older players play a
  folder in the order it was written. The order is in the file names because not every program reads playlists; the playlist names only
  files, no folders. A song that fails is left out and named; Cancel or a full drive leaves nothing. Kinds of files outside `PLAYER_FILES` can become
  MP3s with 320 kbps.
- **Listen (`transition.py`, `core/clip.py`):** `transition.make` runs the set player's own mixer over one change (8 s before, the mix, 8 s after), as fast as
  FFmpeg gives the songs. Played by a sink of its own on the Player's output with its volume, after `Bus.hush` paused whatever plays.

**The set's player (v.8.44.0, `live/`):** plays a set as one mix. Only `knobs.py`, `recipes.py` and the parts that are seen are imported
before the first Play: the rest needs numpy and scipy (the card for a transition counts as one).
- **`heard.py` listens to a whole song once** (0.2 s for four minutes): its shape, where it begins, ends and stops being loud (`full_to`), its loudness, and 48 s of
  each end. `find_beat` describes the bar that repeats best as a Fourier series per band (low, middle, high onsets of `dsp.onset_curves`), which gives the beat's exact
  length. `Beat.first` says where the beats are, from kick and snare; `one` which of them is the "one", counted from the song's first sound. Laying two songs over
  each other and taking the best fit slipped by half a beat in 1 of 10 pairs of real songs; so that fit only chooses which beat of the bar goes with which
  (`shift_between`). Measured: 98 % of dice-rolled drum songs within 35 ms (`tests/patterns.py`), and in 13 real songs the beat at the end is the one from the beginning.
- **`recipes.py` (v.9.0.0): a preset is only data**: for each of the two songs, points on curves for the bass, the middle, the highs, the filter and the loudness, from 0 to 1 over the mix.
  `recipe(kind, beats, seconds)` makes it; steps stand at quarters of the mix, whole bars from 16 beats on. The sound (`mixer._Voice`) and the pictures (`heard_at`) come from the same
  curves. A new preset: its name in `knobs.KINDS`, its curves here, its words in `texts.MIX_KINDS` and `MIX_TIPS`, its usual length in `plan.USUAL`. Tests hold: it begins with one song and
  ends with the other, never two basses, no clicks, and that the picture tells the truth. The bass swap keeps the name `blend` it had in saved sets.
- **`plan.py` decides one change** (`Mix`): preset, where in both songs, how long, the next song's speed and its way back (`GLIDE_BEATS`). A mix ends where the song stops being loud. The app's
  own length is halved while it is longer than 24 s; one chosen by hand only ends where there is no room (`_Two.room`: 12 s of the song alone, 40 % of the next). "Mix now" is the same with a
  place (`now`). `look` says what can be chosen: which presets work, the room, and a suggestion from a few rules (`_suggest`: speeds, keys, a soft start, energy, a quiet end, bass). Auto is that suggestion, with its usual length (v.9.0.1; before, a simpler rule of speeds and keys).
- **Where to leave and enter (v.9.1.0).** `form.py` reads how a whole song is built (one exact grid of bars, phrases, parts; its docstring says how), `voice.py` where there is a voice.
  Both are kept per song in `dj-songs.json` (`chain.Ears`, at most 5,000 songs, about 45 KB each; raise `chain.VERSION` when they change), with the file's size and time. `choose.py` tries every good place, preset and length for two songs and counts points
  against each: voices together, a line cut in half, a hole, a jump, clashing keys, bending, off the phrase. `chain.Planner` does it for a whole set, because a preset should not come again
  and again; the player, the card, Listen, "Order again" and the export all ask it. Its answers belong to those two recordings, not to their names: a file that was
  replaced, also by one with the same BPM and key, is listened to again and gets new transitions (the player looks the same way, `deck._still_known`). Songs whose bars are not sure go the old way (`plan.make`, end into beginning).
  A song is never left before 60 % and never entered after 30 %, so two mixes of one song cannot meet.
- **A cut (v.9.1.1)** takes 12 ms and is over before the beat (`plan.before_the_beat`: a drum begins 15 to 25 ms before the place where the grid counts it, so a cut on the grid softened the
  next song's first drum and let the other song's be heard). It takes along what is played before the first full bar (`chain._from_its_start`), and enters in the middle only where `one_sure`.
- **A drop (v.9.1.1)** lands only where `Form.hits` says that the bass hits on the "one" and the bass goes on (`Side.drop_cost`); a part that was going on already costs `PLAIN_DROP`. Its
  place is counted back from there, so it need not begin with a phrase. Bars not known: `Heard.drop` says the same of the song's first 48 s. None: `plan.NO_BASS`, and another preset is taken.
- **The voice detector (`voice.py`), what it is and is not.** Only the choice of transitions uses it: a wrong answer costs a transition points, it never
  changes or deletes a sound.
  - *What it does:* says for every tenth of a second how likely somebody sings or raps. A very small network of our own (3,137 numbers, in the file itself)
    looks at 20 bands of the sound (how loud, how much of it is at the sides, how much of it is new) and at what stands out from the beat that repeats.
  - *What it learned from:* 47 songs, nearly all of them rap by the same few artists, and mixes made of their beats and voices. They are the maintainer's own
    copies and are not handed out. What was a voice was said by Demucs, a program that takes songs apart, and errs too. So Demucs made the answers it
    learned from, not only those of the test. Demucs is not in the app and not needed to run it.
  - *How good it is,* measured once, on artists it had not learned from: right in 94 % of the bars (91 % when bars with and without a voice count the same).
    Where it says more than 0.8, 97 % had a voice; below 0.2, 13 % had one after all. It finds the exact start or end of a line less than half of the time.
  - *Limits:* other music may come out worse. Lead melodies, swelling strings and rhythmic noise can pass for a voice.
  - *What cannot be repeated or checked any more:* the program that trained it, its settings, the list of songs and the answers are lost. So nobody can
    make it again or check these figures. Whether the rights to those songs and Demucs' terms allow such training could not be settled either.
  - `tests/test_voice_model.py` holds its numbers and its answers to made-up sounds still, so that no change goes unnoticed.
- **The export (`mixfile.py`):** `plans` → `sound` (the same `MixStream`, it gives way while something plays) → `proc.feed` → FFmpeg; chapters in a second `-c copy` pass. FFmpeg writes Opus
  chapters up to a second late, so Opus, Ogg and FLAC get them as tags; WAV and WavPack have only the list. **The finished file is looked at before it is saved**
  (`_wrong`, about 0.05 s however long it is): ffprobe can read it, it has one audio track, it is as long as the sound that went in (`LOST_S`), every song came
  in, and the chapters stand where the songs begin (`BESIDE_S`). Otherwise nothing is saved and the reason is said. However it ends, no decoder goes on.
- **The echo** (`MixStream._echo_of`, v.9.1.2) is the last beat in which something was heard, without its bass, each time fainter (`recipes.echo_at`, silent before it stops) and darker.
  The repeats come on the next song's beats: speeds within 3 % (`plan.ECHO_BEND`) are matched, beyond it the next song stays as it is and the gap between repeats is one of its beats. It
  begins as a cut does: before the beat, with the whole start of the next song, in its middle only where `one_sure`. 8 beats instead of 4 where the next song starts thin.
- **The card (`mixcard.py`)** has one set of parts with a place in each of its two sizes; `spread` (0 … 1) is how far it is between them, so everything glides. `mixplace.py` says where the card
  itself is: beside the player, or in the room `SetRows.set_gap` makes under a link, cut off at the edges of the list with a mask. It is always a child of the page, never moved to another
  parent. `mixtiles.py` draws all presets, `mixpicture.py` the pictures (kept; while the size changes they are only stretched), `mixlength.py` the length, `mixkey.py` the key in the player.
- **`stretch.py` changes a song's speed, not its pitch.** Between two jumps the sound is the song's own; at a jump every tone is turned so far that it goes on without a break, and the turns fade
  (v.9.1.0). Jumps alone (WSOLA, until v.9.0.1) could not line up with a bass of 45 Hz and sounded robotic; a pure phase vocoder dulled voices and drums. Measured on 14 pieces of real
  songs: the bass is 3 times steadier than before and hits are within 5 ms; they get softer by 0.5 dB at 4 %, 1.1 at 8 %, so `choose.MOST_BEND` is 8 % and more than 3 % costs points.
- **`mixer.py` (`MixStream`)** looks like a `Decoder` to the sound engine, so `core/sound/output.py` plays a set like one endless song. In it: two songs at most, the
  curves of the preset (a `_Voice` per song: three bands that meet at 180 and 2500 Hz, a filter, the loudness), a trim per song (`plan.trim_db`), then `Tone` and the limiter. A next song that is not there in time comes a bar later;
  one that cannot be played is left out. `where(seconds)` says what is heard. During a mix it costs about a tenth of the time there is, up to a half while the computer is busy.
- **`tone.py`**: three bands (Linkwitz-Riley at 200 and 2500 Hz: together they are the song again) and the filter. All knobs in the middle: the sound passes untouched.
- **`deck.py` (`SetPlayer`, Qt)** keeps one song ahead (listened to and planned on a thread), follows what is heard ten times a second, and goes on when the set changes
  under it. A new place or song is a new `MixStream` from `_cue`, started by the engine's `seek`, which merges many in a row.
- **How a transition is made** (`knobs.How`: preset, beats) is kept with the song that goes out, for that next song only (`SetSong.into`, `SetList.how`), and is a step of Undo.
- **`column.py`** gives the player and the song's panel their room: in a low window the player leaves out what comes next, then the song's panel goes.
- To judge it by ear: `design/ear-check/` (not in git) can hold a page with real mixes.

**The tour of DJ sets (v.8.41.0, `tour.py`, `tour_example.py`):** 16 steps on an example: a second `AnalyzerTab`, put over the person's page in its
`QStackedLayout` and deleted afterwards. The person's page stays behind it and goes on working, so nothing has to be put back and it can run
during an analysis. The example lasts nowhere: `Nowhere` instead of `setstore.Store` (`AnalyzerTab(store=)`, `SetView(store=)`: the 0.7 s timer
writes into nothing), `NoJobs` (it cannot analyze, order or save), a bus of its own (no Player), no output folder, and settings it can only
read. Its nine songs have no files; their order is what `propose` gives, with one unsure BPM, one hard change, one song not placed and one that
only Swap offers (a test holds all that). Every step's `show` builds the whole state, so steps work in any order.

**Songs that mix (v.8.10.0, `mixbar.py`):** right-click → **Show songs that mix with this** (Ctrl+Shift+M on the list) hides
the other rows; a bar above the list says "11 songs mix with “X” (8A, 124 BPM)" with **Show all**. `logic.mixes`: same Camelot
code, one step (12–1 too) or the other letter of the same number, and speeds within `MIX_WITHIN` (6 %), also at half or
double speed; unsure results count, songs without BPM or key don't. Folders with matches open, empty ones hide, and both
go back with Show all. Play, Remove, Copy and CSV use only what is shown and say so. The bar follows a changed BPM range,
a new analysis and removed songs; adding songs, Clear or removing the chosen song shows everything again.

### 8.5 Player (`tools/player`): page, engine, live equalizer and hardening (phases 1-6)

The engine (`stream.py`, `output.py`, `eq.py`, `limiter.py`, `bands.py`) is in `core/sound` since v.8.44.0: the DJ sets' player uses it too.

Plays songs, through a live equalizer of 3 to 20 bands, ten at first (maths in `eq.py` phase 4, connected to playback and given a panel in phase 5, V3.65). **Playing only reads files**, so nothing here uses `OutputGuard`.
Phase 1 built the engine, phase 2 (V3.45) the page and the sidebar entry (decided: after
BPM & Key, Settings moved to Ctrl+6, videos play as sound only).

**Sound path:** `ffmpeg` decodes to raw float32 stereo on stdout (`stream.Decoder`, on a thread of its
own) → `output.Feeder` on the **sound thread** writes it into a `QAudioSink` in push mode
(`output.QtSink`) → the speakers. The EQ (`eq.Equalizer`, there for every song: since v.8.24.0 it also applies the volume, and the sink stays at full volume) sits between the Decoder and the sink: `Feeder._equalize` turns each chunk of bytes into `(frames, 2)` floats, runs them through the equalizer and back to bytes, then the existing 16-bit conversion if the output needs it.

**`logic.py`** (no Qt):
- `PlayerTrack(path, title, artist, album, length, has_cover, folder, problem)` (`problem`: why it could not be played), compared by identity (`eq=False`), so the
  same file can be in the list twice. `load_track(path)`: tags via `tags.read_tags`; files mutagen
  cannot read (videos, `.mka`…) get the file name as title and their length from `media.probe`; an
  unreadable file raises `MediaError`. `load_many` records each track's added folder in `folder`.
- `Queue`: the shown list (`tracks`) and the current song. `add`, `play_next` (they play right after the
  current song; above its folder in the list), `remove(indexes)` (returns True if the current song went: nothing is current then, and
  `next()`/`previous()` carry on from where it was), `move(indexes, to)`, `clear`, `select(index)`.
  `next()` / `previous()` return the new list position, or `None` at the end/start (the current song
  stays current). `song_ended()` = `next()`, except **repeat one** replays the same song (the Next
  button still moves on). At the end of the list `finished` is set until a song is picked; `resume()` (Play while nothing
  plays) then goes to the first song added since, or starts the play order again (v.8.10.0). **Shuffle** keeps a separate random play order (`play_order()`) in which every
  song comes once per round; the shown list never moves; turning it on or picking a song starts a new
  round from the current song; with **repeat all** a new round is shuffled at the end, never starting
  with the song that just played. `upcoming()` (v.8.10.0) names the song `song_ended()` would go to, without going there; the
  next shuffled round is made then and kept (`_next_round`), so the answer holds. A `random.Random` can be passed in (tests).

**`eq_presets.py`** (plain data, no numpy/scipy; the bands and ready-made gains themselves: `core/sound/bands.py`): `BANDS` (the standard ten), `MAX_GAIN`, `MIN_BANDS`/`MAX_BANDS` (3/20), `MIN_FREQ`/`MAX_FREQ` (20 Hz/20 kHz), `MAX_BAND_SHARE`, `PRESETS`, `CUSTOM`. V5.0 helpers: `parse_frequency(text)` (whole Hz from `62`, `62 Hz`, `1.5k`, `1500`, `1.5 kHz`, `1,5k`; a `ValueError` with a plain sentence otherwise, `FREQUENCY_HELP`), `frequency_short` (`1.5k`, the box) / `frequency_name` (`1.5 kHz`), `interpolate(freqs, gains, at)` (straight lines on a log-frequency scale, ends held), `preset_gains(name, freqs)` (exactly the preset on the standard ten, else its curve at those frequencies, rounded), `preset_for(gains, freqs)`, `free_frequency(freqs)` (the log-middle of the widest gap, two significant figures), `usable_on(rate, freqs)`. `eq.py` re-exports `BANDS`, `MAX_GAIN`, `PRESETS`, `MAX_BAND_SHARE`. It exists so the page can read them when the window opens without loading scipy (a test checks that `eq_presets` and `eq_ui` load neither numpy nor scipy).

**`eq.py`** (numpy; scipy only once a band is in use; no Qt, no files; phase 4, used by playback since phase 5):
- `BANDS` 31, 62, 125, 250, 500, 1k, 2k, 4k, 8k, 16k Hz, ±`MAX_GAIN` (12 dB). Each band is an "Audio EQ Cookbook"
  **peaking filter** (`peaking(freqs, gains, rate)` → second-order sections), one octave wide (`Q` = 1.41); the
  bands run as one cascade in one `scipy.signal.sosfilt` call. Coefficients depend on the sample rate, so a new rate
  (another output device) needs a new `Equalizer`.
- **scipy loads late (V8.6.1):** importing `scipy.signal` takes 1.0-1.4 s on Windows, so `eq.py` imports only numpy;
  `load_filters()` imports `sosfilt` the first time a band is computed and `filters_ready()` says whether that happened.
  A flat EQ never needs it. `_drop_settled` returns at once when no band is in use and no slot is left
  over (it was ~45% of the flat-EQ cost).
- `Equalizer(rate, channels=2, gains=None, *, freqs=BANDS, limiter=True, volume=1.0)`: `process(samples)` takes `(frames, channels)` (or
  `(frames,)` mono) float and returns float32, up to a few ms fewer frames while the limiter works (`held`; `flush()` gives the
  rest at the end). `set_gains(values)` / `set_gain(band, dB)` (clamped); `set_bands(freqs, gains)`, `set_limiter(on)`,
  `set_volume(0..1)`; `gains`, `freqs`, `limiter`, `volume`, `preamp` (the cut at this volume, dB), `bands_in_use()`, `idle`,
  `passes_through` (flat, full volume, nothing held: an exact copy). One per stream, used from one thread (the sound thread).
- **Filter memory is kept between calls** (per band, per channel), so chunk size never changes the sound.
- **Slots (V5.0):** each band lives in a slot (frequency, target/start gain, filter memory, in use). `set_bands` keeps the
  slot of a frequency still asked for, adds a slot at 0 dB for a new frequency (it rises over the ramp), and sets slots no longer
  asked for to 0 dB (they fall over the ramp and are removed in `_drop_settled` once quiet). A retuned band is both at once (the
  old frequency fades out while the new one fades in): no click, because a 0 dB peaking filter with empty memory is exact.
  `_order` maps the bands (in the order asked for) to slots. Measured: adding, removing or retuning a ±12 dB band on a sine at
  its frequency leaves a burst 62-93 dB below the sound (the slider changes: 51-86 dB).
- **A band at 0 dB is not computed:** it joins the cascade when it leaves 0 dB (with empty memory, which is exact
  because a 0 dB peaking filter's memory is zero) and leaves once it is back at 0 dB and its memory is below
  `SETTLED` (dropping it earlier would click).
- **No clicks:** a change is spread over `RAMP_SECONDS` (50 ms) in steps of `STEP` (32) frames, counted from the
  start of the change (not the chunk). The level (volume and cut) moves sample by sample in dB over the same time, linearly to and from silence. A new change
  during a change starts from where the old one had got to (dragging a slider). Measured: 51-86 dB below the
  sound; 64-frame steps or 30 ms left a faint zipper at 1 kHz (about -51 dB), an instant change clicks (up to +3 dB).
- **Volume and boost share the room (v.8.24.0).** Before, an automatic preamp took the whole boost off the song at any volume, so
  three bass sliders at +12 left the bass 3 dB *quieter* and the rest 17 dB: people heard "the EQ does nothing". Now the volume is
  part of the sum (`level_db(boost, volume, limiter)`): `boost` is the highest point of the combined curve (`preamp_db`; overlapping
  bands add up, every band at +12 is +18.4), the volume leaves room, and only what does not fit is cut. Volume and cut together never
  pass `-boost`, plus `SQUEEZE` (3 dB) with the limiter; they bend towards it (`BEND`), so the top of the volume slider still does a
  little. Measured with made-up music, three bass bands at +12: at volume 8 % bass +14 dB and the rest unchanged; at 30 % bass +10,
  rest -4; at 100 % bass 0, rest -14 (physics: there is no room). More than ~3 dB of limiting is heard as squashing, so the
  limiter is a safety net, not a loudness maker.
- **The limiter (`limiter.py`, v.8.24.0)** looks 5 ms ahead and turns loud moments down before they come, both channels alike, instead of
  bending the samples (tanh before). Blocks of 32 frames, the need of the next 5 ms (maximum), release (20 ms hold, 0.12 s, and what
  the song needs all the time remembered over 1 s so it does not pump), then the mean over 5 ms: no sample passes `CEILING` (0.95).
  Distortion of a tone 6 dB too loud: at most 0.1 % (31 Hz), clipping it 23 %. It works only while a band boosts and lets go by itself
  afterwards. Cost: ~18 ms per second of sound while it works (~2 % of a core).
- **Not done on purpose:** compensating for neighbouring bands (solving the gains so +12/+12/+12 peaks at +12), which would change how
  every saved preset sounds; shrinking boosts near full volume (changes the curve).
- **Damaged files and silence (v.8.10.0):** a sample that is no number (possible in a damaged float WAV) used to stay in the
  filters and silence the rest of the song: it counts as 0, and none counts for more than `WILD` (v.8.24.0; the limiter would hush the song). Filter memory below `TINY`
  (1e-30) becomes 0: near-zero numbers cost the processor ~8x more during long silence.
- Bands above `MAX_BAND_SHARE` (0.9) of half the sample rate are switched off (the 16 kHz band at 32 kHz and
  below); their setting is kept.
- `PRESETS` (data, in `eq_presets.py`): Flat, Bass boost, Bass cut, Vocal, Treble boost, Loudness. Checked by ear on both computers in phase 5 and fixed.
- Speed (Mac): ~1 ms per second of 48 kHz stereo with every band on (without the limiter); a flat EQ only applies the volume. V5.0, measured with
  the gains changing on every call: 10 bands ~2.7 ms, **20 bands ~3.4 ms** per second of sound (about 0.3% of one core).
- Tests: `tests/test_eq.py`, `tests/test_limiter.py`: see section 12.

**`stream.py`** (no Qt): `ffmpeg_command(ffmpeg, path, rate, start)` →
`-ss <start> -i <file> -map 0:a:0 -vn -f f32le -ac 2 -ar <rate> -` (`-ss` before `-i` is a fast seek;
left out at 0). Always float32 stereo; ffmpeg resamples to the output's own rate.
`Decoder(path, rate, start)`: `start()` runs ffmpeg through `proc.stream_bytes` on a thread and keeps up
to `BUFFER_SECONDS` (1 s) ready (ffmpeg waits while it is full). `read(max_bytes)` never waits and
returns whole frames (`FRAME_BYTES` = 8). `decoded` once ffmpeg ended without an error (sound may still wait), `finished` once ffmpeg ended and everything was read; `error`
then holds a `MediaError` ("“x.mp3” could not be played. ffmpeg said: …") or `ToolMissing`. `stop()` kills
ffmpeg (process tree) and drops the buffer. `stop_in_background()` (V8.6.1) runs `stop()` on a helper thread
(`player-decoder-stop`) and returns it: the tree kill (then `taskkill /T /F`, ~240 ms on Windows; at once since v.8.10.0) stalled the sound thread at
every Next, Previous and seek. The tree kill stays on purpose: ffmpeg can be a launcher (Chocolatey or Scoop shim, as on
GitHub's Windows test computer) that starts the real one, and killing only the launcher left the real ffmpeg running.
`Feeder._stop_decoder` uses it (stand-in decoders without it stop at once) and keeps the threads in `_stopping`;
`_do_close` joins them, so closing the Player still waits until no ffmpeg is left. **Seeking = a new Decoder at the new position.** Seeks closer together than `SEEK_EVERY` (80 ms) after the last decoder start are merged (V8.6.2): the newest waits and `tick` starts it, so a held arrow key starts ~12 ffmpegs a second instead of ~30; a single seek starts at once. A waiting seek already counts as the position (v.8.10.0), and a song that ends meanwhile waits for it.
**Plain messages (V3.7):** `explain(name, lines)` turns ffmpeg's error lines into what the user reads, by `PROBLEMS`
("No such file or directory" → “x” could not be found (moved or deleted); "Permission denied" → not allowed to read it;
"Invalid data found" (also an empty file) → damaged or not a sound file; "matches no streams" → has no sound in it;
"Input/output error" → could not be read any more); anything else keeps "ffmpeg said: …". ffmpeg's own last lines stay in
`Decoder.details`, which the Feeder writes to the log. There is no "file exists?" check before ffmpeg: a missing ffmpeg
must win (it affects every song), and ffmpeg's "No such file" says the same thing.

**`output.py`:** (v.9.0.1: while something plays, Python's threads take turns every 0.5 ms, `_let_sound_go_first`: beside long work of another thread, such as ordering a set, the
sound thread waited up to 5 ms for each of its many turns, and the output ran dry.)
- `Feeder` (no Qt) is the playing logic. Commands arrive from any thread through `post(command, *args)`
  (`play(path, start)`, `next(path, token)`, `pause`, `resume`, `seek`, `volume` 0–1, `eq(gains, on)`, `stop`, `devices_changed`,
  `close`); `tick()` (every `TICK_MS` = 5 ms on the sound thread, while there is something to do) carries them out, looks at the outputs if a
  change is due (see below) and tops the sink up. A `MultitoolError` from any of these stops playback with its message (`_safely`). Events go out through `notify(kind, value)`: `state` (`stopped`, `connecting`,
  `playing`, `paused`), `position` (every `POSITION_EVERY` = 0.1 s, and at every start, seek and end),
  `ended` (path), `joined` (token), `error` (a message for the user), `device` (name of the output being opened), `format`.
- **Songs without a gap (v.8.10.0):** the page says what follows with `next(path, token)` (`AudioOutput.set_next`). Once the
  playing song is fully decoded (at most `BUFFER_SECONDS` before its end) `_prepare_next` starts the next one's decoder
  (`_ahead`), and when the last sample was read `_join` writes the new sound straight after it: same sink, same equalizer
  with its filters still ringing, same sample rate (every decoder resamples to the sink's). `_join_at` marks the place in
  the sink; when it has been **heard** `_joined_heard` starts the new song's time and sends `joined(token)`, with no
  `ended` and no state change. Until then the song is still the old one: a seek, pause, output change or stop there behaves
  as anywhere else (decoders dropped, `_next` kept, so it joins again). A changed `next` drops a decoder already started.
  A next song that fails before giving sound is dropped quietly: the old song sends `ended`, the page plays the next one and
  gets the reason. One that is only slow takes over when the old song is over and starts as soon as it has sound.
  Measured with ffmpeg on cut tones: WAV/FLAC exact to the sample, MP3, Ogg and Opus no jump; M4A/AAC files carry up to
  ~40 ms of padding at their end that ffmpeg does not remove. Tests: `tests/test_gapless.py`.
- **V5.0:** the `eq` command is `eq(gains, on, freqs=None, limiter=True)` (None = the standard ten); the Feeder keeps `_eq_freqs`
  and `_eq_limiter` too and calls `set_bands` + `set_limiter(on and limiter)` on the running equalizer. The equalizer exists while a song
  plays, on or off (off = flat bands), because it applies the volume (v.8.24.0: `volume` goes to `Equalizer.set_volume`; numpy is loaded
  when the sound thread starts). `held_back` (dB) tells the page how far a boost lowers the song (`AudioOutput.held_back`), worked
  out from the settings, so also while stopped. The sleep timer's fade is a second factor, on top (`volume(value, fade)`).
- **Quieter in a pause (v.8.24.0):** ~50 ms at the old volume wait in the paused sink; the sink itself plays that rest quieter
  (`_quieter_in_a_pause`, `_old_until`), then goes back to full level. The only use of the sink's own volume.
- **Frames held back (v.8.24.0):** the limiter keeps ~5 ms. `_feed` flushes them when the song's sound is over; before a join they stay in
  front of the next song (`_join_at` counts them), unless that one is late (`RUNNING_DRY`: 12 ms left in the sink).
  The `format` event becomes `AudioOutput.rate_changed(rate)`; the page passes it to `EqPanel.set_output_rate`.
- The Feeder remembers one gain per frequency (3–20 bands in the Player). Starting a song, seeking or moving to another
  output gives the filters fresh memory at the output's sample rate. The limiter defaults to on. Switching it off lets
  go within the limiter's release, and the whole boost that does not fit is then cut. Samples already in the output buffer finish playing
  with their original settings.
- The equalizer module is imported by
  `_load_eq`; `AudioOutput.preload_eq()` starts that import once on a plain thread (`_preload_eq`): the page calls it at
  every Play (only the first does anything) and, since V6.05, in `warm_up` when the EQ is on. `AudioOutput(preload_eq=True)`
  still preloads at creation for other callers; the page passes False and decides itself. Preloaded because importing scipy
  takes ~0.3 s warm on a Mac, 1.0-1.4 s on Windows (several seconds the very first time after installing) and must not
  freeze a playing song. If it is missing, `MultitoolError(NO_SCIPY)`: a plain message and playback stops.
- **scipy only when a band is in use (V8.6.1):** `_preload_eq` imports `eq` (numpy) and then `eq.load_filters()` (scipy).
  `_make_eq` waits for scipy only when the song starts with a band off 0 dB (unchanged; starting without the EQ and fading
  it in is the user's decision); a flat EQ starts at once. A band leaving 0 dB while a song plays goes through
  `_apply_eq`: if scipy is still loading on the background thread (`Feeder.filters_loading`, set by `AudioOutput`), the
  bands stay as they are (`_eq_waiting`) and `tick` tries again until it has loaded, then the usual 50 ms ramp; with no
  background load under way it loads in place (in practice only a missing scipy, which gives `NO_SCIPY`).
- **Idle sleep (V8.6.1):** after each tick the worker asks `Feeder.try_sleep()`: stopped (and the output closed) or paused, nothing queued, no
  output check due and no EQ setting waiting → the timer stops (it was 200 wake-ups a second, ~2.5% of a core, from
  `warm_up` on). `post` puts the command in the queue and, if the thread was asleep, calls `Feeder.wake` (the worker's
  queued `_wake` signal), which restarts the timer and ticks at once; a lock around both sides means a command posted at
  the moment the thread decides to sleep is never missed. Playing ticks every 5 ms as before.
- **Position** = where the decoder started + (bytes written to the sink − bytes still in the sink) ÷
  bytes per second, never below the start. A seek keeps the sink: up to `BUFFER_MS` of the old position
  still plays out first and is not counted.
- **Opening the output** (`_ensure_sink`, on the sound thread; a Bluetooth output can take ~2 s, which
  the `connecting` state covers): the system's **default output**, or the one the user chose (see "The Player's own
  output" below). `_formats` tries, best first: stereo before mono;
  the device's **own sample rate** (AirPods 48 kHz, Mac speakers 44.1 kHz), then `RATES` (48 and 44.1 kHz); **float32**
  before **16-bit** (V3.7 added the other rates and mono). ffmpeg always resamples to the rate the sink accepted, so nothing
  plays at the wrong speed; `to_output` mixes the two channels for a mono output and converts to 16-bit (`to_int16`, numpy)
  when needed; float stereo passes untouched. Every open writes one log line (`Sound output: <name>, float stereo at 44100 Hz.`;
  the name is in the system's language, e.g. "Altavoces del Mac"), and each refused format one more. Sink buffer
  `BUFFER_MS` = 40 ms. No output, or one that refuses every format → `NoSoundOutput` (a `MultitoolError`) with a plain message
  (`NO_OUTPUT`). The next song reuses the open sink; `stop` closes it, and so does `LET_GO_AFTER` (1 s) without playing
  (v.8.10.0): after the last song an open output could keep the computer from sleeping and Bluetooth headphones awake. A
  paused song keeps its (suspended) sink.
- **Following the system output:** `devices_changed` (from `QMediaDevices.audioOutputsChanged`) only schedules a look at
  the outputs `DEVICE_SETTLE` (0.15 s) later; more changes in that time push it back, so a burst (a Bluetooth output
  connecting) is handled once, on the final default (`_check_device`). It acts only when the default output is now another
  device (macOS reports a reconnecting device in two steps: it appears, then becomes the default). Playing or paused: the
  sink is reopened on the new default and decoding restarts at the current position (paused stays paused; `_reopen`). Not
  playing: the sink is closed and the next Play opens the new default. **No default at all:** if our output is still
  connected (`backend.has_output`) nothing happens; if it is gone, playback is **held** (`DISCONNECTED`).
- **Held (V3.7):** when no output can be opened (ours vanished with no replacement, the new default refuses to open, or the
  output keeps failing) the Feeder `_hold`s: it kills ffmpeg, closes the sink, keeps the song and the position, goes to
  `paused` and sends the message as an `error` event. Nothing then runs. `resume` (the Play button) opens whatever is the
  default by then and starts decoding at the kept position; if there is still nothing, it stays held with `NO_OUTPUT`.
  `seek` while held only moves the kept position. A new device appearing does **not** start playback by itself.
- **The Player's own output (v.8.8.0: music on the speakers while the computer's sound goes to the
  headphones for gaming):** the key with the output's name (icon `output`) at the end of the equalizer row opens a menu: "Follow the Windows default" (macOS on a Mac) and every
  output `QtBackend.outputs()` lists (`QMediaDevices.audioOutputs()`, read on the sound thread: `post('outputs')` sends an
  `outputs` event, and after the first request the list is sent again at every device change). A chosen output that is not
  connected stays in the menu, ticked, as "<name> (not connected)". Choosing posts `output(id, name)`; the page remembers it
  in the settings (`logic.output_choice` / `save_output_choice`: `output` = `{'id': hex, 'name'}`, damaged = the default)
  and sends it to the engine right after it is made, before the first Play. In the Feeder, `_target()` is the chosen
  output if `outputs()` lists it, else the default (a stand-in); `_ensure_sink` and `_check_device` use it, so a chosen
  output ignores default changes, a missing one plays on the default with one `note` event (`CHOSEN_MISSING`, a warning
  in the status line), and when it returns playback moves back at the same place (`CHOSEN_BACK`). The choice is only
  changed by the user. A chosen output that is listed but refuses to open (another app holds it alone) is treated the
  same way (`CHOSEN_BUSY`) and skipped for `BUSY_RETRY` (60 s) or until the outputs change, so each new song does not
  knock on it again. Not checked: whether macOS keeps a device's id across reconnects and restarts.
  `_do_output`: playing → `_reopen` there (the gap is the sink restart); paused → the sink is let
  go, the place kept, and the next Play opens the chosen output; stopped → the next Play opens it. With no choice nothing
  is listed and the default is followed exactly as before.
- **Recovering a broken or stuck output (V3.7):** `sink.state()` / `sink.error()` are polled in `tick` (PySide6 6.12 cannot
  deliver `QAudioSink.stateChanged`). A fatal error (`OpenError`, `IOError`, `FatalError`), or sound waiting in the sink
  with none played for `STALL_SECONDS` (1.5 s), makes `_recover` reopen the default output at the same place and log why.
  After `MAX_RECOVERIES` (3) reopenings in a row, playback is held with `NOT_RESPONDING`; `RECOVERED_AFTER` (2 s) of sound
  played after a reopening gives the count back, so a rare hiccup on a busy computer never stops the music. The stall timer
  only runs while something is waiting in the sink: a slow decoder (nothing to give) is a logged **dropout**, not a stuck
  output (the sink going idle while sound is still to come is logged as `Sound dropout N`).
- **Empty songs (V3.7):** a song that ends having given no sound at all, from its start, is an error (`EMPTY`: “x” could not
  be played: it has no sound in it), so the page skips it like a broken one instead of looping through it with repeat.
  A seek past the real end (tags say longer) just ends the song.
- `QtBackend` (created on the sound thread; it imports QtMultimedia, so that loads only on first play):
  `default_output()` → `Device(id, name)` (`own_rate(device)` asks for its rate, only when it is about to be opened: some drivers need over 0.5 s and Qt stops all of Python meanwhile, v.8.13.4), `has_output(device)` (still in `QMediaDevices.audioOutputs()`),
  `open(device, SinkFormat, buffer_bytes)` → `QtSink`.
  `QtSink` maps Qt's calls to `free`, `buffered`, `write`, `state`, `error`, `suspend`, `resume`,
  `set_volume`, `close` (stopped and freed on the sound thread). Tests use a fake with the same methods
  (`tools/player/tests/conftest.py`), driven by a clock the test moves.
- `AudioOutput(QObject)` (`log=`: where the Feeder's notes go; the page passes `PlayerTab._engine_log`, which writes
  `Player: …` to the app's log, thread-safe): owns the sound `QThread` (a `QTimer` there calls `tick`). `play`, `pause`,
  `resume`, `seek`, `set_volume`, `set_eq(gains, on)`, `stop` return at once; the signals `state_changed`, `position_changed`,
  `ended`, `error`, `device_changed` arrive on the GUI thread. **`close()`** (waits) stops the timer, kills
  ffmpeg and frees the sink on the sound thread, then ends the thread. The page calls it
  in `shutdown()` (window close) and imports `output` only in `warm_up` or on the first Play, never before the window is
  up (start-up rule).

**The page (`ui.py`, `PlayerTab`, V3.45).** Since V4.7 inside a frameless `QScrollArea`: when the equalizer and the list do not
both fit, the page scrolls and the list keeps `LIST_MIN_HEIGHT` (170 px, about five songs; `LIST_LOW_HEIGHT`, 124 px, while the sliders are closed) instead of shrinking to its header.
Columns via `core.columns.Columns` (Album fills the rest; Length right-aligned; hidden ones remembered). Top to bottom: Add files… (**Ctrl+O**) / Add folder… / Remove / Clear / **⋯**;
**Edit tags** / **Big view** / **Mini player** at their right (`OneLine`: icons alone when narrow); *now playing* (the cover, 140 px at first, title, "artist · album", **Edit tags**); the transport row (shuffle, previous, play/pause,
next, repeat in the middle of the page (v.8.2.0: equal stretch on both sides), the volume on the right: the speaker (mute, v.8.10.0) and the slider: `VolumeSlider`, a click sets it there and the strip is 28 px tall); the seek bar (elapsed, `SeekSlider`, total); the equalizer row; the search bar (`find.py`); the song tree (`COLUMNS`: Title,
Artist, Album, Length). The playing song is bold with three level marks on its small cover (v.8.2.0,
`levels.py`: `LevelDelegate` draws them, `LevelClock` moves them while playing and the
list shows, with motion on; still otherwise); its folder row shows the play mark. A song that failed is red with
the reason as a tooltip. The page ends with a status line. Play/pause is the only teal-filled
button. Icons are drawn in `core/icons.py` (`play`, `pause`, `previous`, `next`, `shuffle`, `repeat`, `repeat_one`,
`speaker`, plus `player` for the sidebar); shuffle and repeat are dim when off and teal when on.

**The cover's place and size (`coversize.py`).** Place (v.8.15.0, option `cover_place`: left, centre, right; Settings writes the same
option and `on_change` brings it here): in the centre cover, name and transport row stand under each other; at a side the cover is
as high as the other two together. Dragging the cover snaps it to the place nearest to it (`_snap`). When the list cannot keep
its least height with a 96 px cover in the centre (`centre_fits`), it is shown on the left meanwhile. What fits
(here and for the words of the top row, `layouts.words`) is always measured with `core.narrow.SCROLL_BAR` kept free: an answer that depends
on the page's scroll bar being there makes the two take turns for ever. Size (v.8.14.0): `Grip`, the cover's bottom right corner (seen while the mouse is on the cover), is
dragged; `CoverSize` keeps `wanted` (option `cover_size`, 96 px at least) and shows as much of it as fits (`fitting`: clear of the
play buttons, 160 px for the song's name, the list at its least height). It looks again when the window's size or the page's
layout changes, so a cover that made room for the equalizer's sliders grows back. Double-click: the usual size.
Top bar and Side column have a size of their own (`logic.COVER_SIZES`: `cover_size_top`, `cover_size_side`).

**The page's button layouts (`layouts.py`, `PlayerLayout`, v.8.17.0).** Settings → Look → Button layout: Classic, Top bar, Bottom bar, Side
column, Minimal. `ui.py` makes every part once, in a box of its own (`bar_box`, `head_box`, `seek_row`, `sound_row`, `foot_row`);
`arrange` chooses the layout, `CoverSize` the cover's place and size, and `put(place)` puts the boxes there.
- **Side column** needs its width, its height with the smallest cover (`side_needs`) and `PAGE_ROOM` for the list; else Classic shows and
  the choice stays saved. It stands on the right when the cover's place is the right one, on the left otherwise.
- **Bottom bar:** a cover in the middle is at the top of the page, one at a side in the bar. While it is dragged there it moves only
  when let go: moving a widget to another parent loses the mouse. In a narrow window the equalizer's row goes to the top.
- **The equalizer's row at the top** shares the buttons' line, or has a line of its own where that is too narrow (`_header_fits_bar`): it is
  never parted.
- **Minimal:** `add_lines` puts the hidden buttons in "…" (and Equalizer, which shows its row; Sound output, its own menu).
- The equalizer's row (`EqPanel.header`) stands apart from its sliders in Top, Bottom and Side; the sliders open over the list.
- The big view puts Classic back first, so it is the same in all five. The Tab key follows the page as it is read (`_order_tabs`).
- Never use Qt's -1 ("no idea") as a height (`coversize.least_height`): the page then flashes between two sizes (v.8.16.2).

**The equalizer panel (`eq_ui.py`, `EqPanel`, V3.65)** sits between the seek bar and the list; no sound or scipy in it (the page builds it
when the window opens). **Since v.8.1.0 (redesign step 2)** one header row that is always visible: the **Equalizer** switch
(`widgets.Switch`, `eq_switch`), the preset menu and a quiet **Adjust bands ›** (`widgets.FoldButton`, `toggle_button`; the ›
turns to point down while open; the equalizer works either way), then the limiter note and, from 3 dB on, "Boost lowers the volume
by 9 dB" (`room_note`, v.8.24.0). Moving a slider or choosing a preset while the equalizer is off turns it on (`_turn_on`; not Flat or Reset). Adjust bands folds out `bands_widget`, a
framed panel (`QFrame[role="panel"]`): the bands on the left, a thin divider (`QFrame[role="divider"]`), and on the right the
**Limiter** switch, **Reset**, **Add band**, **Remove …** and **Standard bands** one under another. When the bands at their
narrowest (`BAND_MIN_WIDTH`) and that column don't both fit, `_arrange` puts the tools in a row under the bands (the standard ten
at 960×600), but only if that row fits, so the page never widens and flips back. The band block is as tall as the tools column, so
the sliders grow into that room. Before v.8.1.0 the row read: Show/Hide equalizer, EQ off | EQ on (`Segmented`), preset, Reset,
and the band buttons and a Limiter check box joined it while the sliders showed (history below). The ten `BandSlider`s (hidden at first, not
remembered between runs) are in a block at most 900 px wide: the dB value above (`+3`, `0`, `−3`; dim at 0) and the frequency below
(`31 … 500, 1k … 16k`). A `BandSlider` is a `QSlider` drawn by hand (`paintEvent`, own mouse handling: a click jumps there, dragging
follows; Up/Down 1 dB, Page Up/Down 3 dB, Home/End −12/+12; since V4.0 Left/Right also move a focused band 1 dB, see `keeps_key`): a faint line at 0 dB
across the whole column (the ten columns touch, so it reads as one line), a grey track, a teal bar from 0 dB to the handle, a white
handle. With EQ off the sliders are drawn in `border`/`faint`/`muted` but stay usable. Whole dB, ±12.
- **V5.0 bands and limiter.** The header is a `core.flow.FlowRow` (it wraps): Show equalizer, EQ off|on, preset, Reset, **Add band**,
  **Remove …**, **Standard bands** (these three show only while the sliders are shown: they act on them, and hiding them keeps the
  row on one line at 960×600), the **Limiter** check box (ticked = on; a check box because a two-part switch made the row wrap and
  the page scroll at 960×600) and, while the EQ is on and the limiter off, the warning-coloured note "Limiter off: loud parts can
  distort". The bands are `BandColumn`s (value, `BandSlider`, a `QLineEdit[role="band"]` frequency box), made as needed and reused
  (column *i* always shows band *i*, low to high), inside `bands_scroll`, a `QScrollArea` that scrolls sideways when the columns
  (`BAND_MIN_WIDTH` 52, `BAND_MAX_WIDTH` 90 px) do not fit; its height is set to the columns plus the scroll bar only when needed.
  Under it `band_note` (error colour: a refused frequency) and `rate_note` (warning colour: bands above `MAX_BAND_SHARE` of the
  output's rate are off there). A typed frequency (`editingFinished`: Enter or leaving the box) is parsed; wrong or taken = note +
  old text back, nothing sent; else the bands are sorted again and the box keeps the focus if it had it. **Remove** acts on the
  band last clicked or focused (`_picked`, via an event filter on press and focus-in) and names it ("Remove 1.5 kHz"); Add/Remove
  are greyed at 20/3 bands with a tooltip saying why (`ADD_FULL`, `REMOVE_FEW`, `REMOVE_PICK`). **Standard bands** reads the
  current curve at the ten standard frequencies (`interpolate`). Switching the limiter off keeps it on (the switch slides back:
  `Switch.checkStateSet` moves the thumb even while signals are blocked) and calls `ask_limiter_off(yes)`:
  a `QMessageBox` opened with `open()` (never `exec()`), "Turn limiter off" / "Keep it on" (default, escape and focused); `yes()`
  runs only on "Turn limiter off". Ticking it asks nothing, nor does `set_state` (remembered settings). The limiter box is greyed
  while the EQ is off. `freqs()`, `limiter()`, `set_state(gains, on, freqs=, limiter=)`; the page sends
  `set_eq(gains, on, freqs, limiter)`.
- `EqPanel.changed(gains, on)` is emitted for every change the user makes (slider, preset, Reset, on/off), never for `set_state`
  (which loads remembered values). The **preset menu** shows the preset the sliders match exactly, else **Custom** (an entry that
  exists only while it applies), so Reset or moving a slider back onto a preset shows its name again; choosing a preset sets the
  sliders. Accessible names follow the value (`62 Hz, plus 3 dB`, `250 Hz, minus 5 dB`, `1 kHz, 0 dB`); the menu is
  `Equalizer preset`, the switch `Equalizer on or off`.
- The page forwards `changed` to `AudioOutput.set_eq` and starts a 0.4 s timer that saves the settings; on the first Play it
  sends the current state before the `play` command, so the first song already has it.
- **Size:** the sliders like 96 px of height but shrink to 56 px. Since V4.7 the list keeps `LIST_MIN_HEIGHT` and the page scrolls
  when that and the sliders do not fit (a 960×600 window leaves 504 px; a test checks that the list keeps its height and the
  page scrolls with the sliders shown, and does not with them hidden).
- **Play buttons elsewhere (V3.55):** `play_files(paths, now)` (called by `window.route_play`) loads the songs like
  `load`; with `now` they go right after the playing song (`Queue.play_next`) and the first one starts, otherwise they
  join the end (`Queue.add`) and nothing is interrupted. The other tools' buttons: Download has a narrow last column
  (`PLAY_COLUMN`) with a Play button per row (only while the file or album folder exists; a playlist's own row plays
  its songs; never on rows of a Get artwork run, V6.45; `_playable(row)`), Library `play_selected` (plays the saved file, warns about unsaved edits), Convert
  `play_outputs` (converted files only, button greyed until something is converted), BPM & Key `play_selected`.
  Each has a right-click Play / Add to queue. Messages go in each page's own status line (no dialogs).
- **Adding songs** (`accept_files`, drag and drop, the buttons): `logic.load_many` runs as a `Job` (title "Add N
  item(s) to the Player", `ask_before_close=False`): `media.collect` for folders, `load_track` per file in parallel; what
  cannot be played (a picture, a missing file) is named in the status line, not in a dialog. Videos are accepted: their
  sound plays. The same file may be added twice. Songs are added at the end.
- **The last list comes back (v.8.10.0; `reopen.py`, `remember.py`; user's switch in Settings → Player, on; before, on purpose
  not, because of slow starts and moved files):** `warm_up()` (the window is up) reads `player-list.json` (next to settings.json: per song path, title,
  artist, album, length, cover, folder; then the current song, place, `finished`, `own`) on a thread and `reopen()` shows it.
  No song file is opened or checked: one on a drive that is not there stays and says so when played. The song is **held**
  (`_hold`, `_held`): shown as paused at its place while the engine has nothing and the output stays closed; Play starts it
  there, seeking moves `_held`, and late news from the engine is ignored meanwhile. Saved 2 s after a change
  (`_look_ahead` and a pause call `LastList.changed`) on a thread, atomically, and in `shutdown`; never before the old list was
  read. An empty list has no file; a damaged file is ignored with a note.
  **Started by songs from Explorer/Finder** (`open_files` before the list is back): they play alone and the file stays as it is
  (`aside`); `bring_back()` adds the old songs after them. When the user adds songs of their own, the old file becomes
  `player-list-earlier.json` and the new list is saved. A list of nothing but opened songs (`own` false) is not kept aside.
  Songs added or played before the list is back stay after it. 5,000 songs: read 30 ms on the thread, shown in 0.22 s.
- **Working on the list (v.8.10.0; `listmenu.py`, `ListMenu`):** right-click (or the menu key) → Play, Play next, Move to
  top / up / down (**Alt+Up / Alt+Down** in the list), Edit tags, Send to ▸, Show in Explorer/Finder, Remove; shown with `popup()`, never
  `exec()`. *Play next* = `Queue.bring_next` (with shuffle on only the order of play changes; no folder is split, see below). Moving works on rows: a song
  moves inside its folder and leaves it at its edge (`folder = None`), so a folder row is never split; a folder row moves with
  its songs. Up / down takes the neighbour row across (~15 ms at 5,000 songs) and then `Queue.reorder` + `rows_moved()`; a move
  that joins two parts of a folder is redrawn. **Undo** (**Ctrl+Z**, the button beside the message, the ⋯ menu; last 20): Remove
  and Clear `remember()` the list as it was and `Queue.put_back` puts the songs after the neighbours still there; if the
  current song went with them and nothing plays now, it is held paused at its place. `_say(text, action=(words, slot))` shows
  one small button beside the status message until the next message. The **⋯** button on the add row holds what is not
  needed every day.
- **Folders stay whole (v.8.25.2, `Queue._detour`):** songs put in while a song in the middle of a folder plays (opened from Explorer or
  Finder, Play on another page, Play next) stand *above* that folder's rows. They still play next, and then the music goes back:
  the queue keeps the song it left after and the songs on the detour, and `play_order()` has them in the order they play in, so
  Next, Previous, `upcoming`, `still_to_come` and repeat need nothing of their own. It ends when the music has gone past the song it
  went back to, when another song is picked, or when the songs are removed or moved by hand; it is saved with the list
  (`SavedList.detour`). An opened song already in the list on its own gets one too (`play_between`).
- **Dragging (v.8.20.0; `dragging.py`, `RowDrag`):** event filters on the list, not Qt's drag and drop (that moves rows itself, and dropped
  files belong to the window). A plain left press on a row that ends up selected, moved past `startDragDistance`, starts it; moves
  are taken from Qt, which would select every row passed. `place()` turns the mouse into "before row n of this folder" and
  `DropMark` draws the line and the tag; at a folder's first or last place only its own songs go inside, others go beside the whole
  folder. `ListMenu.move_to(parent, at)` does the move: a song in the middle of another folder gets `folder = None`, which splits
  that folder's row in two (the one way left to do that); back in its own folder (`belongs`) it joins it again. Undo step: `Moved` (the order and the
  songs' folders). Off while finding. A drop in 5,000 songs: ~80 ms. The shuffled order never changes by it (the message says so).
- **The line above the list (v.8.20.0; `listhead.py`, `ListHead`):** the search bar, the button to the playing song and the one for a taller list.
  Its `times`, "9 songs · 35 min · 26 min left" (`total_length`, `still_to_come`: none with repeat on), stand in the page's last line under the list (v.8.39.0).
  `refresh()` runs in `_look_ahead` and `_update_buttons` (~0.1 ms at 5,000 songs); the position only changes the time left. The times
  give way to a message there (`fit_times`); in a narrow window a search takes the whole line above. Folder rows show their length (`_folder_lengths`).
- **How the rows look (v.8.21.0; `rowlook.py`, `QueueTree`, `SongDelegate`):** the playing row's tint is decided while drawing, so a song
  change touches no other row (songs that are past were dimmed until v.8.25.0: they looked unplayable). `_show_order()` (from
  `_look_ahead` and `_update_buttons`) tells the list. `TINT` stays lighter than a selected row; a test checks the words on it in every skin.
- **Folder rows (v.8.23.0):** `QueueTree.folder_cover` finds the first song with a cover (kept until rows come, go or move); a folder at
  the top that holds folders keeps its icon. `shown_playing` is the row that stands for the playing song: its own, or the closed folder it is in
  (tint and moving marks). Option `folder_rows` (compact, roomy; no setting any more since v.9.1.1): every row is higher then (v.8.23.1; before, only
  folders, so a list of loose songs did not change); `LevelDelegate._two_lines` draws a folder's words. `Skin.plain_queue`: no stripes, faint lines (`draw_line`).
- **The bars beside the cover (v.8.35.0; `visualizer.py`, `soundtap.py`):** while they are seen the Feeder has a `SoundTap`. In `_feed` it only gets a reference to each
  piece after the equalizer, and how many frames are still to be heard (`_pending` + `sink.buffered()`); `latest()` then finds the 2,048 frames heard last on
  the window's thread, so the bars fit what is heard, not what is written. (What a Bluetooth device holds back itself nobody tells us.) `Spectrum`: bands from
  45 Hz to 13 kHz, evenly spaced in octaves, +3.2 dB an octave from 200 Hz; the volume is taken out again. `Visualizer._rooms` cuts the free room beside the
  cover from what stands there; two `Bars` widgets lie exactly in it, so nothing else is redrawn but the page's ground. 30 pictures a second; after a late one
  the next is left out. Hidden page, minimized, switched off, no animations: no timer and no tap. Option `visualizer`.
  **In the same picture as the cover (v.8.39.0):** `_Content.placed` calls `arrange` when the page's layout stands and before it is drawn (a timer came one picture
  late), and another number of bars takes over the levels (`visuals.resampled`) instead of beginning at zero. A test looks at every picture drawn while resizing.
  **Its looks (v.8.37.0):** `core/visuals.py` holds the choices (`look_of`: `visualizer_shape`, `_colour`, `_speed`, `_low`, `_colours` in the section `player`; the
  one size is the former "Thick", since v.8.40.0; `_low` brings the bars beside the cover down to the size of the rest, `visuals.evened`), the colours (`Paint`: three stops and how they fade) and the drawing (`Side`). `core/covercolours.py` finds up to three
  colours of a cover: 40 × 40 pixels, grouped by hue and brightness, at least `APART` from each other, `readable` on the page's ground (about 4 ms, once a song and
  only with "Cover colors"). `Visualizer.set_cover` lets them go over as the cover does. The preview in Settings (`app/visualizer_settings.py`) uses the same `Side` with
  made-up sound and runs only while it is seen. Measured, 1920 × 1030, share of one core: bars 9-12 %, wave 6-10 %, dots 11-17 %.
  Measured on the PC (30 December 2026, a hidden window, 8 s each, three times): about 11 % of one core more than without (0.5 % of the whole processor), no dropouts;
  0.5 ms of it a picture is ours, the rest Qt drawing the page's ground again.
- **The size grip (v.8.33.0; `rowsize.py`, `RowSize`):** a child of the list's header; `ListHeader.lead` moves the word "Title" aside for it. Option
  `row_cover` (px, 20-96; None: the usual size, which a double-click brings back: compact, or roomy where `folder_rows` still says so from before v.9.1.1, when it was a setting). It sets `cover` on
  both of the list's delegates (`rowlook.row_height`: one rule for all sizes; Qt gives every row the height of the first) and lays the list out again,
  with the row that was at the top when the drag began back at the top. Pictures of the rows on their way (`rowfold`, `rowshift`) are ended first. The letters grow with the row
  (`text_growth`), the Length column with them. While dragging, `Thumbs.hold` keeps covers from being read again at every size: those at hand are stretched, and read once it is let go. About 6 ms a step with 5,000 songs.
- **File info (v.8.25.0; `fileinfo.py`):** right-click → File info…, Ctrl+I (nothing selected: the playing song). `facts` words what ffprobe
  says (tested without a window), `FileInfo` reads on a helper thread. A bit rate the file does not state is the whole file's, as "about".
- **Buttons on the row under the mouse (v.8.21.0; `rowbuttons.py`, `RowButtons`):** one pair for the whole list, over the end of the title.
  After a click they stay, doing nothing, for as long as a double-click lasts: the next song has moved under the mouse.
- **Taller list (v.8.21.0):** `toggle_tall_list`, setting `tall_list`: `PlayerLayout.show_parts` hides the cover and the name (not in Side
  column, nor in the big view). The button is in `ListHead`.
- **Following (v.8.20.0; `follow.py`, `Follower`):** `_mark_playing` calls `song_changed` for another song, and the list scrolls to it unless the
  person scrolled it out of sight (wheel, keys, scroll bar: `following`). A closed folder is not opened, the list goes to its row;
  the button and **Ctrl+L** (`go`) do open it, and leave the big view and the search. `_refill` keeps the scroll place (`redrawn`).
- **Search (v.8.10.0, always shown since v.8.11.0; `find.py`, `FindBox`):** a pill-shaped bar at the left of the line above
  the list (`ListHead`), hidden only in the big view; **Ctrl+F** goes to it (Esc or ✕ empties it, Esc in an empty bar goes to the list; Enter
  plays the first match, Down goes to the songs). Every word must be in the title, artist, album or file name
  (`PlayerTrack.find_text`, `logic.folded`: no accents, capitals, or curly quotes). The bar shows "3 of 9 songs"; `NoMatch`
  says in the list when there is none. It only hides rows, never the queue: `apply()` runs again after rows are added, taken
  or redrawn; folders with a match open and go back afterwards (`_open_folders` is not touched meanwhile);
  `selected_tracks()` leaves hidden songs out, so Remove on a folder row takes only what is shown; moving is off while
  finding. ~25-50 ms per letter at 5,000 songs on a fast PC.
- **Small covers (v.8.11.0; `covers.py`, `Thumbs`):** `LevelDelegate` draws a 24 px rounded cover before each title (20 px in
  the skins with low rows; 32 px in roomy rows) and asks `Thumbs.get` for it while drawing, so only songs on screen are read: one thread, the last
  asked first, at most `WAITING` waiting; the thread ends when nothing is left. The last `KEPT_BYTES` (32 MB) stay in memory, none on disk
  (a number of covers until v.8.33.0: at 96 px on a sharp screen 1,000 would be 150 MB).
  No cover, or one that cannot be read: a quiet rounded square with a note. The playing song's cover is darkened under white
  marks. A cover changed in the file afterwards shows once the song is added again or the app restarts.
- **Playlist files (v.8.10.0; `core/playlist.py`):** `logic.load_many` takes `.m3u8` / `.m3u` like files (Add files, drop, Open
  with), in their order, a repeated song twice; what is missing or a web address is counted in the "Not added" note. A
  playlist inside an added folder is left alone (its songs are there already). ⋯ → *Save the list as a playlist…* asks for a
  name and saves the whole list (also what Find hides) in a job into `Playlists`; the message offers *Show in Explorer*. The
  app does not register itself for playlist files with Windows or the Mac.
- **Media keys (v.8.10.0, Windows only; `mediakeys.py`):** Play/Pause, Next and Previous through `RegisterHotKey` on the main
  window. `warm_up()` makes `MediaKeys` only in a real Windows window (`available()`), so tests and pictures never take the
  user's keys; tests use a fake. `_update_buttons` calls `update()`: the keys are held while a song plays or is paused, not
  for a list that only came back, and given back on stop, switch off and close. `WM_HOTKEY` → `titlebar.native_event` →
  `MainWindow.hot_key` → the page's `hot_key` → a moment later the same slots as the buttons. A key another program has is
  only logged. Not covered: buttons on Bluetooth headphones (they go through Windows' own media session).
- **Sleep timer (v.8.10.0; `sleep.py`, `SleepTimer`; ⋯ → *Sleep timer*):** 15 / 30 / 45 / 60 minutes, or after this song. What is
  set shows at the right end of the status line (moon icon); a click turns it off. Minutes: the last 20 s get softer, then
  pause, then the volume is back (the engine takes orders in turn). The fade is `factor` in `send_volume()`, the one place that
  tells the engine how loud to play; the slider and the saved volume never move. After this song: `_look_ahead` tells the
  engine that nothing follows, and `_song_ended` holds the next song paused at its start (`_rest`). Not kept between starts.
- **Mute (v.8.10.0, VIS-18):** the speaker left of the volume slider, or **Ctrl+M** (⌃M on a Mac; a plain M goes to a song in the
  list). `send_volume()` sends 0; the slider and the saved volume stay, moving the slider turns the sound on, and at 0 the
  speaker brings back the last volume heard. The compact views' speaker follows (`silence_shown`). Not kept between starts.
- **Recent folders (V3.8; the menu says "Recently opened folders" since v.8.30.0):** `player.recent_folders` in settings holds the five most recently added folders,
  newest first. The arrow on the Player sidebar button lists them. Choosing one adds it to the queue, while
  choosing a folder that has moved or gone away removes it from the list and shows a message.
- **Playing:** `_ensure_output()` creates the `AudioOutput` in `warm_up()` (V6.05) or on the first Play
  (`_create_output` is the one place tests replace with a fake sound card) and connects its signals. **`warm_up()`**
  creates it early: the sound thread loads Qt Multimedia and makes the backend in the background (~70 ms of the first
  Play before), and the EQ maths start loading if the EQ is on. It never opens the output device (that waits for a song:
  opening it early can wake Bluetooth headphones and keeps the output busy; the first open still costs ~40 ms on the Mac).
  Measured (Mac, `perf/open_timing/drive.py`): app open, first song 132 ms EQ off (was 201) and 135 ms EQ on (was 501);
  cold open 532-549 ms EQ off (was 585-613), 911-932 ms EQ on (was 964-990). Window stall around the warm-up 13-16 ms
  (EQ off) / ~21 ms (EQ on), 6-9 ms without. Memory: ~+10 MB (Qt Multimedia) early; with the EQ on ~+100 MB peak (numpy,
  scipy) at ~1 s instead of at the first song. Tried and dropped: importing the EQ maths at the very start of a cold open
  (window shown 0.35 s later for 30 ms earlier sound: one Python thread runs at a time). Double-click a row = play it. `toggle_play` (button and
  **Space**): pause / resume / start the current song / start the first; `is_playing` counts
  a press the engine has not answered yet (`_wanted`, v.8.14.0), so quick presses alternate. **Left / Right** = 5 s back / forward
  (`skip`, only while the page is shown) **unless the focused control keeps the key** (`core.widgets.keeps_key`, V4.0: a
  button reached with Tab keeps Space and the arrows, a slider or folder row keeps Left/Right). **Enter** (and the keypad's)
  plays the focused song or opens/closes a focused folder row (`_play_current`, a `WidgetShortcut` on the list: Qt on a Mac
  treats Enter in a list as "rename", so the list's own `activated` signal cannot be used). The seek bar (`SeekSlider`) has
  `TabFocus` (Tab only, so a click leaves no outline) and its own keys: Left/Right/Down/Up ±5 s, Page Up/Down ±30 s, Home =
  start, End ignored; each emits `sought` like a mouse release. Its accessible description is "1:05 of 3:40", updated once a
  second. Previous
  restarts the song if it has played more than 3 s (`RESTART_AFTER`), else goes to the song before. Seeking past the end
  is held 0.5 s before it. `_asked` is the place last asked for (a start or a seek) until the engine reports it: skips add
  to it (`_place()`), so fast or held presses all count, and older positions still on their way are left out, so the bar
  never jumps back (v.8.10.0). Play/Pause while connecting pauses as soon as the output is open. A song that ends starts the next (`Queue.song_ended`, so repeat modes work); the last one stops
  and the bar returns to 0:00.
- **What follows (v.8.10.0):** `_look_ahead()` tells the engine the queue's `upcoming()` song; it is called after every start and
  after everything that changes the list, shuffle or repeat (**call it after any new way of changing the queue**; it only
  sends when the answer changed). `_song_joined(token)` moves the queue on. Numbers up to `_stale_token` are about an
  earlier song (Next, a pick or Stop came just before) and ignored; an older number than the last one sent means the queue
  changed while the join was already in the output (its last 40 ms), so the right song is started instead.
- **Errors:** the engine's message is shown in the status line (red) and written to the log. If it names **the current** song
  (it starts with `“<current file name>”`, as the decoder's messages do) that song is marked (`track.problem`, cleared once
  it is heard after all), and the next one starts; if
  **every** song in a row fails (`_failures` reaches the list length; only a song that plays to its end resets it) it stops
  instead of looping. Other problems (no sound output, the output gone or held, ffmpeg missing) do not skip, since the next
  song would fail the same way; a held output shows as **paused** (Play carries on).
- **Stale events (V3.7):** events come from the sound thread through queued signals, so one about the previous song can arrive
  just after Next was pressed. `_song_ended(path)` ignores a path that is not the current song's, and `_error` only blames the
  current song if the message names it. Without this, a song ending as Next was pressed skipped one song too many.
- **Connecting:** `device_changed` → `_device_changed(name)`: while connecting the status line names the output
  ("Connecting to “AirPods Pro”…"); it is cleared once the song plays.
- **Cover:** read with `tags.read_cover` and decoded by `decode_cover` on a small thread (`player-cover`), then shown when it
  arrives (only if that song is still the current one). v.8.6.1: decoding moved off the window's thread (a 3000 px JPEG
  took ~50 ms there, a PNG ~150 ms). `decode_cover` uses `QImageReader.read`, which lets other Python threads run
  (`QImage.fromData` holds Python's lock for the whole decode, so the sound thread would stall just the same), reads a
  JPEG straight at the smaller size, keeps covers at most `cover_limit()` px (the largest screen's shorter side in device
  pixels, at least `COVER_LIMIT` 1024: the big view never shows more) and hands over a `QImage` in a format the screen
  draws without converting (QPixmap may not be made off the window's thread). The mini player and the sidebar panel
  (`compact.py`) take the same picture from `cover_image`. Tests: `tests/test_list_speed.py`.
- **Marks and redraws (v.8.6.1):** a song change calls `_mark_playing`, which re-marks only the song that had the marks
  (`_marked`), the new one and the folder rows whose play mark changes (`_marked_groups`); `_mark_all` (every row) is
  left for a theme switch. When songs are opened or played from another tool, `_loaded` sends the play command
  before the list is updated, then `_show_added` appends rows (songs at the end) or redraws. Measured on Windows at
  2,000 songs: play command 480 ms → 0.1 ms, a song change 95 ms → 0.6 ms (`tests/test_list_speed.py` checks every
  shortcut leaves the list exactly as a full redraw).
- **Edit tags:** `ctx.bus.send('library', [path])`; a plain message if the file is gone, or Library's busy message. Library
  then **selects that song** (also when it was already in the list; `LibraryTab.accept_files` remembers the files given and
  `select_paths` selects them after loading, opening a closed folder row). The Player has no tag editor of its own.
- **Removing songs (V4.6, UX-04):** removing a song that is not the current one leaves the now-playing title, cover, length,
  seek bar and sound alone (before, it showed "Nothing playing" while the song kept playing). Removing the current song stops
  it as before. v.8.10.0: only the removed rows leave the list (`_take_rows`; it redraws when a redraw would arrange the rest
  differently, `_as_redrawn`, or for more than `MANY_ROWS`), and the neighbouring song is selected (`_neighbour`), so
  Delete can be pressed again; a closed folder row is then only the keyboard's place, never selected by itself.
- **Long lists (v.8.10.0):** after `BIG_LOAD` (500) songs or more go in at once, `gc.freeze()` leaves everything there is out of
  Python's memory checks, which held the sound thread up to 89 ms on a busy PC with 5,000 songs (the output holds 40 ms).
- `now_playing(title, playing)` tells the window what plays (emitted from `_update_buttons` when it changes).
- **Big view (V4.9):** **Big view / List view** (a ghost button after Edit tags, **Ctrl+B**, ⌘B; tooltip and accessible name
  follow the state) switches `big_view`. `_apply_view` hides the small cover and its words, the EQ panel and the list, and shows
  `big_panel`: a `nowplaying.CoverView` (stretch 1: the largest square its room allows, at the bottom centre; scaled each time
  from the `QImage` as read (at most `cover_limit()`, see Cover), cached per size, never from a shrunk copy; without a cover a `surface` square with a `line` edge,
  no text), then `LinesLabel`s for title (`big_title` role, 22 pt), artist (`big`, 14 pt) and album (`big_dim`, 12 pt), centred,
  at most two lines each, the last ending in "…" (the whole text in the tooltip and the accessible name, "Song playing: …").
  The add row (`add_row`) is hidden only while the list has songs, so an empty big view still offers Add files…/Add folder…;
  drops and Ctrl+O work in both views. Transport, seek bar, volume, Edit tags and the status line stay. Remembered as
  `player.big_view`. `nowplaying.COVER_MIN` (120 px) keeps the 960×600 window from scrolling (a test checks 960×600 and
  1440×900, also with 30% wider text). The same song starting again (repeat one, Previous) keeps its cover instead of
  reading it again. The normal view's title and "artist · album" are one-line `LinesLabel`s too (V4.9 fix: a long name made
  the page 118 px wider than a 960×600 window). A `LinesLabel` that is not on screen holds its whole text (no width yet).
- **Into the big view and back (v.8.36.0, `coverflight.py`):** `set_big_view` gives `motion.blend` a `CoverFlight` (`moving=`): both covers are left
  out of the two pictures (`CoverView.away`) and the flight draws the one cover from place to place over them, 350 ms (`motion.COVER`). Turned
  round, the next flight begins where the last one is. `tab.flight` is None when nothing moves. The bars (`visualizer.py`) travel with it (v.8.39.0): the flight
  draws them between their two places (`Side.paint_at`), still moving with the sound; in the big view their room is what is free beside `CoverView.square()`.
- **Mini player (V7.55, `mini.py`, every text in `mini_texts.py`):** `MiniPlayer(tab)`, a `QWidget` with no parent and
  `Qt.Tool | WindowStaysOnTopHint` (off the taskbar/Dock, stays while the main window is minimised or in the tray;
  `WA_MacAlwaysShowToolWindow` so a Mac does not hide it when another app is in front). V7.65: also
  `FramelessWindowHint` + `WA_TranslucentBackground`; `paintEvent` draws the rounded panel (`RADIUS` 10, `surface`,
  `border` line); a left press on an empty spot (labels and the cover take no clicks) calls
  `windowHandle().startSystemMove()`, or moves it by hand in `mouseMoveEvent` where that returns False; `close_button`
  (× icon `close`, next to the title) closes it. Built by
  `PlayerTab.show_mini_player()` the first time (Mini player button after Big view, `MINI_KEYS` Ctrl+Shift+M / ⇧⌘M, the
  tray menu through `MainWindow.mini_player_entry()`), then kept hidden; `toggle_mini_player()` opens/closes it.
  It owns no state: its buttons call the page's `toggle_play`/`previous`/`next`/`seek`/`skip`, its volume slider sets the
  page's (which saves it and tells the sound thread); it redraws from the page's signals `shown` (end of
  `_update_buttons` and `_show_cover`: song, cover via `cover_image`, Play/Pause, enabled buttons; the title bar always says "Mini player")
  and `position_shown` (from `_position_changed`), and the page's volume slider. **Show the full window** emits the
  page's `full_window_wanted` (the window: `show_player_window`) and closes. Keys (window shortcuts of its own): Space,
  Left/Right ±5 s, Ctrl+Left/Right previous/next, Up/Down volume ±5, Esc and Ctrl+Shift+M close. Place: saved on every
  close as `player.mini_pos` [x, y]; reopened there only if its top 30 px are mostly on an attached screen
  (`mini.on_a_screen`), else 24 px from the primary screen's bottom-right. Fixed 380 px wide, height from its contents.
  `shutdown()` closes and deletes it. Tests: `tests/test_mini.py` (12) and the tray entry in `tests/test_tray_autostart.py`.
- **Closing:** `shutdown()` (called by `MainWindow.closeEvent`, also on the page's own `closeEvent` and `aboutToQuit`) saves
  the volume, closes the mini player and calls `AudioOutput.close()`.
- **Settings section `player`:** `volume` (0-100, default 80), `shuffle`, `repeat` (`off`/`all`/`one`), `recent_folders`
  (up to five paths, newest first; V3.8), `big_view` (V4.9, default false), `mini_pos` (V7.55, [x, y] or null), and since V3.65 `eq_on`
  (default true) and `eq_gains` (ten whole dB values, default all 0); since V5.0 `eq_bands` ([[Hz, dB], …], 3-20 pairs) and
  `eq_limiter` (default true). `eq_options()` returns `{'on', 'gains', 'freqs', 'limiter'}`: `eq_bands` when valid (sorted; whole Hz
  20-20,000, all different; gains whole within ±12), else the old `eq_gains` on the standard ten (migration), else flat.
  `save_eq` writes `eq_bands` and, while the bands are the standard ten, `eq_gains` too (an older version still reads it).
  `logic.options()` and `logic.eq_options()` always return
  valid values (anything damaged falls back; gains are rounded and kept within ±12). The preset is **not** stored: it is worked
  out from the gains (`eq_presets.preset_for`), so the menu can never disagree with the sliders. Volume and EQ are saved 0.4 s
  after the slider stops, and at once when the window closes.
- **The user's own EQ presets (v.8.8.0):** `eq_custom` = `[{'name', 'bands': [[Hz, dB], …]}]`, read by `logic.custom_presets()`
  (always valid: entries with a damaged name or bands, a built-in's English name, a repeated name (case ignored) or past the
  50th are left out; the rest load) and written by `save_custom_presets()`. Each keeps its own band frequencies, so choosing it
  brings back non-standard bands. In the list (`EqPanel._fill_presets`): the built-in presets, Custom when nothing matches,
  then a greyed "Your presets" heading with the user's presets (item data `own:<name>`). The commands are in a "⋯" menu
  beside the list (`preset_more`, `preset_command`: Save as preset…, Rename / Delete for the user's preset shown, greyed
  for a built-in), never in the list, where the wheel or arrow keys would reach them (review of v.8.8.0). The name shown:
  the user's preset last chosen or saved if it still matches (so one with a built-in's levels stays reachable), then a
  built-in, then another own preset. Names: `eq_presets.check_name` (1-40 characters, never a built-in's name in English or
  in any translation); saving under one of the user's names replaces it; a refused name asks again with the reason;
  names are shown as plain text (a "&" in a menu is doubled). The questions are `ask_name` (QInputDialog) and
  `ask_delete` (QMessageBox), both opened without waiting; tests replace them. The panel only sends `presets_changed`; the
  page stores the list.
- **Start-up cost:** none measurable (Mac, warm, offscreen: window ready 0.24-0.25 s with the Player, 0.27 s without; the
  difference is noise). A test starts the whole window in a fresh Python and checks that `PySide6.QtMultimedia`, `scipy`
  and `tools.player.output` are not loaded.
