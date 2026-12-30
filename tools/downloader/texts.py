"""Every owner-facing text of the Download tool (v.8.4.0): the page (``ui.py``), the Download as album window
(``album_ui.py``), the SoundCloud artwork window (``artwork_ui.py``), the messages ``logic.py`` shows, and the sidebar
tooltip. English; the Spanish (Mexico) texts are in ``texts_es_mx.py`` (``core.language``). Words in braces are filled in
by the code; ``Plural`` texts pick their form from ``count``. The command line (``cli.py``) stays English.

The row statuses are texts too, and the code compares them (a row that says "Done" is finished): the Spanish ones keep
the same first word within a group (``STATUS_DONE`` starts every "done" variant, ``STATUS_SKIPPED`` every "skipped" one).
"""
from core import language
from core.language import Plural

# ----- the sidebar tooltip -----
DESCRIPTION = 'Download audio (or video) from YouTube, SoundCloud, Bandcamp and 1,000+ other sites.'

# ----- the page: link box, choices, More options -----
LINKS_NAME = 'Links to download'
LINKS_PLACEHOLDER = 'YouTube, SoundCloud, Bandcamp… one link per line'
ON_CLIPBOARD = Plural('On the clipboard: {link}. Press Paste to add it.',
                      'On the clipboard: {count} links. Press Paste to add them.')
PASTE = 'Paste'
PASTE_TIP = 'Paste links from the clipboard.'
MODE_AUDIO = 'Audio'
MODE_VIDEO = 'Video'
FORMAT_NAME = 'Audio format'
QUALITY_NAME = 'Video quality'
QUALITY_TIP = 'The largest picture a video may have. Smaller ones download faster and take less space.'
VIDEO_QUALITIES = {'best': 'Best quality', '1080': 'Up to 1080p', '720': 'Up to 720p'}
AUDIO_RULES = {'m4a_else_mp3': 'M4A if available, else MP3 (V0)',
               'original': 'Keep original stream (WAV becomes FLAC)',
               'mp3': 'Always MP3 (V0)'}
MORE_OPTIONS = 'More options'
MORE_OPTIONS_TIP = ('Playlist links, tidy names and covers, SoundCloud artwork and Update yt-dlp (run it first when downloads suddenly '
                    'start failing).')
CANCEL = 'Cancel'
DOWNLOAD = 'Download'
ADD_TO_DOWNLOADS = 'Add'                  # the same button while others are downloading
ADD_TO_DOWNLOADS_TIP = 'Download these links too, as soon as there is room.'
DOWNLOAD_MENU_NAME = 'Other ways to download'
ALBUM_ACTION = 'Download as album'
ALBUM_ACTION_TIP = ('Download the links (a set, a playlist or single songs) into one folder in “Albums”,\nnumbered '
                    'and tagged as one album, with an optional cover. Always audio.')
PLAYLIST_NAME = 'Playlist links'
PLAYLIST_CHOICES = {'ask': 'Playlist links: ask', 'video': 'Playlist links: just the video',
                    'playlist': 'Playlist links: whole playlist'}
PLAYLIST_TIP = 'What to do with a video link that is also part of a playlist (…&list=…).'
TIDY = 'Tidy names and covers'
TIDY_TIP = ('Songs only: takes the artist out of titles such as “Artist - Song” when it is the channel’s own name, removes\n'
            '“(Official Video)”, “[HD]” and the like (never remix, live, feat. or remaster), uses the release date when the\n'
            'site knows it, and crops the wide picture of YouTube music videos to a square cover. The sound is not touched.')
PLAYLIST_FILE = 'Save a playlist file (.m3u8) too'
PLAYLIST_FILE_TIP = ('For playlists, sets and channels: also saves their songs, in order, as a playlist file in the “Playlists”\n'
                     'folder. The Player and most other music programs can open it.')
ARTWORK_BUTTON = 'Get SoundCloud artwork…'
ARTWORK_BUTTON_TIP = 'Saves only the full-size cover art (no audio) into the “Artwork” folder.'
UPDATE_YTDLP = 'Update yt-dlp'
UPDATE_YTDLP_TIP = 'Run this first when downloads suddenly start failing.'

# ----- the list -----
COLUMNS = ('Title / link', 'Status', 'Progress', 'Speed', 'ETA', 'File')     # (the last column holds Play buttons)
LIST_NAME = 'Downloads'
LIST_EMPTY = 'Paste a link above and press Download. Songs show up here.'
ROW_TITLE_DEFAULT = 'Item'
ROW_SUBJECT_DEFAULT = 'Link'
ARTWORK_TITLE_DEFAULT = 'Track'

# ----- under the list -----
OPEN_FOLDER = 'Open folder'
OPEN_FOLDER_TIP = 'Open the folder of a download.'
OUTPUT_FOLDER = 'Output folder'
OUTPUT_FOLDER_TIP = ('Open the folder of the newest download in this list, or the “Downloads” (or “Videos”) '
                     'folder.')
ALBUMS_FOLDER = 'Albums folder'
ALBUMS_FOLDER_TIP = 'Open the “Albums” folder, where Download as album saves its albums.'
SEND_TO_LIBRARY_TIP = ('Open the downloaded files in Library & Tags: those of the selected rows, or of every row in '
                       'the list. Only files shown in the list are sent.')
SEND_SELECTED = 'Send selected to Library{count}'          # {count} is ' (3)' or empty
SEND_ALL = 'Send all to Library{count}'
SEND_TO_LIBRARY = 'Send to Library'
RETRY_FAILED = 'Retry failed'
RETRY_FAILED_N = 'Retry failed ({count})'
RETRY_FAILED_TIP = ('Try the songs that failed again, as they were first asked for (audio or video, format, whole '
                    'playlist or one video). Songs that worked are not downloaded twice.')
CONTINUE = 'Continue cancelled'
CONTINUE_N = 'Continue cancelled ({count})'
CONTINUE_TIP = ('Go on with the links that Cancel stopped, as they were first asked for. Songs that were already saved are '
                'not downloaded again.')
FORCE = 'Download skipped again'
FORCE_N = 'Download skipped again ({count})'
FORCE_TIP = ('Download the songs that were skipped because they were downloaded before. If the old file is still '
             'there, the new one is saved next to it as “name (1)”; nothing is replaced.')
# shorter words for a narrow window (button layout "Top bar")
RETRY_SHORT = 'Retry ({count})'
CONTINUE_SHORT = 'Continue ({count})'
FORCE_SHORT = 'Skipped ({count})'
SEND_SHORT = 'Library{count}'
FOLDER_SHORT = 'Folder'
MORE_SHORT = 'More'
CLEAR_LIST = 'Clear list'
CLEAR_LIST_TIP = 'Empty the list. Nothing is deleted.'

# ----- right-click menu, Details window, Play -----
MENU_PLAY = 'Play'
MENU_ADD_TO_QUEUE = 'Add to queue'
MENU_RETRY_FAILED = 'Retry failed songs'
MENU_CANCEL_LINK = 'Cancel this link'
MENU_CONTINUE = 'Continue this link'
MENU_DOWNLOAD_AGAIN = 'Download again (even if downloaded before)'
MENU_COPY_LINK = 'Copy link'
MENU_SHOW_FILE = 'Show in {manager}'
DETAILS_TITLE = 'Download details'
DETAILS_LINK = 'Link: {url}'
DETAILS_SAVED_AS = 'Saved as: {file}'
OPEN_SETTINGS = 'Open Settings'
PLAY_BUTTON = 'Play'
PLAY_BUTTON_TIP = 'Play in the Player (right-click for Add to queue).'
PLAY_BUTTON_NAME = 'Play {title}'
NOT_ON_DISK = 'That song is not on disk (moved or deleted), so it cannot be played.'

# ----- questions and messages on the page -----
CLIPBOARD_EMPTY = 'The clipboard has no links.'
LINES_WITHOUT_LINK = Plural('{count} line had no link and stays in the box.', '{count} lines had no link and stay in the box.')
PLAYLIST_ASK_TITLE = 'Video inside a playlist'
PLAYLIST_ASK_TEXT = ('This link points to one video and to the playlist it belongs to:\n\n{url}\n\n'
                     'Download just this video, or the whole playlist?')
PLAYLIST_ASK_MANY = ('{count} of {total} links point to a video and also to the playlist it belongs to.\n\n'
                     'Download just the videos, or the whole playlists?')
PLAYLIST_JUST_VIDEOS = 'Just the videos'
PLAYLIST_WHOLES = 'Whole playlists'
PLAYLIST_EACH = 'Ask for each'
PLAYLIST_JUST_VIDEO = 'Just this video'
PLAYLIST_WHOLE = 'Whole playlist'
PLAYLIST_REMEMBER = 'Remember my choice'
COUNTING = 'Counting the songs…'                        # of playlists and channels, before they start (large.py)
COUNT_FAILED = 'The songs of {url} could not be counted, so they download without a question: {reason}'
COUNT_CANCELLED = 'Not started. The links are back in the box.'
JOB_COUNT = Plural('Count the songs of {count} link', 'Count the songs of {count} links')
PLAYLIST_FILE_SAVED = 'Playlist file: {name}, in {folder}.'     # follows the summary line
PLAYLIST_FILE_FAILED = 'The playlist file could not be saved: {reason}'
LARGE_TITLE = 'Many songs'
LARGE_ASK = Plural('This link would download more than {most} files:\n\n{lines}\n\nDownload them all?',
                   '{count} links would each download more than {most} files:\n\n{lines}\n\nDownload them all?')
LARGE_LINE = '{files} files: {url}'
LARGE_LINE_OVER = 'more than {files} files: {url}'
LARGE_ALL = 'Download all'
LARGE_OTHERS = 'Only the other links'
PASTE_FIRST = 'Paste at least one link (starting with http).'
PASTE_ALBUM_FIRST = 'Paste the album’s links first: a set, a playlist or single songs.'
PASTE_SOUNDCLOUD_FIRST = 'Paste a SoundCloud link first.'
ARTWORK_ONLY_SOUNDCLOUD = 'Artwork only works with SoundCloud links.'
WAIT_FOR_DOWNLOADS = 'Wait for the current downloads to finish first.'
WAIT_BEFORE_CLEARING = 'Wait for the downloads to finish (or cancel them) before clearing the list.'
RIGHT_CLICK_FOR_DETAILS = ' Right-click a row → Details… to see why.'
UPDATING_YTDLP = 'Updating yt-dlp…'
YTDLP_SAYS = 'yt-dlp: {message}'

# ----- links that were not finished, offered at the next start -----
LEFT_OVER = Plural('{count} link was not finished the last time.', '{count} links were not finished the last time.')
LEFT_OVER_CONTINUE = 'Continue'
LEFT_OVER_CONTINUE_TIP = 'Download what is still missing, as it was first asked for. Songs that were saved are left out.'
LEFT_OVER_FORGET = 'Forget them'
LEFT_OVER_FORGET_TIP = 'Drop these links. Songs that were saved stay.'
LEFT_OVER_FORGET_TITLE = 'Forget unfinished links'
LEFT_OVER_FORGET_CONFIRM = Plural('Forget {count} unfinished link? Songs that were saved stay.',
                                  'Forget {count} unfinished links? Songs that were saved stay.')
LEFT_OVER_COVER = 'The album cover you had chosen was not kept: add it in Library & Tags.'
AGAIN_CONTINUE_LEFT_MSG = 'Going on with the unfinished links…'
LINKS_NOT_READ = 'Download: the file with the unfinished links is in use, so it is read again in a moment: {reason}'
LINKS_NOT_KEPT = 'Download: the unfinished links could not be written to their file: {reason}'

# ----- an old yt-dlp, mentioned after a failed download -----
OLD_YTDLP = 'yt-dlp, the program that downloads, is {age}. An update may solve what just failed.'
NOT_NOW = 'Not now'
OLD_YTDLP_NOT_NOW_TIP = 'Do not mention it again until the app is started the next time.'

# ----- the jobs (shown in Activity) and their messages under the list -----
JOB_DOWNLOAD = Plural('Download {count} link', 'Download {count} links')
MSG_DOWNLOADING = 'Downloading…'
MSG_ADDED = Plural('{count} link added to the downloads.', '{count} links added to the downloads.')
ALREADY_UNDER_WAY = Plural('That link is already in the downloads.', 'Those links are already in the downloads.')
JOB_AGAIN = Plural('{title}: {count} link', '{title}: {count} links')
AGAIN_DOWNLOAD = 'Download again'
AGAIN_DOWNLOAD_MSG = 'Downloading again…'
AGAIN_RETRY_MSG = 'Trying the failed songs again…'
AGAIN_FORCE_MSG = 'Downloading the skipped songs…'
AGAIN_CONTINUE_MSG = 'Going on with the cancelled links…'
JOB_ALBUM = Plural('Album “{name}” ({count} song)', 'Album “{name}” ({count} songs)')
MSG_ALBUM = 'Downloading the album “{name}”…'
JOB_ARTWORK = Plural('Artwork for {count} link', 'Artwork for {count} links')
MSG_ARTWORK = 'Getting artwork…'
JOB_UPDATE_YTDLP = 'Update yt-dlp'
JOB_YTDLP_AGE = 'Check how old yt-dlp is'
JOB_PROGRESS = '{number} of {total}: {url}'
JOB_LINKS_FINISHED = Plural('{finished} of {count} link finished', '{finished} of {count} links finished')

# ----- row statuses (the code compares them: see the note at the top) -----
STATUS_WAITING = 'Waiting'
STATUS_WORKING = 'Working…'
STATUS_STARTING = 'Starting'
STATUS_DOWNLOADING = 'Downloading'
STATUS_PROCESSING = 'Processing'
STATUS_STEPS = {'ExtractAudio': 'Extracting audio', 'EmbedThumbnail': 'Embedding cover',
                'Metadata': 'Writing tags', 'FFmpegMetadata': 'Writing tags', 'Merger': 'Merging video',
                'ThumbnailsConvertor': 'Preparing cover', 'FixupM4a': 'Fixing container'}
STATUS_DONE = 'Done'
STATUS_DONE_EARLIER = 'Done in the earlier run'
STATUS_DONE_SET_COVER = 'Done (set cover)'
STATUS_DONE_AVATAR = 'Done (artist picture: the song has no artwork)'
STATUS_SKIPPED = 'Skipped'
STATUS_SKIPPED_HISTORY = 'Skipped: downloaded before'
STATUS_SKIPPED_EXISTS = 'Skipped (file already exists)'
STATUS_FAILED = 'Failed'
STATUS_FAILED_WITH = 'Failed: {error}'
STATUS_CANCELLED = 'Cancelled'
STATUS_DOWNLOADED = 'Downloaded'
STATUS_DOWNLOADED_TAGS_FAILED = 'Downloaded (album tags failed)'
STATUS_WRITING_ALBUM_TAGS = 'Writing album tags'
STATUS_GETTING_ARTWORK = 'Getting artwork'
STATUS_SAME_COVER = 'Same cover'                       # the start of the next one; the code compares with it
STATUS_SAME_COVER_AS = 'Same cover as {name}'

# ----- what a link's row says when it is done -----
RESULT_ARTWORK_SAVED = Plural('{count} artwork saved', '{count} artwork saved')
RESULT_DOWNLOADED = Plural('{count} downloaded', '{count} downloaded')
RESULT_EARLIER_RUN = Plural('{count} done in the earlier run', '{count} done in the earlier run')
RESULT_DUPLICATE = Plural('{count} duplicate', '{count} duplicate')
RESULT_DOWNLOADED_BEFORE = Plural('{count} downloaded before', '{count} downloaded before')
RESULT_FAILED = Plural('{count} failed', '{count} failed')
RESULT_CANCELLED = '{saved}, then cancelled'                     # {saved} is one of the above

# ----- the summary line under the list -----
SUMMARY_ARTWORK_SAVED = Plural('{count} artwork image saved', '{count} artwork images saved')
SUMMARY_DOWNLOADED = Plural('{count} downloaded', '{count} downloaded')
SUMMARY_FAILED = Plural('{count} failed', '{count} failed')
SUMMARY_SKIPPED_DUPLICATE = Plural('{count} skipped (duplicate)', '{count} skipped (duplicate)')
SUMMARY_SKIPPED_BEFORE = Plural('{count} skipped (downloaded before)', '{count} skipped (downloaded before)')
SUMMARY_NOT_FINISHED = Plural('{count} link not finished (cancelled)', '{count} links not finished (cancelled)')
SUMMARY_NOTHING = 'Nothing was saved.'
SUMMARY_NOTHING_DOWNLOADED = 'Nothing downloaded: {parts}'      # the parts and the full stop follow
SUMMARY_NOTHING_SAVED = 'Nothing saved: {parts}'

# ----- Download as album window -----
ALBUM_TITLE = 'Download as album'
ALBUM_NAME = 'Album name'
ALBUM_NAME_PLACEHOLDER = 'Album name (also the name of its folder)'
TRACKS = 'Songs'
TRACKS_NAME = 'Songs to include in the album'
TRACKS_TIP = 'Ticked songs go into the album, in this order (drag to reorder).'
SELECT_ALL = 'Select all'
SELECT_NONE = 'Select none'
MOVE_UP = 'Move up'
MOVE_DOWN = 'Move down'
MOVE_UP_TIP = 'Move the selected song up.'
MOVE_DOWN_TIP = 'Move the selected song down.'
SELECT_ALL_NAME = 'Select all songs for the album'
SELECT_NONE_NAME = 'Select no songs for the album'
MOVE_UP_NAME = 'Move the selected song up'
MOVE_DOWN_NAME = 'Move the selected song down'
READING_LINKS = Plural('Reading {count} link…', 'Reading {count} links…')
READING_PROGRESS = 'Reading links… {done} of {total}'
READING_JOB = Plural('Reading {count} link for an album', 'Reading {count} links for an album')
READING_JOB_NAME = 'Read album links'
LINKS_NOT_READ = 'The links could not be read.'
READING_FAILED = 'Reading the links failed.'
PROBLEMS_READING = Plural('{count} problem reading the links:', '{count} problems reading the links:')
PROBLEMS_MORE = '… and {count} more (see Details).'
PROBLEMS_DETAILS = 'Details…'
PROBLEMS_DETAILS_TIP = 'Every problem in full, as text you can copy.'
PROBLEMS_DETAILS_NAME = 'Details of the problems reading the links'
PROBLEMS_SUMMARY = Plural('{count} problem reading the links', '{count} problems reading the links')
PROBLEMS_WINDOW = 'Album links: details'
COVER_TITLE = 'Album cover (optional)'
COVER_TIP = 'Embedded in every song of the album. Without one, each song keeps its own artwork from the site.'
AUDIO_FORMAT_LINE = 'Audio format: {rule}'
DOWNLOAD_ALBUM = 'Download album'
TRACKS_SELECTED = Plural('{count} of {total} selected', '{count} of {total} selected')
SAVED_IN = 'Saved in {path}'
TRACK_UNNAMED = 'Track {number}'                         # the site listed it without a name
TRACK_NAME_LOADING = '{title} (reading its name…)'
READING_NAMES_JOB = 'Read song names'
ALBUM_FOLDER_EXISTS = '  ·  This album folder already exists: new songs are added to it, nothing is replaced.'
EACH_ALBUM_FOLDER = 'Each album gets its own folder in {path}'

# ----- SoundCloud artwork window -----
ARTWORK_WINDOW = 'SoundCloud artwork'
ARTWORK_LINK_NAME = 'SoundCloud artwork link'
ARTWORK_LINK_PLACEHOLDER = 'Song, set or profile link'
ARTWORK_NOTE = ('Saves only the full-size cover art (no audio) into the “Artwork” folder. For a set, every song’s '
                'artwork is saved; identical covers are saved once.')
ARTWORK_OPEN_FOLDER = 'Open folder'
ARTWORK_OPEN_FOLDER_TIP = 'Open the “Artwork” folder.'
ARTWORK_GET = 'Get artwork'

# ----- problems yt-dlp reports (matched in logic.ERRORS; the key is the one in logic) -----
BROWSER_SETTING = 'Settings → Files → Use sign-in from browser'
ERRORS = {
    'rate': 'The site is limiting downloads right now. Wait about an hour, then retry.',
    'live': 'This is live now, so it has no end yet. Try again when the stream is over.',
    'upcoming': 'Not out yet: a premiere or live stream that has not started. Try again later.',
    'private': 'Private video. If your account can see it, choose the browser you are signed in with: {setting}',
    'members': 'Members-only. If you are a member, choose the browser you are signed in with: {setting}',
    'bot': ("The site asked to confirm you're not a bot. Choose the browser you are signed in with ({setting}), or try "
            'Update yt-dlp, then retry.'),
    'age': 'Age-restricted: it needs a signed-in account. Choose the browser you are signed in with: {setting}',
    'login': 'Only for signed-in users. Choose the browser you are signed in with: {setting}',
    'drm': "DRM-protected: this can't be downloaded",
    'geo': 'Blocked in your country',
    'unsupported': 'This link or site is not supported',
    'format': 'No downloadable audio format was offered',
    'http404': 'Not found (404)',
    'http403': 'Access denied (403). Try Update yt-dlp, then retry.',
    'unavailable': 'Unavailable',
    'premium': 'Needs a paid subscription',
    'no_playlist': 'This playlist does not exist (it may be private or deleted)',
    'disk': 'The drive is full. Free up some space, then retry.',
    'ffmpeg': 'FFmpeg was not found. Install it in Settings → Advanced, then retry.',
    'network': 'The download failed. Check the internet connection, then retry.',
}
COOKIE_ERRORS = {
    'locked': ('Close the browser completely, then try again: its sign-in data is locked. '
               'On Windows, background browser processes may also need to exit. '
               'For a public link, choose None in {setting}; '
               'if sign-in is needed, you can sign in to the site in Firefox and select Firefox there.'),
    'not_found': ('Could not find the browser’s sign-in data. Check that the browser is installed and that you have '
                  'signed in to the site with it, or choose another browser in {setting}.'),
    'unsupported_browser': 'yt-dlp does not know this browser. Choose another one in {setting}.',
    'safari': ('macOS did not allow reading Safari’s sign-in data. Open System Settings → Privacy & Security → Full '
               'Disk Access and turn it on for the app that runs Audio Multitool, or choose another browser in '
               '{setting}.'),
    'encrypted': 'The browser’s sign-in data could not be read (it is encrypted). Choose another browser in {setting}.',
}
ERROR_FALLBACK = 'Failed'
UNEXPECTED = 'Something went wrong in the app: {error}. Activity → Log has the details.'
NOT_SAVED = 'Downloaded, but it could not be saved: {error}'
FINISHED_FILE_GONE = 'the finished file “{name}” disappeared (an antivirus program may have taken it).'
UNREADABLE = 'yt-dlp finished but the app could not understand its output. Try Update yt-dlp.'
EXIT_CODE = 'yt-dlp exited with code {code}; see Activity → Log.'
UPDATE_PIP = ('yt-dlp was installed with pip, so it must be updated there. In a terminal, run: '
              'python3 -m pip install -U yt-dlp')
UPDATE_FAILED = 'yt-dlp update failed: {line}'
NOT_SOUNDCLOUD = 'Not a SoundCloud link'
NO_ARTWORK = 'No artwork found'
ALBUM_NAME_NEEDED = 'Give the album a name.'
ALBUM_TRACKS_NEEDED = 'Choose at least one song for the album.'
COVER_UNREADABLE = 'The album cover could not be read as an image. {error}'
COVER_CHECK_FAILED = Plural('cover art check failed ({count} picture, expected 1)',
                            'cover art check failed ({count} pictures, expected 1)')
AUDIO_CHANGED = 'the audio changed while writing tags, so the file was left as downloaded'
ALBUM_TAGS_FAILED_ERROR = '{position}. {name}: downloaded, but the album tags could not be written: {error}'
ALBUM_TAGS_FAILED_ITEM = 'Downloaded, but the album tags could not be written: {error}'

language.register(__name__)
