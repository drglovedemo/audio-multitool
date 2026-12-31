"""What a tool declares (tools/<name>/tool.py) and what it receives from the app."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class Line:
    """A line in Explorer's right-click menu (``app/rightclick.py``)."""
    id: str                                     # the page's, or a word of its own: 'queue', 'play'
    name: str                                   # in the menu "Audio Multitool"
    alone: str                                  # on its own, so it says which app
    extensions: Callable[[], Any]               # the kinds of files the page can use; asked only when the menu is written
    folders: bool = True                        # also on folders: the page takes all that is inside


@dataclass(frozen=True)
class Under:
    """A smaller page under a tool's own in the sidebar (``app/underpages.py``); the tool's page shows it (``show_under(key)``)."""
    key: str
    title: str
    icon: str
    description: str = ''


@dataclass(frozen=True)
class ToolSpec:
    id: str             # short name used for "Send to", e.g. 'library'
    title: str          # tab title
    order: int          # tab position (lower = further left)
    widget: str         # 'package.module:ClassName' of the tab widget, imported lazily
    description: str = ''
    tour: str = ''      # its guided steps, 'package.module' (core/tour.py), imported when a tour is started
    tour_name: str = '' # it has a tour of its own, offered under this name
    explorer: tuple[Line, ...] = ()     # its lines in Explorer's right-click menu
    under: tuple[Under, ...] = ()       # smaller pages of its own


@dataclass
class Context:
    """Handed to every tool widget. Tools reach the rest of the app only through this."""
    settings: Any                    # core.settings.Settings
    jobs: Any                        # core.jobs.JobManager
    bus: Any                         # core.bus.Bus
    log: Callable[[str], None]       # write a line to the shared technical log
    guard: Callable[[], Any]         # returns the current core.safety.OutputGuard
    # Get a program's newest version as Settings → Advanced → Update does: (program, ended(message, failed)) → False when
    # the app leaves that copy alone. ``message`` is '' after Cancel. None: no window (tests).
    update_program: Callable[[str, Callable[[str, bool], None]], bool] | None = None
    # The guided tours (``app/tour``): ``tours.names()``, ``tours.start(key)``. None: there are none, so no button offers one.
    tours: Any = None
