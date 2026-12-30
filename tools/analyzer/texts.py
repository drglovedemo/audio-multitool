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
RANGE_TIP = ('Automatic shows each song at the speed it most likely feels like.\n'
             'A range halves or doubles every BPM to fit (85 or 170 becomes 85 in 70–140),\n'
             'like the BPM range setting in DJ software.')

# ----- the list -----
COLUMNS = ('File', 'BPM', 'Key', 'Camelot', 'Notes')
LIST_NAME = 'BPM and key results'
CAMELOT_TIP = ('DJ key code. Songs with the same code, or one step apart (8A–9A) or on the same number (8A–8B), mix '
               'well. Right-click a song to show only the songs that mix with it.')
EMPTY_HINT = 'Add songs to analyze them automatically — or drop them on this window.'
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
MAKE_SET_TIP = ('Put the selected songs, or all with a result, in a good order for mixing: keys that fit, small steps in '
                'tempo, slow to fast.\nThen change it by hand and play it. Your files stay as they are.')
OPEN_SET = 'Open the DJ set'
OPEN_SET_TIP = 'Go on with your set. For another one: New set, on its page.'
SET_SHORT = 'DJ set'
SET_NEEDS = 'First add songs. Once they have a BPM and key, you can make a DJ set of them.'
SET_INVITE = ' Next: “Make a DJ set…” puts them in a good order for mixing.'
SET_PICK = 'Select the songs for the new set (or none, for all of them), then press “Make a DJ set…”.'
SET_MENU_NEW = 'Make a new DJ set of these'
SET_MENU_ADD = 'Add to the DJ set'
SET_ADDED = Plural('Added {count} song to the DJ set, where it fits best.', 'Added {count} songs to the DJ set, each where it fits best.')
SET_HAS_THEM = 'These songs are in the DJ set already.'

SET_BACK = 'Back to the songs'
SET_BACK_TIP = 'The list with every song. The set stays as it is, also after a restart.'
SET_NEW = 'New set'
SET_NEW_TIP = 'Choose songs for another set. Undo brings this one back.'
SET_UNDO = 'Undo'
SET_UNDO_TIP = 'Undo: {what}'
SET_UNDO_NONE = 'Nothing to undo yet.'
SET_UNDO_WHAT = {'new': 'the new set', 'order': 'the new order', 'move': 'moving songs', 'pin': 'pinning', 'out': 'taking songs out',
                 'swap': 'the swap', 'speed': 'the other speed', 'add': 'adding songs'}
SET_ORDER = 'Order again'
SET_ORDER_TIP = 'Look for the best order again. Pinned songs stay where they are.'
SET_PIN = 'Pin'
SET_UNPIN = 'Unpin'
SET_PIN_TIP = '“Order again” leaves pinned songs where they are.'
SET_SWAP = 'Swap…'
SET_SWAP_TIP = 'Show songs that fit better in the place of the selected one.'
SET_OUT = 'Take out'
SET_OUT_TIP = 'Take the selected songs out of the set. No file is deleted.'
SET_PLAY = 'Play the set'
SET_PLAY_TIP = 'Play the set in the Player, in this order. Double-click a song to begin there.'
SET_PLAY_HERE = 'Play the set from here'
SET_UP = 'Move up'
SET_DOWN = 'Move down'
SET_COUNT_AS = 'Count as {bpm} BPM'

SET_COLUMNS = ('#', 'Song', 'BPM', 'Key', 'Energy', 'Change to the next song')
SET_CHANGE_SHORT = 'Change'
SET_LIST_NAME = 'DJ set, songs in the order they play'
SET_EMPTY = 'The set is empty. Go back and choose songs, or press Undo.'
SET_ONE = 'A set needs at least two songs. Go back to the songs and choose more.'
SET_SONGS = Plural('{count} song', '{count} songs')
SET_LENGTH_HOURS = '{hours} h {minutes} min'
SET_LENGTH = '{minutes} min'
SET_COUNTS = {'good': '{count} good', 'possible': '{count} possible', 'hard': '{count} hard', 'unknown': '{count} can’t tell'}
SET_CHANGES = 'Changes: {counts}'
SET_BPM_TIP = 'The app is not sure of this BPM. Click the speed that is right; it counts only in this set.'
SET_KEY_TIP = 'The app is not sure of this key; it could also be {key}. Listen to the changes before and after it.'
SET_KEY_TIP_PLAIN = 'The app is not sure of this key. Listen to the changes before and after it.'
SET_PINNED_TIP = 'Pinned: “Order again” leaves it here.'
SET_GONE = 'file not found'
SET_GONE_TIP = 'The file was moved, renamed or deleted: {path}'

# the one line above the list that says what to do next
HINT_BPM = Plural('{count} song has an unsure BPM. Click the right speed in its row, then press Order again.',
                  '{count} songs have an unsure BPM. Click the right speed in each row, then press Order again.')
HINT_BPM_SHOW = 'Show the next one'
HINT_ORDER = 'A speed was changed. Press Order again to find the song’s new place.'
HINT_CLASH = 'These songs hardly fit together: {hard} of {all} changes are hard. Add songs with closer keys and speeds.'
HINT_HARD = Plural('{count} change is hard. Click a song beside it, then Swap, to see songs that fit better.',
                   '{count} changes are hard. Click a song beside one, then Swap, to see songs that fit better.')
HINT_KEY = Plural('{count} song has an unsure key (marked “?”). Listen to its changes before you play it for others.',
                  '{count} songs have an unsure key (marked “?”). Listen to their changes before you play them for others.')
HINT_READY = 'Every change fits. Drag songs to move them, pin the ones that must stay, and play the set.'

ASIDE_TITLE = 'Not placed ({count})'
ASIDE_ROW = 'Not placed: drag a song into the set to use it'
ASIDE_SHOW_TIP = 'Show them at the end of the list'
ASIDE_WHY = {'both': 'no BPM or key found', 'bpm': 'no BPM found', 'key': 'no key found', 'not_done': 'not analyzed yet',
             'failed': 'could not be read'}

SET_ORDERING = Plural('Putting {count} song in order…', 'Putting {count} songs in order…')
JOB_SET = Plural('Put {count} song in order', 'Put {count} songs in order')
SET_MADE = Plural('{count} song is in the set.', '{count} songs are in order. Drag to move them; pinned songs stay when you order again.')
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
SAVE_SET_TIP = 'Copy the songs into a folder in this order, with a playlist and a track list, for any DJ program or a USB stick.'
SAVESET_TITLE = 'Save DJ set'
SAVESET_SUMMARY = Plural('{count} song, {size}, in a new folder', '{count} songs, {size}, in a new folder')
SAVESET_WHAT = ('Copies numbered in this order (01 - 8A - 128 - Artist - Title), with BPM, key and track number in their tags, a playlist '
                'and a track list to print. Your own files stay as they are.')
SAVESET_NAME = 'Name'
SAVESET_KEYS = 'Key in the tags'
SAVESET_KEYS_TIP = 'Most DJ programs read Am. The file names always have the Camelot code.'
SAVESET_MP3 = Plural('Make an MP3 of {count} song that DJ players may not open', 'Make MP3s of {count} songs that DJ players may not open')
SAVESET_MP3_TIP = 'Players for the stage open MP3, AAC, WAV, AIFF, FLAC and ALAC. The other songs become MP3s with 320 kbps.'
SAVESET_WHERE = 'The folder goes into “{folder}”. For a USB stick, copy the whole folder there.'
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
SAVED_SETS = 'Saved sets'
SAVED_SETS_TIP = 'Open a set you saved before. Undo brings this one back.'
SAVED_NONE = 'No saved sets yet'
SAVED_LINE = Plural('{name}  ({count} song)', '{name}  ({count} songs)')
SAVED_OPENED = 'Opened “{name}”.'
SAVED_GONE = 'The songs of “{name}” cannot be found any more.'
SET_NOT_KEPT = 'The set could not be remembered for the next start: {reason}'

SHAPE_NAME = 'Order'
SHAPES = {'tempo': 'Slow to fast', 'rising': 'Energy rises', 'peak': 'Peak near the end'}
SHAPE_TIP = ('What the whole set does. Slow to fast goes by BPM. The other two go by energy: always up, or up to a peak and calmer at the '
             'end. Keys and tempo still have to fit.')
ENERGY_TIP = 'Energy {energy} of 10: the app’s own estimate from how loud, busy and bright the song is.'
ENERGY_NONE = 'Energy not known yet'
ENERGY_FINDING = Plural('Listening for the energy of {count} song…', 'Listening for the energy of {count} songs…')
ENERGY_FOUND = 'The energy of the songs is there now.'

LISTEN = 'Listen'
LISTEN_MENU = 'Listen to the change after this song'
LISTEN_STOP = 'Stop'
LISTEN_TIP = 'Hear how the selected song goes into the next: its end, both together with the beats matched, then the next one’s beginning.'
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
PLAY_TIP = 'Play the selected songs in the Player (right-click for Add to queue).'
OPEN_FOLDER = 'Open folder'
OPEN_FOLDER_TIP = 'Open the folder of what was last saved here (songs or a list), or the “Reports” folder.'
COPY = 'Copy results'
COPY_COUNT = 'Copy results ({count})'
COPY_TIP = 'Copy the list (in its current order) to paste into Excel, Numbers or a document.'
SAVE = 'Save as CSV'
SAVE_COUNT = 'Save as CSV ({count})'
SAVE_TIP = 'Save the list as a spreadsheet file in the “Reports” folder.'
SAVE_PLAYLIST = 'Save playlist…'
SAVE_PLAYLIST_TIP = ('Save the songs shown, in this order, as a playlist file (.m3u8) in the “Playlists” folder, for the '
                     'Player here and for other programs.')
PLAYLIST_TITLE = 'Save as playlist'
PLAYLIST_LABEL = 'Name of the playlist file:'
PLAYLIST_SAVE = 'Save'
SAVE_TAGS = 'Save to tags'
SAVE_TAGS_COUNT = 'Save to tags ({count})'
SAVE_TAGS_TIP = ('Write the BPM and key into the songs’ tags, where DJ programs and Library & Tags read them: the selected '
                 'songs, or all with a result. Shows first what will be written.')
# The same in a narrow "Top bar" (Settings → Look → Button layout), beside an icon; the full words are then in the tooltip
COPY_SHORT, SAVE_SHORT, SAVE_PLAYLIST_SHORT, SAVE_TAGS_SHORT = 'Copy', 'CSV', 'Playlist…', 'Tags'
COUNT_SUFFIX = ' ({count})'
CANCEL = 'Cancel'
ANALYZE = 'Analyze'
ANALYZE_SELECTED = Plural('Analyze {count} selected song', 'Analyze {count} selected songs')
ANALYZE_COUNT = Plural('Analyze {count} song', 'Analyze {count} songs')
ANALYZE_TIP = ('Analyzes the selected songs, or every song that has no result yet.\n'
               'Songs you add are analyzed automatically. Results are remembered: select songs to analyze them again.')
PLAY_MENU = 'Play'
ADD_TO_QUEUE = 'Add to queue'

# ----- only the songs that mix with one song (the bar above the list) -----
MIX_MENU = 'Show songs that mix with this'
MIX_BAR = Plural('{count} song mixes with “{name}” ({code}, {bpm} BPM)',
                 '{count} songs mix with “{name}” ({code}, {bpm} BPM)')
MIX_NONE = 'No other song in the list mixes with “{name}” ({code}, {bpm} BPM).'
MIX_TIP = ('Shown: songs with the same Camelot code, one step apart or on the same number, whose speed is within 6%\n'
           '(also at half or double speed). Unsure results are included.')
MIX_ALL = 'Show all'
MIX_ALL_TIP = 'Show every song of the list again.'
MIX_NEEDS = 'First click a song that has a BPM and a key, to see the songs that mix with it.'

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
ALL_HAVE_RESULT = 'Every song already has a result. Select songs to analyze them again.'
JOB_PROGRESS = '{done} of {total}: {name}'
JOB_ANALYZE = Plural('Find BPM and key of {count} song', 'Find BPM and key of {count} songs')
ANALYZING = Plural('Analyzing {count} song…', 'Analyzing {count} songs…')
STOPPED = 'Analysis stopped. Click Analyze to finish the remaining songs.'
ANALYZED = Plural('Analyzed {count} song.', 'Analyzed {count} songs.')
ANALYZED_KNOWN = Plural(' {count} was known from before.', ' {count} were known from before.')
ALL_KNOWN = Plural('This song was analyzed before; its result is shown again. Select it and click Analyze to redo it.',
                   'These {count} songs were analyzed before; their results are shown again. Select songs and click '
                   'Analyze to redo them.')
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
TAGS_UNSURE_TIP = 'Off: a BPM or key marked as unsure in the list is not written. The sure one of the two still is.'
TAGS_REPLACE = Plural('Replace a different BPM or key already in the tags ({count} song)',
                      'Replace a different BPM or key already in the tags ({count} songs)')
TAGS_REPLACE_TIP = 'Off: the BPM or key a song already has stays; only what is missing is added.'
TAGS_DIFFER_NAME = 'Different in the tags now'
TAGS_DIFFER = {'bpm': 'BPM {old} → {new}', 'key': 'key {old} → {new}'}
TAGS_SAME = Plural('{count} song already has exactly this in its tags.', '{count} songs already have exactly this in their tags.')
TAGS_ROUNDED = 'M4A files hold whole BPM only, so 127.5 becomes 128 in them.'
TAGS_PROBLEMS = Plural('{count} song cannot be saved: {first}', '{count} songs cannot be saved. The first: {first}')
TAGS_WHERE = ('Tagged copies go to “{folder}”, and files the app made are updated in place. Your originals are not changed, '
              'unless you choose “Save to original”.')
TAGS_SAVE = Plural('Save {count} song', 'Save {count} songs')
TAGS_ORIGINAL = 'Save to original'
TAGS_ORIGINAL_TIP = ('Writes into the files themselves, instead of a copy in “Tagged”. Asks first; the old versions go to the '
                     'Recycle Bin (Trash on a Mac). A song already saved as a copy is updated in that copy; its original '
                     'stays as it is.')
TAGS_ORIGINAL_TITLE = 'Change your original files?'
TAGS_ORIGINAL_CONFIRM = Plural(
    'The BPM and key will be written into {count} of your own files, not into a copy. The old version goes to the Recycle '
    'Bin (Trash on a Mac), so you can get it back from there.\n\nChange this file?',
    'The BPM and key will be written into {count} of your own files, not into copies. The old versions go to the Recycle '
    'Bin (Trash on a Mac), so you can get them back from there.\n\nChange these {count} files?')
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

language.register(__name__)
