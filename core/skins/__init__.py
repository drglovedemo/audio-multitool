"""The app's skins: each one is a file in this folder with a ``SKIN`` (``base.Skin``): colours for light and dark, fonts,
corner sizes and a few style-sheet rules of its own. ``core.theme`` puts the chosen one on screen.

Adding a skin: write its file, add its name to ``NAMES`` and its words to ``core/texts.py`` + ``core/texts_es_mx.py``
(``SKIN_NAMES``, ``SKIN_NOTES``). Removing one: delete its file (a skin that cannot be loaded is left out, and "Hi-fi silver" is used).
"""
from __future__ import annotations

import importlib
import logging

from .base import Skin, weight  # noqa: F401  (weight: for theme.py)

DEFAULT = 'silver'      # the look all others are made from, and the one used when a skin cannot be loaded. A new copy of the app begins with
                        # Monochrome: ``core.settings.DEFAULTS``
NAMES = ('mono', 'silver', 'tagger', 'playlist', 'jukebox', 'pocket', 'twoink', 'tracker')     # in the order the pickers show them
_loaded: dict[str, Skin | None] = {}


def get(name: str | None) -> Skin:
    """The skin called ``name``; "Hi-fi silver" when there is no such skin or its file has a fault (logged)."""
    return _load(name) or _load(DEFAULT)


def available() -> list[Skin]:
    """Every skin that loads, in the pickers' order."""
    return [skin for skin in map(_load, NAMES) if skin is not None]


def _load(name: str | None) -> Skin | None:
    if name not in NAMES:
        return None
    if name not in _loaded:
        try:
            _loaded[name] = importlib.import_module(f'{__name__}.{name}').SKIN
        except Exception:       # one faulty skin must not stop the app
            logging.getLogger(__name__).exception('Skin not loaded: %s', name)
            _loaded[name] = None
    return _loaded[name]
