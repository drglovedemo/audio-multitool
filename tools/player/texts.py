"""Every owner-facing text of the Player (v.8.4.0), except the mini player's and the few words the page shares with it
(Play, Pause, Previous song, Volume…): those are in ``mini_texts.py``. Covers the page (``ui.py``), the equalizer
(``eq_ui.py``, ``eq_presets.py``), the sidebar panel (``dock.py``), the messages ``logic.py``, ``stream.py`` and
``output.py`` show, and the sidebar tooltip. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``
(``core.language``). Words in braces are filled in by the code; ``Plural`` texts pick their form from ``count``.

What the code compares stays language-free: an equalizer preset is kept under its English name (``eq_presets.PRESETS``,
``CUSTOM``; the combo box keeps it as item data and shows ``PRESET_NAMES``), the repeat mode under ``logic.REPEAT_*``
(``REPEAT_TIPS`` / ``REPEAT_NAMES`` are keyed by them), and the start of a song's error is always “name” (the page
tells a song's own error from the sound output's by that).
"""
from core import language
from core.language import Plural

# ----- the sidebar tooltip and the ▾ menu -----
DESCRIPTION = 'Plays songs and videos (sound only) from a list. Never changes your files.'
SIDEBAR_RECENT = 'Recently opened folders'
SIDEBAR_NONE = 'No folders added yet'
SIDEBAR_NONE_TIP = 'Folders you add in the Player show up here.'
DOCK_OPEN_TIP = 'Go to the Player.'
DOCK_OPEN_NAME = 'Open Player'

# ----- the top row and the list -----
ADD_FILES = 'Add files…'
ADD_FOLDER = 'Add folder…'
PLAY_SELECTED = 'Play the selected song'         # in the list of shortcuts (F1)
REMOVE = 'Remove'
REMOVE_TIP = 'Take the selected songs off the list.'
CLEAR = 'Clear'
CLEAR_TIP = 'Empty the list and stop. Nothing is deleted.'
FIND = 'Search the list'
FIND_PLACEHOLDER = 'Search title, artist, album'
FIND_TIP = 'Search the list by title, artist, album or file name ({keys})'
FIND_CLEAR = 'Clear the search and show every song'
FIND_TO_LIST = 'Search: go to the songs found'
FOUND = '{count} of {total} songs'
FOUND_NONE = 'No song in the list matches “{text}”.'
SAVE_LIST = 'Save the list as a playlist…'
SAVE_LIST_LABEL = 'Name of the playlist file:'
JOB_SAVE_LIST = 'Save the Player’s list as a playlist'
LIST_SAVED = Plural('Saved {count} song as “{name}”.', 'Saved {count} songs as “{name}”.')
SLEEP = 'Sleep timer'
SLEEP_OFF = 'Off'
SLEEP_MINUTES = '{count} minutes'
SLEEP_AFTER_SONG = 'After this song'
SLEEP_SHOWN = 'Stops in {count} min'
SLEEP_SHOWN_SONG = 'Stops after this song'
SLEEP_CANCEL_TIP = 'Click to turn the sleep timer off'
SLEEP_IS_OFF = 'The sleep timer is off.'
SLEEP_PAUSED = 'The sleep timer paused the music.'
MORE = 'More'
MORE_TIP = 'More for the list'
MENU_PLAY = 'Play'
MENU_PLAY_NEXT = 'Play next'
MENU_TOP = 'Move to top'
MENU_UP = 'Move up'
MENU_DOWN = 'Move down'
MENU_SHOW = 'Show in {manager}'
INFO_ACTION = 'File info…'
INFO_TITLE = 'File info'
INFO_READING = 'Reading the file…'
INFO_FAILED = '“{name}” could not be read. {reason}'
INFO_FILE = 'File'
INFO_NAME = 'Name'
INFO_FOLDER = 'Folder'
INFO_TYPE = 'File type'
INFO_SIZE = 'Size'
INFO_SIZE_VALUE = '{size} ({count} bytes)'
INFO_CHANGED = 'Last changed'
INFO_SOUND = 'Sound'
INFO_CODEC = 'Codec'
INFO_QUALITY = 'Compression'
INFO_LOSSLESS = 'Lossless'
INFO_LOSSY = 'Lossy'
INFO_BITRATE = 'Bit rate'
INFO_KBPS = '{count} kbps'
INFO_KBPS_ABOUT = 'about {count} kbps'
INFO_SAMPLE_RATE = 'Sample rate'
INFO_BIT_DEPTH = 'Bit depth'
INFO_BITS = '{count} bit'
INFO_CHANNELS = 'Channels'
INFO_MONO = 'Mono'
INFO_STEREO = 'Stereo'
INFO_LENGTH = 'Length'
INFO_ENCODER = 'Made with'
INFO_PICTURE = 'Picture'
INFO_COVER = 'Cover'
INFO_NO_COVER = 'None in the file'
UNDO = 'Undo'
UNDO_WHAT = 'Undo Remove, Clear or dragging'
UNDO_MOVE = 'Undo the move'
UNDO_REMOVE = Plural('Put back {count} song', 'Put back {count} songs')
BRING_BACK = 'Bring back the last list'
REMOVED = Plural('Took {count} song off the list.', 'Took {count} songs off the list.')
PUT_BACK = Plural('{count} song is back in the list.', '{count} songs are back in the list.')
WILL_PLAY_NEXT = Plural('“{title}” plays next.', '{count} songs play next, starting with “{title}”.')
MOVED = Plural('Moved “{title}”.', 'Moved {count} songs.')
MOVED_SHUFFLE = 'Shuffle is on, so what plays next stays the same.'
MOVED_BACK = 'Everything is back where it was.'
DRAG_FINDING = 'Clear the search first, then drag songs to move them.'
NEXT = 'Next: {title}'
NEXT_AGAIN = 'Next: this song again'
NEXT_NONE = 'This is the last song'
GO_TO_PLAYING = 'Go to the playing song'
TALL_LIST = 'Taller list'
TALL_LIST_TIP = 'Hide the cover and the song’s name, so more songs fit.'
SHOW_COVER = 'Show the cover'
SHOW_COVER_TIP = 'Show the cover and the song’s name again.'
ROW_REMOVE = 'Remove from the list'
MINUTES = '{minutes} min'
HOURS = '{hours} h {minutes} min'
TIME_LEFT = '{time} left'
COLUMNS = ('Title', 'Artist', 'Album', 'Length')
LIST_NAME = 'Songs to play'
EMPTY_HINT = 'Add songs to play them — or drop them on this window.'
NO_SONGS = 'Add songs to the list first.'
ADD_SONGS_TITLE = 'Add songs'
MEDIA_FILTER = 'Songs, videos and playlists ({extensions});;All files (*.*)'
ADD_FOLDER_TITLE = 'Add the songs in this folder (and subfolders)'

# ----- what is playing -----
ARTIST_AND_ALBUM = 'Artist and album'
ALBUM = 'Album'
EDIT_TAGS = 'Edit tags'
EDIT_TAGS_TIP = 'Open this song in Library & Tags to change its tags or cover.'
BIG_VIEW = 'Big view'
LIST_VIEW = 'List view'
BIG_VIEW_TIP = 'Show the cover large and hide the song list and the equalizer.'
COVER_MOVE_TIP = 'Drag sideways to put the cover on the left, in the middle or on the right.'
COVER_GRIP_TIP = 'Drag to resize the cover. Double-click for the usual size.'
ROW_GRIP = 'Size of the rows and covers'
ROW_GRIP_TIP = 'Drag to make the rows and covers bigger or smaller. Double-click for the usual size.'
ROW_GRIP_SIZE = '{size} pixels'
LIST_VIEW_TIP = 'Show the song list and the equalizer again.'
MUTE = 'Mute'
UNMUTE = 'Sound on'
VOLUME_TIP = 'Volume of the Player. Your computer\'s own volume still applies.'
POSITION_OF = '{played} of {length}'            # a seek bar's spoken value: "1:05 of 3:20"
SHUFFLE = 'Shuffle'
REPEAT = 'Repeat'
SHUFFLE_TIPS = {True: 'Shuffle: on', False: 'Shuffle: off'}
SHUFFLE_NAMES = {True: 'Shuffle, on', False: 'Shuffle, off'}
REPEAT_TIPS = {'off': 'Repeat: off', 'all': 'Repeat: the whole list', 'one': 'Repeat: this song'}
REPEAT_NAMES = {'off': 'Repeat, off', 'all': 'Repeat, whole list', 'one': 'Repeat, this song'}

# ----- the status line -----
READING = 'Reading songs…'
JOB_ADD = Plural('Add {count} item to the Player', 'Add {count} items to the Player')
ADDED = Plural('Added {count} song.', 'Added {count} songs.')
PLAYED_LISTED = 'Playing “{title}”, already in the list.'
ADDED_MORE = Plural('Added {count} more song.', 'Added {count} more songs.')
NOT_ADDED = ' Not added: {notes}'
NOTHING_FOUND = 'Nothing to play was found. {notes}'
LAST_SONG = 'That was the last song.'
REOPENED = Plural('Your last list is back: {count} song.', 'Your last list is back: {count} songs.')
BROUGHT_BACK = Plural('Added the {count} song of your last list.', 'Added the {count} songs of your last list.')
LIST_KEPT = Plural('Your last list ({count} song) is kept.', 'Your last list ({count} songs) is kept.')
LIST_ADD = 'Add it here'
LIST_DAMAGED = 'Your last list could not be reopened: its file is damaged. Your songs are untouched: add them again.'
CONNECTING = 'Connecting'                       # every "connecting" message starts with this word
CONNECTING_OUTPUT = 'Connecting to the sound output…'
CONNECTING_TO = 'Connecting to “{name}”…'
FILE_GONE = '“{name}” is not there any more.'
FOLDER_GONE = 'The folder “{name}” is not there any more, so it was taken off the list.'
NOTE_CANNOT_PLAY = '{name} (cannot be played: {reason})'

# ----- why a song or the sound output failed (the song's own errors start with “name”) -----
STREAM_PROBLEMS = {
    'missing': 'could not be found (moved or deleted).',
    'permission': 'could not be opened: the app is not allowed to read it.',
    'invalid': 'could not be played: it is damaged or is not a sound file.',
    'silent': 'could not be played: it has no sound in it.',
    'io': 'stopped: the file could not be read any more (was its drive disconnected?).',
}
STREAM_NAMED = '“{name}” {words}'
STREAM_UNPLAYABLE = '“{name}” could not be played.'
STREAM_SAID = ' ffmpeg said: {detail}'
STREAM_FAILED = '“{name}” could not be played: {error}'
NO_SCIPY = ('The equalizer could not start because the “scipy” package is not installed. Install the app\'s '
            'requirements again (see the README), or switch the equalizer off.')
NO_OUTPUT = ('No sound output found. Connect speakers or headphones, or choose a sound output in your computer\'s '
             'sound settings, then press Play again.')
DISCONNECTED = ('The sound output “{name}” was disconnected and no other one was found. Playback is paused: connect '
                'speakers or headphones, then press Play.')
NOT_RESPONDING = ('The sound output “{name}” stopped working. Playback is paused: press Play to try again, or choose '
                  'another output in your computer\'s sound settings.')
EMPTY = '“{name}” could not be played: it has no sound in it.'
CHOSEN_MISSING = ('The sound output “{name}” is not connected, so the Player uses “{using}” for now. It goes back to '
                  '“{name}” when it is connected again.')
CHOSEN_BUSY = ('The sound output “{name}” could not be opened (another app may be using it on its own), so the Player '
               'uses “{using}” for now and tries “{name}” again later.')
CHOSEN_BACK = 'The Player plays on “{name}” again.'
OUTPUT_NAME = 'Sound output'
OUTPUT_LINE = 'Sound output: {name}'          # a line of the "…" menu (button layout "Minimal")
OUTPUT_TIP = 'Sound output: {name}. Click to choose where the Player plays (the computer\'s sound stays where it is).'
OUTPUT_DEFAULT = 'Follow the {system} default'
OUTPUT_DEFAULT_SHORT = 'the {system} default'
OUTPUT_DEFAULT_LABEL = '{system} default'                # the output key's words
OUTPUT_MISSING = '{name} (not connected)'
OUTPUT_LOOKING = 'Looking for sound outputs…'
OUTPUT_CHOSEN = 'The Player now plays on “{name}”.'
OUTPUT_CHOSEN_DEFAULT = 'The Player now follows the {system} default output.'
OUTPUT_COULD_NOT_OPEN = ('The sound output “{name}” could not be opened. Choose another output in your computer\'s '
                         'sound settings, then press Play again.')

# ----- the equalizer -----
EQ_NAME = 'Equalizer'
EQ_TIP = 'Turn the equalizer on or off. The sliders keep their places. Moving one turns it on.'
PRESET_NAME = 'Equalizer preset'
PRESET_TIP = 'Ready-made slider settings and your own. Moving a slider by hand changes this to Custom.'
PRESET_NAMES = {'Flat': 'Flat', 'Bass boost': 'Bass boost', 'Bass cut': 'Bass cut', 'Vocal': 'Vocal',
                'Treble boost': 'Treble boost', 'Loudness': 'Loudness', 'Custom': 'Custom'}
OWN_PRESETS = 'Your presets'               # the menu's heading over the owner's own presets
SAVE_PRESET = 'Save as preset…'
RENAME_PRESET = 'Rename “{name}”…'
DELETE_PRESET = 'Delete “{name}”'
PRESET_MORE = 'Your presets: save, rename, delete'
PRESET_MORE_TIP = 'Save the sliders as one of your presets, or rename or delete one of yours.'
RENAME_PRESET_NONE = 'Rename preset…'
DELETE_PRESET_NONE = 'Delete preset'
OWN_PRESET_TIP = 'Your own preset: brings back its bands and their levels.'
SAVE_PRESET_TITLE = 'Save equalizer preset'
SAVE_PRESET_LABEL = ('Name for the sliders as they are now (their bands too). Using the name of one of your presets '
                     'replaces it.')
RENAME_PRESET_TITLE = 'Rename preset'
RENAME_PRESET_LABEL = 'New name for “{name}”:'
SAVE_BUTTON = 'Save'
RENAME_BUTTON = 'Rename'
CANCEL = 'Cancel'
DELETE_PRESET_QUESTION = 'Delete your preset “{name}”?'
DELETE_PRESET_INFO = 'The sliders stay as they are. The built-in presets stay too.'
DELETE_BUTTON = 'Delete'
KEEP_BUTTON = 'Keep it'
NAME_EMPTY = 'Type a name.'
NAME_TOO_LONG = 'Use at most {count} characters.'
NAME_BUILT_IN = '“{name}” is a built-in preset. Choose another name.'
NAME_TAKEN = 'You already have a preset called “{name}”. Choose another name.'
PRESETS_FULL = 'You have {count} presets, the most there can be. Delete one first, or use the name of one to replace it.'
ADJUST = 'Adjust bands'
ADJUST_TIP = 'Show or hide the sliders. The equalizer works either way.'
ROOM_NOTE = 'Boost lowers the volume by {db} dB'
ROOM_TIP = ('At this volume there is no room left for the boost, so the whole song is turned down a little instead of '
            'distorting. Turn the volume down here and up on your computer, speakers or headphones, and the boost is '
            'heard in full.')
LIMITER = 'Limiter'
LIMITER_TIP = ('Turns loud moments down smoothly before they can distort, so a boost can be louder. Works only while the '
               'equalizer makes something louder.')
LIMITER_NOTE = 'Limiter off: loud parts can distort'
LIMITER_QUESTION = 'Turn the limiter off?'
LIMITER_WARNING = ('Without the limiter, loud parts can go past the maximum and sound harshly distorted. Only do this '
                   'if your music has room to spare.')
LIMITER_TURN_OFF = 'Turn limiter off'
LIMITER_KEEP = 'Keep it on'
RESET = 'Reset'
RESET_TIP = 'Put every slider back to 0 dB.'
ADD_BAND = 'Add band'
ADD_TIP = 'Add a band at 0 dB, at a free frequency. Type another frequency in its box if you like.'
ADD_FULL = '{count} bands is the most the equalizer can have.'
REMOVE_BAND = 'Remove band'
REMOVE_BAND_NAMED = 'Remove {name}'
REMOVE_BAND_NAME = 'Remove the {name} band'
REMOVE_BAND_TIP = 'Remove the band you last clicked or typed in.'
REMOVE_PICK = 'Click a band\'s slider or frequency box first, then press this to remove that band.'
REMOVE_FEW = 'The equalizer needs at least {count} bands.'
STANDARD_BANDS = 'Standard bands'
STANDARD_TIP = 'Go back to the ten standard bands (31 Hz to 16 kHz). The sliders keep roughly the same shape.'
STANDARD_ALREADY = 'The bands are already the standard ten.'
FREQUENCY_HELP = 'Type a frequency from 20 Hz to 20 kHz, such as 62, 1.5k or 1500.'
FREQUENCY_BOX_TIP = '{help} Press Enter to use it.'
FREQUENCY_NAME = 'Frequency of the {name} band'
NOT_A_FREQUENCY = '“{shown}” is not a frequency. {help}'
OUTSIDE_RANGE = '{name} is outside what the equalizer can use. {help}'
BAND_TAKEN = 'Another band already uses {name}. Choose a different frequency.'
GAIN_ZERO = '0 dB'
GAIN_PLUS = 'plus {db} dB'
GAIN_MINUS = 'minus {db} dB'
RATE_NOTE = Plural('The {listed} band is too high for this sound output ({rate}) and is switched off.',
                   'The {listed} bands are too high for this sound output ({rate}) and are switched off.')
AND = ' and '                                   # joins the last two band names: "62 Hz, 125 Hz and 16 kHz"

language.register(__name__)
