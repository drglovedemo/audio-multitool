"""Which folder a song was added through. No Qt, no files are changed.

When someone adds a folder, the tabs show that folder as one row that opens to show its songs.
``group_by_folder`` works out which songs belong to which added folder; songs added one by one
(or dropped as files) belong to no folder.
"""
from __future__ import annotations

import re
from pathlib import Path

from . import texts


def natural_key(path) -> tuple:
    """Sort key: folder, then file name with numbers compared as numbers ("2 song" before "10 song"), case ignored."""
    path = Path(path)
    parts = re.split(r'(\d+)', path.name.casefold())
    return str(path.parent).casefold(), [int(part) if part.isdecimal() else part for part in parts]


def folder_title(folder) -> str:
    """The name shown for a folder: its own name, or the whole path for a drive root."""
    folder = Path(folder)
    return folder.name or str(folder)


def group_by_folder(folder_of: dict[Path, Path], items, path_of=lambda item: item) -> list[tuple[Path | None, list]]:
    """Group loaded items by the folders recorded during collection, in order of first appearance."""
    blocks: list[tuple[Path | None, list]] = []
    by_folder: dict[Path, list] = {}
    for item in items:
        owner = folder_of.get(path_of(item))
        if owner is None:
            if blocks and blocks[-1][0] is None:
                blocks[-1][1].append(item)
            else:
                blocks.append((None, [item]))
        else:
            if owner not in by_folder:
                by_folder[owner] = []
                blocks.append((owner, by_folder[owner]))
            by_folder[owner].append(item)
    return blocks


def songs_text(count: int) -> str:
    """'1 song' / '12 songs', in the language in use."""
    return texts.SONGS.format(count=count)
