"""The Mac app's icon (v.8.32.0): a layered one, so that macOS gives it its own glass, light and dark, clear and tinted looks.

    python packager/mac_icon.py             writes the design, assets/mac-icon/AppIcon.icon (any computer)
    python packager/mac_icon.py --compile   also makes Assets.car and AppIcon.icns from it (a Mac with Xcode 26 or newer)

Both results are in git beside the design, so a normal build, also on a Mac without Xcode, only copies them
(packager/audio_multitool.spec, app/shortcut.py). After a change here compile again: Actions → Mac icon → Run workflow does it and
gives the files and pictures of every look. Assets.car is for macOS 26 and newer, AppIcon.icns for older ones.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / 'assets' / 'mac-icon'
SOURCE = FOLDER / 'AppIcon.icon'
OLDEST_MACOS = '14.0'
# The design, on Apple's canvas of 1024: the system cuts the shape and adds edge light, shadow and glass, so none is drawn here.
SCALE = 1.13
WIDTH, MIDDLE = 104, 512                        # a bar; the line the sound swings around
BARS = ((184, 232), (332, 448), (480, 312), (628, 176))     # left edge, height: the logo's own rhythm
DOT = (766, 312, 74)
# Monochrome, the app's own look (v.9.1.1; before, Hi-fi Silver's): as the Windows icon, white bars and a grey dot on black, in light and in dark
GROUND = ('#2b2b2b', '#000000'), ('#1c1c1c', '#000000')     # from top to bottom: light, dark
INK = '#ffffff', '#ffffff', '#ffffff'           # bars: light, dark, clear and tinted (macOS makes those from the brightness)
GREY = '#9a9a9a', '#9a9a9a', '#9a9a9a'          # dot


def colour(text: str) -> str:
    return 'srgb:' + ','.join(f'{int(text[at:at + 2], 16) / 255:.5f}' for at in (1, 3, 5)) + ',1.00000'


def drawing(body: str) -> str:
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">'
            f'<g transform="translate(512 512) scale({SCALE}) translate(-512 -512)">{body}</g></svg>\n')


def files() -> dict[str, str]:
    """The Icon Composer document: file name → text."""
    def ground(pair):
        return {'linear-gradient': [colour(one) for one in pair], 'orientation': {'start': {'x': 0.5, 'y': 0}, 'stop': {'x': 0.5, 'y': 1}}}

    def group(name, colours, clear):
        fills = [{'value': {'solid': colour(colours[0])}}, {'appearance': 'dark', 'value': {'solid': colour(colours[1])}},
                 {'appearance': 'tinted', 'value': {'solid': colour(colours[2])}}]
        return {'layers': [{'name': name, 'image-name': f'{name}.svg', 'glass': True, 'fill-specializations': fills}],
                'lighting': 'individual', 'specular': True, 'shadow': {'kind': 'neutral', 'opacity': 0.5},
                'translucency': {'enabled': True, 'value': clear}}
    bars = ''.join(f'<rect x="{x}" y="{MIDDLE - high // 2}" width="{WIDTH}" height="{high}" rx="{WIDTH // 2}" fill="#ffffff"/>'
                   for x, high in BARS)
    document = {'fill-specializations': [{'value': ground(GROUND[0])}, {'appearance': 'dark', 'value': ground(GROUND[1])}],
                'groups': [group('dot', GREY, 0.3), group('bars', INK, 0.2)], 'supported-platforms': {'squares': ['macOS']}}
    return {'icon.json': json.dumps(document, indent=2) + '\n', 'Assets/bars.svg': drawing(bars),
            'Assets/dot.svg': drawing(f'<circle cx="{DOT[0]}" cy="{DOT[1]}" r="{DOT[2]}" fill="#ffffff"/>')}


def write():
    for name, text in files().items():
        path = SOURCE / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())


def compile_() -> None:
    with tempfile.TemporaryDirectory() as folder:
        done = subprocess.run(['xcrun', 'actool', str(SOURCE), '--app-icon', 'AppIcon', '--platform', 'macosx', '--target-device', 'mac',
                               '--minimum-deployment-target', OLDEST_MACOS, '--compile', folder,
                               '--output-partial-info-plist', str(Path(folder) / 'part.plist')], capture_output=True, text=True)
        for name in ('Assets.car', 'AppIcon.icns'):
            made = Path(folder) / name
            if not made.is_file():
                sys.exit(f'actool made no {name}:\n{done.stdout}\n{done.stderr}')
            (FOLDER / name).write_bytes(made.read_bytes())
        large_sizes(Path(folder))


def large_sizes(folder: Path) -> None:
    """actool's .icns ends at 256 px: older macOS would blow that up in Finder's large previews. Icon Composer draws the rest."""
    def run(*args):
        subprocess.run([str(arg) for arg in args], check=True, capture_output=True)
    tools = Path(subprocess.run(['xcode-select', '-p'], check=True, capture_output=True, text=True).stdout.strip()).parent
    drawer = tools / 'Applications' / 'Icon Composer.app' / 'Contents' / 'Executables' / 'ictool'
    icons = folder / 'AppIcon.iconset'
    run('iconutil', '-c', 'iconset', FOLDER / 'AppIcon.icns', '-o', icons)
    for name, canvas in (('icon_256x256', 256), ('icon_256x256@2x', 512), ('icon_512x512', 512), ('icon_512x512@2x', 1024)):
        side, picture = round(canvas * 824 / 1024), icons / f'{name}.png'       # Apple's grid: the shape is 824 of 1024
        run(drawer, SOURCE, '--export-image', '--output-file', picture, '--platform', 'macOS', '--rendition', 'Default',
            '--width', side, '--height', side, '--scale', 1)
        run('sips', '--padToHeightWidth', canvas, canvas, picture)
    run('iconutil', '-c', 'icns', icons, '-o', FOLDER / 'AppIcon.icns')


if __name__ == '__main__':
    write()
    if '--compile' in sys.argv:
        compile_()
    print(f'Written: {FOLDER}')
