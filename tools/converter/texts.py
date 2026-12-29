"""Every owner-facing text of the Convert tool (v.8.4.0): the page (``ui.py``), the messages ``logic.py`` shows, the
row statuses and the sidebar tooltip. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``
(``core.language``). Words in braces are filled in by the code; ``Plural`` texts pick their form from ``count``. The
command line (``cli.py``) stays English.

Some words are only what is *shown*: the preset, rate-control and "Preserve" choices are saved and compared under
their English names (``logic.ADVANCED``, ``logic.DEFAULT``…), the combo boxes keep that name as item data and show
``PRESET_NAMES`` / ``MODE_NAMES`` / ``PRESERVE``. The row statuses are texts the code compares: every variant of one
status starts with the same word (``STATUS_CONVERTING`` starts "Converting 40%", ``STATUS_DONE`` starts every
"done" variant), so ``startswith`` works in both languages.
"""
from core import language
from core.language import Plural

# ----- the sidebar tooltip and names -----
DESCRIPTION = ('Convert audio (or the audio of a video) to MP3, AAC, FLAC, WAV, ALAC, Ogg, Opus, AIFF, WavPack or any '
               'format FFmpeg offers.')
TOOL_NAME = 'Convert'                   # as the busy note names it (the sidebar's own name is in app/texts.py)

# ----- the top row -----
ADD_FILES = 'Add files…'
ADD_FOLDER = 'Add folder…'
REMOVE = 'Remove'
REMOVE_TIP = 'Take the selected files off the list (Delete key). Nothing is deleted.'
CLEAR = 'Clear'
CLEAR_TIP = 'Empty the list. Nothing is deleted.'
CAPABILITIES = 'Capabilities'
CAPABILITIES_TIP = 'Every audio format your FFmpeg can write and read.'

# ----- the list -----
COLUMNS = ('Source file', 'Audio', 'Status / output')
LIST_NAME = 'Files to convert'
EMPTY_HINT = 'Add audio or video files to convert — or drop them on this window.'
ADD_FILES_TITLE = 'Add audio or video files'
MEDIA_FILTER = 'Media files ({extensions});;All files (*.*)'
ADD_FOLDER_TITLE = 'Add the audio files in this folder (and subfolders)'
STREAM_PROMPT = 'This file has several audio streams. Convert:'
STREAM_NAME = 'Audio stream to convert'
STREAM_MORE = '  (+{count} more)'
STREAM_NUMBER = 'Stream {number}'
STREAM_UNKNOWN = 'unknown format'
STREAM_CHANNELS = {1: 'mono', 2: 'stereo'}
STREAM_CHANNELS_MORE = '{count} channels'
STREAM_BITS = '{bits}-bit'
STREAM_FLOAT = '{bits}-bit float'

# ----- the format strip -----
FORMAT_NAME = 'Output format'
FIELD_PRESET = 'Convert to'
FIELD_MODE = 'Rate control'
FIELD_BITRATE = 'Bitrate (kbps)'
FIELD_BITS = 'PCM bit depth'
FIELD_RATE = 'Sample rate (Hz)'
FIELD_CHANNELS = 'Channels'
KEEP_FOLDERS = 'Keep album folders'
KEEP_FOLDERS_TIP = ('Songs added with a folder go into a folder of the same name inside “Converted”, with its subfolders '
                    '(CD1, CD2). Songs added one by one go straight into “Converted”. Does not change “Convert next to '
                    'originals”.')
ADVANCED_HEADING = 'Advanced options'
FIELD_ENCODER = 'Audio encoder'
FIELD_CONTAINER = 'Container'
FIELD_EXTENSION = 'Extension'
PRESET_TIP = ('Pick a common format, or Advanced to use any encoder and container FFmpeg offers.\n'
              'Every converted file is checked before it is saved.\n'
              'Sample rate and channels are kept when the format supports them; changes are reported.')
PRESERVE = 'Preserve'                   # shown for logic.PRESERVE in the sample rate and channels boxes
PRESET_NAMES = {'Car or phone': 'Car or phone (MP3 320)',
                'Advanced': 'Advanced'}     # a preset's shown name; format names (FLAC, MP3…) are the same in both
MODE_NAMES = {'Encoder default': 'Encoder default', 'Bitrate (kbps)': 'Bitrate (kbps)', 'Quality': 'Quality'}
AMOUNT_QUALITY = 'Quality'
AMOUNT_QUALITY_RANGE = 'Quality ({low} to {high}, {better} is better)'
BETTER_LOWER = 'lower'
BETTER_HIGHER = 'higher'
NOTE_CAR = 'MP3 at {kbps} kbps, which car radios, phones and USB players can read. About {size} MB per minute.'
NOTE_QUALITY_RANGE = 'Quality range for {encoder}: {low} to {high} ({better}).'
NOTE_LOWER_BETTER = 'lower is better'
NOTE_HIGHER_BETTER = 'higher is better'
NOTE_SIZE = 'About {size} MB per minute. A song that is already compressed does not get better with a higher bitrate.'
NOTE_ENCODER_DEFAULT = 'The encoder’s own default, about {kbps} kbps in stereo. Choose a bitrate for better quality.'
NOTE_KEEP_DEPTH = 'Preserve keeps each song’s own bit depth. Compressed songs (MP3, AAC…) become 16 bit.'
NOTE_16_BIT = 'Songs with 24 or 32 bits are reduced to 16 bits, the CD standard.'
NOTE_BITRATE = 'Bitrate in kbps, for example 128, 192, 256 or 320.'

# ----- problems with a setting (``logic.build_settings``) -----
UNKNOWN_PRESET = 'Unknown preset “{name}”.'
UNKNOWN_MODE = 'Unknown rate control “{name}”.'
CHOOSE_ENCODER = 'Choose an encoder and a container.'
TYPE_EXTENSION = 'Type the file extension, for example mp3.'
LABEL_RATE = 'Sample rate'
LABEL_CHANNELS = 'Channels'
LABEL_BITRATE = 'Bitrate'
LABEL_QUALITY = 'Quality'
MUST_BE_NUMBER = '{label} must be a number (or Preserve), not “{text}”.'
TYPE_BITRATE = 'Type a bitrate in kbps, for example 192.'
TYPE_QUALITY = 'Type a quality value.'
RATE_ABOVE_ZERO = 'The sample rate must be above 0.'
CHANNELS_RANGE = 'Channels must be between 1 and 64.'
BITRATE_RANGE = 'The bitrate for {format} must be between {low} and {high} kbps.'
CHECK_SETTING = 'Check the setting marked under “Convert to”.'
CHECK_SETTINGS_TITLE = 'Check the settings'

# ----- the buttons under the list -----
STATUS_CHECKING = 'Checking FFmpeg…'
RECHECK = 'Check FFmpeg again'
RECHECK_TIP = 'Look for FFmpeg again, for example after setting its path in Settings.'
OPEN_FOLDER = 'Open folder'
OPEN_FOLDER_TIP = 'Open the folder of the converted files in this list, or the “Converted” folder.'
PLAY = 'Play'
PLAY_TIP = ('Play the converted files in the Player: the selected ones, or all of them (right-click for Add to '
            'queue).')
SEND_TIP = ('Open the converted files in Library & Tags: those of the selected rows, or all of them. Only files '
            'shown in the list are sent.')
SEND_SELECTED = 'Send selected to Library'
SEND_ALL = 'Send all to Library'
COUNT_SUFFIX = ' ({count})'     # after Send…: how many files
CANCEL = 'Cancel'
CONVERT = 'Convert'
CONVERT_COUNT = Plural('Convert {count} file', 'Convert {count} files')
CONVERT_SELECTED = Plural('Convert {count} selected file', 'Convert {count} selected files')
CONVERT_TIP = ('Converts the selected files into the “Converted” folder. With nothing selected, every file not yet '
               'converted with these settings.')
PLAY_MENU = 'Play'
ADD_TO_QUEUE = 'Add to queue'

# ----- FFmpeg -----
JOB_CHECK = 'Check FFmpeg encoders'
FFMPEG_NOT_CHECKED = 'FFmpeg could not be checked. Set its path in Settings, then click Check FFmpeg again.'
CAPABILITIES_TITLE = 'What your FFmpeg can do'
CAPABILITIES_NOTE = 'Every format this computer’s FFmpeg can write and read. Only needed for the Advanced choice.'
CAPABILITIES_AGAIN_TIP = 'Use after changing the program paths in Settings.'
CAPS_ENCODERS = 'Audio encoders (what it can write)'
CAPS_CONTAINERS = 'File containers (not every one accepts every codec)'
CAPS_DECODERS = 'Audio decoders (what it can read)'

# ----- adding files -----
JOB_INSPECT = Plural('Inspect {count} item', 'Inspect {count} items')
INSPECTED = 'Inspected {done} of {total}'
ADDED_FILES = Plural('Added {count} file', 'Added {count} files')
IN_LIST = ' {count} in the list.'
NO_AUDIO = '{name} has no audio stream.'
SKIP_NOT_FOUND = '{name} (not found)'

# ----- the row statuses (see the note at the top) -----
STATUS_READY = 'Ready'
STATUS_WAITING = 'Waiting'
STATUS_CONVERTING = 'Converting'
STATUS_CONVERTING_PERCENT = 'Converting {percent}%'
STATUS_CONVERTING_UNKNOWN = 'Converting…'
STATUS_DONE = 'Done'
STATUS_DONE_AS = 'Done → {name}'
STATUS_DONE_NOTES = 'Done → {name}  ({notes})'
STATUS_WARNING = 'Done, with a warning'
STATUS_WARNING_AS = 'Done, with a warning → {name}: {warnings}'
STATUS_WARNING_NOTES = 'Done, with a warning → {name}: {warnings}  ({notes})'
STATUS_FAILED = 'Failed'
STATUS_FAILED_WITH = 'Failed: {error}'
STATUS_CANCELLED = 'Cancelled'
STATUS_NOT_CONVERTED = 'Not converted (cancelled)'

# ----- the Details window -----
DETAILS_TITLE = 'Convert details'
DETAILS_SAVED_AS = 'Saved as: {path}'
DETAILS_NOTES = 'Notes:'

# ----- converting -----
NOTHING_TO_PLAY = 'Nothing converted yet to play. Convert the files first.'
CONVERT_BESIDE = 'Convert next to originals'
CONVERT_BESIDE_SHORT = 'Next to originals'
CONVERT_BESIDE_TIP = ('Puts each converted file in the same folder as its original, instead of “Converted”. A file in '
                      'the same format replaces its original (the old version goes to the Recycle Bin). Asks first.')
CONVERT_BESIDE_TITLE = 'Convert next to your originals?'
CONVERT_BESIDE_CONFIRM = Plural('{count} file will be converted into its own folder (a name already taken there gets '
                                '“ (1)”).',
                                '{count} files will be converted into their own folders (a name already taken there '
                                'gets “ (1)”).')
CONVERT_BESIDE_REPLACES = Plural(
    '\n\n{count} of them already has this file type, so it is replaced by the re-encoded version (re-encoding can '
    'lose quality). Its old version goes to the Recycle Bin (Trash on a Mac), so you can get it back from there. If the new '
    'file would hold less than the original (only the sound of a video, for example), the original stays and the new file '
    'goes beside it.',
    '\n\n{count} of them already have this file type, so each is replaced by its re-encoded version (re-encoding '
    'can lose quality). The old versions go to the Recycle Bin (Trash on a Mac), so you can get them back from '
    'there. If a new file would hold less than its original (only the sound of a video, for example), that original stays '
    'and the new file goes beside it.')
CONVERT_BESIDE_ASK = '\n\nConvert now?'
CONVERTED_BESIDE = Plural('Converted {count} file next to its original.', 'Converted {count} files next to their originals.')
CONVERTED_REPLACED = Plural(' {count} replaced its original (old version in the Recycle Bin, or the output folder’s '
                            '“{folder}” if the Recycle Bin could not be used).',
                            ' {count} replaced their originals (old versions in the Recycle Bin, or the output '
                            'folder’s “{folder}” if the Recycle Bin could not be used).')
ALL_CONVERTED = 'Every file in the list is already converted with these settings. Select files to convert them again.'
JOB_PROGRESS = '{number} of {total}: {name}'
JOB_DONE = 'Converted {done} of {total}'
JOB_CONVERT = Plural('Convert {count} file to {extension}', 'Convert {count} files to {extension}')
CONVERTING_FILES = Plural('Converting {count} file…', 'Converting {count} files…')
CONVERTED_INTO = Plural('Converted {count} file into “{folder}”.', 'Converted {count} files into “{folder}”.')
CONVERTED_FAILED = ' {count} failed (right-click a row → Details…).'
STOPPED_CANCELLED = 'Cancelled'
STOPPED_WITH = 'Stopped: {reason}'
STOPPED_FAILED = 'the job failed'
STOPPED_SUMMARY = '{reason}: {saved} saved, {failed} failed, {not_done} not converted.'

language.register(__name__)
