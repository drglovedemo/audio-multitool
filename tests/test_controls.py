"""Redesign step 1 (v.8.1.0): the Studio amber palette's contrasts, the three button kinds, one control height, the
Switch, painted check boxes and the rounded drop-down lists (core/theme.py, core/widgets.py, core/style.py)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QLineEdit, QListWidget, QListWidgetItem, QSpinBox,
                               QWidget)

from core import motion, style, system, theme, widgets

from .test_access import close, contrast

pytestmark = pytest.mark.gui
P = theme.PALETTE


# ---------- palette: measured contrasts (text 4.5:1, controls and focus 3:1) ----------

def test_the_palette_is_hifi_silver():
    """v.8.5.0 (owner's choice, DESIGN.md): light aluminium, ink-black keys, a teal focus/playing colour."""
    assert (P['background'], P['primary'], P['text'], P['teal']) == ('#e3e4e0', '#1b1d1e', '#1b1d1e', '#0b6e58')
    assert theme.WARNING == '#7a4b00' and theme.OK == P['ok'] == P['teal'] != P['primary']
    assert 'amber' not in theme.QSS.lower()


@pytest.mark.parametrize('text, back', [
    ('text', 'background'), ('text', 'surface'), ('text', 'raised'), ('text', 'hover'), ('text', 'nav_active'),
    ('text', 'menu_hover'), ('warning', 'selection'),
    ('text', 'selection'), ('text', 'changed'), ('text', 'changed_selected'), ('muted', 'background'),
    ('muted', 'surface'), ('muted', 'raised'), ('on_primary', 'primary'), ('on_primary', 'primary_hover'),
    ('danger', 'background'), ('ok', 'background'), ('warning', 'background'), ('warning', 'changed'),
    ('primary', 'background'), ('primary', 'surface')])
def test_text_reaches_four_and_a_half_to_one(text, back):
    assert contrast(P[text], P[back]) >= 4.5, f'{text} on {back}: {contrast(P[text], P[back]):.2f}'


@pytest.mark.parametrize('part, back', [
    ('muted', 'background'), ('muted', 'surface'),           # check box and switch outline when off; hover outline
    ('primary', 'background'), ('primary', 'surface'),       # switch on, ticked box, progress, the sidebar marker
    ('text', 'background'), ('text', 'surface'),             # hovered outlines
    ('control_border', 'background'), ('control_border', 'surface')])
def test_controls_and_focus_reach_three_to_one(part, back):
    assert contrast(P[part], P[back]) >= 3.0


def test_selected_rows_use_a_quiet_tint_that_differs_from_edited_rows():
    assert contrast(P['selection'], P['background']) < 1.5          # quiet: not the main colour
    hue = QColor(P['changed']).hsvHue()
    assert QColor(P['selection']).hsvSaturation() < QColor(P['changed']).hsvSaturation()
    assert 25 <= hue <= 45                                          # edited rows keep a warm tint


# ---------- buttons and inputs ----------

@pytest.fixture
def app_style(qapp):
    """The app's own style (as app.main sets it) with the style sheet; put back afterwards."""
    old_style, old_sheet = qapp.style().name(), qapp.styleSheet()
    qapp.setStyle(style.AppStyle())
    qapp.setStyleSheet(theme.QSS)
    yield qapp
    qapp.setStyleSheet(old_sheet)
    qapp.setStyle(old_style)


def test_buttons_text_boxes_and_drop_downs_share_one_height(qtbot, app_style):
    controls = [widgets.button('Add files…'), widgets.button('Download', role='primary'),
                widgets.button('Clear', role='ghost'), widgets.button('Remove', role='danger'),
                QLineEdit('https://'), QComboBox(), QSpinBox()]
    controls[-2].addItems(['Original quality'])
    off = widgets.button('Send to Library')
    off.setEnabled(False)
    heights = {control.sizeHint().height() for control in controls + [off]}
    if system.IS_WINDOWS:
        assert heights == {28}
    else:
        # GitHub's Mac draws text off screen much larger than a real Mac (32-38 px seen there, v.8.1.0), so only the
        # lower limit is checked; on a real Mac's smaller text the minimum heights hold them all at 28 (check by eye).
        assert min(heights) >= 28


def edge_pixels(widget) -> set[str]:
    """Colours on the left edge of a widget (where its outline is), read from its page's picture so a see-through
    button shows the page behind it."""
    image = widget.parentWidget().grab().toImage()
    box = widget.geometry()
    return {QColor(image.pixel(box.left(), y)).name() for y in range(box.top() + 4, box.bottom() - 4)}


def test_a_disabled_button_is_flat_and_grey_and_a_quiet_one_has_no_outline(qtbot, app_style):
    page = QWidget()
    widgets.page(page)
    qtbot.addWidget(page)
    quiet = widgets.button('Clear', role='ghost')
    off = widgets.button('Clear', role='ghost')
    off.setEnabled(False)
    for number, button in enumerate((quiet, off)):
        button.setParent(page)
        button.move(10, 10 + 40 * number)
    page.show()
    qtbot.waitExposed(page)
    assert edge_pixels(quiet) <= {P['background']}                 # no outline at rest
    assert edge_pixels(off) <= {P['background']}                   # disabled and quiet: still no outline
    assert 'dashed' not in theme.QSS                               # v.8.5.0: never a dashed outline
    disabled = theme.QSS.split('QPushButton:disabled')[1].split('}')[0]
    assert P['faint'] in disabled and P['background'] in disabled  # flat ground-coloured fill, grey words


def test_hovering_a_normal_button_lightens_it_and_darkens_its_outline():
    rule = theme.QSS.split('QPushButton:hover {')[1].split('}')[0]
    assert P['line_strong'] in rule and P['panel_hover'] in rule


# ---------- the switch ----------

def test_a_switch_names_itself_and_jumps_without_motion(qtbot):
    switch = widgets.Switch('Equalizer')
    qtbot.addWidget(switch)
    assert switch.accessibleName() == 'Equalizer' and switch.isCheckable() and not switch.isChecked()
    assert switch.focusPolicy() == Qt.FocusPolicy.TabFocus
    assert switch.sizeHint().width() > widgets.Switch().sizeHint().width()       # room for its text
    switch.show()
    qtbot.waitExposed(switch)
    switch.setChecked(True)
    assert switch.thumb_position() == 1.0                     # tests run without animation
    assert widgets.Switch('On', checked=True).thumb_position() == 1.0


def test_the_thumb_slides_in_150_ms_and_ends_in_place_when_toggled_quickly(qtbot, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    switch = widgets.Switch('Limiter')
    qtbot.addWidget(switch)
    switch.show()
    qtbot.waitExposed(switch)
    switch.setChecked(True)
    animation = motion.running(switch, 'thumb')
    assert animation is not None and animation.duration() == motion.QUICK == 150
    animation.setCurrentTime(75)
    assert 0 < switch.thumb_position() < 1
    switch.setChecked(False)                                  # back before it got there: starts from where it is
    again = motion.running(switch, 'thumb')
    again.setCurrentTime(again.duration())
    assert switch.thumb_position() == 0.0 and motion.running(switch, 'thumb') is None


def test_a_hidden_switch_never_animates(qtbot, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    switch = widgets.Switch('Hidden')
    qtbot.addWidget(switch)
    switch.setChecked(True)
    assert switch.thumb_position() == 1.0 and motion.running(switch, 'thumb') is None


def test_space_toggles_a_switch_and_its_colours_follow(qtbot, app_style):
    switch = widgets.Switch('Equalizer')
    qtbot.addWidget(switch)
    switch.show()
    qtbot.waitExposed(switch)
    switch.setFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(switch, Qt.Key.Key_Space)
    assert switch.isChecked()
    image = switch.grab().toImage()
    middle = image.height() // 2
    track = QColor(image.pixel(switch.MARGIN + 6, middle))
    assert close(track, P['primary'], 12) or close(track, P['primary_hover'], 12)
    switch.setEnabled(False)
    image = switch.grab().toImage()
    assert not close(QColor(image.pixel(switch.MARGIN + 6, middle)), P['primary'], 30)


# ---------- check boxes ----------

def colours_in(widget) -> set[str]:
    image = widget.grab().toImage()
    return {QColor(image.pixel(x, y)).name() for x in range(image.width()) for y in range(image.height())}


def has(colours, expected, tolerance=6) -> bool:
    return any(close(QColor(colour), expected, tolerance) for colour in colours)


def test_a_ticked_check_box_is_filled_and_shows_a_check_mark(qtbot, app_style):
    box = QCheckBox('Mark as Explicit')
    qtbot.addWidget(box)
    box.show()
    qtbot.waitExposed(box)
    def middle():                      # a spot inside the box, clear of the mark (the words are ink too)
        image = box.grab().toImage()
        return QColor(image.pixel(4 + style.BOX * 3 // 8, image.height() // 2 - style.BOX // 4))
    assert close(middle(), P['field'], 6)
    box.setChecked(True)
    colours = colours_in(box)
    assert box.property('check_shown') == 1.0                # tests run without animation: no in-between
    assert close(middle(), P['primary'], 6) and has(colours, P['on_primary'])  # the box and its mark


def test_a_check_box_fills_in_100_ms_with_motion_on(qtbot, app_style, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    box = QCheckBox('Include online tests')
    qtbot.addWidget(box)
    box.show()
    qtbot.waitExposed(box)
    box.grab()                                                # its first picture: never animated
    assert motion.running(box, 'check') is None
    box.setChecked(True)
    box.grab()                                                # (off screen, Qt paints when asked for a picture)
    animation = motion.running(box, 'check')
    assert animation is not None and animation.duration() == style.CHECK_MS == 100
    animation.setCurrentTime(50)
    assert 0 < box.property('check_shown') < 1
    animation.setCurrentTime(100)
    assert box.property('check_shown') == 1.0


def test_check_boxes_inside_lists_get_the_check_mark_too(qtbot, app_style):
    listing = QListWidget()
    qtbot.addWidget(listing)
    item = QListWidgetItem('01 Intro')
    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
    item.setCheckState(Qt.CheckState.Checked)
    listing.addItem(item)
    listing.resize(240, 80)
    listing.show()
    qtbot.waitExposed(listing)
    colours = colours_in(listing)
    assert has(colours, P['primary']) and has(colours, P['on_primary'])


def test_the_check_mark_can_be_drawn_part_way():
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QImage, QPainter
    counts = []
    for amount in (0.0, 0.5, 1.0):
        image = QImage(40, 40, QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.black)
        painter = QPainter(image)
        style.draw_mark(painter, QRectF(4, 4, 32, 32), '#ffffff', amount)
        painter.end()
        counts.append(sum(QColor(image.pixel(x, y)).red() > 128 for x in range(40) for y in range(40)))
    assert counts[0] == 0 < counts[1] < counts[2]


# ---------- drop-down lists ----------

def test_a_drop_down_opens_as_a_rounded_list_wide_enough_for_its_items(qtbot, app_style):
    combo = QComboBox()
    combo.addItems(['Original quality (no re-encoding)', 'Best', 'Small'])
    combo.setCurrentIndex(1)
    combo.setMinimumWidth(10)
    combo.resize(90, 32)
    qtbot.addWidget(combo)
    combo.show()
    qtbot.waitExposed(combo)
    assert not isinstance(combo.itemDelegate(), style.ComboItems)   # nothing is made before it is first opened
    QTest.mouseClick(combo, Qt.MouseButton.LeftButton)                 # opens it
    assert isinstance(combo.itemDelegate(), style.ComboItems)
    popup = combo.view().window()
    assert popup.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert popup.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    qtbot.waitUntil(popup.isVisible)
    try:
        view = combo.view()
        assert view.viewport().width() >= view.sizeHintForColumn(0)       # the longest name is not cut short
        current = view.visualRect(combo.model().index(1, 0))
        image = view.viewport().grab().toImage()
        marks = [QColor(image.pixel(x, y)) for x in range(current.left(), current.left() + 26)
                 for y in range(current.top(), current.bottom())]
        assert any(close(colour, P['primary'], 20) for colour in marks)   # the check beside the current item
        combo.hidePopup()
        QTest.keyClick(combo, Qt.Key.Key_F4)                           # opening by key works the same way
        qtbot.waitUntil(popup.isVisible)
    finally:
        combo.hidePopup()
    QApplication.processEvents()


def test_a_switch_set_with_its_signals_blocked_still_moves_its_thumb(qtbot):
    """A page showing a remembered setting (or the Limiter staying on) blocks the signals: the thumb follows anyway."""
    switch = widgets.Switch('Limiter', checked=True)
    qtbot.addWidget(switch)
    switch.blockSignals(True)
    switch.setChecked(False)
    switch.blockSignals(False)
    assert switch.thumb_position() == 0.0


def test_a_fold_button_is_quiet_and_its_chevron_turns_when_open(qtbot, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    fold = widgets.FoldButton('Adjust bands')
    qtbot.addWidget(fold)
    assert fold.property('role') == 'ghost' and fold.accessibleName() == 'Adjust bands' and not fold.icon().isNull()
    fold.show()
    qtbot.waitExposed(fold)
    fold.set_open(True)
    animation = motion.running(fold, 'chevron')
    assert animation is not None and animation.duration() == motion.NORMAL
    animation.setCurrentTime(animation.duration())
    assert fold.angle() == 90 and fold.is_open() and fold.accessibleDescription() == 'Open'
    monkeypatch.setenv(motion.ENV, 'off')
    fold.set_open(False)
    assert fold.angle() == 0 and fold.text() == 'Adjust bands'


def test_menus_and_lists_are_rounded_and_light_up_the_item_under_the_mouse(qtbot, app_style):
    """Owner's request with redesign step 6: the open menu has round corners (see-through around them) and the item
    under the mouse is clearly lit, in menus and drop-down lists alike."""
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QMenu, QWidget
    holder = QWidget()
    qtbot.addWidget(holder)
    holder.show()
    menu = QMenu(holder)
    for text in ('One', 'Two', 'Three'):
        menu.addAction(text)
    menu.popup(holder.mapToGlobal(QPoint(20, 20)))
    qtbot.waitUntil(menu.isVisible)
    assert menu.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    menu.setActiveAction(menu.actions()[1])
    QApplication.processEvents()
    image = menu.grab().toImage()
    lit, plain = menu.actionGeometry(menu.actions()[1]), menu.actionGeometry(menu.actions()[0])
    assert close(QColor(image.pixel(lit.center().x() + 30, lit.center().y())), P['menu_hover'], 3)
    assert close(QColor(image.pixel(plain.center().x() + 30, plain.center().y())), P['raised'], 3)
    assert QColor.fromRgba(image.pixel(0, 0)).alpha() == 0                      # a round corner, not a square one
    menu.close()
    assert P['menu_hover'] in theme.QSS.split('QComboBox QAbstractItemView::item:hover')[1].split('}')[0]


def test_every_button_kind_has_two_in_between_hover_looks():
    for selector in ('QPushButton', 'QPushButton[role="primary"]', 'QPushButton[role="ghost"]',
                     'QPushButton[role="icon"]', 'QPushButton[role="danger"]', 'QPushButton[role="segment"]',
                     'QPushButton[nav="true"]', 'QPushButton[role="caption"]', 'QPushButton[role="caption_close"]',
                     'QToolButton[navmenu="true"]'):
        for step in (1, 2):
            assert f'{selector}[hin="{step}"]:hover, {selector}[hout="{step}"]' in theme.QSS


def test_tooltips_have_really_round_corners(qtbot, app_style):
    """v.8.2.0 (owner's request): a see-through tooltip window, so only the style sheet's rounded frame shows."""
    from PySide6.QtWidgets import QToolTip
    holder = widgets.button('Mini player')
    qtbot.addWidget(holder)
    holder.show()
    qtbot.waitExposed(holder)
    QToolTip.showText(holder.mapToGlobal(QPoint(5, 5)), 'Show the full window\nShortcut: Ctrl+Shift+M', holder)
    tips = [w for w in QApplication.topLevelWidgets() if w.inherits('QTipLabel')]
    assert len(tips) == 1
    tip = tips[0]
    assert tip.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert tip.windowFlags() & Qt.WindowType.NoDropShadowWindowHint
    image = tip.grab().toImage()
    assert QColor.fromRgba(image.pixel(0, 0)).alpha() == 0                  # a round corner, not a square one
    assert close(QColor(image.pixel(tip.width() // 2, 2)), P['text'], 3)     # inside: the tooltip's own (ink) shade
    assert 'border-radius: 4px' in theme.QSS.split('QToolTip {')[1].split('}')[0]
    QToolTip.hideText()


def test_a_tooltip_is_hardly_larger_than_its_words(qtbot, app_style):
    """v.8.37.0 (owner's request): Qt counts the padding twice, so 5 and 8 px had become 16 and 20."""
    from PySide6.QtWidgets import QToolTip, QWidget
    from shiboken6 import isValid
    from tools.player import look
    for own in ('', look.display_sheet()):              # the Player's seek bar has a sheet of its own
        holder = QWidget()
        qtbot.addWidget(holder)
        holder.setStyleSheet(own)
        holder.show()
        qtbot.waitExposed(holder)
        QToolTip.showText(holder.mapToGlobal(QPoint(5, 5)), '0:09', holder)
        [tip] = [w for w in QApplication.topLevelWidgets() if w.inherits('QTipLabel') and w.isVisible()]
        words = tip.fontMetrics()
        assert tip.width() - words.horizontalAdvance('0:09') <= 20 and tip.height() - words.height() <= 12
        QToolTip.hideText()
        qtbot.waitUntil(lambda tip=tip: not isValid(tip) or not tip.isVisible(), timeout=3000)


def test_text_drop_down_and_number_boxes_fade_their_hover_outline(qtbot, app_style, monkeypatch):
    """v.8.2.0: the outline brightens (and dims again) in two in-between steps over 100 ms, sampled at each step and at
    the end; at once without motion."""
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QHBoxLayout, QWidget
    monkeypatch.setenv(motion.ENV, 'on')
    holder = QWidget()
    qtbot.addWidget(holder)
    row = QHBoxLayout(holder)
    edit, combo, spin, editable = QLineEdit('https://'), QComboBox(), QSpinBox(), QComboBox()
    combo.addItems(['MP3'])
    editable.setEditable(True)
    for box in (edit, combo, spin, editable):
        row.addWidget(box)
    holder.show()
    qtbot.waitExposed(holder)
    assert all(box.property('hover_fade') for box in (edit, combo, spin, editable))     # the app's style gave it
    assert not editable.lineEdit().property('hover_fade')          # inside a box: the box draws the outline

    def outline(box):
        return QColor(box.grab().toImage().pixel(box.width() // 2, 0))

    def step_colour(step):
        return theme.mix(P['control_border'], P['text'], step / 3)

    fade = style._hover_fade()
    assert close(outline(edit), P['control_border'], 3)
    edit.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, True)      # as if the mouse came
    fade.eventFilter(edit, QEvent(QEvent.Type.Enter))
    animation = motion.running(edit, 'hover')
    assert animation.duration() == motion.HOVER == 100 and edit.property('hin') == '1'
    assert close(outline(edit), step_colour(1), 3)
    animation.setCurrentTime(60)                                    # past half-way
    assert edit.property('hin') == '2' and close(outline(edit), step_colour(2), 3)
    animation.setCurrentTime(100)
    assert edit.property('hin') is None and close(outline(edit), P['text'], 3)      # the style sheet's :hover
    edit.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, False)
    fade.eventFilter(edit, QEvent(QEvent.Type.Leave))
    assert edit.property('hout') == '2' and close(outline(edit), step_colour(2), 3)
    motion.running(edit, 'hover').setCurrentTime(100)
    assert edit.property('hout') is None and close(outline(edit), P['control_border'], 3)
    for box in (combo, spin):                                       # the same steps for the other two kinds
        fade.eventFilter(box, QEvent(QEvent.Type.Leave))
        assert box.property('hout') == '2' and close(outline(box), step_colour(2), 3)
        fade.eventFilter(box, QEvent(QEvent.Type.FocusIn))         # clicked into: its own look at once
        assert box.property('hout') is None and motion.running(box, 'hover') is None
    monkeypatch.setenv(motion.ENV, 'off')                           # no motion: no steps
    fade.eventFilter(combo, QEvent(QEvent.Type.Enter))
    assert combo.property('hin') is None and motion.running(combo, 'hover') is None


# ----- the owner's button rule (11 December 2026, docs/design.md): rounded corners and a hover fade on every button -----

def test_buttons_keep_rounded_corners_except_where_they_join():
    """Buttons are round (4 px, 2 px for small ones, v.8.5.0) unless a rule takes it away; only these may: where two buttons join (segments, the split
    button) and the Windows window buttons, which stay square like Windows' own."""
    import re
    allowed = {'QPushButton[role="segment"]', 'QPushButton[role="caption"], QPushButton[role="caption_close"]',
               'QPushButton[split="main"]', 'QPushButton[split="arrow"]'}
    rules = re.findall(r'([^{}]*)\{([^{}]*)\}', re.sub(r'/\*.*?\*/', '', theme.QSS, flags=re.S))
    square = {' '.join(selector.split()) for selector, body in rules
              if re.search(r'radius:\s*0', body) and re.search(r'QPushButton|QToolButton', selector)}
    assert square <= allowed, square - allowed
    base = next(body for selector, body in rules if selector.strip() == 'QPushButton')
    assert 'border-radius: 4px' in base
    assert 'border-radius: 2px' in next(body for selector, body in rules
                                        if selector.strip() == 'QToolButton[navmenu="true"]')


def test_every_button_in_the_window_fades_its_hover_look(qtbot, app_style, monkeypatch):
    from PySide6.QtWidgets import QAbstractButton, QFileDialog, QPushButton, QToolButton
    from app.window import MainWindow
    from app.visualizer_settings import Swatch
    from core.picturecard import PictureCard          # (the skins and the button layouts: they fade themselves)
    from tools.analyzer.live.mixkey import MixKey     # (it fades itself too: tools/analyzer/tests/test_transitions.py)
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    buttons = win.findChildren(QAbstractButton)
    for button in buttons:
        button.ensurePolished()
    missing = [f'{type(b).__name__} {b.text() or b.accessibleName()!r}' for b in buttons
               if isinstance(b, (QPushButton, QToolButton)) and not b.property('hover_fade')]
    assert missing == []
    assert any(isinstance(b, QToolButton) for b in buttons)            # the sidebar's ▾ is among them
    kinds = {b.metaObject().className() for b in buttons
             if not isinstance(b, (QPushButton, QToolButton, widgets.Switch, PictureCard, Swatch, MixKey, QCheckBox))}
    assert kinds <= {'QTableCornerButton', '_Choice'}, kinds        # a new kind of button needs its own fade (Qt's table corner is the headers'
                                                                    # empty corner, and live/mixtiles.py's _Choice paints nothing: no button anyone sees)


def test_a_switch_fades_its_hover_colours(qtbot, app_style, monkeypatch):
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QEnterEvent
    monkeypatch.setenv(motion.ENV, 'on')
    switch = widgets.Switch('Equalizer')
    qtbot.addWidget(switch)
    switch.show()
    qtbot.waitExposed(switch)
    point = QPointF(5, 5)
    switch.enterEvent(QEnterEvent(point, point, point))
    animation = motion.running(switch, 'hover')
    assert animation.duration() == motion.HOVER == 100 and switch.hover_amount() < 1.0
    animation.setCurrentTime(animation.duration())
    assert switch.hover_amount() == 1.0
    switch.leaveEvent(QEvent(QEvent.Type.Leave))
    motion.running(switch, 'hover').setCurrentTime(100)
    assert switch.hover_amount() == 0.0
    monkeypatch.setenv(motion.ENV, 'off')                              # without motion it jumps
    switch.enterEvent(QEnterEvent(point, point, point))
    assert switch.hover_amount() == 1.0 and motion.running(switch, 'hover') is None
