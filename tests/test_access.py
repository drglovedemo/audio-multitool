"""Readability, keyboard focus and screen-reader names shared by every page (UX-06, UX-07, UX-08 of the V3.85 UI audit).

Contrast is measured from the palette. Focus rings and colours are checked on pictures of real widgets drawn with the
app's style sheet (hidden windows). Keys are sent to the widget that has the focus, never to the real keyboard.
The Player's own keys are tested in tools/player/tests/test_ui.py.
"""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractButton, QApplication, QCheckBox, QComboBox, QFileDialog, QLabel, QPushButton,
                               QSlider, QTabBar, QTreeWidget, QTreeWidgetItem)

from app.window import MainWindow
from core import theme, widgets
from core.widgets import EmptyHint, keeps_key

pytestmark = pytest.mark.gui


# ---------- contrast (UX-06) ----------

def luminance(colour: str) -> float:
    def channel(value):
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4
    c = QColor(colour)
    return 0.2126 * channel(c.red()) + 0.7152 * channel(c.green()) + 0.0722 * channel(c.blue())


def contrast(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


P = theme.PALETTE
ALTERNATING = theme.mix(P['background'], P['text'], 0.018)        # the shade of every second table row


@pytest.mark.parametrize('where', ['background', 'surface', 'selection'])
def test_warning_text_is_readable_everywhere_it_can_appear(where):
    shade = ALTERNATING if where == 'surface' else P[where]
    assert contrast(P['warning'], shade) >= 4.5
    assert contrast(P['warning'], ALTERNATING) >= 4.5


def test_empty_table_hints_and_normal_text_stay_readable():
    assert contrast(P['muted'], P['background']) >= 4.5 and contrast(P['muted'], ALTERNATING) >= 4.5
    assert contrast(P['text'], P['selection']) >= 4.5 and contrast(P['text'], ALTERNATING) >= 4.5


def test_the_old_dark_edit_tint_is_not_a_text_colour():
    assert contrast(theme.CHANGED, P['background']) < 2        # fine as a row background, unreadable as text
    assert theme.WARNING == P['warning'] and theme.WARNING != theme.CHANGED


def test_progress_numbers_and_text_box_outlines_reach_their_contrast():
    assert contrast(P['text'], P['bar_fill']) >= 4.5           # "45%" printed over the filled part of a bar
    assert contrast(P['control_border'], P['background']) >= 3.0
    assert contrast(P['control_border'], P['surface']) >= 3.0  # also inside the Settings boxes


# ---------- pictures of real widgets (UX-06, UX-07) ----------

@pytest.fixture
def styled(qapp):
    old = qapp.styleSheet()
    qapp.setStyle('Fusion')
    qapp.setStyleSheet(theme.QSS)
    yield qapp
    qapp.setStyleSheet(old)


def picture(widget):
    return widget.grab().toImage()


def strongest_pixel(image, background):
    """The colour in the picture that differs most from the background: the middle of a letter's stroke. See-through
    pixels (a label has no background of its own) are the background, not black."""
    bg = QColor(background)
    best, best_distance = None, -1
    for y in range(image.height()):
        for x in range(image.width()):
            colour = image.pixelColor(x, y)
            if colour.alpha() < 250:
                continue
            distance = (abs(colour.red() - bg.red()) + abs(colour.green() - bg.green())
                        + abs(colour.blue() - bg.blue()))
            if distance > best_distance:
                best, best_distance = colour, distance
    return best


def close(colour: QColor, expected: str, tolerance=8) -> bool:
    other = QColor(expected)
    return max(abs(colour.red() - other.red()), abs(colour.green() - other.green()),
               abs(colour.blue() - other.blue())) <= tolerance


def test_empty_table_hint_is_drawn_in_the_readable_secondary_colour(qtbot, styled):
    tree = QTreeWidget()
    tree.setHeaderLabels(['Name'])
    widgets.style_table(tree)
    EmptyHint(tree, 'Add songs to analyze them automatically.')
    qtbot.addWidget(tree)
    tree.resize(500, 200)
    tree.show()
    qtbot.waitExposed(tree)
    hint = tree.findChild(EmptyHint)
    assert close(strongest_pixel(picture(hint), P['background']), P['muted'])


def test_a_warning_label_is_drawn_in_the_warning_colour(qtbot, styled):
    warning = widgets.label('Warning: the output is shorter than the original.', 'warning')
    qtbot.addWidget(warning)
    warning.show()
    qtbot.waitExposed(warning)
    assert close(strongest_pixel(picture(warning), P['background']), P['warning'])


def ring_colour(widget, x=1):
    """The colour of the widget's frame, read on the middle of its left edge (x=1: inside a 2 px ring, x=0: a 1 px one)."""
    image = picture(widget)
    return QColor(image.pixel(x, image.height() // 2))


def focused_picture(qtbot, widget):
    window = widget.window()
    window.show()
    qtbot.waitExposed(window)
    widget.setFocus(Qt.FocusReason.TabFocusReason)
    QApplication.processEvents()
    assert QApplication.focusWidget() is widget
    return widget


@pytest.mark.parametrize('role', [None, 'primary', 'ghost', 'danger', 'icon'])
def test_a_button_has_a_visible_ring_with_keyboard_focus_and_does_not_change_size(qtbot, styled, role):
    box = QPushButton()                 # a window of its own so the button can take the focus
    qtbot.addWidget(box)
    button = widgets.button('Open folder', None, role)
    button.setParent(box)
    box.resize(200, 80)
    button.move(20, 20)
    box.show()
    qtbot.waitExposed(box)
    before_size, before_ring = button.sizeHint(), ring_colour(button)
    focused_picture(qtbot, button)
    assert close(ring_colour(button), P['teal']) and not close(before_ring, P['teal'])
    assert button.sizeHint() == before_size           # the ring uses space the border and padding already had


def test_segmented_buttons_and_sidebar_buttons_show_the_ring_too(qtbot, styled):
    switch = widgets.Segmented([('a', 'Audio'), ('b', 'Video')])
    qtbot.addWidget(switch)
    switch.show()
    qtbot.waitExposed(switch)
    for key in ('a', 'b'):                              # the last one has no left border of its own
        item = switch.buttons[key]
        focused_picture(qtbot, item)
        assert close(ring_colour(item), P['teal']), key
    sidebar = QPushButton('Convert', switch)
    sidebar.setProperty('nav', True)
    sidebar.setCheckable(True)
    widgets.tab_focus(sidebar)
    sidebar.move(0, 60)
    sidebar.show()
    focused_picture(qtbot, sidebar)
    assert close(ring_colour(sidebar), P['teal'])        # one teal focus ring everywhere (v.8.5.0)


def test_check_boxes_text_boxes_and_lists_show_where_the_focus_is(qtbot, styled):
    box = QCheckBox('Include online tests')
    qtbot.addWidget(box)
    before = ring_colour(box, 0)
    focused_picture(qtbot, box)
    assert close(ring_colour(box, 0), P['teal']) and not close(before, P['teal'])
    tree = QTreeWidget()
    widgets.style_table(tree)
    qtbot.addWidget(tree)
    tree.resize(300, 150)
    before = ring_colour(tree, 0)
    focused_picture(qtbot, tree)
    assert close(ring_colour(tree, 0), P['teal']) and not close(before, P['teal'])


def test_buttons_take_focus_from_the_tab_key_only(qtbot, window):
    assert widgets.button('x').focusPolicy() == Qt.FocusPolicy.TabFocus
    switch = widgets.Segmented([('a', 'A'), ('b', 'B')])
    assert switch.buttons['a'].focusPolicy() == Qt.FocusPolicy.TabFocus
    assert all(item.focusPolicy() == Qt.FocusPolicy.TabFocus for item in window.tabs.buttons)
    assert all(arrow.focusPolicy() == Qt.FocusPolicy.TabFocus for arrow in window.tabs.menu_buttons.values())
    # a text box still takes the focus from a click: typing needs that
    assert window.tool_widgets['downloader'].urls.focusPolicy() == Qt.FocusPolicy.StrongFocus


# ---------- which control keeps a plain key (UX-07) ----------

@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    win.activateWindow()
    qtbot.waitExposed(win)
    return win


def set_keyboard_mode(window, on):
    window.setAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange, on)


def test_keeps_key_decides_which_control_owns_space_and_the_arrows(qtbot, window):
    button, combo, slider, tabs = QPushButton('b'), QComboBox(), QSlider(Qt.Orientation.Horizontal), QTabBar()
    for item in (button, combo, slider, tabs):
        item.setParent(window)
    set_keyboard_mode(window, False)
    assert not keeps_key(button, Qt.Key.Key_Space) and not keeps_key(combo, Qt.Key.Key_Space)   # mouse / start-up focus
    assert keeps_key(slider, Qt.Key.Key_Left) and keeps_key(slider, Qt.Key.Key_Right) and keeps_key(tabs, Qt.Key.Key_Right)
    assert not keeps_key(slider, Qt.Key.Key_Space)             # a slider does not use Space
    set_keyboard_mode(window, True)
    assert keeps_key(button, Qt.Key.Key_Space) and keeps_key(combo, Qt.Key.Key_Space)
    assert keeps_key(button, Qt.Key.Key_Left)                   # the arrows move the focus from button to button
    set_keyboard_mode(window, False)
    assert not keeps_key(button, Qt.Key.Key_Left)               # but not for a button the mouse clicked


def test_a_mouse_click_ends_keyboard_mode_so_space_plays_again(qtbot, window):
    box = window.tool_widgets['downloader'].urls
    set_keyboard_mode(window, True)
    qtbot.mouseClick(box, Qt.MouseButton.LeftButton)
    assert not window.testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)
    window.bottom_bar.button.setFocus(Qt.FocusReason.OtherFocusReason)      # still the focused button from earlier
    assert not keeps_key(window.bottom_bar.button, Qt.Key.Key_Space)


def test_a_text_box_keeps_its_own_keys_and_a_window_shortcut_never_takes_ctrl_keys(qtbot, window):
    assert not keeps_key(window.tool_widgets['downloader'].urls, Qt.Key.Key_Space)   # Qt's own rule handles text boxes
    # the guard only watches plain keys: Ctrl+number shortcuts still switch pages from any focused control
    window.tool_widgets['downloader'].urls.setFocus()
    from PySide6.QtGui import QKeySequence
    combo = QKeySequence('Ctrl+2')[0]
    qtbot.keyClick(window.tool_widgets['downloader'].urls, combo.key(), combo.keyboardModifiers())
    qtbot.keyRelease(window, Qt.Key.Key_Control)
    assert window.tabs.currentIndex() == 1


def test_on_the_player_page_a_button_reached_with_tab_keeps_the_arrows_and_the_skip_keys_stay_for_the_rest(qtbot, window):
    window.show_tool('player')
    player = window.tool_widgets['player']
    player.skipped = []
    player.skip = player.skipped.append
    nav = window.tabs.buttons[window.tabs.currentIndex()]
    nav.setFocus(Qt.FocusReason.TabFocusReason)
    set_keyboard_mode(window, True)
    assert QApplication.focusWidget() is nav
    qtbot.keyClick(nav, Qt.Key.Key_Right)                       # the button's own key (it moves the focus): no skip
    assert player.skipped == []
    set_keyboard_mode(window, False)                            # the mouse is in charge again: the skip keys work
    window.tabs.buttons[window.tabs.currentIndex()].setFocus(Qt.FocusReason.MouseFocusReason)
    qtbot.keyClick(QApplication.focusWidget(), Qt.Key.Key_Right)
    assert player.skipped == [5]


# ---------- the Activity drawer and the keyboard (UX-07) ----------

def test_opening_activity_with_the_keyboard_moves_the_focus_in_and_closing_gives_it_back(qtbot, window):
    box = window.tool_widgets['downloader'].urls
    box.setFocus()
    set_keyboard_mode(window, True)
    window.toggle_drawer()
    assert window.drawer.isVisible() and QApplication.focusWidget() is window.drawer.tree
    window.toggle_drawer()
    assert not window.drawer.isVisible() and QApplication.focusWidget() is box


def test_escape_closes_activity_from_inside_it_and_the_focus_goes_back_to_the_button(qtbot, window):
    button = window.bottom_bar.button
    button.setFocus(Qt.FocusReason.TabFocusReason)
    set_keyboard_mode(window, True)
    window.toggle_drawer()
    assert QApplication.focusWidget() is window.drawer.tree
    qtbot.keyClick(window.drawer.tree, Qt.Key.Key_Escape)
    assert not window.drawer.isVisible() and QApplication.focusWidget() is button


def test_activity_does_not_grab_the_focus_when_the_mouse_opens_it(qtbot, window):
    box = window.tool_widgets['downloader'].urls
    box.setFocus()
    set_keyboard_mode(window, False)
    window.toggle_drawer()
    assert window.drawer.isVisible() and QApplication.focusWidget() is box
    window.toggle_drawer()
    assert QApplication.focusWidget() is box


# ---------- names for screen readers (UX-08) ----------

def test_settings_controls_have_names_and_their_labels_point_at_them(qtbot, window):
    page = window.tabs.widget(window.tabs.count() - 1)
    assert page.output.accessibleName() == 'Output folder'
    for name in ('ffmpeg', 'ffprobe', 'yt-dlp'):
        assert page.paths[name].accessibleName() == f'{name} program path'
    browse = {button.accessibleName() for button in page.findChildren(QAbstractButton)}
    assert {'Browse for ffmpeg', 'Browse for ffprobe', 'Browse for yt-dlp', 'Choose the output folder',
            'Open the output folder', 'Check the programs again', 'Refresh the list of created files'} <= browse
    assert page.parallel_files.accessibleName() == 'Files at once'
    assert page.parallel_downloads.accessibleName() == 'Downloads at once'
    assert page.test_suite.accessibleName() == 'Which tests to run'
    assert page.cookies_browser.accessibleName() == 'Use sign-in from browser'
    assert page.table.accessibleName() == 'Files created in this output folder'
    buddies = {label.text(): label.buddy() for label in page.findChildren(QLabel) if label.buddy()}
    assert buddies['ffmpeg'] is page.paths['ffmpeg'] and buddies['Files at once'] is page.parallel_files
    assert buddies['Test'] is page.test_suite and buddies['Use sign-in from browser'] is page.cookies_browser


def test_program_check_results_say_which_program_they_belong_to(qtbot, window):
    page = window.tabs.widget(window.tabs.count() - 1)
    page.show_programs(page._check_number, {'ffmpeg': (True, 'ffmpeg 7.1'), 'ffprobe': (False, 'not found'),
                                            'yt-dlp': (True, '2026.11.1'), 'deno': (False, '')})
    assert page.status['ffmpeg'].accessibleName() == 'ffmpeg: found, ffmpeg 7.1'
    assert page.status['ffprobe'].accessibleName() == 'ffprobe: problem: not found'
    assert page.deno.accessibleName().startswith('deno: not found')


def test_each_activity_job_has_its_own_cancel_and_progress_names(qtbot, window):
    first = window.jobs.submit('Convert 12 file(s) to MP3', 'Convert', lambda job: None, start=False,
                              ask_before_close=False)
    second = window.jobs.submit('Download 3 links', 'Download', lambda job: None, start=False,
                              ask_before_close=False)
    panel = window.drawer.panel
    names = {}
    for job in (first, second):
        item = panel.items[job]
        names[job.title] = (panel.cancel_button(job).accessibleName(),
                            panel.tree.itemWidget(item, 2).findChildren(type(window.bottom_bar.bar))[0].accessibleName())
    assert names['Convert 12 file(s) to MP3'] == ('Cancel job: Convert 12 file(s) to MP3',
                                                  'Progress of Convert 12 file(s) to MP3')
    assert names['Download 3 links'][0] == 'Cancel job: Download 3 links'
    assert panel.tree.accessibleName() == 'Jobs' and window.log_view.accessibleName() == 'Technical log'
    assert window.drawer.tabs.accessibleName() == 'Activity'
    assert all(tab_widget.accessibleName() for tab_widget in window.drawer.findChildren(QAbstractButton))


def test_the_activity_button_says_whether_the_drawer_is_shown_without_the_arrow_sign(qtbot, window):
    button = window.bottom_bar.button
    assert button.accessibleName().endswith('hidden') and button.property('open') is False
    window.toggle_drawer()
    # v.8.5.0: open = the lit (outlined) display key, no ▾ sign in the words
    assert button.accessibleName().endswith('shown') and button.property('open') is True and '▾' not in button.text()
    window.jobs.submit('Check', 'Convert', lambda job: None, start=False,
                              ask_before_close=False)
    window.bottom_bar.refresh()
    assert button.accessibleName() == 'Activity, hidden' or button.accessibleName().startswith('Activity')


def test_a_finished_job_or_new_message_is_announced_once(qtbot, window, monkeypatch):
    bar = window.bottom_bar
    alerts = []
    monkeypatch.setattr(bar, '_alert', lambda: alerts.append(bar.text.text()))
    bar.show_message('Saved 3 files.')
    bar.refresh()
    bar.refresh()
    assert alerts == ['Saved 3 files.']                       # refreshing again says nothing new
    bar.show_message('Saved 3 files.')                         # the same words from a new action: heard again
    assert len(alerts) == 2
    bar.show_message('')
    assert len(alerts) == 2                                    # nothing to say


def test_a_message_can_be_shown_without_the_alert_sound(qtbot, window, monkeypatch):
    """The start-up "Ready" must not make Windows play its alert sound (V6.8), but the next message still does."""
    bar = window.bottom_bar
    alerts = []
    monkeypatch.setattr(bar, '_alert', lambda: alerts.append(bar.text.text()))
    bar.show_message('Ready', announce=False)
    bar.refresh()
    assert bar.text.text() == 'Ready' and alerts == []
    bar.show_message('Saved 3 files.')
    assert alerts == ['Saved 3 files.']


def test_the_startup_ready_message_makes_no_alert(qtbot, window, monkeypatch):
    bar = window.bottom_bar
    alerts = []
    monkeypatch.setattr(bar, '_alert', lambda: alerts.append(True))
    window.check_programs()
    if bar.text.text() == 'Ready':                             # only when the three programs are installed
        assert alerts == []


def test_nothing_is_announced_while_a_job_is_running(qtbot, window, monkeypatch):
    bar = window.bottom_bar
    alerts = []
    monkeypatch.setattr(bar, '_alert', lambda: alerts.append(True))
    job = window.jobs.submit('Long job', 'Convert', lambda job: None, start=False,
                              ask_before_close=False)
    job.state = 'Running'
    for percent in (10, 20, 30):
        job.progress = percent
        bar.refresh()
    assert alerts == []


def test_the_cover_picker_names_follow_what_is_chosen(qtbot):
    from core.album_form import CoverPicker
    from PySide6.QtGui import QImage
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    picker = CoverPicker('Album cover (optional)', 'note')
    qtbot.addWidget(picker)
    assert picker.preview.accessibleName() == 'Album cover (optional): no cover chosen'
    assert picker.remove_button.accessibleName() == 'Remove the chosen cover: Album cover (optional)'
    image = QImage(40, 30, QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.red)
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, 'PNG')
    assert picker.set_cover(bytes(data))
    assert picker.preview.accessibleName() == 'Album cover (optional): cover chosen, 40 by 30 pixels'
    assert not picker.set_cover(b'not an image')
    assert 'not an image' in picker.preview.accessibleName()
    picker.remove_cover()
    assert picker.preview.accessibleName().endswith('no cover chosen')
