"""Writes core/lucide.py from Lucide's SVG files (development tool, not part of the app).

    npm i lucide-static        (in any temp folder)
    python design/gen_lucide.py <that folder>/node_modules/lucide-static/icons core/lucide.py

Add an icon: put its key and Lucide name in MAP, run again. Lucide is ISC (THIRD-PARTY-NOTICES.md).
"""
import re
import sys
import pathlib
import json
src = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2])
version = json.loads((src.parent / 'package.json').read_text())['version']
MAP = {  # app key -> Lucide name
 'downloader':'download','library':'tags','converter':'arrow-left-right','analyzer':'gauge','player':'headphones',
 'settings':'settings','play':'play','pause':'pause','previous':'skip-back','next':'skip-forward','shuffle':'shuffle',
 'repeat':'repeat','repeat_one':'repeat-1','speaker':'volume-2','speaker_off':'volume-x','folder':'folder',
 'folder_open':'folder-open','chevron_down':'chevron-down','chevron_right':'chevron-right','chevron_up':'chevron-up',
 'undo':'undo-2','redo':'redo-2','revert':'rotate-ccw','open_window':'square-arrow-out-up-right','close':'x','minimize':'minus','maximize':'square',
 'restore':'copy','add_file':'file-plus','add_folder':'folder-plus','remove':'minus','clear':'list-x',
 'sort':'arrow-down-wide-narrow','reorder':'arrow-up-down','columns':'columns-3','number':'list-ordered',
 'erase':'eraser','send':'send','export':'share','save':'save','save_all':'save-all','activity':'activity',
 'warning':'triangle-alert','error':'circle-alert','info':'info','question':'circle-question-mark','check':'check','edit':'pencil','disc':'disc-3',
 'music':'music','file_audio':'file-audio','video':'video','paste':'clipboard-paste','copy':'copy',
 'csv':'file-spreadsheet','refresh':'refresh-cw','external':'external-link','equalizer':'sliders-horizontal',
 'big_view':'maximize-2','list_view':'list','mini_player':'picture-in-picture-2','arrow_up':'arrow-up',
 'arrow_down':'arrow-down','search':'search','image':'image','trash':'trash-2','link':'link','install':'download',
 'health':'heart-pulse','audiotools':'audio-lines','plus':'plus','more':'ellipsis','sliders':'sliders-vertical',
 'moon':'moon','output':'monitor-speaker',
 'pin':'pin','back':'chevron-left','roughly':'equal-approximately','list_music':'list-music',
}
lines = ['"""Line icons from Lucide (https://lucide.dev, ISC licence, see THIRD-PARTY-NOTICES.md), version ' + version + '.',
 '',
 'Generated, do not edit by hand: each entry is the inside of one 24 x 24 Lucide SVG (stroke = currentColor).',
 '``core.icons`` draws them. To add one, put its key and Lucide name in the generator\'s MAP and run it again',
 '(the generator lives outside the app: see docs/design.md, "Icons").',
 '"""', '', 'LUCIDE = {']
for key, name in MAP.items():
    svg = (src / f'{name}.svg').read_text(encoding='utf-8')
    inner = re.search(r'<svg[^>]*>(.*)</svg>', svg, re.S).group(1)
    inner = re.sub(r'\s+', ' ', inner).strip()
    lines.append(f"    {key!r}: {inner!r},  # {name}")
lines.append('}')
out.write_bytes(('\n'.join(lines) + '\n').encode('utf-8'))
print(len(MAP), 'icons')
