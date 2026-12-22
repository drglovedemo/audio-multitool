"""File names from tags (v.8.10.0): "01 - Artist - Title". Used by Rename files… and by the exports. No window code here.

Only files this app made (its list of created files, ``OutputGuard``) are ever renamed, inside their own folder, never
over another file, and only while they are exactly as the app made them: a file another program changed since is the
owner's business now. Everything else is only told why it stays as it is.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from core import safety
from core.errors import Cancelled, MultitoolError
from core.safety import OutputGuard

from . import texts

PATTERNS = {'artist_title': ('artist', 'title'), 'track_title': ('track', 'title'),
            'track_artist_title': ('track', 'artist', 'title')}
PATH_LENGTH = 236           # characters in a whole path, with room for " (1)" below Windows' 260
BACKUP = 'original-backup'  # safety copies of originals (core/safety.py): found again by their name, so it stays
SHORTEST = 24               # a name is never cut shorter than this
# What Windows does not allow in a name, as people write it by hand; car stereos show these too.
_PLAIN = str.maketrans({'/': '-', '\\': '-', '|': '-', ':': ' -', '"': "'", '<': '(', '>': ')', '?': '', '*': ''})


def missing(fields: dict[str, str], pattern: str) -> list[str]:
    """The tags the pattern needs and the song does not have."""
    return [key for key in PATTERNS[pattern] if not _part(fields, key)]


def _part(fields: dict[str, str], key: str) -> str:
    text = (fields.get(key) or '').strip()
    if key == 'track':
        number = text.split('/')[0].strip()             # "3/12" is number 3
        return f'{int(number):02d}' if number.isascii() and number.isdigit() and int(number) else ''
    return ' '.join(text.translate(_PLAIN).split()).strip('. ')


def file_name(fields: dict[str, str], pattern: str, suffix: str, folder: Path) -> str:
    """"01 - Artist - Title.mp3" for a file in ``folder``; '' when a tag it needs is empty."""
    if missing(fields, pattern):
        return ''
    stem = ' - '.join(_part(fields, key) for key in PATTERNS[pattern])
    room = max(SHORTEST, PATH_LENGTH - len(str(folder)) - 1 - len(suffix))
    return safety.safe_filename(stem[:room].rstrip('. ') + suffix)


# ---------- renaming the app's own files ----------

@dataclass
class Look:
    """What the disk and the app's list say about the songs' files (read on a helper thread)."""
    made: dict[str, dict]           # the files this app made: normcased path -> its entry in the list
    taken: dict[str, set[str]]      # normcased folder -> the names in it, in small letters
    gone: set[str]                  # normcased paths that are not there any more


@dataclass
class Planned:
    track: object
    name: str = ''                  # the new file name; '' = it stays as it is, because of
    why: str = ''


def key_of(path) -> str:
    return os.path.normcase(str(path))


def same_name(a, b) -> bool:
    """Do these paths name the same file entry (only the capitals differ, at most)?"""
    return str(a).casefold() == str(b).casefold()


def made_by_app(guard: OutputGuard) -> dict[str, dict]:
    return {key_of(guard.root / str(entry.get('path'))): entry for entry in guard.entries()}


def look(paths, guard: OutputGuard) -> Look:
    made, taken, gone = made_by_app(guard), {}, set()
    for path in paths:
        if key_of(path) not in made:
            continue
        if not path.is_file():
            gone.add(key_of(path))
            continue
        folder = key_of(path.parent)
        if folder not in taken:
            taken[folder] = {name.casefold() for name in os.listdir(path.parent)}
    return Look(made, taken, gone)


def plan(tracks, pattern: str, seen: Look) -> list[Planned]:
    """What each song's file would be called, one after the other as the renaming goes: a name that is taken (also by a
    song renamed just before) gets " (1)"."""
    taken = {folder: set(names) for folder, names in seen.taken.items()}
    planned = []
    for track in tracks:
        path = track.path
        if key_of(path) not in seen.made:
            planned.append(Planned(track, why=texts.STAYS_ORIGINAL))
        elif seen.made[key_of(path)].get('kind') == BACKUP:
            planned.append(Planned(track, why=texts.STAYS_BACKUP))
        elif key_of(path) in seen.gone:
            planned.append(Planned(track, why=texts.STAYS_GONE))
        elif track.changed:
            planned.append(Planned(track, why=texts.STAYS_UNSAVED))
        elif lacking := missing(track.current, pattern):
            names = ', '.join(texts.FIELD_LABELS[key] for key in lacking)
            planned.append(Planned(track, why=texts.STAYS_MISSING.format(fields=names)))
        else:
            name = _free(file_name(track.current, pattern, path.suffix, path.parent), path.name,
                         taken[key_of(path.parent)])
            planned.append(Planned(track, name) if name else Planned(track, why=texts.STAYS_NAMED))
    return planned


def _free(wanted: str, now: str, taken: set[str]) -> str:
    """The name the file gets when ``wanted`` may be taken; '' when it already has it."""
    stem, suffix = Path(wanted).stem, Path(wanted).suffix
    name, number = wanted, 0
    while name != now and name.casefold() != now.casefold() and name.casefold() in taken:
        number += 1
        name = f'{stem} ({number}){suffix}'
    if name == now:
        return ''
    if number and name.casefold() == now.casefold():
        return ''                                       # "Song (1)" next to "Song": nothing better is free
    taken.discard(now.casefold())
    taken.add(name.casefold())
    return name


def rename_many(items, guard: OutputGuard, cancel=None, report=lambda done, total, name: None):
    """Rename the files ``[(path, new name), …]`` one by one. Yields the new path, or the ``MultitoolError`` that says why
    one stayed as it was; ends early after Cancel."""
    made = made_by_app(guard)
    for number, (path, name) in enumerate(items):
        if cancel is not None and cancel.cancelled:
            return
        report(number, len(items), path.name)
        try:
            yield _rename(path, name, guard, made.get(key_of(path)), cancel)
        except Cancelled:
            return
        except MultitoolError as error:
            yield error
        except OSError as error:
            yield MultitoolError(texts.RENAME_FAILED.format(name=path.name, reason=error.strerror or error))


def _rename(path: Path, name: str, guard: OutputGuard, entry: dict | None, cancel) -> Path:
    if entry is None or not guard.is_own(path):
        raise MultitoolError(f'{path.name}: {texts.STAYS_ORIGINAL}')
    if entry.get('kind') == BACKUP:
        raise MultitoolError(f'{path.name}: {texts.STAYS_BACKUP}')
    if not guard.unchanged_since_recorded(path, cancel):
        raise MultitoolError(f'{path.name}: {texts.STAYS_CHANGED}')
    # The list keeps saying where the file came from (Download looks a link up there).
    new = guard.rename_own(path, name, source=entry.get('source'), kind=entry.get('kind') or '')
    if new.name == path.name:
        raise MultitoolError(f'{path.name}: {texts.STAYS_IN_USE}')
    return new
