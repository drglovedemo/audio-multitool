"""What goes into the packaged app (V7.15): names, version, the app's modules, the Mac Info.plist and the Windows
version details. Plain Python, read by ``audio_multitool.spec`` and ``build.py`` and checked by
``tests/test_packaging.py``. How to build: docs/packaging.md.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = 'Audio Multitool'
# Not the source version's 'local.audio-multitool' (app/shortcut.py): macOS keeps permissions and "Open with" per bundle
# id, so the two copies must not be taken for each other.
BUNDLE_ID = 'local.audio-multitool.packaged'
BUILD = ROOT / 'build'                    # PyInstaller's work folder, icons, version file (not in git)
DIST = ROOT / 'dist'                      # the finished app (not in git)
ICONS = BUILD / 'icons'
PACKAGES = ('app', 'core', 'tools')
# Never needed by the app; left out even if a library mentions them.
EXCLUDES = ['tkinter', '_tkinter', 'pytest', '_pytest', 'pytestqt', 'packager', 'perf', 'design', 'conftest']


# Licence texts shipped inside the app (GPL: the licence travels with every copy); checked by tests/test_packaging.py.
LICENCE_FILES = ('LICENSE', 'THIRD-PARTY-NOTICES.md')


FONTS = ROOT / 'assets' / 'fonts'           # the app's own fonts and their OFL licences (core/fonts.py, v.8.5.0)
ICONS_FOLDER = ROOT / 'assets' / 'icons'    # image files the style sheet needs (core/theme.py ICON_FOLDER)


def licence_datas() -> list[tuple[str, str]]:
    """PyInstaller ``datas`` entries: (file, folder inside the app). The licence files, then the fonts with their
    licences (core/fonts.py finds them at ``assets/fonts`` beside the app's code)."""
    return [(str(ROOT / name), '.') for name in LICENCE_FILES] + font_datas()


def font_datas() -> list[tuple[str, str]]:
    """The fonts with their licences, and the drop-down boxes' arrow images (``core.theme.ICON_FOLDER``)."""
    return [(str(path), 'assets/fonts') for path in sorted(FONTS.iterdir()) if path.suffix in ('.ttf', '.txt')] + \
           [(str(path), 'assets/icons') for path in sorted(ICONS_FOLDER.glob('*.svg'))]


def version() -> str:
    """``core.__version__``, read from the file (nothing of the app is imported)."""
    text = (ROOT / 'core' / '__init__.py').read_text(encoding='utf-8')
    return re.search(r'__version__\s*=\s*["\']([^"\']+)', text).group(1)


def version_numbers(text: str | None = None) -> tuple[int, int, int, int]:
    """Windows wants four numbers. Semver (from 8.0.0): 8.1.2 → (8, 1, 2, 0). The old scheme counted in hundredths
    (7.05, 7.1, 7.75), so 7.05 → (7, 5, 0, 0) and 7.1 → (7, 10, 0, 0): later versions always get larger numbers."""
    text = text or version()
    parts = text.split('.')
    if len(parts) == 3:
        return int(parts[0]), int(parts[1]), int(parts[2]), 0
    major, _, minor = text.partition('.')
    return int(major), int((minor + '00')[:2]) if minor else 0, 0, 0


def app_modules() -> list[str]:
    """Every module of the app, from the source files: PyInstaller is told about all of them, because tools are found
    by name at run time (``app/registry.py``) and some parts are imported only when used. Tests and ``__main__`` (the
    command lines) are left out. ``app/startcheck.py`` finds the same list inside a build."""
    names = set()
    for package in PACKAGES:
        for path in (ROOT / package).rglob('*.py'):
            parts = path.relative_to(ROOT).with_suffix('').parts
            if 'tests' in parts or '__pycache__' in parts or parts[-1] == '__main__':
                continue
            names.add('.'.join(parts[:-1] if parts[-1] == '__init__' else parts))
    return sorted(names)


def info_plist() -> dict:
    """The Mac app's Info.plist entries (PyInstaller adds the rest): version, and the audio types for "Open with"."""
    import sys
    sys.path.insert(0, str(ROOT))
    from app.fileassoc import document_types
    return {'CFBundleName': NAME, 'CFBundleDisplayName': NAME, 'CFBundleShortVersionString': version(),
            'CFBundleVersion': version(), 'NSHighResolutionCapable': True,
            'LSApplicationCategoryType': 'public.app-category.music', 'CFBundleDocumentTypes': document_types()}


def windows_version_text() -> str:
    """PyInstaller's version-file text: Windows shows "Audio Multitool" (not the file name) in Task Manager, Startup
    apps and "Open with", and the version in the program's Properties."""
    numbers, text = version_numbers(), version()
    strings = {'CompanyName': '', 'FileDescription': NAME, 'FileVersion': text, 'InternalName': NAME,
               'OriginalFilename': f'{NAME}.exe', 'ProductName': NAME, 'ProductVersion': text}
    table = ', '.join(f'StringStruct({key!r}, {value!r})' for key, value in strings.items())
    return (f'VSVersionInfo(ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3f, flags=0x0, '
            f'OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)), kids=['
            f"StringFileInfo([StringTable('040904B0', [{table}])]), "
            f"VarFileInfo([VarStruct('Translation', [1033, 1200])])])\n")


def mac_archive() -> Path:
    """The zip GitHub offers for the Mac (made with ``ditto``, which keeps the app's links and signature)."""
    return DIST / f'Audio-Multitool-{version()}-mac.zip'
