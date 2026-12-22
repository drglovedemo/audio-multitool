"""Every owner-facing text of the BPM & Key tool (v.8.4.0): the page (``ui.py``), the messages and notes ``logic.py``
makes, the list copied or saved as CSV, and the sidebar tooltip. English; the Spanish (Mexico) texts are in
``texts_es_mx.py`` (``core.language``). Words in braces are filled in by the code; ``Plural`` texts pick their form
from ``count``. The command line (``cli.py``) stays English.

What the code compares stays language-free: the BPM range is saved as ``logic.AUTOMATIC`` or "70–140" (the combo box
keeps it as item data and shows ``RANGE_NAMES``), and a key is kept as "A minor" (``logic.Result.key``): ``KEY_MODES``
only changes the words *shown* ("A menor").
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
REMOVE_TIP = 'Take the selected songs off the list.'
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
FROM_TAGS = 'BPM and key from its tags'          # beside the state, when the values shown are the tags' own
FROM_TAGS_TIP = 'From the song’s own tags; not analyzed by the app.'
KEY_MODES = {'major': 'major', 'minor': 'minor'}    # the shown words after the note's letter ("A minor")

# ----- the buttons under the list -----
PLAY = 'Play'
PLAY_TIP = 'Play the selected songs in the Player (right-click for Add to queue).'
OPEN_FOLDER = 'Open folder'
OPEN_FOLDER_TIP = 'Open the folder of the last saved list, or the “Reports” folder.'
COPY = 'Copy results'
COPY_COUNT = 'Copy results ({count})'
COPY_TIP = 'Copy the list (in its current order) to paste into Excel, Numbers or a document.'
SAVE = 'Save as CSV'
SAVE_COUNT = 'Save as CSV ({count})'
SAVE_TIP = 'Save the list as a spreadsheet file in the “Reports” folder.'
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
SKIPPED_TITLE = 'Skipped'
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
SAVED_LEFT = ' {left} without a result left out.'
SAVED_SHOWN = ' Only the songs shown are in it.'
CSV_HEADER = ('File', 'BPM', 'Key', 'Camelot', 'Notes', 'Folder')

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
                 'run:  python -m pip install -r requirements.txt')
NOT_FOUND = 'Not found: {path}'
NO_AUDIO = 'This file has no audio.'
FFMPEG_CANT_READ = 'FFmpeg could not read this file. {detail}'
TOO_SHORT = 'Too short: BPM & Key needs at least {seconds:.0f} seconds of audio.'
SILENT = 'This file is silent.'

language.register(__name__)
