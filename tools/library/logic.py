"""Library & Tags: loading, batch editing, sorting, saving tagged copies, Apple Music / Spotify exports.

No window code here. Sources are only ever read: saving writes a tagged copy into
``Tagged\\`` (or replaces a file this app created itself), and exports build new
files in ``Apple Export\\`` / ``Spotify Export\\``. The one exception is "Save to original" (v.8.8.0,
``to_original=True``): the owner asks for it file by file, and it goes through ``OutputGuard.replace_original``
(the old version goes to the Recycle Bin).
"""
from __future__ import annotations

import copy
import dataclasses
import hashlib
import math
import os
import re
import threading
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from core import encode, media, parallel, proc, safety, tags
from core.errors import Cancelled, ConversionError, MultitoolError, ProcessFailed, TagError
from core.folders import natural_key
from core.safety import OutputGuard
from core.tags import FIELD_KEYS, KEEP

from . import rename, texts

NUMBER_MAX = 65535        # the largest track or disc number an .m4a file can hold
KEEP_TEXT = '<keep>'      # shown when selected tracks have different values; leaves each one's value alone
GENRES = ['Hip-Hop/Rap', 'EDM', 'Rock', 'Pop', 'R&B/Soul', 'Alternative', 'Electronic', 'Dance', 'House',
          'Techno', 'Reggaeton', 'Latin', 'Jazz', 'Blues', 'Country', 'Metal', 'Punk', 'Reggae', 'Classical',
          'Folk', 'Ambient', 'Soundtrack']


# ---------- tracks ----------

@dataclass
class Track:
    path: Path
    format: str
    kind: str
    can_explicit: bool
    original: dict                   # tags as last read from disk
    current: dict                    # tags as edited (unsaved until save)
    cover_count: int = 0
    duration: float | None = None
    cover: object = KEEP             # pending cover change: KEEP, None (remove) or image bytes
    clear_all: bool = False          # pending "Clear All Metadata"
    status: str = ''
    problem: str = ''                # why the last save failed, in full (the status only has room for "Failed")
    source: Path | None = None       # the file that was added; ``path`` moves to the copy in Tagged once it is saved

    @property
    def places(self) -> tuple[Path, ...]:
        """Every file this row stands for: the one added and, once saved, its copy in Tagged."""
        return (self.path,) if self.source in (None, self.path) else (self.path, self.source)

    @property
    def changed(self) -> bool:
        return self.clear_all or self.cover is not KEEP or self.current != self.original

    def changes(self) -> dict:
        """The fields to write. After Clear All Metadata, every field that has a value again."""
        if self.clear_all:
            result = {key: value for key, value in self.current.items() if value}
        else:
            result = {key: value for key, value in self.current.items() if value != self.original.get(key, '')}
        if not self.can_explicit:
            result.pop('explicit', None)
        return result

    def revert(self):
        self.current = dict(self.original)
        self.cover = KEEP
        self.clear_all = False
        self.edited()

    def edited(self):
        """The song is no longer as it was when a save failed: that word would only mislead."""
        if self.status.startswith(texts.STATUS_FAILED):
            self.status = ''
        self.problem = ''

    def snapshot(self) -> 'Track':
        """An independent copy for a background job (the window keeps editing its own)."""
        return copy.deepcopy(self)


def load_track(path) -> Track:
    info = tags.read_tags(path)
    return Track(path=Path(path), format=info.format, kind=info.kind, can_explicit=info.can_explicit,
                 original=dict(info.fields), current=dict(info.fields), cover_count=info.cover_count,
                 duration=info.duration, source=Path(path))


def collect(paths, *, folder_of: dict[Path, Path] | None = None) -> tuple[list[Path], list[str], bool]:
    """Expand files and folders, optionally recording the added folder that supplied each file."""
    files, skipped, seen, from_folder = [], [], set(), False
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            from_folder = True
            # Only supported files (the rest of a folder is skipped silently), resolved without a call per file.
            folder, candidates = media.folder_files(path, tags.SUPPORTED_EXTENSIONS)
        elif path.is_file():
            folder, candidates = None, [path.resolve()]
        else:
            skipped.append(texts.SKIP_NOT_FOUND.format(name=path.name))
            continue
        for resolved in candidates:
            key = os.path.normcase(str(resolved))
            if key in seen:
                continue
            seen.add(key)
            if folder is None and path.suffix.lower() not in tags.SUPPORTED_EXTENSIONS:   # folders hold only these
                skipped.append(texts.SKIP_UNSUPPORTED.format(name=path.name))
                continue
            files.append(resolved)
            if folder_of is not None and folder is not None:
                folder_of[resolved] = folder
    return files, skipped, from_folder


# ---------- ordering ----------

_LEADING = re.compile(r'^\s*(\d+)')


def track_order(track: Track) -> float:
    """Track number for sorting: the tag (3 or 3/12), else a number at the start of the filename."""
    match = re.match(r'^\s*(\d+)\s*(?:/\s*\d*\s*)?$', track.current.get('track') or '')
    if match:
        return float(match[1])
    match = re.match(r'^\s*(\d+)(?:[\s._-]|$)', track.path.stem)
    return float(match[1]) if match else math.inf


def disc_number(track: Track) -> int:
    match = _LEADING.match(track.current.get('disc') or '')
    return int(match[1]) if match else 1


def album_key(track: Track) -> tuple:
    return ((track.current.get('album_artist') or '').casefold(), (track.current.get('album') or '').casefold(),
            disc_number(track))


def album_order(tracks: list[Track]) -> list[Track]:
    """Album artist, album, disc, track number, path: how a folder of albums is shown after loading."""
    return sorted(tracks, key=lambda t: (*album_key(t), track_order(t), natural_key(t.path)))


def column_key(column: str):
    """Sort key for a table column ('file', 'format' or a tag field). Numbers sort as numbers."""
    if column == 'track':               # disc 1 from its first to its last song, then disc 2
        return lambda t: (track_order(t) == math.inf, disc_number(t), track_order(t), natural_key(t.path))
    if column == 'disc':
        return lambda t: (disc_number(t), track_order(t))
    if column == 'bpm':
        return lambda t: tags.bpm_number(t.current.get('bpm')) or math.inf      # songs without one last
    if column == 'file':
        return lambda t: natural_key(t.path.name)
    if column == 'format':
        return lambda t: t.format.casefold()
    if column == 'cover':
        return lambda t: cover_label(t)
    return lambda t: ((t.current.get(column) or '') == '', (t.current.get(column) or '').casefold())


def sort_by_column(tracks: list[Track], column: str, descending: bool = False) -> list[Track]:
    """The tracks in the order of a table column. Songs with nothing in that column come last, in both directions."""
    if column == 'track':
        blank = lambda t: track_order(t) == math.inf
    elif column in ('file', 'format'):
        blank = lambda t: False
    elif column == 'cover':
        blank = lambda t: not cover_label(t)
    else:
        blank = lambda t: not (t.current.get(column) or '').strip()
    return [*sorted((t for t in tracks if not blank(t)), key=column_key(column), reverse=descending),
            *(t for t in tracks if blank(t))]


def track_total(value: str) -> int:
    match = re.match(r'^\s*\d*\s*/\s*(\d+)\s*$', value or '')
    return int(match[1]) if match else 0


def renumber(tracks: list[Track], moved: list[Track] | None = None) -> list[Track]:
    """Number each album (album artist + album + disc) 1, 2, 3… in the order given; keep totals like /12. With
    ``moved``, only the albums those songs belong to. Singles (no Album tag) are not an album: only the ones that have
    a number already keep counting. Returns the songs whose number changed."""
    counts: dict[tuple, int] = {}
    changed = []
    wanted = None if moved is None else {album_key(track) for track in moved}
    for track in tracks:
        key = album_key(track)
        if wanted is not None and key not in wanted:
            continue
        if not (track.current.get('album') or '').strip() and not (track.current.get('track') or '').strip():
            continue
        counts[key] = counts.get(key, 0) + 1
        new = tags.join_number(counts[key], track_total(track.current.get('track', '')))
        if track.current.get('track') != new:
            track.current['track'] = new
            changed.append(track)
    return changed


def number_tracks(tracks: list[Track]):
    """The given tracks, top to bottom, become track 1, 2, 3… (a total such as /12 is kept)."""
    for number, track in enumerate(tracks, 1):
        track.current['track'] = tags.join_number(number, track_total(track.current.get('track', '')))


def move_block(tracks: list[Track], moving: list[Track], target: int) -> list[Track]:
    """Move ``moving`` as one block so it lands before the item now at index ``target`` (len = end)."""
    ids = {id(t) for t in moving}
    before = sum(1 for t in tracks[:target] if id(t) in ids)
    rest = [t for t in tracks if id(t) not in ids]
    block = [t for t in tracks if id(t) in ids]
    position = max(0, min(len(rest), target - before))
    return rest[:position] + block + rest[position:]


# ---------- values the files can hold ----------

_NUMBER_BEGUN = re.compile(r'\s*\d*\s*/?\s*\d*\s*')     # what a track or disc number looks like while it is typed
_YEAR_BEGUN = re.compile(r'\s*\d{0,3}')


_PLAIN_DATE = re.compile(r'(\d{4})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])')


def shown_date(value: str) -> str:
    """20240531, as many programs store a date, reads 2024-05-31. Only for showing and for exports: the tag itself
    stays as it is, so a song is not unsaved because of it."""
    found = _PLAIN_DATE.fullmatch(value.strip())
    return '-'.join(found.groups()) if found else value


def value_problem(key: str, value: str, tracks: list[Track], finished: bool = True) -> str:
    """Why this value of a field could not be saved in these songs ('' = it can), so the editor says it while the
    person types instead of only after Save. While typing (``finished=False``) a value that is only begun ("3/", "20")
    is not a problem yet."""
    id3 = any(track.kind == 'id3' for track in tracks)
    if key == 'genre' and finished and value.strip() and id3 and not tags.fits_id3('genre', value.strip()):
        return texts.BAD_GENRE.format(value=value.strip())          # players read "80" as the code of another genre
    try:
        if key in ('track', 'disc'):
            numbers = tags.split_number(value)
            if min(numbers) < 0:
                raise TagError(value)
            if max(numbers) > NUMBER_MAX and any(track.kind == 'mp4' for track in tracks):
                return texts.NUMBER_TOO_LARGE.format(field=texts.FIELD_LABELS[key], most=NUMBER_MAX)
        elif key == 'date' and id3:                                 # the other kinds take any text
            tags.id3_date(value)
    except TagError:
        if finished or not (_YEAR_BEGUN if key == 'date' else _NUMBER_BEGUN).fullmatch(value):
            return (texts.BAD_YEAR if key == 'date' else texts.BAD_NUMBER).format(field=texts.FIELD_LABELS[key])
    return ''


def export_fields(fields: dict, target: 'ExportTarget') -> tuple[dict, list[str]]:
    """The tags as the export can hold them, and a line for its report about each one that had to change. An export
    writes every tag anew, so an odd value the owner never typed ("A1" from vinyl, "1 of 12", the year "unknown") must
    not stop the song."""
    fields, notes = dict(fields), []
    for key in ('track', 'disc'):
        value = fields.get(key, '')
        try:
            numbers = tags.split_number(value)
            usable = min(numbers) >= 0 and max(numbers) <= NUMBER_MAX
        except TagError:
            usable = False
        if not usable:
            found = re.fullmatch(r'\D*(\d{1,4})\s*(?:of|de|/|-)\s*(\d{1,4})\D*', value, re.IGNORECASE)
            fields[key] = f'{int(found[1])}/{int(found[2])}' if found else ''
            notes.append(_changed_note(key, value, fields[key]))
    value = fields['date'] = shown_date(fields.get('date', ''))
    if target is SPOTIFY:                           # (.m4a takes any text as the year)
        try:
            fields['date'] = tags.id3_date(value)
        except TagError:
            found = re.search(r'(?<!\d)(1[89]\d\d|20\d\d)(?!\d)', value)
            fields['date'] = found[1] if found else ''
            notes.append(_changed_note('date', value, fields['date']))
        if fields.get('genre') and not tags.fits_id3('genre', fields['genre']):
            notes.append(f'Genre "{fields["genre"]}" left out: players read it as the code of another genre.')
            fields['genre'] = ''
    return {key: value for key, value in fields.items() if value}, notes


def _changed_note(key: str, value: str, now: str) -> str:
    name = tags.LABELS[key]                         # the report is in English, like its other notes
    return f'{name} "{value}" written as {now}.' if now else f'{name} "{value}" left out: not a number the file can hold.'


# ---------- batch editing ----------

def shared_value(tracks: list[Track], key: str) -> str:
    """The value every track has, or KEEP_TEXT when they differ."""
    values = {t.current.get(key, '') for t in tracks if key != 'explicit' or t.can_explicit}
    if key == 'date':
        values = {shown_date(value) for value in values}
    if not values:
        return ''
    return values.pop() if len(values) == 1 else KEEP_TEXT


def apply_edit(tracks: list[Track], key: str, text: str, snapshot: dict[int, dict]):
    """Set one field on every track. Typing KEEP_TEXT back restores each track's own value
    from ``snapshot`` ({id(track): current-before-editing})."""
    for track in tracks:
        if key == 'explicit' and not track.can_explicit:
            continue
        if text == KEEP_TEXT:
            track.current[key] = snapshot.get(id(track), track.current).get(key, '')
        else:
            track.current[key] = text


def clear_metadata(tracks: list[Track]):
    for track in tracks:
        track.current = {key: '' for key in FIELD_KEYS}
        track.cover = None
        track.clear_all = True


def set_cover(tracks: list[Track], image: bytes):
    tags.image_mime(image)   # JPEG or PNG only
    for track in tracks:
        track.cover = bytes(image)


def remove_cover(tracks: list[Track]) -> int:
    """Take the cover off these songs; one that has none in its file only loses a new cover that is not saved yet.
    Returns how many songs had something to remove."""
    count = 0
    for track in tracks:
        without = None if track.cover_count else KEEP
        count += track.cover is not without
        track.cover = without
    return count


def has_cover(track: Track) -> bool:
    """Will the song have a cover once its edits are saved?"""
    return bool(track.cover_count) and not track.clear_all if track.cover is KEEP else track.cover is not None


def cover_label(track: Track) -> str:
    if track.cover is None:
        return texts.COVER_REMOVED
    if track.cover is not KEEP:
        return texts.COVER_NEW
    if track.cover_count:
        return texts.COVER_YES if track.cover_count == 1 else texts.COVER_YES_COUNT.format(count=track.cover_count)
    return ''


def preview_cover(track: Track) -> tuple[bytes | None, str]:
    """(image bytes or None, caption) for the cover preview."""
    if track.cover is None:
        return None, texts.COVER_REMOVED_CAPTION
    if track.cover is not KEEP:
        return track.cover, texts.COVER_NEW_CAPTION
    try:
        found = tags.read_cover(track.path)
    except MultitoolError:
        return None, texts.PREVIEW_UNAVAILABLE
    return (found[0], texts.COVER_EMBEDDED_CAPTION) if found else (None, texts.NO_COVER)


# ---------- saving ----------

@dataclass
class Saved:
    path: Path              # where the tagged file now is
    in_place: bool          # True: a file this app made was updated; False: a new copy in Tagged\
    fields: dict
    cover_count: int
    format: str
    replaced: safety.Replaced | None = None     # "Save to original": the owner's file was changed (old version where)


def _check_cover(after: tags.TagInfo, want_cover, before_count: int, clear_all: bool, label: str):
    if want_cover is None or (clear_all and want_cover is KEEP):
        expected = 0
    elif want_cover is KEEP:
        expected = before_count
    else:
        expected = 1
    if after.cover_count != expected:
        raise TagError(texts.COVER_CHECK_FAILED.format(name=label, found=after.cover_count, expected=expected))


PATH_MAX = 240            # characters: Windows and many programs refuse paths near 260


def tagged_parts(track: Track, added: Path | None, guard: OutputGuard) -> list[str]:
    """Keep folders: the folders inside Tagged for a song that came in with the folder ``added`` (that folder's own
    name, then the ones inside it). [] = directly in Tagged: a song added on its own, or one whose folder is unknown."""
    if added is None:
        return []
    home = (track.source or track.path).parent
    tagged = guard.root / safety.TAGGED
    try:
        if home.is_relative_to(tagged):             # the Tagged folder itself was added: no Tagged inside Tagged
            parts = home.relative_to(tagged).parts
        else:
            parts = (added.name or added.drive.replace(':', ''), *home.relative_to(added).parts)
    except ValueError:
        return []
    # The app's own temporary folders start like this, and leftovers of them are cleaned up: never an album.
    parts = [f'_{part}' if part.lower().startswith(safety.WORKSPACE_PREFIX) else part for part in parts if part]
    while parts and len(str(tagged.joinpath(*parts, track.path.name))) > PATH_MAX:
        parts.pop()
    return parts


def save_track(track: Track, guard: OutputGuard, cancel=None, publish=nullcontext,
               log=lambda line: None, to_original: bool = False, parts=()) -> Saved:
    """Write the track's edits. Files this app created are updated in place; anything else
    (your library) is copied into Tagged\\ first, so the original is never opened for writing.
    A file the app made but that changed since (another program edited it) counts as "anything else".
    ``parts``: folders inside Tagged\\ a new copy goes into (``tagged_parts``).
    ``to_original`` ("Save to original"): the edited copy replaces the file itself, after every check below, through
    ``OutputGuard.replace_original`` (the old version goes to the Recycle Bin), also when the file is one the app
    made (it is then listed again as the app's, with its new contents)."""
    source = track.path.resolve()
    if not source.is_file():
        raise TagError(texts.NO_LONGER_EXISTS.format(name=source.name))
    made_by_app = guard.is_own(source)
    own = made_by_app and not to_original
    if own and not guard.unchanged_since_recorded(source, cancel):
        log(f'{source.name} was changed by another program after the app made it, so it is not replaced: '
            f'a new copy is saved in {safety.TAGGED} instead.')
        own = False
    changes = track.changes()
    with guard.workspace(safety.TAGGED) as workspace:
        if to_original:
            temp, stamp = guard.copy_original_in(source, workspace, cancel)
        else:
            temp = guard.copy_in(source, workspace, cancel)
        before = tags.read_tags(temp)
        audio_before = media.audio_fingerprint(temp, cancel)
        after = tags.write_tags(temp, guard, changes, cover=track.cover, clear_all=track.clear_all)
        problems = tags.same_fields(tags.expected_fields(before.fields, changes, track.clear_all,
                                                          before.can_explicit), after.fields)
        if problems:
            raise TagError(f'{source.name}: ' + '; '.join(problems))
        _check_cover(after, track.cover, before.cover_count, track.clear_all, source.name)
        if media.audio_fingerprint(temp, cancel) != audio_before:
            raise TagError(texts.AUDIO_CHANGED.format(name=source.name))
        if cancel is not None and cancel.cancelled:
            raise Cancelled()
        replaced = None
        if own:
            target = guard.replace_own(temp, source, source=source, kind='tag')
        elif to_original:
            replaced = guard.replace_original(temp, stamp, kind='tag', cancel=cancel)
            target = replaced.path
            if made_by_app:
                guard.record(target, source=source, kind='tag')     # still the app's file, with its new contents
        else:
            with publish():
                target = guard.finalize(temp, guard.folder(safety.TAGGED, *parts), source.name, source=source,
                                        kind='tag', cancel=cancel)
    return Saved(target, own or to_original, dict(after.fields), after.cover_count, after.format, replaced)


def save_many(tracks: list[Track], guard: OutputGuard, *, cancel=None, log=lambda line: None,
              report=lambda done, total, name: None, workers: int | None = None, to_original: bool = False,
              folders: list[Path | None] | None = None) -> list:
    """Save several tracks, several at a time. ``folders`` (keep folders): the added folder each one came in with, so
    the copies in Tagged keep it. One outcome per track, in order: a Saved, the
    MultitoolError that stopped it (Cancelled included), or parallel.NOT_RUN if Cancel came first.
    Every check of save_track still runs for every file."""
    total = len(tracks)
    finished = []
    order = parallel.NameOrder(safety.safe_filename(t.path.name) for t in tracks)

    def one(number, track):
        try:
            if cancel is not None:
                cancel.check()
            return save_track(track, guard, cancel, publish=lambda: order.turn(number), log=log,
                              to_original=to_original,
                              parts=tagged_parts(track, folders[number], guard) if folders else ())
        except MultitoolError as error:
            if not isinstance(error, Cancelled):
                log(f'{track.path.name}: {error}')
            raise
        finally:
            order.finish(number)
            finished.append(number)
            report(len(finished), total, track.path.name)

    return parallel.run_all(one, tracks, workers=workers or parallel.file_workers(), cancel=cancel)


def apply_saved(track: Track, saved: Saved):
    """Point the track at its saved file, so later edits update that copy instead of making another."""
    track.path = saved.path
    track.original = dict(saved.fields)
    track.current = dict(saved.fields)
    track.cover_count = saved.cover_count
    track.format = saved.format
    track.cover = KEEP
    track.clear_all = False
    track.problem = ''
    track.status = (texts.STATUS_SAVED_ORIGINAL if saved.replaced is not None
                    else texts.STATUS_SAVED if saved.in_place else texts.STATUS_SAVED_TAGGED)


# ---------- exports ----------

@dataclass(frozen=True)
class ExportTarget:
    key: str
    name: str
    subfolder: str
    extension: str
    encoder: str
    muxer: str
    bitrate: int                 # kbps
    codec: str                   # codec name ffprobe reports for the output (and for sources that are copied)
    kind: str                    # manifest kind


APPLE = ExportTarget('apple', 'Apple Music', safety.APPLE, 'm4a', 'aac', 'ipod', 256, 'aac', 'export-apple')
SPOTIFY = ExportTarget('spotify', 'Spotify', safety.SPOTIFY, 'mp3', 'libmp3lame', 'mp3', 320, 'mp3', 'export-spotify')
TARGETS = {APPLE.key: APPLE, SPOTIFY.key: SPOTIFY}
MP3_RATES = (8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000)
COVER_LARGE = 2 * 1024 * 1024     # bytes; a larger picture is offered to be made smaller before it goes into every song
COVER_SIDE = 1400         # px; how large it is then: sharp on any screen
COVER_MAX = 1000          # px; Spotify's mobile apps are reported to miss very large covers
LENGTH_TOLERANCE = 0.1    # seconds of decoded audio allowed to differ after re-encoding


@dataclass
class Exported:
    source: Path
    path: Path | None = None
    notes: list[str] = field(default_factory=list)
    error: str = ''


@dataclass
class ExportFacts:
    """What an export will do with one file, found before it starts (``export_facts``, slow: run it in the background)."""
    codec: str = ''                     # the file's audio codec ('' if it could not be read)
    left_out: list[str] = field(default_factory=list)   # tags with no place in the export (lyrics, ReplayGain…)


def export_facts(track: Track) -> ExportFacts:
    """Read what the export preview needs from one file: its audio codec and the tags that are not carried over."""
    facts = ExportFacts()
    try:
        facts.codec = media.first_audio(media.probe(track.path)).get('codec_name') or ''
    except (MultitoolError, OSError):
        pass
    if not track.clear_all:
        try:
            facts.left_out = tags.other_tags(track.path)
        except (MultitoolError, OSError):
            pass
    return facts


def export_facts_many(tracks: list[Track], *, workers: int | None = None) -> list[ExportFacts]:
    """``export_facts`` for several tracks at a time (each runs ffprobe), in the given order (V8.6.1)."""
    outcomes = parallel.run_all(lambda _number, track: export_facts(track), tracks,
                                workers=workers or parallel.file_workers())
    return [outcome if isinstance(outcome, ExportFacts) else ExportFacts() for outcome in outcomes]


def export_preview(target: ExportTarget, facts: list[ExportFacts]) -> str:
    """The short summary the export window shows before anything is written (UX-14): which files keep their audio as
    it is (so the bitrate only applies to the others) and which tags are not carried over."""
    lines = []
    copied = sum(f.codec == target.codec for f in facts)
    if copied:
        kind = target.codec.upper()
        if copied == len(facts):
            lines.append(texts.PREVIEW_ALL_COPIED.format(count=copied, kind=kind, bitrate=target.bitrate))
        else:
            lines.append(texts.PREVIEW_SOME_COPIED.format(count=len(facts) - copied, copied=copied, total=len(facts),
                                                          kind=kind, bitrate=target.bitrate))
    counts: dict[str, int] = {}
    for f in facts:
        for name in f.left_out:
            counts[name] = counts.get(name, 0) + 1
    if counts:
        listed = ', '.join(texts.PREVIEW_SONGS.format(count=n, name=name) for name, n in sorted(counts.items()))
        lines.append(texts.PREVIEW_NOT_CARRIED.format(listed=listed))
    return '\n'.join(lines)


def output_rate(target: ExportTarget, rate: int) -> int:
    """Keep the source sample rate where the format allows; hi-res goes to 44.1 or 48 kHz."""
    if rate > 48000:
        return 44100 if rate % 44100 == 0 else 48000
    if target is SPOTIFY and rate not in MP3_RATES:
        return min(MP3_RATES, key=lambda r: abs(r - rate))
    return rate


def prepare_cover(image: bytes, workspace: Path, square: bool, cancel=None,
                  limit: int | None = COVER_MAX) -> tuple[bytes, list[str]]:
    """Return a cover the target handles well: Spotify gets one square JPEG of at most COVER_MAX px;
    Apple keeps JPEG/PNG as they are (anything else becomes JPEG), or gets a square of any size (``limit`` None)."""
    notes = []
    try:
        mime = tags.image_mime(image)
    except TagError:
        mime = ''
    if not square and mime:
        return image, notes
    # Both ffprobe and FFmpeg must detect the actual image format from its contents.
    source = workspace / 'cover-in'
    source.write_bytes(image)
    info = media.probe(source, cancel=cancel)
    picture = next((s for s in info.get('streams', []) if s.get('codec_type') == 'video'), None)
    if picture is None:
        raise ConversionError(texts.COVER_UNREADABLE)
    width, height = int(picture.get('width') or 0), int(picture.get('height') or 0)
    filters = []
    if square and width != height:
        filters.append("crop=w='min(iw,ih)':h='min(iw,ih)'")
        notes.append(f'Cover cropped from {width}×{height} to a centred square.')
    if square and limit and min(width, height) > limit:
        filters.append(f"scale=w='min({limit},iw)':h='min({limit},ih)'")
        notes.append(f'Cover resized to {limit}×{limit}.')
    if square and not filters and (mime == 'image/jpeg' or mime and not limit):
        return image, notes
    return _as_jpeg(source, workspace, filters, cancel), notes


def _as_jpeg(source: Path, workspace: Path, filters: list[str], cancel=None) -> bytes:
    output = workspace / 'cover.jpg'
    args = [proc.exe('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'error', '-y', '-i', str(source)]
    if filters:
        args += ['-vf', ','.join(filters)]
    args += ['-frames:v', '1', '-q:v', '2', '-f', 'mjpeg', str(output)]
    proc.run(args, cancel=cancel)
    return output.read_bytes()


def cover_fits(image: bytes) -> bool:
    """True for the pictures every music file can hold as they are (JPEG, PNG)."""
    try:
        return bool(tags.image_mime(image))
    except TagError:
        return False


def make_cover(image: bytes, guard: OutputGuard, side: int | None = None, cancel=None) -> bytes:
    """Any picture as a JPEG cover, no wider or higher than ``side`` when given (slow: run it in the background)."""
    with guard.workspace(safety.TAGGED) as workspace:
        source = workspace / 'cover-in'
        source.write_bytes(image)
        filters = [f"scale=w='min({side},iw)':h='min({side},ih)':force_original_aspect_ratio=decrease"] if side else []
        try:
            return _as_jpeg(source, workspace, filters, cancel)
        except (ProcessFailed, OSError) as error:
            raise ConversionError(texts.COVER_UNREADABLE) from error


def crop_covers(tracks: list[Track], guard: OutputGuard, cancel=None) -> list[bytes | MultitoolError | None]:
    """Each song's own cover (the unsaved new one, or the one in its file) cut to the square in its middle, at full size;
    None for a song without one or with a square one, the problem for one that cannot be read. Slow: run it in the
    background."""
    made: dict[str, bytes | None] = {}          # songs of an album share a cover: cut once
    results = []
    with guard.workspace(safety.TAGGED) as workspace:
        for track in tracks:
            if cancel is not None:
                cancel.check()
            try:
                cover = track.cover
                if cover is KEEP:
                    found = tags.read_cover(track.path) if track.cover_count and not track.clear_all else None
                    cover = found[0] if found else None
                key = hashlib.sha256(cover).hexdigest() if cover is not None else ''
                if key and key not in made:
                    cut, notes = prepare_cover(cover, workspace, True, cancel, limit=None)
                    made[key] = cut if notes else None          # no note: it is square already
                results.append(made[key] if key else None)
            except Cancelled:
                raise
            except (MultitoolError, OSError) as error:
                results.append(MultitoolError(f'{track.path.name}: {error}'))
    return results


def size_text(count: int) -> str:
    """'4.1 MB', or '850 KB' below one megabyte."""
    return f'{count / 1048576:.1f} MB' if count >= 1048576 else f'{max(1, round(count / 1024))} KB'


class PreparedCovers:
    """The covers one export batch has already prepared, by the image's SHA-256 and the target's shape, so an album
    cover shared by every track is read and re-encoded once instead of once per track (V8.6.1). Kept in memory for
    that batch only; each file is still checked for exactly one cover after its tags are written."""

    def __init__(self):
        self._lock = threading.Lock()
        self._locks: dict[tuple, threading.Lock] = {}
        self._made: dict[tuple, tuple[bytes, list[str]]] = {}

    def prepare(self, image: bytes, workspace: Path, square: bool, cancel=None,
                limit: int | None = COVER_MAX) -> tuple[bytes, list[str]]:
        key = (hashlib.sha256(image).hexdigest(), square, limit)
        with self._lock:
            key_lock = self._locks.setdefault(key, threading.Lock())
        with key_lock:                      # tracks wanting the same cover wait for the first one to make it
            if key not in self._made:       # a failure is not kept: the next track tries again
                cover, notes = prepare_cover(image, workspace, square, cancel, limit)
                self._made[key] = (cover, list(notes))
            cover, notes = self._made[key]
            return cover, list(notes)


def export_track(track: Track, target: ExportTarget, guard: OutputGuard, *, explicit: bool = False,
                 cancel=None, log=lambda line: None, progress=lambda p: None, publish=nullcontext,
                 folder: Path | None = None, album: str = '', covers: PreparedCovers | None = None,
                 name: str = '', square: bool = False) -> Exported:
    """Make one Apple Music (.m4a AAC 256k) or Spotify (.mp3 320k, ID3v2.3) file from a track,
    using its current (possibly unsaved) tags and cover.

    folder: where the file goes (default: the target's export folder).
    album:  album name for a track whose Album tag is empty (a filled-in Album tag is kept).
    covers: the batch's covers already prepared (``export_many`` shares one between its tracks).
    name:   the finished file's name (default: the song's own, with the target's extension).
    square: crop a cover that is not square for Apple Music too (Spotify always gets a square)."""
    source = track.path.resolve()
    result = Exported(source)
    info = media.probe(source, cancel=cancel)
    streams = media.audio_streams(info)
    if not streams:
        raise ConversionError(texts.NO_AUDIO_STREAM.format(name=source.name))
    stream = streams[0]
    codec = stream.get('codec_name') or ''
    rate = int(stream.get('sample_rate') or 0)
    channels = int(stream.get('channels') or 0)
    copy_audio = codec == target.codec

    with guard.workspace(target.subfolder) as workspace:
        output = workspace / f'export.{target.extension}'
        if copy_audio and target is SPOTIFY and source.suffix.lower() == '.mp3':
            # Byte copy: the MP3 audio (and its gapless header) stays exactly as it was.
            output = guard.copy_in(source, workspace, cancel)
            result.notes.append('Already MP3: audio copied as-is, without re-encoding.')
        else:
            args = [proc.exe('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'warning', '-n',
                    '-protocol_whitelist', 'file,pipe', '-i', str(source), '-map', f'0:{stream["index"]}',
                    '-map_metadata', '-1', '-map_chapters', '-1']
            if copy_audio:
                args += ['-c:a', 'copy']
                result.notes.append(f'Already {codec.upper()}: audio copied as-is, without re-encoding.')
            else:
                args += ['-c:a', target.encoder, '-b:a', f'{target.bitrate}k']
                new_rate = output_rate(target, rate) if rate else 0
                if new_rate and new_rate != rate:
                    args += ['-ar', str(new_rate)]
                    result.notes.append(f'Sample rate {rate} → {new_rate} Hz.')
                if channels > 2:
                    args += ['-ac', '2']
                    result.notes.append(f'{channels} channels mixed down to stereo.')
                if not encode.is_lossless(codec):
                    result.notes.append(f'Source is lossy ({codec}); re-encoding cannot add back lost detail.')
            if target is SPOTIFY:
                args += ['-id3v2_version', '3', '-write_id3v1', '0']
            args += ['-f', target.muxer, str(output)]
            total = media.duration(info) or 0
            encode.run_ffmpeg(args, duration=total, progress=progress, log=log, cancel=cancel)
        if cancel is not None and cancel.cancelled:
            raise Cancelled()

        # Tags: the track's current values (edits included), written fresh. Tags outside the app's
        # fields are not copied across formats; the report lists them so nothing is lost silently.
        try:
            dropped = [] if track.clear_all else tags.other_tags(source)
        except TagError as error:
            dropped = []
            log(f'{source.name}: could not list its other tags: {error}')
        if dropped:
            result.notes.append('Not carried over: ' + ', '.join(dropped))
        fields = {key: value for key, value in track.current.items() if value}
        if album.strip() and not fields.get('album'):
            fields['album'] = album.strip()
        if explicit:
            fields['explicit'] = 'Explicit'
        fields, notes = export_fields(fields, target)
        result.notes.extend(notes)
        cover = track.cover
        if cover is KEEP:
            found = None if track.clear_all else tags.read_cover(source)
            cover = found[0] if found else None
        notes = []
        if cover is not None:
            cover, notes = (covers.prepare if covers is not None else prepare_cover)(
                cover, workspace, square=square or target is SPOTIFY, cancel=cancel,
                limit=COVER_MAX if target is SPOTIFY else None)
        result.notes.extend(notes)
        after = tags.write_tags(output, guard, fields, cover=cover, clear_all=True,
                                id3_version=3 if target is SPOTIFY else None)

        # Checks: right codec, full length, requested tags, exactly the expected cover. The output is read and
        # decoded whole in one ffprobe run (its codec, sample rate and sample count).
        samples_after, checked = media.decoded_audio(output, cancel)
        if checked.get('codec_name') != target.codec:
            raise ConversionError(texts.WRONG_CODEC.format(name=source.name, found=checked.get('codec_name'),
                                                       expected=target.codec))
        seconds_before = media.decoded_samples(source, cancel) / (rate or 1)
        seconds_after = samples_after / (int(checked.get('sample_rate') or 0) or 1)
        if abs(seconds_before - seconds_after) > LENGTH_TOLERANCE:
            raise ConversionError(texts.LENGTH_CHANGED.format(name=source.name, before=seconds_before,
                                                              after=seconds_after))
        problems = tags.same_fields(tags.expected_fields({}, fields, True, True), after.fields)
        if problems:
            raise TagError(f'{source.name}: ' + '; '.join(problems))
        if after.cover_count != (1 if cover is not None else 0):
            raise TagError(texts.WRONG_COVER_COUNT.format(name=source.name, expected=1 if cover is not None else 0,
                                                      found=after.cover_count))
        if target is SPOTIFY and after.id3_version != 3:
            raise TagError(texts.NOT_ID3V23.format(name=source.name))
        if cancel is not None and cancel.cancelled:
            raise Cancelled()
        with publish():
            result.path = guard.finalize(output, folder or guard.folder(target.subfolder),
                                         name or f'{source.stem}.{target.extension}', source=source, kind=target.kind,
                                         cancel=cancel)
    progress(100.0)
    return result


def write_report(guard: OutputGuard, target: ExportTarget, results: list[Exported], *, explicit: bool,
                 cancelled: bool = False, folder: Path | None = None) -> Path:
    stamp = datetime.now()
    done = [r for r in results if r.path]
    failed = [r for r in results if r.error]
    lines = [f'{target.name} export — {stamp:%Y-%m-%d %H:%M}', '',
             f'Exported: {len(done)}    Failed: {len(failed)}' + ('    (cancelled before the end)' if cancelled else ''),
             f'Format: {target.extension.upper()} {target.codec.upper()} {target.bitrate} kbps'
             f'{" (ID3v2.3, one square JPEG cover)" if target is SPOTIFY else ""}',
             f'Mark as Explicit: {"yes" if explicit else "no"}']
    if folder is not None:
        lines.append(f'Folder: {folder.relative_to(guard.root)}')
    lines.append('')
    if target is SPOTIFY and explicit:
        lines += ['Note: the explicit tag (ITUNESADVISORY) was written, but Spotify does not show an E badge',
                  'for local files; Apple Music, iTunes and other players do read it.', '']
    for r in results:
        if r.path:
            lines.append(f'OK      {r.source}')
            lines.append(f'        → {r.path.name}')
        else:
            lines.append(f'FAILED  {r.source}')
            lines.append(f'        {r.error}')
        for note in r.notes:
            lines.append(f'        note: {note}')
    with guard.workspace(target.subfolder) as workspace:
        temp = workspace / 'report.txt'
        temp.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        return guard.finalize(temp, guard.folder(target.subfolder),
                              f'{target.name} export report {stamp:%Y-%m-%d %H-%M}.txt', kind='report')


def default_export_name(tracks: list[Track]) -> str:
    """Suggested folder name for an export: the album all tracks share, else a single track's title."""
    albums = {(t.current.get('album') or '').strip() for t in tracks}
    if len(albums) == 1 and '' not in albums:
        return albums.pop()
    if len(tracks) == 1:
        return (tracks[0].current.get('title') or '').strip() or tracks[0].path.stem
    return ''


def export_name(track: Track, target: ExportTarget, pattern: str = '', folder: Path = Path()) -> str:
    """The exported file's name: from the tags (``pattern``) where they are filled in, else the song's own."""
    suffix = f'.{target.extension}'
    named = rename.file_name(track.current, pattern, suffix, folder) if pattern else ''
    return named or safety.safe_filename(track.path.resolve().stem + suffix)


def export_many(tracks: list[Track], target: ExportTarget, guard: OutputGuard, *, explicit: bool = False,
                cancel=None, log=lambda line: None, report=lambda done, total, name: None,
                progress=lambda p: None, workers: int | None = None, folder_name: str | None = None,
                album: str = '', cover: bytes | None = None, names: str = '',
                square: bool = False) -> tuple[list[Exported], Path]:
    """Export several tracks, several at a time (one failure doesn't stop the rest), and save a report.

    Results keep the order of ``tracks``. After Cancel, files already finished are kept and
    listed; the rest are left out and the report says the export was cancelled.

    folder_name: put the files in a brand-new folder of this name inside the target's export folder
                 ("Name (1)" if the name is taken). It is removed again if nothing could be exported.
    album:       album name for tracks whose Album tag is empty.
    cover:       image embedded in every exported file instead of each track's own cover.
    names:       a pattern of ``rename.PATTERNS``: files are named from their tags ('' = as the songs' own files; so
                 is a song without the tags the pattern needs).
    square:      crop covers that are not square (Spotify's always are).
    """
    proc.exe('ffmpeg')
    proc.exe('ffprobe')
    if folder_name is not None and not folder_name.strip():
        raise MultitoolError(texts.NAME_THE_FOLDER)
    if cover is not None:
        tracks = [dataclasses.replace(t, cover=bytes(cover)) for t in tracks]
    total = len(tracks)
    meter = parallel.Progress(total, progress)
    folder = guard.new_folder(target.subfolder, folder_name.strip()) if folder_name is not None else None
    file_names = [export_name(t, target, names, folder or guard.root / target.subfolder) for t in tracks]
    order = parallel.NameOrder(file_names)
    covers = PreparedCovers()

    def one(number, track):
        try:
            if cancel is not None:
                cancel.check()
            report(number, total, track.path.name)
            return export_track(track, target, guard, explicit=explicit, cancel=cancel, log=log,
                                progress=lambda p, n=number: meter.set(n, p),
                                publish=lambda: order.turn(number), folder=folder, album=album, covers=covers,
                                name=file_names[number], square=square)
        finally:
            order.finish(number)

    try:
        outcomes = parallel.run_all(one, tracks, workers=workers or parallel.file_workers(), cancel=cancel)
    finally:
        if folder is not None and not any(folder.iterdir()):
            folder.rmdir()          # nothing made it: don't leave an empty folder behind
    results: list[Exported] = []
    cancelled = cancel is not None and cancel.cancelled
    for track, outcome in zip(tracks, outcomes):
        if outcome is parallel.NOT_RUN or isinstance(outcome, Cancelled):
            cancelled = True
        elif isinstance(outcome, MultitoolError):
            results.append(Exported(track.path, error=str(outcome)))
            log(f'{track.path.name}: {outcome}')
        else:
            results.append(outcome)
    path = write_report(guard, target, results, explicit=explicit, cancelled=cancelled,
                        folder=folder if folder is not None and folder.is_dir() else None)
    return results, path
