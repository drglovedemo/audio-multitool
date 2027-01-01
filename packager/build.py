"""Build the packaged app with PyInstaller (V7.15). On Windows packager/windows_build.py runs this,
on a Mac .github/workflows/mac.yml or packager/mac_build.py; see docs/packaging.md.

    python packager/build.py            (with packager/requirements-build.txt installed)

Windows: dist/Audio Multitool/ (Audio Multitool.exe and its _internal folder). Mac: dist/Audio Multitool.app plus a zip
of it. Then the build is started once with its start-up check (packager/check.py). Everything it writes stays in the
project's build/ and dist/ folders (not in git); your settings and files are not touched.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.moving import files  # noqa: E402
from packager import check, recipe  # noqa: E402

IS_MAC = sys.platform == 'darwin'


def make_icon() -> Path:
    """The Windows app's icon, drawn by the app's own code (core/theme.py). The Mac's is ready made (packager/mac_icon.py)."""
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtGui import QGuiApplication
    from core.theme import save_ico
    _app = QGuiApplication.instance() or QGuiApplication(['build'])
    recipe.ICONS.mkdir(parents=True, exist_ok=True)
    path = recipe.ICONS / 'app.ico'
    if not save_ico(path):
        raise SystemExit(f'Could not make the icon {path}')
    return path


def run(args: list[str]) -> None:
    print('>', ' '.join(args), flush=True)
    subprocess.run(args, check=True, cwd=recipe.ROOT, stdout=sys.stdout, stderr=sys.stderr,         # (without a window its words get lost)
                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def main() -> int:
    sys.path.insert(0, str(recipe.ROOT))
    print(f'Building {recipe.NAME} {recipe.version()} with Python {sys.version.split()[0]}', flush=True)
    if not IS_MAC:
        make_icon()
        (recipe.BUILD / 'version.txt').write_bytes(recipe.windows_version_text().encode())
    run([sys.executable, '-m', 'PyInstaller', str(recipe.ROOT / 'packager' / 'audio_multitool.spec'), '--noconfirm',
         '--clean', '--distpath', str(recipe.DIST), '--workpath', str(recipe.BUILD / 'pyinstaller')])
    if IS_MAC:
        app = recipe.DIST / f'{recipe.NAME}.app'
        run(['codesign', '--verify', '--deep', '--strict', '--verbose=2', str(app)])   # ad-hoc signature is whole
        if missing := [name for name in ('Assets.car', 'AppIcon.icns') if not (app / 'Contents' / 'Resources' / name).is_file()]:
            print('The app has no ' + ' and '.join(missing) + ': its icon would be missing.')
            return 1
        archive = recipe.mac_archive()
        archive.unlink(missing_ok=True)
        run(['ditto', '-c', '-k', '--sequesterRsrc', '--keepParent', str(app), str(archive)])
        built = app
    else:
        built = recipe.DIST / recipe.NAME / f'{recipe.NAME}.exe'
    data = app / 'Contents' / 'Resources' if IS_MAC else recipe.DIST / recipe.NAME / '_internal'
    missing = recipe.built_licence_problems(data)
    if missing:       # a download without the libraries' licence texts must not go out (audit N1)
        print('The build is missing licence files:\n  ' + '\n  '.join(missing), flush=True)
        return 1
    print('Licence files: all there.', flush=True)
    if not IS_MAC:                                      # what is the app's own, for the move to Programs (a Mac app's signature says the same)
        files.write_list(recipe.DIST / recipe.NAME, recipe.version())
    print('Checking that the build starts and has everything...', flush=True)
    return check.main([str(built), '--times', '3'])


if __name__ == '__main__':
    sys.exit(main())
