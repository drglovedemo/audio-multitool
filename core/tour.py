"""What a guided tour is made of (v.8.41.0). A tool describes its own steps with this in ``tools/<name>/tour.py``; ``app/tour``
shows them. No drawing here, and nothing is loaded before somebody asks for a tour.

``tools/<name>/tour.py`` (named in its ``ToolSpec.tour``) may have:
- ``steps(page) -> list[Step]``: its part of the tour of the whole app;
- ``tour(page) -> Tour``: a tour of its own, offered under ``ToolSpec.tour_name``.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QWidget


@dataclass(frozen=True)
class Spot:
    """A control to point at: a widget, or a part of it (``part``, in the widget's own coordinates)."""
    widget: QWidget
    part: QRect | None = None
    in_menu: str = ''               # the control's words, when ``widget`` is the menu button that has it now


@dataclass(frozen=True)
class Step:
    title: str
    text: str
    spots: Callable[[], list[Spot]] = field(default=lambda: [])     # asked again and again: things move
    show: Callable[[], None] | None = None      # put the page as this step needs it, whichever step was before
    page: str = ''                  # the page it is on: a tool's id, or 'settings' ('': the one the tour belongs to)
    offer: str = ''                 # another tour a button on the card starts (its key)


@dataclass(frozen=True)
class Tour:
    steps: Sequence[Step]
    note: str = ''                  # stands on every card, e.g. that the songs are an example
    begin: Callable[[], None] | None = None
    end: Callable[[], None] | None = None       # always called, however the tour ends


def spots(*widgets: QWidget) -> list[Spot]:
    return [Spot(widget) for widget in widgets]


def cells(view, items, columns) -> list[Spot]:
    """The part of a tree list where these rows and columns are (nothing for what is hidden or scrolled away)."""
    shown = [column for column in columns if not view.isColumnHidden(column)]
    rows = [rect for rect in map(view.visualItemRect, items) if rect.isValid()]
    if not shown or not rows:
        return []
    port = view.viewport()
    left = min(view.columnViewportPosition(column) for column in shown)
    right = max(view.columnViewportPosition(column) + view.columnWidth(column) for column in shown)
    top, bottom = min(rect.top() for rect in rows), max(rect.bottom() for rect in rows)
    part = QRect(QPoint(left, top), QPoint(right - 1, bottom)).intersected(port.rect())
    return [Spot(port, part)] if part.height() > 4 and part.width() > 4 else []
