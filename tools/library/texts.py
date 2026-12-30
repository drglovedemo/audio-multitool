"""Every owner-facing text of the Library & Tags tool (v.8.4.0): the page (``ui.py``), the Export for Apple Music /
Spotify window (``export_ui.py``), the messages ``logic.py`` raises or shows, and the sidebar tooltip. English; the
Spanish (Mexico) texts are in ``texts_es_mx.py`` (``core.language``). Words in braces are filled in by the code;
``Plural`` texts pick their form from ``count``. The command line (``cli.py``) stays English.

Tables are keyed so the code never compares a shown text: ``FIELD_LABELS`` / ``COLUMN_EXTRA`` by column key, the
Explicit flag's two values by ``EXPLICIT_NAMES``. The track statuses are texts too (``STATUS_FAILED`` starts every
"failed" variant, so ``startswith`` works in both languages). Genre names are tag values written into the files, so
they are not translated (``logic.GENRES``), and neither are the lines of the export report file.
"""
from core import language
from core.language import Plural

TOOL_NAME = 'Library & Tags'            # as the busy note names it (the sidebar's own name is in app/texts.py)

# ----- the sidebar tooltip -----
DESCRIPTION = ('Edit tags and cover art (saved as copies), number and reorder songs, '
               'and export for Apple Music or Spotify.')

# ----- table: column headers and the editor's field names (by key) -----
FIELD_LABELS = {'title': 'Title', 'artist': 'Artist', 'album': 'Album', 'album_artist': 'Album Artist',
                'track': 'Track', 'disc': 'Disc', 'date': 'Year', 'genre': 'Genre', 'comment': 'Comment',
                'bpm': 'BPM', 'key': 'Key', 'explicit': 'Explicit'}
COLUMN_EXTRA = {'file': 'File', 'cover': 'Cover', 'format': 'Format', 'status': 'Status'}
EXPLICIT_NAMES = {'Explicit': 'Explicit', 'Clean': 'Clean'}        # the flag's two values, as shown
NONE_TEXT = '(none)'
MIXED_TEXT = 'Multiple values — unchanged'      # shown (not as a value) where the selected tracks differ
MIXED_SHORT = 'Several values'                 # the same, inside a text box (its tooltip says MIXED_TEXT)
MIXED_SHORTEST = 'Several'                     # inside the small Track, Disc and Year boxes
NOT_APPLICABLE = 'n/a'                          # Explicit of a format that cannot hold it
NOT_APPLICABLE_WMA = 'n/a (WMA)'
TRACKS_NAME = 'Songs'

# ----- track statuses (the Status column) and cover labels -----
STATUS_SAVED = 'Saved'
STATUS_SAVED_TAGGED = 'Saved to Tagged'
STATUS_SAVED_ORIGINAL = 'Saved to original'
STATUS_FAILED = 'Failed'
STATUS_UNSAVED = 'Unsaved'                      # short: the Status column is narrow
COVER_REMOVED = 'Removed'
COVER_NEW = 'New'
COVER_YES = 'Yes'
COVER_YES_COUNT = 'Yes ({count})'

# ----- counts (top right, and a folder's row) -----
TRACKS_COUNT = Plural('{count} song', '{count} songs')
SHOWN_COUNT = Plural('{count} of {total} songs', '{count} of {total} songs')      # while finding
SELECTED_COUNT = Plural('{count} selected', '{count} selected')
UNSAVED_COUNT = Plural('{count} unsaved', '{count} unsaved')
FAILED_COUNT = Plural('{count} failed', '{count} failed')

# ----- toolbar -----
ADD_FILES = 'Add files…'
ADD_FOLDER = 'Add folder…'
ADD_FOLDER_TIP = 'Adds every audio file in the folder and its subfolders.'
REMOVE = 'Remove'
REMOVE_TIP = 'Take the selected songs off the list (Delete key). Nothing is deleted.'
CLEAR = 'Clear'
CLEAR_TIP = 'Empty the list. Nothing is deleted.'
SORT_BY_ALBUM = 'Sort by album'
SORT_BY_ALBUM_TIP = ('Album artist, album, disc, then track number (or the number at the start '
                     'of the filename).')
REORDER = 'Reorder'
REORDER_TIP = ('Drag rows (or press {key}+Up/Down) to change the order. Track numbers follow: the album of the songs '
               'you move is numbered 1, 2, 3… in the order shown. Other albums and folders stay as they are.')
COLUMNS_BUTTON = 'Columns…'
COLUMNS_TIP = 'Show or hide columns (also: right-click the column titles). Every field stays in the editor below.'
EMPTY_HINT = 'Add files or a folder — or drop them anywhere on this window.'

# ----- finding (find.py) -----
FIND = 'Find in the list'
FIND_PLACEHOLDER = 'Find'
FIND_TIP = 'Title, artist, album or file name. Every word must be there; accents and capitals do not matter.'
FIND_CLOSE = 'Close Find and show every song'
FIND_TO_LIST = 'Find: go to the songs found'
FIND_KIND = 'Which songs to show'
FIND_KINDS = {'all': 'All songs', 'unsaved': 'Unsaved', 'failed': 'Failed', 'no_cover': 'No cover',
              'no_artist': 'No artist', 'no_album': 'No album', 'same_title': 'Same title'}
FIND_KIND_TIPS = {'failed': 'Songs whose last save did not work.',
                  'same_title': 'Several songs with the same title: maybe the same one twice.'}
FIND_NOTHING = 'No song matches. Esc shows every song again.'
WITH_COUNT = '{words} ({count})'                # a button's words while some songs are hidden: "Export for (4)"
HIDDEN_UNSAVED = Plural('{count} of them is not shown now.', '{count} of them are not shown now.')

# ----- the editor -----
EDITING = Plural('Editing {count} song', 'Editing {count} songs')
SELECT_SONGS = 'Select songs to edit'
NOT_SAVED_YET = '· {count} not saved yet'
CHANGES_KEPT = '· changes are kept until you save'
NAMES = 'Names'                                 # the menu with Tidy names… and Rename files…
NAMES_TIP = 'Tidy the names of the selected songs (or all), or name their files.'
TIDY_NAMES = 'Tidy names…'
TIDY_NAMES_TIP = ('Takes “(Official Video)” and the like out of titles, fills empty tags from the file’s name, finds and '
                  'replaces words, fills in Album artist and numbers albums. You see every change first.')
RENAME_FILES = 'Rename files…'
RENAME_FILES_TIP = 'Gives the files this app made names from their tags. You see every new name first.'
NUMBER_TRACKS = 'Number tracks'
NUMBER_TRACKS_TIP = 'The selected rows, top to bottom, become track 1, 2, 3…'
REVERT = 'Revert selected edits'
REVERT_TIP = ('Forget every unsaved edit on the selected songs: all fields, the cover and '
              'Clear all metadata. Files already saved are not changed.')
CLEAR_META = 'Clear all metadata…'
GENRE_PRESETS_NAME = 'Genre presets'
GENRE_PRESETS_TIP = 'Presets…: pick a common genre.'
EXPLICIT_TIP = 'Explicit / Clean flag. Apple Music shows it for M4A files.'
EXPLICIT_GREYED = 'Explicit is greyed out for {formats}: Apple Music only reads this mark from M4A files.'
EXPLICIT_ONLY_M4A = 'Explicit only changes the selected M4A files: Apple Music does not read this mark from {formats}.'
EDITED_TIP = 'Edited, not saved yet'
EDITED_NAME = ', edited, not saved'             # screen readers, after the field's name
MULTIPLE_NAME = ', multiple values'
NEXT_SONG_TIP = '{next} / {previous}: the same box of the next / previous song.'
KEY_NEXT_SONG = 'Next song, same box (while editing)'       # these four: the list of shortcuts (F1)
KEY_PREVIOUS_SONG = 'Previous song, same box (while editing)'
KEY_MOVE_UP = 'Move the selected songs up (Reorder)'
KEY_MOVE_DOWN = 'Move the selected songs down (Reorder)'
LAST_SONG = 'This is the last song in the list.'
FIRST_SONG = 'This is the first song in the list.'
UNDO = 'Undo'
UNDO_TIP = 'Undo the last edit that is not saved yet (typing in one box counts as one edit).'
REDO = 'Redo'
REDO_TIP = 'Do the edit again that was undone.'
UNDONE = Plural('Undone: {what} on {count} song.', 'Undone: {what} on {count} songs.')      # {what}: "Genre"
REDONE = Plural('Done again: {what} on {count} song.', 'Done again: {what} on {count} songs.')
NOTHING_TO_UNDO = 'Nothing to undo: every edit is saved or already undone.'
NOTHING_TO_REDO = 'Nothing to redo.'
WHAT_NUMBERS = 'Track numbers'                  # {what} of UNDONE and REDONE, besides the fields' names
WHAT_ORDER = 'Order'
WHAT_CROP = 'Crop to square'
WHAT_TIDY = 'Tidy names'
CLEAR_FIELD = 'Remove this field'
CLEAR_FIELD_TIP = 'Remove this field from all the selected songs.'
CLEAR_FIELD_MENU = Plural('Remove {field} from {count} song', 'Remove {field} from {count} songs')
KEEP_INDIVIDUAL = 'Keep individual values'
KEEP_INDIVIDUAL_TIP = 'Keep individual values: put back each song’s own value for this field.'

# ----- the cover beside the editor -----
COVER = 'Cover'
NO_TRACK_SELECTED = 'No song selected'
SET_COVER = 'Set…'
SET_COVER_TIP = 'Choose a picture for the selected songs (JPEG and PNG go in as they are, others become JPEG).'
REMOVE_COVER = 'Remove'
REMOVE_COVER_TIP = 'Remove the cover from the selected songs.'
COVER_MORE = 'Paste or crop the cover'
PASTE_COVER = 'Paste picture'
PASTE_COVER_TIP = 'A picture you copied becomes the cover of the selected songs. In the list: {keys}.'
KEY_PASTE_COVER = 'Paste a copied picture as the cover'
CROP_COVER = 'Crop to square'
CROP_COVER_TIP = 'Cuts the left and right (or top and bottom) off a cover that is not square.'
READING_COVER = 'Reading the cover…'
COVER_REMOVED_CAPTION = 'Cover will be removed'
COVER_NEW_CAPTION = 'New cover (unsaved)'
COVER_EMBEDDED_CAPTION = 'Embedded cover'
NO_COVER = 'No cover'
COVERS_REMOVED = Plural('Cover taken off {count} song. Save (or export) to apply it.',
                        'Covers taken off {count} songs. Save (or export) to apply it.')
NO_COVER_TO_REMOVE = 'There is no cover to remove.'
PREVIEW_UNAVAILABLE = 'Preview unavailable'     # the caption
PREVIEW_UNAVAILABLE_BOX = 'Preview\nunavailable'   # inside the picture's frame, on two lines
FIRST_TRACK = 'First selected song: {caption}'

# ----- the bottom row -----
PLAY = 'Play'
PLAY_TIP = ('Play the selected songs in the Player (right-click for Add to queue). '
            'Plays the file as it is saved on disk, without unsaved edits.')
SEND_TO_CONVERT = 'Send to Convert'
SEND_TO_CONVERT_TIP = 'Open the selected songs (or all) in Convert.'
EXPORT_FOR = 'Export for'
EXPORT_FOR_TIP = 'Export the selected songs (or all) for Apple Music or Spotify.'
EXPORT_APPLE_TIP = ('Saves your changes, then asks for a folder name, cover and Explicit.\n'
                    'AAC 256 kbps .m4a (AAC files are copied without re-encoding) into a new folder in “Apple Export”. '
                    'Uses the selected songs (or all).')
EXPORT_SPOTIFY_TIP = ('Saves your changes, then asks for a folder name, cover and Explicit.\n'
                      'MP3 320 kbps (MP3 files are copied without re-encoding), ID3v2.3 tags and one square JPEG '
                      'cover, into a new folder in “Spotify Export”.\nUses the selected songs (or all).')
CANCEL = 'Cancel'
SAVE_SELECTED = 'Save selected'
SAVE_ALL = 'Save all changes'
SAVE_SELECTED_SHORT = 'Selected'
SAVE_ALL_ORIGINALS = 'Save all changes to originals'      # the main button when Settings says so (v.8.22.0) ...
SAVE_ALL_ORIGINALS_SHORT = 'All to originals'
SAVE_ALL_ORIGINALS_TIP = ('Writes every edit into the files themselves, instead of copies in “Tagged”. The old versions go to the '
                          'Recycle Bin (Trash on a Mac). Settings → Files changes what this button does.')
SAVE_SELECTED_TAGGED = 'Save selected to Tagged'          # ... and its neighbour then
SAVE_SELECTED_TAGGED_SHORT = 'To Tagged'
SAVE_ALL_SHORT = 'Save all'                    # in a narrow window (narrow.py)
SAVE_TIP = 'Saved files go to “Tagged”; your originals are never changed.'
KEEP_FOLDERS = 'Keep folders in Tagged'
KEEP_FOLDERS_TIP = ('Copies saved in Tagged keep the folder you added and the folders inside it, so albums stay apart. '
                    'Off: they all go directly into Tagged. Songs saved before stay where they are.')
SAVE_ORIGINAL = 'Save to original'
SAVE_ORIGINAL_SHORT = 'To original'
SAVE_ORIGINAL_TIP = ('Writes the selected songs’ edits into the files themselves, instead of a copy in “Tagged”. '
                     'The old versions go to the Recycle Bin (Trash on a Mac). A song already saved as a copy is '
                     'updated in that copy; its original stays as it is.')

# ----- the list's right-click menu -----
MENU_PLAY = 'Play'
MENU_QUEUE = 'Add to queue'
MENU_REVEAL = 'Show in {manager}'
MENU_REMOVE = 'Remove from list'
MADE_FROM = 'Made from: {path}'                 # Details of a saved copy
SELECT_FOR_DETAILS = 'Choose a song first.'

# ----- adding files -----
ADD_AUDIO_FILES = 'Add audio files'
ADD_FOLDER_TITLE = 'Add every audio file in this folder (and subfolders)'
AUDIO_FILES = 'Audio files'
ALL_FILES = 'All files'
JOB_READ = Plural('Read {count} item', 'Read {count} items')       # the job's title (Activity)
READING_OF = 'Reading {number} of {total}'
READ_DONE = Plural('Read {count} song', 'Read {count} songs')
READ_DONE_SKIPPED = Plural('Read {count} song, skipped {skipped}', 'Read {count} songs, skipped {skipped}')
READING_TAGS = 'Reading tags…'
SKIP_NOT_FOUND = '{name} (not found)'
SKIP_UNSUPPORTED = '{name} (unsupported type)'
SKIP_REASON = '{name} ({reason})'

# ----- removing, clearing, ordering -----
REMOVE_TITLE = 'Remove from list'
REMOVE_CONFIRM = Plural('{count} song you are removing has unsaved changes. Remove anyway? Files on disk are not deleted.',
                        '{count} songs you are removing have unsaved changes. Remove anyway? Files on disk are not deleted.')
CLEAR_TITLE = 'Clear list'
CLEAR_CONFIRM = ('Some songs have unsaved tag or cover changes. Save them before clearing the list? '
                 'Files on disk are not deleted.')
CLEAR_ANYWAY = 'Clear without saving'
CLEARED = 'Cleared the list. No files were deleted.'
REORDER_ON = ('Reorder mode: drag the selected rows, or press {key}+Up/Down. '
              'Songs move inside their folder. Track numbers follow.')
REORDER_OFF = 'Reorder mode off.'
MOVED = Plural('Moved {count} song.', 'Moved {count} songs.')
NUMBERS_CHANGED = Plural('{count} track number changed. Save to write it.',
                         '{count} track numbers changed. Save to write them.')
NUMBERS_SAME = 'No track numbers changed.'
CANNOT_MOVE = ('Songs can only be moved inside their own folder (or among the songs '
               'that were added one by one).')

# ----- editing -----
BAD_NUMBER = '{field} must look like 3 or 3/12. It cannot be saved like this.'
NUMBER_TOO_LARGE = '{field} can be {most} at most in this kind of file.'
BAD_GENRE = 'Write the genre in words: players read “{value}” as the code of another genre, so it cannot be saved.'
BAD_YEAR = '{field} must look like 2024 or 2024-05-31. It cannot be saved like this.'
FIELD_REMOVED = Plural('{field} will be removed from {count} song when you save.',
                       '{field} will be removed from {count} songs when you save.')
NUMBERED = Plural('Numbered {count} song. Save to write it.', 'Numbered {count} songs. Save to write them.')
CLEAR_META_TITLE = 'Clear all metadata'
_CLEAR_META_REST = ('\n\nTitles, artists, Explicit flags, artwork and every other tag are removed. The audio is '
                    'kept.\n\nNothing is written until you save. “Save selected” and “Save all changes” write a copy; “Save to '
                    'original” and “Save all changes to originals” change the original, and its old version goes to the Recycle Bin (Trash on a Mac).')
CLEAR_META_CONFIRM = Plural('Clear ALL metadata from {count} selected song?' + _CLEAR_META_REST,
                            'Clear ALL metadata from {count} selected songs?' + _CLEAR_META_REST)
CLEAR_META_QUEUED = Plural('All metadata will be removed from {count} song when you save.',
                           'All metadata will be removed from {count} songs when you save.')
CHOOSE_COVER_ART = 'Choose cover art'
COVER_ART_TITLE = 'Cover art'
SELECT_FOR_COVER = 'Select the songs that get the picture first.'
NO_PICTURE_COPIED = 'There is no picture to paste. Copy one first.'
NO_PICTURE_DROPPED = 'That picture could not be used. Save it as a file and drop the file.'
PICTURE_UNREADABLE = 'The picture could not be read: {reason}'
JOB_CROP = Plural('Crop the cover of {count} song', 'Crop the covers of {count} songs')
CROPPED = Plural('Cropped the cover of {count} song. Save (or export) to use it.',
                 'Cropped the covers of {count} songs. Save (or export) to use them.')
NOTHING_TO_CROP = 'Nothing to crop: no selected song has a cover that is not square.'
JOB_COVER = 'Prepare a cover'
PREPARING_COVER = 'Preparing the cover…'
COVER_NOT_CHANGED = 'The cover was not changed.'
LARGE_COVER_TITLE = 'Large picture'
LARGE_COVER = Plural('This picture is {size} ({width} × {height} pixels), and it is stored inside the song.\n\nMake it '
                     'smaller first (at most {side} × {side}, still sharp on any screen)?',
                     'This picture is {size} ({width} × {height} pixels), and it is stored inside each of the {count} '
                     'songs.\n\nMake it smaller first (at most {side} × {side}, still sharp on any screen)?')
MAKE_SMALLER = 'Make it smaller'
USE_AS_IT_IS = 'Use it as it is'
COVER_QUEUED = Plural('New cover for {count} song. Save (or export) to use it.',
                      'New cover for {count} songs. Save (or export) to use it.')

# ----- saving -----
NOTHING_TO_SAVE = 'Nothing to save.'
JOB_SAVE = Plural('Save {count} file', 'Save {count} files')
SAVE_PROGRESS = 'Saved {done} of {total}: {name}'
SAVE_DONE = 'Saved {count}'
SAVE_DONE_FAILED = 'Saved {count}, {failed} failed'
SAVING = Plural('Saving {count} file…', 'Saving {count} files…')
SAVE_STOPPED = Plural('Saving was cancelled or failed after {count} file; files not yet saved keep their edits.',
                      'Saving was cancelled or failed after {count} files; files not yet saved keep their edits.')
SAVE_RESULT = Plural('Saved {done} of {count} file to “{folder}” (or updated the app’s own file). {failed} failed.',
                     'Saved {done} of {count} files to “{folder}” (or updated the app’s own files). {failed} '
                     'failed.')   # count = all files asked
EXPORT_SAVE_FAILED_TITLE = 'Some changes were not saved'
EXPORT_SAVE_FAILED = 'Not saved, so it will not be exported:\n\n{errors}\n\nExport the rest?'
SAVE_ERRORS_TITLE = 'Save errors'
SAVE_ERRORS = 'Not saved:\n\n{errors}'
SAVE_ORIGINAL_TITLE = 'Change your original files?'
SAVE_ORIGINAL_CONFIRM = Plural(
    'The edits will be written into your own file, not into a copy. The old version goes to the Recycle Bin '
    '(Trash on a Mac), so you can get it back from there.\n\nChange this file?',
    'The edits will be written into {count} of your own files, not into copies. The old versions go to the Recycle Bin '
    '(Trash on a Mac), so you can get them back from there.\n\nChange these {count} files?')
SAVE_ORIGINAL_OWN_TITLE = 'Update files the app made?'          # none of the selected songs is an original
SAVE_ORIGINAL_OWN = Plural(
    '{count} selected song is a file the app made, such as a copy in “{folder}”. The edits go into that file; any original '
    'it was made from stays as it is.',
    '{count} selected songs are files the app made, such as copies in “{folder}”. The edits go into those files; any '
    'originals they were made from stay as they are.')
SAVE_ORIGINAL_OWN_CONFIRM = Plural(
    ' The old version goes to the Recycle Bin (Trash on a Mac).\n\nUpdate this file?',
    ' The old versions go to the Recycle Bin (Trash on a Mac).\n\nUpdate these {count} files?')
SAVE_ORIGINAL_SONGS = Plural('Saved {done} of {count} song. {failed} failed.',
                             'Saved {done} of {count} songs. {failed} failed.')      # not all are originals
SAVE_ORIGINAL_OWN_SAVED = Plural(
    ' {count} was saved in the file the app made (such as a copy in “{folder}”), not in an original.',
    ' {count} were saved in the files the app made (such as copies in “{folder}”), not in originals.')
SAVE_ORIGINAL_NEVER = 'Don’t ask again (Settings → Files turns this back on)'
SAVE_ORIGINAL_NOTHING = 'Select the songs with edits to save into their original files.'
SAVE_ORIGINAL_RESULT = Plural('Saved {done} of {count} original file. {failed} failed.',
                              'Saved {done} of {count} original files. {failed} failed.')   # count = all asked
SAVE_ORIGINAL_IN_BIN = Plural(' {count} old version is in the Recycle Bin (Trash on a Mac).',
                              ' {count} old versions are in the Recycle Bin (Trash on a Mac).')
SAVE_ORIGINAL_STOPPED = Plural('Saving was cancelled or failed after {count} file: that original was changed (its old '
                               'version is in the Recycle Bin); the other files keep their edits.',
                               'Saving was cancelled or failed after {count} files: those originals were changed '
                               '(their old versions are in the Recycle Bin); the other files keep their edits.')
SAVE_ORIGINAL_KEPT = Plural(' {count} old version could not go to the Recycle Bin and is kept in “{folder}” in the '
                            'output folder.',
                            ' {count} old versions could not go to the Recycle Bin and are kept in “{folder}” in the '
                            'output folder.')

# ----- exporting (the page's side of it) -----
ADD_FILES_FIRST = 'Add some files first.'
EXPORT_CANCELLED_EDITS = Plural('{target} export cancelled. Nothing was saved; your {count} unsaved edit is '
                                'still here.', '{target} export cancelled. Nothing was saved; your {count} unsaved '
                                'edits are still here.')
EXPORT_CANCELLED = '{target} export cancelled. Nothing was saved.'
EXPORT_STOPPED = '{target} export stopped: none of the ticked files could be saved.'
EXPORT_JOB = '{target} export: {name} ({count})'
EXPORT_PROGRESS = '{number} of {total}: {name}'
EXPORT_DONE = 'Exported {count}'
EXPORT_DONE_FAILED = 'Exported {count}, {failed} failed'
EXPORTING = Plural('Exporting {count} file for {target} into “{name}”…', 'Exporting {count} files for {target} into “{name}”…')
EXPORT_CANCELLED_EARLY = '{target} export cancelled before any file was finished.'
EXPORT_FAILED = '{target} export failed: {reason}'
EXPORT_CANCELLED_RESULT = ('{target} export cancelled: {done} exported into “{where}”, {failed} failed, '
                           '{left} not exported. Report: {report}')
EXPORT_RESULT = '{target}: exported {done} into “{where}”, failed {failed}. Report: {report}'
BOX_TITLE = '{target} export'
BOX_TITLE_CANCELLED = '{target} export cancelled'
BOX_CANCELLED = Plural('Cancelled. {count} file was finished and kept in “{where}”; {left} not exported.',
                       'Cancelled. {count} files were finished and kept in “{where}”; {left} not exported.')
BOX_DONE = Plural('Exported {count} file to “{where}”.', 'Exported {count} files to “{where}”.')
BOX_FAILED = '{count} failed:'
BOX_SPOTIFY_EXPLICIT = 'The Explicit tag was written, but Spotify won’t show an E badge for local files.'
OPEN_EXPORT_FOLDER = 'Open export folder'
OPEN_REPORT = 'Open report'

# ----- Play, Send to, closing -----
SELECT_TO_PLAY = 'Select the songs to play first.'
PLAY_UNSAVED = Plural('It plays the saved file; {count} unsaved edit not included.',
                      'It plays the saved file; {count} unsaved edits not included.')
UNSAVED_EDITS_TITLE = 'Unsaved edits'
UNSAVED_TO_SEND = Plural('{count} of the songs to send has unsaved edits. {tool} reads the files on disk, so save the '
                         'edits first if they should go along.',
                         '{count} of the songs to send have unsaved edits. {tool} reads the files on disk, so save the '
                         'edits first if they should go along.')
SAVE_AND_SEND = 'Save edits and send'
SEND_SAVED = 'Send saved files'
EDITS_NOT_SENT = Plural('{count} unsaved edit not included.', '{count} unsaved edits not included.')
UNSAVED_CHANGES_TITLE = 'Unsaved changes'
CLOSE_CONFIRM = Plural('{count} song in Library & Tags has unsaved changes. Save them before closing?\n\nSaving puts a '
                       'tagged copy in the Tagged folder; your own file stays as it is.',
                       '{count} songs in Library & Tags have unsaved changes. Save them before closing?\n\nSaving puts '
                       'tagged copies in the Tagged folder; your own files stay as they are.')
_CLOSE_ORIGINALS = (' unsaved changes. Save them before closing?\n\nSaving writes them into your own files, not into copies. The '
                    'old versions go to the Recycle Bin (Trash on a Mac).')
CLOSE_CONFIRM_ORIGINALS = Plural('{count} song in Library & Tags has' + _CLOSE_ORIGINALS,
                                 '{count} songs in Library & Tags have' + _CLOSE_ORIGINALS)
CLOSE_ANYWAY = 'Close without saving'
LEFT_BEHIND = Plural('{count} song had unsaved edits when the app closed unexpectedly.',
                     '{count} songs had unsaved edits when the app closed unexpectedly.')
LEFT_BEHIND_COVERS = 'New cover pictures were not kept.'
BRING_BACK = 'Bring them back'
BRING_BACK_TIP = 'Add these songs to the list again with their edits, still unsaved.'
FORGET_EDITS = 'Forget them'
FORGET_EDITS_TIP = 'Drop these edits. The songs themselves stay as they are.'
FORGET_EDITS_TITLE = 'Forget the unsaved edits'
FORGET_EDITS_CONFIRM = Plural('Forget the edits of {count} song? They cannot be brought back afterwards. The file on disk '
                              'stays as it is.',
                              'Forget the edits of {count} songs? They cannot be brought back afterwards. The files on '
                              'disk stay as they are.')
JOB_BRING_BACK = 'Bring back unsaved edits'
WHAT_BROUGHT_BACK = 'Edits brought back'
BROUGHT_BACK = Plural('Brought back the edits of {count} song. They are not saved yet.',
                      'Brought back the edits of {count} songs. They are not saved yet.')
OLDER_EDITS = Plural('{count} song was edited before two crashes: the newer edits are back, the older ones stay here until you '
                     'forget them.',
                     '{count} songs were edited before two crashes: the newer edits are back, the older ones stay here until '
                     'you forget them.')
NOT_BROUGHT_BACK = Plural('{count} song was left out: its tags changed since. Its edits stay here until you forget them.',
                          '{count} songs were left out: their tags changed since. Their edits stay here until you forget them.')
SAVED_ALREADY = Plural('{count} song had already been saved with its edits.',
                       '{count} songs had already been saved with their edits.')
NOT_REACHED = Plural('{count} song cannot be read now. Is its drive connected? Its edits stay here: try again later.',
                     '{count} songs cannot be read now. Is their drive connected? Their edits stay here: try again later.')
EDITS_NOT_READ = 'Library: the recovery file is in use, so it is read again in a moment: {reason}'
EDITS_NOT_KEPT = 'Library: the unsaved edits could not be written to the recovery file: {reason}'

# ----- the Tidy names… window (tidy_ui.py) -----
TIDY_WINDOW_TITLE = 'Tidy names'
TIDY_SWITCHES = {'extras': 'Remove extras', 'split': 'Split “Artist - Title”', 'fill': 'Fill empty tags from the file name',
                 'capitals': 'Fix capitals', 'album_artist': 'Artist into empty Album artist',
                 'number': 'Number each album', 'totals': 'With totals (3/12)'}
TIDY_SWITCH_TIPS = {
    'extras': '“(Official Video)”, “[HD]”, “(Lyrics)”, “VEVO” and double spaces go. Live, remix, remaster and feat. stay.',
    'split': 'When the title says “Artist - Title”, each part goes into its own field.',
    'fill': 'Songs without a title, artist or track number get what their file name says. Tags that say something stay.',
    'capitals': 'NAMES IN CAPITALS and names in small letters become Names Like This.',
    'album_artist': ('Songs without an Album artist get their Artist there too. Not for a compilation: each of its songs '
                     'would seem to be from another album.'),
    'number': ('The songs of every album and disc become track 1, 2, 3… in the order of the list. Songs without an album '
               'keep their number.'),
    'totals': 'Also write how many songs of the album or disc are in this window: 3/12.'}
TIDY_NUMBER_FINDING = 'Not while Find hides songs: they would be left out of the count.'
FIND_WORDS = 'Find'
REPLACE_WORDS = 'Replace with'
REPLACE_WHERE = 'Where to find and replace'
TITLE_AND_ARTIST = 'Title and artist'
TIDY_LIST_NAME = 'Songs that would change'
TIDY_COLUMNS = ('Title now', 'New title', 'Artist now', 'New artist', 'Also')
NO_TITLE = 'no title: {name}'                   # the file's name, in place of the title
TIDY_NOTHING = 'Nothing to tidy with these choices.'
TIDY_COUNT = Plural('{count} of {total} songs would change.', '{count} of {total} songs would change.')
TIDY_GUESSES = Plural('{count} is a guess and starts without a tick.', '{count} are guesses and start without a tick.')
TIDY_GUESS = 'A guess: the Artist tag says “{artist}”. Tick the song if the title is right.'
TIDY_NOTE = 'Only the tags in the list change. Nothing is written to a file until you save.'
TIDY_APPLY = Plural('Change {count} song', 'Change {count} songs')
TIDY_NONE_TICKED = 'No song ticked'
TIDIED = Plural('Tidied {count} song. Save to write it.', 'Tidied {count} songs. Save to write them.')

# ----- the Rename files… window (rename_ui.py) and names from tags in exports -----
RENAME_WINDOW_TITLE = 'Rename files'
NAME_PATTERN = 'File name'
NAME_PATTERNS = {'artist_title': 'Artist - Title', 'track_title': '01 - Title', 'track_artist_title': '01 - Artist - Title'}
RENAME_LOOKING = 'Looking at the files…'
RENAME_NO_LOOK = 'The files could not be looked at: {reason}'
RENAME_LIST_NAME = 'Files and their new names'
RENAME_COLUMNS = ('File now', 'New name')
RENAME_COUNT = Plural('{count} of {total} files gets a new name.', '{count} of {total} files get a new name.')
RENAME_NOTE = ('Only files this app made are renamed; your own files never change. Playlists and the Player’s list still '
               'look for the old names.')
RENAME_APPLY = Plural('Rename {count} file', 'Rename {count} files')
RENAME_NONE = 'Nothing to rename'
STAYS_ORIGINAL = 'Stays: not made by this app. Save a copy first.'
STAYS_BACKUP = 'Stays: a safety copy of one of your originals.'
STAYS_GONE = 'Stays: the file is not there any more.'
STAYS_UNSAVED = 'Stays: save its edits first.'
STAYS_MISSING = 'Stays: no {fields}.'
STAYS_NAMED = 'Already has this name.'
STAYS_CHANGED = 'stays as it is: another program changed it since this app made it.'
STAYS_IN_USE = 'stays as it is: another program is using it.'
RENAME_FAILED = '{name} could not be renamed: {reason}'
JOB_RENAME = Plural('Rename {count} file', 'Rename {count} files')
RENAMING = Plural('Renaming {count} file…', 'Renaming {count} files…')
RENAME_PROGRESS = 'Renamed {done} of {total}: {name}'
RENAMED = Plural('Renamed {count} file.', 'Renamed {count} files.')
RENAME_LEFT = Plural('Stopped: {count} file keeps its name.', 'Stopped: {count} files keep their names.')
RENAME_BOTH = Plural('{count} is still there under its old name too: another program has it open.',
                     '{count} are still there under their old names too: another program has them open.')
RENAME_NOT = Plural('{count} file could not be renamed.', '{count} files could not be renamed.')
SQUARE_COVERS = 'Crop covers to a square'
SQUARE_COVERS_TIP = 'Wide pictures, as videos have them, are cut to the square in their middle. Only in the exported files.'
NAME_FROM_TAGS = 'Name files from tags'
NAME_FROM_TAGS_TIP = 'A song without the tags it needs keeps its own file’s name.'

# ----- the Export for Apple Music / Spotify window -----
EXPORT_WINDOW_TITLE = 'Export for {target}'
NAME_HEADING = 'Album or folder name'
NAME_PLACEHOLDER = 'Name of the new folder for this export'
TRACKS_HEADING = 'Songs'
TRACKS_SELECTED = Plural('{count} of {total} selected', '{count} of {total} selected')
SELECT_ALL = 'Select all'
SELECT_ALL_NAME = 'Select all songs to export'
SELECT_NONE = 'Select none'
SELECT_NONE_NAME = 'Select no songs to export'
TRACKS_TO_EXPORT_NAME = 'Songs to export'
TRACKS_TO_EXPORT_TIP = 'Ticked songs are exported, in this order (change the order in the list behind).'
COVER_OPTIONAL = 'Cover (optional)'
MARK_EXPLICIT = 'Mark as Explicit'
CHECKING_FILES = 'Checking the files…'
PREVIEW_NAME = 'What the export will do'
FORMAT_LINE = 'Format: {format}'
EXPORT_BUTTON = 'Export for {target}'
SAVE_AND_EXPORT = 'Save edits and export'
SAVED_IN = 'Saved in a new folder: {path}'
SAVED_IN_EXISTS = '  (“{name}” already exists)'
EVERY_EXPORT = 'Every export gets its own new folder in {path}'
NO_ALBUM_TAG = Plural('{count} song has no Album tag: it gets this name as its album.',
                      '{count} songs have no Album tag: they get this name as their album.')
_TICKED_REST = ('(into “{folder}”, or the app’s own copy) when you export; unticked songs are not saved. Cancel '
                'saves nothing.')
TICKED_UNSAVED = Plural('{count} ticked song has unsaved edits. It is saved ' + _TICKED_REST,
                        '{count} ticked songs have unsaved edits. They are saved ' + _TICKED_REST)
_TICKED_ORIGINALS = ('into your own file, not a copy, when you export; unticked songs are not saved. Cancel saves nothing.')
TICKED_UNSAVED_ORIGINALS = Plural('{count} ticked song has unsaved edits. It is saved ' + _TICKED_ORIGINALS,
                                  '{count} ticked songs have unsaved edits. Each is saved ' + _TICKED_ORIGINALS)
FORMATS = {
    'apple': 'AAC 256 kbps .m4a (AAC files are copied without re-encoding)',
    'spotify': 'MP3 320 kbps, ID3v2.3 tags, one square cover (MP3 files are copied without re-encoding)',
}
FORMATS_SHORT = {'apple': 'AAC 256 kbps (.m4a)', 'spotify': 'MP3 320 kbps'}
TYPE_A_NAME = 'Type a folder name to export.'
TICK_A_SONG = 'Tick at least one song to export.'
EXPLICIT_NOTES = {'apple': 'Explicit: unticked, each song keeps its own. Apple Music shows the E badge.',
                  'spotify': 'Explicit: unticked, each song keeps its own. Spotify shows no E badge for local files.'}
COVER_NOTES = {
    'apple': 'Embedded in every exported song. Without one, each song keeps its own cover.',
    'spotify': 'Embedded in every exported song, cropped to a centred square of at most 1000 px. '
               'Without one, each song keeps its own cover.',
}
EXPLICIT_TIPS = {
    'apple': 'Unticked: each song keeps its own Explicit setting. Apple Music shows the E badge.',
    'spotify': 'Unticked: each song keeps its own Explicit setting. The tag is written for other players, but '
               'Spotify never shows an E badge for local files.',
}

# ----- the export preview (before anything is written) -----
PREVIEW_ALL_COPIED = Plural('All {count} are already {kind}: they are copied as they are and keep their current '
                            'quality ({bitrate} kbps is not applied).',
                            'All {count} are already {kind}: they are copied as they are and keep their current '
                            'quality ({bitrate} kbps is not applied).')
PREVIEW_SOME_COPIED = Plural('{copied} of {total} are already {kind}: they are copied as they are and keep their '
                             'current quality. The other {count} becomes {kind} {bitrate} kbps.',
                             '{copied} of {total} are already {kind}: they are copied as they are and keep their '
                             'current quality. The other {count} become {kind} {bitrate} kbps.')   # count = the others
PREVIEW_NOT_CARRIED = 'Not carried over (no place for them in the export): {listed}.'
PREVIEW_SONGS = Plural('{name} ({count} song)', '{name} ({count} songs)')

# ----- messages logic.py raises (shown in the status line, the results box or Details) -----
COVER_UNREADABLE = 'The cover image could not be read.'
NO_AUDIO_STREAM = '{name}: no audio stream found.'
WRONG_CODEC = '{name}: output is {found}, not {expected}.'
LENGTH_CHANGED = ('{name}: decoded length changed ({before:.3f} s → '
                  '{after:.3f} s), so the export was discarded.')
WRONG_COVER_COUNT = '{name}: expected {expected} cover, found {found}.'
NOT_ID3V23 = '{name}: tags were not written as ID3v2.3.'
NAME_THE_FOLDER = 'Give the export folder a name.'

language.register(__name__)
