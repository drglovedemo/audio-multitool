"""Locked versions, the one Python version, and the packaged app (V7.15): everything that can be checked without
building it. Every build checks itself (packager/build.py runs packager/check.py on it)."""
import subprocess
import sys
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

from app import autostart, fileassoc, launch, selftest, shortcut, startcheck
from app.settings_page import SettingsPage
from app.window import MainWindow
from core import __version__, settings, system
from core.errors import MultitoolError
from packager import check, recipe

ROOT = recipe.ROOT
PIN = (ROOT / '.python-version').read_text(encoding='utf-8').strip()
WORKFLOWS = ROOT / '.github' / 'workflows'


def requirement_lines(path: Path) -> list[str]:
    return [line.split('#')[0].strip() for line in path.read_text(encoding='utf-8').splitlines()
            if line.split('#')[0].strip()]


# ----- locked versions and the Python version -----
def test_every_needed_package_is_locked_at_a_version_that_fits():
    locked = {canonicalize_name(r.name): r for r in map(Requirement, requirement_lines(ROOT / 'requirements-lock.txt'))}
    for line in requirement_lines(ROOT / 'requirements.txt'):
        need = Requirement(line)
        pin = locked[canonicalize_name(need.name)]
        (exact,) = pin.specifier
        assert need.specifier.contains(Version(exact.version)), (need, pin)


def test_the_lock_pins_exact_versions_only():
    for line in requirement_lines(ROOT / 'requirements-lock.txt'):
        (exact,) = Requirement(line).specifier
        assert exact.operator == '==', line


def test_the_build_tools_add_pinned_versions_to_the_lock():
    lines = requirement_lines(ROOT / 'packager' / 'requirements-build.txt')
    assert lines[0] == '-r ../requirements-lock.txt'
    for line in lines[1:]:
        (exact,) = Requirement(line).specifier
        assert exact.operator == '==', line
    assert any(line.startswith('pyinstaller==') for line in lines)


def test_one_python_version_for_the_pc_the_mac_and_github():
    assert PIN.count('.') == 1 and all(part.isdigit() for part in PIN.split('.'))
    text = (WORKFLOWS / 'mac.yml').read_text(encoding='utf-8')
    assert "python-version-file: '.python-version'" in text and "python-version: '" not in text
    assert 'pip install -r packager/requirements-build.txt' in text
    assert f'Python {PIN}' in (ROOT / 'requirements-lock.txt').read_text(encoding='utf-8')
    assert f'Python {PIN}' in (ROOT / 'docs' / 'from-source.md').read_text(encoding='utf-8')


# ----- what goes into the build -----
def test_the_build_includes_every_part_of_the_app_but_no_tests():
    modules = recipe.app_modules()
    for tool in ('analyzer', 'converter', 'downloader', 'library', 'player'):
        assert {f'tools.{tool}', f'tools.{tool}.tool', f'tools.{tool}.ui', f'tools.{tool}.logic'} <= set(modules)
    assert {'tools.analyzer.dsp', 'core.sound.eq', 'app.launch', 'app.startcheck', 'core.safety'} <= set(modules)
    assert not [m for m in modules if '.tests' in m or m.endswith('__main__')]


def test_the_windows_build_hands_songs_over_before_pyinstallers_own_preparations():
    """v.8.13.4: those load Qt, which a second copy that only passes a song on does not need."""
    [hook] = recipe.first_hooks(windows=True)
    assert Path(hook).is_file() and recipe.first_hooks(windows=False) == []
    found = [(name, 'x.py', 'PYSOURCE') for name in ('first_hand_over', 'pyi_rth_pyside6', 'pyi_rth_multiprocessing', 'run')]
    assert [name for name, *_ in recipe.needed_scripts(found, windows=True)] == ['first_hand_over', 'pyi_rth_pyside6', 'run']
    assert recipe.needed_scripts(found, windows=False) == found
    spec = (recipe.ROOT / 'packager' / 'audio_multitool.spec').read_text('utf-8')
    assert 'runtime_hooks=recipe.first_hooks()' in spec and 'recipe.needed_scripts(a.scripts)' in spec


def test_the_app_starts_no_multiprocessing_workers():
    """Why ``recipe.NEEDLESS_HOOKS`` may leave PyInstaller's preparation for them out."""
    for package in recipe.PACKAGES:
        for path in (recipe.ROOT / package).rglob('*.py'):
            if 'tests' not in path.parts:
                text = path.read_text('utf-8')
                assert 'import multiprocessing' not in text and 'from multiprocessing' not in text, path
                assert 'ProcessPoolExecutor' not in text, path


def test_the_version_comes_from_the_app():
    assert recipe.version() == __version__
    assert recipe.version_numbers('7.05') == (7, 5, 0, 0)
    assert recipe.version_numbers('7.1') == (7, 10, 0, 0)            # later versions get larger numbers
    assert recipe.version_numbers('7.15') == (7, 15, 0, 0)
    assert recipe.version_numbers('8.0.0') == (8, 0, 0, 0) and recipe.version_numbers('8.2.1') == (8, 2, 1, 0)
    assert recipe.version_numbers('8') == (8, 0, 0, 0)
    text = recipe.windows_version_text()
    assert f"'FileVersion', '{__version__}'" in text and "'FileDescription', 'Audio Multitool'" in text


def test_the_mac_app_offers_itself_for_audio_files_under_its_own_name():
    plist = recipe.info_plist()
    assert plist['LSMinimumSystemVersion'] == '14.4'        # (Qt's own: raise it with Qt, and in README.md and docs/platforms.md)
    assert plist['CFBundleShortVersionString'] == __version__
    assert plist['CFBundleDocumentTypes'] == fileassoc.document_types()
    assert recipe.BUNDLE_ID != shortcut.BUNDLE_ID          # never taken for the source version's .app


# ----- a packaged copy -----
EXE = Path(r'C:\Apps\Audio Multitool\Audio Multitool.exe')


@pytest.fixture
def packaged(monkeypatch):
    """Pretend to be a packaged Windows build (PyInstaller sets sys.frozen; sys.executable is the app's program)."""
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    monkeypatch.setattr(sys, 'executable', str(EXE))
    return EXE


def test_the_source_version_is_not_packaged():
    assert not launch.packaged()
    program, script = launch.program()
    assert script == ROOT / 'run.pyw' and 'python' in program.name.lower()
    assert launch.mac_bundle() is None


def test_start_with_windows_starts_the_packaged_program(packaged, fake_run_registry):
    autostart.turn_on()
    assert fake_run_registry.get(autostart.RUN_KEY, autostart.NAME) == rf'"{EXE}" --background'
    assert autostart.state() == 'on'
    fake_run_registry.values[(autostart.RUN_KEY, autostart.NAME)] = r'"C:\p\pythonw.exe" "C:\p\run.pyw" --background'
    assert autostart.state() == 'moved'                 # set up by the source version: turning it on again fixes it


def test_open_with_uses_the_packaged_program_and_its_icon(packaged, monkeypatch):
    monkeypatch.setattr(shortcut, 'write_icon', lambda: pytest.fail('a packaged copy has its icon built in'))
    program, script, icon = fileassoc.windows_paths()
    assert (program, script, icon) == (EXE, None, EXE)
    values = {(v.key, v.name): v.data for v in fileassoc.windows_values(program, script, icon)}
    prog = r'Software\Classes\AudioMultitool.AudioFile.1'
    assert values[(prog + r'\shell\open\command', '')] == rf'"{EXE}" "%1"'
    assert values[(prog + r'\DefaultIcon', '')] == f'{EXE},0'

    class Registry:
        command = None

        def get(self, key, name):
            return self.command
    registry = Registry()
    assert fileassoc.windows_state(registry) == 'off'
    registry.command = rf'"{EXE}" "%1"'
    assert fileassoc.windows_state(registry) == 'on'
    registry.command = r'"C:\p\pythonw.exe" "C:\p\run.pyw" "%1"'
    assert fileassoc.windows_state(registry) == 'moved'


def test_a_packaged_mac_app_registers_itself(monkeypatch):
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    monkeypatch.setattr(sys, 'executable', '/Applications/Audio Multitool.app/Contents/MacOS/Audio Multitool')
    monkeypatch.setattr(shortcut, 'create_mac', lambda folder: pytest.fail('a packaged app makes no second .app'))
    bundle = Path('/Applications/Audio Multitool.app')
    assert launch.mac_bundle() == bundle
    ran = []
    import subprocess
    assert fileassoc.set_up_mac(run=lambda args, **k: ran.append(args) or
                                subprocess.CompletedProcess(args, 0, '', '')) == bundle
    assert ran == [fileassoc.lsregister_command(bundle)]
    monkeypatch.setattr(sys, 'executable', '/usr/local/bin/audio-multitool')      # not inside an .app
    assert launch.mac_bundle() is None


def test_run_tests_is_off_in_a_packaged_copy(qtbot, packaged, monkeypatch):
    monkeypatch.setattr(fileassoc, 'windows_state', lambda *a, **k: 'off')   # never reads the real registry here
    window = MainWindow()
    qtbot.addWidget(window)
    page = window.findChild(SettingsPage)
    assert not page.test_button.isEnabled() and not page.test_suite.isEnabled()
    assert page.test_result.text() == selftest.texts.TESTS_PACKAGED
    with pytest.raises(MultitoolError):
        selftest.run(None, 'All tools')


def test_settings_stay_in_the_same_place_when_packaged(packaged, monkeypatch):
    monkeypatch.delenv('AUDIO_MULTITOOL_CONFIG', raising=False)
    assert settings.config_path() == system.app_data_dir('Audio Multitool') / 'settings.json'
    assert EXE.parent not in settings.config_path().parents


# ----- the start-up check (packager/check.py starts each build with it) -----
def test_the_start_check_finds_every_part_of_the_app(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    data = startcheck.report(window)
    assert check.problems(data) == []
    assert data['tools'] == ['analyzer', 'converter', 'downloader', 'library', 'player'] and not data['packaged']


def test_the_source_version_passes_the_start_check():
    data, seconds = check.run_once(check.command(None))
    assert check.problems(data) == [] and 0 < seconds < check.TIMEOUT_S


def test_a_build_without_a_font_or_with_another_picture_does_not_pass(tmp_path):
    """The app starts without them, so the start-up check alone says nothing."""
    assets, built = tmp_path / 'assets', tmp_path / 'app' / '_internal'
    for name in ('fonts/a.ttf', 'skins/new/b.png', 'mac-icon/c.icns'):
        (assets / name).parent.mkdir(parents=True, exist_ok=True)
        (assets / name).write_bytes(b'made')
    (built / 'assets' / 'fonts').mkdir(parents=True)
    (built / 'assets' / 'fonts' / 'a.ttf').write_bytes(b'made')
    assert check.data_folder(tmp_path / 'app' / 'a.exe') == built
    assert check.data_folder(tmp_path / 'a.app') == tmp_path / 'a.app' / 'Contents' / 'Resources'
    [said] = check.file_problems(built, assets)
    assert said.endswith(': assets/skins/new/b.png')
    (built / 'assets' / 'skins' / 'new').mkdir(parents=True)
    (built / 'assets' / 'skins' / 'new' / 'b.png').write_bytes(b'made')
    assert check.file_problems(built, assets) == []
    (built / 'assets' / 'fonts' / 'a.ttf').write_bytes(b'half')
    assert 'assets/fonts/a.ttf' in check.file_problems(built, assets)[0]


@pytest.mark.parametrize('program, place, name', [('app/a.exe', 'app/_internal/PySide6/plugins', '{}.dll'),
                                                  ('a.app', 'a.app/Contents/Frameworks/PySide6/Qt/plugins', 'lib{}.dylib')])
def test_a_build_without_qts_pictures_does_not_pass(tmp_path, program, place, name):
    (tmp_path / place).mkdir(parents=True)
    for part in ('qjpeg', 'qwebp', 'qsvg'):
        (tmp_path / place / name.format(part)).write_bytes(b'')
    (tmp_path / place / 'qtbase_es.qm').write_bytes(b'')
    assert check.qt_problems(tmp_path / program) == []
    (tmp_path / place / name.format('qjpeg')).unlink()
    assert check.qt_problems(tmp_path / program) == ['a part of Qt is missing: qjpeg, for covers (JPEG)']


def test_everything_in_assets_is_meant_for_the_build(tmp_path):
    """A new folder or kind of file there that the recipe does not take along is found here, before anybody builds."""
    for source, folder in recipe.font_datas():
        (tmp_path / folder).mkdir(parents=True, exist_ok=True)
        (tmp_path / folder / Path(source).name).write_bytes(Path(source).read_bytes())
    assert check.file_problems(tmp_path) == []


def test_a_build_with_an_old_python_or_without_sound_does_not_pass():
    data = {'python': PIN + '.1', 'work': {'sound_outputs': 2}}
    assert check.packaged_problems(data, 2) == [] and check.packaged_problems(data, 0) == []
    assert 'instead of ' + PIN in check.packaged_problems(data | {'python': '3.1.9'}, 2)[0]
    assert 'silent' in check.packaged_problems(data | {'work': {'sound_outputs': 0}}, 2)[0]
    assert check.packaged_problems(data | {'work': {'sound_outputs': 0}}, 0) == []              # a computer without any (a rented Mac)


def test_the_licence_files_exist_and_go_into_the_packaged_app():
    """GPL: the licence text travels with every copy. LICENSE is GPL-3.0 (mutagen is GPL-2.0-or-later, which fits)."""
    from packager import recipe
    for name in recipe.LICENCE_FILES:
        assert (recipe.ROOT / name).is_file(), name
    text = (recipe.ROOT / 'LICENSE').read_text(encoding='utf-8')
    assert 'GNU GENERAL PUBLIC LICENSE' in text and 'Version 3, 29 June 2007' in text
    datas = recipe.licence_datas()
    assert [Path(source).name for source, folder in datas if folder == '.'] == list(recipe.LICENCE_FILES)
    assert 'GPL-3.0' in (recipe.ROOT / 'THIRD-PARTY-NOTICES.md').read_text(encoding='utf-8')
    assert 'datas=recipe.licence_datas()' in (recipe.ROOT / 'packager' / 'audio_multitool.spec').read_text('utf-8')


def test_the_fonts_and_their_licences_go_into_the_packaged_app():
    """v.8.5.0: the app's own fonts (core/fonts.py) ship beside its code, each family with its OFL licence."""
    from packager import recipe
    from core import fonts
    shipped = {Path(source).name for source, folder in recipe.licence_datas() if folder == 'assets/fonts'}
    assert {path.name for path in fonts.FOLDER.glob('*.ttf')} <= shipped
    assert {'OFL-schibstedgrotesk.txt', 'OFL-doto.txt', 'OFL-redhatmono.txt'} <= shipped
    assert fonts.FOLDER == recipe.FONTS
    from core import theme
    arrows = {Path(source).name for source, folder in recipe.licence_datas() if folder == 'assets/icons'}
    dark_arrows = {'chevron-down-light.svg', 'chevron-down-light-disabled.svg'}
    assert arrows == {'chevron-down.svg', 'chevron-down-disabled.svg'} | dark_arrows
    dark_sheet = theme.build_qss(theme.DARK)
    assert all((recipe.ICONS_FOLDER / name).is_file() and name in (dark_sheet if name in dark_arrows else theme.QSS)
               for name in arrows)
    notices = (recipe.ROOT / 'THIRD-PARTY-NOTICES.md').read_text(encoding='utf-8')
    assert all(name in notices for name in ('Schibsted Grotesk', 'Doto', 'Red Hat Mono', 'Lucide'))


# ----- every shipped library's licence text (v.8.5.1, audit N1) -----
def test_every_library_the_app_needs_is_in_the_licence_list():
    """A library added to requirements.txt must get its licence text packaged (and a line in the notices)."""
    from packager import recipe
    listed = {canonicalize_name(name) for name in recipe.LICENCE_LIBRARIES}
    needed = {canonicalize_name(Requirement(line).name) for line in requirement_lines(ROOT / 'requirements.txt')}
    needed -= {'pytest', 'pytest-qt'}                                  # tests only, not in the app
    assert needed <= listed, needed - listed
    assert {'pyside6-essentials', 'pyside6-addons', 'shiboken6', 'pyinstaller'} <= listed   # what PySide6 pulls in
    notices = (ROOT / 'THIRD-PARTY-NOTICES.md').read_text(encoding='utf-8')
    assert all(word in notices for word in ('PySide6', 'mutagen', 'numpy', 'scipy', 'PyInstaller', 'dist-info'))
    spec = (ROOT / 'packager' / 'audio_multitool.spec').read_text(encoding='utf-8')
    assert 'recipe.library_licence_datas()' in spec
    assert 'built_licence_problems' in (ROOT / 'packager' / 'build.py').read_text(encoding='utf-8')


def test_the_recipe_collects_a_licence_text_for_every_installed_library():
    """PyInstaller itself is only on the build machine, so it is left out here; GitHub's Build run covers it."""
    from packager import recipe
    names = tuple(name for name in recipe.LICENCE_LIBRARIES if name != 'pyinstaller')
    datas = recipe.library_licence_datas(names)
    for name in names:
        key = canonicalize_name(name).replace('-', '_')
        mine = [(Path(src), dest) for src, dest in datas
                if dest.split('/')[0].lower().replace('-', '_').startswith(key + '_')
                and dest.split('/')[0].endswith('.dist-info')]
        wanted = ('METADATA',) if name in recipe.QT_LIBRARIES else ('licen', 'copying')   # Qt: GPL text is LICENSE
        assert any(src.is_file() and (src.name.startswith('METADATA') if name in recipe.QT_LIBRARIES
                                      else src.name.lower().startswith(wanted) or 'licenses' in dest)
                   for src, dest in mine), f'{name}: no licence text collected'
    assert all(Path(src).is_file() for src, dest in datas)
    assert 'Python Software Foundation' in Path(datas[-1][0]).read_text(encoding='utf-8', errors='replace')
    assert datas[-1][1] == recipe.PYTHON_LICENCE_FOLDER


def test_the_recipe_refuses_a_library_without_a_licence_text(monkeypatch):
    """The build must stop, not ship a download without the text."""
    from importlib import metadata
    from packager import recipe
    with pytest.raises(recipe.LicenceMissing, match='not installed'):
        recipe.library_licence_datas(('no-such-library-xyz',))

    class NoLicence:
        version = '1.0'
        files = [metadata.PackagePath('thing-1.0.dist-info/METADATA'), metadata.PackagePath('thing-1.0.dist-info/RECORD')]

        def locate_file(self, entry):
            return Path('nowhere') / entry
    monkeypatch.setattr(metadata, 'distribution', lambda name: NoLicence())
    with pytest.raises(recipe.LicenceMissing, match='no licence file'):
        recipe.library_licence_datas(('thing',))


def test_a_finished_build_is_checked_for_its_licence_files(tmp_path):
    """What ``packager/build.py`` runs on the built folder: the app's licence files, Python's, one per library."""
    from packager import recipe
    folder = tmp_path / 'data'
    assert len(recipe.built_licence_problems(folder)) == 2 + 1 + len(recipe.LICENCE_LIBRARIES)
    for name in recipe.LICENCE_FILES:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(b'x')
    (folder / recipe.PYTHON_LICENCE_FOLDER).mkdir(parents=True)
    (folder / recipe.PYTHON_LICENCE_FOLDER / 'LICENSE.txt').write_bytes(b'x')
    for name in recipe.LICENCE_LIBRARIES:
        info = folder / f'{name.lower()}-1.2.3.dist-info'
        (info / 'licenses').mkdir(parents=True)
        (info / 'licenses' / 'LICENSE').write_bytes(b'x')
        (info / 'METADATA').write_bytes(b'x')
    assert recipe.built_licence_problems(folder) == []
    for found in (folder / 'scipy-1.2.3.dist-info' / 'licenses' / 'LICENSE', ):
        found.unlink()
    assert [m.split(' ')[0] for m in recipe.built_licence_problems(folder)] == ['scipy']
    # PySide6's own folder is not taken for PySide6_Essentials' or the other way round
    (folder / 'scipy-1.2.3.dist-info' / 'licenses' / 'LICENSE').write_bytes(b'x')
    for gone in ('pyside6-1.2.3.dist-info', ):
        import shutil
        shutil.rmtree(folder / gone)
    assert [m.split(' ')[0] for m in recipe.built_licence_problems(folder)] == ['PySide6']
    # Qt's packages may carry no licence file (the Mac wheels): the GPL text in LICENSE covers them
    (folder / 'pyside6-1.2.3.dist-info').mkdir()
    (folder / 'pyside6-1.2.3.dist-info' / 'METADATA').write_bytes(b'x')
    assert recipe.built_licence_problems(folder) == []


@pytest.mark.parametrize('tool', ['build', 'windows_build'])
def test_what_a_step_of_the_build_says_is_seen(tool):
    """A program without a window of its own writes into that window unless it is handed this one's output: a failed build then said nothing of why."""
    step = [sys.executable, '-c', 'import sys; print("the reason"); print("more", file=sys.stderr)']
    call = f'run({step!r})' if tool == 'build' else f'run(*{step!r})'
    done = subprocess.run([sys.executable, '-c', f'from packager.{tool} import run; {call}'], cwd=recipe.ROOT, capture_output=True, text=True,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert done.returncode == 0 and 'the reason' in done.stdout and 'more' in done.stderr


def test_the_windows_app_leaves_out_what_nothing_in_it_uses():
    def left(*names, windows=True):
        return [entry[0] for entry in recipe.needed_files([(name, 'from', 'BINARY') for name in names], windows)]
    needless = ('PySide6\\opengl32sw.dll', 'PySide6/Qt6Pdf.dll', 'PySide6/Qt6QmlModels.dll', 'PySide6/Qt6Quick.dll', 'PySide6/plugins/tls/qopensslbackend.dll',
                'PySide6/plugins/imageformats/qpdf.dll', 'PySide6/translations/qtbase_de.qm', 'libcrypto-3-x64.dll')
    needed = ('PySide6/Qt6Core.dll', 'PySide6/Qt6Gui.dll', 'PySide6/Qt6Multimedia.dll', 'PySide6/Qt6Network.dll', 'PySide6/Qt6Svg.dll', 'PySide6/avcodec-62.dll',
              'PySide6/plugins/imageformats/qjpeg.dll', 'PySide6/plugins/platforms/qwindows.dll', 'PySide6/plugins/multimedia/ffmpegmediaplugin.dll',
              'PySide6/translations/qtbase_es.qm', 'libcrypto-3.dll', 'libssl-3.dll', 'assets/fonts/a.ttf')
    assert left(*needless) == [] and left(*needed) == list(needed)
    assert left(*needless, windows=False) == list(needless)
