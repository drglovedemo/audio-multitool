"""Create the 'Audio Multitool' shortcut (no console window, own icon).

    python -m app.shortcut            -> shortcut in this project folder
    python -m app.shortcut --desktop  -> also one on the Desktop

Windows: a .lnk shortcut. Mac: an "Audio Multitool.app" you can double-click or drag to the Dock.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import plistlib
import shlex
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def icon_path() -> Path:
    # Kept in the project folder, not AppData: when this runs from a packaged app (such as an MSIX
    # app), writes to AppData can be redirected to a private copy that Explorer cannot see.
    return ROOT / 'assets' / 'Audio Multitool.ico'


def write_icon() -> Path:
    from PySide6.QtGui import QGuiApplication
    from core.theme import save_ico
    _app = QGuiApplication.instance() or QGuiApplication(["shortcut"])  # QImage needs an app object
    path = icon_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not save_ico(path):
        raise RuntimeError(f'Could not write {path}')
    return path


def pythonw() -> Path:
    """The project's own ``.venv`` pythonw.exe when it exists, whichever Python runs this (V6.9): the shortcut and
    "Open with" then start the same Python and Qt files, which stay in Windows' file cache. A second Python with its
    own copy of Qt made a double-click on a song, with the app closed, read and virus-scan ~0.7 GB of cold files."""
    project = ROOT / '.venv' / 'Scripts' / 'pythonw.exe'
    if project.is_file():
        return project
    candidate = Path(sys.executable).with_name('pythonw.exe')
    return candidate if candidate.is_file() else Path(sys.executable)


def desktop_folder() -> Path:
    """The real Desktop (it can be renamed, e.g. 'Escritorio', or moved by OneDrive)."""
    from . import trial
    if (stand_in := trial.folder('Desktop')) is not None:
        return stand_in
    result = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command',
                             "[Environment]::GetFolderPath('Desktop')"], capture_output=True, text=True,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    path = Path(result.stdout.strip()) if result.returncode == 0 and result.stdout.strip() else None
    return path if path and path.is_dir() else Path.home() / 'Desktop'


def create(folder: Path) -> Path:
    link = folder / 'Audio Multitool.lnk'
    icon = write_icon()
    script = (
        '$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:MT_LINK); '
        '$s.TargetPath = $env:MT_TARGET; $s.Arguments = $env:MT_ARGS; '
        '$s.WorkingDirectory = $env:MT_DIR; $s.IconLocation = $env:MT_ICON; '
        "$s.Description = 'Download, tag, convert and edit audio'; $s.Save()"
    )
    env = dict(os.environ, MT_LINK=str(link), MT_TARGET=str(pythonw()), MT_ARGS=f'"{ROOT / "run.pyw"}"',
               MT_DIR=str(ROOT), MT_ICON=f'{icon},0')
    subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', script], env=env, check=True,
                   capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    return link


# ---------- Mac ----------

BUNDLE_ID = 'local.audio-multitool'
MAC_ICON = ROOT / 'assets' / 'mac-icon'        # ready made (packager/mac_icon.py)
LOG_FILE = Path.home() / 'Library' / 'Logs' / 'Audio Multitool.log'


def launcher_script(python: str) -> str:
    """The program inside the .app: starts the app with this Python and keeps its messages in a log file."""
    def quote(text):
        return shlex.quote(str(text))

    return ('#!/bin/sh\n'
            f'cd {quote(ROOT)} || exit 1\n'
            f'exec {quote(python)} {quote(ROOT / "run.pyw")} "$@" >> {quote(LOG_FILE)} 2>&1\n')


def create_mac(folder: Path) -> Path:
    from .fileassoc import document_types
    bundle = folder / 'Audio Multitool.app'
    if bundle.exists():
        shutil.rmtree(bundle)
    macos, resources = bundle / 'Contents' / 'MacOS', bundle / 'Contents' / 'Resources'
    macos.mkdir(parents=True)
    resources.mkdir()
    for name in ('AppIcon.icns', 'Assets.car'):         # for older macOS, and the layered one for macOS 26 and newer
        shutil.copyfile(MAC_ICON / name, resources / name)
    launcher = macos / 'AudioMultitool'
    launcher.write_bytes(launcher_script(sys.executable).encode())
    launcher.chmod(0o755)
    plist = {'CFBundleName': 'Audio Multitool', 'CFBundleDisplayName': 'Audio Multitool',
             'CFBundleIdentifier': BUNDLE_ID, 'CFBundleExecutable': 'AudioMultitool',
             'CFBundleIconFile': 'AppIcon', 'CFBundleIconName': 'AppIcon',
             'CFBundlePackageType': 'APPL', 'CFBundleVersion': '1',
             'NSHighResolutionCapable': True,
             # V5.1: offered in Finder's "Open with" for audio files (Viewer, rank Alternate: never takes a default)
             'CFBundleDocumentTypes': document_types()}
    (bundle / 'Contents' / 'Info.plist').write_bytes(plistlib.dumps(plist))
    return bundle


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog='python -m app.shortcut')
    parser.add_argument('--desktop', action='store_true', help='also put a shortcut on the Desktop')
    args = parser.parse_args(argv)
    if sys.platform == 'darwin':
        make, desktop = create_mac, Path.home() / 'Desktop'
    elif os.name == 'nt':
        make, desktop = create, None
    else:
        print('Shortcuts can only be made on Windows and Mac.')
        return 1
    print(f'created: {make(ROOT)}')
    if args.desktop:
        print(f'created: {make(desktop or desktop_folder())}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
