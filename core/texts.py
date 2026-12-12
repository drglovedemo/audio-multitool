"""Owner-facing texts of the shared ``core`` parts (v.8.4.0): file problems (``core.errors``), programs that cannot be
found or started (``core.proc``) and the few words of the shared widgets (``core.widgets``). English; the Spanish
(Mexico) texts are in ``texts_es_mx.py`` (``core.language``). Words in braces are filled in by the code.
"""
from . import language

# ----- core.errors: expected file problems (FileProblem); {name} is the file it happened to -----
CANCELLED = 'Cancelled'
DISK_FULL = 'The drive is full, so “{name}” could not be written. Free up some space and try again.'
ACCESS = ('The app was not allowed to open “{name}”. Check that the file or folder is not protected, or choose another '
          'output folder in Settings.')
IN_USE = '“{name}” is open in another program. Close it there and try again.'
TOO_LONG = ('The name or folder path of “{name}” is too long. Use a shorter file name or an output folder closer to the '
            'top of the drive.')
READ_ONLY = 'The drive is read-only, so “{name}” could not be written. Choose another output folder in Settings.'
A_FILE = 'a file'                                   # {name} when the system did not say which file
A_TEMPORARY_FILE = 'a temporary file in {folder}'   # {name} for a file in the app's own temporary folder

# ----- core.proc: finding and starting ffmpeg, ffprobe, yt-dlp -----
PATH_GONE = '{name}: the path set in Settings does not exist: {path}'
NOT_FOUND = '{name} was not found. Install it in Settings → Programs, or set its full path there.'
CANNOT_START = 'Cannot start {program}: {reason}'
TOO_SLOW = '{program} took longer than {seconds} s and was stopped.'
FAILED = '{program} failed (exit code {code}): {output}'

# ----- core.widgets -----
SHORTCUT = 'Shortcut: {keys}'                       # added to a button's tooltip
OPEN = 'Open'                                       # screen readers: a fold-out's state
CLOSED = 'Closed'
OPENS_MENU = 'Opens a menu'                         # screen readers: a button with a menu
NOT_FOUND_TITLE = 'Not found'                       # a file or folder that was moved or deleted
MISSING_FOLDER = 'The folder “{name}”'
MISSING_FILE = '“{name}”'
MISSING = '{what} was moved or deleted, so it cannot be shown in {manager}.'
FOLDER_STILL_THERE = 'The folder it was in is still there: {folder}'
FOLDER_GONE_TOO = 'The folder it was in is gone too: {folder}'
OPEN_CONTAINING_FOLDER = 'Open containing folder'
EXPLORER = 'Explorer'                               # the file manager's name: Windows (and Linux)
FINDER = 'Finder'                                   # on a Mac

language.register(__name__)
