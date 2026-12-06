"""Finds tools in the tools/ folder. A tool that fails to load never stops the others."""
from __future__ import annotations

import importlib
import pkgutil
import traceback
from dataclasses import dataclass

import tools
from core.toolkit import ToolSpec


@dataclass
class LoadedTool:
    name: str                      # package name, e.g. 'downloader'
    spec: ToolSpec | None
    error: str = ''                # traceback if the tool could not be loaded


def discover() -> list[LoadedTool]:
    found = []
    for module in pkgutil.iter_modules(tools.__path__):
        if not module.ispkg:
            continue
        try:
            spec = importlib.import_module(f'tools.{module.name}.tool').TOOL
            if spec is None:           # a tool that is not finished yet says TOOL = None: not shown
                continue
            if not isinstance(spec, ToolSpec):
                raise TypeError('tool.py must define TOOL = ToolSpec(...)')
            found.append(LoadedTool(module.name, spec))
        except Exception:
            found.append(LoadedTool(module.name, None, traceback.format_exc()))
    return sorted(found, key=lambda t: (t.spec.order if t.spec else 999, t.name))


def widget_class(spec: ToolSpec):
    module_name, _, class_name = spec.widget.partition(':')
    return getattr(importlib.import_module(module_name), class_name)
