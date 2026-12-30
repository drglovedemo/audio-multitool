"""Owner-facing texts of the shared ``core`` parts (v.8.4.0): file problems (``core.errors``), programs that cannot be
found or started (``core.proc``), the few words of the shared widgets (``core.widgets``), the Details window
(``core.details``), the cover picker (``core.album_form``), the column menu (``core.columns``) and the notes after files
are added or refused (``core.bus``). English; the Spanish (Mexico) texts are in ``texts_es_mx.py``
(``core.language``). Words in braces are filled in by the code; ``Plural`` texts pick their form from ``count``.
"""
from . import language
from .language import Plural

# ----- core.errors: expected file problems (FileProblem); {name} is the file it happened to -----
CANCELLED = 'Cancelled'
DISK_FULL = 'The drive is full, so “{name}” could not be written. Free up some space and try again.'
ACCESS = ('The app was not allowed to open “{name}”. Check that the file or folder is not protected, or choose another '
          'output folder in Settings.')
IN_USE = '“{name}” is open in another program. Close it there and try again.'
TOO_LONG = ('The name or folder path of “{name}” is too long. Use a shorter file name or an output folder closer to the '
            'top of the drive.')
READ_ONLY = 'The drive is read-only, so “{name}” could not be written. Choose another output folder in Settings.'
FILE_GONE = ('“{name}” could not be found. If it is on an external or network drive, check that the drive is connected, then '
             'try again.')
CONNECTION_LOST = 'The connection was lost while working with “{name}”. Check the network or the drive and try again.'
DRIVE_ERROR = ('The drive reported an error while working with “{name}”. Check its cable and the drive itself, then try '
               'again.')
BAD_NAME = ('The system does not accept the name “{name}”. It may be too long or have a character that is not allowed there: '
            'rename the file or folder and try again.')
UNKNOWN_FILE_PROBLEM = 'Something went wrong with “{name}”: {reason}'
A_FILE = 'a file'                                   # {name} when the system did not say which file
A_TEMPORARY_FILE = 'a temporary file in {folder}'   # {name} for a file in the app's own temporary folder

# ----- core.safety: changing the owner's own files ("Save to original", "Convert next to originals"); {name} = the file -----
ORIGINAL_GONE = '“{name}” is no longer there, so nothing was changed.'
ORIGINAL_CHANGED = ('“{name}” was changed by another program after it was loaded, so it was not changed. Load it again '
                    'and try once more.')
ORIGINAL_READ_ONLY = ('“{name}” or its folder is read-only (or locked), so it was not changed. Use the normal Save, which '
                      'makes a copy instead.')
NOT_TRASHED = ('The old version of “{name}” could not be moved to the Recycle Bin (Trash on a Mac), so the file was not '
               'changed. It may be open in another program, such as the Player.')
SWAP_FAILED = '“{name}” could not be replaced, so the old version was put back ({reason}).'
OLD_VERSION_AT = ('“{name}” could not be put back. Its old version is safe at {where}.')
TAKEN_MEANWHILE = ('Another program put a new file at “{name}” while it was being replaced, so that file was left alone and '
                   'your edit was not saved there. The old version is safe at {where}.')

# ----- core.proc: finding and starting ffmpeg, ffprobe, yt-dlp -----
PATH_GONE = '{name}: the path set in Settings does not exist: {path}'
NOT_FOUND = '{name} was not found. Install it in Settings → Programs, or set its full path there.'
CANNOT_START = 'Cannot start {program}: {reason}'
NOT_A_PROGRAM = 'the file is damaged or is not a program. Install it again.'
TOO_SLOW = '{program} took longer than {seconds} s and was stopped.'
FAILED = '{program} failed (exit code {code}): {output}'

# ----- core.programs: how old a program is (yt-dlp), shown after its version -----
AGE_TODAY = 'new today'
AGE_DAYS = Plural('{count} day old', '{count} days old')
AGE_WEEKS = Plural('{count} week old', '{count} weeks old')
AGE_MONTHS = Plural('{count} month old', '{count} months old')
AGE_YEARS = Plural('{count} year old', '{count} years old')

# ----- core.widgets -----
MORE_BUTTONS = 'More actions'
SHORTCUT = 'Shortcut: {keys}'                       # added to a button's tooltip
OPEN = 'Open'                                       # screen readers: a fold-out's state
CLOSED = 'Closed'
OPENS_MENU = 'Opens a menu'                         # screen readers: a button with a menu
STEP_LESS = 'Less'                                  # a number box's minus and plus buttons (core/stepper.py)
STEP_MORE = 'More'
NOT_FOUND_TITLE = 'Not found'                       # a file or folder that was moved or deleted
MISSING_FOLDER = 'The folder “{name}”'
MISSING_FILE = '“{name}”'
MISSING = '{what} was moved or deleted, so it cannot be shown in {manager}.'
FOLDER_STILL_THERE = 'The folder it was in is still there: {folder}'
FOLDER_GONE_TOO = 'The folder it was in is gone too: {folder}'
OPEN_CONTAINING_FOLDER = 'Open containing folder'
EXPLORER = 'Explorer'                               # the file manager's name: Windows (and Linux)
FINDER = 'Finder'                                   # on a Mac

# ----- core.details: the Details window -----
DETAILS = 'Details'                                 # the text box's screen-reader name
COPY_DETAILS = 'Copy details'
COPY_DETAILS_TIP = 'Copy everything shown here, to paste it elsewhere.'
COPIED = 'Copied'
COPIED_NAME = 'Details copied'
CLOSE = 'Close'
DETAILS_KEY = 'Details of the selected row'            # in the list of shortcuts (F1)
DETAILS_MENU = 'Details…'                           # right-click menu entry
JOB_LOG_HEADING = 'What this job wrote to the log:'

# ----- core.album_form: the cover picker (Download as album, Export for Apple Music / Spotify) -----
NO_COVER = 'No cover'
CHOOSE_COVER = 'Choose cover…'
REMOVE_COVER = 'Remove'
NO_COVER_NAME = '{title}: no cover chosen'
CHOOSE_COVER_NAME = 'Choose a cover image: {title}'
REMOVE_COVER_NAME = 'Remove the chosen cover: {title}'
CHOOSE_COVER_TITLE = 'Choose the cover'
IMAGES_FILTER = 'Images (*.jpg *.jpeg *.png *.webp *.bmp *.gif);;All files (*.*)'
COVER_UNREADABLE = 'Couldn’t read “{name}” ({reason}).'
COVER_NOT_AN_IMAGE_NAMED = '“{name}” is not an image this app can use.'
COVER_NOT_AN_IMAGE = 'That file is not an image this app can use.'
COVER_CHOSEN_NAME = '{title}: cover chosen, {width} by {height} pixels'
COVER_CROPPED_NAME = ', cropped to a square'
COVER_PREVIOUS_KEPT = 'The previous cover is still selected.'
COVER_NONE_SELECTED = 'No cover is selected.'
COVER_CROPPED = 'Cropped to the centred square ({side} × {side} of {width} × {height})'
COVER_CROPPED_THEN = ', then made {limit} × {limit}.'
COVER_CROPPED_END = '.'
COVER_MADE = 'Made {limit} × {limit} (it is {width} × {height}).'

# ----- core.folders: a folder row in a list, "Album  ·  12 songs" -----
SONGS = Plural('{count} song', '{count} songs')

# ----- core.columns: the menu of a table's columns -----
RESET_COLUMNS = 'Reset columns'

# ----- core.bus: what a tool says after files are handed or dropped to it -----
NOUN_FILE = Plural('file', 'files')                 # {what} of the notes below
NOUN_SONG = Plural('song', 'songs')
BUSY = '{tool} is busy. No {what} were added; try again when it finishes.'
ADDED = Plural('Added {count} {what}.', 'Added {count} {what}.')
ALREADY_IN_LIST = Plural('{count} already in the list.', '{count} already in the list.')
SKIPPED_UNUSABLE = Plural('Skipped {count} that could not be used.', 'Skipped {count} that could not be used.')
ALL_ALREADY_FILE = Plural('That file is already in the list.', 'Those files are already in the list.')
ALL_ALREADY_SONG = Plural('That song is already in the list.', 'Those songs are already in the list.')
NOTHING_USABLE = Plural('Nothing was added: {count} {what} could not be used (not audio or video, or unreadable).',
                        'Nothing was added: {count} {what} could not be used (not audio or video, or unreadable).')
NOTHING_FOUND = 'Nothing was added: no audio or video files were found there.'

# ----- core.intake: when adding files brings nothing, or leaves some out -----
INTAKE_READING = 'Reading files…'
INTAKE_CANCELLED = 'Cancelled. Nothing was added.'
INTAKE_FAILED = 'Adding files failed: {reason} (Activity → Details… has more).'
INTAKE_UNKNOWN = 'unknown problem'
INTAKE_SKIPPED_TITLE = 'Skipped files'
INTAKE_SKIPPED = Plural('Skipped {count} file:\n\n{listing}', 'Skipped {count} files:\n\n{listing}')
INTAKE_MORE = '\n…and {count} more'

# ----- core.sendto: "Send to ▸" in the lists' right-click menus -----
SEND_TO = 'Send to'
SEND_TARGETS = {'analyzer': 'BPM & Key', 'converter': 'Convert', 'library': 'Library & Tags'}
SEND_SENT = Plural('Sent {count} file to {tool}.', 'Sent {count} files to {tool}.')
SEND_NOTHING = 'There is nothing to send.'

# ----- reading media (core/media.py) and converting (core/encode.py): messages that reach a page -----
MEDIA_NOT_FOUND = '{name} (not found)'
PLAYLIST_NAME = 'Playlist'
PLAYLIST_UNREADABLE = '{name} (could not be read; it may be open in another program)'
CLIP_NO_OUTPUT = 'The sound output could not be opened. Is it connected, or does another program hold it?'
PLAYLIST_NOT_ONE = '{name} (not a playlist this app can read)'
PLAYLIST_EMPTY = '{name} (no songs in it)'
PLAYLIST_MISSING = Plural('{name} ({count} song not found)', '{name} ({count} songs not found)')
PLAYLIST_WEB = Plural('{name} ({count} web address)', '{name} ({count} web addresses)')
MEDIA_NOT_A_FILE = 'Not a file: {path}'
MEDIA_EMPTY = '{name} is empty (0 bytes).'
MEDIA_NOT_MEDIA = '{name} could not be read: it is damaged, incomplete, or not an audio or video file.'
MEDIA_FFPROBE_FAILED = 'ffprobe could not read {name}: {reason}'
MEDIA_FFPROBE_UNREADABLE = 'ffprobe returned unreadable data for {name}'
MEDIA_NO_AUDIO = 'No audio stream found in this file.'
MEDIA_NO_PACKETS_READ = 'Could not read audio packets of {name}: {reason}'
MEDIA_NO_PACKETS = 'No audio packets in {name}'
MEDIA_NO_DECODE = 'Could not decode {name}: {reason}'
MEDIA_NO_DECODED = 'No decoded audio in {name}'
ENCODE_FFMPEG_FAILED = 'FFmpeg failed (exit code {code}). {detail}'
ENCODE_NOT_AVAILABLE = 'That encoder or container is not available in this FFmpeg build.'
ENCODE_BAD_EXTENSION = 'The extension must be 1–16 letters or digits, without a dot.'
ENCODE_BAD_RATE = 'Sample rate must be positive; channels must be between 1 and 64.'
ENCODE_BAD_BITRATE = 'Bitrate must be positive.'
ENCODE_NO_BITRATE = 'This encoder has no bitrate control in this app; use "Encoder default".'
ENCODE_QUALITY_RANGE = 'Quality range for {encoder}: {limits}'
ENCODE_NOT_AVAILABLE_LIMITS = 'not available'
ENCODE_STREAM_GONE = 'The selected audio stream no longer exists.'
ENCODE_RATES = '{encoder} supports these sample rates: {rates}; requested {requested}.'
ENCODE_NO_COVER = 'Cover art is not supported for this container; the audio will still convert.'
ENCODE_LOSSY_TO_LOSSLESS = 'Lossy → lossless keeps the current quality; it cannot restore detail that was already lost.'
ENCODE_LOSSY_AGAIN = 'The original is already compressed; converting it again loses a little quality.'
ENCODE_LOSSY_BIGGER = ('The original is already compressed ({before} kbps): {after} kbps makes a larger file, not a better '
                       'one.')
ENCODE_BITRATE_RANGE = 'Bitrate range for {encoder}: {low} to {high} kbps.'
ENCODE_BITRATE_LOWERED = 'Bitrate: {before} → {after} kbps, the most for this sample rate and number of channels.'
ENCODE_AIFF_TOO_BIG = ('This would be an AIFF file of about {size} GB, and AIFF files cannot be larger than 4 GB. Choose FLAC, ALAC '
                       'or WAV instead.')
ENCODE_RF64 = 'Larger than 4 GB, so it is a WAV of the RF64 type; some older programs cannot open those.'
ENCODE_NO_CHAPTERS = 'Not kept: chapters (this file type has none).'
ENCODE_REJECTED = 'FFmpeg rejected this codec/container or these settings. {error}'
ENCODE_COVER_FAILED = 'Cover art could not be copied; converting the audio only.'
ENCODE_TAGS_LOST = 'Not kept: {names}.'
ENCODE_TAGS_FAILED = 'The tags could not be written, so nothing was saved. {error}'
ENCODE_TAGS_DAMAGED = 'Writing the tags changed the audio, so nothing was saved. Choose another format.'
# The tags named in ENCODE_TAGS_LOST (core/tagcopy.py); one that is not here is shown by its own name.
TAG_NAMES = {'title': 'title', 'artist': 'artist', 'album': 'album', 'album artist': 'album artist', 'track': 'track number',
             'disc': 'disc number', 'year': 'year', 'genre': 'genre', 'comment': 'comment', 'key': 'key',
             'explicit': 'explicit mark', 'composer': 'composer', 'label': 'label', 'remixer': 'remixer',
             'conductor': 'conductor', 'lyricist': 'lyricist', 'lyrics': 'lyrics', 'synced lyrics': 'synced lyrics',
             'copyright': 'copyright', 'grouping': 'grouping', 'subtitle': 'subtitle', 'mood': 'mood',
             'language': 'language', 'original date': 'original date', 'encoded by': 'encoded by',
             'compilation': 'compilation mark', 'title sort': 'sort order', 'artist sort': 'sort order',
             'album sort': 'sort order', 'album artist sort': 'sort order', 'composer sort': 'sort order',
             'sort order': 'sort order', 'rating': 'rating', 'play count': 'play count', 'description': 'description',
             'web link': 'web link', 'credits': 'credits', 'Serato data': 'Serato data (cue points, loops)',
             'embedded files': 'embedded files', 'cue sheet': 'cue sheet', 'cover art': 'cover art',
             'extra pictures': 'extra pictures', 'chapters': 'chapters',
             'second tag': 'an old second tag (APEv2)', 'video': 'the video', 'other audio tracks': 'other audio tracks',
             'subtitles': 'subtitles', 'loop points': 'loop points', 'cue points': 'cue points',
             'recording notes': 'the recording’s notes', 'data of other programs': 'data of other programs'}
ENCODE_CANNOT_DELIVER = ('{key} {requested} does not work with this format (the result had {produced}). Choose another '
                         'value under Advanced options, or another format.')
ENCODE_CHANGED = '{key}: {before} → {after}'
ENCODE_KEYS = {'sample_rate': 'Sample rate', 'channels': 'Channels'}    # what the encoder changed, as named in a note
ENCODE_BIT_DEPTH = 'Bit depth: {before} → {after} bit'
ENCODE_NOT_REPLACED = ('Your original was not replaced, because the new file would lack: {what}. '
                       'The new file is beside it: {name}.')
ENCODE_LESS_SOUND = 'part of the sound (the original may be damaged)'
ENCODE_LESS_SECONDS = 'about {seconds:.1f} s of the sound (the original may be damaged)'
ENCODE_SHORTER = 'Output is {seconds:.1f} s shorter than the original; the source file may be damaged.'

# ----- tags (core/tags.py): messages that reach Library & Tags and Download -----
TAGS_UNREADABLE = 'Cannot read tags of {name}: {reason}'
TAGS_NOT_AUDIO = '{name} is not a supported audio file.'
TAGS_LOST = 'Other tags of {name} would have been lost ({tags}), so nothing was saved.'
TAGS_MAY_BE_SOUND = ('A tag in {name} is damaged: it claims more room than it needs, and part of the song may be in there. The '
                     'file was left as it is, so no sound is lost.')
TAGS_ODD_TEXT = ('Some text in {name} ({tags}) is written in an old way that cannot be read, and saving would spoil it, so nothing '
                 'was saved. Type those fields again and save.')
TAGS_NOT_WRITTEN = 'Could not write tags to {name}: {reason}'
TAGS_FIELD_NAMES = {'title': 'Title', 'artist': 'Artist', 'album': 'Album', 'album_artist': 'Album Artist',
                    'track': 'Track', 'disc': 'Disc', 'date': 'Year', 'genre': 'Genre', 'comment': 'Comment',
                    'bpm': 'BPM', 'key': 'Key', 'explicit': 'Explicit'}
TAGS_CAME_OUT = '{field} came out as {got!r} instead of {want!r}'
TAGS_COVER_TYPE = 'Cover art must be a JPEG or PNG image.'
TAGS_NUMBER_FORM = 'Track/disc must look like 3 or 3/12, not {value!r}.'
TAGS_NUMBER_RANGE = 'Track and disc numbers in this kind of file go from 0 to 65535, so {value!r} does not fit.'
TAGS_YEAR_FORM = 'Year must look like 2024 or 2024-05-31, not {value!r}.'
TAGS_BPM_FORM = 'BPM must be a number such as 128 or 127.5, not {value!r}.'
TAGS_GENRE_CODE = ('The genre {value!r} cannot be saved in this kind of file: players read it as a code and show '
                   '{shown!r}. Write the genre in words.')
TAGS_COVER_TOO_BIG = 'This cover is {size} MB, and FLAC files take covers of up to 16 MB. Choose a smaller picture.'
# saving them (core/tagsave.py: Library & Tags, BPM & Key)
TAGSAVE_GONE = '{name} no longer exists.'
TAGSAVE_COVER = '{name}: cover art check failed (pictures found: {found}, expected: {expected}).'
TAGSAVE_AUDIO = '{name}: the audio changed while writing tags, so nothing was saved.'

# ----- jobs (core/jobs.py, shown in Activity and Details) and the Play / Add to queue note (core/bus.py) -----
JOB_STATES = {'Queued': 'Queued', 'Running': 'Running', 'Done': 'Done', 'Failed': 'Failed',
              'Cancelled': 'Cancelled'}             # a job's state is kept in English; these are the shown words
JOB_CANCELLING = 'Cancelling…'
JOB_FAILED = 'Failed'
PLAY_MISSING = '{names} could not be found (moved or deleted).'
PLAY_MISSING_MORE = '{names} and more could not be found (moved or deleted).'
PLAY_NOTHING = 'Nothing to play.'
PLAY_SENT = Plural('Sent {count} song to the Player to play.', 'Sent {count} songs to the Player to play.')
PLAY_ADDED = Plural('Added {count} song to the Player’s list.', 'Added {count} songs to the Player’s list.')

# ----- core.safety: a folder typed for Settings → Output folder that cannot be used -----
FOLDER_EMPTY = 'Type a folder, or use Choose….'
FOLDER_NOT_WHOLE_WINDOWS = 'Type the whole path, starting with a drive letter (such as C:\\).'
FOLDER_NOT_WHOLE_MAC = 'Type the whole path, starting with / (or ~ for your home folder).'
FOLDER_IS_A_FILE = '“{name}” is a file, not a folder.'
FOLDER_NOT_ALLOWED = 'This app is not allowed to write in “{folder}”. Choose another folder.'

# ----- the skins (core/skins, shown by core/skinpicker.py): their names, a few words about each -----
SKIN_NAMES = {'silver': 'Hi-fi silver', 'mono': 'Monochrome', 'tagger': 'Tag desk', 'playlist': 'Playlist 98',
              'jukebox': 'Jukebox', 'pocket': 'Pocket synth', 'twoink': 'Two-ink print', 'tracker': 'Tracker 87'}
SKIN_NOTES = {'silver': 'The original: a silver hi-fi with a green display',
              'mono': 'Black and white, typewriter labels',
              'tagger': 'Classic Windows: compact lists, coloured icons',
              'playlist': 'A late-90s music player: green on black, steel keys',
              'jukebox': 'Brushed metal, striped lists, glossy blue',
              'pocket': 'Warm and rounded, thin lines, a colour per tool',
              'twoink': 'A poster in pink and blue ink, with printed dots',
              'tracker': 'An 80s home computer: pixel letters, square keys'}

language.register(__name__)
