"""The app's language (v.8.4.0): English or Spanish (Mexico). No Qt and nothing slow: imported at start-up.

How texts work (docs/translation.md):

- Owner-facing texts live in ``texts.py`` modules as English constants (``WINDOW_TITLE = 'Set up programs'``). English
  is the source and the fallback. Each such module ends with ``language.register(__name__)``.
- The Spanish texts are in the sibling module ``texts_es_mx.py``, with the same names and the same ``{fields}``. While
  Spanish is in use, ``register`` and ``use`` copy them over the English constants, so the code keeps reading
  ``texts.WINDOW_TITLE`` and gets the text in the language in use. That module is only imported when Spanish is used.
- A text missing in Spanish keeps its English constant; that is noted once on stderr (for debugging), never an error.
- A text with a singular and a plural form is a ``Plural``; ``.format(count=…)`` picks the form.

The language is chosen before any widget is built (``app.main``) and changing it needs a restart: widgets keep the
texts they were built with. ``use`` may be called again (the setup window's language step, the tests).
"""
from __future__ import annotations

import importlib
import sys

ENGLISH = 'en'
SPANISH = 'es-MX'
# Each written in its own language, so the owner finds theirs whatever the app is showing.
LANGUAGES = {ENGLISH: 'English', SPANISH: 'Español (México)'}
SETTING = 'language'            # settings.json: one of LANGUAGES, or None until the owner chose one

_current = ENGLISH
_english: dict[str, dict] = {}  # a registered module's name → its English constants
missing: set[str] = set()       # 'module.NAME' texts that had no translation (noted once each)


class Plural:
    """A text with a singular and a plural form, chosen by the ``count`` field. English and Spanish both use the
    singular for exactly 1 and the plural for everything else (0 too)."""

    def __init__(self, one: str, other: str):
        self.one, self.other = one, other

    def format(self, count: int, **fields) -> str:
        return (self.one if count == 1 else self.other).format(count=count, **fields)

    def forms(self) -> tuple[str, str]:
        return self.one, self.other

    def __repr__(self):
        return f'Plural({self.one!r}, {self.other!r})'


def current() -> str:
    return _current


def saved(settings) -> str | None:
    """The language the owner chose (Settings, setup), or None if none was chosen yet (or it is not one we know)."""
    value = settings.get(SETTING)
    return value if value in LANGUAGES else None


def from_system(tags) -> str:
    """The language for the computer's own language list (most wanted first, e.g. ``['es-MX', 'en-US']``): the first
    one we have; any Spanish counts as Spanish (Mexico). English when none matches."""
    for tag in tags or ():
        code = str(tag).replace('_', '-').lower()
        if code == 'es' or code.startswith('es-'):
            return SPANISH
        if code == 'en' or code.startswith('en-'):
            return ENGLISH
    return ENGLISH


def suffix(code: str) -> str:
    """The end of a translation module's name: 'es-MX' → '_es_mx' (``texts.py`` → ``texts_es_mx.py``)."""
    return '_' + code.lower().replace('-', '_')


def use(code: str):
    """Use this language for every registered texts module now (and for those registered later)."""
    global _current
    _current = code if code in LANGUAGES else ENGLISH
    for name in list(_english):
        _apply(name)


def register(name: str):
    """Called at the end of a texts module (``language.register(__name__)``): remember its English constants and put
    in the language in use."""
    module = sys.modules[name]
    if name not in _english:
        _english[name] = {key: value for key, value in vars(module).items() if is_text_name(key)}
    _apply(name)


def is_text_name(key: str) -> bool:
    return key.isupper() and not key.startswith('_')


def english(name: str) -> dict:
    """A registered module's English constants (for the tests)."""
    return dict(_english[name])


def registered() -> list[str]:
    """The names of all texts modules that were loaded (for the tests)."""
    return sorted(_english)


def translation(name: str, code: str = SPANISH):
    """The translation module of a texts module, or None if it has none."""
    try:
        return importlib.import_module(name + suffix(code))
    except ImportError as error:
        if error.name != name + suffix(code):
            raise                           # the translation exists but is broken: a bug the tests must see
        return None


def _apply(name: str):
    module, english_texts = sys.modules[name], _english[name]
    for key, value in english_texts.items():         # English first: the fallback, and the way back from Spanish
        setattr(module, key, value)
    if _current == ENGLISH:
        return
    translated = translation(name, _current)
    if translated is None:
        _note_missing(f'{name} (no {name}{suffix(_current)} module)')
        return
    for key, value in english_texts.items():
        if not hasattr(translated, key):
            _note_missing(f'{name}.{key}')
            continue
        theirs = getattr(translated, key)
        if isinstance(value, dict) and isinstance(theirs, dict):     # a table of texts: each entry falls back alone
            for entry in value.keys() - theirs.keys():
                _note_missing(f'{name}.{key}[{entry!r}]')
            theirs = {**value, **theirs}
        setattr(module, key, theirs)


def _note_missing(what: str):
    if what in missing:
        return
    missing.add(what)
    if sys.stderr is not None:              # pythonw has no stderr
        try:
            print(f'Language {_current}: no translation for {what}; English is used.', file=sys.stderr)
        except (OSError, ValueError):
            pass
