"""Saving edited tags of one song, with every check: a copy in Tagged, the app's own file updated in place, or (only when
the owner asked for it) the original itself. No window code here. Library & Tags and BPM & Key both save through this
(v.8.10.0; it was Library's own before).

Sources are only ever read. The one exception is ``to_original=True`` ("Save to original"), which goes through
``OutputGuard.replace_original`` (the old version goes to the Recycle Bin).
"""
from __future__ import annotations

from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path

from . import media, safety, tags, texts
from .errors import Cancelled, TagError
from .safety import ChangedMeanwhile, OutputGuard
from .tags import KEEP


@dataclass
class Saved:
    path: Path              # where the tagged file now is
    in_place: bool          # True: a file this app made was updated; False: a new copy in Tagged\
    fields: dict
    cover_count: int
    format: str
    replaced: safety.Replaced | None = None     # "Save to original": the file itself was changed (old version where)
    own: bool = False       # with ``replaced``: that file was one the app made (a copy in Tagged, say), not an original


def _check_cover(after: tags.TagInfo, want_cover, before_count: int, had_front: bool, clear_all: bool, label: str):
    if want_cover is None or (clear_all and want_cover is KEEP):
        expected = 0
    elif want_cover is KEEP:
        expected = before_count
    elif isinstance(want_cover, tags.FrontCover) and not clear_all:
        expected = before_count + (not had_front)
    else:
        expected = 1
    if after.cover_count != expected:
        raise TagError(texts.TAGSAVE_COVER.format(name=label, found=after.cover_count, expected=expected))


def edit_copy(temp: Path, changes: dict, guard: OutputGuard, name: str, *, cover=KEEP, clear_all: bool = False, cancel=None,
              check=lambda before: None) -> tags.TagInfo:
    """Write ``changes`` into ``temp``, a copy in one of the guard's work folders, and look at the result: the tags as asked,
    every other tag and the cover still there, the sound untouched (TagError else). ``name``: the song's, for messages."""
    before = tags.read_tags(temp)
    check(before)
    had_front = isinstance(cover, tags.FrontCover) and tags.has_front_cover(temp)
    audio_before = media.audio_fingerprint(temp, cancel)
    after = tags.write_tags(temp, guard, changes, cover=cover, clear_all=clear_all)
    problems = tags.same_fields(tags.expected_fields(before.fields, changes, clear_all, before.can_explicit),
                                after.fields)
    if problems:
        raise TagError(f'{name}: ' + '; '.join(problems))
    _check_cover(after, cover, before.cover_count, had_front, clear_all, name)
    if media.audio_fingerprint(temp, cancel) != audio_before:
        raise TagError(texts.TAGSAVE_AUDIO.format(name=name))
    return after


def save_song(path, changes: dict, guard: OutputGuard, *, cover=KEEP, clear_all: bool = False, cancel=None,
              publish=nullcontext, log=lambda line: None, to_original: bool = False, parts=(),
              check=lambda before: None) -> Saved:
    """Write ``changes`` ({field: value}) and ``cover`` (see ``tags.write_tags``). Files this app created are updated in
    place; anything else (the owner's library) is copied into Tagged\\ first, so the original is never opened for
    writing. A file the app made but that changed since (another program edited it) counts as "anything else".
    ``parts``: folders inside Tagged\\ a new copy goes into.
    ``check(before)``: called with the tags of the copy that is about to be edited; it raises to refuse the song.
    ``to_original`` ("Save to original"): the edited copy replaces the file itself, after every check below, through
    ``OutputGuard.replace_original`` (the old version goes to the Recycle Bin), also when the file is one the app
    made (it is then listed again as the app's, with its new contents)."""
    source = Path(path).resolve()
    if not source.is_file():
        raise TagError(texts.TAGSAVE_GONE.format(name=source.name))
    made_by_app = guard.is_own(source)

    def not_ours():
        log(f'{source.name} was changed by another program after the app made it, so it is not replaced: '
            f'a new copy is saved in {safety.TAGGED} instead.')

    own = made_by_app and not to_original
    if own and not guard.unchanged_since_recorded(source, cancel):
        own = False
        not_ours()
    with guard.workspace(safety.TAGGED) as workspace:
        if to_original or own:              # both replace the file itself, so exactly this version of it
            temp, stamp = guard.copy_original_in(source, workspace, cancel)
        else:
            temp = guard.copy_in(source, workspace, cancel)
        after = edit_copy(temp, changes, guard, source.name, cover=cover, clear_all=clear_all, cancel=cancel, check=check)
        if cancel is not None and cancel.cancelled:
            raise Cancelled()
        replaced = target = None
        if own:
            try:
                target = guard.replace_own(temp, source, loaded=stamp.sha256, source=source, kind='tag')
            except ChangedMeanwhile:        # looked at again right before: the checks above take a while
                own = False
                not_ours()
        if to_original:
            replaced = guard.replace_original(temp, stamp, kind='tag', cancel=cancel)
            target = replaced.path
            if made_by_app:
                guard.record(target, source=source, kind='tag')     # still the app's file, with its new contents
        elif target is None:
            with publish():
                target = guard.finalize(temp, guard.folder(safety.TAGGED, *parts), source.name, source=source,
                                        kind='tag', cancel=cancel)
    return Saved(target, own or to_original, dict(after.fields), after.cover_count, after.format, replaced,
                 to_original and made_by_app)
