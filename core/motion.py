"""Restrained animation (V5.2): one place for durations, the easing curve, the on/off check and small helpers.

Rules (docs/design.md, "Motion"): only to remove a visible jump (something appearing, disappearing or moving);
120-250 ms; ease-out with no overshoot or bounce; never looping or idle (one exception: the Player's level marks move
while a song plays, ``tools/player/levels.py``); no glow, pulse or shimmer; never what the person is dragging; never at
start-up. An animation that is interrupted (pressing a toggle quickly twice) starts again from where the first one had
got to and always ends in the right final state.

``enabled()`` is False when the owner switched "Use animations" off in Settings, when the computer asks for reduced motion
(Qt's ``QAccessibilityHints.motionPreference``, macOS and Windows), or while tests run (``AUDIO_MULTITOOL_MOTION=off``, set
by the tests' conftest, so layout and timing tests stay exact; animation tests switch it on). When it is False every helper
jumps straight to the end state, so the code that uses them is the same either way.
"""
from __future__ import annotations

import os

from PySide6.QtCore import QEasingCurve, QObject, Qt, QVariantAnimation
from PySide6.QtWidgets import QApplication, QGraphicsOpacityEffect, QWidget

QUICK = 150                     # ms: small things (a control fading in)
NORMAL = 200                    # ms: a panel or a picture
LONG = 250                      # ms: the largest movement (a drawer)
HOVER = 100                     # ms: a button's colours when the mouse comes or goes (redesign step 6)
MENU = 120                      # ms: a menu or drop-down list opening: fades in and moves 4 px
PAGE = 160                      # ms: a page coming in: fades in and rises 6 px
EASING = QEasingCurve.Type.OutCubic     # fast start, gentle stop; never past the end
SETTING = 'animations'          # settings key (default on)
ENV = 'AUDIO_MULTITOOL_MOTION'  # 'off' or 'on': overrides the setting (tests)

_running: dict[tuple[int, str], QVariantAnimation] = {}


def system_reduces_motion() -> bool:
    app = QApplication.instance()
    if app is None:
        return False
    hints = app.styleHints()                     # kept in a name: PySide frees it otherwise
    try:
        return hints.accessibility().motionPreference() == Qt.MotionPreference.ReducedMotion
    except AttributeError:                       # an older Qt without the hint
        return False


def enabled() -> bool:
    """Should things move? (See the module text.)"""
    forced = os.environ.get(ENV, '').lower()
    if forced in ('off', 'on'):
        return forced == 'on'
    from . import settings
    return settings.current().get(SETTING) is not False and not system_reduces_motion()


def tween(owner: QObject, key: str, start: float, end: float, step, *, duration: int = NORMAL, done=None):
    """Move a number from ``start`` to ``end`` over ``duration`` ms (ease-out), calling ``step(value)`` for each frame and
    ``done()`` at the end. One per ``owner`` and ``key``: a new one stops the old one (its ``done`` is not called; the new
    one should start from where the old one got to). Without animation: ``step(end)`` and ``done()`` at once.
    Returns the running animation, or None."""
    stop(owner, key)
    if not enabled() or duration <= 0 or start == end:
        step(end)
        if done:
            done()
        return None
    animation = QVariantAnimation(owner)
    animation.setStartValue(float(start))
    animation.setEndValue(float(end))
    animation.setDuration(duration)
    animation.setEasingCurve(EASING)
    animation.valueChanged.connect(lambda value: step(float(value)))
    slot = (id(owner), key)

    def finished():
        if _running.get(slot) is animation:
            del _running[slot]
            animation.deleteLater()
            step(float(end))
            if done:
                done()
    animation.finished.connect(finished)
    # its owner (a widget) may be deleted while it runs: then it goes, and so must its entry
    animation.destroyed.connect(lambda *_: _running.get(slot) is animation and _running.pop(slot, None))
    _running[slot] = animation
    animation.start()
    return animation


def stop(owner: QObject, key: str) -> bool:
    """Stop the animation of ``owner``/``key`` where it is (its ``done`` is not called). True if one was running."""
    animation = _running.pop((id(owner), key), None)
    if animation is None:
        return False
    animation.stop()
    animation.deleteLater()
    return True


def running(owner: QObject, key: str) -> QVariantAnimation | None:
    return _running.get((id(owner), key))


def fade_in(widget: QWidget, *, duration: int = QUICK, key: str = 'fade'):
    """Show ``widget`` fading from transparent to opaque. The opacity effect is removed at the end (it would otherwise
    keep the widget drawn through an extra picture forever)."""
    widget.setVisible(True)
    if not enabled():
        stop(widget, key)
        widget.setGraphicsEffect(None)
        return None
    effect = widget.graphicsEffect()
    if not isinstance(effect, QGraphicsOpacityEffect):
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(0.0)
        widget.setGraphicsEffect(effect)
    return tween(widget, key, effect.opacity(), 1.0, effect.setOpacity, duration=duration,
                 done=lambda: widget.setGraphicsEffect(None))


_page_ends: dict[int, object] = {}       # id(owner) -> how to finish its page animation at once


def page_in(page: QWidget, *, owner: QObject | None = None, rise: int = 6, duration: int = PAGE, also=()):
    """A page that was just switched to fades in while rising ``rise`` px into place (``also``: more widgets that
    fade with it, the page title). One at a time per ``owner`` (the page stack): switching again first finishes the
    page before at once. The opacity effects are removed at the end: they would slow tables down."""
    owner = owner if owner is not None else page
    finish = _page_ends.pop(id(owner), None)
    stop(owner, 'page')
    if finish is not None:
        finish()
    if not enabled():
        return None
    widgets = [page, *also]
    effects = []
    for widget in widgets:
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(0.0)
        widget.setGraphicsEffect(effect)
        effects.append(effect)
    home = page.pos()

    def step(value):
        try:
            for effect in effects:
                effect.setOpacity(value)
            page.move(home.x(), home.y() + round(rise * (1 - value)))
        except RuntimeError:                    # a page or its effect went away meanwhile
            pass

    def done():
        _page_ends.pop(id(owner), None)
        try:
            for widget, effect in zip(widgets, effects):
                if widget.graphicsEffect() is effect:
                    widget.setGraphicsEffect(None)
            page.move(home)
        except RuntimeError:
            pass
    _page_ends[id(owner)] = done
    return tween(owner, 'page', 0.0, 1.0, step, duration=duration, done=done)


def popup_in(window: QWidget, *, up: bool = False, distance: int = 4, duration: int = MENU):
    """A menu or drop-down list that is opening fades in while moving ``distance`` px towards where it opens (down for
    one that drops down, up for one that opens above its button). Call it when the window is shown."""
    stop(window, 'popup')
    if not enabled():
        return None
    home = window.pos()
    offset = distance if up else -distance

    def step(value):
        window.setWindowOpacity(value)
        window.move(home.x(), home.y() + round(offset * (1 - value)))

    def done():
        window.setWindowOpacity(1.0)
        window.move(home)
    step(0.0)
    return tween(window, 'popup', 0.0, 1.0, step, duration=duration, done=done)
