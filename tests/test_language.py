"""The app's language (v.8.4.0): English and Spanish (Mexico) texts, the setup window's language step, Settings →
Language and Restart now. Hidden or off-screen windows only.

The 960×600 layout in Spanish is checked in tests/test_layout.py (its page tests run in both languages).
"""
import importlib
import string
import sys
import types

import pytest
from PySide6.QtCore import QLocale
from PySide6.QtWidgets import QAbstractButton, QApplication, QFileDialog

from core import language, programs
from core.language import Plural

# Every texts module translated so far (docs/translation.md lists the ones still to come).
TEXT_MODULES = ['core.texts', 'app.texts', 'app.setup.texts', 'app.openwith.texts', 'app.moving.texts', 'app.update.texts', 'app.tour.texts',
                'tools.downloader.texts', 'tools.library.texts', 'tools.converter.texts',
                'tools.analyzer.texts', 'tools.player.texts', 'tools.player.mini_texts']

# Texts that are the same in both languages on purpose: names, symbols and numbers only.
SAME_IN_SPANISH = {
    *(f"tools.downloader.texts.VIDEO_FORMATS['{key}']" for key in ('mp4', 'mkv')),
    *(f"tools.downloader.texts.AUDIO_RULES['{key}']" for key in ('mp3', 'm4a', 'opus')),
    *(f"tools.downloader.texts.AUDIO_QUALITIES['{key}']" for key in ('320', '256', '192', '128')),
    "core.texts.TAGS_FIELD_NAMES['bpm']",
    'tools.player.texts.INFO_SIZE_VALUE',    # numbers, and bytes
    'tools.player.texts.INFO_KBPS',
    'tools.player.texts.INFO_MONO',
    "tools.player.texts.MINUTES",              # "34 min" and "1 h 12 min" are written the same
    "tools.player.texts.HOURS",
    "core.texts.SKIN_NAMES['playlist']",      # Playlist 98: a name
    "core.texts.SKIN_NAMES['tracker']",       # Tracker 87: a name
    'app.texts.GROUP_GENERAL',              # General, and two names
    'app.texts.GROUP_WINDOWS',
    'app.texts.GROUP_MAC',
    'core.texts.FINDER',                    # the Mac's file manager is called Finder in Spanish too
    'core.texts.MISSING_FILE',              # only the file's name in quotes
    "app.setup.texts.UNIT_NAMES['yt-dlp']",
    "app.setup.texts.UNIT_NAMES['deno']",
    'app.setup.texts.REASON_HTTP',          # "error 404" is Spanish too
    'app.update.texts.LOG_HELPER_LINE',     # only the helper's own line, indented
    'tools.downloader.texts.MODE_AUDIO',    # Audio and Video are the same words in Spanish
    'tools.downloader.texts.MODE_VIDEO',
    'tools.downloader.texts.YTDLP_SAYS',    # only the program's name and its own line
    'tools.library.texts.SKIP_REASON',      # only the name and the system's reason, in brackets
    'tools.analyzer.texts.SAVE_SHORT',      # CSV: the kind of file
    'tools.analyzer.texts.COUNT_SUFFIX',    # only the number, in brackets
    'core.texts.COVER_CROPPED_END',         # only the full stop
    'tools.converter.texts.STREAM_CHANNELS[1]',     # mono
    'tools.converter.texts.COUNT_SUFFIX',   # only a number in brackets
    "tools.analyzer.texts.MIX_KINDS['']",   # Auto
    "tools.analyzer.texts.MIX_KINDS['drop']",      # what DJs call it in Spanish too
    'core.sound.texts.STREAM_NAMED',      # only the song's name and what is wrong with it
    'tools.player.texts.GAIN_ZERO',         # "0 dB" is the same
    'app.texts.JOB_TOOLTIP',                # only the names, joined
    'app.texts.JOB_STATUS',
    'app.texts.JOB_RUNNING_LINE',
    'app.texts.NAV_MORE_NAME',
    "tools.library.texts.FIELD_LABELS['bpm']",
    'tools.analyzer.texts.COLUMNS[1]',      # BPM and Camelot are names
    'tools.analyzer.texts.COLUMNS[3]',
    "tools.analyzer.texts.TAGS_DIFFER['bpm']",     # "BPM 120 → 128"
    'tools.analyzer.texts.CSV_HEADER[1]',
    'tools.analyzer.texts.CSV_HEADER[3]',
    'tools.analyzer.texts.DETAILS_SUMMARY', # only the song's name and what happened to it
    'tools.analyzer.texts.SET_LENGTH_HOURS', 'tools.analyzer.texts.SET_LENGTH',     # "1 h 14 min"
    'tools.analyzer.texts.SAVESET_PROGRESS', 'tools.analyzer.texts.LISTEN_PLAYING',
    'tools.analyzer.texts.SETSAVE_COLUMNS[0]', 'tools.analyzer.texts.SETSAVE_COLUMNS[3]',
    'tools.analyzer.texts.SET_COLUMNS[0]', 'tools.analyzer.texts.SET_COLUMNS[2]',        # "#", "BPM"
    'core.texts.ENCODE_CHANGED',            # only the field names and the numbers
}


def fields(text: str) -> set:
    """The {fields} of a text, with their formats (``{seconds:.1f}`` → ('seconds', '.1f'))."""
    return {(name, spec) for _, name, spec, _ in string.Formatter().parse(text) if name is not None}


def pairs(name: str):
    """(where, English text, Spanish text or None) for every single text of a module, tables and forms included."""
    importlib.import_module(name)
    spanish = language.translation(name, language.SPANISH)
    assert spanish is not None, f'{name} has no Spanish module'
    for key, english in language.english(name).items():
        theirs = getattr(spanish, key, None)
        where = f'{name}.{key}'
        if isinstance(english, dict):
            assert isinstance(theirs, dict) and set(theirs) == set(english), where
            for entry, text in english.items():
                yield f'{where}[{entry!r}]', text, theirs[entry]
        elif isinstance(english, (tuple, list)):
            assert isinstance(theirs, type(english)) and len(theirs) == len(english), where
            for index, text in enumerate(english):
                yield f'{where}[{index}]', text, theirs[index]
        elif isinstance(english, Plural):
            assert isinstance(theirs, Plural), where
            for form, text, their_text in zip(('one', 'other'), english.forms(), theirs.forms()):
                yield f'{where}.{form}', text, their_text
        else:
            yield where, english, theirs


@pytest.mark.parametrize('name', TEXT_MODULES)
def test_every_english_text_has_a_spanish_one_with_the_same_fields(name):
    for where, english, spanish in pairs(name):
        assert isinstance(spanish, str), f'{where}: no Spanish text'
        assert fields(spanish) == fields(english), where


@pytest.mark.parametrize('name', TEXT_MODULES)
def test_no_spanish_text_is_empty_or_left_in_english(name):
    for where, english, spanish in pairs(name):
        assert spanish and spanish.strip(), f'{where} is empty'
        if where not in SAME_IN_SPANISH:
            assert spanish != english, f'{where} is still English'


def test_the_spanish_modules_have_no_texts_english_does_not_have():
    """A name only in Spanish would be a typo: it would never be shown."""
    for name in TEXT_MODULES:
        importlib.import_module(name)
        spanish = language.translation(name, language.SPANISH)
        extra = {key for key in vars(spanish) if language.is_text_name(key)} - set(language.english(name))
        assert extra == set(), name


def test_switching_the_language_changes_every_registered_text_and_back():
    from app import texts as app_texts
    from app.setup import texts as setup_texts
    from core import errors
    language.use(language.SPANISH)
    assert app_texts.TOOL_NAMES['library'] == 'Biblioteca y etiquetas' and app_texts.SETTINGS == 'Configuración'
    assert setup_texts.LANGUAGE_TITLE == 'Idioma' and str(errors.Cancelled()) == 'Cancelado'
    language.use(language.ENGLISH)
    assert app_texts.TOOL_NAMES['library'] == 'Library & Tags' and app_texts.SETTINGS == 'Settings'
    assert str(errors.Cancelled()) == 'Cancelled'


def test_a_missing_spanish_text_falls_back_to_english_and_is_noted_once(monkeypatch, capsys):
    monkeypatch.setattr(language, '_english', {})       # only the fake modules below, in this test
    monkeypatch.setattr(language, 'missing', set())
    english = types.ModuleType('fake_texts')
    english.HELLO, english.BYE, english.TABLE = 'Hello', 'Bye {name}', {'a': 'A', 'b': 'B'}
    spanish = types.ModuleType('fake_texts_es_mx')
    spanish.HELLO, spanish.TABLE = 'Hola', {'a': 'Á'}
    untranslated = types.ModuleType('fake_untranslated')
    untranslated.ONLY = 'Only English'
    for module in (english, spanish, untranslated):
        monkeypatch.setitem(sys.modules, module.__name__, module)
    language.register('fake_texts')
    language.register('fake_untranslated')

    language.use(language.SPANISH)
    assert english.HELLO == 'Hola' and english.BYE.format(name='x') == 'Bye x'
    assert english.TABLE == {'a': 'Á', 'b': 'B'} and untranslated.ONLY == 'Only English'
    language.use(language.SPANISH)                       # again: nothing new is noted
    noted = capsys.readouterr().err
    assert noted.count('fake_texts.BYE') == 1 and noted.count("fake_texts.TABLE['b']") == 1
    assert noted.count('no fake_untranslated_es_mx module') == 1
    language.use(language.ENGLISH)
    assert (english.HELLO, english.TABLE, untranslated.ONLY) == ('Hello', {'a': 'A', 'b': 'B'}, 'Only English')


def test_plural_texts_pick_the_form_by_count():
    from app import texts
    assert texts.CREATED_COUNT.format(count=1) == '1 file'
    assert texts.CREATED_COUNT.format(count=3) == '3 files'
    language.use(language.SPANISH)
    assert texts.CREATED_COUNT.format(count=1) == '1 archivo'
    assert texts.CREATED_COUNT.format(count=0).startswith('0 archivos')
    assert texts.TESTS_FAILED_COUNT.format(count=2) == '2 fallaron'


@pytest.mark.parametrize('tags, expected', [
    (['es-MX', 'en-US'], language.SPANISH), (['es_ES'], language.SPANISH), (['es'], language.SPANISH),
    (['en-GB', 'es-MX'], language.ENGLISH), (['fr-FR', 'es-419'], language.SPANISH), (['fr-FR', 'de'], language.ENGLISH),
    ([], language.ENGLISH), (None, language.ENGLISH)])
def test_the_computers_language_picks_the_first_one_we_have(tags, expected):
    assert language.from_system(tags) == expected


def test_qts_own_language_list_is_understood():
    assert language.from_system(QLocale(QLocale.Language.Spanish, QLocale.Country.Mexico).uiLanguages()) == \
        language.SPANISH
    assert language.from_system(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates).uiLanguages()) == \
        language.ENGLISH


# ---------- start-up, the setup window, Settings ----------

@pytest.fixture
def window(qtbot, monkeypatch):
    from app.window import MainWindow

    def make():
        monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
        win = MainWindow()
        qtbot.addWidget(win)
        win.resize(1200, 800)
        return win
    return make


def test_the_saved_language_is_used_at_the_next_start(qtbot, qapp, isolated_settings, window):
    """What app.main does before any widget is built: the saved choice wins over the computer's language."""
    from app.main import use_language
    isolated_settings.set(language.SETTING, language.SPANISH)
    translator = use_language(qapp)
    try:
        assert language.current() == language.SPANISH
        win = window()
        names = [button.accessibleName() for button in win.tabs.buttons]
        assert names == ['Reproductor', 'Descargar', 'Biblioteca y etiquetas', 'Convertir', 'BPM y tonalidad',
                         'Configuración']
        win.show_tool('settings')
        assert win.page_title.text() == 'Configuración'
        page = win.settings_page
        titles = [section.title for section in page.overview.sections.values()]
        assert titles[:4] == ['General', 'Aspecto', 'Reproductor', 'Archivos'] and titles[5] == 'Avanzado'
        assert page.language.currentData() == language.SPANISH and page.language_restart.isHidden()
    finally:
        if translator is not None:
            qapp.removeTranslator(translator)


def test_qts_own_words_follow_the_language(qtbot, qapp, isolated_settings):
    from app.main import use_language
    isolated_settings.set(language.SETTING, language.SPANISH)
    translator = use_language(qapp)
    try:
        if translator is None:
            pytest.skip("PySide6's own Spanish texts are not installed here")
        assert QApplication.translate('QPlatformTheme', 'Cancel') == 'Cancelar'
    finally:
        if translator is not None:
            qapp.removeTranslator(translator)


def test_first_start_without_a_language_shows_the_language_step_first(qtbot, isolated_settings, window, monkeypatch):
    isolated_settings.set(language.SETTING, None)
    monkeypatch.setattr(programs, 'missing', lambda *names: [])          # even when every program is found
    win = window()
    win.show()
    setup = win.offer_setup()
    assert setup is not None and setup.isVisible() and setup.windowTitle() == 'Language'
    assert setup.language_step.isVisible() and not setup.programs_step.isVisible()
    choices = [button.text() for button in setup.language_choice.buttons.values()]
    assert choices == ['English', 'Español (México)']             # each in its own language
    assert setup.language_choice.value() == language.ENGLISH      # the computer's language (the tests use English)
    assert setup.language_continue.isDefault()

    setup.language_choice.set_value(language.SPANISH)
    setup.language_continue.click()
    assert isolated_settings.get(language.SETTING) == language.SPANISH
    assert language.current() == language.SPANISH
    assert setup.windowTitle() == 'Elige un tema' and setup.look_step.isVisible() and setup.look_continue.isDefault()
    assert setup.language_step is None and not setup.programs_step.isVisible()
    setup.look_continue.click()
    assert setup.windowTitle() == 'Elige dónde van los botones' and setup.look_step is None      # (v.8.24.0)
    assert setup.layout_step.continue_button.isDefault()
    setup.layout_step.continue_button.click()
    assert setup.windowTitle() == 'Elige tus opciones' and setup.layout_step is None      # (v.8.18.0)
    setup.options_step.continue_button.click()
    assert setup.windowTitle() == 'Configurar programas' and setup.programs_step.isVisible()
    assert setup.look_step is None
    assert setup.rows['ffmpeg'].name.text() == 'ffmpeg y ffprobe'
    # the main window was built in English: a restart shows Spanish everywhere, and both places offer it
    assert setup.restart_button.isVisible() and 'Español (México)' in setup.restart_note.text()
    page = win.settings_page
    assert page.language.currentData() == language.SPANISH and not page.language_restart.isHidden()
    assert win.offer_setup() is None                              # chosen now, and nothing is missing


def answer_first_language(qtbot, code: str | None):
    """The person at the first window: picks a language and presses Continue, or (None) closes it."""
    from PySide6.QtCore import QTimer

    def act():
        window = QApplication.activeModalWidget()
        if code is None:
            window.close()
            return
        window.choice.set_value(code)
        window.go_on.click()
    QTimer.singleShot(50, act)


@pytest.mark.parametrize('computer, chosen, first_page', [
    (language.ENGLISH, language.SPANISH, 'Reproductor'), (language.SPANISH, language.ENGLISH, 'Player'),
    (language.SPANISH, language.SPANISH, 'Reproductor')])
def test_the_first_start_asks_before_the_window_so_nothing_needs_a_restart(qtbot, qapp, isolated_settings, window, monkeypatch, computer, chosen,
                                                                          first_page):
    """v.8.42.0: the whole app is in the language chosen in setup, also the parts built first."""
    from app.main import first_language
    isolated_settings.set(language.SETTING, None)
    monkeypatch.setattr(programs, 'missing', lambda *names: [])
    language.use(computer)
    quits = qapp.quitOnLastWindowClosed()
    answer_first_language(qtbot, chosen)
    assert first_language(qapp, None) is True
    assert qapp.quitOnLastWindowClosed() == quits
    assert isolated_settings.get(language.SETTING) == language.current() == chosen

    win = window()
    win.show()
    assert win.tabs.buttons[0].accessibleName() == first_page
    setup = win.settings_page.open_setup(look_step=True)
    assert setup.look_step.isVisible() and setup.language_step is None
    setup.look_continue.click()
    setup.layout_step.continue_button.click()
    setup.options_step.continue_button.click()
    assert setup.programs_step.isVisible()
    assert setup.restart_button.isHidden() and setup.restart_note.isHidden()
    assert win.settings_page.language_restart.isHidden()
    assert first_language(qapp, None) is None           # the next start asks nothing


def test_closing_the_first_question_keeps_the_computers_language_and_asks_again_next_time(qtbot, qapp, isolated_settings):
    from app.main import first_language
    isolated_settings.set(language.SETTING, None)
    language.use(language.SPANISH)
    answer_first_language(qtbot, None)
    assert first_language(qapp, None) is False
    assert isolated_settings.get(language.SETTING) is None and language.current() == language.SPANISH


def test_the_language_step_starts_with_the_computers_language(qtbot, isolated_settings, window):
    isolated_settings.set(language.SETTING, None)
    language.use(language.SPANISH)                                # what app.main does on a Spanish computer
    win = window()
    setup = win.settings_page.open_setup()
    assert setup.language_choice.value() == language.SPANISH and setup.windowTitle() == 'Idioma'
    setup.language_continue.click()                               # the same as the window: no restart needed
    assert isolated_settings.get(language.SETTING) == language.SPANISH
    setup.look_continue.click()
    setup.layout_step.continue_button.click()
    setup.options_step.continue_button.click()
    assert not setup.restart_button.isVisible() and setup.windowTitle() == 'Configurar programas'


def test_run_setup_again_shows_the_language_step_and_a_missing_program_does_not(qtbot, window, monkeypatch):
    win = window()
    win.show()
    setup = win.settings_page.open_setup()                         # Run setup again
    assert setup.language_step is not None and setup.language_step.isVisible()
    setup.language_continue.click()                                # English again: nothing to restart
    setup.look_continue.click()
    setup.layout_step.continue_button.click()
    setup.options_step.continue_button.click()
    assert not setup.restart_button.isVisible()
    setup.close()
    monkeypatch.setattr(programs, 'missing', lambda *names: ['deno'])
    assert win.offer_setup() is setup and setup.language_step is None and setup.programs_step.isVisible()


def test_a_hidden_start_asks_for_the_language_once_the_window_shows(qtbot, isolated_settings, window, monkeypatch):
    isolated_settings.set(language.SETTING, None)
    monkeypatch.setattr(programs, 'missing', lambda *names: [])
    win = window()
    win.ask_language_when_shown()                                 # app.main after a start hidden in the tray
    qtbot.wait(300)
    assert win.settings_page.setup_window is None                 # nothing while hidden
    win.show()
    qtbot.waitUntil(lambda: win.settings_page.setup_window is not None
                    and win.settings_page.setup_window.isVisible(), timeout=3000)
    assert win.settings_page.setup_window.language_step.isVisible()


def test_a_hidden_start_does_not_ask_when_a_language_was_chosen_meanwhile(qtbot, isolated_settings, window):
    isolated_settings.set(language.SETTING, None)
    win = window()
    win.ask_language_when_shown()
    isolated_settings.set(language.SETTING, language.ENGLISH)     # e.g. in Settings, opened from the tray
    win.show()
    qtbot.wait(400)
    assert win.settings_page.setup_window is None


def test_settings_language_saves_the_choice_and_offers_a_restart(qtbot, isolated_settings, window, monkeypatch):
    from app import launch
    win = window()
    win.show()
    page = win.settings_page
    row = page.language_row
    assert row.title.text() == 'Language' and page.language.count() == 2
    assert [page.language.itemText(i) for i in range(2)] == ['English', 'Español (México)']
    page.language.setCurrentIndex(page.language.findData(language.SPANISH))
    assert isolated_settings.get(language.SETTING) == language.SPANISH
    assert language.current() == language.ENGLISH                 # the window keeps its language until the restart
    assert not page.language_restart.isHidden()
    assert row.note_labels[0].text() == 'Restart Audio Multitool to use Español (México).'
    page.language.setCurrentIndex(page.language.findData(language.ENGLISH))
    assert page.language_restart.isHidden() and isolated_settings.get(language.SETTING) == language.ENGLISH

    page.language.setCurrentIndex(page.language.findData(language.SPANISH))
    started, quit_ = [], []
    monkeypatch.setattr(launch, 'start_new_copy', lambda: started.append(True))
    monkeypatch.setattr(win, '_quit_application', lambda: quit_.append(True))
    listener = types.SimpleNamespace(stopped=False)
    listener.stop_listening = lambda: setattr(listener, 'stopped', True)
    win.listener = listener
    page.language_restart.click()
    assert started == quit_ == [True] and listener.stopped and not win.isVisible()


def test_restart_now_does_nothing_when_the_window_stays_open(qtbot, window, monkeypatch):
    from app import launch
    win = window()
    win.show()
    started = []
    monkeypatch.setattr(launch, 'start_new_copy', lambda: started.append(True))
    monkeypatch.setattr(win, 'close', lambda: None)               # e.g. "Cancel running jobs?" answered No
    assert win.restart_app() is False and started == []


def test_a_new_copy_is_started_the_way_the_owner_starts_the_app(monkeypatch):
    import subprocess
    from app import launch
    calls = []
    monkeypatch.setattr(subprocess, 'Popen', lambda args, **options: calls.append((args, options)))
    launch.start_new_copy()
    (args, options), = calls
    program, script = launch.program()
    assert args == [str(program)] + ([str(script)] if script else [])
    assert options['stdin'] == subprocess.DEVNULL and options['close_fds']


def test_the_setup_window_in_spanish_has_no_cut_off_buttons(qtbot, isolated_settings, window):
    from app.setup import texts
    isolated_settings.set(language.SETTING, language.SPANISH)
    language.use(language.SPANISH)
    win = window()
    win.show()
    setup = win.settings_page.open_setup()
    qtbot.waitExposed(setup)
    for step in ('language', 'look', 'layout', 'options', 'programs'):
        visible = [b for b in setup.findChildren(QAbstractButton) if b.isVisible() and b.text().strip()]
        assert visible and all(b.width() >= b.sizeHint().width() - 2 for b in visible), step
        assert setup.height() >= setup.layout().totalHeightForWidth(setup.width()) - 1, step
        if step != 'programs':
            (setup.language_continue if step == 'language' else setup.look_continue if step == 'look'
             else setup.layout_step.continue_button if step == 'layout' else setup.options_step.continue_button).click()
    assert setup.windowTitle() == texts.WINDOW_TITLE == 'Configurar programas'


def test_the_version_on_the_settings_button_never_touches_its_name(qtbot):
    """Configuración is longer than Settings: the version moves closer to the edge, then hides (tooltip instead)."""
    from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton
    from app.window import VersionFit
    button = QPushButton('  S')
    qtbot.addWidget(button)
    version = QLabel('v.8.4.0')
    box = QHBoxLayout(button)
    box.addStretch()
    box.addWidget(version)
    fit = VersionFit(button, version, box)
    button.resize(186, 36)
    button.show()
    fit.fit()
    assert not version.isHidden() and box.contentsMargins().right() == 12 and button.toolTip() == ''
    button.setText('  ' + 'Configuración' * 3)
    fit.fit()
    assert version.isHidden() and button.toolTip() == 'v.8.4.0'
    button.setText('  S')
    fit.fit()
    assert not version.isHidden() and button.toolTip() == ''
    button.setToolTip('Shortcut: Ctrl+6')                       # the button's own tooltip is kept either way
    button.setText('  ' + 'Configuración' * 3)
    fit.fit()
    fit.fit()
    assert button.toolTip() == 'Shortcut: Ctrl+6\nv.8.4.0'
    button.setText('  S')
    fit.fit()
    assert button.toolTip() == 'Shortcut: Ctrl+6'
