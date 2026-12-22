"""The "Send to ▸" submenu of a list's right-click menu (v.8.10.0, PRODUCT-4): the same words and the same behaviour on every
page that has it. A page only says which files it means; what the other tool answers comes back as one sentence.

    menu = QMenu(self)
    ...
    add_send_menu(menu, self.ctx.bus, 'analyzer', self.send_selected)

    def send_selected(self, target):
        self.status.setText(send_files(self.ctx.bus, target, [entry.path for entry in chosen]))
"""
from __future__ import annotations

import os

from PySide6.QtWidgets import QMenu

from . import texts
from .bus import missing_note

TARGETS = ('analyzer', 'converter', 'library')         # tool ids, in the menu's order


def add_send_menu(menu: QMenu, bus, here: str, send, *, enabled: bool = True) -> QMenu | None:
    """Add "Send to ▸" to ``menu``; ``send(target)`` is called with the tool that was chosen. ``here`` is the page's own
    tool, which is left out, as is a tool that did not load. None when there is no other tool to send to."""
    targets = [target for target in TARGETS if target != here and bus.offers(target)]
    if not targets:
        return None
    submenu = menu.addMenu(texts.SEND_TO)
    for target in targets:
        action = submenu.addAction(texts.SEND_TARGETS[target].replace('&', '&&'))       # "&" marks a letter otherwise
        action.triggered.connect(lambda _checked=False, target=target: send(target))
    submenu.setEnabled(enabled)
    return submenu


def send_files(bus, target: str, paths, note: str = '') -> str:
    """Hand the files to ``target`` and switch to it. Returns the sentence for the sending page: what was sent, why the
    tool took nothing (busy), and which files are not there any more (they are left out). ``note``: what the page has to
    add when the files were taken."""
    paths = [str(path) for path in paths]
    missing = [path for path in paths if not os.path.exists(path)]
    there = [path for path in paths if path not in missing]
    lost = missing_note(missing)
    if not there:
        return lost or texts.SEND_NOTHING
    refusal = bus.send(target, there)
    if refusal:
        return refusal
    said = texts.SEND_SENT.format(count=len(there), tool=texts.SEND_TARGETS[target])
    return ' '.join(filter(None, (said, lost, note)))
