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
    'skin': 'theme colors colours design style', 'appearance': 'dark mode night theme colors colours black white',
    'output': 'save location directory path destination where', 'sign_in': 'cookies login account password youtube premium',
    'tray': 'background minimize quit exit hide', 'open_with': 'default app player double-click associate explorer finder',
    'programs': 'install update download path', 'visualizer': 'visualizer equalizer spectrum waves animation bars'}

# ----- Files -----
OUTPUT_FOLDER = 'Output folder'
OUTPUT_FOLDER_NOTE = ('Everything the app makes goes into this folder. Your originals are not changed, unless you choose “Save to '
                      'original”, “Convert next to originals” or the switch below.')
SAVE_ORIGINALS = 'Save tag edits into my original files'
SAVE_ORIGINALS_NOTE = ('The main button of Library & Tags is then “Save all changes to originals”, and the old versions go to the '
                       'Recycle Bin (Trash on a Mac). Off: “Save all changes” makes copies in the folder Tagged.')
ASK_ORIGINALS = 'Ask before changing my original files'
ASK_ORIGINALS_NOTE = 'Library & Tags asks each time it is about to save into your own files. Off: it saves at once.'
BUTTON_OPEN = 'Open'
OPEN_NAME = 'Open the output folder'
BUTTON_CHOOSE = 'Choose…'
CHOOSE_NAME = 'Choose the output folder'             # also the folder window's title
OUTPUT_PROBLEM = '{problem} The output folder is still {folder}.'
OUTPUT_CHANGED = ('New jobs will use this folder. Files already made stay where they are (nothing is moved), and jobs '
                  'already running finish in the old folder.')
LOG_OUTPUT_SET = 'Output folder set to {folder}'
CREATED = 'Files created in this output folder'
CREATED_COLUMNS = ('Time', 'Kind', 'File (inside the output folder)', 'From')
CREATED_TIP = 'Double-click a file to show it in {manager}.'
CREATED_EMPTY = 'Nothing yet. Files you download, save, convert or export will be listed here.'
CREATED_NONE = 'None yet'
CREATED_COUNT = Plural('{count} file made by the app, newest first', '{count} files made by the app, newest first')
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
PATH_TIP = 'Leave empty to use the installed copy. Only set a path to use a different one.'
BUTTON_BROWSE = 'Browse…'
BROWSE_NAME = 'Browse for {name}'
LOCATE = 'Locate {name}'                             # the file window's title
FILTER_PROGRAMS = 'Programs (*.exe)'
FILTER_ALL = 'All files (*)'
SETUP = 'Setup'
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
SIGN_IN_NOTE = ('The app lets yt-dlp read this browser’s sign-in only while it downloads, and stores nothing but the '
                'browser’s name.')
SIGN_IN_TIP = ('For sites that only work when you are signed in, for example age-restricted YouTube videos. Sign in to '
               'the site in that browser first.')
SIGN_IN_NONE = 'None'
DOWNLOADS_AT_ONCE = 'Downloads at once'
DOWNLOADS_AT_ONCE_NOTE = 'Lower it if a site starts refusing downloads.'
DOWNLOADS_AT_ONCE_TIP = 'How many links are downloaded at the same time (each one in order).'

# ----- App -----
LANGUAGE = 'Language'
LANGUAGE_NOTE = 'A new language shows after Audio Multitool restarts.'
LANGUAGE_RESTART = 'Restart Audio Multitool to use {language}.'
FILES_AT_ONCE = 'Files at once'
FILES_AT_ONCE_NOTE = 'How many files are tagged, exported, converted or read at the same time.'
FILES_AT_ONCE_TIP = 'Automatic uses half of this computer’s processor threads (2 to 8).'
AUTOMATIC = 'Automatic ({count})'
STATUS_BAR = 'Status bar'
STATUS_BAR_NOTE = ('The bar at the bottom with messages and Activity. When it’s off, messages pop up briefly in the '
                   'corner; Activity opens with {keys}')
SKIN = 'Skin'
SKIN_NOTE = 'How the app looks. Every skin has a light and a dark version. Applies at once.'
GROUP_LAYOUT = 'Button layout'
LAYOUT_PAGES = {'downloader': 'Download', 'library': 'Library & Tags', 'converter': 'Convert', 'analyzer': 'BPM & Key',
                'player': 'Player'}
LAYOUT_ALL_SAME = 'Where the buttons are. Every page has this layout; open the row to choose for each page.'
LAYOUT_ALL_DIFFERENT = 'Where the buttons are. The pages have different layouts; choose one here to give it to all of them.'
LAYOUT_ALL_WITHOUT = 'All pages, but Classic for {pages}: it has too many buttons for one bar.'
LAYOUT_CHOICES = {'classic': 'Classic', 'top': 'Top bar', 'bottom': 'Bottom bar', 'side': 'Side column', 'minimal': 'Minimal'}
LAYOUT_NOTES = {
    'classic': 'Add buttons over the list, the other actions and the main button under it.',
    'top': 'Every button in one bar over the list.',
    'side': 'The buttons in a column beside the list. In a narrow window the page shows Classic.',
    'minimal': 'Only Add and the main button. The rest is in the “…” menu and in the list’s right-click menu.'}
LAYOUT_NOTES_OWN = {                            # a page that is built differently says it in its own words
    'downloader.classic': 'Download beside its options over the list, the other actions under it.',
    'downloader.minimal': 'Only the options and Download. The rest is in the “…” menu and in the list’s right-click menu.',
    'player.classic': 'The cover, the play buttons and the equalizer over the list.',
    'player.top': 'The equalizer joins the buttons in the bar at the top, and the cover is smaller: more room for the list.',
    'player.bottom': 'The cover at the top; the song’s name, the play buttons, the equalizer and the volume along the bottom.',
    'player.side': 'The cover, the play buttons and the equalizer in a column beside the list. In a narrow window the page shows Classic.',
    'player.minimal': 'Only the cover, the play buttons and Add files. The rest is in the “…” menu.'}
COVER_PLACE = 'Cover on the Player page'
COVER_PLACE_NOTE = ('In the middle it stands above the song’s name and the play buttons; at a side the song list gets more room. '
                    'You can also drag the cover there.')
COVER_PLACE_CHOICES = {'left': 'Left', 'centre': 'Center', 'right': 'Right'}
FOLDER_ROWS = 'Rows in the Player’s list'
FOLDER_ROWS_NOTE = ('Compact fits more songs and folders on the screen. Roomy has higher rows with bigger covers. '
                    'For any other size, drag the small grip above the covers; a double-click there brings this one back.')
FOLDER_ROWS_CHOICES = {'compact': 'Compact', 'roomy': 'Roomy'}
APPEARANCE = 'Appearance'
APPEARANCE_NOTE = 'Light or dark look. System follows your computer and changes with it. Applies at once.'
APPEARANCE_CHOICES = {'system': 'System', 'light': 'Light', 'dark': 'Dark'}
ANIMATIONS = 'Animations'
ANIMATIONS_NAME = 'Use animations'
ANIMATIONS_NOTE = ('Short, quiet movements when something appears or moves, for example Activity opening. Off: '
                   'everything changes at once.')
REDUCED_MOTION = 'Your computer asks for less motion, so nothing moves.'
BRING_FORWARD = 'Bring the window forward when I open songs'
BRING_FORWARD_NOTE = ('Double-click a song in Explorer or Finder and the app comes to the front, even when it is minimized '
                      'or in the tray. Off: the song still plays, but the window stays where it is.')
VISUALIZER = 'Bars beside the cover that move with the music'
VISUALIZER_NOTE = ('They show the sound as you hear it, after the equalizer. They need room beside the cover and “Animations” '
                   'switched on.')
REOPEN_LIST = 'Reopen the Player’s last list when the app starts'
REOPEN_LIST_NOTE = ('Your songs come back with the last one where you left it, paused. Songs you open from Explorer or Finder '
                    'still play at once. Off: the Player starts empty and its list is not kept.')
MEDIA_KEYS = 'Use the keyboard’s media keys for the Player'
MEDIA_KEYS_NOTE = ('Play/Pause, Next and Previous work the Player while it has a song playing or paused, also when another '
                   'program is in front. Other music programs do not get these keys meanwhile.')
TRAY = 'Close button keeps the app running in the tray'
TRAY_NOTE = ('The window hides instead of closing, so songs you open later play at once. Click the tray icon to show '
             'it; choose Quit in its menu to close the app.')
NO_TRAY = 'This computer shows no tray area, so the app cannot hide there.'
START_MENU = 'Show in the Start menu and Windows search'
START_MENU_NOTE = ('Type "audio multitool" in the Start menu to open the app. It adds one shortcut, only for you; off takes it out '
                   'again.')
START_MENU_MOVED = 'The Start menu’s shortcut opens the app from another place. Turn this on to make it open this one.'
START_MENU_FAILED = 'Could not change the Start menu: {error}'
START_WITH_WINDOWS = 'Start with Windows'
START_WITH_WINDOWS_NOTE = ('Starts hidden in the tray when you sign in to Windows, so the first song you open plays at '
                           'once.')
START_READ_FAILED = 'Could not read the Windows start-up list: {error}'
START_MOVED = ('Start with Windows was set up for another copy of the app or Python. Turn it off and on again to use '
               'this one.')
START_SWITCHED_OFF = ('Switched off in Task Manager → Startup apps, so Windows does not start it. Switch it on there '
                      'to use this.')
START_CHANGE_FAILED = 'Could not change the Windows start-up list: {error}'
OPEN_WITH = 'Open audio files with Audio Multitool'
BUTTON_REMOVE = 'Remove'
REMOVE_TIP = 'Take Audio Multitool off "Open with" again. Other apps are not changed.'
REMOVE_NAME = 'Remove Audio Multitool from Open with'
BUTTON_SET_UP = 'Set up'
SET_UP_TIP = 'Add Audio Multitool to "Open with" for audio files (not videos).'
SET_UP_NAME = 'Set up opening audio files with Audio Multitool'
OPEN_WITH_WINDOWS_ABOUT = ('Adds Audio Multitool to "Open with" for audio files (not videos). Windows then lets you '
                           'choose it; nothing changes until you do.')
OPEN_WITH_WINDOWS_DONE = ('Set up. To use it: right-click an audio file → Open with → Choose another app → '
                          'Audio Multitool → Always. Set up again if you move this folder.')
OPEN_WITH_MOVED = 'Set up for another folder or Python. Press Set up again.'
OPEN_WITH_MAC_ABOUT = ('Adds Audio Multitool to "Open with" for audio files (not videos). Nothing changes until you '
                       'choose it.')
OPEN_WITH_MAC_DONE = ('Set up. To use it: select an audio file in Finder, press ⌘I, choose Audio Multitool under '
                      '"Open with", then Change All…. Set up again if you move this folder.')
RIGHT_CLICK = 'Add to queue from the right-click menu'
RIGHT_CLICK_NOTE = ('Right-click audio files or folders in Explorer → Show more options → "Add to Audio Multitool '
                    'queue". They join the end of the Player\'s queue without interrupting the song playing.')
RIGHT_CLICK_LABEL = 'Add to Audio Multitool queue'
RIGHT_CLICK_MOVED = 'Set up for another copy of the app or Python. Turn it off and on again.'
RIGHT_CLICK_FAILED = 'Could not change the right-click menu: {error}'
OPEN_WITH_SETTING_UP = 'Setting up…'
OPEN_WITH_JOB = 'Set up opening audio files'
OPEN_WITH_FAILED = 'That did not work: {error}'
OPEN_WITH_REMOVED = 'Removed. Audio Multitool is no longer offered in "Open with". Other apps were not changed.'

# ----- Advanced → Run tests (and app/selftest.py) -----
RUN_TESTS = 'Run tests'
RUN_TESTS_NOTE = ('Run the app’s automatic tests to check that the tools work on this computer. They use test sounds in '
                  'a temporary folder: your settings, music and output folder are never touched.')
TEST = 'Test'
TEST_NOTE = ('Which tool to test. "App and shared parts" covers the window, tags, safety and encoding used by every '
             'tool.')
TEST_NAME = 'Which tests to run'
SUITES = {'All tools': 'All tools', 'Download': 'Download', 'Library & Tags': 'Library & Tags', 'Convert': 'Convert',
          'BPM & Key': 'BPM & Key', 'Player': 'Player', 'App and shared parts': 'App and shared parts'}
ONLINE = 'Include online tests'
ONLINE_NOTE = 'Also download a short clip from the internet to test the Download tool.'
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
SHORTCUTS_SETTING_NOTE = 'Every key you can use, page by page. {key} opens the list from anywhere.'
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
LOG_OPEN_TIP = ('Open the log file. It also has the lines of earlier runs, with their dates, and stays on this computer '
                '({path}).')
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
