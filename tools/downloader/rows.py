"""Which row of the Download list belongs to what, also after rows were put in between (v.8.10.0)."""
from __future__ import annotations

from collections.abc import MutableMapping

from PySide6.QtCore import Qt

LINK_ROLE = Qt.ItemDataRole.UserRole + 32       # a row's title cell: the number of the link it belongs to
OWN_ROLE = Qt.ItemDataRole.UserRole + 33        # the same cell: True on the link's own row


class RowMap(MutableMapping):
    """key -> the row it has now. It keeps the row's title cell, not a number, so songs can be put under their link
    while others are downloading. ``link_of(key)``: the link a key belongs to; ``own``: these are the links' own rows."""

    def __init__(self, table, link_of, own: bool = False):
        self.table, self.link_of, self.own = table, link_of, own
        self._cells = {}

    def __setitem__(self, key, row: int):
        cell = self.table.item(row, 0)
        cell.setData(LINK_ROLE, self.link_of(key))
        if self.own:
            cell.setData(OWN_ROLE, True)
        self._cells[key] = cell

    def __getitem__(self, key) -> int:
        return self._cells[key].row()

    def __delitem__(self, key):
        del self._cells[key]

    def __contains__(self, key) -> bool:
        return key in self._cells

    def __iter__(self):
        return iter(self._cells)

    def __len__(self) -> int:
        return len(self._cells)

    def clear(self):                    # (the cells may be gone already: nothing is asked of them)
        self._cells.clear()


def link_of(table, row: int) -> int | None:
    """The link a row belongs to: its own (a link's row) or its parent's (a song under a playlist)."""
    cell = table.item(row, 0)
    return cell.data(LINK_ROLE) if cell is not None else None


def own_link(table, row: int) -> int | None:
    """The link whose own row this is, or None for a song under one."""
    cell = table.item(row, 0)
    return cell.data(LINK_ROLE) if cell is not None and cell.data(OWN_ROLE) else None
