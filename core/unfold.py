"""A part of a page that opens and closes in place (Settings' fold-out rows, Download's More options, the equalizer's bands).

The part is laid out once, at its full height, and then only uncovered from the top: what is in it does not move and is
never squeezed. For every frame the whole page finds its place before any of it is painted (``motion.settle``); before
v.8.25.1 a frame could be painted with the rows around it still half-way, so they jumped back and forth.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, QRect
from PySide6.QtWidgets import QVBoxLayout, QWidget

from . import motion

KEY = 'reveal'
FREE = 16777215                 # QWIDGETSIZE_MAX: no limit


def folded(part: QWidget, gap: int) -> QWidget:
    """A holder for ``part`` that opens and closes together with the space above it (``gap``). Left to the page's layout, that
    space would come and go in one hop."""
    holder = QWidget()
    inside = QVBoxLayout(holder)
    inside.setContentsMargins(0, gap, 0, 0)
    inside.addWidget(part)
    return holder


def hold(area: QWidget, height: int):
    """Lay out what is in ``area`` for this height; it stays so, whatever height the area gets, until ``release``."""
    area.layout().setEnabled(False)
    inside = area.contentsRect()
    area.layout().setGeometry(QRect(inside.x(), inside.y(), inside.width(), height - (area.height() - inside.height())))
    motion.settle(area)                             # (down to the smallest part)


def release(area: QWidget):
    area.layout().setEnabled(True)
    area.layout().invalidate()


def full_height(area: QWidget) -> int:
    """How high it is when open, at the width it has (words may wrap)."""
    wanted = area.heightForWidth(area.width()) if area.hasHeightForWidth() else -1
    return max(wanted if wanted > 0 else area.sizeHint().height(), area.minimumSizeHint().height())


def unfold(owner: QObject, area: QWidget, show: bool, *, ready=None, done=None):
    """Open (``show``) or close ``area`` over ``motion.NORMAL``; ``done()`` at the end. Pressed again half-way, it turns
    round from where it got to. ``ready()``: called once the area is there but not yet measured or seen. ``owner`` holds
    the animation (key 'reveal'). Without animation, or while the owner cannot be seen, it is open or closed at once."""
    def end():
        release(area)
        area.setMinimumHeight(0)
        area.setMaximumHeight(FREE)
        area.setVisible(show)
        if done:
            done()
        if animated:
            motion.settle(area)

    turning = motion.running(owner, KEY) is not None
    start = 0 if show and not turning else area.height()
    if show and not turning:                        # there, but nothing of it seen yet
        area.setFixedHeight(0)
        area.setVisible(True)
    if ready:
        ready()
    animated = motion.enabled() and owner.isVisible()
    if not animated:
        motion.stop(owner, KEY)
        end()
        return
    if not turning:
        motion.settle(area)                         # in its place, with its width
        full = full_height(area) if show else start
        hold(area, full)
        area.setProperty('fullHeight', full)
    target = area.property('fullHeight') if show else 0

    def step(height):
        area.setFixedHeight(round(height))
        motion.settle(area)
    step(start)
    motion.tween(owner, KEY, start, target, step, duration=motion.NORMAL, done=end)
