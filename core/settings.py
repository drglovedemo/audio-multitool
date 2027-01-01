"""User settings, stored as JSON in %APPDATA%\\Audio Multitool\\settings.json (Windows) or
~/Library/Application Support/Audio Multitool/settings.json (Mac).

Set the AUDIO_MULTITOOL_CONFIG environment variable to use a different file
(the tests do this so they never touch your real settings).
"""
from __future__ import annotations

import copy
import json
import logging
import os
import threading
import time
from pathlib import Path

from . import smallfile, system

APP_NAME = 'Audio Multitool'
SAVE_TRIES, SAVE_STEP_S = 3, 0.02       # a save tries this often at once (it runs on the window's thread: never long),
RETRY_S, RETRY_STEP_S = 5.0, 0.25       # then goes on in the background for this long
STATUS_BAR = 'status_bar'       # Settings → Look → Status bar (redesign step 4); off: messages pop up in the corner
SAVE_TO_ORIGINALS = 'save_to_originals'     # Settings → Files: Library's main save writes into the songs themselves, not copies
ASK_ORIGINALS = 'ask_before_originals'      # Settings → Files: Library asks before it does ("Don't ask again" turns it off)
REOPEN_LIST = 'player_reopen_list'      # Settings → Player: the Player goes on with its last list (v.8.10.0)
COVER_LEFT, COVER_CENTRE, COVER_RIGHT = COVER_PLACES = ('left', 'centre', 'right')   # 'cover_place' in the section 'player' (v.8.15.0)
ROWS_COMPACT, ROWS_ROOMY = PLAYER_ROWS = ('compact', 'roomy')     # 'folder_rows' in the section 'player' (v.8.23.0)
# How a list page places its buttons (core/buttonlayout.py, v.8.16.0): the section 'button_layout' holds one per page
BUTTON_LAYOUT = 'button_layout'
LAYOUT_CLASSIC, LAYOUT_TOP, LAYOUT_SIDE, LAYOUT_MINIMAL = ALL_LAYOUTS = ('classic', 'top', 'side', 'minimal')
LAYOUT_BOTTOM = 'bottom'                    # the Player's own
SIDE_MENU_OPEN = 'side_menu_open'       # the tools whose smaller pages are unfolded in the side menu (app/underpages.py)
SIDE_MENU_NARROW = 'side_menu_narrow'   # the side menu shows only its icons (app/sidemenu.py)
BUTTON_LAYOUTS = {'downloader': ALL_LAYOUTS,             # page -> the layouts it can have, in the sidebar's order
                  'library': (LAYOUT_CLASSIC, LAYOUT_SIDE, LAYOUT_MINIMAL),     # (too many buttons for one bar)
                  'converter': ALL_LAYOUTS, 'analyzer': ALL_LAYOUTS,
                  'player': (LAYOUT_CLASSIC, LAYOUT_TOP, LAYOUT_BOTTOM, LAYOUT_SIDE, LAYOUT_MINIMAL)}
MEDIA_KEYS = 'player_media_keys'        # Settings → Player (Windows): the keyboard's media keys work the Player (v.8.10.0)

DEFAULTS = {
    'output_root': str(Path.home() / 'Music' / APP_NAME),
    # Optional full paths; empty means "find it on PATH".
    'tool_paths': {'ffmpeg': '', 'ffprobe': '', 'yt-dlp': ''},
    # How many files / links are worked on at the same time; 0 = automatic (see core.parallel).
    'parallel_files': 0,
    'parallel_downloads': 3,
    # Browser whose sign-in yt-dlp may use (a name from system.COOKIE_BROWSERS); '' = none.
    # Only the name is stored, never any sign-in data.
    'cookies_browser': '',
    # Small animations that soften things appearing or moving (core.motion, V5.2); off also when the computer asks
    # for reduced motion.
    'animations': True,
    # Look of the window (core.theme, v.8.6.0): 'system' (follow Windows/macOS), 'light' or 'dark'.
    'appearance': 'system',
    # The skin (core/skins, v.8.9.0): one of skins.NAMES; an unknown one means the default.
    'skin': 'mono',
    # The bottom bar with messages and Activity (redesign step 4). Off: messages pop up for 4 s in the window's
    # bottom-right corner, and Activity opens with Ctrl+J (Cmd+J on a Mac).
    STATUS_BAR: True,
    # The Player's last list, song and place come back at the start (tools/player/reopen.py).
    REOPEN_LIST: True,
    MEDIA_KEYS: True,
    SAVE_TO_ORIGINALS: False,
    ASK_ORIGINALS: True,
    BUTTON_LAYOUT: dict.fromkeys(BUTTON_LAYOUTS, LAYOUT_CLASSIC),
    SIDE_MENU_NARROW: False,
    SIDE_MENU_OPEN: [],
    # Self-update of the packaged app (app/update, V7.45): when GitHub was last asked (seconds since 1970; at most once
    # a day at start-up), and the newer release found then (None: none).
    'update_checked': 0,
    'update_found': None,
    # How often it looks by itself, and what it does then (v.8.34.0, app/update/releases.py): 'start', 'day', 'week', 'month', 'never';
    # 'ready' (download and test it in the background, then ask to restart) or 'tell'.
    'update_every': 'day',
    'update_then': 'ready',
    # The version being made ready in the background; still there at the next start when the app was closed meanwhile.
    'update_under_way': '',
}


def config_path() -> Path:
    override = os.environ.get('AUDIO_MULTITOOL_CONFIG')
    if override:
        return Path(override)
    return system.app_data_dir(APP_NAME) / 'settings.json'


def _same(old, new) -> bool:
    """Would ``new`` be saved exactly as ``old`` is? Compared as written to settings.json, so True and 1, or 1 and 1.0,
    count as different (a plain ``==`` says they are equal)."""
    try:
        return json.dumps(old, sort_keys=True) == json.dumps(new, sort_keys=True)
    except (TypeError, ValueError):
        return False


def _fits(standard, value) -> bool:
    """Is ``value`` the kind of thing this setting holds? A number may be whole or not; a setting that is empty (None) as
    standard takes anything."""
    if standard is None:
        return True
    if isinstance(standard, bool) or isinstance(value, bool):
        return isinstance(standard, bool) and isinstance(value, bool)
    if isinstance(standard, (int, float)):
        return isinstance(value, (int, float)) and value - value == 0       # (not so for Infinity and NaN, which JSON may hold)
    return isinstance(value, type(standard))


def _usable(standards: dict, saved: dict, wrong: list[str], within: str = '') -> dict:
    """What of ``saved`` can be used, also inside a setting that holds several (tool_paths); the names of the others go to
    ``wrong``. An empty value (None) is not wrong, it means the standard one. What this version does not know stays."""
    good = {}
    for key, value in saved.items():
        standard = standards.get(key)
        if value is None and standard is not None:
            continue
        if not _fits(standard, value):
            wrong.append(within + key)
            continue
        good[key] = _usable(standard, value, wrong, f'{key}.') if isinstance(standard, dict) else value
    return good


def _merge(defaults, saved):
    result = copy.deepcopy(defaults)
    for key, value in saved.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


class Settings:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else config_path()
        self._lock = threading.RLock()
        self._data = copy.deepcopy(DEFAULTS)
        self._listeners = []
        self.problem: tuple[str, Path | None, str] | None = None   # set by load(), see there
        self._hold_saves = False
        self._unsaved = False                       # the newest values are not in the file yet (save() failed)
        self._save_error: OSError | None = None
        self._told = False                          # save_failed was called and nothing could be saved since
        self._retry: threading.Thread | None = None
        self.save_failed = None                     # called with the error (on any thread) when saving keeps failing
        self.load()

    def load(self):
        """Read settings.json. A file that is damaged (not valid settings) is moved aside as
        ``settings.broken-<date>.json`` and the standard settings are used, so the next save does not destroy it;
        ``problem`` then says what happened (the window shows it once), as it does for single values that cannot be
        used (their standard values are used). A file that cannot be read right now (in use,
        no permission) is left as it is and is not written over during this run."""
        with self._lock:
            self.problem = None
            self._hold_saves = False
            try:
                raw = self.path.read_bytes()
            except FileNotFoundError:           # first start: nothing saved yet
                return
            except OSError as error:
                self._data = copy.deepcopy(DEFAULTS)
                self._hold_saves = True
                self.problem = ('unreadable', None, str(error))
                return
            try:
                saved = json.loads(raw.decode('utf-8'))
                if not isinstance(saved, dict):
                    raise ValueError('settings.json does not hold a list of settings')
            except ValueError as error:         # includes bad text encoding
                self._data = copy.deepcopy(DEFAULTS)
                self.problem = ('damaged', self._move_aside(), str(error))
                return
            # A value of the wrong kind (settings.json edited by hand, say) would stop the window from opening (v.8.10.0)
            wrong = []
            self._data = _merge(DEFAULTS, _usable(DEFAULTS, saved, wrong))
            if saved.get('skin') is None:         # used since before there were skins: it keeps the look it had (v.8.42.0, a new copy begins with another)
                self._data['skin'] = 'silver'
            if wrong:
                self.problem = ('values', None, ', '.join(wrong))

    def _move_aside(self) -> Path | None:
        """Keep a damaged settings file under a new name next to it; None if even that failed."""
        stamp = time.strftime('%Y%m%d-%H%M%S')
        for number in range(100):
            suffix = '' if number == 0 else f'-{number + 1}'
            target = self.path.with_name(f'{self.path.stem}.broken-{stamp}{suffix}{self.path.suffix}')
            if target.exists():
                continue
            try:
                os.replace(self.path, target)
                return target
            except OSError:
                break
        self._hold_saves = True             # could not keep a copy: do not write over the damaged file
        return None

    def save(self):
        """Write settings.json. A file that is busy for a moment (a virus scanner, a backup) is not an error (v.8.10.0):
        the values stay in use, a few quick tries follow, then more in the background, and only when those fail too is
        ``save_failed`` told. The next change and closing the app (``flush``) try again."""
        with self._lock:
            if self._hold_saves:            # the saved file could not be read or kept: leave it alone
                return
            self._unsaved = True
            for attempt in range(SAVE_TRIES):
                if self._write():
                    return
                if attempt < SAVE_TRIES - 1:
                    time.sleep(SAVE_STEP_S)
            if self._retry is None:
                self._retry = threading.Thread(target=self._keep_trying, name='save-settings', daemon=True)
                self._retry.start()

    def _write(self) -> bool:
        """One try at writing the file; False when the system refuses. Call with the lock held.

        Not ``to_disk``: that takes 4 instead of 1 ms, and now and then 100, on the window's thread. What a power cut at that
        very moment can leave, an empty file, is a damaged one to ``load``: standard settings, and the window says so."""
        data = smallfile.to_json(self._data, indent=2)
        try:
            smallfile.write(self.path, data)
        except OSError as error:
            self._save_error = error
            return False
        self._unsaved = self._told = False
        return True

    def _keep_trying(self):
        end = time.monotonic() + RETRY_S
        while True:
            time.sleep(RETRY_STEP_S)
            with self._lock:
                if not self._unsaved or self._write():
                    self._retry = None
                    return
                if time.monotonic() < end:
                    continue
                self._retry = None
                tell, self._told = not self._told, True
                error = self._save_error
            break
        if tell:
            if self.save_failed is not None:
                self.save_failed(error)
            else:
                logging.getLogger(__name__).warning('The settings could not be saved: %s', error)

    def flush(self, seconds: float = 1.0) -> bool:
        """Closing the app: values that could not be saved yet get a last chance. False: they are lost."""
        end = time.monotonic() + seconds
        while True:
            with self._lock:
                if self._hold_saves or not self._unsaved or self._write():
                    return True
            if time.monotonic() >= end:
                return False
            time.sleep(RETRY_STEP_S / 5)

    def get(self, key, default=None):
        with self._lock:
            return copy.deepcopy(self._data.get(key, default))

    def set(self, key, value):
        with self._lock:
            self._data[key] = copy.deepcopy(value)
            self.save()
        for listener in list(self._listeners):
            listener(key)

    def section(self, name: str, defaults: dict | None = None) -> dict:
        """A tool's own settings block, merged over the tool's defaults."""
        saved = self.get(name, {}) or {}
        return _merge(defaults or {}, saved if isinstance(saved, dict) else {})

    def update_section(self, name: str, **values):
        """Change some settings of a tool's block. Nothing is written when they already have these values (v.8.6.1:
        Download and Convert store their choices as their pages are built, so every start wrote settings.json twice
        with nothing changed)."""
        with self._lock:
            block = self._data.get(name)
            if not isinstance(block, dict):
                block = {}
            elif all(key in block and _same(block[key], value) for key, value in values.items()):
                return
            block.update(copy.deepcopy(values))
            self._data[name] = block
            self.save()
        for listener in list(self._listeners):
            listener(name)

    def on_change(self, listener):
        self._listeners.append(listener)


_current: Settings | None = None
_current_lock = threading.Lock()


def current() -> Settings:
    global _current
    with _current_lock:
        if _current is None or _current.path != config_path():
            _current = Settings()
        return _current


def reset():
    """Forget the cached settings (used by tests)."""
    global _current
    with _current_lock:
        _current = None
