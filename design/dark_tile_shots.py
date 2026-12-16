"""DRAFT dark palette for the style tile (design step only; the app code is not changed).

    python design/dark_tile_shots.py [--out design/dark-tile] [--contrast]

Loads core/theme.py with its PALETTE block swapped for DARK below, then takes the usual hidden screenshots
(design/scenes*.py) with the real widgets. Nothing is shown on screen. --contrast prints the WCAG ratios.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Draft "Hi-fi graphite": same roles as the light PALETTE, same names.
DARK = {
    'background': '#1c1e1f', 'surface': '#121415', 'panel': '#272a2b', 'raised': '#272a2b', 'field': '#151718',
    'line': '#323637', 'border': '#434749', 'line_strong': '#6e7377', 'control_border': '#8a8f93',
    'text': '#e8e9e5', 'muted': '#b4b8ba', 'secondary': '#b4b8ba', 'faint': '#8f9498',
    'primary': '#dcdeda', 'primary_hover': '#f1f2ee', 'primary_pressed': '#bfc2be', 'accent': '#b4b8ba',
    'on_primary': '#121415', 'key_disabled': '#2c2f30',
    'hover': '#303436', 'pressed': '#3b3f41', 'panel_hover': '#323638', 'menu_hover': '#303436',
    'nav_active': '#2a2d2e', 'selection': '#1a3630', 'changed': '#3c3216', 'changed_selected': '#2f3b22',
    'bar_fill': '#1d6b57',
    'teal': '#4fd6b0', 'ok': '#4fd6b0', 'danger': '#ff8f78', 'danger_tint': '#41201a', 'warning': '#e6b84f',
    'caption_close': '#c4351a',
    'vfd_glass': '#060b09', 'vfd_hover': '#13201b', 'vfd_text': '#78f0cc', 'vfd_dim': '#4fae92',
    'vfd_track': '#223a32', 'vfd_alert': '#ff8f78',
}


def lum(h: str) -> float:
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(a: str, b: str) -> float:
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def contrast_report() -> None:
    d = DARK
    pairs = [('text', 'background'), ('text', 'panel'), ('text', 'field'), ('text', 'surface'), ('muted', 'background'),
             ('muted', 'panel'), ('muted', 'surface'), ('faint', 'background'), ('faint', 'panel'),
             ('on_primary', 'primary'), ('on_primary', 'primary_hover'), ('text', 'selection'),
             ('text', 'changed'), ('text', 'changed_selected'), ('text', 'bar_fill'), ('teal', 'background'),
             ('teal', 'panel'), ('danger', 'background'), ('danger', 'panel'), ('danger', 'danger_tint'),
             ('warning', 'panel'), ('warning', 'background'), ('control_border', 'field'),
             ('control_border', 'background'), ('control_border', 'panel'), ('line_strong', 'background'),
             ('vfd_text', 'vfd_glass'), ('vfd_dim', 'vfd_glass'), ('vfd_alert', 'vfd_glass'), ('text', 'hover'),
             ('muted', 'hover'), ('text', 'pressed'), ('muted', 'pressed'), ('text', 'panel_hover'),
             ('teal', 'selection')]
    for fg, bg in pairs:
        r = ratio(d[fg], d[bg])
        print(f'{fg:15s} on {bg:16s} {r:5.2f}  {"ok" if r >= 4.5 else ("3:1 only" if r >= 3 else "FAIL")}')


def load_dark_theme():
    """Import core.theme from its source with the PALETTE dict replaced by DARK."""
    import importlib.machinery
    import importlib.util
    path = ROOT / 'core' / 'theme.py'
    src = path.read_text(encoding='utf-8')
    new = 'PALETTE = ' + repr(DARK)
    src, n = re.subn(r"^PALETTE = \{.*?^\}", lambda m: new, src, count=1, flags=re.S | re.M)
    assert n == 1
    import core  # noqa: F401
    spec = importlib.util.spec_from_loader('core.theme', loader=None, origin=str(path))
    module = importlib.util.module_from_spec(spec)
    module.__package__ = 'core'
    module.__file__ = str(path)
    sys.modules['core.theme'] = module
    exec(compile(src, str(path), 'exec'), module.__dict__)
    return module


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default=str(ROOT / 'design' / 'dark-tile'))
    parser.add_argument('--only', default='gallery,app-settings-top,library-edits,player-playing,convert-running')
    parser.add_argument('--contrast', action='store_true')
    args = parser.parse_args(argv)
    if args.contrast:
        contrast_report()
        return 0
    import design.shots_qt as shots
    load_dark_theme()
    return shots.main(['--out', args.out, '--only', args.only])


if __name__ == '__main__':
    raise SystemExit(main())
