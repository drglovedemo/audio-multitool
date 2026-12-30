"""The Player's style sheet takes every size and font from ``core.theme`` (DESIGN.md: values only from core/theme.py).

Reads the source of ``tools/player/look.py`` (no window needed) and fails when a raw ``px`` or ``pt`` size or a font
name is typed there instead of a named theme value. ``0px`` is allowed: it is "none", not a size.
"""
from __future__ import annotations

import re
from pathlib import Path

from core import theme
from tools.player import look

SOURCE = Path(look.__file__).read_text(encoding='utf-8')
CODE = SOURCE.split('"""', 2)[2]                    # after the module's docstring (its prose names sizes)
CODE = '\n'.join(line.split('  # ')[0] for line in CODE.splitlines())    # without trailing comments
RAW_SIZE = re.compile(r'(?<![\w.{])(?:[1-9]\d*|\d+\.\d+)(?:px|pt)\b')


def test_no_raw_sizes_in_the_player_sheets():
    found = sorted(set(RAW_SIZE.findall(CODE)))
    assert not found, f'raw sizes in tools/player/look.py, use core.theme values instead: {found}'


def test_no_font_names_typed_in_the_player_sheets():
    names = [name for name in re.findall(r"'([A-Z][A-Za-z ]+)'", CODE)]
    assert not names, f'font names in tools/player/look.py, use core.theme values instead: {names}'


def test_the_sheets_use_the_theme_values():
    page, display = look.page_sheet(), look.display_sheet()
    assert f'font-family: {theme.MONO}' in page
    assert f'font-family: {theme.DISPLAY}' in display
    assert f'font-family: {theme.FONT_FAMILY}' in display          # the tooltip rule
    for size in (theme.SIZE_SMALL, theme.SIZE_NUMBER):
        assert f'font-size: {theme.scale_points(size)}' in page
    for size in (theme.SIZE_BODY, theme.SIZE_SMALL, theme.SIZE_DISPLAY, theme.SIZE_SECTION):
        assert f'font-size: {theme.scale_points(size)}' in display


def test_the_body_font_is_still_the_apps_font():
    theme.apply('light', skin='silver', restyle=False)      # (a test before this one may have left another skin)
    assert theme.FONT.startswith("font-family: 'Schibsted Grotesk'")      # then the system's, for other scripts
    assert theme.FONT in theme.build_qss(theme.PALETTE)
