"""The app's skins (v.8.9.0): core/skins, the live switch in core/theme.py and the picker in setup and Settings.
Hidden windows only."""
import json

import pytest
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QFileDialog, QTreeWidget, QTreeWidgetItem

from core import fonts, language, settings, skins, system, theme
from core.skinpicker import SkinPicker

MODES = ('light', 'dark')
OTHERS = [name for name in skins.NAMES if name != skins.DEFAULT]
# Words on what they lie on (4.5:1) and edges of controls (3:1): the pairs of test_dark_mode.py, then those where only a
# skin's own colours can go wrong
SKIN_CONTRAST = [
    ('text', 'background', 4.5), ('text', 'panel', 4.5), ('text', 'field', 4.5), ('text', 'surface', 4.5),
    ('muted', 'background', 4.5), ('muted', 'panel', 4.5), ('muted', 'surface', 4.5),
    ('faint', 'background', 4.5), ('faint', 'panel', 4.5), ('on_primary', 'primary', 4.5),
    ('on_primary', 'primary_hover', 4.5), ('text', 'selection', 4.5), ('text', 'changed', 4.5),
    ('text', 'changed_selected', 4.5), ('teal', 'background', 4.5), ('teal', 'panel', 4.5),
    ('danger', 'background', 4.5), ('danger', 'danger_tint', 4.5), ('warning', 'background', 4.5),
    ('warning', 'panel', 4.5), ('control_border', 'field', 3.0), ('control_border', 'background', 3.0),
    ('vfd_text', 'vfd_glass', 4.5), ('vfd_dim', 'vfd_glass', 4.5), ('vfd_alert', 'vfd_glass', 4.5),
    ('text', 'hover', 4.5), ('muted', 'hover', 4.5), ('text', 'pressed', 4.5), ('text', 'panel_hover', 4.5),
    ('key_ink', 'key_face', 4.5), ('key_arrow', 'key_face', 3.0), ('nav_ink', 'nav_active', 4.5),
    ('nav_arrow', 'nav_active', 3.0), ('faint', 'field', 4.5), ('warning', 'surface', 4.5), ('warning', 'selection', 4.5),
    ('danger', 'panel', 4.5), ('danger', 'selection', 4.5), ('teal', 'selection', 4.5), ('ok', 'panel', 4.5),
    ('ok', 'selection', 4.5), ('text', 'bar_fill', 4.5), ('text', 'menu_hover', 4.5), ('fader', 'background', 3.0),
    ('nav_text', 'nav_ground', 4.5), ('nav_text', 'nav_hover', 4.5), ('nav_quiet', 'nav_ground', 4.5),
    ('list_text', 'changed', 4.5), ('list_text', 'changed_selected', 4.5),
    *(('mark', ground, 3.0) for ground in ('panel', 'background', 'list_ground')), ('track', 'panel', 3.0),      # v.9.2.1
    *((words, ground, 4.5) for words in ('list_text', 'list_dim', 'playing')
      for ground in ('list_ground', 'stripe', 'selection'))]


def luminance(hex_colour: str) -> float:
    c = QColor(hex_colour)
    parts = [v / 255 for v in (c.red(), c.green(), c.blue())]
    parts = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in parts]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def ratio(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.fixture(autouse=True)
def back_to_the_default():
    yield
    theme.apply('light', skin=skins.DEFAULT)
    theme.plain()


@pytest.fixture
def window(qtbot, monkeypatch, app_look):
    from app.window import MainWindow
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(960, 600)
    win.show()
    qtbot.waitExposed(win)
    return win


@pytest.fixture
def app_look(qapp):
    from core.style import AppStyle
    old = qapp.style().name()
    qapp.setStyle(AppStyle())
    yield
    qapp.setStyle(old)


# ----- each skin -----

def test_every_skin_loads_and_has_its_words():
    assert [skin.key for skin in skins.available()] == list(skins.NAMES)
    for code in (language.ENGLISH, language.SPANISH):
        words = language.translation('core.texts', code) if code != language.ENGLISH else None
        names = words.SKIN_NAMES if words else language.english('core.texts')['SKIN_NAMES']
        notes = words.SKIN_NOTES if words else language.english('core.texts')['SKIN_NOTES']
        assert set(names) == set(notes) == set(skins.NAMES)


@pytest.mark.parametrize('mode', MODES)
@pytest.mark.parametrize('name', skins.NAMES)
def test_a_skin_has_every_colour_and_its_words_are_readable(name, mode):
    palette = skins.get(name).palette(mode)
    assert set(palette) == set(theme.LIGHT)
    assert all(QColor(colour).isValid() for colour in palette.values())
    weak = [(front, back, round(ratio(palette[front], palette[back]), 2), least) for front, back, least in SKIN_CONTRAST
            if ratio(palette[front], palette[back]) < least]
    assert weak == []


@pytest.mark.parametrize('mode', MODES)
@pytest.mark.parametrize('name', skins.NAMES)
def test_the_list_colours_of_a_skin_can_be_told_apart(name, mode):
    """A switch recolours list rows by looking up which role their colour had: two roles must not share one."""
    palette = skins.get(name).palette(mode)
    colours = [palette[role].lower() for role in theme.ITEM_ROLES]
    assert len(set(colours)) == len(colours)


@pytest.mark.parametrize('mode', MODES)
@pytest.mark.parametrize('name', OTHERS)
def test_coloured_icons_stand_out_from_what_they_lie_on(name, mode):
    skin = skins.get(name)
    palette = skin.palette(mode)
    for key, colour in skin.icon_colours(mode).items():
        assert colour == colour.lower() and len(colour) == 7, key       # core.icons compares them as text
        for ground in ('background', 'surface', 'panel', 'nav_active', 'key_face'):
            assert ratio(colour, palette[ground]) >= 3, (key, ground)


@pytest.mark.parametrize('name', OTHERS)
def test_a_skins_fonts_are_here_with_their_licence_and_give_the_families_it_names(name, qapp):
    skin = skins.get(name)
    assert all((fonts.SKIN_FOLDER / file).is_file() for file in skin.font_files)
    fonts.load_files(skin.font_files)
    families = set(QFontDatabase.families())
    assert {family for family in (skin.ui, skin.display, skin.mono, skin.name_font) if family} <= families
    licences = {path.name.removeprefix('OFL-').removesuffix('.txt') for path in fonts.SKIN_FOLDER.glob('OFL-*.txt')}
    assert {file.split('-')[0].lower() for file in skin.font_files} <= licences


def test_the_packaged_app_gets_the_skins_fonts_and_textures():
    from packager import recipe
    shipped = {(folder, source.replace('\\', '/').rsplit('/', 1)[-1]) for source, folder in recipe.licence_datas()}
    assert {('assets/fonts/skins', path.name) for path in fonts.SKIN_FOLDER.iterdir()} <= shipped
    textures = {f'{name}-{mode}.png' for name in ('brushed', 'riso', 'halftone', 'drag') for mode in MODES}
    assert {('assets/skins', name) for name in textures} <= shipped
    assert {f'core.skins.{name}' for name in skins.NAMES} <= set(recipe.app_modules())
    notices = (recipe.ROOT / 'THIRD-PARTY-NOTICES.md').read_text(encoding='utf-8')
    for family in ('Arimo', 'Bricolage Grotesque', 'Hanken Grotesk', 'IBM Plex', 'Noto Sans', 'Selawik', 'Silkscreen', 'Workbench'):
        assert family in notices


def test_a_faulty_or_missing_skin_falls_back_to_the_default(monkeypatch, qapp):
    def broken(name):
        raise ImportError('no such skin')
    monkeypatch.setattr(skins, '_loaded', {'silver': skins.get('silver')})
    monkeypatch.setattr(skins.importlib, 'import_module', broken)
    assert skins.get('mono').key == skins.DEFAULT
    assert [skin.key for skin in skins.available()] == [skins.DEFAULT]
    assert skins.get('banana').key == skins.get(None).key == skins.DEFAULT


# ----- the live switch -----

@pytest.mark.parametrize('name', OTHERS)
def test_going_to_a_skin_and_back_leaves_the_default_look_as_it_was(name, qapp):
    theme.apply('light', skin=skins.DEFAULT)
    before = qapp.styleSheet(), dict(theme.PALETTE), theme.RADIUS, qapp.font().family()
    theme.apply('dark', skin=name)
    assert theme.skin().key == name and theme.PALETTE == skins.get(name).palette('dark')
    assert qapp.styleSheet() != before[0] and qapp.font().family() == skins.get(name).ui
    theme.apply('light')                        # light/dark keeps the skin
    assert theme.skin().key == name
    theme.apply('light', skin=skins.DEFAULT)
    assert (qapp.styleSheet(), dict(theme.PALETTE), theme.RADIUS, qapp.font().family()) == before


def test_pixel_letters_only_get_sizes_on_their_grid(monkeypatch):
    monkeypatch.setitem(theme._state, 'skin', 'tracker')
    assert theme.scale_points('8.5pt 10pt 13pt 15pt 20pt', 1) == '12.0pt 12.0pt 12.0pt 24.0pt 24.0pt'
    assert theme.scale_points('10pt 20pt', 4 / 3) == '16.0pt 32.0pt'        # a Mac's points are smaller
    monkeypatch.setitem(theme._state, 'skin', 'jukebox')
    assert theme.scale_points('10pt', 1) == '9.5pt'


@pytest.mark.parametrize('name', OTHERS)
def test_list_rows_take_the_same_meaning_in_the_new_skin(name, qtbot):
    theme.apply('light', skin=skins.DEFAULT)
    tree = QTreeWidget()
    qtbot.addWidget(tree)
    tree.setColumnCount(1)
    for role in theme.ITEM_ROLES:
        item = QTreeWidgetItem(tree, [role])
        item.setForeground(0, QColor(theme.PALETTE[role]))
    for skin, mode in ((name, 'dark'), (skins.DEFAULT, 'light')):
        theme.apply(mode, skin=skin)
        for index, role in enumerate(theme.ITEM_ROLES):
            assert tree.topLevelItem(index).foreground(0).color().name() == theme.PALETTE[role], (skin, role)


@pytest.mark.gui
@pytest.mark.parametrize('name', OTHERS)
@pytest.mark.parametrize('code', [language.ENGLISH, language.SPANISH])
def test_every_page_fits_960_by_600_in_every_skin(qtbot, qapp, monkeypatch, app_look, isolated_settings, name, code):
    from app.window import MainWindow
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    isolated_settings.set(language.SETTING, code)
    language.use(code)
    theme.apply('dark', skin=name)
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(960, 600)
    win.show()
    qtbot.waitExposed(win)
    assert win.minimumSizeHint().width() <= 960 and win.width() == 960
    for tool in ('downloader', 'library', 'converter', 'analyzer', 'player', 'settings'):
        win.show_tool(tool)
        if tool == 'player':
            win.tool_widgets['player'].eq_panel.toggle_button.click()
        qtbot.wait(20)
        page = win.stack.currentWidget()
        cut = [f'{b.text()!r}: {b.width()} < {b.sizeHint().width()}' for b in page.findChildren(QAbstractButton)
               if b.isVisibleTo(page) and b.text().strip() and b.width() < b.sizeHint().width() - 2]
        assert cut == [], tool


# ----- the picker -----

def test_choosing_a_card_saves_the_skin_and_changes_the_app_at_once(qtbot, qapp, isolated_settings):
    theme.apply('light', skin=skins.DEFAULT)
    isolated_settings.set('appearance', 'dark')
    theme.apply('dark')
    picker, other = SkinPicker(isolated_settings), SkinPicker(isolated_settings)
    for widget in (picker, other):
        qtbot.addWidget(widget)
        widget.resize(540, 400)
        widget.show()
        qtbot.waitExposed(widget)
    assert picker.cards[skins.DEFAULT].isChecked()
    QTest.mouseClick(picker.cards['jukebox'], Qt.MouseButton.LeftButton)
    assert isolated_settings.get('skin') == 'jukebox' and theme.skin().key == 'jukebox' and theme.is_dark()
    assert picker.cards['jukebox'].isChecked() and other.cards['jukebox'].isChecked()     # both places agree
    assert sum(card.isChecked() for card in picker.cards.values()) == 1


def test_the_arrow_keys_choose_and_every_card_says_what_it_is(qtbot, qapp, isolated_settings):
    theme.apply('light', skin=skins.DEFAULT)
    picker = SkinPicker(isolated_settings)
    qtbot.addWidget(picker)
    picker.resize(540, 400)
    picker.show()
    qtbot.waitExposed(picker)
    first = picker.cards[skins.DEFAULT]
    first.setFocus()
    QTest.keyClick(first, Qt.Key.Key_Right)
    after = skins.NAMES[skins.NAMES.index(skins.DEFAULT) + 1]
    assert isolated_settings.get('skin') == after and picker.cards[after].isChecked()
    assert all(card.accessibleName() and card.accessibleDescription() for card in picker.cards.values())


@pytest.mark.parametrize('code', [language.ENGLISH, language.SPANISH])
def test_the_setup_windows_cards_show_their_whole_words(qtbot, qapp, app_look, isolated_settings, code):
    from core.jobs import JobManager
    from core.toolkit import Context
    from core.bus import Bus
    from core.safety import current_guard
    from app.setup import runner
    from app.setup.window import SetupWindow
    theme.apply('light', skin=skins.DEFAULT)
    language.use(code)
    setup = SetupWindow(runner.Installs(Context(isolated_settings, JobManager(), Bus(), print, current_guard)))
    qtbot.addWidget(setup)
    setup.begin(True)
    setup.show()
    qtbot.waitExposed(setup)
    setup.choose_language()
    for name in skins.NAMES:
        setup.skins.choose(name)
        qtbot.wait(20)
        for card in setup.skins.cards.values():
            assert card.height() >= card.heightForWidth(card.width()), (name, card.skin.key)
    setup.look_continue.click()
    assert setup.look_step is None and setup.programs_step.isVisible()


@pytest.mark.parametrize('name', skins.NAMES)
def test_every_skins_logo_can_be_read(name):
    ground, bars, dot = skins.get(name).logo
    assert ratio(bars, ground) >= 4.5
    assert ratio(dot, ground) >= 2.3        # only an ornament: gone at small sizes


def _ground(icon) -> str:
    return icon.pixmap(QSize(128, 128)).toImage().pixelColor(64, 20 if theme.system.IS_MAC else 8).name()


@pytest.mark.gui
def test_the_logo_follows_the_skin_everywhere_at_once(qapp, window, isolated_settings):
    from PySide6.QtWidgets import QLabel
    from app.tray import Tray
    tray = Tray(window)
    side = [w for w in window.findChildren(QLabel) if w.pixmap().size() == theme.app_icon().pixmap(26, 26).size()]
    try:
        for name in (*skins.NAMES, skins.DEFAULT):
            window.settings_page.skins.choose(name)
            ground = skins.get(name).logo[0]
            assert _ground(tray.icon.icon()) == ground
            if not system.IS_MAC:                   # (there the Dock keeps the app's own icon, v.8.32.0)
                assert _ground(window.windowIcon()) == _ground(qapp.windowIcon()) == ground
            wanted = theme.app_icon().pixmap(26, 26).toImage()
            assert any(w.pixmap().toImage() == wanted for w in side)
    finally:
        tray.remove()
        qapp.setQuitOnLastWindowClosed(True)


def test_the_icon_files_keep_the_brand_colours_in_every_skin(qapp, tmp_path):
    theme.apply('light', skin='silver')
    theme.save_ico(tmp_path / 'silver.ico')
    theme.apply('light', skin='pocket')
    theme.save_ico(tmp_path / 'pocket.ico')
    assert (tmp_path / 'silver.ico').read_bytes() == (tmp_path / 'pocket.ico').read_bytes()
    assert theme._draw_icon(64).pixelColor(32, 4).name() == skins.get('mono').logo[0] == theme.LOGO[0]


@pytest.mark.gui
def test_settings_has_the_picker_and_switches_the_open_window(qtbot, qapp, window, isolated_settings):
    window.settings_page.skins.choose('playlist')
    qapp.processEvents()
    assert isolated_settings.get('skin') == 'playlist'
    picture = window.grab().toImage()                        # one pixel could be a letter of the status bar's message
    row = [picture.pixelColor(x, 590).name() for x in range(300, picture.width() - 4, 3)]
    assert max(set(row), key=row.count) in (theme.PALETTE['vfd_glass'], theme.PALETTE['background'])
    window.settings_page.set_appearance('dark')             # Appearance keeps the skin
    assert theme.skin().key == 'playlist' and theme.is_dark()


def test_old_settings_start_with_the_default_skin_and_a_choice_is_kept(tmp_path):
    path = tmp_path / 'settings.json'
    path.write_text(json.dumps({'language': 'en'}), encoding='utf-8')
    loaded = settings.Settings(path)
    loaded.load()
    assert loaded.get('skin') == skins.DEFAULT
    loaded.set('skin', 'pocket')
    again = settings.Settings(path)
    again.load()
    assert again.get('skin') == 'pocket'


def test_only_the_skin_in_use_loads_its_fonts(qapp, isolated_settings, monkeypatch):
    """Start-up stays fast: Settings is built with the window, but the other skins' letters wait until it is looked at."""
    asked = []
    monkeypatch.setattr(fonts, 'load_files', lambda names: asked.extend(names))
    SkinPicker(isolated_settings).deleteLater()
    assert asked == []


def test_a_new_copy_begins_with_monochrome_and_people_keep_what_they_have(tmp_path):
    """v.8.42.0; it was Hi-fi silver."""
    import json

    from core.settings import Settings
    path = tmp_path / 'new' / 'settings.json'
    assert Settings(path).get('skin') == 'mono' and skins.NAMES[0] == 'mono'
    path.parent.mkdir()
    for saved, expected in (({'skin': 'silver'}, 'silver'), ({'skin': 'pocket'}, 'pocket'), ({'language': 'en'}, 'silver')):      # the last: from before v.8.9.0
        path.write_text(json.dumps(saved), 'utf-8')
        assert Settings(path).get('skin') == expected
