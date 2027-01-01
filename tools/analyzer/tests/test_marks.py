"""The thin marks of DJ sets and of the cards to choose from can be seen in every skin (v.9.2.1). Which colours stand out enough:
``tests/test_skins.py``; here: that the marks are really painted in them."""
from __future__ import annotations

import pytest
from PySide6.QtGui import QColor

from core import skins, theme

pytestmark = pytest.mark.gui
LOOKS = [(skin, mode) for skin in skins.NAMES for mode in ('light', 'dark')]


@pytest.fixture(params=LOOKS, ids='-'.join)
def palette(qapp, request):
    skin, mode = request.param
    theme.apply(mode, skin=skin)
    yield theme.PALETTE
    theme.apply('light', skin=skins.DEFAULT)
    theme.plain()


def colours(widget, qtbot, size) -> set[str]:
    qtbot.addWidget(widget)
    widget.resize(*size)
    image = widget.grab().toImage()
    return {image.pixelColor(x, y).name() for y in range(image.height()) for x in range(image.width())}


def name(colour: str) -> str:
    return QColor(colour).name()


def test_a_knobs_pointer_and_ring(palette, qtbot):
    from tools.analyzer.live.knob import SIZE, Knob
    knob = Knob('', lambda _turn: '')               # (no words: they could have the same colours)
    assert {name(palette['key_ink']), name(palette['track'])} <= colours(knob, qtbot, (60, SIZE))


def test_the_line_for_a_transitions_length(palette, qtbot):
    from tools.analyzer.live.mixlength import MixLength
    line = MixLength()
    line.show_length(16, False, 32, 0.5)
    assert {name(palette['mark']), name(palette['track'])} <= colours(line, qtbot, (300, line.sizeHint().height()))


def test_the_rest_of_the_wave(palette, qtbot):
    from tools.analyzer.live.wave import Wave
    wave = Wave()
    wave.length, wave.at = 100.0, 50.0
    wave.bars = lambda: [1.0] * 60
    assert name(palette['track']) in colours(wave, qtbot, (200, 40))


def test_the_chosen_card(palette, qtbot):
    from core.picturecard import PictureCard

    class Card(PictureCard):
        def paint_picture(self, painter, box):
            pass
    card = Card('', '')
    card.setChecked(True)
    qtbot.addWidget(card)
    card.resize(180, 160)
    image = card.grab().toImage()
    assert image.pixelColor(90, 1).name() == name(palette['mark'])
