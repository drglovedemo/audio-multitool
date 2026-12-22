"""The BPM and key in the songs' own tags: what is there already (v.8.10.0). No window code here."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from core import tags

from . import logic


@dataclass(frozen=True)
class InTags:
    """The BPM and key a file's tags hold ('' = none), and the kind of tags (``core.tags.TagInfo.kind``)."""
    bpm: str = ''
    key: str = ''
    kind: str = ''

    def __bool__(self):
        return bool(self.bpm or self.key)

    @property
    def tempo(self) -> float | None:
        return tags.bpm_number(self.bpm)


def read(path) -> InTags | None:
    """What the song's tags say; None for a kind of file the app writes no tags in (.mkv, .dsf…). Raises MultitoolError
    when they cannot be read."""
    if Path(path).suffix.lower() not in tags.SUPPORTED_EXTENSIONS:
        return None
    info = tags.read_tags(path)
    return InTags(info.fields['bpm'], info.fields['key'], info.kind)


_NOTE_KEY = re.compile(r'([A-Ga-g])\s*([#♯b♭]?)\s*(M|m|(?i:maj(?:or)?|min(?:or)?))?')
_CODE_KEY = re.compile(r'0?([1-9]|1[0-2])\s*([ABab]|[dmDM])')
_SEMITONES = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


def parse_key(text: str) -> tuple[str, str]:
    """(key, Camelot code) of a key tag, whichever way a DJ program wrote it: "Am", "F# minor", "Dbm", "8A", "08A", or
    Open Key "1m". ('', '') when it is something else: it is then shown as it stands."""
    text = text.strip()
    if found := _CODE_KEY.fullmatch(text):
        number, letter = int(found[1]), found[2].upper()
        if letter in 'DM':                              # Open Key: 1d = C major = 8B, 1m = A minor = 8A
            number, letter = (number + 6) % 12 + 1, 'B' if letter == 'D' else 'A'
        code = f'{number}{letter}'
        tonic = next(t for t in range(12) if logic.camelot(t, letter == 'A') == code)
        return logic.key_name(tonic, letter == 'A'), code
    if found := _NOTE_KEY.fullmatch(text):
        tonic = (_SEMITONES[found[1].upper()] + {'#': 1, '♯': 1, 'b': -1, '♭': -1}.get(found[2], 0)) % 12
        minor = (found[3] or '') == 'm' or (found[3] or '').lower().startswith('min')
        return logic.key_name(tonic, minor), logic.camelot(tonic, minor)
    return '', ''
