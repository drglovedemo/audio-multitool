"""What goes into the packaged app (V7.15): names, version, the app's modules, the Mac Info.plist and the Windows
version details. Plain Python, read by ``audio_multitool.spec`` and ``build.py`` and checked by
``tests/test_packaging.py``. How to build: docs/packaging.md.
"""
from __future__ import annotations

import os
import re
import sys
from importlib import metadata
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
OLDEST_MAC = '14.4'                       # what Qt 6.12 is made for: on an older one macOS says so, instead of an app that does not open
# Never needed by the app; left out even if a library mentions them.
EXCLUDES = ['tkinter', '_tkinter', 'pytest', '_pytest', 'pytestqt', 'packager', 'perf', 'design', 'conftest']


# The packaged Windows program's own first step: hand a song to the running copy (app/handover.py), v.8.13.4.
FIRST_HOOK = ROOT / 'packager' / 'hooks' / 'first_hand_over.py'
# PyInstaller's preparations the app has no use for: this one is for programs that start themselves again as
# ``multiprocessing`` workers (and say so with ``freeze_support()``). The app uses threads and other programs instead.
NEEDLESS_HOOKS = ('pyi_rth_multiprocessing',)


# Licence texts shipped inside the app (GPL: the licence travels with every copy); checked by tests/test_packaging.py.
LICENCE_FILES = ('LICENSE', 'THIRD-PARTY-NOTICES.md')


# Libraries inside the packaged app whose own licence text must travel with it (BSD, GPL and Qt's terms all ask for it).
# Names as pip knows them. PyInstaller is the build tool, but its start-up program is in every build.
LICENCE_LIBRARIES = ('PySide6', 'PySide6_Essentials', 'PySide6_Addons', 'shiboken6', 'mutagen', 'numpy', 'scipy',
                     'pyinstaller')
# What counts as a licence text in a package's ``*.dist-info`` folder (anything inside ``licenses/`` counts too).
_LICENCE_NAME = re.compile(r'^(licen[cs]e|copying|notice|authors)', re.IGNORECASE)
_METADATA_FILES = ('METADATA',)    # names the package's licence in one line; small, so it goes along
# Qt's own packages: their wheels carry only Qt's commercial-licence placeholder (and the Mac ones may carry nothing).
# Qt is used under the GPL-3.0, whose text is LICENSE, so a licence file is optional there; METADATA (the licence
# expression) is still collected and checked.
QT_LIBRARIES = ('PySide6', 'PySide6_Essentials', 'PySide6_Addons', 'shiboken6')
PYTHON_LICENCE_FOLDER = 'licenses/python'


# Windows: files that come along because something could use them, and nothing in the app does (57 of 253 MB, v.9.2.0): a drawing engine for OpenGL without a
# graphics card, Qt's PDF, QML, Quick, on-screen keyboard and its own https (the app's goes through Python's), Qt's words in other languages than Spanish, and
# an OpenSSL of some other program on this computer that PyInstaller picked up for Qt's https. check.py starts the app without them.
NEEDLESS_FILES = re.compile(r'''PySide6/(?:opengl32sw\.dll|Qt6(?:OpenGL|Pdf|Qml\w*|Quick\w*|VirtualKeyboard\w*)\.dll
                                |plugins/(?:imageformats/qpdf\.dll|platforminputcontexts/.*|platforms/qdirect2d\.dll|tls/.*)
                                |translations/(?!qtbase_es\.qm).*)
                            |lib(?:crypto|ssl)-3-x64\.dll''', re.IGNORECASE | re.VERBOSE)


def needed_files(entries: list, windows: bool = os.name == 'nt') -> list:
    """PyInstaller's list of files (name inside the app, source, kind) without ``NEEDLESS_FILES``. A Mac app keeps everything: nothing was measured there."""
    return [entry for entry in entries if not (windows and NEEDLESS_FILES.fullmatch(entry[0].replace('\\', '/')))]


class LicenceMissing(RuntimeError):
    """A library's licence text cannot be found: the build must stop rather than ship a download without it."""


FONTS = ROOT / 'assets' / 'fonts'           # the app's own fonts and their OFL licences (core/fonts.py, v.8.5.0)
MAC_ICON = ROOT / 'assets' / 'mac-icon'      # the Mac app's icon, ready made (packager/mac_icon.py)
ICONS_FOLDER = ROOT / 'assets' / 'icons'    # image files the style sheet needs (core/theme.py ICON_FOLDER)


def licence_datas() -> list[tuple[str, str]]:
    """PyInstaller ``datas`` entries: (file, folder inside the app). The licence files, then the fonts with their
    licences (core/fonts.py finds them at ``assets/fonts`` beside the app's code)."""
    return [(str(ROOT / name), '.') for name in LICENCE_FILES] + font_datas()


def library_licence_datas(names: tuple[str, ...] = LICENCE_LIBRARIES) -> list[tuple[str, str]]:
    """PyInstaller ``datas`` entries for each library's ``*.dist-info`` licence files (and its METADATA), placed in the
    same ``<name>-<version>.dist-info`` folder inside the app, plus Python's own licence. Raises ``LicenceMissing`` when a
    library is not installed or carries no licence file: a download must never lack one (v.8.5.1, audit N1)."""
    datas: list[tuple[str, str]] = []
    for name in names:
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            raise LicenceMissing(f'{name} is not installed, so its licence text cannot be packaged.') from None
        found = False
        for entry in dist.files or []:
            parts = entry.parts
            if not parts[0].endswith('.dist-info') or len(parts) < 2:
                continue
            is_licence = parts[1] == 'licenses' or (len(parts) == 2 and bool(_LICENCE_NAME.match(entry.name)))
            if not (is_licence or (len(parts) == 2 and entry.name in _METADATA_FILES)):
                continue
            found = found or is_licence
            datas.append((str(dist.locate_file(entry)), entry.parent.as_posix()))
        if not found and name not in QT_LIBRARIES:
            have = sorted(entry.as_posix() for entry in dist.files or [] if entry.parts[0].endswith('.dist-info'))
            raise LicenceMissing(f'{name} {dist.version} carries no licence file in its dist-info folder '
                                 f'(it has: {", ".join(have[:12])}).')
    return datas + [python_licence_data()]


def python_licence_file() -> Path:
    """Python's own licence text, found where Python's ``license()`` looks: next to the standard library or one folder
    above it (Windows: the install folder; Mac and Linux builds: the library folder)."""
    library = Path(os.__file__).resolve().parent
    for folder in (library.parent, library, Path(sys.base_prefix)):
        for name in ('LICENSE.txt', 'LICENSE', 'license.txt'):
            if (folder / name).is_file():
                return folder / name
    raise LicenceMissing(f'Python\'s own licence text was not found beside its standard library ({library}).')


def python_licence_data() -> tuple[str, str]:
    return str(python_licence_file()), PYTHON_LICENCE_FOLDER


def built_licence_problems(folder: Path) -> list[str]:
    """What is missing from a finished build's data folder (Windows: ``_internal``; Mac: ``Contents/Resources``): the
    app's own licence files, each library's ``*.dist-info`` licence text and Python's. Empty when all is there.
    ``packager/build.py`` stops the build on any entry."""
    missing = [name for name in LICENCE_FILES if not (folder / name).is_file()]
    if not (folder / PYTHON_LICENCE_FOLDER).is_dir() or not any((folder / PYTHON_LICENCE_FOLDER).iterdir()):
        missing.append(f'{PYTHON_LICENCE_FOLDER}/ (Python\'s licence)')
    for name in LICENCE_LIBRARIES:
        key = re.sub(r'[-_.]+', '_', name).lower()
        infos = [d for d in folder.glob('*.dist-info') if re.sub(r'[-_.]+', '_', d.name).lower().startswith(key + '_')
                 and d.name[len(name) + 1:len(name) + 2].isdigit()]
        if name in QT_LIBRARIES:          # a licence file is optional here, but the folder (METADATA) must be there
            if not any((d / 'METADATA').is_file() for d in infos):
                missing.append(f'{name} (no *.dist-info folder)')
        elif not any(f.is_file() and (_LICENCE_NAME.match(f.name) or 'licenses' in f.relative_to(d).parts)
                     for d in infos for f in d.rglob('*')):
            missing.append(f'{name} (no licence text in its *.dist-info folder)')
    return missing


def font_datas() -> list[tuple[str, str]]:
    """The fonts with their licences, and the drop-down boxes' arrow images (``core.theme.ICON_FOLDER``)."""
    return [(str(path), 'assets/fonts') for path in sorted(FONTS.iterdir()) if path.suffix in ('.ttf', '.txt')] + \
           [(str(path), 'assets/fonts/skins') for path in sorted((FONTS / 'skins').iterdir())] + \
           [(str(path), 'assets/skins') for path in sorted((ROOT / 'assets' / 'skins').iterdir())] + \
           [(str(path), 'assets/icons') for path in sorted(ICONS_FOLDER.glob('*.svg'))]


def mac_icon_datas(mac: bool | None = None) -> list[tuple[str, str]]:
    """The layered icon for macOS 26 and newer, beside Info.plist's ``CFBundleIconName`` (made by packager/mac_icon.py). In the
    bundle before it is signed."""
    import sys
    return [(str(MAC_ICON / 'Assets.car'), '.')] if (sys.platform == 'darwin' if mac is None else mac) else []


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


def first_hooks(windows: bool = os.name == 'nt') -> list[str]:
    """Scripts of our own that run before PyInstaller's (v.8.13.4). Windows only: a Mac opens songs in the running copy
    itself, without starting a second one."""
    return [str(FIRST_HOOK)] if windows else []


def needed_scripts(scripts: list[tuple], windows: bool = os.name == 'nt') -> list[tuple]:
    """The start-up scripts PyInstaller found, without ``NEEDLESS_HOOKS`` (v.8.13.4, Windows only: not timed on a Mac)."""
    return [entry for entry in scripts if not (windows and entry[0] in NEEDLESS_HOOKS)]


def info_plist() -> dict:
    """The Mac app's Info.plist entries (PyInstaller adds the rest): version, and the audio types for "Open with"."""
    import sys
    sys.path.insert(0, str(ROOT))
    from app.fileassoc import document_types
    return {'CFBundleName': NAME, 'CFBundleDisplayName': NAME, 'CFBundleShortVersionString': version(),
            'CFBundleVersion': version(), 'LSMinimumSystemVersion': OLDEST_MAC, 'NSHighResolutionCapable': True, 'CFBundleIconName': 'AppIcon',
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
    """The Mac's zip for the release (made with ``ditto``, which keeps the app's links and signature)."""
    return DIST / f'Audio-Multitool-{version()}-mac.zip'
