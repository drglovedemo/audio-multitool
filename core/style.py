"""The app's Qt style (redesign step 1): Fusion, plus the two things a style sheet cannot do.

- **Check boxes with a check mark.** Style sheets can only fill the box. Here every check box is painted: each
  ``QCheckBox`` and the check boxes inside lists (album tracks, export choices). A ``QCheckBox``'s box fills and its mark
  draws in over 100 ms (``core.motion``; no movement with Reduce Motion or the Animations setting off, nor on its
  first appearance).
- **Rounded drop-down lists.** The open list of every ``QComboBox`` gets a frameless, see-through window, so the style
  sheet's rounded corners are really round, and a small check mark in the main colour beside the current item. It drops out
  of its box, never over it, and the mouse wheel does not change a box (v.8.30.0).
- **Rounded menus and small animations (redesign step 6).** Every ``QMenu`` gets the same see-through window. Menus and
  drop-down lists fade in while moving 4 px as they open (120 ms); buttons fade their hover colours in and out
  (100 ms, in three steps that the style sheet defines as ``hin``/``hout`` properties, since a style sheet cannot
  animate); since v.8.2.0 text, drop-down and number boxes fade their outline the same way. All of it is off with Reduce
  Motion or the Animations setting (``core.motion``).
- **Rounded tooltips (v.8.2.0).** Qt's tooltip window gets a see-through background, like the menus.
- **List cells and message boxes (v.8.10.0).** The words of a list's cells stand under their header's words, and message
  boxes show the app's own signs.

Installed once by ``app.main`` (``app.setStyle(AppStyle())``); the style sheet (``core.theme.QSS``) sits on top and
leaves these parts to it because its ``::indicator`` rules only give a size. Without this style (tests that only set the style
sheet) Qt draws its own check boxes: nothing breaks.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QDialog, QLabel, QLineEdit,
                               QMenu, QMessageBox, QPushButton, QProxyStyle, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QTabBar,
                               QTableView, QToolButton, QTreeView, QWidget)

from . import icons, motion, system, theme
from .widgets import BOX_ICON, BOX_SIGNS, CELL_PAD

dress_dialog = None         # set by app/window.py: what every QDialog gets before it first shows
BOX = 16            # px: the check box, as in the style tile (its size is set in the style sheet: a Python pixelMetric
                    # here would be asked thousands of times while the window is built, costing start-up time)
LIST_EDGE = 5       # px: an open list's outline and padding on one side (theme.QSS)
LIST_ROWS = 24      # rows an open list shows before it gets a scroll bar (Qt's own 10; it never gets higher than the screen)
# Windows' own sliding and fading of lists and menus, which Qt copies there: first its picture of the list rolled out, then that vanished and
# the list itself faded in a little lower and wider (``_Opening``). Every list opened twice: a jitter (v.8.35.2). Off in this app only.
SYSTEM_EFFECTS = (Qt.UIEffect.UI_AnimateCombo, Qt.UIEffect.UI_AnimateMenu, Qt.UIEffect.UI_FadeMenu)
DROP_GAP = 2        # px between a drop-down box and its open list
CHECK_MS = 100      # the box fills and the mark draws in
_BOX_SIGNS = {QStyle.StandardPixmap[f'SP_MessageBox{kind.title()}']: sign for kind, sign in BOX_SIGNS.items()}
MARK = ((0.22, 0.52), (0.42, 0.72), (0.79, 0.29))      # the check mark's three points, as parts of the box


def draw_mark(painter: QPainter, box: QRectF, colour: str, amount: float = 1.0, width: float = 2.2):
    """A check mark inside ``box``; ``amount`` (0-1) draws only the first part of the stroke, as if written."""
    if amount <= 0:
        return
    points = [QPointF(box.left() + x * box.width(), box.top() + y * box.height()) for x, y in MARK]
    first = (points[1] - points[0]).manhattanLength()       # near enough for splitting the stroke
    second = (points[2] - points[1]).manhattanLength()
    length = amount * (first + second)
    pen = QPen(QColor(colour), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if length <= first:
        painter.drawLine(points[0], points[0] + (points[1] - points[0]) * (length / first))
        return
    end = points[1] + (points[2] - points[1]) * min(1.0, (length - first) / second)
    painter.drawPolyline([points[0], points[1], end])


def paint_check(painter: QPainter, rect: QRectF, amount: float, *, hover=False, enabled=True, partial=False):
    """The check box itself: an outlined box that fills with the main colour while ``amount`` goes from 0 to 1."""
    p = theme.PALETTE
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    box = QRectF(rect).adjusted(0.75, 0.75, -0.75, -0.75)
    if not enabled:
        fill = theme.mix(p['background'], p['border'], amount)
        border, mark = p['border'], p['faint']
    else:
        fill = theme.mix(p['field'], p['primary'], amount)
        border = theme.mix(p['text'] if hover else p['control_border'], p['primary'], amount)
        mark = p['on_primary']
    painter.setPen(QPen(QColor(border), 1.25))
    painter.setBrush(QColor(fill))
    painter.drawRoundedRect(box, theme.RADIUS_SMALL, theme.RADIUS_SMALL)
    inner = box.adjusted(box.width() * 0.08, box.height() * 0.08, -box.width() * 0.08, -box.height() * 0.08)
    if partial:            # "some of them": a short line
        painter.setPen(QPen(QColor(mark), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        y = inner.center().y()
        painter.drawLine(QPointF(inner.left() + inner.width() * 0.22, y), QPointF(inner.right() - inner.width() * 0.22, y))
    else:
        draw_mark(painter, inner, mark, amount)
    painter.restore()


class ComboItems(QStyledItemDelegate):
    """Items of an open drop-down list: drawn by the style sheet (hover shade, padding), plus a check mark in the main
    colour beside the item that is chosen now."""

    def __init__(self, combo: QComboBox):
        super().__init__(combo)
        self.combo = combo

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        if index.row() == self.combo.currentIndex() and index.parent() == self.combo.rootModelIndex():
            rect = option.rect
            box = QRectF(rect.left() + 10, rect.center().y() - 5.5, 12, 12)
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            draw_mark(painter, box, theme.PALETTE['primary'], 1.0, 2.0)
            painter.restore()


def hush(box: QMessageBox):
    """A message box about to show makes no Windows error sound. Qt picks the sound by the box's kind (information, warning,
    error) as it shows; with the same sign set as a plain picture it has no kind, so no sound."""
    if box.icon() != QMessageBox.Icon.NoIcon:
        box.setIconPixmap(box.iconPixmap())


class AppStyle(QProxyStyle):
    """Fusion with painted check boxes and rounded drop-down lists (see the module text)."""

    def __init__(self):
        super().__init__('Fusion')

    # ---- lists: words 8 px in from both sides of their cell, under the header's (v.8.10.0) ----

    def drawControl(self, element, option, painter, widget=None):
        if (element == QStyle.ControlElement.CE_ItemViewItem and isinstance(widget, (QTableView, QTreeView))
                and not option.features & QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator):
            # (a cell with a check box stays as it is: Qt works out by itself where a click on the box counts)
            super().drawPrimitive(QStyle.PrimitiveElement.PE_PanelItemViewItem, option, painter, widget)
            inside = QStyleOptionViewItem(option)
            inside.rect = option.rect.adjusted(CELL_PAD, 0, -CELL_PAD, 0)
            super().drawControl(element, inside, painter, widget)
            return
        super().drawControl(element, option, painter, widget)

    # ---- message boxes: the app's own signs instead of Qt's glossy ones (v.8.10.0) ----

    def standardIcon(self, kind, option=None, widget=None):
        sign = _BOX_SIGNS.get(kind)
        if sign is None:
            return super().standardIcon(kind, option, widget)
        key, colour = sign
        sharp = widget.devicePixelRatioF() if widget is not None else 1.0
        size = round(BOX_ICON * sharp)              # exactly BOX_ICON px: Qt would stretch a larger picture to its own 48
        pixmap = icons.line_icon(key, theme.PALETTE[colour], BOX_ICON).scaled(
            size, size, mode=Qt.TransformationMode.SmoothTransformation)
        pixmap.setDevicePixelRatio(sharp)
        return QIcon(pixmap)

    # ---- check boxes ----

    def drawPrimitive(self, element, option, painter, widget=None):
        if element in (QStyle.PrimitiveElement.PE_IndicatorCheckBox,
                       QStyle.PrimitiveElement.PE_IndicatorItemViewItemCheck):
            state = option.state
            on = bool(state & QStyle.StateFlag.State_On)
            partial = bool(state & QStyle.StateFlag.State_NoChange)
            amount = 1.0 if partial else self._amount(widget, on) if isinstance(widget, QCheckBox) else float(on)
            size = min(option.rect.width(), option.rect.height(), BOX)
            rect = QRectF(option.rect.x() + (option.rect.width() - size) / 2,
                          option.rect.y() + (option.rect.height() - size) / 2, size, size)
            paint_check(painter, rect, amount, hover=bool(state & QStyle.StateFlag.State_MouseOver),
                        enabled=bool(state & QStyle.StateFlag.State_Enabled), partial=partial)
            return
        if element == QStyle.PrimitiveElement.PE_IndicatorToolBarSeparator:     # between the groups of a drop-down box
            middle = option.rect.center().y()
            painter.fillRect(option.rect.left() + 8, middle, option.rect.width() - 16, 1, QColor(theme.PALETTE['border']))
            return
        if element == QStyle.PrimitiveElement.PE_IndicatorBranch and getattr(widget, 'draws_arrows', False):
            return                                  # the lists draw their own (core/rowfold.py)
        super().drawPrimitive(element, option, painter, widget)

    @staticmethod
    def _amount(box: QCheckBox, on: bool) -> float:
        """How far this box is filled now. A change of its state starts a short fill (or empty) animation; the first
        time it is drawn, while it is hidden, or with motion off, it jumps to the end."""
        target = 1.0 if on else 0.0
        known = box.property('check_target')
        shown = box.property('check_shown')
        if known == target:
            return target if shown is None else float(shown)
        box.setProperty('check_target', target)
        if known is None or shown is None or not box.isVisible() or not motion.enabled():
            motion.stop(box, 'check')
            box.setProperty('check_shown', target)
            return target

        def step(value):
            box.setProperty('check_shown', value)
            box.update()
        motion.tween(box, 'check', float(shown), target, step, duration=CHECK_MS)
        return float(shown)

    # ---- polish: rounded lists for drop-downs (Fusion already gives check boxes their hover state) ----

    def polish(self, target):
        result = super().polish(target)
        if isinstance(target, QApplication):        # Qt installs this style (also inside every style sheet change):
            theme.hold_font()                       # the body font stays the app's font (theme.app_font, v.8.6.1)
            for effect in SYSTEM_EFFECTS:
                target.setEffectEnabled(effect, False)
        elif isinstance(target, QComboBox) and not target.property('round_popup'):
            # Its list is made round when first opened, not here: making every list window now would slow start-up
            target.setProperty('round_popup', True)
            target.setMaxVisibleItems(LIST_ROWS)
            target.installEventFilter(_opener())
            _keep_still(target)
        elif isinstance(target, QAbstractSpinBox) and not target.property('still'):
            target.setProperty('still', True)
            _keep_still(target)
        elif isinstance(target, QMenu) and not target.isVisible():
            round_menu(target)
        elif isinstance(target, QDialog) and dress_dialog is not None:
            dress_dialog(target)                    # the app's own title bar (app/dialogbar.py, v.8.19.0)
        if isinstance(target, QMessageBox) and system.IS_WINDOWS:
            hush(target)
        elif isinstance(target, QLabel) and target.inherits('QTipLabel'):    # Qt's tooltip window: new for each tooltip
            round_tip(target)
        if _fades(target) and not target.property('hover_fade') and not _embedded(target):
            target.setProperty('hover_fade', True)
            target.installEventFilter(_hover_fade())
        return result


HOVER_FADES = (QPushButton, QLineEdit, QComboBox, QAbstractSpinBox)     # what fades its hover look (theme.hover_steps)
TOOL_BUTTON_KINDS = ('navmenu', 'fieldbutton')     # the app's own tool buttons (a property each; v.8.4.0)


def _fades(widget) -> bool:
    """Does this widget fade its hover look? Every push button and box; a tool button only when it is one of the app's
    own kinds or a tab bar's arrows (v.8.4.0: every button, owner's rule)."""
    if isinstance(widget, QToolButton):
        return (any(widget.property(kind) for kind in TOOL_BUTTON_KINDS)
                or isinstance(widget.parentWidget(), QTabBar))
    return isinstance(widget, HOVER_FADES)


def _embedded(widget) -> bool:
    """The text box inside an editable drop-down or a number box: its box draws the outline, so it needs no fade."""
    return isinstance(widget, QLineEdit) and isinstance(widget.parentWidget(), (QComboBox, QAbstractSpinBox))


def round_menu(menu: QMenu):
    """Menus ("Export for ▾", right-click menus) get really round corners (owner's request with redesign step 6): a
    frameless, see-through window, so only the style sheet's rounded frame shows, with no square corners around it."""
    if menu.property('round_menu'):
        return
    menu.setProperty('round_menu', True)
    menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
    menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    menu.installEventFilter(_opening())


def round_tip(tip):
    """Tooltips (the boxes that appear when the mouse rests on something) get really round corners too (owner's request,
    v.8.2.0): a see-through window without the system's square shadow, so only the style sheet's rounded frame shows.
    Done while Qt builds the tooltip, before its window exists."""
    if tip.property('round_tip') or tip.isVisible():
        return
    tip.setProperty('round_tip', True)
    tip.setWindowFlags(tip.windowFlags() | Qt.WindowType.NoDropShadowWindowHint)
    tip.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)


class _Opening(QObject):
    """A menu or drop-down list that is being shown fades in; a list is first put under (or over) its box."""

    def eventFilter(self, window, event):
        if event.type() == QEvent.Type.Show:
            anchor = window.property('opens_from')
            if isinstance(anchor, QComboBox):
                drop_from(anchor, window)
            motion.popup_in(window)
        return False


class _HoverFade(QObject):
    """Fades a button's hover colours, or the outline of a text box, drop-down box or number box (v.8.2.0), in and out
    over 100 ms: while the mouse comes, ``hin`` steps 1, 2 and then the style sheet's own :hover look; when it goes,
    ``hout`` steps 2, 1 and then the resting look. Not on a checked, pressed or disabled button, nor on a box that has
    the keyboard focus or its list open (their own looks win at once), nor without motion."""

    def eventFilter(self, button, event):
        kind = event.type()
        if kind == QEvent.Type.Enter:
            self.fade(button, 'hin')
        elif kind == QEvent.Type.Leave:
            self.fade(button, 'hout')
        elif kind in (QEvent.Type.MouseButtonPress, QEvent.Type.EnabledChange, QEvent.Type.FocusIn):
            self.finish(button)
        return False

    @staticmethod
    def _own_look(widget) -> bool:
        """Does this widget show a look of its own now, which must not be covered by a hover step?"""
        if isinstance(widget, QAbstractButton):
            return widget.isChecked() or widget.isDown()
        if isinstance(widget, QComboBox) and widget.view().isVisible():
            return True                                 # its list is open: the open list's outline
        return False

    def fade(self, button, name: str):
        self.finish(button)
        if not motion.enabled() or not button.isEnabled() or self._own_look(button):
            return
        first, last = ('1', '2') if name == 'hin' else ('2', '1')
        _restyle(button, name, first)                   # at once: the first frame comes a moment later
        motion.tween(button, 'hover', 0.0, 1.0,
                     lambda value: _restyle(button, name, first if value < 0.5 else last),
                     duration=motion.HOVER, done=lambda: _restyle(button, name, None))

    @staticmethod
    def finish(button):
        motion.stop(button, 'hover')
        _restyle(button, 'hin', None)
        _restyle(button, 'hout', None)


def _restyle(widget, name: str, value):
    """Set a style property and refresh the look, only when it changes."""
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


_shared_opening: _Opening | None = None
_shared_hover: _HoverFade | None = None


def _opening() -> _Opening:
    global _shared_opening
    if _shared_opening is None:
        _shared_opening = _Opening()
    return _shared_opening


def _hover_fade() -> _HoverFade:
    global _shared_hover
    if _shared_hover is None:
        _shared_hover = _HoverFade()
    return _shared_hover


class _Opener(QObject):
    """Rounds a drop-down's list just before it first opens: by mouse or by key (Space, F4, Alt+Down…)."""

    def eventFilter(self, combo, event):
        if event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.KeyPress):
            combo.removeEventFilter(self)
            round_popup(combo)
        return False


_shared_opener: _Opener | None = None


def _opener() -> _Opener:
    global _shared_opener
    if _shared_opener is None:
        _shared_opener = _Opener()
    return _shared_opener


def drop_from(combo: QComboBox, popup: QWidget):
    """Put an opening list right under its box (over it when there is no room below), never on it (v.8.30.0). It is as wide as
    its longest item: the room for the check mark makes items wider than the box, and Qt would cut their names short with
    "…". Wider than the box, it still begins where the box begins, or ends where it ends when the window has no more room."""
    view = combo.view()
    view.ensurePolished()
    around = 2 * LIST_EDGE + (view.verticalScrollBar().sizeHint().width() if combo.count() > combo.maxVisibleItems() else 0)
    width = max(combo.width(), view.sizeHintForColumn(0) + around)
    corner = combo.mapToGlobal(QPoint(0, 0))
    window = combo.window()
    x = corner.x()
    if x + width > window.mapToGlobal(QPoint(0, 0)).x() + window.width():
        x = corner.x() + combo.width() - width
    over = popup.geometry().center().y() < corner.y() + combo.height() / 2      # Qt looked how much room there is
    y = corner.y() - DROP_GAP - popup.height() if over else corner.y() + combo.height() + DROP_GAP
    popup.setGeometry(x, y, width, popup.height())


class _Wheel(QObject):
    """The wheel scrolls the page and changes nothing on its way (v.8.30.0): never a drop-down, and a number box only while
    somebody is working in it. The event goes on to what is behind the box."""

    def eventFilter(self, box, event):
        if event.type() == QEvent.Type.Wheel and not (isinstance(box, QAbstractSpinBox) and box.hasFocus()):
            event.ignore()
            return True
        return False


def _keep_still(box):
    box.installEventFilter(_wheel())
    if box.focusPolicy() == Qt.FocusPolicy.WheelFocus:      # Qt's own: turning the wheel over a box would give it the focus
        box.setFocusPolicy(Qt.FocusPolicy.StrongFocus)


_shared_wheel: _Wheel | None = None


def _wheel() -> _Wheel:
    global _shared_wheel
    if _shared_wheel is None:
        _shared_wheel = _Wheel()
    return _shared_wheel


def round_popup(combo: QComboBox):
    """Give a drop-down its rounded list (once): frameless, see-through popup window and the ComboItems drawing.
    Called just before its first opening; code that opens a list itself (``showPopup``) can call it first."""
    if isinstance(combo.itemDelegate(), ComboItems):
        return
    combo.setItemDelegate(ComboItems(combo))
    popup = combo.view().window()               # Qt's private popup window around the list
    if popup is not combo.window():
        popup.setWindowFlags(popup.windowFlags() | Qt.WindowType.FramelessWindowHint
                             | Qt.WindowType.NoDropShadowWindowHint)
        popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        popup.setProperty('opens_from', combo)
        popup.installEventFilter(_opening())
