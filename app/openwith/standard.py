"""Which types of audio open with this app now, and that in words. No Qt."""
from __future__ import annotations

from dataclasses import dataclass

from core import media, system

from .. import trial
from . import texts

USUAL = ('.mp3', '.m4a', '.flac', '.wav', '.ogg', '.opus')          # what most people have: first in every list
NAMED = 2                               # so many types a sentence names


def types() -> list[str]:
    """Every type the app opens, the usual ones first."""
    return [*USUAL, *sorted(media.AUDIO_EXTENSIONS - set(USUAL))]


@dataclass(frozen=True)
class Now:
    """How things are: the types that open with this app, and those that open with something else or nothing."""
    ours: tuple[str, ...]
    others: tuple[str, ...]

    @property
    def all(self) -> bool:
        return not self.others


def now() -> Now:
    """Asked anew each time (about 10 ms on Windows; a Mac takes longer: not on the window's thread)."""
    every = types()
    if (said := trial.opened_types()) is not None:
        ours = [extension for extension in every if extension in said]
    elif system.IS_WINDOWS:
        from .. import fileassoc
        from . import windows
        found = windows.opens_with(every)
        ours = [extension for extension in every if found[extension] in fileassoc.ours()]
    elif system.IS_MAC:
        from .. import launch
        from . import mac
        bundle = launch.mac_bundle()
        ours = [extension for extension in every if bundle is not None and mac.same(mac.opens_with(extension), bundle)]
    else:
        ours = []
    return Now(tuple(ours), tuple(extension for extension in every if extension not in ours))


def name(extension: str) -> str:
    """As people write it: MP3, Opus."""
    return {'.opus': 'Opus'}.get(extension, extension[1:].upper())


def sentence(state: Now) -> str:
    """"MP3, M4A and 5 more open with it"."""
    if not state.ours:
        return texts.NONE
    if state.all:
        return texts.ALL
    named = [name(extension) for extension in state.ours[:NAMED]]
    more = len(state.ours) - len(named)
    if more:
        return texts.SOME_AND_MORE.format(names=', '.join(named), count=more)
    return texts.ONE.format(name=named[0]) if len(named) == 1 else texts.TWO.format(first=named[0], second=named[1])
