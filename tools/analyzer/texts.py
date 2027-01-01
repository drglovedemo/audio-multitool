"""Every owner-facing text of the BPM & Key tool (v.8.4.0): the page (``ui.py``), the messages and notes ``logic.py``
makes, the list copied or saved as CSV, and the sidebar tooltip. English; the Spanish (Mexico) texts are in
``texts_es_mx.py`` (``core.language``). Words in braces are filled in by the code; ``Plural`` texts pick their form
from ``count``. The command line (``cli.py``) stays English.

What the code compares stays language-free: the BPM range is saved as ``logic.AUTOMATIC`` or "70–140" (the combo box
keeps it as item data and shows ``RANGE_NAMES``), and a key is kept as "A minor" (``logic.Result.key``): ``KEY_MODES``
and ``NOTE_NAMES`` only change the words *shown* ("La menor").
"""
from core import language
from core.language import Plural

# ----- the sidebar tooltip and names -----
DESCRIPTION = 'Finds the tempo (BPM) and musical key of songs, with Camelot codes for DJ mixing. Works offline.'
TOOL_NAME = 'BPM & Key'                 # as the busy note names it (the sidebar's own name is in app/texts.py)

# ----- the top row -----
ADD_FILES = 'Add files…'
ADD_FOLDER = 'Add folder…'
REMOVE = 'Remove'
REMOVE_TIP = 'Take the selected songs off the list (Delete key). Nothing is deleted.'
CLEAR = 'Clear'
CLEAR_TIP = 'Empty the list. Nothing is deleted.'
RANGE_LABEL = 'BPM range'
RANGE_NAMES = {'Automatic': 'Automatic'}        # the shown name of a range; "70–140" and the like are the same
RANGE_TIP = 'A range halves or doubles every BPM to fit, as in DJ software.'

# ----- the list -----
COLUMNS = ('File', 'BPM', 'Key', 'Camelot', 'Notes')
LIST_NAME = 'BPM and key results'
CAMELOT_TIP = 'Same code, one step apart (8A–9A) or same number (8A–8B): they mix well.'
EMPTY_HINT = 'Add songs, or drop them here.'
STATUS_WAITING = 'Waiting'
STATUS_NOT_DONE = 'Not analyzed'
FROM_TAGS = 'values from its tags'          # beside the state, when the values shown are the tags' own
FROM_TAGS_TIP = 'From the song’s own tags; not analyzed by the app.'
KEY_MODES = {'major': 'major', 'minor': 'minor'}    # the shown words after the note's letter ("A minor")

# How a key's notes are written; Spanish has its own names (La menor, short: Lam)
NOTE_NAMES = {note: note for note in ('C', 'C#', 'Db', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'G#', 'Ab', 'A', 'Bb', 'B')}

# ----- a DJ set: how one song goes into the next (setorder.py) -----
CHANGE_KEYS = {'same': 'same key', 'up': 'one key step up', 'down': 'one key step down', 'twin': 'major and minor of the same number',
               'lift': 'two key steps up', 'far': 'the keys clash'}
CHANGE_SAME_BPM = 'same BPM'
CHANGE_DOUBLE = 'at double speed'
CHANGE_HALF = 'at half speed'
CHANGE_UNKNOWN = 'a BPM or key is missing'
CHANGE_KEYS_SHORT = {'same': 'same key', 'up': 'key +1', 'down': 'key −1', 'twin': 'major/minor', 'lift': 'key +2',
                     'far': 'keys clash'}
CHANGE_WORDS = {'good': 'Good', 'possible': 'Possible', 'hard': 'Hard', 'unknown': 'Can’t tell'}

# ----- the DJ set (setview.py, setrows.py, swappanel.py) -----
MAKE_SET = 'Make a DJ set…'
MAKE_SET_COUNT = 'Make a DJ set ({count})…'
MAKE_SET_TIP = 'Put the selected songs, or all, in a good order for mixing.'
SET_NEEDS = 'Add songs first.'
SET_INVITE = ' Next: “Make a DJ set…” puts them in a good order for mixing.'
SET_PICK = 'Select songs for the new set (or none, for all), then press “Make a DJ set…”.'
SET_MENU_NEW = 'Make a new DJ set of these'
SET_MENU_ADD = 'Add to the DJ set'
SET_ADDED = Plural('Added {count} song to the DJ set, where it fits best.', 'Added {count} songs to the DJ set, each where it fits best.')
SET_HAS_THEM = 'These songs are in the DJ set already.'

SETS_TITLE = 'DJ sets'
SETS_TIP = 'Songs in a good order for mixing.'
SET_NEW = 'New set'
SET_NEW_TIP = 'Start an empty one. Undo brings this one back.'
SET_PLAYING = 'Playing now'
SET_CLEAR, SET_CLEAR_TIP = 'Clear list', 'Take every song out. Undo brings them back; no file is deleted.'
SET_RENAME, SET_RENAME_TITLE, SET_RENAME_LABEL, SET_RENAME_DO = 'Rename…', 'Name the set', 'Name:', 'OK'
JOB_AGAIN = Plural('Hear {count} song of the DJ set again', 'Hear {count} songs of the DJ set again')
SET_UNDO = 'Undo'
SET_UNDO_TIP = 'Undo: {what}'
SET_UNDO_NONE = 'Nothing to undo yet.'
SET_UNDO_WHAT = {'new': 'the new set', 'order': 'the new order', 'move': 'moving songs', 'pin': 'pinning', 'out': 'taking songs out',
                 'swap': 'the swap', 'speed': 'the other speed', 'add': 'adding songs', 'clear': 'clearing the list', 'name': 'the new name',
                 'mix': 'the kind of mix', 'whole': 'how much of each song'}
SET_SETTLED = 'Listened to every song. They are where they mix best.'
SET_PARTS = {'dj': 'DJ cut', 'whole': 'Whole songs'}
SET_PARTS_NAME = 'How much of each song'
SET_PARTS_TIP = 'DJ cut: each song is left where the next one fits best.'
JOB_HEAR = Plural('Listen to {count} song for its transitions', 'Listen to {count} songs for their transitions')
SET_ORDER = 'Order again'
SET_ORDER_TIP = 'Find the best order again. Pinned songs stay.'
SET_PIN = 'Pin'
SET_UNPIN = 'Unpin'
SET_PIN_TIP = '“Order again” leaves pinned songs where they are.'
SET_SWAP = 'Find a better song…'
SET_SWAP_TIP = 'Show songs that fit better here.'
SET_OUT = 'Take out'
SET_OUT_TIP = 'Take the selected songs out of the set. No file is deleted.'
SET_PLAY = 'Play the set'
SET_PLAY_TIP = 'Double-click a song to begin there.'
SET_PLAY_HERE = 'Play the set from here'
SET_TO_PLAYER = 'Play in the Player'
DECK_NAME = 'Set player'
DECK_PLAY, DECK_PAUSE, DECK_BACK, DECK_NEXT = 'Play', 'Pause', 'Previous song', 'Next song'
DECK_CLOSE = 'Stop'
DECK_MIX, DECK_MIX_TIP = 'Mix now', 'Go into the next song at the next bar.'
DECK_LOW, DECK_MID, DECK_HIGH, DECK_FILTER = 'Low', 'Mid', 'High', 'Filter'
DECK_KNOB_TIP = 'Drag up or down. Double-click: back to the middle.'
DECK_FILTER_TIP = 'Down: only low sounds stay. Up: only high ones.'
DECK_OFF = 'off'
DECK_VOLUME = 'Volume'
DECK_PLACE = 'Place in the song'
DECK_IN, DECK_MIXING, DECK_LAST, DECK_WAIT = 'Mix in {time}', 'Mixing…', 'Last song', 'Getting ready…'
DECK_COMES = 'Next'
MIX_NAME = 'Into the next song'
MIX_KINDS = {'': 'Auto', 'blend': 'Bass swap', 'filter': 'Filter out', 'open': 'Open up', 'layers': 'Layers', 'drop': 'Drop', 'echo': 'Echo out', 'fade': 'Fade', 'cut': 'Cut'}
MIX_TIPS = {'': 'The app chooses.', 'blend': 'The next song comes in without its bass. Halfway the basses change over.',
            'filter': 'The song gets thinner from the bass up, until it is gone.', 'open': 'The next song starts muffled and opens up.',
            'layers': 'Highs, then middle, then bass move over one by one.', 'drop': 'The bass goes, a beat of silence, then the next song with everything.',
            'echo': 'The last beat echoes away under the next song.', 'fade': 'One gets softer while the other gets louder.', 'cut': 'Straight over, on the beat.'}
MIX_AUTO = 'The app chooses: {kind}. {why}'
MIX_NOT = {'beat': 'Needs a clear beat in both songs.', 'speed': 'The speeds are too far apart.', 'bass': 'The next song has no bass to drop into.'}
MIX_SUGGESTED = 'Suggested: {kind}. {why}'
MIX_WHY = {'beat': 'There is no clear beat to go by.', 'speed': 'The speeds are too far apart to mix on the beat.', 'keys': 'The keys clash.',
           'thin_start': 'The next song starts softly.', 'energy': 'The next song has more energy.', 'quiet_end': 'This song ends quietly.',
           'lands': 'It lands where the next song gets going.', 'voices': 'The voices stay apart.', 'part': 'A part of this song ends there.',
           'phrase': 'Both songs begin a phrase there.',
           'bass': 'Both songs have heavy bass.', 'steady': 'Both songs keep going steadily.'}
MIX_INTO = 'Into {number}'
MIX_LENGTH = 'Length'
MIX_BEATS, MIX_BEATS_AUTO = '{beats} beats · {time}', 'Auto: {beats} beats · {time}'
MIX_LENGTH_TIP = 'Double-click: the app chooses.'
MIX_ROOM = 'There is no room for more.'
MIX_LISTEN, MIX_BACK = 'Listen', 'Back to Auto'
MIX_GROW, MIX_SHRINK, MIX_CLOSE = 'Show it bigger, in the list', 'Show it smaller', 'Close'
MIX_READING, MIX_UNREAD = 'Listening to both songs…', 'One of the songs could not be read.'
SET_UP = 'Move up'
SET_DOWN = 'Move down'
SET_COUNT_AS = 'Count as {bpm} BPM'

SET_LIST_NAME = 'DJ set, songs in the order they play'
SET_ONE = 'A set needs at least two songs. Add more.'
SET_SONGS = Plural('{count} song', '{count} songs')
SET_LENGTH_HOURS = '{hours} h {minutes} min'
SET_LENGTH = '{minutes} min'
SET_GOOD, SET_POSSIBLE = Plural('{count} good', '{count} good'), Plural('{count} possible', '{count} possible')
SET_HARD, SET_UNKNOWN = Plural('{count} hard', '{count} hard'), Plural('{count} can’t tell', '{count} can’t tell')
SET_CHANGES = 'Changes: {counts}'
RIGHT_BPM, RIGHT_KEY = 'Right BPM', 'Right key'
LET_APP_DECIDE = 'Let the app decide'
NOTE_CHOSEN = 'Chosen by you'
SET_BPM_TIP = 'Unsure BPM. Click the right speed.'
SET_KEY_TIP = 'Unsure key; could also be {key}.'
SET_KEY_TIP_PLAIN = 'Unsure key.'
SET_PINNED_TIP = 'Pinned: “Order again” leaves it here.'
SET_GONE = 'file not found'
SET_GONE_TIP = 'The file was moved, renamed or deleted: {path}'

# the one line above the list that says what to do next
HINT_BPM = Plural('{count} song has an unsure BPM. Click the right speed, then Order again.',
                  '{count} songs have an unsure BPM. Click the right speeds, then Order again.')
HINT_SHOW = 'Show it'
HINT_ORDER = 'A speed was changed. Press Order again.'
HINT_CLASH = '{hard} of {all} changes are hard. Add songs with closer keys and speeds.'
HINT_HARD = Plural('{count} change is hard. Find a better song, or listen first.',
                   '{count} changes are hard. Find better songs, or listen first.')
HINT_KEY = Plural('{count} song has an unsure key (“?”). Listen to its changes.',
                  '{count} songs have an unsure key (“?”). Listen to their changes.')
HINT_READY = 'Every change fits.'

ASIDE_TITLE = 'Not placed ({count})'
ASIDE_ROW = 'Not placed: drag a song into the set to use it'
ASIDE_SHOW_TIP = 'Show them at the end of the list'
ASIDE_WHY = {'both': 'no BPM or key found', 'bpm': 'no BPM found', 'key': 'no key found', 'not_done': 'not analyzed yet',
             'failed': 'could not be read'}

SET_ORDERING = Plural('Putting {count} song in order…', 'Putting {count} songs in order…')
JOB_SET = Plural('Put {count} song in order', 'Put {count} songs in order')
SET_MADE = Plural('{count} song is in the set.',
                  '{count} songs are in order. Drag to move them.')
SET_MADE_ASIDE = Plural(' {count} could not be placed: it is at the end of the list.', ' {count} could not be placed: they are at the end of the list.')
SET_ORDERED = 'Ordered again.'
SET_ORDERED_SAME = 'This is already the best order the app finds.'
SET_UNDONE = 'Undone: {what}.'
SET_SWAPPED = '“{name}” is number {number} now.'
SET_LEFT_OUT = Plural(' {count} song that is not placed is left out.', ' {count} songs that are not placed are left out.')
SET_CHOOSE_FIRST = 'First click a song in the set.'

# ----- saving the set as a folder (setsave.py, savewindow.py) -----
SETSAVE_NAME = 'DJ set {date}'
SETSAVE_TRACK_LIST = 'Track list'
SETSAVE_LANG = 'en'
SETSAVE_COLUMNS = ('#', 'Song', 'Artist', 'BPM', 'Key', 'Length', 'Into the next song')
SETSAVE_NOTHING = 'No song could be saved. {reason}'
SETSAVE_AS_MP3 = 'saved as an MP3'
SETSAVE_NO_TAGS = 'this kind of file has no place for BPM and key; copied as it is'
SETSAVE_TAGS_FAILED = 'copied without the new tags ({reason})'
SETSAVE_LOST = '(an MP3 cannot hold: {names})'
SETSAVE_SHORT = 'The MP3 did not come out as long as the song.'

SAVE_SET = 'Save set…'
SAVE_SET_SHORT = 'Save…'
SAVE_SET_TIP = 'The songs in a folder, for a USB stick or any DJ program, or the whole set as one file.'
SAVESET_TITLE = 'Save DJ set'
SAVESET_SUMMARY = Plural('{count} song, {size}, in a new folder', '{count} songs, {size}, in a new folder')
SAVESET_WHAT = 'Numbered copies with BPM and key in their tags, a playlist and a track list.'
SAVESET_NAME = 'Name'
SAVESET_AS = {'folder': 'Songs in a folder', 'mix': 'One mix'}
MIXFILE_WHAT = 'The whole set as one file, with its transitions, and a list of the songs with their times.'
MIXFILE_KIND = 'Format'
MIXFILE_SIZES = {'best': 'Best', 'small': 'Smaller'}
MIXFILE_SUMMARY = Plural('{count} song, about {time}, about {size}', '{count} songs, about {time}, about {size}')
MIXFILE_DO = 'Make mix'
MIXFILE_JOB = Plural('Make a mix of {count} song', 'Make a mix of {count} songs')
MIXFILE_MAKING = 'Making the mix…'
MIXFILE_DONE = 'The mix is in “{folder}”.'
MIXFILE_UNREADABLE = '“{name}” cannot be read. {reason}'
MIXFILE_FAILED = 'The mix could not be made. {reason}'
MIXFILE_CHECK = 'The mix was made, but something is wrong with the finished file, so nothing was saved. {reason} Try again, or choose another format.'
MIXFILE_WRONG = {'unreadable': 'It cannot be read.', 'sound': 'It has no sound, or more than one track of it.', 'short': 'It is {found} long instead of {wanted}.',
                 'chapters': 'The times of the songs are missing in it, or wrong.', 'songs': 'Only {found} of {wanted} songs are in it.'}
SAVESET_KEYS = 'Key in the tags'
SAVESET_KEYS_TIP = 'Most DJ programs read Am.'
SAVESET_MP3 = Plural('Make an MP3 of {count} song that DJ players may not open', 'Make MP3s of {count} songs that DJ players may not open')
SAVESET_MP3_TIP = 'DJ players open MP3, AAC, WAV, AIFF, FLAC and ALAC.'
SAVESET_WHERE = 'Saved in “{folder}”'
SAVESET_MISSING = Plural('{count} song is left out because its file is gone: {name}.', '{count} songs are left out because their files are gone: {name}…')
SAVESET_ASIDE = Plural('{count} song that is not placed is left out.', '{count} songs that are not placed are left out.')
SAVESET_FULL = 'There is not enough room on the drive: {size} needed, {free} free.'
SAVESET_DO = 'Save set'
SAVESET_JOB = Plural('Save a DJ set of {count} song', 'Save a DJ set of {count} songs')
SAVESET_PROGRESS = '{done} of {total}: {name}'
SAVESET_SAVING = Plural('Saving {count} song…', 'Saving {count} songs…')
SAVESET_DONE = Plural('Saved {count} song in “{folder}”.', 'Saved {count} songs in “{folder}”.')
SAVESET_FAILED = Plural(' {count} could not be saved: {first}', ' {count} could not be saved: {first} …')
SAVESET_NOTES = Plural(' {count} came out a little different; see Activity.', ' {count} came out a little different; see Activity.')
SAVESET_STOPPED = 'Stopped. Nothing was saved.'
SAVESET_OPEN = 'Open folder'
SAVESET_OPEN_TIP = 'Open the folder of the set that was saved last.'
SAVED_SETS, SAVED_SHORT = 'Saved sets', 'Saved'
SAVED_SETS_TIP = 'Open a set you saved before. Undo brings this one back.'
SAVED_NONE = 'No saved sets yet'
SAVED_LINE = Plural('{name}  ({count} song)', '{name}  ({count} songs)')
SAVED_OPENED = 'Opened “{name}”.'
SAVED_GONE = 'The songs of “{name}” cannot be found any more.'
SET_NOT_KEPT = 'The set could not be remembered for the next start: {reason}'

SET_ADD, SET_ADD_TIP = 'Add songs', 'Each goes where it fits best.'
SET_ADD_LIST, SET_ADD_FILES, SET_ADD_FOLDER = 'From BPM & Key…', 'Files…', 'Folder…'
SET_PICK_MORE = 'Select songs, then press “Make a DJ set…” and choose “Add to the DJ set”.'
SET_LISTENING = 'Listening to the songs: {done} of {total}'
SET_FROM_FILES = 'Reading and analyzing the songs…'
SET_NOTHING_NEW = 'No new songs to add.'
ROW_INTO = 'Into the next song: {change}'
PANEL_NUMBER = 'Song {number}'
PANEL_ASIDE = 'Not placed'
PANEL_NONE = 'Click a song to work on it. Drag songs to move them.'
PANEL_SEVERAL = Plural('{count} song selected', '{count} songs selected')
PANEL_SPEED = 'Right speed?'
PANEL_LISTEN = 'Listen to the change'
ENERGY_WORD = 'Energy'
ENERGY_LINE = 'Energy from the first song to the last'
EMPTY_TITLE = 'Make your first DJ set'
EMPTY_TITLE_AGAIN = 'New DJ set'
EMPTY_CHOOSE = 'Choose songs'
EMPTY_STEPS = ('1. Choose songs', '2. Check the order', '3. Save it')
EMPTY_STEPS_MORE = ('From BPM & Key, or straight from your folders.', 'The app orders them. You see which changes fit.',
                    'A folder with numbered songs for your stick or DJ program.')

SHAPE_NAME = 'Order'
SHAPES = {'tempo': 'Slow to fast', 'falling_tempo': 'Fast to slow', 'smooth': 'Smoothest mixes', 'keys': 'Around the keys', 'artists': 'Mix up the artists',
          'rising': 'Energy rises', 'peak': 'Peak near the end', 'waves': 'Waves', 'ends': 'Strong start and finish'}
SHAPE_TIPS = {'tempo': 'By BPM.', 'falling_tempo': 'By BPM.', 'smooth': 'Only how well each song goes into the next.', 'keys': 'Step by step through the keys.',
              'artists': 'The same artist never twice in a row, where that can be.', 'rising': 'By energy.', 'peak': 'By energy.',
              'waves': 'Energy up and down, about every six songs.', 'ends': 'Calmer in the middle.'}
SHAPE_TIP = 'How “Order again” puts the songs.'
ENERGY_TIP = 'Energy {energy} of 10, the app’s own estimate'
ENERGY_NONE = 'Energy not known yet'
ENERGY_FINDING = Plural('Listening for the energy of {count} song…', 'Listening for the energy of {count} songs…')
ENERGY_FOUND = 'The energy of the songs is there now.'

LISTEN = 'Listen'
LISTEN_MENU = 'Listen to the change after this song'
LISTEN_STOP = 'Stop'
LISTEN_TIP = 'Hear how this song goes into the next.'
LISTEN_NEEDS = 'Click a song that has another one after it.'
LISTEN_JOB = 'Prepare a change to listen to'
LISTEN_PREPARING = 'Preparing the change…'
LISTEN_PLAYING = '“{one}” into “{other}”.'
LISTEN_LOOSE = ' Their speeds are too far apart to match the beats.'
CLIP_UNREADABLE = '“{name}” could not be read.'
CLIP_TOO_SHORT = 'These songs are too short to hear the change.'

SWAP_TITLE = 'Better as number {number}'
SWAP_NOW = 'Now: {name}'
SWAP_FROM = 'From {number}'
SWAP_INTO = 'Into {number}'
SWAP_IN_SET = 'number {number} now; the two change places'
SWAP_OUTSIDE = 'not in the set yet'
SWAP_DO = 'Swap'
SWAP_DO_NAME = 'Swap with {name}'
SWAP_NONE = 'No other song fits better here. You can drag this one somewhere else, or take it out.'
SWAP_CLOSE = 'Close'
SWAP_CLOSE_WHAT = 'Close the songs offered by Swap'

# ----- the buttons under the list -----
PLAY = 'Play'
PLAY_TIP = 'Play the selected songs (right-click for Add to queue).'
OPEN_FOLDER = 'Open folder'
OPEN_FOLDER_TIP = 'Open the folder of what was saved last.'
COPY = 'Copy results'
COPY_COUNT = 'Copy results ({count})'
COPY_TIP = 'Copy the list, to paste into a spreadsheet.'
SAVE = 'Save as CSV'
SAVE_COUNT = 'Save as CSV ({count})'
SAVE_TIP = 'Save the list for a spreadsheet, in “Reports”.'
SAVE_PLAYLIST = 'Save playlist…'
SAVE_PLAYLIST_TIP = 'Save the songs shown as a playlist file, in “Playlists”.'
PLAYLIST_TITLE = 'Save as playlist'
PLAYLIST_LABEL = 'Name of the playlist file:'
PLAYLIST_SAVE = 'Save'
SAVE_TAGS = 'Save to tags'
SAVE_TAGS_COUNT = 'Save to tags ({count})'
SAVE_TAGS_TIP = 'Write BPM and key into the songs’ tags. Shows first what will be written.'
# The same in a narrow "Top bar" (Settings → Look → Button layout), beside an icon; the full words are then in the tooltip
COPY_SHORT, SAVE_SHORT, SAVE_PLAYLIST_SHORT, SAVE_TAGS_SHORT = 'Copy', 'CSV', 'Playlist…', 'Tags'
COUNT_SUFFIX = ' ({count})'
CANCEL = 'Cancel'
ANALYZE = 'Analyze'
ANALYZE_SELECTED = Plural('Analyze {count} selected song', 'Analyze {count} selected songs')
ANALYZE_COUNT = Plural('Analyze {count} song', 'Analyze {count} songs')
ANALYZE_TIP = 'Analyze the selected songs, or all without a result.'
PLAY_MENU = 'Play'
ADD_TO_QUEUE = 'Add to queue'

# ----- only the songs that mix with one song (the bar above the list) -----
MIX_MENU = 'Show songs that mix with this'
MIX_BAR = Plural('{count} song mixes with “{name}” ({code}, {bpm} BPM)',
                 '{count} songs mix with “{name}” ({code}, {bpm} BPM)')
MIX_NONE = 'No other song in the list mixes with “{name}” ({code}, {bpm} BPM).'
MIX_TIP = 'Close in key, and in speed within 6% (also half or double).'
MIX_ALL = 'Show all'
MIX_ALL_TIP = 'Show every song of the list again.'
MIX_NEEDS = 'First click a song with a BPM and a key.'

# ----- the note above the buttons (what Copy and CSV leave out) -----
SONGS = Plural('{count} song', '{count} songs')
SCOPE_FAILED = Plural('{count} that could not be analyzed', '{count} that could not be analyzed')
SCOPE_UNFINISHED = '{count} not analyzed yet'
SCOPE_AND = ' and '
SCOPE_NOTE = 'Copy and CSV include the {songs} with a result; {left} {verb} left out.'
SCOPE_SHOWN = Plural('Copy and CSV include only the {count} song shown.', 'Copy and CSV include only the {count} songs shown.')
SCOPE_IS = 'is'
SCOPE_ARE = 'are'

# ----- adding files -----
ADD_FILES_TITLE = 'Add songs'
AUDIO_FILTER = 'Audio and video files ({extensions});;All files (*.*)'
ADD_FOLDER_TITLE = 'Add the songs in this folder (and subfolders)'
JOB_FIND = Plural('Find songs in {count} item', 'Find songs in {count} items')
READING_OF = 'Reading {number} of {total}'

# ----- analyzing -----
ALL_HAVE_RESULT = 'Everything is analyzed. Select songs to analyze them again.'
JOB_PROGRESS = '{done} of {total}: {name}'
JOB_ANALYZE = Plural('Find BPM and key of {count} song', 'Find BPM and key of {count} songs')
ANALYZING = Plural('Analyzing {count} song…', 'Analyzing {count} songs…')
STOPPED = 'Analysis stopped. Click Analyze to finish the remaining songs.'
ANALYZED = Plural('Analyzed {count} song.', 'Analyzed {count} songs.')
ANALYZED_KNOWN = Plural(' {count} was known from before.', ' {count} were known from before.')
ALL_KNOWN = Plural('This song was analyzed before. Select it to analyze it again.',
                   'These {count} songs were analyzed before. Select songs to analyze them again.')
NOT_REMEMBERED = 'The results are shown but could not be remembered for next time: {reason}'
ANALYZED_FAILED = ' {count} could not be read — see Notes.'

# ----- the Details window and the results -----
DETAILS_TITLE = 'BPM & Key details'
DETAILS_SUMMARY = '{name}: {state}'
DETAILS_FAILED = 'could not be analyzed'
DETAILS_DONE = 'analyzed'
DETAILS_IN_TAGS = 'In its tags: {values}'
SELECT_FIRST = 'Select the songs to play first.'
COPIED = Plural('Copied {count} result', 'Copied {count} results')
COPIED_LEFT = ' ({left} without a result left out)'
COPIED_SHOWN = ' (only the songs shown)'
COPIED_END = '. Paste them into a spreadsheet or document.'
JOB_SAVE = 'Save BPM and key list'
SAVED = Plural('Saved {count} result in “{name}” in {folder}.', 'Saved {count} results in “{name}” in {folder}.')
JOB_PLAYLIST = 'Save the songs as a playlist'
PLAYLIST_SAVING = 'Saving the playlist…'
PLAYLIST_SAVED = Plural('Saved {count} song as “{name}” in {folder}, in the order shown.',
                        'Saved {count} songs as “{name}” in {folder}, in the order shown.')
PLAYLIST_NOT_SAVED = 'The playlist was not saved.'
TRY_LATER = ' Other songs are being worked on; try again when that is done.'      # after NOT_SAVED
SAVED_LEFT = ' {left} without a result left out.'
SAVED_SHOWN = ' Only the songs shown are in it.'
CSV_HEADER = ('File', 'BPM', 'Key', 'Camelot', 'Notes', 'Folder')

# ----- Save to tags: the window that shows what will be written -----
TAGS_TITLE = 'Save BPM and key to tags'
TAGS_WRITES = Plural('The BPM and key are written into the tags of {count} song.',
                     'The BPM and key are written into the tags of {count} songs.')
TAGS_NOTHING = 'With these choices there is nothing to write.'
TAGS_KEY_STYLE = 'Write keys as'
TAGS_UNSURE = Plural('Include unsure results ({count} song)', 'Include unsure results ({count} songs)')
TAGS_UNSURE_TIP = 'Off: values marked as unsure are not written.'
TAGS_REPLACE = Plural('Replace a different BPM or key already in the tags ({count} song)',
                      'Replace a different BPM or key already in the tags ({count} songs)')
TAGS_REPLACE_TIP = 'Off: only what is missing is added.'
TAGS_DIFFER_NAME = 'Different in the tags now'
TAGS_DIFFER = {'bpm': 'BPM {old} → {new}', 'key': 'key {old} → {new}'}
TAGS_SAME = Plural('{count} song already has exactly this in its tags.', '{count} songs already have exactly this in their tags.')
TAGS_ROUNDED = 'M4A files hold whole BPM only: 127.5 becomes 128.'
TAGS_PROBLEMS = Plural('{count} song cannot be saved: {first}', '{count} songs cannot be saved. The first: {first}')
TAGS_WHERE = 'Copies go to “{folder}”. Originals change only with “Save to original”.'
TAGS_SAVE = Plural('Save {count} song', 'Save {count} songs')
TAGS_ORIGINAL = 'Save to original'
TAGS_ORIGINAL_TIP = 'Write into the files themselves. Asks first; old versions go to the Recycle Bin (Trash on a Mac).'
TAGS_ORIGINAL_TITLE = 'Change your original files?'
TAGS_ORIGINAL_CONFIRM = Plural(('BPM and key are written into {count} of your own files. The old version goes to the Recycle Bin (Trash '
                                'on a Mac).\n\nChange this file?'),
                               ('BPM and key are written into {count} of your own files. The old versions go to the Recycle Bin (Trash '
                                'on a Mac).\n\nChange these {count} files?'))
TAGS_OWN_TITLE = 'Update files the app made?'           # none of the songs is an original
TAGS_OWN = Plural(
    '{count} of these is a file the app made, such as a copy in “{folder}”. The BPM and key go into that file; any original '
    'it was made from stays as it is.',
    '{count} of these are files the app made, such as copies in “{folder}”. The BPM and key go into those files; any '
    'originals they were made from stay as they are.')
TAGS_OWN_CONFIRM = Plural(
    ' The old version goes to the Recycle Bin (Trash on a Mac).\n\nUpdate this file?',
    ' The old versions go to the Recycle Bin (Trash on a Mac).\n\nUpdate these {count} files?')
TAGS_NO_PLACE = 'the app cannot write tags in {kind} files'
TAGS_CHANGED = 'the file or its tags changed after it was analyzed. Analyze it again, then save'

# ----- Save to tags: while saving and after -----
TAGS_JOB_LOOK = 'Read the tags of the songs to save'
TAGS_LOOKING = 'Reading the tags…'
TAGS_NOT_SAVED = 'Nothing was saved.'
TAGS_JOB_SAVE = Plural('Save BPM and key of {count} song', 'Save BPM and key of {count} songs')
TAGS_PROGRESS = 'Saved {done} of {total}: {name}'
TAGS_SAVING = Plural('Saving the BPM and key of {count} song…', 'Saving the BPM and key of {count} songs…')
TAGS_SAVED = Plural('Saved {done} of {count} song to “{folder}” (or updated the app’s own file).',
                    'Saved {done} of {count} songs to “{folder}” (or updated the app’s own files).')   # count = all asked
TAGS_SAVED_ORIGINAL = Plural('Saved {done} of {count} original file.', 'Saved {done} of {count} original files.')
TAGS_SAVED_SONGS = Plural('Saved {done} of {count} song.', 'Saved {done} of {count} songs.')     # not all are originals
TAGS_OWN_SAVED = Plural(
    ' {count} was saved in the file the app made (such as a copy in “{folder}”), not in an original.',
    ' {count} were saved in the files the app made (such as copies in “{folder}”), not in originals.')
TAGS_IN_BIN = Plural(' {count} old version is in the Recycle Bin (Trash on a Mac).',
                     ' {count} old versions are in the Recycle Bin (Trash on a Mac).')
TAGS_KEPT = Plural(' {count} old version could not go to the Recycle Bin and is kept in “{folder}” in the output folder.',
                   ' {count} old versions could not go to the Recycle Bin and are kept in “{folder}” in the output folder.')
TAGS_FAILED = Plural(' {count} failed (right-click its row → Details…).',
                     ' {count} failed (right-click a row → Details…).')
TAGS_STOPPED = 'Saving stopped. '              # before TAGS_SAVED…, after Cancel
NOTE_SAVED = 'Saved in “{folder}”'
NOTE_UPDATED = 'Saved in its tags'
NOTE_SAVED_ORIGINAL = 'Saved to original'
NOTE_SAVED_OWN = 'Saved in the app’s own file'
NOTE_NOT_SAVED = 'Not saved: {reason}'

# ----- notes about how sure a result is (``logic.Result.notes``) -----
NOTE_NO_BEAT = 'No steady beat found'
NOTE_ALSO_BPM = 'Could also be {bpm} BPM'
NOTE_WEAK_BEAT = 'Weak beat: BPM may be off'
NOTE_BPM_CHANGES = 'Tempo changes ({low}–{high} BPM)'
NOTE_NO_KEY = 'No clear key'
NOTE_KEY_UNSURE_ALSO = 'Key unsure, could also be {key}'
NOTE_KEY_UNSURE = 'Key unsure'
NOTE_PLACES = 'Long file: one minute at each of {places} places was analyzed'
NOTE_PARTIAL = 'Only the first {minutes} minutes were analyzed'
RESULT_DONE = 'Done'

# ----- problems with a file -----
NUMPY_MISSING = ('BPM & Key needs the numpy package, which is not installed. Open a terminal in the app folder and '
                 'run:  python -m pip install -r requirements-lock.txt')
NOT_FOUND = 'Not found: {path}'
NO_AUDIO = 'This file has no audio.'
FFMPEG_CANT_READ = 'FFmpeg could not read this file. {detail}'
TOO_SHORT = 'Too short: BPM & Key needs at least {seconds:.0f} seconds of audio.'
SILENT = 'This file is silent.'

# ----- the guided tour (tour.py); names in braces are the buttons' own words -----
TOUR_NAME = 'How DJ sets work'
TOUR_TIP = 'A short tour with example songs.'
TOUR_EXAMPLE = 'Example songs'
TOUR_TITLE = 'BPM & Key'
TOUR_TEXT = 'Finds each song’s speed and key, and puts songs in a good order for a DJ set. Start with “{add}”.'

# the tour of DJ sets: title and text of each step, in its order
TOUR_ADD_TITLE = 'Add your songs'
TOUR_ADD_TEXT = ('The app finds speed and key by itself as soon as songs are added. These songs are only an example; yours come back '
                 'after the tour.')
TOUR_KEY_TITLE = 'Speed and key'
TOUR_KEY_TEXT = ('BPM is a song’s speed, and the code (such as 8A) is its key. Songs with the same code, the next number (8A, 9A) or '
                 'the other letter (8A, 8B) sound good together.')
TOUR_UNSURE_TITLE = 'When the app is not sure'
TOUR_UNSURE_TEXT = ('Notes says what else the BPM could be. If many songs come out at half or double speed, choose a '
                    '“{range}”.')
TOUR_MIX_TITLE = 'Songs that mix with this one'
TOUR_MIX_TEXT = 'Right-click a song and choose “{mix}”. Only those stay in the list.'
TOUR_MAKE_TITLE = 'Make a DJ set'
TOUR_MAKE_TEXT = 'Select songs, or none for all, and press this button. The app puts them in a good order, under “{sets}”.'
TOUR_ORDER_TITLE = 'Nine ways to order'
TOUR_ORDER_TEXT = ('By speed, by how well songs mix, or by energy, such as “{peak}”. Energy, 1 to 10, is how loud, busy and bright a '
                   'song is.')
TOUR_CHANGES_TITLE = 'How songs go together'
TOUR_CHANGES_TEXT = ('{good}: speed and key fit; {possible}: a bigger step; {hard}: they clash. It is only a guide, so trust '
                     'your ears.')
TOUR_HINT_TITLE = 'Follow this line'
TOUR_HINT_TEXT = ('It always says what to do next. Here, click the right speed, then press “{order}”; it counts only in this '
                  'set.')
TOUR_SWAP_TITLE = 'Fix a hard change'
TOUR_SWAP_TEXT = 'Click a song beside it and press “{swap}”. The app offers songs that fit better there.'
TOUR_MOVE_TITLE = 'Move, pin, undo'
TOUR_MOVE_TEXT = 'Drag a song to move it, and “{pin}” it so “{order}” leaves it there. “{undo}” takes back each step.'
TOUR_ASIDE_TITLE = 'Songs without a place'
TOUR_ASIDE_TEXT = 'No BPM was found for this one, so it waits at the end. Drag it into the set to use it anyway.'
TOUR_LATER_TITLE = 'Add songs later'
TOUR_LATER_TEXT = 'Press this and choose where the songs are. Each one goes where it fits best.'
TOUR_HEAR_TITLE = 'Hear it'
TOUR_HEAR_TEXT = ('“{listen}” plays only the change after the song you clicked. “{play}” plays all of it as one '
                  'mix, with an EQ at hand.')
TOUR_WAY_TITLE = 'Choose a transition'
TOUR_WAY_TEXT = ('Click “{auto}” between two songs to choose how one goes into the next, such as “{filter}” or “{echo}”, and how long it takes. '
                 'Leave it, and the app chooses.')
TOUR_SAVE_TITLE = 'Save the set'
TOUR_SAVE_TEXT = ('“{save}” makes a folder in “{folder}” with numbered copies, a playlist and a track list, ready for a USB stick. '
                  '“{saved}” opens it again.')
TOUR_TAGS_TITLE = 'Only the BPM and key'
TOUR_TAGS_TEXT = ('In the song list, this writes BPM and key into the songs’ tags. It makes copies unless you choose the '
                  'originals.')

# ----- Explorer's right-click menu: in the app's own submenu, and on its own -----
EXPLORER, EXPLORER_ALONE = 'BPM & Key', 'BPM and key with Audio Multitool'

# ----- only for a screen reader -----
MIXFILE_SIZE_NAME = 'Quality of the file'

language.register(__name__)
