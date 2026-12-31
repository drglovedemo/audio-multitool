"""BPM & Key: find the tempo and musical key of songs, fully offline. No window code here.

FFmpeg (already used by the app) decodes each file to mono samples; ``dsp`` does the math
with numpy. Nothing is sent anywhere and source files are only read. This module writes one thing:
an optional CSV list of results, in the output folder's ``Reports`` subfolder (saving into the songs' tags: ``tagging``).
"""
from __future__ import annotations

import csv
import importlib
import io
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from core import media, parallel, proc, safety, settings
from core.errors import MediaError, MultitoolError, explain
from core.safety import OutputGuard

from . import texts

MAX_SECONDS = 600        # at most this much of a file is analyzed (it is all in memory at once)
PLACES, PLACE_SECONDS = 10, 60      # of a longer file (a DJ mix): a minute at each of 10 places, instead of its start
MIN_SECONDS = 4.0
SILENT_RMS = 1e-4
CANCELLED_RMS = 3e-3     # a mono mix this quiet: maybe the left and right sides cancel each other out

AUTOMATIC = 'Automatic'
RANGES = {AUTOMATIC: None, '60–120': (60, 120), '70–140': (70, 140), '75–150': (75, 150),
          '80–160': (80, 160), '90–180': (90, 180)}
# key_style: how Save to tags writes a key (tagging.py); set_made: a DJ set was made once (no invitation any more);
# set_shape: how sets are ordered (setorder.SHAPES); set_volume: of the set's own player (None: the Player's); mix_wide: the size of the
# card for one transition
DEFAULTS = {'bpm_range': AUTOMATIC, 'key_style': 'name', 'set_made': False, 'set_shape': 'tempo', 'set_volume': None, 'mix_wide': False,
            'save_as': 'folder', 'mix_kind': 'AAC / M4A', 'mix_size': 'best'}

# Key names as DJ software writes them, and the Camelot wheel (1A–12A minor, 1B–12B major).
MAJOR_NAMES = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B']
MINOR_NAMES = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'G#', 'A', 'Bb', 'B']

# Below these the result is shown as unsure.
SURE_BEAT = 0.25         # how clearly the beat repeats (0..1), or …
SURE_STEADY = 0.6        # … so many parts of the song have exactly this tempo
SURE_KEY_SCORE = 0.5     # match with the best key profile (correlation)
SURE_KEY_MARGIN = 0.03   # lead over the second-best key; or …
SURE_KEY_VOTES, VOTES_SCORE = 0.8, 0.4   # … so many parts of the song agree, with at least this match

MIX_WITHIN = 0.06        # two songs mix when their speeds are at most this far apart (also at half or double speed)

MEDIA_EXTENSIONS = media.MEDIA_EXTENSIONS
collect = media.collect


def options() -> dict:
    return settings.current().section('analyzer', DEFAULTS)


def save_options(**values):
    settings.current().update_section('analyzer', **values)


def shown_key(key: str) -> str:
    """A key as the page shows it: "A minor" → "La menor" in Spanish (the key itself is kept in English)."""
    note, _, mode = key.partition(' ')
    return f'{texts.NOTE_NAMES.get(note, note)} {texts.KEY_MODES.get(mode, mode)}' if mode else key


def short_key(key: str) -> str:
    """The same, short: "A minor" → "Am", in Spanish "Lam"."""
    note, _, mode = key.partition(' ')
    return texts.NOTE_NAMES.get(note, note) + ('m' if mode == 'minor' else '') if mode else key


def key_name(tonic: int, minor: bool) -> str:
    return f'{(MINOR_NAMES if minor else MAJOR_NAMES)[tonic % 12]} {"minor" if minor else "major"}'


def camelot(tonic: int, minor: bool) -> str:
    """Camelot code: C major = 8B, A minor = 8A; neighbours on the wheel mix well."""
    number = (7 * tonic + (5 if minor else 8)) % 12 or 12
    return f'{number}{"A" if minor else "B"}'


def camelot_of(key: str) -> str:
    """The code of a key by its name ("A minor"); '' for no key."""
    for minor, names in ((False, MAJOR_NAMES), (True, MINOR_NAMES)):
        for tonic in range(12):
            if key_name(tonic, minor) == key:
                return camelot(tonic, minor)
    return ''


def relative_key(key: str) -> str:
    """A minor for C major and the other way round: the same notes, and the pair that is most often mixed up."""
    code = camelot_of(key)
    other = code[:-1] + ('B' if code.endswith('A') else 'A')
    return next((name for minor in (False, True) for tonic in range(12) if camelot_of(name := key_name(tonic, minor)) == other), '')


def with_choice(result: Result, bpm: float | None = None, key: str = '') -> Result:
    """The result as the person says it is. What was found stays as the other possibility."""
    if bpm and result.bpm:
        times = bpm / result.bpm
        result = replace(result, bpm=bpm, bpm_alternative=result.bpm if abs(times - 1) > 0.01 else result.bpm_alternative, bpm_chosen=True,
                         bpm_slowest=result.bpm_slowest and round(result.bpm_slowest * times, 1),
                         bpm_fastest=result.bpm_fastest and round(result.bpm_fastest * times, 1))
    if key:
        result = replace(result, key=key, camelot=camelot_of(key), key_alternative=result.key if key != result.key else result.key_alternative,
                         key_chosen=True)
    return result


def speeds(bpm: float) -> list[float]:
    """The speeds a song can be counted at: half, as it is, double, as far as songs go."""
    return [round(bpm * times, 2) for times in (0.5, 1, 2) if times == 1 or 40 <= bpm * times <= 240]


def camelot_order(code: str) -> tuple[int, str]:
    """Sort key: 1A, 1B, 2A, 2B … 12B."""
    return (int(code[:-1]), code[-1]) if code else (99, '')


def can_mix(result) -> bool:
    """Does this Result have what ``mixes`` compares: a tempo and a key?"""
    return result.bpm is not None and bool(result.camelot)


def mixes(one, other) -> bool:
    """Do two Results mix well? Keys: the same Camelot code, one step either way (12A–1A too) or the other letter of
    the same number. Speeds: within MIX_WITHIN, also when one counts twice as fast (87 with 174)."""
    if not can_mix(one) or not can_mix(other):
        return False
    (number, letter), (other_number, other_letter) = camelot_order(one.camelot), camelot_order(other.camelot)
    steps = (number - other_number) % 12
    if not (steps == 0 or (letter == other_letter and steps in (1, 11))):
        return False
    speeds = sorted((one.bpm, other.bpm))
    ratio = speeds[1] / speeds[0]
    return any(max(ratio / times, times / ratio) <= 1 + MIX_WITHIN for times in (1, 2))


def bpm_text(bpm: float) -> str:
    """128 for a whole number, else one decimal (127.5)."""
    return f'{round(bpm)}' if abs(bpm - round(bpm)) < 0.05 else f'{bpm:.1f}'


@dataclass
class Result:
    path: Path
    bpm: float | None = None
    bpm_alternative: float | None = None
    bpm_slowest: float | None = None    # with bpm_fastest: the parts of the song, when its tempo changes
    bpm_fastest: float | None = None
    beat_strength: float = 0.0
    key: str = ''                   # e.g. "A minor"; empty: no pitched sound
    camelot: str = ''
    key_alternative: str = ''       # the runner-up, when the key is unsure
    key_score: float = 0.0
    key_margin: float = 0.0
    tuning_cents: float = 0.0
    seconds: float = 0.0
    partial: bool = False           # only a part was analyzed: the first MAX_SECONDS, or …
    places: int = 0                 # … PLACE_SECONDS at each of this many places
    beat_steady: float = 0.0        # how many parts of the song have exactly this tempo (0..1)
    octave_sure: bool = False       # it is clear that it is not ``bpm_alternative``
    key_votes: float = 0.0          # how many parts of the song have this key by themselves (0..1)
    bpm_chosen: bool = False        # the person said so (memory.choose)
    key_chosen: bool = False
    energy: float | None = None     # 1-10 (dsp.estimate_energy); None: not known (yet), or from an older way to work it out

    @property
    def bpm_sure(self) -> bool:
        return self.bpm is not None and (self.bpm_chosen or self.beat_clear and self.octave_clear and not self.bpm_changes)

    @property
    def beat_clear(self) -> bool:
        return self.beat_strength >= SURE_BEAT or self.beat_steady >= SURE_STEADY

    @property
    def octave_clear(self) -> bool:
        return self.bpm_chosen or self.bpm_alternative is None or self.octave_sure

    @property
    def bpm_changes(self) -> bool:
        return self.bpm_slowest is not None and self.bpm_fastest is not None

    @property
    def key_sure(self) -> bool:
        return bool(self.key) and (self.key_chosen or self.key_score >= SURE_KEY_SCORE and self.key_margin >= SURE_KEY_MARGIN
                                   or self.key_votes >= SURE_KEY_VOTES and self.key_score >= VOTES_SCORE)

    def bpm_text(self) -> str:
        return '' if self.bpm is None else bpm_text(self.bpm)

    def notes(self) -> list[str]:
        """Plain-language remarks about how sure the result is."""
        notes = []
        if self.bpm is None:
            notes.append(texts.NOTE_NO_BEAT)
        elif not self.octave_clear:
            notes.append(texts.NOTE_ALSO_BPM.format(bpm=bpm_text(self.bpm_alternative)))
        elif not self.beat_clear and not self.bpm_chosen:
            notes.append(texts.NOTE_WEAK_BEAT)
        if self.bpm_chosen or self.key_chosen:
            notes.append(texts.NOTE_CHOSEN)
        if self.bpm is not None and self.bpm_changes:
            notes.append(texts.NOTE_BPM_CHANGES.format(low=bpm_text(self.bpm_slowest), high=bpm_text(self.bpm_fastest)))
        if not self.key:
            notes.append(texts.NOTE_NO_KEY)
        elif not self.key_sure:
            notes.append(texts.NOTE_KEY_UNSURE_ALSO.format(key=shown_key(self.key_alternative))
                         if self.key_alternative else texts.NOTE_KEY_UNSURE)
        if self.places:
            notes.append(texts.NOTE_PLACES.format(places=self.places))
        elif self.partial:
            notes.append(texts.NOTE_PARTIAL.format(minutes=MAX_SECONDS // 60))
        return notes

    def status(self) -> str:
        return ' · '.join(self.notes()) or texts.RESULT_DONE


def _dsp():
    """The math module (imported only when needed: numpy takes a moment to load)."""
    try:
        return importlib.import_module(f'{__package__}.dsp')
    except ImportError as error:
        raise MultitoolError(texts.NUMPY_MISSING) from error


def check_ready():
    """Raise a plain-language error if numpy (needed for the analysis) is missing."""
    _dsp()


def _loudness(samples) -> float:
    import numpy as np
    return float(np.sqrt(np.mean(np.square(samples, dtype=np.float64)))) if len(samples) else 0.0


def _read(path: Path, *mono, start: float = 0.0, seconds: float | None = None, cancel=None):
    """The first audio stream as mono float32 samples at dsp.RATE; ``mono``: how FFmpeg makes it one channel."""
    import numpy as np
    args = [proc.exe('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'error', *(['-ss', f'{start:.2f}'] if start else []),
            '-i', str(path), '-map', '0:a:0', '-t', str(seconds or MAX_SECONDS), *mono, '-ar', str(_dsp().RATE), '-f', 'f32le', '-']
    result = proc.run(args, cancel=cancel, check=False, text=False)
    if result.returncode:
        detail = result.stderr.strip().splitlines()[-1:] or ['']
        if 'matches no streams' in result.stderr or 'does not contain any stream' in result.stderr:
            raise MediaError(texts.NO_AUDIO)
        raise MediaError(texts.FFMPEG_CANT_READ.format(detail=detail[0]).strip())
    return np.frombuffer(result.stdout, np.float32)


def song_length(path: Path, cancel=None) -> float:
    """About how many seconds the file says it lasts (0: unknown), from its first bytes (1 ms) where possible."""
    try:
        import mutagen
        return float(mutagen.File(path).info.length)
    except Exception:               # a format or a damaged header mutagen can't read, whatever it raises: ask ffprobe
        try:
            return media.duration(media.probe(path, cancel=cancel)) or 0.0
        except MediaError:
            return 0.0


def _read_places(path: Path, length: float, *mono, cancel=None):
    """A long file's samples at PLACES spread evenly over it, one after the other in one array; None when that does
    not work (the file is shorter than it says, or cannot be started in the middle)."""
    import numpy as np
    try:
        size = PLACE_SECONDS * _dsp().RATE
        samples = np.zeros(PLACES * size, np.float32)
        for number in range(PLACES):
            middle = (number + 0.5) * length / PLACES
            piece = _read(path, *mono, start=middle - PLACE_SECONDS / 2, seconds=PLACE_SECONDS, cancel=cancel)
            if len(piece) < 0.9 * size:
                return None
            samples[number * size:number * size + len(piece)] = piece[:size]
        return samples
    except MediaError:
        return None


def decode(path: Path, *, cancel=None):
    """(samples, places): the first audio stream as mono float32 samples at dsp.RATE, at most MAX_SECONDS. ``places``
    is 0, or for a longer file at how many places these samples were taken."""
    _dsp()
    path = Path(path)
    if not path.is_file():
        raise MediaError(texts.NOT_FOUND.format(path=path))
    length = song_length(path, cancel)

    def read(*mono):
        if length >= MAX_SECONDS + PLACE_SECONDS:
            samples = _read_places(path, length, *mono, cancel=cancel)
            if samples is not None:
                return samples, PLACES
        return _read(path, *mono, cancel=cancel), 0

    samples, places = read('-ac', '1')
    mixed = _loudness(samples)
    if mixed < CANCELLED_RMS:       # opposite-phase stereo adds up to (almost) nothing: listen to the left side alone
        left, left_places = read('-af', 'pan=mono|c0=c0')
        if _loudness(left) > 10 * mixed:
            return left, left_places
    return samples, places


def fold(bpm: float, low: float, high: float) -> float:
    """Halve or double ``bpm`` until it lies in low..high (when the range allows it)."""
    while bpm < low and bpm * 2 <= high * 1.0001:
        bpm *= 2
    while bpm > high and bpm / 2 >= low * 0.9999:
        bpm /= 2
    return bpm


def in_range(result: Result, bpm_range: str) -> Result:
    """The result as shown for a BPM range: BPM halved/doubled into it (the song's own
    analysis is kept, so changing the range needs no new analysis)."""
    span = RANGES.get(bpm_range)
    if not span or result.bpm is None or result.bpm_chosen:         # (what somebody chose for a song counts more)
        return result
    bpm = round(fold(result.bpm, *span), 2)
    alternative = result.bpm_alternative
    if alternative is not None:
        alternative = round(fold(alternative, *span), 2)
        if abs(alternative - bpm) < 0.5:
            alternative = None
    if not result.bpm_changes:
        return replace(result, bpm=bpm, bpm_alternative=alternative)
    factor = bpm / result.bpm
    return replace(result, bpm=bpm, bpm_alternative=alternative, bpm_slowest=round(result.bpm_slowest * factor, 1),
                   bpm_fastest=round(result.bpm_fastest * factor, 1))


def analyze_samples(path: Path, samples, places: int = 0) -> Result:
    """BPM and key of already-decoded samples (see ``decode``)."""
    dsp = _dsp()
    seconds = len(samples) / dsp.RATE
    if seconds < MIN_SECONDS:
        raise MediaError(texts.TOO_SHORT.format(seconds=MIN_SECONDS))
    if _loudness(samples) < SILENT_RMS:
        raise MediaError(texts.SILENT)
    heard = dsp.first_pass(samples)
    tempo = dsp.estimate_mix_tempo(samples, places) if places else dsp.estimate_tempo(samples, heard)
    key = dsp.estimate_key(samples)
    result = Result(Path(path), bpm=tempo.bpm, bpm_alternative=tempo.alternative, beat_strength=tempo.strength,
                    beat_steady=round(tempo.steady, 2), octave_sure=tempo.octave_sure, key_votes=round(key.votes, 2), key_score=key.score, key_margin=key.margin, tuning_cents=key.tuning_cents,
                    seconds=round(seconds, 1), partial=seconds >= MAX_SECONDS - 0.5, places=places,
                    energy=dsp.estimate_energy(samples, heard))
    if tempo.changes:
        result.bpm_slowest, result.bpm_fastest = tempo.changes
    if key.tonic is not None:
        result.key, result.camelot = key_name(key.tonic, key.minor), camelot(key.tonic, key.minor)
        if key.runner_up is not None:
            result.key_alternative = key_name(*key.runner_up)
    return result


def energy_of(path, *, cancel=None) -> float:
    """Only the energy of a song whose tempo and key are known."""
    samples, _places = decode(path, cancel=cancel)
    return _dsp().estimate_energy(samples)


def analyze(path, *, cancel=None) -> Result:
    """BPM and key of one file (BPM as found; see ``in_range``)."""
    samples, places = decode(path, cancel=cancel)
    if cancel is not None:
        cancel.check()
    return analyze_samples(path, samples, places)


def analyze_many(paths: list[Path], *, cancel=None,
                 on_result=lambda index, outcome: None, on_start=lambda index: None, workers: int | None = None) -> list:
    """Analyze several files at once. Returns one outcome per file, in order: a Result, or the
    MultitoolError that file raised. ``on_start`` is called as each file begins, ``on_result`` as it finishes."""
    def one(index, path):
        on_start(index)
        try:
            result = analyze(path, cancel=cancel)
        except (MultitoolError, OSError) as error:
            problem = explain(error)        # disk full, access denied… become a message for this file
            if problem is None:
                raise
            on_result(index, problem)
            if problem is error:
                raise
            raise problem from error
        on_result(index, result)
        return result
    return parallel.run_all(one, paths, workers=workers or parallel.file_workers(), cancel=cancel)


# ---------------------------------------------------------------- sharing results

def scope_note(ready: int, failed: int, unfinished: int) -> str:
    """What Copy results and Save as CSV include, said before they are used (UX-16): only songs with a result go in,
    so a partial list is never mistaken for the whole batch. '' when every song in the list has a result."""
    left = []
    if failed:
        left.append(texts.SCOPE_FAILED.format(count=failed))
    if unfinished:
        left.append(texts.SCOPE_UNFINISHED.format(count=unfinished))
    if not left:
        return ''
    return texts.SCOPE_NOTE.format(songs=texts.SONGS.format(count=ready), left=texts.SCOPE_AND.join(left),
                                   verb=texts.SCOPE_IS if failed + unfinished == 1 else texts.SCOPE_ARE)


def rows(results: list[Result]) -> list[list[str]]:
    return [[r.path.name, r.bpm_text(), shown_key(r.key), r.camelot, '; '.join(r.notes()), str(r.path.parent)]
            for r in results]


def as_text(results: list[Result]) -> str:
    """Tab-separated, with a header line: pastes straight into Excel, Numbers or Google Sheets."""
    return '\n'.join('\t'.join(row) for row in [texts.CSV_HEADER, *rows(results)]) + '\n'


def save_csv(results: list[Result], guard: OutputGuard) -> Path:
    """Write the results as a new CSV file in Reports (never replaces a file)."""
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator='\r\n').writerows([texts.CSV_HEADER, *rows(results)])
    stamp = datetime.now()
    with guard.workspace(safety.REPORTS) as workspace:
        temp = workspace / 'results.csv'
        temp.write_bytes(buffer.getvalue().encode('utf-8-sig'))     # the BOM lets Excel read accents
        return guard.finalize(temp, guard.folder(safety.REPORTS), f'BPM and key {stamp:%Y-%m-%d %H-%M}.csv',
                              kind='report')
