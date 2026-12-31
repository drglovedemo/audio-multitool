"""The tour of the whole app: the steps about the window itself, with each tool's own (``tools/<name>/tour.py``) between them."""
from __future__ import annotations

import importlib
import traceback
from dataclasses import replace

from core.tour import Step, Tour, spots
from core.widgets import shortcut_text

from ..activity import ACTIVITY_KEYS
from . import texts


def app_tour(window, open_activity) -> Tour:
    """``open_activity(open)`` opens Activity, or puts it back as it was when the tour began."""
    settings = window.tabs.count() - 1
    steps = [Step(texts.TOOLS_TITLE, texts.TOOLS_TEXT, lambda: spots(*window.tabs.buttons[:settings]))]
    last = []
    for spec in window.tool_specs():
        its_steps, its_last = _tool_steps(window, spec)
        steps += its_steps
        last = last or its_last
    activity = Step(texts.ACTIVITY_TITLE, texts.ACTIVITY_TEXT.format(keys=shortcut_text(ACTIVITY_KEYS)), lambda: spots(window.drawer))
    steps += [activity, Step(texts.SETTINGS_TITLE, texts.SETTINGS_TEXT, lambda: spots(window.tabs.buttons[settings]), page='settings'), *last]
    return Tour([_with_activity(step, step is activity, open_activity) for step in steps])


def tool_module(spec):
    """A tool's ``tour.py``, imported now; None for a tool without one."""
    return importlib.import_module(spec.tour) if spec.tour else None


def _tool_steps(window, spec) -> tuple[list[Step], list[Step]]:
    """A tool's steps, and the one a tour ends on if it has that. A tool that did not load, or whose steps fail, has none."""
    page = window.tool_page(spec.id)
    try:
        module = tool_module(spec) if page is not None else None
        if module is None:
            return [], []
        first = getattr(module, 'first_action', None)
        return ([replace(step, page=spec.id) for step in module.steps(page)],
                [replace(first(page), page=spec.id)] if first is not None else [])
    except Exception:
        window.sink.write(f'The tour leaves {spec.title} out:\n{traceback.format_exc()}')
        return [], []


def _with_activity(step: Step, wanted: bool, open_activity) -> Step:
    """Every step says how Activity is, so going back works like going on."""
    def show():
        open_activity(wanted)
        if step.show is not None:
            step.show()
    return replace(step, show=show)
