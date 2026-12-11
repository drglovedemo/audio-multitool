"""The window's own title bar (v.8.3.0, owner's request): no system bar at the top, the page runs up to the window's edge.

- **Windows:** a 40 px strip at the top of the page holds our minimize, maximize/restore and close buttons in the app's
  style (close turns red under the mouse, as in Windows). Qt removes the system bar (``ExpandedClientAreaHint`` with
  ``CustomizeWindowHint``: it draws no title or buttons of its own) and keeps the real window, so its shadow, rounded
  corners and resizing stay. A hook on ``WM_NCHITTEST`` (``_Hook``) tells Windows which spots are the title area (the
  strip and the sidebar's name, where nothing can be clicked): dragging there moves the window with snapping,
  double-click maximizes, a right click or Alt+Space shows the system menu; the edges resize. Two Qt 6.12 slips are
  made up for after every resize (``_fit``): the minimize and maximize styles are put back (so the taskbar can minimize
  the window), and the page is padded by the width Qt counts too much (6 px it would cut off on the right); if a
  later Qt gets it right, the padding comes out as 0 by itself.
- **Mac:** the system's three coloured buttons stay at the top left, as every Mac app has them; only the grey bar behind
  them goes (``ExpandedClientAreaHint`` + ``NoTitleBarBackgroundHint``). The sidebar starts below the buttons;
  dragging the strip or the app's name moves the window (``startSystemMove``), a double-click zooms.
- **Elsewhere** (Linux): the system's title bar as before; the strip is hidden.
"""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QEvent, QObject, QPoint, QSize, Qt, QTimer
from PySide6.QtWidgets import (QAbstractButton, QAbstractSlider, QApplication, QComboBox, QHBoxLayout, QLineEdit,
                               QPushButton, QWidget)

from core import icons, theme

IS_WINDOWS = os.name == 'nt'
IS_MAC = sys.platform == 'darwin'
ACTIVE = IS_WINDOWS or IS_MAC       # the app draws its own top strip
HEIGHT = 40                         # px: the strip, and the window buttons' height
BUTTON_WIDTH = 46                   # px: like Windows' own
GLYPH = 16                          # px: the buttons' symbols
SIDEBAR_TOP = 44 if IS_MAC else 7 if IS_WINDOWS else 16     # px above the app's name (Mac: below the coloured buttons)
HEADER_TOP = 4 if ACTIVE else 18    # px above the page title (under the strip)
RESIZE = 5                          # px at the top edge that resize the window (Windows)
INTERACTIVE = (QAbstractButton, QAbstractSlider, QLineEdit, QComboBox)


class TitleBar(QWidget):
    """The strip at the top of the page: the window buttons (Windows) and room to drag the window by."""

    def __init__(self, window: QWidget):
        super().__init__()
        self.window_ = window
        self.setObjectName('TitleBar')
        self.setProperty('drag_area', True)
        self.setFixedHeight(HEIGHT)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addStretch()
        self.buttons: dict[str, QPushButton] = {}
        if IS_WINDOWS:
            for key, text, slot in (('minimize', 'Minimize', window.showMinimized),
                                    ('maximize', 'Maximize', self.toggle_maximized),
                                    ('close', 'Close', window.close)):
                widget = QPushButton()
                widget.setProperty('role', 'caption_close' if key == 'close' else 'caption')
                widget.setFixedSize(BUTTON_WIDTH, HEIGHT)
                widget.setIconSize(QSize(GLYPH, GLYPH))
                widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)     # the keyboard has Alt+Space and Alt+F4
                widget.clicked.connect(slot)
                layout.addWidget(widget)
                self.buttons[key] = widget
                self._label(key, text)
        self.setVisible(ACTIVE)
        self.refresh()

    def refresh(self):
        """The middle button shows Restore while the window is maximized."""
        if 'maximize' in self.buttons:
            maximized = self.window_.isMaximized()
            self._label('restore' if maximized else 'maximize', 'Restore' if maximized else 'Maximize')

    def toggle_maximized(self):
        if self.window_.isMaximized():
            self.window_.showNormal()
        else:
            self.window_.showMaximized()

    def _label(self, key: str, text: str):
        """Symbol, tooltip and spoken name; ``restore`` is the maximize button while the window is maximized."""
        widget = self.buttons.get(key) or self.buttons['maximize']
        widget.setIcon(icons.line_icon(key, theme.TEXT, GLYPH))
        widget.setToolTip(text)
        widget.setAccessibleName(text)


def install(window: QWidget, bar: TitleBar, drag_areas=()):
    """Take away the system's title bar from ``window`` (module text). ``drag_areas``: more spots to drag it by."""
    if not ACTIVE:
        return
    for area in drag_areas:
        area.setProperty('drag_area', True)
    window.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)
    hint = Qt.WindowType
    if IS_WINDOWS:
        window.setWindowFlags(hint.Window | hint.ExpandedClientAreaHint | hint.NoTitleBarBackgroundHint
                              | hint.CustomizeWindowHint | hint.WindowSystemMenuHint)
        _hook()
    else:
        window.setWindowFlags(window.windowFlags() | hint.ExpandedClientAreaHint | hint.NoTitleBarBackgroundHint)
        for area in (bar, *drag_areas):
            area.installEventFilter(_mover())
    window.installEventFilter(_Watch(window, bar))


class _Watch(QObject):
    """Keeps the buttons and (Windows) the fixes in step with the window."""

    def __init__(self, window, bar):
        super().__init__(window)
        self.window, self.bar = window, bar

    def eventFilter(self, window, event):     # noqa: N802 (Qt's name)
        kind = event.type()
        if kind == QEvent.Type.WindowStateChange:
            self.bar.refresh()
        if IS_WINDOWS and kind in (QEvent.Type.Show, QEvent.Type.Resize, QEvent.Type.WindowStateChange):
            QTimer.singleShot(0, lambda: _fit(self.window))
        return False


class _Mover(QObject):
    """Mac: dragging the strip or the app's name moves the window; a double-click zooms it."""

    def eventFilter(self, area, event):     # noqa: N802 (Qt's name)
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            handle = area.window().windowHandle()
            if handle is not None and handle.startSystemMove():
                return True
        elif kind == QEvent.Type.MouseButtonDblClick:
            window = area.window()
            window.showNormal() if window.isMaximized() else window.showMaximized()
            return True
        return False


_shared_mover: _Mover | None = None


def _mover() -> _Mover:
    global _shared_mover
    if _shared_mover is None:
        _shared_mover = _Mover()
    return _shared_mover


# ---------- Windows ----------

WM_NCHITTEST = 0x0084
HT = {'caption': 2, 'left': 10, 'right': 11, 'top': 12, 'topleft': 13, 'topright': 14, 'bottom': 15,
      'bottomleft': 16, 'bottomright': 17}
GWL_STYLE = -16
WS_MINIMIZEBOX, WS_MAXIMIZEBOX = 0x20000, 0x10000


def _user32():
    import ctypes
    from ctypes import wintypes
    user = ctypes.windll.user32
    user.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    user.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    user.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
    user.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, ctypes.c_uint]
    user.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user.ScreenToClient.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    return user


def _fit(window: QWidget):
    """After a resize: the minimize/maximize styles back, and the page padded by what Qt counts too much."""
    if not window.isVisible():
        return
    try:
        from ctypes import byref, wintypes
        user = _user32()
        hwnd = int(window.winId())
        _hook().windows[hwnd] = window
        style = user.GetWindowLongPtrW(hwnd, GWL_STYLE)
        if style & (WS_MINIMIZEBOX | WS_MAXIMIZEBOX) != (WS_MINIMIZEBOX | WS_MAXIMIZEBOX):
            user.SetWindowLongPtrW(hwnd, GWL_STYLE, style | WS_MINIMIZEBOX | WS_MAXIMIZEBOX)
            user.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0027)        # FRAMECHANGED, no move, size or z-order
        rect = wintypes.RECT()
        user.GetClientRect(hwnd, byref(rect))
        ratio = window.devicePixelRatioF() or 1.0
        right = max(0, round(window.width() - rect.right / ratio))
        bottom = max(0, round(window.height() - rect.bottom / ratio))
        central = window.centralWidget() if hasattr(window, 'centralWidget') else None
        margins = central.contentsMargins() if central is not None else None
        if margins is not None and (margins.right(), margins.bottom()) != (right, bottom):
            central.setContentsMargins(0, 0, right, bottom)
    except Exception:                     # never let this stop the window; it only costs a few pixels
        pass


def hit_test(window: QWidget, x: int, y: int) -> int | None:
    """What Windows should do with the mouse at screen pixel ``x``, ``y``: one of ``HT`` (move, resize from an edge)
    or None for the page itself (Qt's own answer)."""
    from ctypes import byref, wintypes
    user = _user32()
    hwnd = int(window.winId())
    point = wintypes.POINT(x, y)
    user.ScreenToClient(hwnd, byref(point))
    rect = wintypes.RECT()
    user.GetClientRect(hwnd, byref(rect))
    ratio = window.devicePixelRatioF() or 1.0
    width = rect.right - round(window.centralWidget().contentsMargins().right() * ratio) \
        if hasattr(window, 'centralWidget') and window.centralWidget() is not None else rect.right
    maximized = window.isMaximized()
    left, right = point.x < 0, point.x >= rect.right
    top = point.y < 0 or (not maximized and point.y < RESIZE * ratio)
    bottom = point.y >= rect.bottom
    if not maximized and (left or right or top or bottom):
        corner = 16 * ratio
        left = left or (top and point.x < corner)
        right = right or (top and point.x >= width - corner)
        name = ('top' if top else 'bottom' if bottom else '') + ('left' if left else 'right' if right else '')
        return HT[name]
    local = QPoint(round(point.x / ratio), round(point.y / ratio))
    widget = window.childAt(local)
    while widget is not None and widget is not window:
        if isinstance(widget, INTERACTIVE):
            return None
        if widget.property('drag_area'):
            return HT['caption']
        widget = widget.parentWidget()
    return None


class _Hook(QAbstractNativeEventFilter):
    """Answers ``WM_NCHITTEST`` for the windows given a title bar here (``hit_test``)."""

    def __init__(self):
        super().__init__()
        self.windows: dict[int, QWidget] = {}

    def nativeEventFilter(self, kind, message):     # noqa: N802 (Qt's name)
        try:
            if bytes(kind) != b'windows_generic_MSG':
                return False, 0
            from ctypes import c_short, wintypes
            msg = wintypes.MSG.from_address(int(message))
            if msg.message != WM_NCHITTEST:
                return False, 0
            window = self.windows.get(int(msg.hWnd or 0))
            if window is None:
                return False, 0
            code = hit_test(window, c_short(msg.lParam & 0xFFFF).value, c_short((msg.lParam >> 16) & 0xFFFF).value)
        except Exception:                 # a closed window, or anything unexpected: Windows' and Qt's own answer
            return False, 0
        return (True, code) if code is not None else (False, 0)


_shared_hook: _Hook | None = None


def _hook() -> _Hook:
    global _shared_hook
    if _shared_hook is None:
        _shared_hook = _Hook()
        QApplication.instance().installNativeEventFilter(_shared_hook)
    return _shared_hook
