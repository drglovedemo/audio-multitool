"""Undo and redo for the unsaved edits of Library & Tags. No window code here.

Every edit is one ``Step``: which songs changed, and for each one only the values that changed (before and after), so
a genre set on 2,000 songs costs little memory. Typing in one box is one step, however many letters it took. The steps
are bounded (``STEPS``, and ``ROOM`` for the pictures), and a song that is saved or taken off the list leaves them
(``forget``): undo is about edits that are not saved yet, it never touches a file.
"""
from __future__ import annotations

from dataclasses import dataclass, field

STEPS = 200                         # the oldest step is dropped after this many
ROOM = 64 * 1024 * 1024             # bytes (roughly) all the steps may hold together: mostly cover pictures
SONG = 250                          # bytes, roughly, that one song's change takes


def _state(track) -> dict:
    return {**track.current, 'cover': track.cover, 'clear_all': track.clear_all}


def _set(track, slot: str, value):
    if slot in ('cover', 'clear_all'):
        setattr(track, slot, value)
    else:
        track.current[slot] = value


def _same(slot: str, a, b) -> bool:
    return a is b or (slot != 'cover' and a == b)       # pictures: only the same one counts (comparing them is slow)


@dataclass
class Step:
    what: str                                           # what was edited, in the owner's words ("Genre")
    changes: dict = field(default_factory=dict)         # id(track) -> (track, {slot: (before, after)})
    group: object = None                                # edits of the same open group are one step (typing in one box)
    order: tuple[list, list] | None = None              # the list's order before and after (Reorder)
    moved: int = 0                                      # Reorder: how many songs were moved
    size: int = 0                                       # bytes, roughly (``measure``)

    @property
    def tracks(self) -> list:
        return [track for track, _slots in self.changes.values()]

    @property
    def count(self) -> int:
        """How many songs the owner edited (a move that also renumbered others counts all of them)."""
        return len(self.changes) or self.moved

    def measure(self):
        pictures = {id(value): len(value) for _track, slots in self.changes.values()
                    for value in slots.get('cover', ()) if isinstance(value, bytes)}
        self.size = len(self.changes) * SONG + sum(pictures.values()) + 16 * len(self.order[0] if self.order else ())


class History:
    def __init__(self, steps: int = STEPS, room: int = ROOM):
        self.limit, self.room = steps, room
        self.done: list[Step] = []
        self.undone: list[Step] = []
        self._open = False                              # may the next edit join the last step?

    @staticmethod
    def capture(tracks) -> list[tuple]:
        """What ``record`` compares with: the songs as they are before the edit."""
        return [(track, _state(track)) for track in tracks]

    def close(self):
        """The next edit starts a step of its own (another song was selected, for example)."""
        self._open = False

    def record(self, what: str, before: list[tuple], *, group=None, order=None, moved: int = 0) -> list:
        """Remember the edit just made. Returns the songs it changed; an edit that changed nothing is not a step."""
        changes = {}
        for track, old in before:
            new = _state(track)
            slots = {slot: (old.get(slot, ''), value) for slot, value in new.items()
                     if not _same(slot, old.get(slot, ''), value)}
            if slots:
                changes[id(track)] = (track, slots)
        changed = [track for track, _slots in changes.values()]
        if not changes and not (order and moved):
            return changed
        self.undone.clear()
        last = self.done[-1] if self.done else None
        if group is not None and self._open and last is not None and last.group == group:
            joined = self._join(last, changes)
        else:
            self.done.append(Step(what, changes, group, order, moved))
            joined = True
        if self.done:
            self.done[-1].measure()
        self._open = group is not None and joined
        self._trim()
        return changed

    def _join(self, step: Step, changes: dict) -> bool:
        """False: everything in the step is back to what it was, so the step is gone (the next edit starts its own)."""
        for key, (track, slots) in changes.items():
            kept = step.changes.setdefault(key, (track, {}))[1]
            for slot, (old, new) in slots.items():
                first = kept.get(slot, (old, new))[0]
                if _same(slot, first, new):
                    kept.pop(slot, None)                # back to what it was
                else:
                    kept[slot] = (first, new)
            if not kept:
                del step.changes[key]
        if not step.changes:
            self.done.remove(step)
            return False
        return True

    def _trim(self):
        del self.done[:-self.limit]
        while len(self.done) > 1 and sum(step.size for step in self.done) > self.room:
            del self.done[0]

    def undo(self) -> Step | None:
        return self._go(self.done, self.undone, 0)

    def redo(self) -> Step | None:
        return self._go(self.undone, self.done, 1)

    def _go(self, source: list, target: list, side: int) -> Step | None:
        self.close()
        if not source:
            return None
        step = source.pop()
        target.append(step)
        for track, slots in step.changes.values():
            for slot, values in slots.items():
                _set(track, slot, values[side])
        return step

    def forget(self, tracks):
        """Leave these songs out of every step (they were saved, or are no longer in the list)."""
        gone = {id(track) for track in tracks}
        self.close()
        for steps in (self.done, self.undone):
            for step in steps:
                for key in gone & step.changes.keys():
                    del step.changes[key]
                if step.order:
                    step.order = tuple([t for t in order if id(t) not in gone] for order in step.order)
            steps[:] = [step for step in steps if step.changes]
