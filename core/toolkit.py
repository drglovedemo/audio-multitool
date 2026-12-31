"""What a tool declares (tools/<name>/tool.py) and what it receives from the app."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class ToolSpec:
    id: str             # short name used for "Send to", e.g. 'library'
    title: str          # tab title
    order: int          # tab position (lower = further left)
    widget: str         # 'package.module:ClassName' of the tab widget, imported lazily
    description: str = ''
    tour: str = ''      # its guided steps, 'package.module' (core/tour.py), imported when a tour is started
    tour_name: str = '' # it has a tour of its own, offered under this name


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
