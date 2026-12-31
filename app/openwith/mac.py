"""macOS: making the app the one that opens a kind of audio, with the call Apple documents for it (``NSWorkspace``,
``setDefaultApplicationAtURL:toOpenContentType:completionHandler:``, macOS 12 and later), and asking which app does so now. No Qt. Mac only.

Tried on macOS 26: a type that no app opens yet is given at once; for one that another app opens, macOS shows the person a question of its own, one for
each type. So they come one after the other, the usual types first, and the first "no" ends it."""
from __future__ import annotations

import os
import threading
from pathlib import Path

from core import objc

ANSWER_S = 180                      # so long a question of macOS' may stand there


def _type(extension: str):
    """The Mac's own name for this kind of file; for one it does not know, the name it makes up for it."""
    objc.framework('UniformTypeIdentifiers')
    return objc.send(objc.cls('UTType'), 'typeWithFilenameExtension:', objc.string(extension.lstrip('.')))


def _workspace():
    objc.framework('AppKit')
    return objc.send(objc.cls('NSWorkspace'), 'sharedWorkspace')


def opens_with(extension: str) -> str:
    """The app (its ``.app``) that opens such files now; '' when there is none."""
    with objc.pool():
        return objc.path_of(objc.send(_workspace(), 'URLForApplicationToOpenContentType:', _type(extension)))


def make_standard(extension: str, app: Path | str, seconds: float = ANSWER_S, stop=lambda: False) -> bool:
    """Waits for the answer. False: the person said no, or nothing at all."""
    answered, refused = threading.Event(), []

    def answer(error):
        if error:
            refused.append(True)
        answered.set()
    with objc.pool():
        objc.send(_workspace(), 'setDefaultApplicationAtURL:toOpenContentType:completionHandler:', objc.file_url(app), _type(extension), objc.block(answer))
    for _ in range(round(seconds * 10)):
        if answered.wait(0.1) or stop():
            break
    return answered.is_set() and not refused


def same(one, other) -> bool:
    return bool(one and other) and os.path.realpath(one) == os.path.realpath(other)


def set_all(extensions, app: Path | str, make=make_standard, opens=opens_with, stop=lambda: False) -> list[str]:
    """Make ``app`` the one for every type, in this order, those that no app opens before the others. Returns the types it opens afterwards."""
    left = [extension for extension in extensions if not same(opens(extension), app)]
    for extension in sorted(left, key=lambda extension: bool(opens(extension))):
        if not same(opens(extension), app) and (stop() or not make(extension, app, stop=stop)):        # (two names can be one type: that is settled then)
            break
    return [extension for extension in extensions if same(opens(extension), app)]
