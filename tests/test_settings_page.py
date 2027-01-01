"""Redesign step 4: the Settings page as grouped rows with fold-outs, and the Status bar setting (off: messages pop up
in the corner, Activity opens with Ctrl+J / Cmd+J).

Hidden or off-screen windows only; key presses are sent to the window by the test, never to the real keyboard.
"""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QCheckBox, QFileDialog, QGroupBox

from app.activity import ACTIVITY_KEYS, MessagePopup
from app.settings_page import SettingsPage
from app.window import MainWindow
from core import settings
from core.system import IS_MAC, IS_WINDOWS
from core.widgets import FoldRow, SettingGroup, SettingRow, Switch, shortcut_text

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1200, 800)
    win.show()
    win.activateWindow()
    qtbot.waitExposed(win)
    return win


def press(qtbot, window, keys):
    combo = QKeySequence(keys)[0]
    qtbot.keyClick(window, combo.key(), combo.keyboardModifiers())
    qtbot.keyRelease(window, Qt.Key.Key_Control)          # see tests/test_polish.py


# ---------- the page ----------

def test_settings_are_grouped_rows_with_switches_not_boxes(qtbot, window):
    page = window.settings_page
    computer = 'Windows' if IS_WINDOWS else 'Mac' if IS_MAC else 'This computer'
    assert [section.title for section in page.overview.sections.values()] == ['General', 'Look', 'Player', 'Files', computer, 'Advanced']
    assert [group.heading.text() for section in page.overview.sections.values() for group in section.groups] == [
        'General', 'Look', 'Player', 'Files', 'Downloads', 'Opening songs', 'Starting and closing', 'Advanced']
    assert page.findChildren(QGroupBox) == [] and page.findChildren(QCheckBox) == []
    for switch in (page.status_bar, page.animations, page.close_to_tray, page.start_with_windows, page.test_online,
                   page.bring_forward, page.reopen_list, page.media_keys):
        assert isinstance(switch, Switch) and switch.accessibleName()
    # each row: a title, a note in dim text, the control on the right; a thin line between rows (not the first)
    look, = page.overview.sections['look'].groups
    assert [row.title.text() for row in look.rows] == ['Appearance', 'Button layout', 'Animations', 'Status bar at the bottom', 'Skin']
    shown = [row for row in look.rows if not row.isHidden()]
    assert shown[0].property('place') == 'first' and shown[-1].property('place') == 'last'
    assert {row.property('place') for row in shown[1:-1]} == {'mid'}
    assert page.appearance.parentWidget() is look.rows[0] and page.status_bar.parentWidget() is look.rows[3]
    assert look.rows[1].note_labels[0].property('role') == 'dim'
    assert not look.rows[3].note_labels              # nothing under a title that says it all (v.8.36.0)
    window.show_tool('settings')
    column = page.overview.parentWidget()
    assert column.maximumWidth() == 860


def test_rarely_used_parts_fold_out_and_back(qtbot, window):
    page = window.settings_page
    window.show_tool('settings')
    page.overview.open('advanced')
    for row in (page.created_row, page.programs_row, page.tests_row):
        assert isinstance(row, FoldRow) and not row.is_open() and row.body.isHidden()
    assert not page.test_button.isVisible()                 # Advanced starts folded
    qtbot.mouseClick(page.tests_row, Qt.MouseButton.LeftButton)          # a click anywhere on the row
    assert page.tests_row.is_open() and page.test_button.isVisible()
    assert page.tests_row.chevron.accessibleDescription() == 'Open'
    page.tests_row.chevron.click()                          # or its ›, which Tab reaches
    assert not page.tests_row.is_open() and page.tests_row.body.isHidden()
    page.overview.open('files')
    qtbot.mouseClick(page.created_row, Qt.MouseButton.LeftButton)
    assert page.table.isVisible()


def test_programs_summary_says_all_found_or_what_is_missing(qtbot, window):
    page = window.settings_page
    every = {name: (True, '1.0') for name in ('ffmpeg', 'ffprobe', 'yt-dlp')} | {'deno': (True, '')}
    page.programs_row.set_open(False)
    page.show_programs(page._check_number, every)
    assert page.programs_summary.text() == 'All four found' and page.programs_summary.property('role') == 'ok'
    assert not page.programs_row.is_open()
    page.show_programs(page._check_number, every | {'yt-dlp': (False, 'not found'), 'deno': (False, '')})
    assert page.programs_summary.text() == 'Missing or not working: yt-dlp, deno'
    assert page.programs_summary.property('role') == 'error'
    assert page.programs_row.is_open()                      # what's missing (and its Install) shows by itself


def test_created_files_row_counts_them(qtbot, window, guard, fixture_dir):
    import shutil
    page = window.settings_page
    page.refresh()
    assert page.created_count.text() == 'None yet'
    with guard.workspace('Converted') as work:
        shutil.copyfile(fixture_dir / 'tone.mp3', work / 'tone.mp3')
        guard.finalize(work / 'tone.mp3', guard.folder('Converted'), 'tone.mp3', source='test', kind='convert')
    page.refresh()
    assert page.created_count.text() == '1 file' and page.table.rowCount() == 0
    page.created_row.set_open(True)                         # (folded, the list is not filled: slow with thousands of files)
    assert page.table.rowCount() == 1
    shown = page.table.item(0, 2)
    page.refresh()                                          # every visit: nothing new, so nothing is filled again
    assert page.table.item(0, 2) is shown
    with guard.workspace('Converted') as work:
        shutil.copyfile(fixture_dir / 'tone.mp3', work / 'tone.mp3')
        guard.finalize(work / 'tone.mp3', guard.folder('Converted'), 'tone.mp3', source='test', kind='convert')
    page.refresh()
    assert page.table.rowCount() == 2


def test_setting_rows_line_up_without_the_rows_that_do_not_apply(qtbot):
    group = SettingGroup('Test')
    qtbot.addWidget(group)
    rows = [group.add(SettingRow(name, 'note')) for name in 'abc']
    rows[2].setVisible(False)
    group.line_up()
    assert [row.property('place') for row in rows[:2]] == ['first', 'last']


# ---------- the Status bar setting ----------

def test_status_bar_is_on_by_default_and_messages_stay_in_it(qtbot, window):
    page = window.settings_page
    assert settings.current().get(settings.STATUS_BAR) is True and page.status_bar.isChecked()
    assert window.bottom_bar.isVisible()
    window.bottom_bar.show_message('Saved 2 songs')
    assert window.bottom_bar.currentMessage() == 'Saved 2 songs' and window.popup.isHidden()


def test_status_bar_off_hides_the_bar_and_messages_pop_up_for_four_seconds(qtbot, window):
    page = window.settings_page
    page.status_bar.click()
    assert settings.current().get(settings.STATUS_BAR) is False
    assert window.bottom_bar.isHidden() and window.popup.isHidden()
    window.bottom_bar.show_message('Saved 2 songs')
    popup = window.popup
    assert isinstance(popup, MessagePopup) and popup.isVisible() and popup.message() == 'Saved 2 songs'
    assert popup.timer.interval() == 4000 and popup.timer.isActive()
    corner = popup.parentWidget().rect().bottomRight()
    assert abs(popup.geometry().right() - (corner.x() - popup.MARGIN)) <= 1
    assert abs(popup.geometry().bottom() - (corner.y() - popup.MARGIN)) <= 1
    window.bottom_bar.show_message('Could not save', error=True)
    assert popup.message() == 'Could not save' and popup.text.property('role') == 'error'
    popup.timer.timeout.emit()                              # four seconds later
    assert popup.isHidden()
    window.bottom_bar.show_message('Ready', announce=False)     # not news: no pop-up
    assert popup.isHidden()
    # its Activity button opens Activity (and never closes it)
    window.bottom_bar.show_message('Converted 3 files')
    popup.button.click()
    assert window.drawer.isVisible()
    popup.button.click()
    assert window.drawer.isVisible()
    # back on: the bar returns and the pop-up goes
    page.status_bar.click()
    assert window.bottom_bar.isVisible() and popup.isHidden()


def test_status_bar_off_is_remembered(qtbot, monkeypatch):
    settings.current().set(settings.STATUS_BAR, False)
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    assert window.bottom_bar.isHidden() and not window.settings_page.status_bar.isChecked()
    assert window.findChild(SettingsPage).status_bar.accessibleName() == 'Status bar at the bottom'


@pytest.mark.parametrize('bar_on', [True, False])
def test_ctrl_j_opens_and_closes_activity(qtbot, window, bar_on):
    settings.current().set(settings.STATUS_BAR, bar_on)
    assert not window.drawer.isVisible()
    press(qtbot, window, ACTIVITY_KEYS)                     # Cmd+J on a Mac (Qt makes Ctrl the Cmd key there)
    assert window.drawer.isVisible()
    press(qtbot, window, ACTIVITY_KEYS)
    assert not window.drawer.isVisible()
    assert shortcut_text(ACTIVITY_KEYS) in window.bottom_bar.button.toolTip()


def test_with_animations_the_fold_slides_and_the_pop_up_rises_and_fades(qtbot, window, monkeypatch):
    from core import motion
    monkeypatch.setenv(motion.ENV, 'on')

    def finish(animation):
        animation.setCurrentTime(animation.duration())
    page = window.settings_page
    window.show_tool('settings')
    page.overview.open('advanced')
    page.tests_row.set_open(True)
    sliding = motion.running(page.tests_row, 'reveal')
    assert sliding is not None and page.tests_row.body.isVisible()
    finish(sliding)
    assert page.tests_row.body.maximumHeight() == 16777215 and page.tests_row.body.isVisible()
    qtbot.wait(30)                                          # laid out, as before any real click
    page.tests_row.set_open(False)
    finish(motion.running(page.tests_row, 'reveal'))
    assert page.tests_row.body.isHidden()

    settings.current().set(settings.STATUS_BAR, False)
    popup = window.popup
    window.bottom_bar.show_message('Saved 1 song')
    rising = motion.running(popup, 'rise')
    assert rising is not None and motion.running(popup, 'fade') is not None
    finish(rising)
    finish(motion.running(popup, 'fade'))
    assert popup.graphicsEffect() is None and popup.isVisible()
    popup.timer.timeout.emit()
    fading = motion.running(popup, 'fade')
    assert fading is not None and popup.isVisible()
    finish(fading)
    assert popup.isHidden() and popup.graphicsEffect() is None


def parts(page):
    """What places the buttons of a page (the Player has its own)."""
    return page.layouts if hasattr(page, 'layouts') else page.buttons


@pytest.mark.parametrize('name', ['downloader', 'library', 'converter', 'analyzer', 'player'])
def test_a_button_layout_per_page(window, name):
    """v.8.16.0: chosen in Settings, used by the page at once; the note under it says what it does."""
    from app import texts
    from app.layout_rows import note_of
    from core.settings import BUTTON_LAYOUT
    rows, page = window.settings_page.layout_rows, window.tool_widgets[name]
    box = rows.boxes[name]
    assert rows.rows[name].title.text() == texts.LAYOUT_PAGES[name].replace('&', '&&')     # else "BPM _Key" is drawn
    assert box.currentData() == 'classic'
    for layout in ('minimal', 'classic'):
        box.setCurrentIndex(box.findData(layout))
        assert parts(page).wanted() == layout == window.ctx.settings.section(BUTTON_LAYOUT)[name]
        assert rows.rows[name].note_labels[0].text() == note_of(name, layout)
    window.ctx.settings.update_section(BUTTON_LAYOUT, **{name: 'minimal'})          # changed elsewhere: shown here
    assert box.currentData() == 'minimal'
    assert (box.findData('top') < 0) == (name == 'library')             # too many buttons for one bar
    others = [other for key, other in rows.boxes.items() if key != name]
    assert others and all(other.currentData() == 'classic' for other in others)         # each page has its own


def test_one_button_layout_for_all_pages(window):
    from app import texts
    from core.settings import BUTTON_LAYOUT
    rows, settings = window.settings_page.layout_rows, window.ctx.settings
    cards, note = rows.cards.cards, rows.all_row.note_labels[0]

    def shown():
        return {page: parts(window.tool_widgets[page]).wanted() for page in rows.boxes}

    def marked():
        return [layout for layout, card in cards.items() if card.isChecked()]
    assert list(cards) == ['classic', 'top', 'side', 'minimal'] and marked() == ['classic'] and note.text() == texts.LAYOUT_ALL_SAME
    changes = []
    settings.on_change(changes.append)
    cards['minimal'].click()
    assert set(shown().values()) == {'minimal'} and {box.currentData() for box in rows.boxes.values()} == {'minimal'}
    assert changes == [BUTTON_LAYOUT] and marked() == ['minimal']       # saved once, not once per page
    rows.boxes['converter'].setCurrentIndex(rows.boxes['converter'].findData('side'))
    assert marked() == [] and note.text() == texts.LAYOUT_ALL_DIFFERENT                         # they differ now ...
    assert shown() == {**dict.fromkeys(rows.boxes, 'minimal'), 'converter': 'side'}             # ... and stay as they are
    cards['top'].click()
    assert shown() == {**dict.fromkeys(rows.boxes, 'top'), 'library': 'classic'}                # Library has no Top bar
    assert marked() == ['top'] and texts.LAYOUT_PAGES['library'] in note.text()
    cards['classic'].click()
    assert set(shown().values()) == {'classic'} and note.text() == texts.LAYOUT_ALL_SAME


def test_every_layout_of_every_page_has_a_picture_of_its_own(window):
    """v.8.30.0: beside the drop-down the chosen one, in its open list all of them; other colours with another look."""
    from app.layoutcards import SMALL
    from core import latestyle, theme
    rows = window.settings_page.layout_rows

    def look(page, number):
        return rows.boxes[page].itemIcon(number).pixmap(SMALL).toImage()
    seen = {}
    for page, box in rows.boxes.items():
        pictures = [look(page, number) for number in range(box.count())]
        assert all(not picture.isNull() for picture in pictures)
        assert all(a != b for n, a in enumerate(pictures) for b in pictures[n + 1:]), page
        seen[page] = pictures[0]
        before = rows.pictures[page].pixmap().toImage()
        box.setCurrentIndex(box.count() - 1)
        assert rows.pictures[page].pixmap().toImage() != before
    assert seen['player'] != seen['converter'] != seen['downloader']            # these two pages look different
    theme.apply('dark')
        latestyle.finish()                                  # (a closed section gets its look a moment later)
    assert look('player', 0) != seen['player']


def test_a_click_on_a_card_does_not_fold_the_row(qtbot, window):
    page = window.settings_page
    window.show_tool('settings')
    page.overview.open('look')
    row, cards = page.layout_rows.all_row, page.layout_rows.cards
    assert cards.isVisible() and not row.is_open()
    qtbot.mouseClick(cards.cards['side'], Qt.MouseButton.LeftButton)
    assert not row.is_open() and page.layout_rows.same == 'side'
    row.chevron.click()
    assert row.is_open() and page.layout_rows.boxes['player'].isVisible()
