"""How right is the app about tempo, key, beats, phrases and voices, and how well does it stretch and mix? Measured on made-up music whose truth is known.

Run from the project folder:  Mac  .venv/bin/python perf/accuracy.py      Windows  .venv\\Scripts\\python.exe perf\\accuracy.py
    --only tempo,key    only these parts (tempo, key, beats, voice, stretch, mix)
    --save              keep these numbers in perf/accuracy-results.json, to be compared with from then on (after a change that is meant)
    --all               also name every song that came out wrong

It takes a minute or two, makes no sound, needs no files, no internet and no ffmpeg, and writes nothing without --save. It compares with the saved numbers
and ends with an error (exit code 1) only when something became clearly worse.

WHAT THE NUMBERS ARE WORTH. This music is made by a program: steady, clean, always the same. Real songs are harder, so these are no promise about anybody's
music: 100 % here is not 100 % there. They are for seeing whether a change in the code made something better or worse. Some songs are traps on purpose.
The numbers of another computer may differ in the last digits, and a song that was a close call may fall the other way: ``LIMITS`` leaves room for that.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
RESULTS = HERE / 'accuracy-results.json'


class Limit(NamedTuple):
    words: str
    unit: str
    more: bool          # is more better?
    same: float         # a smaller difference than this is none (rounding, another computer)
    loss: float         # so much worse is a clear loss


PARTS = {'tempo': 'Tempo (BPM)', 'key': 'Musical key', 'beats': 'Beats, bars and phrases of whole songs', 'voice': 'Where somebody sings',
         'stretch': 'Faster or slower at the same pitch (2, 6 and 12 % both ways)', 'mix': 'Beat on beat in a DJ mix (heard from the mixer itself)'}
LIMITS = {
    'tempo_1': Limit('right speed (within 4 %)', '%', True, 0.5, 8),
    'tempo_2': Limit('right, or 2 or 3 times as fast or slow', '%', True, 0.5, 5),
    'tempo_exact': Limit('right to 0.1 BPM', '%', True, 0.5, 8),
    'tempo_sure_right': Limit('right when the app calls it sure', '%', True, 1, 8),
    'tempo_off': Limit('usual error', 'BPM', False, 0.005, 0.03),
    'tempo_off_worst': Limit('worst error', 'BPM', False, 0.01, 0.05),
    'tempo_moving_off': Limit('worst error where players speed up', '%', False, 0.1, 1),
    'key_plain': Limit('right, chords alone', '%', True, 0.5, 8),
    'key_drums': Limit('right, with drums and bass', '%', True, 0.5, 12),
    'key_relative': Limit('right, where the relative key has the same chords', '%', True, 0.5, 12),
    'key_detuned': Limit('right, out of tune by up to 40 cents', '%', True, 0.5, 12),
    'key_mirex': Limit('score with near misses (MIREX, 1 is best)', '', True, 0.01, 0.06),
    'key_sure_right': Limit('right when the app calls it sure', '%', True, 1, 10),
    'key_tuning_worst': Limit('worst error of the tuning', 'cents', False, 0.5, 4),
    'beat_off': Limit('usual distance of a beat', 'ms', False, 0.3, 4),
    'beat_off_worst': Limit('worst distance of a beat', 'ms', False, 0.5, 6),
    'beat_drift': Limit('most the grid drifts in 4 minutes', 'ms', False, 0.5, 6),
    'beat_drift_bpm': Limit('the same, counted only by the BPM shown', 'ms', False, 2, 40),
    'bar_right': Limit('songs whose full bars begin in the right place', '%', True, 0.5, 15),
    'bar_sure': Limit('songs whose full bars the app is sure of', '%', True, 0.5, 30),
    'part_found': Limit('new parts that are found', '%', True, 1, 12),
    'phrase_right': Limit('songs whose phrases of 8 bars are right', '%', True, 0.5, 30),
    'false_sure': Limit('wrong, but called sure', 'songs', False, 0.5, 1),
    'voice_alone': Limit('called a voice where nobody sings at all', '%', False, 0.5, 6),
    'voice_precision': Limit('of what is called a voice, is one', '%', True, 0.5, 5),
    'voice_recall': Limit('of the voice, is found', '%', True, 1, 7),
    'voice_soft_precision': Limit('the same for a voice far behind the music: is one', '%', True, 1, 10),
    'voice_soft_recall': Limit('… is found', '%', True, 2, 15),
    'stretch_cents': Limit('worst error of the pitch', 'cents', False, 0.1, 2),
    'stretch_long': Limit('worst error of the length', 'ms', False, 0.5, 6),
    'stretch_level': Limit('worst change of a tone\'s loudness', 'dB', False, 0.02, 0.3),
    'stretch_smear': Limit('most that drums begin slower', 'ms', False, 0.25, 1.5),
    'stretch_softer': Limit('most that drums get softer', 'dB', False, 0.1, 0.7),
    'mix_on_beat': Limit('mixes that could be compared beat by beat', '%', True, 0.5, 15),
    'mix_off': Limit('usual distance between both songs\' beats', 'ms', False, 0.5, 4),
    'mix_off_most': Limit('19 of 20 beats are closer than', 'ms', False, 0.7, 5),
    'mix_off_worst': Limit('worst distance', 'ms', False, 1, 8),
    'mix_drift': Limit('most they drift apart during one mix', 'ms', False, 0.7, 5),
}


def _by_itself():
    """Before numpy and the app's own code are there: what they may use of this computer, and nobody's own settings."""
    for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
        os.environ.setdefault(name, '2')
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    os.environ['AUDIO_MULTITOOL_CONFIG'] = str(Path(tempfile.gettempdir()) / 'audio-multitool-accuracy' / 'settings.json')     # (there is no such file)
    sys.path.insert(0, str(HERE.parent))


def measure(part: str) -> tuple[dict, list]:
    import accuracy_measure as of
    return {'tempo': of.tempo, 'key': of.key, 'beats': of.beats, 'voice': of.voice_found, 'stretch': of.stretching, 'mix': of.playback}[part]()


def verdict(name: str, now: float, before: float | None) -> str:
    """'new', 'same', 'better', 'a little worse' or 'CLEARLY WORSE'."""
    limit = LIMITS[name]
    if before is None:
        return 'new'
    gain = (now - before) * (1 if limit.more else -1)
    if abs(gain) <= limit.same:
        return 'same'
    return 'better' if gain > 0 else 'CLEARLY WORSE' if -gain >= limit.loss else 'a little worse'


def main(args=None) -> int:
    parser = argparse.ArgumentParser(description='How right the app is, on made-up music.')
    parser.add_argument('--only', default=','.join(PARTS), help='parts, with commas between: ' + ', '.join(PARTS))
    parser.add_argument('--save', action='store_true', help='keep these numbers to compare with')
    parser.add_argument('--all', action='store_true', help='also name every song that came out wrong')
    chosen = parser.parse_args(args)
    parts = [part.strip().lower().replace('bpm', 'tempo').replace('phrase', 'beats') for part in chosen.only.split(',') if part.strip()]
    unknown = [part for part in parts if part not in PARTS]
    if unknown:
        parser.error(f'there is no part called {", ".join(unknown)}; there are {", ".join(PARTS)}')
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding='utf-8')
    _by_itself()
    saved = json.loads(RESULTS.read_text('utf-8')) if RESULTS.exists() else {}
    begun, now, worse = time.perf_counter(), {}, []
    print('Made-up music, easier than real songs: these numbers show whether a change helped or hurt, not how right the app is about your music.')
    for part in dict.fromkeys(parts):
        values, details = measure(part)
        print(f'\n{PARTS[part]:<62}{"now":>9} {"saved":>9}')
        for name, value in values.items():
            value = now[name] = round(float(value), 3)
            limit, before = LIMITS[name], saved.get(name)
            said = verdict(name, value, before)
            worse += [limit.words] * (said == 'CLEARLY WORSE')
            print(f'  {limit.words:<60}{value:>9.4g} {"" if before is None else format(before, ".4g"):>9} {limit.unit:<6}{"" if said == "same" else said}')
        if chosen.all:
            print(*(f'      {line}' for line in details), sep='\n')
    print(f'\n{time.perf_counter() - begun:.0f} seconds.', 'CLEARLY WORSE: ' + '; '.join(worse) if worse else 'Nothing is clearly worse than what was saved.' if saved else '')
    if chosen.save:
        kept = {name: value for name, value in {**saved, **now}.items() if name in LIMITS}
        RESULTS.write_bytes((json.dumps({name: kept[name] for name in LIMITS if name in kept}, indent=1) + '\n').encode())
        print(f'Saved in perf/{RESULTS.name}.')
        return 0
    return 1 if worse else 0


if __name__ == '__main__':
    sys.exit(main())
