"""Create the 'Audio Multitool' shortcut (no console window, own icon).

    python -m app.shortcut            -> shortcut in this project folder
    python -m app.shortcut --desktop  -> also one on the Desktop
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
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
    candidate = Path(sys.executable).with_name('pythonw.exe')
    return candidate if candidate.is_file() else Path(sys.executable)


def desktop_folder() -> Path:
    """The real Desktop (it can be renamed, e.g. 'Escritorio', or moved by OneDrive)."""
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


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog='python -m app.shortcut')
    parser.add_argument('--desktop', action='store_true', help='also put a shortcut on the Desktop')
    args = parser.parse_args(argv)
    print(f'created: {create(ROOT)}')
    if args.desktop:
        desktop = desktop_folder()
        print(f'created: {create(desktop)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
