"""The setup's layout step and its light or dark choice (v.8.24.0): both work through Settings' own controls."""
import pytest

from app.setup import texts
from core import theme
from core.settings import ALL_LAYOUTS, BUTTON_LAYOUT, BUTTON_LAYOUTS, LAYOUT_CLASSIC, LAYOUT_MINIMAL, LAYOUT_SIDE

pytestmark = pytest.mark.gui


@pytest.fixture
def page(qtbot, isolated_settings):
    from app.settings_page import SettingsPage
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    made = SettingsPage(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(made)
    yield made
    theme.plain()       # the other tests run without the app's style sheet (left on, Qt crashes in a later one)


def layout_step(page):
    setup = page.open_setup()
    setup.language_continue.click()
    setup.look_continue.click()
    assert setup.windowTitle() == texts.LAYOUT_TITLE
    return setup.layout_step


def test_a_picture_is_the_layout_of_every_page_at_once(page, isolated_settings):
    step = layout_step(page)
    assert list(step.cards) == list(ALL_LAYOUTS) and step.cards[LAYOUT_CLASSIC].isChecked()
    step.cards[LAYOUT_SIDE].click()
    assert set(isolated_settings.section(BUTTON_LAYOUT).values()) == {LAYOUT_SIDE}
    assert page.layout_rows.same == LAYOUT_SIDE           # Settings shows it too
    assert all(card.accessibleName() and card.accessibleDescription() for card in step.cards.values())


def test_continue_without_a_choice_leaves_pages_with_different_layouts_alone(page, isolated_settings):
    isolated_settings.update_section(BUTTON_LAYOUT, player=LAYOUT_MINIMAL)
    before = dict(isolated_settings.section(BUTTON_LAYOUT))
    step = layout_step(page)
    assert not any(card.isChecked() for card in step.cards.values())
    step.continue_button.click()
    assert dict(isolated_settings.section(BUTTON_LAYOUT)) == before and set(before) == set(BUTTON_LAYOUTS)


def test_the_rows_of_the_players_list(page, isolated_settings):
    step = layout_step(page)
    assert step.rows.value() == 'compact'
    step.rows.buttons['roomy'].click()
    assert isolated_settings.section('player')['folder_rows'] == 'roomy' and page.folder_rows.currentData() == 'roomy'
    isolated_settings.update_section('player', row_cover=70)            # the grip in the list; then the same choice once more
    step.rows.buttons['roomy'].click()
    assert isolated_settings.section('player')['row_cover'] is None
    isolated_settings.update_section('player', row_cover=70)
    page.folder_rows.activated.emit(page.folder_rows.currentIndex())
    assert isolated_settings.section('player')['row_cover'] is None


def test_light_or_dark_under_the_skins(page, isolated_settings):
    setup = page.open_setup()
    setup.language_continue.click()
    assert setup.modes.value() == (isolated_settings.get('appearance') or 'system')
    setup.modes.buttons['dark'].click()
    assert isolated_settings.get('appearance') == 'dark' and page.appearance.currentData() == 'dark'
    setup.modes.buttons['light'].click()
    assert isolated_settings.get('appearance') == 'light'


@pytest.mark.parametrize('code', ('en', 'es-MX'))
def test_no_card_is_cut_off(page, qtbot, code):
    from core import language
    language.use(code)
    setup = page.open_setup()
    qtbot.waitExposed(setup)
    setup.show_look()
    setup.show_layout()
    qtbot.wait(50)
    for card in setup.layout_step.cards.values():
        assert card.height() >= card.heightForWidth(card.width()), (card.name, card.width())
