"""The app icon (v.8.5.0): phosphor level bars and a light dot on the display strips' dark glass; three bars and no dot
when small."""
import struct
import sys

import pytest
from PySide6.QtGui import QColor

from core import theme

ALL_SIZES = (16, 24, 32, 48, 64, 128, 256)


def _is_bar(color: QColor) -> bool:
    """The phosphor green of the bars (#78f0cc), not the dark glass or the light dot."""
    return color.green() > 180 and color.red() < 170 and color.alpha() == 255


def _bar_count(size: int, y_fraction: float = 0.5) -> int:
    """How many separate bars the row at the middle of the icon crosses."""
    image = theme._draw_icon(size)
    y = int(size * y_fraction)
    runs, inside = 0, False
    for x in range(size):
        bar = _is_bar(image.pixelColor(x, y))
        runs += bar and not inside
        inside = bar
    return runs


@pytest.mark.parametrize('size', ALL_SIZES)
def test_icon_has_the_right_size_and_rounded_corners(qapp, size):
    image = theme._draw_icon(size)
    assert (image.width(), image.height()) == (size, size)
    assert image.pixelColor(0, 0).alpha() == 0 and image.pixelColor(size - 1, size - 1).alpha() == 0   # rounded corner
    assert image.pixelColor(size // 2, 1 + size // 16).alpha() == 255                                  # but a filled body


def test_app_icon_holds_every_size(qapp):
    sizes = {(s.width(), s.height()) for s in theme.app_icon().availableSizes()}
    assert {(n, n) for n in ALL_SIZES} <= sizes


def test_big_icon_has_four_bars_and_the_dot(qapp):
    assert _bar_count(128) == 4 and _bar_count(256) == 4
    for size in (32, 48, 128):                      # the dot sits upper right, light
        dot = theme._draw_icon(size).pixelColor(round(size * 97 / 128), round(size * 40 / 128))
        assert dot.name() == QColor(theme.P['on_primary']).name()


def test_small_icon_has_three_bars_and_no_dot(qapp):
    for size in (16, 20, 24):
        assert _bar_count(size) == 3
        image = theme._draw_icon(size)
        spot = image.pixelColor(round(size * 97 / 128), round(size * 40 / 128))   # where the dot would be
        assert spot.name() != QColor(theme.P['on_primary']).name()
        light = [image.pixelColor(x, y) for x in range(size) for y in range(size)
                 if image.pixelColor(x, y).alpha() == 255 and image.pixelColor(x, y).lightness() > 200]
        assert not light                           # nothing light at all: only phosphor bars on the dark glass


def test_icon_uses_the_palette(qapp):
    image = theme._draw_icon(64)
    assert image.pixelColor(32, 4).name() == QColor(theme.P['vfd_glass']).name()   # body
    assert any(_is_bar(image.pixelColor(x, 32)) for x in range(64))


def test_ico_file_holds_every_size(qapp, tmp_path):
    path = tmp_path / 'app.ico'
    assert theme.save_ico(path)
    data = path.read_bytes()
    reserved, kind, count = struct.unpack('<HHH', data[:6])
    assert (reserved, kind, count) == (0, 1, len(theme.ICO_SIZES))
    sizes = [struct.unpack('<BBBBHHII', data[6 + 16 * i:22 + 16 * i])[0] or 256 for i in range(count)]
    assert sizes == list(theme.ICO_SIZES)
    assert data[data.rindex(b'\x89PNG'):][:4] == b'\x89PNG'           # the 256 px size is stored as PNG


@pytest.mark.skipif(sys.platform != 'darwin', reason='needs the Mac program iconutil')
def test_icns_file_is_written(qapp, tmp_path):
    path = tmp_path / 'app.icns'
    assert theme.save_icns(path)
    assert path.stat().st_size > 1000 and path.read_bytes()[:4] == b'icns'


def test_the_mac_icon_leaves_an_empty_margin_so_it_does_not_look_too_big(qapp):
    """macOS draws icons about 80 % of the canvas; the Mac Dock and .icns use ``theme.MAC_ICON_MARGIN``."""
    plain, mac = theme._draw_icon(128), theme._draw_icon(128, theme.MAC_ICON_MARGIN)
    edge = round(128 * theme.MAC_ICON_MARGIN)
    assert plain.pixelColor(64, 1).alpha() == 255                       # the normal icon touches the top edge
    assert mac.pixelColor(64, edge - 2).alpha() == 0 and mac.pixelColor(64, edge + 3).alpha() == 255
    assert mac.pixelColor(edge - 2, 64).alpha() == 0 and mac.pixelColor(127 - edge + 2, 64).alpha() == 0
