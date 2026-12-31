"""Letting the owner choose Audio Multitool to open audio files (V5.1). No windows here: Settings calls it.

Windows lets nobody but the person choose the app for a type that has one, on its own page (``app/openwith``, v.8.42.0); this makes the app a **choice**
there. A type that no app wants opens with this one as soon as it is registered. Nothing here touches what somebody chose before.

Windows (per user, ``HKEY_CURRENT_USER`` only, no administrator rights), following Microsoft's documentation:
- a ProgID (``AudioMultitool.AudioFile.1``) whose open command runs this project's ``pythonw.exe`` with ``run.pyw "%1"``,
  with ``MultiSelectModel = Player`` (a selection of up to 100 songs; Explorer starts the app once per file and
  ``app.single`` gathers them into one window, in name order) and ``AllowSilentDefaultTakeOver`` (Windows never makes it
  the default on its own);
- the ProgID added to ``OpenWithProgids`` of every audio extension (the "Open with" list);
- ``Capabilities`` (name, description, icon, ``FileAssociations``) and a ``RegisteredApplications`` entry, so it appears
  in Settings → Apps → Default apps;
- the ProgID's ``Application`` subkey (ApplicationName, ApplicationIcon), which browsers use so that Windows shows their
  name rather than the program file's. Microsoft names an app by its program file (``FriendlyAppName`` of
  ``Applications\\<file>.exe``, else the file's own description); for ``pythonw.exe`` that is "Python" and changing it
  would rename every Python program, so it is left alone. Whether "Open with" shows "Audio Multitool" was not checked on a
  real Windows computer.
Paths are fixed when it is set up: set it up again after moving the project or making a new ``.venv``. A packaged
build (V7.15) writes its own program instead of pythonw.exe + run.pyw, and uses that program's icon.

macOS: the ``.app`` made by ``app/shortcut.py`` declares the audio types (``CFBundleDocumentTypes``: role Viewer, rank
Alternate, so it is offered without taking any default) and is registered with Launch Services (``lsregister``). A
packaged Mac app declares the same types in its own Info.plist (``packager/recipe.py``) and registers itself.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from core import media, system

from . import launch, trial

ROOT = Path(__file__).resolve().parent.parent
APP_NAME = 'Audio Multitool'
PROG_ID = 'AudioMultitool.AudioFile.1'
APP_KEY = r'Software\AudioMultitool'
DESCRIPTION = 'Plays audio files in the Audio Multitool Player.'
CLASSES = 'Software\\Classes\\'
OPEN_KEY = rf'{CLASSES}{PROG_ID}\shell\open\command'
REGISTERED = r'Software\RegisteredApplications'
SZ, NONE = 'sz', 'none'                  # registry value kinds


def audio_extensions() -> list[str]:
    """The audio types offered (``core.media.AUDIO_EXTENSIONS``: video containers are left out)."""
    return sorted(media.AUDIO_EXTENSIONS)


# ---------- Windows ----------

@dataclass(frozen=True)
class Value:
    key: str                             # under HKEY_CURRENT_USER
    name: str                            # '' = the key's (Default) value
    data: str
    kind: str = SZ


@dataclass(frozen=True)
class Names:
    """What is written where. The real ones by default; tests use a clearly test-only set (``test_names``)."""
    prog_id: str = PROG_ID
    app_key: str = APP_KEY
    app_name: str = APP_NAME


def test_names(tag: str = 'Test') -> Names:
    return Names(prog_id=f'AudioMultitool{tag}.AudioFile.1', app_key=f'Software\\AudioMultitool{tag}',
                 app_name=f'Audio Multitool {tag}')


def open_command(program: Path, script: Path | None = None) -> str:
    return launch.command_line(program, script, '"%1"')


def windows_values(pythonw: Path, script: Path | None, icon: Path, extensions=None, names: Names = Names()) -> list[Value]:
    """Every registry value that makes the app a choice for these extensions (see the module text)."""
    extensions = audio_extensions() if extensions is None else list(extensions)
    prog = CLASSES + names.prog_id
    icon_ref = f'{icon},0'
    capabilities = names.app_key + r'\Capabilities'
    values = [
        Value(prog, '', 'Audio file'),
        Value(prog, 'FriendlyTypeName', 'Audio file'),
        Value(prog, 'AllowSilentDefaultTakeOver', '', NONE),
        Value(prog + r'\DefaultIcon', '', icon_ref),
        Value(prog + r'\Application', 'ApplicationName', names.app_name),
        Value(prog + r'\Application', 'ApplicationIcon', icon_ref),
        Value(prog + r'\Application', 'ApplicationDescription', DESCRIPTION),
        Value(prog + r'\shell', '', 'open'),
        Value(prog + r'\shell\open', 'MultiSelectModel', 'Player'),
        Value(prog + r'\shell\open\command', '', open_command(pythonw, script)),
        Value(capabilities, 'ApplicationName', names.app_name),
        Value(capabilities, 'ApplicationDescription', DESCRIPTION),
        Value(capabilities, 'ApplicationIcon', icon_ref),
        Value(REGISTERED, names.app_name, capabilities),
    ]
    for extension in extensions:
        values.append(Value(CLASSES + extension + r'\OpenWithProgids', names.prog_id, '', NONE))
        values.append(Value(capabilities + r'\FileAssociations', extension, names.prog_id))
    return values


def windows_removal(extensions=None, names: Names = Names()) -> tuple[list[str], list[tuple[str, str]]]:
    """What "Remove" deletes: whole keys that are the app's own, and single values in keys shared with other apps (the
    extensions' ``OpenWithProgids`` and ``RegisteredApplications``). Nothing else is touched (no default is changed)."""
    extensions = audio_extensions() if extensions is None else list(extensions)
    keys = [CLASSES + names.prog_id, names.app_key]
    values = [(CLASSES + extension + r'\OpenWithProgids', names.prog_id) for extension in extensions]
    values.append((REGISTERED, names.app_name))
    return keys, values


class WindowsRegistry:
    """The real registry, ``HKEY_CURRENT_USER`` only (Windows; ``winreg`` is imported here, never on a Mac)."""

    def __init__(self):
        import winreg
        self.reg, self.root = winreg, winreg.HKEY_CURRENT_USER

    def set(self, value: Value):
        kind = self.reg.REG_NONE if value.kind == NONE else self.reg.REG_SZ
        with self.reg.CreateKeyEx(self.root, value.key, 0, self.reg.KEY_SET_VALUE) as key:
            self.reg.SetValueEx(key, value.name, 0, kind, None if value.kind == NONE else value.data)

    def get(self, key: str, name: str):
        try:
            with self.reg.OpenKey(self.root, key) as handle:
                return self.reg.QueryValueEx(handle, name)[0]
        except FileNotFoundError:
            return None

    def delete_value(self, key: str, name: str):
        try:
            with self.reg.OpenKey(self.root, key, 0, self.reg.KEY_SET_VALUE) as handle:
                self.reg.DeleteValue(handle, name)
        except FileNotFoundError:
            pass

    def delete_if_empty(self, key: str):
        """Only a key without values and without other keys in it."""
        try:
            with self.reg.OpenKey(self.root, key) as handle:
                keys, values, _changed = self.reg.QueryInfoKey(handle)
            if not keys and not values:
                self.reg.DeleteKey(self.root, key)
        except FileNotFoundError:
            pass

    def delete_tree(self, key: str):
        try:
            with self.reg.OpenKey(self.root, key, 0, self.reg.KEY_ALL_ACCESS) as handle:
                while True:
                    try:
                        child = self.reg.EnumKey(handle, 0)
                    except OSError:
                        break
                    self.delete_tree(f'{key}\\{child}')
            self.reg.DeleteKey(self.root, key)
        except FileNotFoundError:
            pass


def default_registry():
    return trial.registry() or WindowsRegistry()


def notify_shell():
    """Tell Explorer the associations changed (SHChangeNotify with SHCNE_ASSOCCHANGED), so menus update now."""
    import ctypes
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)


def windows_paths() -> tuple[Path, Path | None, Path]:
    """This project's ``pythonw.exe``, ``run.pyw`` and icon (the icon is written by ``app.shortcut``); in a packaged
    build its own program, no script, and the program itself as the icon (its icon is built in)."""
    program, script = launch.program()
    if launch.packaged():
        return program, None, program
    from .shortcut import write_icon
    return program, script, write_icon()


def set_up_windows(registry=None, names: Names = Names(), extensions=None, paths=None) -> None:
    registry = registry or default_registry()
    pythonw, script, icon = paths or windows_paths()
    for value in windows_values(pythonw, script, icon, extensions, names):
        registry.set(value)
    if registry.__class__ is WindowsRegistry:
        notify_shell()


def remove_windows(registry=None, names: Names = Names(), extensions=None) -> None:
    registry = registry or default_registry()
    keys, values = windows_removal(extensions, names)
    for key, name in values:
        registry.delete_value(key, name)
    for key in keys:
        registry.delete_tree(key)
    for extension in audio_extensions() if extensions is None else extensions:      # what is left of a type nobody else had an entry for
        registry.delete_if_empty(CLASSES + extension + r'\OpenWithProgids')
        registry.delete_if_empty(CLASSES + extension)
    if registry.__class__ is WindowsRegistry:
        notify_shell()


def ours() -> tuple[str, str]:
    """What Windows may call this app as the one for a type; the second is what it makes itself when somebody picks the program's file."""
    return PROG_ID, rf'Applications\{APP_NAME}.exe'


def windows_state(registry=None, names: Names = Names(), pythonw: Path | None = None) -> str:
    """'off' (not set up), 'on' (set up for this project), or 'moved' (set up for another folder or Python)."""
    registry = registry or default_registry()
    command = registry.get(CLASSES + names.prog_id + r'\shell\open\command', '')
    if command is None:
        return 'off'
    this = launch.program() if pythonw is None else (pythonw, ROOT / 'run.pyw')
    return 'on' if command == open_command(*this) else 'moved'


def default_apps_link(names: Names = Names()) -> str:
    """Windows Settings → Default apps, at this app's own page on Windows 11 (2023 updates and later); Windows 10
    ignores the part after "?" and shows the Default apps page."""
    return 'ms-settings:defaultapps?registeredAppUser=' + quote(names.app_name)


def open_default_apps():
    """Windows' own page, where the person chooses. (In the tests nothing opens: conftest.py.)"""
    if trial.folder('') is not None:                # never on the screen of somebody who only tries a build out
        return
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices
    QDesktopServices.openUrl(QUrl(default_apps_link()))


# ---------- macOS ----------

def document_types() -> list[dict]:
    """``CFBundleDocumentTypes`` for the Mac ``.app``: anything macOS knows as audio (``public.audio``), plus the
    extensions themselves for types this Mac has no name for (some are only named when another player, such as VLC, is
    installed). Role Viewer and rank Alternate: offered in Open with, never taking a default."""
    common = {'CFBundleTypeRole': 'Viewer', 'LSHandlerRank': 'Alternate'}
    return [dict(common, CFBundleTypeName='Audio', LSItemContentTypes=['public.audio']),
            dict(common, CFBundleTypeName='Audio file',
                 CFBundleTypeExtensions=[extension.lstrip('.') for extension in audio_extensions()])]


def lsregister_command(bundle: Path) -> list[str]:
    return [system.LSREGISTER, '-f', str(bundle)]


def make_standard_mac(stop=lambda: False) -> list[str]:
    """The app becomes the one that opens every audio type, with the call Apple documents for it. Where another app has a type, macOS asks the person.
    Returns the types it opens now. ``stop()``: nobody waits for the answers any more."""
    from .openwith import mac, standard
    return mac.set_all(standard.types(), set_up_mac(), stop=stop)


def set_up_mac(bundle: Path | None = None, run=subprocess.run) -> Path:
    """Make the ``.app`` again (with the audio types) in the project folder and register it with Launch Services. A
    packaged app registers itself (it already declares the types) and makes nothing."""
    bundle = bundle or launch.mac_bundle()
    if bundle is None:
        from .shortcut import create_mac
        bundle = create_mac(ROOT)
    done = run(lsregister_command(bundle), capture_output=True, text=True)
    if done.returncode != 0:
        from core.errors import MultitoolError
        from . import texts
        raise MultitoolError(texts.OPEN_WITH_MAC_REFUSED.format(reason=(done.stderr or done.stdout).strip()[:200]))
    return bundle
