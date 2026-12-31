"""Texts about the app's own place on the computer: the line in the window, the row in Settings, what is said while it moves and afterwards.
``{place}`` is Programs or Applications, ``{bin}`` the Recycle Bin or the Trash, ``{folder}`` where a copy is."""
from core import language

PLACE = 'Programs'
PLACE_MAC = 'Applications'
BIN = 'Recycle Bin'
BIN_MAC = 'Trash'

# ----- the row in Settings, the line in the window -----
ROW = 'Move the app to {place}'
ROW_NOTE = 'It runs from “{folder}” now. The old folder then goes to the {bin}.'
ROW_NOTE_THERE = 'Version {version} is in {place} already. It opens in place of this one.'
ROW_NOTE_NOWHERE = 'macOS runs it from a temporary place now.'
ROW_WORDS = 'folder install location downloads desktop programs applications place copy'
BUTTON_MOVE = 'Move'
BUTTON_OPEN = 'Open that one'
BUTTON_NOT_NOW = 'Not now'
BUTTON_CLOSE = 'Close'
BUTTON_SHOW = 'Show folder'
BUTTON_REMOVE = 'Move it to the {bin}'
BUTTON_KEEP = 'Keep it'
LINE_OFFER = 'Audio Multitool runs from “{folder}”. It can move itself to {place}.'
LINE_OFFER_NOWHERE = 'Audio Multitool is not in {place} yet. It can move itself there.'
LINE_THERE = 'Audio Multitool {version} is in {place} already.'

# ----- while it works -----
JOB = 'Move the app to {place}'
JOB_ARRIVED = 'Finish moving the app'
JOB_REMOVE = 'Move the old copy to the {bin}'
STEP_LOOKING = 'Looking at the copy that is there…'
STEP_COPYING = 'Copying and comparing…'
STEP_TESTING = 'Trying the new copy out…'
STEP_READY = 'The app restarts now…'

# ----- afterwards -----
MOVED = 'The app is in {place} now. The old folder is in the {bin}.'
MOVED_AND_NO_OLD = 'The app is in {place} now.'
KEPT_OTHERS = 'The app is in {place} now. The old folder in “{folder}” stayed: it holds other files.'
KEPT = 'The app is in {place} now. The old folder in “{folder}” could not be moved to the {bin}. You can delete it.'
MOVED_UNKNOWN = 'The app is in {place} now. You can delete the copy you downloaded.'
NOT_NEEDED = 'The copy in “{folder}” is not needed any more.'
REMOVED = 'The old copy is in the {bin}.'
REMOVE_OTHERS = 'The copy in “{folder}” stayed: its folder holds other files.'
REMOVE_FAILED = 'The copy in “{folder}” could not be moved to the {bin}. You can delete it.'

# ----- why it did not move (nothing was changed in any of these cases) -----
STAYS = 'The app was not moved. {reason}'
AT_WORK = 'Something is still being done. Try again when it is done.'
UPDATE_UNDER_WAY = 'An update is just being finished. Try again in a minute.'
PLACE_TAKEN = 'There is another folder of this name: {folder}'
NEWER_IS_DAMAGED = 'Version {version} is there already, but it is damaged. Download the app again.'
CANNOT_REPLACE = 'The older copy could not be replaced: {folder}'
NO_ROOM = 'It needs {needed} of free space, and there is {free}.'
DRIVE_FULL = 'The drive is full.'
CANNOT_WRITE = 'The app may not write there: {folder}'
DAMAGED = 'A file of the app is missing or damaged. Download the app again.'
DID_NOT_START = 'The new copy did not start.'
IN_USE = 'Something is using this folder: {folder}'
NOT_FINISHED = 'It was interrupted.'

language.register(__name__)
