"""V5.2 animations: the shared helpers (core/motion.py) and each of the six animations, sampled in the middle and at the
end, interrupted half-way (it must still end in the right state with nothing left over), and switched off (Settings,
the computer's reduce-motion setting). Animations are switched on here only; every other test runs without them."""
from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QObject, QPoint, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QGraphicsOpacityEffect, QWidget

from core import motion, settings

pytestmark = pytest.mark.gui
MAX = 16777215                              # QWIDGETSIZE_MAX


@pytest.fixture
def moving(monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')


def middle(animation):
    animation.setCurrentTime(animation.duration() // 2)


def finish(animation):
    animation.setCurrentTime(animation.duration())


# ----- the helpers -----

def test_on_off_follows_the_setting_and_the_computers_reduce_motion(monkeypatch, isolated_settings):
    monkeypatch.setenv(motion.ENV, 'off')
    assert not motion.enabled()
    monkeypatch.delenv(motion.ENV)
    assert motion.enabled()                                   # default: on
    settings.current().set(motion.SETTING, False)
    assert not motion.enabled()
    settings.current().set(motion.SETTING, True)
    monkeypatch.setattr(motion, 'system_reduces_motion', lambda: True)
    assert not motion.enabled()


def test_a_tween_eases_out_ends_exactly_and_an_interrupted_one_carries_on(qtbot, moving):
    owner, seen, ended = QObject(), [], []
    first = motion.tween(owner, 'x', 0, 100, seen.append, done=lambda: ended.append('first'))
    assert first.duration() == motion.NORMAL and 120 <= motion.NORMAL <= 250
    middle(first)
    assert 50 < seen[-1] < 100                                 # ease-out: past half-way at half the time, no overshoot
    second = motion.tween(owner, 'x', seen[-1], 0, seen.append, done=lambda: ended.append('second'))
    finish(second)
    assert seen[-1] == 0 and ended == ['second']               # the first one's end never runs
    assert motion.running(owner, 'x') is None and max(seen) <= 100


def test_without_animation_everything_jumps_to_the_end(qtbot):
    owner, seen, ended = QObject(), [], []
    assert motion.tween(owner, 'x', 0, 100, seen.append, done=lambda: ended.append(True)) is None
    assert seen == [100] and ended == [True]


def test_fade_in_removes_its_effect_at_the_end(qtbot, moving):
    widget = QWidget()
    qtbot.addWidget(widget)
    widget.setVisible(False)
    animation = motion.fade_in(widget)
    middle(animation)
    effect = widget.graphicsEffect()
    assert isinstance(effect, QGraphicsOpacityEffect) and 0 < effect.opacity() < 1 and not widget.isHidden()
    finish(animation)
    assert widget.graphicsEffect() is None


# ----- the six animations -----

@pytest.fixture
def window(qtbot, moving, monkeypatch):
    from app.window import MainWindow
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1200, 800)
    win.show()
    qtbot.waitExposed(win)
    return win


def picture(colour):
    image = QImage(400, 400, QImage.Format.Format_RGB32)
    image.fill(QColor(colour))
    return image


def test_nothing_moves_while_the_window_opens(qtbot, window):
    assert not any(motion.running(w, key) for w in [window, *window.findChildren(QObject)]
                   for key in ('fade', 'cover', 'reveal', 'glide', 'drawer', 'page', 'slide', 'popup', 'hover'))
    assert all(w.graphicsEffect() is None for w in window.findChildren(QWidget))


def test_1_the_cover_cross_fades_to_the_next_songs(qtbot, window):
    window.show_tool('player')
    view = window.tool_widgets['player'].cover
    view.set_image(picture('#ff0000'))
    view.set_image(picture('#0000ff'), animate=True)
    animation = motion.running(view, 'cover')
    middle(animation)
    assert view._before is not None and 0 < view._fade < 1
    finish(animation)
    assert view._before is None and view._fade == 1 and view.has_image()
    view.set_image(None, animate=True)                         # no cover: fades to the quiet square
    finish(motion.running(view, 'cover'))
    assert not view.has_image() and view._before is None


def test_2_rapid_toggling_of_big_view_ends_right(qtbot, window):
    window.show_tool('converter')
    finish(motion.running(window.stack, 'page'))
    tab = window.tool_widgets['player']
    window.show_tool('player')
    finish(motion.running(window.stack, 'page'))
    tab.set_big_view(True)
    middle(motion.running(tab, 'page'))
    tab.set_big_view(False)
    tab.set_big_view(True)                                     # quickly back again
    animation = motion.running(tab, 'page')
    assert animation.duration() == motion.COVER
    finish(animation)
    assert tab.flight is None and not tab.cover.away and not tab.big_cover.away
    assert tab.big_panel.isVisible() and not tab.table.isVisible() and not tab.eq_panel.isVisible()
    assert not motion._blends


def test_3_the_equalizer_opens_and_closes_smoothly_and_can_turn_round(qtbot, window):
    panel = window.tool_widgets['player'].eq_panel
    window.show_tool('player')
    panel.toggle_sliders()
    animation = motion.running(panel, 'reveal')
    target = animation.endValue()
    middle(animation)
    assert panel.bands_fold.isVisible() and 0 < panel.bands_fold.maximumHeight() < target
    finish(animation)
    assert panel.bands_fold.isVisible() and panel.bands_fold.maximumHeight() == MAX
    qtbot.wait(20)                                             # the layout catches up, as between two clicks
    panel.toggle_sliders()                                     # close…
    middle(motion.running(panel, 'reveal'))
    half = panel.bands_fold.maximumHeight()
    assert 0 < half < target
    panel.toggle_sliders()                                     # …and open again half-way: from where it is
    again = motion.running(panel, 'reveal')
    assert again.startValue() == half
    finish(again)
    assert panel.bands_fold.isVisible() and panel.bands_fold.maximumHeight() == MAX
    assert panel.toggle_button.is_open()
    qtbot.wait(20)
    panel.toggle_sliders()
    finish(motion.running(panel, 'reveal'))
    assert not panel.bands_fold.isVisible() and panel.bands_fold.maximumHeight() == MAX


def test_4_sliders_glide_to_a_preset_but_never_while_dragged(qtbot, window):
    panel = window.tool_widgets['player'].eq_panel
    window.show_tool('player')
    panel.toggle_sliders()
    finish(motion.running(panel, 'reveal'))
    index = panel.preset_box.findText('Bass boost')
    panel.preset_box.setCurrentIndex(index)
    panel.preset_box.activated.emit(index)
    slider = panel.sliders[0]
    assert slider.value() == 6                                 # the sound changes at once; only the drawing glides
    middle(motion.running(slider, 'glide'))
    assert 0 < slider.drawn < 6
    finish(motion.running(slider, 'glide'))
    assert slider.drawn is None
    panel.reset()
    assert motion.running(slider, 'glide') is not None
    QTest.mousePress(slider, Qt.MouseButton.LeftButton, pos=QPoint(slider.width() // 2, int(slider._y(3))))
    assert motion.running(slider, 'glide') is None and slider.drawn is None and slider.value() == 3
    QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, pos=QPoint(slider.width() // 2, int(slider._y(3))))


def test_5_activity_slides_open_and_closed_and_turns_round(qtbot, window):
    window.toggle_drawer()
    animation = motion.running(window, 'drawer')
    target = animation.endValue()
    middle(animation)
    assert window.drawer.isVisible() and 0 < window.split.sizes()[1] < target
    finish(animation)
    assert window.split.sizes()[1] == pytest.approx(target, abs=1)
    assert window.drawer.minimumHeight() == window.drawer.MIN_HEIGHT
    window.toggle_drawer()                                     # close, and open again half-way
    middle(motion.running(window, 'drawer'))
    window.toggle_drawer()
    finish(motion.running(window, 'drawer'))
    assert window.drawer.isVisible() and window.split.sizes()[1] == pytest.approx(target, abs=1)
    window.toggle_drawer()
    finish(motion.running(window, 'drawer'))
    assert not window.drawer.isVisible() and window.drawer.minimumHeight() == window.drawer.MIN_HEIGHT


def test_sidebar_reverses_a_page_transition(qtbot, window):
    from tools.player.logic import PlayerTrack
    window.show_tool('converter')
    player, panel = window.tool_widgets['player'], window.player_panel
    player.queue.add([PlayerTrack(Path('song.mp3'), 'Song')])
    player.queue.select(0)
    player._state_changed('playing')
    animation = motion.running(panel, 'dock')
    assert animation.duration() == 200
    middle(animation)
    assert 0 < panel.graphicsEffect().opacity() < 1
    assert 0 < panel.outer.contentsMargins().top() < 12
    window.show_tool('player')
    middle(motion.running(panel, 'dock'))
    window.show_tool('converter')
    finish(motion.running(panel, 'dock'))
    assert panel.isVisible() and panel.graphicsEffect() is None
    assert panel.outer.contentsMargins().top() == 0
    window.show_tool('player')
    finish(motion.running(panel, 'dock'))
    assert panel.isHidden()


def test_status_dot_fades_and_a_new_message_restarts_it(window):
    bar = window.bottom_bar
    bar.show_message('Saved 1 song')
    assert bar.dot.isVisible() and bar.dot_timer.interval() == 4000
    bar.dot_timer.timeout.emit()
    middle(motion.running(bar.dot, 'status'))
    assert 0 < bar.dot.graphicsEffect().opacity() < 1
    bar.show_message('Saved 2 songs')
    assert bar.dot.isVisible() and bar.dot.graphicsEffect() is None and bar.dot_timer.isActive()
    bar.dot_timer.timeout.emit()
    finish(motion.running(bar.dot, 'status'))
    assert bar.dot.isHidden() and bar.currentMessage() == 'Saved 2 songs'


def test_with_animations_off_in_settings_nothing_moves(qtbot, window, monkeypatch, isolated_settings):
    monkeypatch.delenv(motion.ENV)
    window.settings_page.animations.setChecked(False)
    assert settings.current().get(motion.SETTING) is False
    window.toggle_drawer()
    panel = window.tool_widgets['player'].eq_panel
    panel.toggle_sliders()
    assert motion.running(window, 'drawer') is None and motion.running(panel, 'reveal') is None
    assert window.drawer.isVisible() and panel.bands_fold.isVisibleTo(panel) and panel.bands_fold.maximumHeight() == MAX


# ----- redesign step 6: pages, the sidebar marker, menus, hover -----

def test_the_sidebar_marker_slides_to_the_page_chosen(qtbot, window):
    nav = window.tabs
    first = nav.buttons[nav.currentIndex()]
    qtbot.waitUntil(lambda: nav.marker is not None and nav.marker.geometry().top() == first.y())
    window.show_tool('analyzer')
    target = nav.buttons[nav.currentIndex()]
    animation = motion.running(nav.marker, 'slide')
    assert animation.duration() == 200
    middle(animation)
    assert first.y() < nav.marker.y() < target.y()
    finish(animation)
    assert nav.marker.geometry() == target.geometry() and nav.marker.isVisible()


def test_the_marker_fades_over_to_settings_and_back(qtbot, window):
    """Between the tools and Settings the sidebar is empty: the marker does not fly through it."""
    nav = window.tabs
    window.show_tool('analyzer')
    finish(motion.running(nav.marker, 'slide'))
    player, settings = nav.buttons[nav.currentIndex()], nav.buttons[-1]
    for old, new in ((player, settings), (settings, player)):
        new.click()
        assert nav.marker.geometry() == new.geometry() and nav.marker_before.geometry() == old.geometry()      # no way in between
        animation = motion.running(nav.marker, 'slide')
        assert animation.duration() == 200
        middle(animation)
        coming, going = nav.marker.graphicsEffect().opacity(), nav.marker_before.graphicsEffect().opacity()
        assert 0 < coming < 1 and abs(coming + going - 1) < 0.01
        finish(animation)
        assert nav.marker.graphicsEffect() is None and not nav.marker_before.isVisible() and nav.marker.geometry() == new.geometry()


def test_another_page_while_the_marker_fades(qtbot, window):
    nav = window.tabs
    window.show_tool('player')
    nav.buttons[-1].click()
    window.show_tool('analyzer')
    window.show_tool('converter')
    assert motion.running(nav.marker, 'slide') is not None
    finish(motion.running(nav.marker, 'slide'))
    assert nav.marker.geometry() == nav.buttons[nav.currentIndex()].geometry() and nav.marker.graphicsEffect() is None
    assert not nav.marker_before.isVisible()


def test_a_menu_fades_in_right_in_its_place(qtbot, moving):
    from PySide6.QtWidgets import QMenu
    from core import style
    holder = QWidget()
    qtbot.addWidget(holder)
    holder.resize(200, 200)
    holder.show()
    menu = QMenu(holder)
    menu.addAction('Apple Music')
    style.round_menu(menu)
    assert menu.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)          # really round corners
    QTest.qWait(10)
    menu.popup(holder.mapToGlobal(QPoint(10, 10)))
    qtbot.waitUntil(menu.isVisible)
    animation = motion.running(menu, 'popup')
    assert animation is not None and animation.duration() == motion.MENU == 120
    place = menu.pos()
    middle(animation)
    assert menu.pos() == place                                  # (it moved 4 px until v.8.35.1: jitter)
    finish(animation)
    assert menu.windowOpacity() == 1.0
    menu.close()


def test_lists_and_menus_open_only_once(qapp):
    """Windows' own slide showed each list before the app faded it in (v.8.35.2)."""
    from core import style
    for effect in style.SYSTEM_EFFECTS:
        qapp.setEffectEnabled(effect, True)
    style.AppStyle().polish(qapp)
    assert not any(qapp.isEffectEnabled(effect) for effect in style.SYSTEM_EFFECTS)


def test_a_buttons_hover_colours_fade_in_three_steps(qtbot, moving):
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication
    from core import style, widgets
    button = widgets.button('Add files…')
    qtbot.addWidget(button)
    button.show()
    fade = style._hover_fade()
    fade.eventFilter(button, QEvent(QEvent.Type.Enter))
    animation = motion.running(button, 'hover')
    assert animation.duration() == motion.HOVER == 100 and button.property('hin') == '1'
    middle(animation)
    QApplication.processEvents()
    assert button.property('hin') == '2'
    finish(animation)
    assert button.property('hin') is None                     # the style sheet's own :hover look from here
    fade.eventFilter(button, QEvent(QEvent.Type.Leave))
    assert button.property('hout') == '2'
    fade.eventFilter(button, QEvent(QEvent.Type.MouseButtonPress))           # pressing ends it at once
    assert button.property('hout') is None and motion.running(button, 'hover') is None
    button.setCheckable(True)
    button.setChecked(True)
    fade.eventFilter(button, QEvent(QEvent.Type.Enter))                     # a checked button: its own look at once
    assert motion.running(button, 'hover') is None


def test_without_motion_buttons_menus_and_pages_jump(qtbot, monkeypatch):
    from PySide6.QtCore import QEvent
    from core import style, widgets
    monkeypatch.setenv(motion.ENV, 'off')
    button = widgets.button('Clear', role='ghost')
    qtbot.addWidget(button)
    style._hover_fade().eventFilter(button, QEvent(QEvent.Type.Enter))
    assert button.property('hin') is None and motion.running(button, 'hover') is None
    page = QWidget()
    qtbot.addWidget(page)
    page.show()
    with motion.blend(page):
        pass
    assert motion.running(page, 'page') is None and not motion._blends
    assert motion.popup_in(page) is None


# ----- new list rows fade in (v.8.2.0) -----

@pytest.fixture
def listing(qtbot, moving, monkeypatch):
    """A shown table like Download's (a cell widget per row), with the row fade-in on."""
    from PySide6.QtWidgets import QTableWidget
    from core import widgets
    monkeypatch.setattr(widgets, 'ROW_FADE_QUIET', 0.0)          # the tests run soon after the app started
    table = QTableWidget(0, 3)
    qtbot.addWidget(table)
    widgets.style_table(table)
    fade = widgets.fade_new_rows(table)
    assert widgets.fade_new_rows(table) is fade                   # once per list
    table.resize(520, 400)
    table.show()
    qtbot.waitExposed(table)
    return table, fade


def add_row(table, colour='#c03020'):
    from PySide6.QtWidgets import QTableWidgetItem
    from core import widgets
    row = table.rowCount()
    table.insertRow(row)
    item = QTableWidgetItem('')
    item.setBackground(QColor(colour))
    table.setItem(row, 0, item)
    table.setCellWidget(row, 2, widgets.CellProgress())          # made after the fade began, as Download does
    return row


def cell_colour(table, row, column):
    rect = table.visualRect(table.model().index(row, column))
    return QColor(table.viewport().grab().toImage().pixel(rect.center()))


def between(colour, start, end):
    return all(min(a, b) < c < max(a, b) for a, b, c in zip(QColor(start).getRgb()[:3], QColor(end).getRgb()[:3],
                                                              colour.getRgb()[:3]))


def test_a_new_row_fades_in_over_200_ms_and_nothing_is_left(qtbot, listing):
    from core import theme, widgets
    table, fade = listing
    add_row(table)
    animation = motion.running(fade, 'rows')
    assert animation is not None and animation.duration() == widgets.ROW_FADE_MS == 200
    background = theme.PALETTE['background']
    assert fade.opacity(0) == 0.0
    assert cell_colour(table, 0, 0).name() == background          # covered by the list's own colour…
    assert cell_colour(table, 0, 2).name() == background          # …its progress bar too
    middle(animation)
    assert 0.8 < fade.opacity(0) < 1.0                            # ease-out: most of the way at half the time
    assert between(cell_colour(table, 0, 0), background, '#c03020')
    finish(animation)
    QApplication.processEvents()
    assert fade.opacity(0) == 1.0 and fade._veil is None and motion.running(fade, 'rows') is None
    assert cell_colour(table, 0, 0).name() == '#c03020'
    qtbot.waitUntil(lambda: not [child for child in table.viewport().children()
                                 if isinstance(child, widgets._RowVeil)])           # the layer is deleted


def test_rows_added_during_a_fade_join_it_and_the_first_carries_on(qtbot, listing):
    table, fade = listing
    add_row(table)
    middle(motion.running(fade, 'rows'))
    first = fade.opacity(0)
    add_row(table)
    assert fade.opacity(0) == pytest.approx(first) and fade.opacity(1) == 0.0      # no jump back
    middle(motion.running(fade, 'rows'))
    assert first < fade.opacity(0) < 1.0 and 0.8 < fade.opacity(1) < 1.0
    finish(motion.running(fade, 'rows'))
    assert fade.opacity(0) == fade.opacity(1) == 1.0


def test_hundreds_of_rows_at_once_fade_only_the_first_ones(qtbot, listing):
    from core import widgets
    table, fade = listing
    table.setRowCount(300)                                          # one insertion of 300 rows
    assert len(fade._rows) == widgets.ROW_FADE_MAX
    assert fade.opacity(0) == 0.0 and fade.opacity(250) == 1.0      # the rest simply appear
    add_row(table)                                                  # while full: nothing more is followed
    assert len(fade._rows) == widgets.ROW_FADE_MAX
    finish(motion.running(fade, 'rows'))
    assert fade._rows == [] and fade._veil is None


def test_rows_simply_appear_without_motion_off_screen_and_at_start_up(qtbot, listing, monkeypatch):
    from core import widgets
    table, fade = listing
    monkeypatch.setenv(motion.ENV, 'off')
    add_row(table)
    assert motion.running(fade, 'rows') is None and fade._veil is None and fade.opacity(0) == 1.0
    monkeypatch.setenv(motion.ENV, 'on')
    monkeypatch.setattr(widgets, 'ROW_FADE_QUIET', 1e9)             # just after start-up
    add_row(table)
    assert motion.running(fade, 'rows') is None
    monkeypatch.setattr(widgets, 'ROW_FADE_QUIET', 0.0)
    table.hide()                                                    # another page is showing
    add_row(table)
    assert motion.running(fade, 'rows') is None and fade._veil is None
