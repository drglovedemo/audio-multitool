"""A page to check BPM and key by ear (development tool, not part of the app).

    python tools/analyzer/tests/earcheck.py FOLDER [FOLDER …] [--out design/ear-check]

One offline page with 20 seconds of every song, clicks on its beat at each speed it could have, and the chord of each key it could be in. Whoever
listens presses what is right; "Copy the answers" gives lines to paste into a chat, which ``--judge FILE`` compares with the app's results. The page
holds pieces of the songs: it stays on this computer (git ignores the folder). The songs are only read.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from core import media, proc, system  # noqa: E402
from tools.analyzer import dsp, logic  # noqa: E402

PIECE = 20.0


def loud_place(samples) -> float:
    """Where the loudest ``PIECE`` begins: the hook, where the drums play."""
    step = dsp.RATE
    power = np.array([np.mean(np.square(samples[at:at + step])) for at in range(0, len(samples) - step, step)] or [0.0])
    size = min(int(PIECE), len(power))
    return float(np.argmax(np.convolve(power, np.ones(size), mode='valid')))


def beat_offset(samples, bpm: float) -> float:
    """Seconds until the first beat of ``bpm``: where a grid of clicks meets the most onsets."""
    curve = np.maximum(dsp._together(dsp.onset_curves(samples)), 0.0)
    beat = 60.0 * dsp.FPS / bpm
    starts = np.arange(0.0, beat, 0.5)
    hits = [dsp._interp(curve, np.arange(start, len(curve) - 1, beat)).mean() for start in starts]
    return float(starts[int(np.argmax(hits))] / dsp.FPS + dsp.ONSET_SIZE / 2 / dsp.RATE)


def look_at(path: Path) -> dict | None:
    try:
        samples, places = logic.decode(path)
        result = logic.analyze_samples(path, samples, places)
        begin = 0.0 if places else loud_place(samples)
        piece = samples[int(begin * dsp.RATE):int((begin + PIECE) * dsp.RATE)] if not places else samples[:int(PIECE * dsp.RATE)]
        start = ['-ss', f'{begin:.2f}'] if not places else []
        made = proc.run([proc.exe('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'error', *start, '-i', str(path), '-map', '0:a:0', '-t', str(PIECE),
                         '-ac', '1', '-b:a', '80k', '-f', 'mp3', '-'], text=False)
        speeds = [round(result.bpm * times, 2) for times in (0.5, 1, 2) if 50 <= result.bpm * times <= 200] if result.bpm else []
        keys = [key for key in dict.fromkeys((result.key, result.key_alternative, logic.relative_key(result.key))) if key]
        return {'name': path.stem, 'bpm': result.bpm, 'sure': result.bpm_sure, 'speeds': [[bpm, beat_offset(piece, bpm)] for bpm in speeds],
                'key': result.key, 'keySure': result.key_sure, 'keys': [[key, logic.camelot_of(key), *notes(key)] for key in keys],
                'sound': base64.b64encode(made.stdout).decode()}
    except Exception as error:              # one odd file is no reason to stop
        print(f'{path.name}: {error}')
        return None


def notes(key: str) -> list[int]:
    """The key's chord, as MIDI notes."""
    minor = key in {logic.key_name(tonic, True) for tonic in range(12)}
    tonic = next(tonic for tonic in range(12) if logic.key_name(tonic, minor) == key)
    return [48 + tonic, 48 + tonic + (3 if minor else 4), 55 + tonic, 60 + tonic]


def judge(answers: str, songs: list[Path]):
    """The app's results beside what was heard: lines "name | bpm | key"."""
    heard = {}
    for line in answers.splitlines():
        parts = [part.strip() for part in line.split(' | ')]
        if len(parts) == 3:
            heard[parts[0]] = parts[1:]
    with ProcessPoolExecutor(6) as pool:
        results = list(pool.map(logic.analyze, [path for path in songs if path.stem in heard]))
    totals = {'BPM': [0, 0, 0, 0], 'key': [0, 0, 0, 0]}
    for result in results:
        bpm, key = heard[result.path.stem]
        for name, known, right, sure in (('BPM', re.fullmatch(r'[\d.]+', bpm), result.bpm and re.fullmatch(r'[\d.]+', bpm) and abs(float(bpm) / result.bpm - 1) < 0.01,
                                          result.bpm_sure), ('key', logic.camelot_of(key), key == result.key, result.key_sure)):
            if known:
                totals[name] = [a + bool(b) for a, b in zip(totals[name], (True, right, sure, sure and right))]
                if not right:
                    print(f'  {result.path.stem}: {name} heard {bpm if name == "BPM" else key}, found {result.bpm_text() if name == "BPM" else result.key}'
                          f'{" (sure)" if sure else ""}')
    for name, (known, right, sure, sure_right) in totals.items():
        print(f'{name}: {right} of {known} right; sure about {sure}, {sure_right} of those right')


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('folders', nargs='+', type=Path)
    parser.add_argument('--out', type=Path, default=ROOT / 'design' / 'ear-check')
    parser.add_argument('--judge', type=Path, help='a text file with the copied answers')
    args = parser.parse_args(argv)
    system.add_program_dirs()
    songs = sorted(path for folder in args.folders for path in folder.rglob('*') if path.suffix.lower() in media.AUDIO_EXTENSIONS and not path.name.startswith('.'))
    if args.judge:
        judge(args.judge.read_text('utf-8'), songs)
        return 0
    with ProcessPoolExecutor(6) as pool:
        found = [each for each in pool.map(look_at, songs) if each]
    args.out.mkdir(parents=True, exist_ok=True)
    page = args.out / 'Check by ear.html'
    template = (Path(__file__).with_name('earcheck.html')).read_text('utf-8')
    page.write_bytes(template.replace('/*SONGS*/[]', json.dumps(found, ensure_ascii=False).replace('</', '<\\/')).encode())
    print(f'{len(found)} songs: {page} ({page.stat().st_size / 1e6:.1f} MB)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
