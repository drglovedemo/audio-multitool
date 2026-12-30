"""Every text of the app's self-update (V7.45): Settings → General → Updates, the bottom-bar note, the restart question, the
reasons an update stopped, and the log lines. English; the Spanish (Mexico) texts are in ``texts_es_mx.py``
(``core.language``, v.8.4.0). Words in braces are filled in by the code.
"""
from core import language

# ----- Settings → General → Updates -----
GROUP_TITLE = 'Updates'
THIS_VERSION = 'This copy: {version}'
SOURCE_COPY = ('This copy runs from the project folder and is updated with git (git pull in that folder), not '
               'from here.')
NO_DOWNLOADS_HERE = 'There is no ready-made Audio Multitool for this computer, so it cannot update itself here.'
BUTTON_CHECK = 'Check for updates'
CHECK_TIP = 'Ask GitHub whether a newer Audio Multitool has been published.'

# ----- the two settings under it (v.8.34.0) -----
EVERY = 'Look for updates'
EVERY_NOTE = 'How often the app looks by itself. “Check for updates” always works.'
EVERY_CHOICES = {'start': 'Every time the app starts', 'day': 'Every day', 'week': 'Every 7 days', 'month': 'Every month',
                 'never': 'Never'}
THEN = 'When there is an update'
THEN_NOTE = ('“Get it ready” downloads and tests it in the background, then asks you to restart. The app never restarts by '
             'itself.')
THEN_CHOICES = {'ready': 'Get it ready', 'tell': 'Just tell me'}

BUTTON_UPDATE = 'Update'
UPDATE_TIP = ('Download the new version, check it and test that it starts. Your settings, programs, music and output '
              'folder are not touched.')
UPDATE_NAME = 'Update to version {version}'           # screen-reader name of the Update button
BUTTON_CANCEL = 'Cancel'
CANCEL_NAME = 'Cancel the update'
BUTTON_RESTART = 'Restart now'
RESTART_TIP = 'Close Audio Multitool and open the new version.'
BUTTON_RELEASES = 'Open the releases page'
RELEASES_TIP = 'Show every published version on GitHub, to download one by hand.'
NOTES_NAME = 'What is new in version {version}'       # screen-reader name of the notes box

STATUS_CHECKING = 'Checking…'
STATUS_NEWEST = 'This is the newest version (checked {when}).'
STATUS_AVAILABLE = 'Version {version} is available.'
STATUS_CHECK_FAILED = 'Could not check for updates: {reason}'
STATUS_CANCELLED = 'Update cancelled. Nothing was changed.'
STATUS_FAILED = 'The update stopped and nothing was changed: {reason}'
STATUS_READY = 'Version {version} is downloaded and tested. Press Restart now to finish the update.'
STATUS_UPDATED = 'Updated from version {old} to {new}.'
STATUS_NOT_FINISHED = 'The update to version {new} did not finish: {reason}'
WHEN = '{day} {month}, {time}'                       # e.g. "11 December, 14:02"
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December')

# ----- the update job (Activity and the Updates group) -----
JOB_TITLE = 'Update to version {version}'
STEP_CONNECTING = 'Connecting…'
STEP_DOWNLOADING = 'Downloading… {done} of {total} MB'
STEP_DOWNLOADING_SIZE_UNKNOWN = 'Downloading… {done} MB'
STEP_CHECKING = 'Checking the download…'
STEP_UNPACKING = 'Unpacking…'
STEP_TESTING = 'Testing the new version…'
STEP_READY = 'Ready: press Restart now to finish'

# ----- the restart question -----
RESTART_TITLE = 'Update ready'
RESTART_QUESTION = ('Version {version} is downloaded and tested. Restart to finish the update?\n\nAudio Multitool '
                    'closes and opens again in a few seconds. If anything goes wrong, version {old} is put back.')
BUTTON_LATER = 'Later'
STRIP_READY = 'Version {version} is ready. Restart when it suits you.'     # when it was made ready in the background
LATER_TIP = 'Restart now stays in Settings → General → Updates.'

# ----- the bottom bar -----
NOTE_AVAILABLE = 'New version {version}'              # short: the bottom bar shares its line; the tooltip says where
NOTE_READY = 'Version {version} is ready'
NOTE_UPDATED = 'Updated to {version}'
NOTE_NOT_FINISHED = 'Update to {version} not finished'
NOTE_TIP = 'Open Settings → General.'

# ----- why an update cannot start or stopped (nothing is changed in any of these cases) -----
NOT_WRITABLE = ('Audio Multitool cannot replace itself in {folder} ({reason}). Download the new version from the '
                'releases page instead.')
TRANSLOCATED = ('macOS runs this copy from a temporary read-only place because it was opened where it was downloaded. '
                'Move Audio Multitool to Applications, open it from there, then update.')
NOT_A_LIST = 'GitHub\'s answer was not a list of releases'
NOT_GITHUB = 'The download address is not on the app\'s GitHub page ({url}), so nothing was downloaded.'
NO_CHECKSUM = 'GitHub lists no checksum for {file}, so it was not downloaded.'
BAD_CHECKSUM = ('The download does not match the checksum GitHub lists for {file} (it may have been damaged on the '
                'way). Try again.')
BAD_ARCHIVE = 'The download is not the expected zip ({problem}).'
ARCHIVE_DAMAGED = 'it is damaged'
ARCHIVE_UNSAFE = 'it holds a file outside its folder: {name}'
ARCHIVE_TOO_BIG = 'it unpacks to far more than expected'
ARCHIVE_NO_APP = '{name} is not in it'
UNPACK_FAILED = 'The download could not be unpacked: {reason}'
NOT_SIGNED = 'The new version\'s signature is not valid ({reason}), so it was not used.'
CHECK_FAILED = 'The new version did not pass its start-up test: {problem}'
CHECK_NO_REPORT = 'it closed without reporting (exit code {code}). {output}'
CHECK_TOO_SLOW = 'it did not open within {seconds} seconds'
CHECK_WRONG_VERSION = 'it says it is version {found}, not {expected}'
CHECK_PARTS_MISSING = 'parts of it could not be loaded ({names})'
HELPER_FAILED = 'The finishing step could not be started ({reason}). Nothing was changed.'
HELPER_ENDED = 'it ended at once, code {code}'

# ----- what the finishing step reports (it runs after Audio Multitool closes; read at the next start) -----
RESULTS = {
    'ok': 'Finished.',
    'unconfirmed': ('The new version is in place but did not confirm that it started. The old version was kept in '
                    '{kept}; it is deleted at a later start.'),
    'not-closed': 'Audio Multitool did not close within a minute, so nothing was changed.',
    'in-use': ('Another program was still using the app\'s folder (a virus scanner or an open window), so nothing '
               'was changed. Close it and try again.'),
    'move-new': 'The new version could not be moved into place, so version {old} was put back.',
    'did-not-start': 'The new version did not start, so version {old} was put back.',
    'rollback-failed': ('The new version did not start and the old one could not be put back automatically. Version '
                        '{old} is in {kept}: move it back to {folder} by hand.'),
    'error': ('The finishing step ran into an unexpected problem, so version {old} was kept. Details are in '
              'Activity → Log.'),
}
RESULT_UNKNOWN = 'The finishing step ended in an unexpected way ({code}).'

# ----- Activity → Log -----
LOG_CHECKED = 'Updates: newest published version {newest}; this is {current}.'
LOG_NOTHING_NEWER = 'Updates: no newer version for this computer (this is {current}).'
LOG_CHECK_FAILED = 'Updates: could not check ({reason}).'
LOG_LATER = 'Updates: version {version} could not be made ready in the background ({reason}). The next check tries again.'
LOG_ONLY_TOLD = 'Updates: version {version} is available but cannot be installed from here: {reason}'
LOG_SOURCE = 'Downloading {file} from {url}'
LOG_RETRY = 'Updates: could not reach GitHub ({reason}); trying again in {seconds} s.'
LOG_GAVE_UP = 'Updates: could not reach GitHub ({reason}); gave up after {tries} tries.'
LOG_TEST_SOURCE = 'Updates: using the test releases in {folder} (AUDIO_MULTITOOL_UPDATE_SOURCE), not GitHub.'
LOG_CHECKSUM_OK = '{file}: checksum matches ({sha256})'
LOG_SIGNATURE_OK = 'The new version\'s signature is valid.'
LOG_TEST_OK = 'Version {version} started and loaded {modules} parts in a test start ({seconds:.1f} s).'
LOG_READY = 'Version {version} is ready in {folder}.'
LOG_READY_EARLIER = 'Updates: version {version} was already downloaded and tested earlier; it is ready in {folder}.'
LOG_READY_CHANGED = ('Updates: version {version} was made ready earlier in {folder}, but its files are no longer the tested '
                     'ones, so it is not used.')
LOG_NOT_REMEMBERED = 'Updates: could not note that this version is ready ({reason}); a later start downloads it again.'
LOG_HELPER = 'Started the finishing step ({script}); it replaces {folder} once Audio Multitool has closed.'
LOG_RESULT = 'Update from {old} to {new}: {message}'
LOG_HELPER_LINE = '  {line}'
LOG_SWEPT = 'Updates: deleted {folder}, left behind by an earlier update.'

language.register(__name__)
