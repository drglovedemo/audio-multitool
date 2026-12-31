"""Explorer's right-click menu (v.8.7.0; a line per page, v.8.42.0): "Add to queue" and "Play" on audio files and folders, and a line for each other
page on the files it can use and on folders. Each is switched on by itself; switching off deletes this app's own keys and nothing else. In the user's
part of the registry only. Windows only. No Qt here; the registry is passed in (tests use a fake one, ``default_registry`` is replaced in conftest.py).
Taken over from Video Multitool and fitted to this app.

A tool says in its ``ToolSpec.explorer`` which lines it has, on which files, and how they read (``core.toolkit.Line``): no list is kept here.

What is written, below ``SystemFileAssociations\\.mp3\\shell`` and so on, and below ``Directory\\shell`` (Microsoft: "Creating Shortcut Menu
Handlers", "How to: Employ the Verb Selection Model"):

    AudioMultitool.Queue, AudioMultitool.To.02.play ...         a line of its own: its words, Icon, MultiSelectModel, command
    AudioMultitool.Menu                                         one line "Audio Multitool" with all of them in it (``grouped``)
        shell\\01.queue, 02.play ...

Explorer shows them in the order of these names, so the figures are their place (``entries``: as in the sidebar). What is written now stands in
``Entries``, a value of the app's own, in each menu and (for lines of their own) in ``RECORD``.

The menu's value ``ExtendedSubCommandsKey`` names the menu's own key, as Windows' own menus of this kind do. The subkey of that name in
Microsoft's example, tried on Windows 11 without the value, gave a line that opened to nothing.

Explorer starts the app once for every chosen item, 100 at most (``MultiSelectModel`` Player), and ``app.single`` gathers them: ``--queue "file"``,
``--to=library "file"``; "Play" on a file is the same as opening it, so it starts as fast as a double-click. Windows 11 shows all of this under "Show
more options": its first menu is for apps with a package identity only."""
from __future__ import annotations

import sys
import threading
from dataclasses import dataclass

from core import applog, settings, system
from core.toolkit import Line

from . import fileassoc, launch, registry as pages
from .fileassoc import CLASSES, Value
from .handover import QUEUE as FLAG
from .handover import TO

APP_ID = 'AudioMultitool'
VERB = f'{APP_ID}.Queue'
MENU = f'{APP_ID}.Menu'
INSIDE = 'shell'
HOLDS = 'Entries'               # a value of this app's own: the names, "01.queue 03.library", in a menu or in RECORD
GOING = 'Going'                 # in RECORD, while lines are taken away: whose. A switch-off that is cut short is finished, not undone
RECORD = rf'{CLASSES}{APP_ID}.RightClick'       # which pages have a line of their own; not there when none has
QUEUE_ID = 'queue'
GROUP = 'right_click_group'     # settings.json: True: all in one menu, also a single one; False: each on its own; nobody chose: more than ALONE
ALONE = 2
FOLDERS = rf'{CLASSES}Directory\shell'
_writing = threading.RLock()    # Settings, setup and the look after the start each have their own thread


@dataclass(frozen=True)
class Entry:
    line: Line
    extensions: tuple[str, ...]

    @property
    def id(self) -> str:
        return self.line.id

    def places(self) -> list[str]:
        return _places(self.extensions, self.line.folders)


def _places(extensions=None, folders: bool = True) -> list[str]:
    """The keys lines stand under; without ``extensions`` every one this app may ever have written to."""
    from core import media
    every = sorted(media.MEDIA_EXTENSIONS if extensions is None else extensions)
    return [rf'{CLASSES}SystemFileAssociations\{extension}\shell' for extension in every] + ([FOLDERS] if folders else [])


def default_registry():
    return fileassoc.default_registry()


def entries() -> list[Entry]:
    """Everything that can be switched on, in the order of the sidebar."""
    return [Entry(line, tuple(sorted(line.extensions()))) for loaded in pages.discover() if loaded.spec is not None for line in loaded.spec.explorer]


def _names(offered) -> dict[str, str]:
    """An entry's id -> its name in the registry: its place first."""
    return {entry.id: f'{number:02}.{entry.id}' for number, entry in enumerate(offered, 1)}


def _id(name: str) -> str:
    return name.partition('.')[2]


def _alone(name: str) -> str:
    """The key of a line of its own. The queue's is the one of earlier versions, and comes before all others by its name."""
    return VERB if _id(name) == QUEUE_ID else f'{APP_ID}.To.{name}'


def _recorded(registry) -> list[str]:
    return (registry.get(RECORD, HOLDS) or '').split()


def this_command(entry: str = QUEUE_ID, place: str = '') -> str:
    asked = (FLAG,) if entry == QUEUE_ID else () if entry == 'play' and place != FOLDERS else (f'{TO}{entry}',)
    return launch.command_line(*launch.program(), *asked, '"%1"')


def grouped(count: int) -> bool:
    """Do so many lines stand together in one menu? As it was chosen, else only when there would be many."""
    chosen = settings.current().get(GROUP)
    return chosen if isinstance(chosen, bool) else count > ALONE


def _going(registry) -> set[str]:
    return set((registry.get(RECORD, GOING) or '').split())


def _found(registry, offered) -> dict[str, bool]:
    """What is switched on: an entry's id -> is every line of it for this copy of the app?"""
    going = _going(registry)
    return {entry: right for entry, right in _written(registry, offered).items() if entry not in going}


def _lines(registry, offered):
    """(entry's id, place, key, listed) of every line that may be there. ``listed``: a menu says it holds it, so it should be there."""
    queue = _names(offered).get(QUEUE_ID)
    for name in dict.fromkeys([*([queue] if queue else []), *_recorded(registry)]):
        for place in _places():
            yield _id(name), place, rf'{place}\{_alone(name)}', False
    for place in _places():
        for name in (registry.get(rf'{place}\{MENU}', HOLDS) or '').split():
            yield _id(name), place, rf'{place}\{MENU}\{INSIDE}\{name}', True


def _written(registry, offered) -> dict[str, bool]:
    """The same, with those that are just being switched off."""
    found: dict[str, bool] = {}
    for entry, place, key, listed in _lines(registry, offered):
        command = registry.get(rf'{key}\command', '')
        if command is not None or listed:
            found[entry] = found.get(entry, True) and command == this_command(entry, place)
    return found


def states(registry=None) -> dict[str, str]:
    """Of each entry: 'off', 'on', or 'moved' (set up for the app where it was before; ``write_again`` puts that right)."""
    offered = entries()
    found = _found(registry or default_registry(), offered)
    return {entry.id: 'off' if entry.id not in found else 'on' if found[entry.id] else 'moved' for entry in offered}


def state(registry=None) -> str:
    """The same for all of them together: 'moved' as soon as one of those that are on is."""
    found = states(registry)
    return next((one for one in ('moved', 'on') if one in found.values()), 'off')


def _values(chosen, names, icon) -> list[Value]:
    """All that stands in the registry while these entries are on."""
    values, icon = [], f'{icon},0'

    def line(key, words, command):
        values.extend((Value(key, '', words.replace('&', '&&')),            # one alone marks a letter in a menu
                       Value(key, 'Icon', icon), Value(key, 'MultiSelectModel', 'Player'), Value(rf'{key}\command', '', command)))
    if not grouped(len(chosen)):
        for entry in chosen:
            for place in entry.places():
                line(rf'{place}\{_alone(names[entry.id])}', entry.line.alone, this_command(entry.id, place))
        own = [names[entry.id] for entry in chosen if entry.id != QUEUE_ID]
        return values + ([Value(RECORD, HOLDS, ' '.join(own))] if own else [])
    inside: dict[str, list[Entry]] = {}
    for entry in chosen:
        for place in entry.places():
            inside.setdefault(place, []).append(entry)
    for place, there in inside.items():
        menu = rf'{place}\{MENU}'
        for entry in there:
            line(rf'{menu}\{INSIDE}\{names[entry.id]}', entry.line.name, this_command(entry.id, place))
        values += [Value(menu, 'MUIVerb', fileassoc.APP_NAME), Value(menu, 'ExtendedSubCommandsKey', menu.removeprefix(CLASSES)),
                   Value(menu, 'Icon', icon), Value(menu, 'MultiSelectModel', 'Player'), Value(menu, HOLDS, ' '.join(names[entry.id] for entry in there))]
    return values


def _stale(registry, offered, values) -> list[str]:
    """This app's keys that are no part of ``values``: lines that go, menus, and lines inside a menu that stays."""
    wanted = {(value.key, value.name): value.data for value in values}
    names = dict.fromkeys([*_names(offered).values(), *_recorded(registry)])
    lines = [rf'{place}\{_alone(name)}' for name in names for place in _places()]
    menus = [rf'{place}\{MENU}' for place in _places()]
    if not values:
        return [*lines, *menus, RECORD]                 # whatever is left of them
    gone = [key for key in lines if (key, '') not in wanted and (registry.get(rf'{key}\command', '') is not None or registry.get(key, '') is not None)]
    for menu in menus:
        held = registry.get(menu, HOLDS)
        if held is None:
            continue
        holds = wanted.get((menu, HOLDS), '').split()
        gone += [rf'{menu}\{INSIDE}\{name}' for name in held.split() if name not in holds] if holds else [menu]
    return gone + ([RECORD] if (RECORD, HOLDS) not in wanted and _recorded(registry) else [])


def _write(registry, on, icon=None) -> bool:
    """Exactly these entries are on afterwards, all of them for this copy of the app. Returns whether anything had to change. It can be cut short at any
    moment (the app is closed, the power goes): first the names of the old and the new lines are noted together, then the new ones are written, then
    the old ones go, and only then the names of the new ones stand alone. So nothing is left behind that nobody knows, and ``keep_up`` finishes it at
    the next start with everything that was on."""
    offered = entries()
    chosen = [entry for entry in offered if entry.id in on]
    wanted = _values(chosen, _names(offered), icon or fileassoc.windows_paths()[2]) if chosen else []
    stale, values = _stale(registry, offered, wanted), [value for value in wanted if registry.get(value.key, value.name) != value.data]
    going = set(_written(registry, offered)) - set(on)
    if going and going != _going(registry):
        registry.set(Value(RECORD, GOING, ' '.join(sorted(going))))
    elif not going and _going(registry):        # switched on again after all
        registry.delete_value(RECORD, GOING)
    if RECORD in stale:                         # last of all: it says what is going
        stale = [*(key for key in stale if key != RECORD), RECORD]
    names = [value for value in values if value.name == HOLDS]
    for value in names:
        before = (registry.get(value.key, HOLDS) or '').split()
        both = list(dict.fromkeys([*before, *value.data.split()]))
        if both != before:
            registry.set(Value(value.key, HOLDS, ' '.join(both)))
    for value in values:
        if value.name != HOLDS:
            registry.set(value)
    for key in stale:
        registry.delete_tree(key)
    for value in names:
        registry.set(value)
    if _going(registry):
        registry.delete_value(RECORD, GOING) if _recorded(registry) else registry.delete_tree(RECORD)
    for place in _places() if stale else ():            # what is left of a type nobody else has an entry for
        registry.delete_if_empty(place)
        registry.delete_if_empty(place.rpartition('\\')[0])
    if (stale or values) and isinstance(registry, fileassoc.WindowsRegistry):
        fileassoc.notify_shell()
    return bool(stale or values)


def turn_on(registry=None, icon=None, entry: str = QUEUE_ID) -> None:
    """Switch ``entry`` on. Those that are on already are written again with it: for this copy of the app, in its language, together or on their own."""
    registry = registry or default_registry()
    with _writing:
        _write(registry, {*_found(registry, entries()), entry}, icon)


def turn_all_on(registry=None) -> None:
    registry = registry or default_registry()
    with _writing:
        _write(registry, {entry.id for entry in entries()})


def turn_off(registry=None, entry: str | None = None) -> None:
    """Switch ``entry`` off, or all of them."""
    registry = registry or default_registry()
    with _writing:
        _write(registry, set(_found(registry, entries())) - {entry} if entry else set())


def commands(registry=None) -> set[str]:
    """What the lines that are there start."""
    registry = registry or default_registry()
    return {command for _entry, _place, key, _listed in _lines(registry, entries()) if (command := registry.get(rf'{key}\command', ''))}


def write_again(registry=None) -> None:
    """After a move, or when they are to stand together or no longer: what is on stays on."""
    registry = registry or default_registry()
    with _writing:
        _write(registry, set(_found(registry, entries())))


def keep_up(registry=None) -> bool:
    """The app speaks another language since, or a page takes other files: the menu follows. Nothing is switched on, and nothing touched that belongs to
    a copy of the app in another folder. Returns whether it was written again."""
    registry = registry or default_registry()
    with _writing:
        offered = entries()
        found = _found(registry, offered)
        if not found and not _going(registry):
            return False
        for entry, place, key, _listed in _lines(registry, offered):       # (one that is missing: a change that was cut short, finished here)
            if (command := registry.get(rf'{key}\command', '')) and command != this_command(entry, place):
                return False
        return _write(registry, set(found))


def keep_up_in_background():
    """A moment after the start (``app.main``): the window does not wait for it."""
    if not system.IS_WINDOWS:
        return

    def work():
        try:
            keep_up()
        except OSError as error:
            applog.write(f'The lines in Explorer could not follow: {error}')
    threading.Thread(target=work, name='right-click-words').start()         # no daemon: the app ends when it is done, well under a second


def under_more_options() -> bool:
    """Windows 11: the first menu has none of these lines."""
    asked = getattr(sys, 'getwindowsversion', None)
    return system.IS_WINDOWS and asked is not None and asked().build >= 22000
