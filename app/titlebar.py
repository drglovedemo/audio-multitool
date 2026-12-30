"""Draw the app's windows up to their top edge while keeping the operating system's window frame: the main window here, every
window that opens from it in ``dialogbar.py`` (v.8.19.0).

Windows asks "what is under the mouse?" (WM_NCHITTEST) at every mouse move. ``native_event`` always answers it itself. Qt's own
answer (6.12) for such windows took clicks away (v.8.19.0): it made the outer 8 to 11 px of the window an edge to resize by, over
the window buttons too, and it made up mouse presses and releases of its own from the state of the mouse button, 3 px beside
the real ones. Those were the clicks that "arrived twice" (v.8.4.1, v.8.14.0)."""
from __future__ import annotations

from collections.abc import Callable
from functools import cache

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtWidgets import (QAbstractButton, QAbstractSlider, QApplication, QComboBox, QHBoxLayout, QLineEdit,
                               QMainWindow, QPushButton, QWidget)

from core import blocked, icons, system, theme

from . import texts
from .fullscreen import Flight, on_screen

IS_WINDOWS, IS_MAC = system.IS_WINDOWS, system.IS_MAC
ACTIVE = IS_WINDOWS or IS_MAC       # the app draws its own top strip
HEIGHT = 32                         # px: the strip, and the window buttons' height (v.8.5.0: the style tile's 46×32)
BUTTON_WIDTH = 46                   # px: like Windows' own
GLYPH = 16                          # px: the buttons' symbols (Lucide)
SQUARE_GLYPH = 14                   # px: maximize and restore (their squares look bigger than a line)
SIDEBAR_TOP = 44 if IS_MAC else 7 if IS_WINDOWS else 16     # px above the app's name (Mac: below the coloured buttons)
HEADER_TOP = 12 if ACTIVE else 18   # px above the page title (with the 32 px strip it stays where it was)
RESIZE = 5                          # px at the top edge that resize the window (Windows)
CORNER = 16                         # px from a corner that resize both ways
FRAME = 16                          # px: Qt's and Windows' idea of a window's size never differ by more than its frame
INTERACTIVE = (QAbstractButton, QAbstractSlider, QLineEdit, QComboBox)


class Strip(QWidget):
    """A strip at the top of a window: its buttons at the right (Windows) and room to drag the window by."""

    def __init__(self, window: QWidget, buttons):
        super().__init__(window)
        self.window_ = window
        self.setObjectName('TitleBar')
        self.setProperty('drag_area', True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)      # a skin may draw on it (Playlist 98)
        # The custom buttons occupy the area Qt normally reserves for its own caption.
        self.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)
        self.setFixedHeight(HEIGHT)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addStretch()
        self.buttons: dict[str, QPushButton] = {}
        if IS_WINDOWS:
            for key, text, slot in buttons:
                widget = QPushButton()
                widget.setAutoDefault(False)              # Enter in a dialog must not press it
                widget.setProperty('role', 'caption_close' if key == 'close' else 'caption')
                widget.setFixedSize(BUTTON_WIDTH, HEIGHT)
                widget.setIconSize(QSize(GLYPH, GLYPH))
                widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)     # the keyboard has Alt+Space and Alt+F4
                widget.clicked.connect(slot)
                if key == 'close':
                    widget.installEventFilter(self)       # its sign turns light on the red under the mouse
                layout.addWidget(widget)
                self.buttons[key] = widget
                self._label(key, text)

    def _label(self, key: str, text: str):
        """Symbol, tooltip and spoken name; ``restore`` is the maximize button while the window is maximized."""
        widget = self.buttons.get(key) or self.buttons['maximize']
        size = GLYPH if key in ('minimize', 'close') else SQUARE_GLYPH
        theme.bind(widget, lambda: widget.setIcon(icons.line_icon(key, theme.TEXT, size)))
        widget.setIconSize(QSize(size, size))
        widget.setToolTip(text)
        widget.setAccessibleName(text)

    def eventFilter(self, button, event):     # noqa: N802 (Qt's name)
        """The close button's sign: dark at rest, light on the red under the mouse (like Windows' own)."""
        kind = event.type()
        if kind in (QEvent.Type.Enter, QEvent.Type.Leave):
            colour = theme.PALETTE['on_primary'] if kind == QEvent.Type.Enter else theme.TEXT
            button.setIcon(icons.line_icon('close', colour, GLYPH))
        return False


class TitleBar(Strip):
    """The main window's strip."""

    def __init__(self, window: QMainWindow, close: Callable[[], None]):
        super().__init__(window, (('minimize', texts.MINIMIZE, self.minimize),
                                  ('maximize', texts.MAXIMIZE, self.toggle_maximized), ('close', texts.CLOSE, close)))
        self._windowed_placement = None
        self._was_maximized = False
        self.flight = Flight(window, contents_place)        # the movement to fullscreen and back
        self.refresh()

    def refresh(self):
        """Hide the strip in fullscreen and update the maximize button in windowed mode."""
        self.setHidden(not ACTIVE or self.window_.isFullScreen())
        if 'maximize' in self.buttons:
            maximized = self.window_.isMaximized()
            self._label('restore' if maximized else 'maximize', texts.RESTORE if maximized else texts.MAXIMIZE)

    def minimize(self):
        self._window_command(SC_MINIMIZE, self.window_.showMinimized)

    def toggle_maximized(self):
        if self.window_.isMaximized():
            self._window_command(SC_RESTORE, self.window_.showNormal)
        else:
            self._window_command(SC_MAXIMIZE, self.window_.showMaximized)

    def toggle_fullscreen(self):
        """Windows fullscreen and back, seen as a movement (``app/fullscreen.py``)."""
        self.flight.go(self._switch_fullscreen)

    def _switch_fullscreen(self):
        """Switch to Windows fullscreen or restore the prior window placement."""
        window = self.window_
        if window.isFullScreen():
            placement, self._windowed_placement = self._windowed_placement, None
            restored = placement is not None and _restore_windowed(window, placement)
            if not restored:
                window.showMaximized() if self._was_maximized else window.showNormal()
        else:
            self._was_maximized = window.isMaximized()
            if QApplication.platformName() == 'windows':
                self._windowed_placement = _window_placement(window)
                if self._windowed_placement is not None:
                    # A regular expanded client area still reserves frame pixels in Qt fullscreen.
                    window.windowHandle().setFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
            window.showFullScreen()
        if QApplication.platformName() == 'windows':
            _fit(window)                    # now, not a moment later: the movement takes a picture of it

    def was_maximized(self) -> bool:
        """In fullscreen: whether the window behind it was maximized."""
        return self._was_maximized

    def _window_command(self, command: int, fallback: Callable[[], None]):
        """Use the same Windows command as the system menu so Windows can animate it."""
        if QApplication.platformName() == 'windows' and self.window_.isVisible():
            if _user32().PostMessageW(int(self.window_.winId()), WM_SYSCOMMAND, command, 0):
                return
        fallback()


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
            if kind == QEvent.Type.Show and not event.spontaneous():
                # Qt sends an explicit show event before Windows makes the window visible.
                _hide_frame_border(int(window.winId()))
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
WM_HOTKEY = 0x0312
SC_MINIMIZE, SC_MAXIMIZE, SC_RESTORE = 0xF020, 0xF030, 0xF120
HT = {'client': 1, 'caption': 2, 'left': 10, 'right': 11, 'top': 12, 'topleft': 13, 'topright': 14, 'bottom': 15, 'bottomleft': 16,
      'bottomright': 17}
GWL_STYLE = -16
WS_CAPTION = 0x00C00000
WS_MINIMIZEBOX, WS_MAXIMIZEBOX = 0x20000, 0x10000
SWP_FRAMECHANGED = 0x0020
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0004, 0x0010
DWMWA_BORDER_COLOR, DWMWA_COLOR_NONE = 34, 0xFFFFFFFE


@cache
def _placement_type():
    from ctypes import Structure, wintypes

    class WindowPlacement(Structure):
        _fields_ = [('length', wintypes.UINT), ('flags', wintypes.UINT), ('showCmd', wintypes.UINT),
                    ('ptMinPosition', wintypes.POINT), ('ptMaxPosition', wintypes.POINT),
                    ('rcNormalPosition', wintypes.RECT)]

    return WindowPlacement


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
    user.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    placement_args = [wintypes.HWND, ctypes.POINTER(_placement_type())]
    user.GetWindowPlacement.argtypes = placement_args
    user.SetWindowPlacement.argtypes = placement_args
    return user


def _window_placement(window: QMainWindow):
    from ctypes import byref, sizeof
    placement = _placement_type()()
    placement.length = sizeof(placement)
    if _user32().GetWindowPlacement(int(window.winId()), byref(placement)):
        return placement
    return None


def contents_place(window: QMainWindow) -> QRectF:
    """Where the window's contents really are on the screens. With our own top strip, Qt's answer is up to 2 px beside it."""
    screen = window.screen()
    if QApplication.platformName() != 'windows' or screen is None:
        return on_screen(window)
    from ctypes import byref, wintypes
    hwnd, corner, size = int(window.winId()), wintypes.POINT(0, 0), wintypes.RECT()
    if not _user32().ClientToScreen(hwnd, byref(corner)) or not _user32().GetClientRect(hwnd, byref(size)):
        return on_screen(window)
    origin, ratio = QPointF(screen.geometry().topLeft()), window.devicePixelRatioF()    # (a screen's corner is not scaled)
    place = origin + (QPointF(corner.x, corner.y) - origin) / ratio
    return QRectF(place.x(), place.y(), size.right / ratio, size.bottom / ratio)


def _restore_windowed(window: QMainWindow, placement) -> bool:
    from ctypes import byref
    window.showNormal()
    window.windowHandle().setFlags(window.windowFlags())
    _fit(window)
    return bool(_user32().SetWindowPlacement(int(window.winId()), byref(placement)))


def _hide_frame_border(hwnd: int):
    """Suppress the Windows 11 border colour and keep the system's frame and rounded corners."""
    from ctypes import byref, c_void_p, sizeof, windll, wintypes
    set_attribute = windll.dwmapi.DwmSetWindowAttribute
    set_attribute.argtypes = [wintypes.HWND, wintypes.DWORD, c_void_p, wintypes.DWORD]
    colour = wintypes.DWORD(DWMWA_COLOR_NONE)
    # Older Windows versions reject this attribute and keep their default frame.
    set_attribute(hwnd, DWMWA_BORDER_COLOR, byref(colour), sizeof(colour))


def _fit(window: QWidget):
    """Restore caption styles and account for any difference between Qt and Windows' client sizes."""
    if not window.isVisible() or window.isMinimized():
        return
    from ctypes import byref, wintypes
    user = _user32()
    hwnd = int(window.winId())
    if not window.isFullScreen():
        style = user.GetWindowLongPtrW(hwnd, GWL_STYLE)
        # Keep the native caption style for window animations. Qt lays out and draws our caption.
        main = isinstance(window, QMainWindow)
        caption_styles = WS_CAPTION | (WS_MINIMIZEBOX | WS_MAXIMIZEBOX if main else 0)
        if style and style & caption_styles != caption_styles:
            user.SetWindowLongPtrW(hwnd, GWL_STYLE, style | caption_styles)
            user.SetWindowPos(hwnd, None, 0, 0, 0, 0,
                              SWP_FRAMECHANGED | SWP_NOSIZE | SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE)
    central = window.centralWidget() if isinstance(window, QMainWindow) else window
    rect = wintypes.RECT()
    if central is None or not user.GetClientRect(hwnd, byref(rect)) or not rect.right or not rect.bottom:
        return
    ratio = window.devicePixelRatioF()
    right = max(0, central.width() - int(rect.right / ratio))
    bottom = max(0, central.height() - int(rect.bottom / ratio))
    if central is window and max(right, bottom) > FRAME:        # Windows has not given this window its size yet
        return
    margins = central.contentsMargins()
    if (margins.right(), margins.bottom()) != (right, bottom):
        central.setContentsMargins(margins.left(), margins.top(), right, bottom)


def _hit_test(window: QWidget, hwnd: int, x: int, y: int) -> int | None:
    """What is at this place of the screen: an edge to resize by, a place to drag the window by, or the page. Always an answer,
    so that Qt never gives its own (see the top of this file)."""
    from ctypes import byref, wintypes
    if window.isMinimized():
        return None
    if window.isFullScreen():
        return HT['client']
    user = _user32()
    point = wintypes.POINT(x, y)
    rect = wintypes.RECT()
    if not user.ScreenToClient(hwnd, byref(point)) or not user.GetClientRect(hwnd, byref(rect)):
        return HT['client']
    ratio = window.devicePixelRatioF()
    fixed = window.isMaximized() or window.minimumSize() == window.maximumSize()
    inside = 0 <= point.x < rect.right and 0 <= point.y < rect.bottom
    drags = False
    if inside:
        widget = window.childAt(QPoint(int(point.x / ratio), int(point.y / ratio)))
        while widget is not None and widget is not window:
            if isinstance(widget, INTERACTIVE):
                return HT['client']                     # a button counts up to its last pixel, at the window's edge too
            if widget.property('drag_area'):
                drags = True
                break
            widget = widget.parentWidget()
    edge = '' if fixed else _edge(point.x, point.y, rect.right, rect.bottom, RESIZE * ratio, CORNER * ratio)
    return HT[edge or ('caption' if drags else 'client')]


def _edge(x: int, y: int, width: int, height: int, top: float, corner: float) -> str:
    """The edge to resize by at this place of the window's contents ('': none). Left, right and below, the frame's own edge
    lies outside the contents; at the top there is none, so the first ``top`` px of the contents are it."""
    if y < top or y >= height:
        side = 'left' if x < corner else 'right' if x >= width - corner else ''
        return ('top' if y < top else 'bottom') + side
    if 0 <= x < width:
        return ''
    side = 'left' if x < 0 else 'right'
    return ('top' if y < corner else 'bottom' if y >= height - corner else '') + side


def native_event(window: QWidget, kind, message) -> tuple[bool, int]:
    if not IS_WINDOWS or bytes(kind) != b'windows_generic_MSG':
        return False, 0
    from ctypes import c_short, wintypes
    msg = wintypes.MSG.from_address(int(message))
    if msg.message == WM_HOTKEY:            # a media key the Player asked for (tools/player/mediakeys.py)
        return window.hot_key(int(msg.wParam)), 0
    if msg.message == blocked.WM_SETCURSOR:
        return blocked.quiet_click(msg), 1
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
