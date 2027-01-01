"""The app icon (v.8.11.1): a white waveform and a grey dot on black; three bars and no dot when small."""
import struct
import sys
from pathlib import Path

import pytest
from PySide6.QtGui import QColor

from core import theme

ALL_SIZES = (16, 24, 32, 48, 64, 128, 256)


def _is_bar(color: QColor) -> bool:
    """The near-white of the bars, not the black ground or the grey dot."""
    return color.lightness() > 200 and color.alpha() == 255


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
    for size in (32, 48, 128):                      # the dot sits upper right, grey
        dot = theme._draw_icon(size).pixelColor(round(size * 97 / 128), round(size * 40 / 128))
        assert dot.name() == theme.LOGO[2]


def test_small_icon_has_three_bars_and_no_dot(qapp):
    for size in (16, 20, 24):
        assert _bar_count(size) == 3
        image = theme._draw_icon(size)
        spot = image.pixelColor(round(size * 97 / 128), round(size * 40 / 128))   # where the dot would be
        assert spot.name() == theme.LOGO[0]


def test_icon_uses_the_logo_colours(qapp):
    image = theme._draw_icon(64)
    assert image.pixelColor(32, 4).name() == theme.LOGO[0]   # body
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


def test_the_mac_icon_in_git_is_the_design_and_complete():
    """v.8.32.0: the design (Icon Composer) and what Apple's tools made of it stand beside each other."""
    import json
    from packager import mac_icon
    for name, text in mac_icon.files().items():
        assert (mac_icon.SOURCE / name).read_bytes() == text.encode(), f'{name}: run packager/mac_icon.py and compile again'
    document = json.loads(mac_icon.files()['icon.json'])
    looks = {one.get('appearance') for group in document['groups'] for one in group['layers'][0]['fill-specializations']}
    assert looks == {None, 'dark', 'tinted'} and [group['layers'][0]['name'] for group in document['groups']] == ['dot', 'bars']
    assert (mac_icon.FOLDER / 'Assets.car').read_bytes()[:8] == b'BOMStore'
    icns, at, kinds = (mac_icon.FOLDER / 'AppIcon.icns').read_bytes(), 8, set()
    assert icns[:4] == b'icns' and struct.unpack('>I', icns[4:8])[0] == len(icns)
    while at < len(icns):
        kinds.add(icns[at:at + 4])
        at += struct.unpack('>I', icns[at + 4:at + 8])[0]
    assert {b'ic09', b'ic10'} <= kinds                                  # 512 and 1024 px, for large previews


def test_git_does_not_leave_the_mac_icon_out():
    """The rule against .icns files in .gitignore did once, before v.8.32.0 went out: the Mac build had no icon."""
    import subprocess
    from packager import mac_icon
    for name in ('Assets.car', 'AppIcon.icns', 'AppIcon.icon/icon.json'):
        ignored = subprocess.run(['git', 'check-ignore', '-q', str(mac_icon.FOLDER / name)], cwd=mac_icon.FOLDER, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        assert ignored.returncode == 1, name


def test_the_packaged_mac_app_gets_both_icons():
    from packager import recipe
    assert recipe.info_plist()['CFBundleIconName'] == 'AppIcon'
    assert [(Path(source).name, folder) for source, folder in recipe.mac_icon_datas(True)] == [('Assets.car', '.')]
    assert recipe.mac_icon_datas(False) == []
    spec = (recipe.ROOT / 'packager' / 'audio_multitool.spec').read_text('utf-8')
    assert spec.count("recipe.MAC_ICON / 'AppIcon.icns'") == 2 and 'recipe.mac_icon_datas()' in spec


def test_a_packaged_mac_app_leaves_the_dock_icon_alone(qapp, monkeypatch):
    monkeypatch.setattr(theme.system, 'IS_MAC', True)
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    assert theme.window_icon() is None
    monkeypatch.setattr(sys, 'frozen', False, raising=False)
    assert theme.window_icon() is theme._mac_icon()                     # from the project folder: else Python's would show
    monkeypatch.setattr(theme.system, 'IS_MAC', False)
    assert theme.window_icon() is theme.app_icon()


def test_the_mac_icon_leaves_an_empty_margin_so_it_does_not_look_too_big(qapp):
    """macOS draws icons about 80 % of the canvas; the logo inside the Mac app uses ``theme.MAC_ICON_MARGIN``."""
    plain, mac = theme._draw_icon(128), theme._draw_icon(128, theme.MAC_ICON_MARGIN)
    edge = round(128 * theme.MAC_ICON_MARGIN)
    assert plain.pixelColor(64, 1).alpha() == 255                       # the normal icon touches the top edge
    assert mac.pixelColor(64, edge - 2).alpha() == 0 and mac.pixelColor(64, edge + 3).alpha() == 255
    assert mac.pixelColor(edge - 2, 64).alpha() == 0 and mac.pixelColor(127 - edge + 2, 64).alpha() == 0
