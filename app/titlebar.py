"""Draw the main window up to its top edge while keeping the operating system's window frame."""
from __future__ import annotations

from collections.abc import Callable
from functools import cache

from PySide6.QtCore import QEvent, QObject, QPoint, QSize, Qt, QTimer
from PySide6.QtWidgets import (QAbstractButton, QAbstractSlider, QApplication, QComboBox, QHBoxLayout, QLineEdit,
                               QMainWindow, QPushButton, QWidget)

from core import icons, system, theme

IS_WINDOWS, IS_MAC = system.IS_WINDOWS, system.IS_MAC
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

    def __init__(self, window: QWidget, close: Callable[[], None]):
        super().__init__(window)
        self.window_ = window
        self.setObjectName('TitleBar')
        self.setProperty('drag_area', True)
        # The custom buttons occupy the area Qt normally reserves for its own caption.
        self.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)
        self.setFixedHeight(HEIGHT)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addStretch()
        self.buttons: dict[str, QPushButton] = {}
        if IS_WINDOWS:
            for key, text, slot in (('minimize', 'Minimize', window.showMinimized),
                                    ('maximize', 'Maximize', self.toggle_maximized),
                                    ('close', 'Close', close)):
                widget = QPushButton()
                widget.setProperty('role', 'caption_close' if key == 'close' else 'caption')
                widget.setFixedSize(BUTTON_WIDTH, HEIGHT)
                widget.setIconSize(QSize(GLYPH, GLYPH))
                widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)     # the keyboard has Alt+Space and Alt+F4
                widget.clicked.connect(slot)
                layout.addWidget(widget)
                self.buttons[key] = widget
                self._label(key, text)
        self.setHidden(not ACTIVE)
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


def install(window: QMainWindow, bar: TitleBar, drag_areas=()):
    """Extend the main window into the title area and mark extra places to drag it by."""
    if not ACTIVE:
        return
    for area in drag_areas:
        area.setProperty('drag_area', True)
    window.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)
    hint = Qt.WindowType
    if IS_WINDOWS:
        window.setWindowFlags(hint.Window | hint.ExpandedClientAreaHint | hint.NoTitleBarBackgroundHint
                              | hint.CustomizeWindowHint | hint.WindowSystemMenuHint)
    else:
        window.setWindowFlags(window.windowFlags() | hint.ExpandedClientAreaHint | hint.NoTitleBarBackgroundHint)
        mover = _Mover(window)
        for area in (bar, *drag_areas):
            area.installEventFilter(mover)
    window.installEventFilter(_Watch(window, bar))


class _Watch(QObject):
    """Keeps the buttons and (Windows) the fixes in step with the window."""

    def __init__(self, window, bar):
        super().__init__(window)
        self.window, self.bar = window, bar
        self.fit_timer = None
        if IS_WINDOWS and QApplication.platformName() == 'windows':
            self.fit_timer = QTimer(self, singleShot=True)
            self.fit_timer.timeout.connect(self.fit)

    def eventFilter(self, window, event):     # noqa: N802 (Qt's name)
        kind = event.type()
        if kind == QEvent.Type.WindowStateChange:
            self.bar.refresh()
        if self.fit_timer is not None and kind in (QEvent.Type.Show, QEvent.Type.Resize, QEvent.Type.WindowStateChange,
                                                  QEvent.Type.DevicePixelRatioChange, QEvent.Type.WinIdChange):
            self.fit_timer.start()
        return False

    def fit(self):
        _fit(self.window)


class _Mover(QObject):
    """Mac: drag the strip or the app name to move the window. Double-click to zoom."""

    def __init__(self, window):
        super().__init__(window)
        self.drag_from: QPoint | None = None

    def eventFilter(self, area, event):     # noqa: N802 (Qt's name)
        kind = event.type()
        left = Qt.MouseButton.LeftButton
        window = area.window()
        if kind == QEvent.Type.MouseButtonPress and event.button() == left:
            handle = window.windowHandle()
            if handle is not None and handle.startSystemMove():
                self.drag_from = None
            else:
                self.drag_from = event.globalPosition().toPoint() - window.pos()
            return True
        if kind == QEvent.Type.MouseMove and self.drag_from is not None and event.buttons() & left:
            if not window.isMaximized() and not window.isFullScreen():
                window.move(event.globalPosition().toPoint() - self.drag_from)
            return True
        if kind == QEvent.Type.MouseButtonDblClick and event.button() == left:
            self.drag_from = None
            if not window.isFullScreen():
                window.showNormal() if window.isMaximized() else window.showMaximized()
            return True
        if kind == QEvent.Type.MouseButtonRelease and event.button() == left:
            self.drag_from = None
        return False


# ---------- Windows ----------

WM_NCHITTEST = 0x0084
WM_NCRBUTTONDOWN, WM_NCRBUTTONUP = 0x00A4, 0x00A5
WM_SYSCOMMAND, SC_MOUSEMENU = 0x0112, 0xF090
HT = {'caption': 2, 'top': 12, 'topleft': 13, 'topright': 14}
GWL_STYLE = -16
WS_MINIMIZEBOX, WS_MAXIMIZEBOX = 0x20000, 0x10000
SWP_FRAMECHANGED = 0x0020
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0004, 0x0010


@cache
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
    user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    return user


def _fit(window: QMainWindow):
    """Restore caption styles and account for any difference between Qt and Windows' client sizes."""
    if not window.isVisible() or window.isMinimized():
        return
    from ctypes import byref, wintypes
    user = _user32()
    hwnd = int(window.winId())
    style = user.GetWindowLongPtrW(hwnd, GWL_STYLE)
    caption_styles = WS_MINIMIZEBOX | WS_MAXIMIZEBOX
    if style and style & caption_styles != caption_styles:
        user.SetWindowLongPtrW(hwnd, GWL_STYLE, style | caption_styles)
        user.SetWindowPos(hwnd, None, 0, 0, 0, 0,
                          SWP_FRAMECHANGED | SWP_NOSIZE | SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE)
    central = window.centralWidget()
    rect = wintypes.RECT()
    if central is None or not user.GetClientRect(hwnd, byref(rect)) or not rect.right or not rect.bottom:
        return
    ratio = window.devicePixelRatioF()
    right = max(0, central.width() - int(rect.right / ratio))
    bottom = max(0, central.height() - int(rect.bottom / ratio))
    margins = central.contentsMargins()
    if (margins.right(), margins.bottom()) != (right, bottom):
        central.setContentsMargins(margins.left(), margins.top(), right, bottom)


def _hit_test(window: QMainWindow, hwnd: int, x: int, y: int) -> int | None:
    """Answer native drag and resize hit tests. Let Qt handle the rest of the client area."""
    from ctypes import byref, wintypes
    user = _user32()
    point = wintypes.POINT(x, y)
    rect = wintypes.RECT()
    if not user.ScreenToClient(hwnd, byref(point)) or not user.GetClientRect(hwnd, byref(rect)):
        return None
    ratio = window.devicePixelRatioF()
    if point.y < RESIZE * ratio and not window.isMaximized() and not window.isFullScreen():
        # Windows and Qt already hit-test the other edges of the retained frame.
        corner = 16 * ratio
        if point.x < corner:
            return HT['topleft']
        if point.x >= rect.right - corner:
            return HT['topright']
        return HT['top']
    if not (0 <= point.x < rect.right and 0 <= point.y < rect.bottom):
        return None
    local = QPoint(int(point.x / ratio), int(point.y / ratio))
    widget = window.childAt(local)
    while widget is not None and widget is not window:
        if isinstance(widget, INTERACTIVE):
            return None
        if widget.property('drag_area'):
            return HT['caption']
        widget = widget.parentWidget()
    return None


def native_event(window: QMainWindow, kind, message) -> tuple[bool, int]:
    if not IS_WINDOWS or bytes(kind) != b'windows_generic_MSG':
        return False, 0
    from ctypes import c_short, wintypes
    msg = wintypes.MSG.from_address(int(message))
    if msg.wParam == HT['caption']:
        if msg.message == WM_NCRBUTTONDOWN:
            return True, 0
        if msg.message == WM_NCRBUTTONUP:
            # The custom caption has no icon for Windows to associate with a right-click.
            return bool(_user32().PostMessageW(msg.hWnd, WM_SYSCOMMAND, SC_MOUSEMENU, msg.lParam)), 0
    if msg.message != WM_NCHITTEST:
        return False, 0
    x = c_short(msg.lParam & 0xFFFF).value
    y = c_short((msg.lParam >> 16) & 0xFFFF).value
    code = _hit_test(window, msg.hWnd, x, y)
    return (True, code) if code is not None else (False, 0)
