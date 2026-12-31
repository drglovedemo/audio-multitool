"""The visualizer's looks (v.8.37.0): the choices, the colours of a cover, the drawing, and Settings with its preview."""
from __future__ import annotations

import pytest
from PySide6.QtGui import QColor, QImage, QPainter

from app import texts
from core import covercolours, motion, settings, visuals
from tools.player import logic

DARK, LIGHT = QColor('#000000'), QColor('#ecebe7')


def picture(*colours):
    """A cover of stripes, all as wide."""
    image = QImage(300, 300, QImage.Format.Format_RGB32)
    painter = QPainter(image)
    for number, colour in enumerate(colours):
        painter.fillRect(number * 300 // len(colours), 0, 300, 300, QColor(colour))
    painter.end()
    return image


def contrast(colour, ground):
    a, b = sorted((covercolours.luminance(colour), covercolours.luminance(ground.getRgbF()[:3])), reverse=True)
    return (a + 0.05) / (b + 0.05)


# ----- the choices -----
def test_the_usual_look_is_that_of_before_and_damage_gives_it_too():
    assert visuals.look_of({}) == visuals.Look('bars', 'skin', 'normal', 'normal', visuals.OWN_COLOURS)
    assert visuals.look_of({'visualizer_shape': 'cube', 'visualizer_colour': 7, 'visualizer_size': 'thin', 'visualizer_speed': [],
                            'visualizer_colours': ['red', 'nonsense']}) == visuals.Look()
    assert (visuals.Look().step, visuals.Look().wide) == (10, 4) and visuals.MOVES['normal'] == (0.65, 0.20, 0.10)
    paint = visuals.paint_for(visuals.Look())
    for number in (0, 7, 40):                   # as opaque as in v.8.35.0
        assert paint.at(number / 41).alphaF() == pytest.approx(0.55 * (1 - number / 41) ** 1.1 + 0.05, abs=0.01)


def test_the_colours_chosen_are_the_colours_shown():
    own = ('#ff0000', '#0000ff')
    one = visuals.paint_for(visuals.Look(colour='one', own=own))
    two = visuals.paint_for(visuals.Look(colour='two', own=own))
    assert one.at(0).name() == one.at(1).name() == '#ff0000'
    assert two.at(0).name() == '#ff0000' and two.at(1).name() == '#0000ff' and two.at(1).alphaF() > 0.4
    skin = visuals.paint_for(visuals.Look(colour='skin'))
    assert visuals.paint_for(visuals.Look(colour='cover'), ()) == skin          # no cover
    assert one.towards(two, 0) == one and one.towards(two, 1) == two


# ----- the colours of a cover -----
@pytest.mark.parametrize('ground', [DARK, LIGHT])
@pytest.mark.parametrize('cover', [('#c2298a', '#0f8f8c', '#ffc04d'), ('#050510', '#070707'), ('#ffffff', '#000000'), ('#440036',),
                                   ('#e0aa78', '#aa442a', '#f4e8bd')])
def test_every_colour_can_be_seen_on_the_page(cover, ground):
    found = covercolours.of_cover(picture(*cover), ground)
    assert 2 <= len(found) <= 3 and all(contrast(colour, ground) >= 3 for colour in found)


def test_they_are_the_covers_own_and_differ():
    hues = {QColor.fromRgbF(*colour).hue() // 60 for colour in covercolours.of_cover(picture('#d02020', '#20b040', '#2040d0'), DARK)}
    assert hues == {0, 2, 3} or len(hues) == 3
    greys = covercolours.of_cover(picture('#ffffff', '#777777', '#101010'), DARK)
    assert all(max(colour) - min(colour) < 0.01 for colour in greys)
    assert covercolours.of_cover(QImage(), DARK) == covercolours.of_cover(None, DARK) == []


# ----- the drawing -----
def drawn(image, x, y):
    colour = image.pixelColor(x, y)
    return colour.red() - colour.green() > 40


@pytest.mark.gui
@pytest.mark.parametrize('shape', visuals.SHAPES)
def test_every_shape_draws_both_sides_alike(qtbot, shape):
    look = visuals.Look(shape, 'one', own=('#ff0000', '#ff0000'))
    images = []
    for towards in (-1, 1):
        side = visuals.Side(None, towards, look)
        qtbot.addWidget(side)
        side.resize(400, 100)
        side.show_levels([1.0] * 100)
        image = side.grab().toImage()
        images.append(image if towards > 0 else image.flipped())
        red = [y for y in range(100) if any(drawn(image, x, y) for x in range(400))]
        assert red and 70 < red[-1] - red[0] <= 100
        side.show_levels([])                    # nothing to hear: a line
        still = side.grab().toImage()
        assert not any(drawn(still, x, 20) for x in range(400))
        assert any(drawn(still, x, 50) for x in range(400))
        side.resize(5, 100)                     # no room: nothing, and no error
        side.grab()
    near = [[drawn(image, x, 50) for x in range(3, 40)] for image in images]
    assert any(near[0]) and any(near[1])


# ----- Settings -----
@pytest.fixture
def chosen(qtbot, isolated_settings):
    from app.visualizer_settings import VisualizerSettings
    from PySide6.QtWidgets import QVBoxLayout, QWidget
    holder = QWidget()
    qtbot.addWidget(holder)
    column = QVBoxLayout(holder)
    part = VisualizerSettings(settings.current())
    for row in part.rows:
        column.addWidget(row)
    part.holder = holder
    holder.resize(700, 400)
    holder.show()
    qtbot.waitExposed(holder)
    return part


def choose(box, key):
    box.setCurrentIndex(box.findData(key))


@pytest.mark.gui
def test_the_drop_down_switches_it_off_and_keeps_the_shape(chosen):
    choose(chosen.shape, 'wave')
    choose(chosen.speed, 'calm')
    assert logic.options()['visualizer'] is True and chosen.look() == visuals.Look('wave', speed='calm') == chosen.preview.look
    choose(chosen.shape, 'off')
    assert logic.options()['visualizer'] is False and not chosen.preview.isVisible() and not chosen.speed.isEnabled()
    choose(chosen.shape, 'wave')
    assert chosen.look().speed == 'calm' and chosen.preview.isVisible() and chosen.speed.isEnabled()


def test_low_beside_the_cover(qtbot):
    side = visuals.Side(None, 1)
    qtbot.addWidget(side)
    side.resize(600, 100)
    side.show_levels([1.0] * 60)
    usual = side.heights()
    assert usual[0] == max(usual) > 90
    side.set_look(visuals.Look(low=True), side.paint)
    assert side.heights()[20:] == usual[20:]                        # only beside the cover


def test_the_rise_beside_the_cover_goes_and_the_rest_stays(qtbot):
    side = visuals.Side(None, 1, visuals.Look(low=True))
    qtbot.addWidget(side)
    side.resize(650, 325)
    levels = [max(0.15, 0.7 - number * 0.045) + 0.04 * (number % 3) for number in range(65)]        # a strong bass
    side.show_levels(levels)
    even = side.heights()
    side.set_look(visuals.Look(), side.paint)
    usual = side.heights()
    assert usual[0] > 3 * max(usual[21:])                           # the slope it is about
    assert even[21:] == usual[21:] and all(a <= b for a, b in zip(even, usual))
    assert max(even[:21]) < 1.4 * max(usual[21:])
    side.set_look(visuals.Look(low=True), side.paint)
    side.show_levels([level * 0.5 if number < 13 else level for number, level in enumerate(levels)])
    assert side.heights()[0] < 0.95 * even[0]                       # a weaker beat is still seen
    side.show_levels([0.0] * 65)
    assert set(side.heights()) == {visuals.LINE}


@pytest.mark.gui
def test_low_beside_the_cover_is_a_switch(chosen):
    assert not chosen.low.isChecked() and chosen.preview.look.low is False
    chosen.low.click()
    assert chosen.look().low and chosen.preview.look.low and visuals.look_of(settings.current().section('player')).low
    choose(chosen.shape, 'off')
    assert not chosen.low.isEnabled()


@pytest.mark.gui
def test_someone_who_had_it_off_still_has(qtbot, isolated_settings):
    from app.visualizer_settings import VisualizerSettings
    settings.current().update_section('player', visualizer=False)
    part = VisualizerSettings(settings.current())
    for row in part.rows:
        qtbot.addWidget(row)
    assert part.shape.currentText() == texts.VISUALIZER_CHOICES['off'] and logic.options()['visualizer'] is False


@pytest.mark.gui
def test_colours_are_picked_live_and_cancel_puts_them_back(chosen):
    assert not any(swatch.isVisible() for swatch in chosen.swatches)
    choose(chosen.colour, 'one')
    assert [swatch.isVisible() for swatch in chosen.swatches] == [True, False]
    choose(chosen.colour, 'two')
    assert all(swatch.isVisible() for swatch in chosen.swatches)
    chosen.swatches[1].click()
    chosen.dialog.setCurrentColor(QColor('#12ab34'))
    assert chosen.look().own == (visuals.OWN_COLOURS[0], '#12ab34') == chosen.preview.look.own
    chosen.dialog.reject()
    assert chosen.look().own == visuals.OWN_COLOURS
    chosen.swatches[0].click()
    chosen.dialog.setCurrentColor(QColor('#12ab34'))
    chosen.dialog.accept()
    assert chosen.look().own == ('#12ab34', visuals.OWN_COLOURS[1])


@pytest.mark.gui
def test_the_preview_moves_only_while_it_is_seen(qtbot, chosen, monkeypatch):
    preview = chosen.preview
    assert not preview.timer.isActive() and preview._levels         # tests have no motion: a picture that stands still
    monkeypatch.setattr(motion, 'enabled', lambda: True)
    chosen.holder.hide()
    chosen.holder.show()
    assert preview.timer.isActive()
    before = list(preview._levels)
    qtbot.waitUntil(lambda: preview._levels != before, timeout=3000)
    chosen.holder.hide()
    assert not preview.timer.isActive()
