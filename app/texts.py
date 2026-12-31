"""Owner-facing texts of the window shell (v.8.4.0): the sidebar's page names, the title bar's buttons, restarting for a
new language, and the Settings page (with Settings → Advanced → Run tests, ``app/selftest.py``). English; the Spanish
(Mexico) texts are in ``texts_es_mx.py`` (``core.language``). Words in braces are filled in by the code. The setup
window and the updates have their own: ``app/setup/texts.py``, ``app/update/texts.py``.
"""
from core import language
from core.language import Plural

# ----- the sidebar (and each page's heading): tool id → name; a tool not listed keeps its own title -----
TOOL_NAMES = {'downloader': 'Download', 'library': 'Library & Tags', 'converter': 'Convert', 'analyzer': 'BPM & Key',
              'player': 'Player'}
SETTINGS = 'Settings'

# ----- the title bar's window buttons (Windows): tooltip and spoken name -----
MINIMIZE = 'Minimize'
MAXIMIZE = 'Maximize'
RESTORE = 'Restore'
CLOSE = 'Close'

# ----- restarting for a new language (Settings → General → Language, the setup window's language step) -----
BUTTON_RESTART = 'Restart now'
RESTART_TIP = 'Close Audio Multitool and open it again.'
RESTART_TOUR_TITLE = 'Restart first?'
RESTART_TOUR = 'The app restarts first, to show the tour in {language}. Lists you have open are not kept.\n\nRestart now?'
TOUR_FAILED = 'The tour could not start. Activity → Log says why.'
RESTART_FAILED = 'Audio Multitool could not open again by itself ({reason}). Open it again yourself.'

# ----- the app could not start (app/startfail.py): a system message box, before any window -----
START_FAILED_TITLE = 'Audio Multitool could not start'
START_FAILED = 'Audio Multitool could not start.\n\nReason: {reason}'
START_FIX_SOURCE = ('Something it needs is not installed. Open a terminal in the app’s folder ({folder}), run this line and '
                    'start the app again:\n\n{command}')
START_FIX_PACKAGED = ('A part of the app is missing or damaged (a virus scanner may have removed it). Download the app '
                      'again and replace its folder:\n\n{page}')
START_FIX_OTHER = ('Start it once more. If it fails again, one of your settings may be the cause: rename this file and the '
                   'app starts with the standard settings:\n\n{settings}')
START_LOG = 'The details, to show to whoever helps you with the app, are in:\n\n{log}'

# ===== the Settings page =====
GROUP_GENERAL = 'General'
GROUP_LOOK = 'Look'
GROUP_PLAYER = 'Player'
GROUP_FILES = 'Files'
GROUP_DOWNLOADS = 'Downloads'
GROUP_WINDOWS = 'Windows'
GROUP_MAC = 'Mac'
GROUP_COMPUTER = 'This computer'
GROUP_OPENING = 'Opening songs'
GROUP_STARTING = 'Starting and closing'
GROUP_ADVANCED = 'Advanced'
# The overview (v.8.29.0): how things stand in each section, in a few words after each other: "Hi-fi silver · always dark · …"
ALL_SETTINGS = 'All settings'
APPEARANCE_NOW = {'system': 'follows your computer', 'light': 'always light', 'dark': 'always dark'}
ANIMATIONS_NOW = {True: 'animations on', False: 'animations off'}
COVER_PLACE_NOW = {'left': 'Cover on the left', 'centre': 'Cover in the middle', 'right': 'Cover on the right'}
REOPEN_LIST_NOW = {True: 'reopens your last list', False: 'starts with an empty list'}
SAVE_ORIGINALS_NOW = {True: 'tag edits go into your original files', False: 'tag edits are saved as copies'}
RIGHT_CLICK_NOW = 'in the right-click menu'
START_MENU_NOW = 'in the Start menu'
START_NOW = 'starts with Windows'
TRAY_NOW = 'keeps running when you close it'
COMPUTER_NOW = 'opening songs, starting and closing'
# Its search. FIND_WORDS: other words people may type for a setting; they are never shown
FIND_SETTING = 'Find a setting'
FIND_SETTING_TIP = 'Type any word of a setting, for example cover or folder ({keys})'
FIND_SETTING_CLEAR = 'Clear the search'
FIND_SETTING_NONE = 'No setting has “{text}”. Try another word, or fewer.'
FIND_WORDS = {
    'language': 'spanish english translation español idioma', 'updates': 'version new release upgrade automatic background download check',
    'right_click': 'explorer context menu shell folder queue play convert tags bpm add send', 'tours': 'tour guide help tutorial introduction walkthrough learn dj set', 'skin': 'theme colors colours design style', 'appearance': 'dark mode night theme colors colours black white',
    'output': 'save location directory path destination where', 'sign_in': 'cookies login account password youtube premium yt-dlp age',
    'tray': 'background minimize quit exit hide', 'open_with': 'default app player double-click associate explorer finder',
    'programs': 'install update download path', 'visualizer': 'visualizer equalizer spectrum waves animation bars',
    'visualizer_colour': 'colour gradient cover artwork', 'visualizer_speed': 'speed calm lively smooth',
    'visualizer_low': 'low short height tall even',
    'cover_place': 'artwork picture middle side left right position', 'folder_rows': 'cover size bigger smaller compact roomy folders',
    'reopen_list': 'remember songs resume queue startup', 'media_keys': 'play pause next previous shortcuts',
    'status_bar': 'messages activity bottom', 'animations': 'motion movement effects',
    'originals': 'library copies overwrite recycle bin trash', 'start_menu': 'shortcut', 'start': 'autostart sign in boot',
    'bring_forward': 'focus double-click explorer finder minimized', 'downloads_at_once': 'parallel simultaneous links speed',
    'files_at_once': 'parallel simultaneous speed tagged exported converted analyzed threads processor'}

# ----- Files -----
OUTPUT_FOLDER = 'Output folder'
SAVE_ORIGINALS = 'Save tag edits into my original files'
SAVE_ORIGINALS_NOTE = 'Old versions go to the Recycle Bin (Trash on a Mac). Off: edits are saved as copies.'
ASK_ORIGINALS = 'Ask before changing my original files'
BUTTON_OPEN = 'Open'
OPEN_NAME = 'Open the output folder'
BUTTON_CHOOSE = 'Choose…'
CHOOSE_NAME = 'Choose the output folder'             # also the folder window's title
OUTPUT_PROBLEM = '{problem} The output folder is still {folder}.'
OUTPUT_CHANGED = 'New files go here. Existing files stay where they are.'
LOG_OUTPUT_SET = 'Output folder set to {folder}'
CREATED = 'Files created in this output folder'
CREATED_COLUMNS = ('Time', 'Kind', 'File (inside the output folder)', 'From')
CREATED_TIP = 'Double-click a file to show it in {manager}.'
CREATED_EMPTY = 'Nothing yet.'
CREATED_NONE = 'None yet'
CREATED_COUNT = Plural('{count} file',
                       '{count} files')
BUTTON_REFRESH = 'Refresh'
REFRESH_NAME = 'Refresh the list of created files'

# ----- Programs -----
PROGRAMS = 'ffmpeg, ffprobe, yt-dlp and deno'
BUTTON_CHECK_AGAIN = 'Check again'
CHECK_AGAIN_NAME = 'Check the programs again'
PATH_NAME = '{name} program path'
PATH_PLACEHOLDER = 'Found automatically'
# A program that is not found, in its own row (where the row's buttons are right there)
NOT_FOUND_INSTALL = 'Not found. Click {install}, or choose its file with {browse}'
NOT_FOUND_BROWSE = 'Not found. Install it, then choose its file with {browse}'
PATH_TIP = 'Leave empty to use the installed copy.'
BUTTON_BROWSE = 'Browse…'
BROWSE_NAME = 'Browse for {name}'
LOCATE = 'Locate {name}'                             # the file window's title
FILTER_PROGRAMS = 'Programs (*.exe)'
FILTER_ALL = 'All files (*)'
SETUP = 'Setup'
TOURS = 'Guided tours'
CHECKING = 'Checking…'
CHECKING_NAME = '{name}: checking'
FOUND_NAME = '{name}: found, {text}'
PROBLEM_NAME = '{name}: problem: {text}'
DENO_FOUND_NAME = 'deno: found'
DENO_MISSING_NAME = 'deno: not found. {text}'
PROGRAMS_MISSING = 'Missing or not working: {names}'
PROGRAMS_ALL_FOUND = 'All four found'
PROGRAMS_OLD = 'All four found. yt-dlp is {age}: update it if downloads fail.'
VERSION_NEWEST = '{version} · newest version'       # yt-dlp's version is its release date (v.8.10.0)
VERSION_AGE_ELSEWHERE = '{version} · {age}. Update it on the Download page: More options → Update yt-dlp'

# ----- Downloads -----
SIGN_IN = 'Use sign-in from browser'
SIGN_IN_TIP = 'For videos that need an account. Sign in to the site in that browser first.'
SIGN_IN_NONE = 'None'
DOWNLOADS_AT_ONCE = 'Downloads at the same time'
DOWNLOADS_AT_ONCE_TIP = 'How many links are downloaded at the same time (each one in order).'

# ----- App -----
LANGUAGE = 'Language'
LANGUAGE_NOTE = 'Needs a restart.'
LANGUAGE_RESTART = 'Restart Audio Multitool to use {language}.'
FILES_AT_ONCE = 'Files processed at the same time'
FILES_AT_ONCE_TIP = 'Automatic uses half of this computer’s processor threads (2 to 8).'
AUTOMATIC = 'Automatic ({count})'
STATUS_BAR = 'Status bar at the bottom'
SKIN = 'Skin'
GROUP_LAYOUT = 'Button layout'
LAYOUT_PAGES = {'player': 'Player', 'downloader': 'Download', 'library': 'Library & Tags', 'converter': 'Convert', 'analyzer': 'BPM & Key'}
LAYOUT_ALL_SAME = 'The same on every page'
LAYOUT_ALL_DIFFERENT = 'Different on some pages'
LAYOUT_ALL_WITHOUT = '{pages} keeps Classic: too many buttons for one bar.'
LAYOUT_CHOICES = {'classic': 'Classic', 'top': 'Top bar', 'bottom': 'Bottom bar', 'side': 'Side column', 'minimal': 'Minimal'}
LAYOUT_NOTES = {
    'classic': 'Buttons over and under the list.',
    'top': 'All buttons in one bar at the top.',
    'side': 'Buttons in a column beside the list.',
    'minimal': 'Only the main buttons. The rest is in the “…” menu.'}
LAYOUT_NOTES_OWN = {
    'downloader.classic': 'Options over the list, buttons under it.',
    'downloader.minimal': 'Only the options and Download. The rest is in the “…” menu.',
    'player.classic': 'Cover, play buttons and equalizer over the list.',
    'player.top': 'Equalizer in the top bar, smaller cover, more room for the list.',
    'player.bottom': 'Cover at the top, play buttons along the bottom.',
    'player.side': 'Cover, play buttons and equalizer beside the list.',
    'player.minimal': 'Only the cover, the play buttons and Add files. The rest is in the “…” menu.'}
COVER_PLACE = 'Cover on the Player page'
COVER_PLACE_CHOICES = {'left': 'Left', 'centre': 'Center', 'right': 'Right'}
FOLDER_ROWS = 'Row height in the Player’s list'
FOLDER_ROWS_CHOICES = {'compact': 'Compact', 'roomy': 'Roomy'}
APPEARANCE = 'Appearance'
APPEARANCE_CHOICES = {'system': 'System', 'light': 'Light', 'dark': 'Dark'}
ANIMATIONS = 'Animations'
ANIMATIONS_NAME = 'Use animations'
REDUCED_MOTION = 'Your computer asks for less motion, so nothing moves.'
BRING_FORWARD = 'Bring the window to the front when I open a song'
VISUALIZER = 'Visualizer beside the cover'
VISUALIZER_NOTE = 'Needs “Animations”.'
VISUALIZER_CHOICES = {'off': 'Off', 'bars': 'Bars', 'wave': 'Wave', 'dots': 'Dots'}
VISUALIZER_COLOUR = 'Visualizer color'
VISUALIZER_COLOURS = {'skin': 'Skin color', 'cover': 'Cover colors', 'one': 'One color', 'two': 'Two-color gradient'}
VISUALIZER_PICK = ('Pick a color', 'Pick the outer color')
VISUALIZER_SPEED = 'Visualizer movement'
VISUALIZER_SPEEDS = {'calm': 'Calm', 'normal': 'Normal', 'lively': 'Lively'}
VISUALIZER_LOW = 'Same height next to the cover'
VISUALIZER_PREVIEW = 'Preview of the visualizer'
REOPEN_LIST = 'Reopen the Player’s last list when the app starts'
MEDIA_KEYS = 'Use the keyboard’s media keys for the Player'
TRAY = 'Keep running in the tray when I close the window'
TRAY_NOTE = 'To quit, use the tray icon’s menu.'
NO_TRAY = 'This computer shows no tray area, so the app cannot hide there.'
START_MENU = 'Show in the Start menu and Windows search'
START_MENU_MOVED = 'The Start menu’s shortcut opens the app from another place. Turn this on to make it open this one.'
START_MENU_FAILED = 'Could not change the Start menu: {error}'
START_WITH_WINDOWS = 'Start with Windows, hidden in the tray'
START_READ_FAILED = 'Could not read the Windows start-up list: {error}'
START_MOVED = 'Set up for another copy of the app. Turn it off and on again.'
START_SWITCHED_OFF = 'Switched off in Task Manager → Startup apps. Switch it on there.'
START_CHANGE_FAILED = 'Could not change the Windows start-up list: {error}'
OPEN_WITH = 'Open audio files with Audio Multitool'
BUTTON_REMOVE = 'Remove'
REMOVE_TIP = 'Take Audio Multitool off "Open with" again. Other apps are not changed.'
REMOVE_NAME = 'Remove Audio Multitool from Open with'
BUTTON_SET_UP = 'Set up'
SET_UP_TIP = 'Add Audio Multitool to "Open with" for audio files (not videos).'
SET_UP_NAME = 'Set up opening audio files with Audio Multitool'
OPEN_WITH_WINDOWS_ABOUT = 'Adds it to "Open with". You then choose it in Windows.'
OPEN_WITH_WINDOWS_DONE = 'Set up. Now right-click an audio file → Open with → Choose another app → Audio Multitool → Always.'
OPEN_WITH_MOVED = 'Set up for another folder or Python. Press Set up again.'
OPEN_WITH_MAC_ABOUT = 'Adds it to "Open with". You then choose it in Finder.'
OPEN_WITH_MAC_DONE = 'Set up. Now select an audio file in Finder, press ⌘I, choose Audio Multitool under "Open with", then Change All….'
RIGHT_CLICK = 'Right-click menu'
RIGHT_CLICK_MORE = 'In Explorer, under Show more options.'
RIGHT_CLICK_ON = Plural('{count} on', '{count} on')
RIGHT_CLICK_OFF = 'Off'
RIGHT_CLICK_ALL_ON = 'All on'
RIGHT_CLICK_ALL_OFF = 'All off'
RIGHT_CLICK_GROUP = 'Group them in one submenu'
RIGHT_CLICK_GROUP_NOTE = 'Until you choose: from three on.'
RIGHT_CLICK_AGAIN = 'Put right'
RIGHT_CLICK_MOVED = 'Set up for another copy of the app.'
RIGHT_CLICK_FAILED = 'Could not change the right-click menu: {error}'
OPEN_WITH_SETTING_UP = 'Setting up…'
OPEN_WITH_JOB = 'Set up opening audio files'
OPEN_WITH_FAILED = 'That did not work: {error}'
OPEN_WITH_REMOVED = 'Removed. Audio Multitool is no longer offered in "Open with". Other apps were not changed.'

# ----- Advanced → Run tests (and app/selftest.py) -----
RUN_TESTS = 'Run tests'
RUN_TESTS_NOTE = 'Your files and settings are not touched.'
TEST = 'Test'
TEST_NAME = 'Which tests to run'
SUITES = {'All tools': 'All tools', 'Download': 'Download', 'Library & Tags': 'Library & Tags', 'Convert': 'Convert',
          'BPM & Key': 'BPM & Key', 'Player': 'Player', 'App and shared parts': 'App and shared parts'}
ONLINE = 'Include online tests'
BUTTON_DETAILS = 'Details…'
DETAILS_TIP = 'Which tests failed and why, as text you can copy.'
DETAILS_NAME = 'Details of the test results'
TESTING = 'Testing {suite}… Progress is shown in the bottom bar and under Activity.'
TEST_JOB = 'Test: {suite}'
TESTS_PASSED = 'All tests passed: {summary}'
TESTS_CANCELLED = 'Tests cancelled.'
TEST_RESULTS = 'Test results'
TESTS_PACKAGED = ('The automatic tests run in the source version of the app (run.pyw with the project’s .venv). This '
                  'packaged copy was checked automatically when it was built.')
TESTS_NOT_INSTALLED = 'The test tools are not installed. Install them with:\npython -m pip install pytest pytest-qt'
UNKNOWN_SUITE = 'Unknown test set: {suite}'
TESTS_STARTING = 'Starting…'
TESTS_PASSED_COUNT = Plural('{count} passed', '{count} passed')
TESTS_FAILED_COUNT = Plural('{count} failed', '{count} failed')
TESTS_FINISHED_IN = 'finished in {seconds}s'
TESTS_NONE = 'No tests were found.'
TESTS_COULD_NOT_RUN = 'The tests could not run (exit code {code}). Details are under Activity → Log.'
LOG_TESTS_RUNNING = 'Running tests: {suite}'
LOG_TESTS_RUNNING_ONLINE = 'Running tests: {suite} (with online tests)'
LOG_TESTS_FINISHED = 'Tests finished: {summary}'

# ----- Activity (the job list, the technical log), the bottom bar and the pop-up message -----
CLOSE_ACTIVITY = 'Close Activity'
FULLSCREEN = 'Fullscreen, on or off'

# ----- the list of keyboard shortcuts (keys_window.py, v.8.10.0) -----
SHORTCUTS = 'Keyboard shortcuts'
SHORTCUTS_SETTING_NOTE = '{key} opens them from anywhere.'
SHORTCUTS_SHOW = 'Show shortcuts'
SHORTCUTS_NOTE = 'A page’s shortcuts work while that page is open.'
SHORTCUTS_COLUMNS = ('What it does', 'Keys')
SHORTCUTS_EVERYWHERE = 'Everywhere'

ACTIVITY = 'Activity'
ACTIVITY_TIP = 'Show every job and the technical log.'
MESSAGE_TIP = 'Click to open Activity.'             # the bottom bar's words (v.8.10.0)
COPY_MESSAGE = 'Copy message'
ACTIVITY_RUNNING = 'Activity · {count} running'
ACTIVITY_WAITING = 'Activity · {count} waiting'
ACTIVITY_BOTH = 'Activity · {running} of {count} running'       # the others wait for their turn
ACTIVITY_SHOWN = ', shown'                          # said after the button's name by a screen reader
ACTIVITY_HIDDEN = ', hidden'
TAB_JOBS = 'Jobs'
TAB_LOG = 'Log'
JOBS_COLUMNS = ('Job', 'Status', 'Progress')       # (the last column holds the Cancel buttons: no title)
JOBS_NAME = 'Jobs'
LOG_NAME = 'Technical log'
LOG_COPY = 'Copy'
LOG_COPY_TIP = 'Copy the whole log, to paste it elsewhere.'
LOG_COPY_NAME = 'Copy the log'
LOG_COPIED = 'Copied'
LOG_OPEN = 'Open file'
LOG_OPEN_TIP = 'Open the log file ({path}).'
LOG_OPEN_NAME = 'Open the log file'
LOG_NO_FILE = 'There is no log file yet.'
JOB_TOOLS = {'Download': 'Download', 'Library': 'Library & Tags', 'Convert': 'Convert', 'BPM & Key': 'BPM & Key',
             'Player': 'Player'}                    # the tool a job belongs to, as its tooltip names it
JOB_TOOLTIP = '{tool}: {title}'
JOB_PROGRESS_NAME = 'Progress of {title}'
JOB_CANCEL = 'Cancel'
JOB_CANCEL_NAME = 'Cancel job: {title}'
JOB_CANCEL_TIP = 'Cancel: {title}'
JOB_STATUS = '{state} · {message}'
JOB_RUNNING_LINE = '{title} · {message}'
JOB_FAILED_LINE = '{title} failed: {message}'
JOB_DETAILS_TITLE = 'Job details'
JOB_OPEN_SETTINGS = 'Open Settings'
CANCEL_ALL = 'Cancel all'
CANCEL_ALL_NAME = 'Cancel all running jobs'
CLEAR_FINISHED = 'Clear finished'
CLEAR_FINISHED_NAME = 'Clear finished jobs from the list'

# ----- the window's own messages, the close question and the tray menu -----
TOOL_LOAD_FAILED = 'The “{name}” tool could not be loaded. The other tools still work.'
SIDE_MENU = 'Side menu: names or only icons'
NAV_UNFOLD, NAV_FOLD = 'Show what is under {title}', 'Hide what is under {title}'
SIDE_MENU_NARROWER = 'Show only icons'
SIDE_MENU_WIDER = 'Show names'
NAV_MORE = 'More'                                   # the ▾ next to a sidebar entry that has no menu name of its own
NAV_MORE_NAME = '{title}: {what}'
READY = 'Ready'
# Settings file problems (core.settings.Settings.problem), shown once after start-up
SETTINGS_DAMAGED = ('Your settings file was damaged, so Audio Multitool started with the standard settings. '
                    'The old file was kept as “{name}” in the same folder.')
SETTINGS_DAMAGED_NOT_KEPT = ('Your settings file was damaged and could not be set aside, so Audio Multitool started '
                             'with the standard settings and will not save changes this time. Close the app and '
                             'check the file “{name}”.')
SETTINGS_UNREADABLE = ('Your settings file could not be read right now (another program may be using it), so '
                       'Audio Multitool started with the standard settings and will not save changes this time. '
                       'Close the app and open it again.')
SETTINGS_WRONG_VALUES = 'Some settings had values that cannot be used, so their standard values are used: {names}.'
SETTINGS_NOT_SAVED = ('Your settings could not be saved: another program may be using the settings file, or the disk is '
                      'full. They stay as you set them while the app is open, and saving is tried again with your next '
                      'change and when you close the app.')
FILES_NO_TOOL = 'That tool is not available, so the files were not added.'
FILES_NOT_ADDED = 'The files could not be added (the technical log under Activity says why).'
PLAYER_UNAVAILABLE_SONG = 'The Player is not available, so the song cannot be played.'
PLAYER_UNAVAILABLE_SONGS = 'The Player is not available, so the songs cannot be played.'
# A song the app was replacing when it was stopped (app/lostsongs.py)
LOST_TITLE = 'A song is not in its folder'
LOST_SUMMARY = Plural('“{name}” is missing from its folder.', '{count} songs are missing from their folders.')
LOST_WHY = ('Audio Multitool was stopped (a crash, a power cut…) while it was putting a changed version in place of the '
            'original. The app has moved nothing since; here is where each version is.')
LOST_SONG = ('{name}\n{folder}\n\nOld version, as it was before:\n{old}\n\n'
             'New version, with the changes, under a temporary name:\n{new}')
LOST_OLD_IN_BIN = 'Look in the Recycle Bin (Trash on a Mac)'
LOST_WHAT_NOW = ('To get a song back, rename its new version to the song’s own name, or copy the old version into its '
                 'folder. This message comes back at every start until the song is in its folder again. If you have '
                 'already sorted it out another way, delete the file with the temporary name.')
CLOSE_QUESTION = Plural('{count} job is still running. Cancel it and close?',
                        '{count} jobs are still running. Cancel them and close?')
UNEXPECTED_ERROR = 'Unexpected error: {error} (details under Activity → Log)'
TRAY_SHOW = 'Show Audio Multitool'
TRAY_QUIT = 'Quit'

language.register(__name__)
