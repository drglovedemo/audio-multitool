"""Restrained animation (V5.2): one place for durations, the easing curve, the on/off check and small helpers.

Rules (docs/design.md, "Motion"): only to remove a visible jump (something appearing, disappearing or moving);
120-250 ms (a cover 350); ease-out with no overshoot or bounce; never looping or idle (one exception: the Player's level marks move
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
from contextlib import contextmanager

from PySide6.QtCore import QCoreApplication, QEasingCurve, QEvent, QObject, QPoint, QPointF, QRect, Qt, QVariantAnimation
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QGraphicsOpacityEffect, QWidget

QUICK = 150                     # ms: small things (a control fading in)
NORMAL = 200                    # ms: a panel or a picture
LONG = 250                      # ms: the largest movement (a drawer)
HOVER = 100                     # ms: a button's colours when the mouse comes or goes (redesign step 6)
MENU = 120                      # ms: a menu or drop-down list opening: fades in
COVER = 350                     # ms: the playing song's cover going over into the next one (a large picture; v.8.28.0)
PAGE = 160                      # ms: one page going over into the next (``blend``)
EASING = QEasingCurve.Type.OutCubic     # fast start, gentle stop; never past the end
EVEN = QEasingCurve.Type.InOutSine      # for a picture that only fades: with a fast start it looks like a jump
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


def tween(owner: QObject, key: str, start: float, end: float, step, *, duration: int = NORMAL, done=None, easing=EASING):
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
    animation.setEasingCurve(easing)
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


_INPUT = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick, QEvent.Type.Wheel, QEvent.Type.KeyPress)
_MODIFIERS = (Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt, Qt.Key.Key_Meta)
_blends: dict[int, _Blend] = {}         # id(area) -> the blend running there


def is_use(event: QEvent) -> bool:
    """Is this somebody using a widget: a click, the wheel, a key? (Not Ctrl alone, maybe the beginning of a shortcut, nor a
    key that is only held.)"""
    kind = event.type()
    return kind in _INPUT and (kind != QEvent.Type.KeyPress
                               or event.key() not in _MODIFIERS and not event.isAutoRepeat())


def settle(changed: QWidget | None = None):
    """Everything finds its place now, before a picture is taken of it or it is painted. One place moves the next, one round
    for each: three do for a page as a whole. ``changed``: the part whose size changed; then as many as it lies deep."""
    rounds = 3
    while changed is not None and not changed.isWindow():
        changed, rounds = changed.parentWidget(), rounds + 1
    for _round in range(rounds):
        QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)


class _Pictures(QWidget):
    """Lies over ``area`` while it changes: how it looked, going over into how it looks now. Clicks go through it."""

    def __init__(self, area: QWidget, old: QPixmap, corner: QPointF):
        super().__init__(area)
        self.old, self.new, self.corner, self.part = old, None, corner, 0.0
        self.moving = None
        self.ensurePolished()                   # first: the style sheet would take the last of these off again
        for attribute in (Qt.WidgetAttribute.WA_TransparentForMouseEvents, Qt.WidgetAttribute.WA_NoSystemBackground,
                          Qt.WidgetAttribute.WA_OpaquePaintEvent):      # what lies under it is not drawn for each step
            self.setAttribute(attribute)
        self.setGeometry(area.rect())

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.drawPixmap(self.corner, self.old)
        if self.new is not None:
            painter.setOpacity(self.part)
            painter.drawPixmap(self.corner, self.new)
        if self.moving is not None:
            self.moving.paint(painter)


class _Blend(QObject):
    """One change under way. Using what lies under it (a click, the wheel, a key) ends it at once, and so does another
    size."""

    def __init__(self, area: QWidget, areas: list[QWidget], moving=None):
        super().__init__(area)
        self.area, self.areas, self.moving, slot = area, areas, moving, id(area)
        self.sheets = [_Pictures(each, *old) for each, old in zip(areas, as_seen(areas))]
        before = _blends.get(slot)              # its pictures were still there to be taken: now it can go
        if before is not None:
            before.end()
        _blends[slot] = self
        self.destroyed.connect(lambda *_: _blends.get(slot) is self and _blends.pop(slot, None))
        QApplication.instance().installEventFilter(self)

    def start(self, duration: int):
        """The change is made: take the new look, and go."""
        settle()
        if self.moving is not None and self.sheets:
            self.moving.arrive()
        if not self.sheets:                     # that gave the area another size
            return
        news = as_seen(self.areas)
        if self.moving is not None:
            self.moving.taken()
            self.sheets[0].moving = self.moving
        for sheet, (new, _corner) in zip(self.sheets, news):
            sheet.new = new
            sheet.show()
            sheet.raise_()                      # (a page stack lifts the page it shows)
        tween(self.area, 'page', 0.0, 1.0, self.step, duration=duration, done=self.end)

    def step(self, value: float):
        if self.moving is not None:
            self.moving.part = value
        for sheet in self.sheets:
            sheet.part = value
            sheet.update()

    def end(self):
        sheets, self.sheets = self.sheets, []
        if _blends.get(id(self.area)) is self:
            del _blends[id(self.area)]
            stop(self.area, 'page')
        QApplication.instance().removeEventFilter(self)
        for sheet in sheets:
            sheet.hide()
            sheet.deleteLater()
        moving, self.moving = self.moving, None
        if moving is not None:
            moving.done()
        self.deleteLater()

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.Type.Resize:
            if self.sheets and obj in self.areas:
                self.end()
        elif is_use(event) and isinstance(obj, QWidget) and (obj is self.area or self.area.isAncestorOf(obj)):
            self.end()
        return False


def as_seen(areas: list[QWidget]) -> list[tuple[QPixmap, QPointF]]:
    """These parts of the window as they are on the screen now, with whatever lies under and over them. (Cut out of one
    picture of the whole window, and each with the place of its corner: at 125 % or 150 % scaling a widget can begin between
    two pixels, and the letters would jump by a part of one.)"""
    window = areas[0].window()
    whole, pictures = window.grab(), []
    ratio = whole.devicePixelRatio()
    for area in areas:
        place = area.mapTo(window, QPoint(0, 0))
        left, top = round(place.x() * ratio), round(place.y() * ratio)
        right, bottom = round((place.x() + area.width()) * ratio), round((place.y() + area.height()) * ratio)
        pictures.append((whole.copy(QRect(left, top, right - left, bottom - top)),          # (keeps the scaling)
                         QPointF(left / ratio - place.x(), top / ratio - place.y())))
    return pictures


@contextmanager
def blend(area: QWidget, *, also=(), duration: int = PAGE, moving=None):
    """``with motion.blend(stack): stack.setCurrentIndex(…)``: what ``area`` shows changes as a whole (another page), and the
    old look goes over straight into the new one, with no empty moment between them (in a dark skin that is a black
    flash). The change is made at once; only pictures lie over it for a moment. ``also``: more widgets that change with it
    (the page title). A change during a change goes on from what is seen at that moment. ``moving``: something that
    travels over the pictures meanwhile and is in neither of them (``tools/player/coverflight.py``): ``arrive()`` when the change is
    made, ``taken()`` after the pictures, ``part`` (0..1) and
    ``paint(painter)`` at every step, ``done()``."""
    before = _blends.get(id(area))
    if not enabled() or not area.isVisible():
        if before is not None:
            before.end()
        yield
        return
    now = _Blend(area, [area, *also], moving)
    try:
        yield
    except BaseException:
        now.end()
        raise
    if now.sheets:                              # (not ended meanwhile by a new size or the next change)
        now.start(duration)


def popup_in(window: QWidget, *, up: bool = False, distance: int = 0, duration: int = MENU):
    """A window that is opening fades in: a menu or drop-down list right in its place. (Until v.8.35.1 those moved 4 px meanwhile. A window
    moves by whole pixels only, so that was four small jumps: it looked like jitter.) ``distance``: it moves this many px too, down
    or ``up`` (the mini player). Call it when the window is shown."""
    stop(window, 'popup')
    if not enabled():
        return None
    home = window.pos()
    offset = distance if up else -distance

    def step(value):
        window.setWindowOpacity(value)
        if distance:
            window.move(home.x(), home.y() + round(offset * (1 - value)))

    def done():
        window.setWindowOpacity(1.0)
        if distance:
            window.move(home)
    step(0.0)
    return tween(window, 'popup', 0.0, 1.0, step, duration=duration, done=done)
