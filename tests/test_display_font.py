"""The display font's plain "." and ":" (design/doto_dots.py, v.8.10.0, VIS-17)."""
import pytest
from PySide6.QtGui import QRawFont

from core.fonts import FOLDER
from design import doto_dots

FONT = FOLDER / 'Doto-900.ttf'


def test_the_font_in_the_app_is_the_one_the_tool_makes():
    font = FONT.read_bytes()
    assert doto_dots.changed(font) == font
    assert doto_dots.checksum(font) == 0xB1B0AFBA           # a whole, undamaged font file


@pytest.mark.gui
def test_a_full_stop_is_one_dot_and_a_colon_two(qtbot):
    font = QRawFont(str(FONT), 1000)                        # 1000 px: one font unit is one pixel
    stop, colon, dash, digit = font.glyphIndexesForString('.:-1')
    box = font.boundingRect(stop)
    assert (box.left(), box.width(), box.height()) == pytest.approx((205, 90, 90), abs=3)
    box = font.boundingRect(colon)
    assert (box.left(), box.width(), box.height()) == pytest.approx((205, 90, 490), abs=3)
    advances = font.advancesForGlyphIndexes([stop, colon, dash, digit])
    assert len({round(advance.x()) for advance in advances}) == 1       # every character is still equally wide
