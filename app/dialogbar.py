"""Every window that opens from the app has its title and Close button in the app's own look, like the main window (v.8.19.0):
the setup, the lists of the Library, questions, messages. Windows only: a Mac draws its round buttons itself, and there a
question is part of the window it belongs to.

``dress`` is called for every ``QDialog`` just before it first shows (``core.style.AppStyle.polish``), so no window has to ask
for it, also not Qt's own (questions, a name to type). It lays the strip over the top of the window and moves the contents down.
A window whose page says its title itself sets the property ``own_heading``: then the strip stays empty."""
from __future__ import annotations

from PySide6.QtCore import QAbstractNativeEventFilter, QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog

from core.widgets import label

from . import texts, titlebar

LEFT = 20           # px: the title starts where the windows' contents do


class DialogBar(titlebar.Strip):
    """The strip: the window's title and its Close button."""

    def __init__(self, dialog: QDialog):
        super().__init__(dialog, (('close', texts.CLOSE, dialog.close),))
        self.title = label('', 'window_title')
        self.layout().setContentsMargins(LEFT - 6, 0, 0, 0)      # the title has 6 px around it (a skin's pattern stops there)
        self.layout().insertWidget(0, self.title)
        self.say()

    def say(self):
        own = bool(self.window_.property('own_heading'))
        self.title.setText('' if own else self.window_.windowTitle())
        self.title.setVisible(bool(self.title.text()))

    def place(self):
        self.setGeometry(0, 0, self.window_.width() - self.window_.contentsMargins().right(), titlebar.HEIGHT)
        self.raise_()


class _Watch(QObject):
    """Keeps the strip in its place and answers Windows' questions about the window while it shows."""

    def __init__(self, dialog: QDialog, bar: DialogBar):
        super().__init__(dialog)
        self.dialog, self.bar = dialog, bar
        self.fit_timer = QTimer(self, singleShot=True)
        self.fit_timer.timeout.connect(self.fit)

    def eventFilter(self, dialog, event):     # noqa: N802 (Qt's name)
        kind = event.type()
        if kind in (QEvent.Type.Show, QEvent.Type.Resize, QEvent.Type.WinIdChange, QEvent.Type.DevicePixelRatioChange):
            self.bar.place()
            if kind == QEvent.Type.Show and dialog.layout() is not None:     # it may have been laid out as the strip came
                dialog.layout().invalidate()
                dialog.layout().activate()
            if QApplication.platformName() == 'windows' and dialog.isVisible():     # (a closed one is still resized)
                _questions().open[int(dialog.winId())] = dialog
                self.fit_timer.start()
        elif kind == QEvent.Type.Hide:
            _questions().closed(dialog)
        elif kind == QEvent.Type.WindowTitleChange:
            self.bar.say()
        return False

    def fit(self):
        titlebar._fit(self.dialog)
        self.bar.place()


class _Questions(QAbstractNativeEventFilter):
    """Windows' messages to the open windows; Qt's own ones (a question) have no other place to answer them. It listens only
    while one is open."""

    def __init__(self):
        super().__init__()
        self.open: dict[int, QDialog] = _Open(self)

    def closed(self, dialog):
        for hwnd in [hwnd for hwnd, each in self.open.items() if each is dialog]:
            del self.open[hwnd]
        if not self.open:
            QApplication.instance().removeNativeEventFilter(self)

    def nativeEventFilter(self, kind, message):     # noqa: N802 (Qt's name)
        from ctypes import wintypes
        dialog = self.open.get(wintypes.MSG.from_address(int(message)).hWnd)
        if dialog is None:
            return False, 0
        try:
            return titlebar.native_event(dialog, kind, message)
        except RuntimeError:                    # the window is going
            return False, 0


class _Open(dict):
    """hwnd -> window. The first one starts the listening."""

    def __init__(self, questions):
        super().__init__()
        self.questions = questions

    def __setitem__(self, hwnd, dialog):
        if not self:
            QApplication.instance().installNativeEventFilter(self.questions)
        super().__setitem__(hwnd, dialog)


_shared: _Questions | None = None


def _questions() -> _Questions:
    global _shared
    if _shared is None:
        _shared = _Questions()
    return _shared


def dress(dialog: QDialog):
    """Give a window that is about to show its strip (once)."""
    if not titlebar.IS_WINDOWS or dialog.property('dressed') or dialog.isVisible() or isinstance(dialog, QFileDialog):
        return
    dialog.setProperty('dressed', True)
    bar = DialogBar(dialog)
    margins = dialog.contentsMargins()
    dialog.setContentsMargins(margins.left(), margins.top() + titlebar.HEIGHT, margins.right(), margins.bottom())
    if dialog.testAttribute(Qt.WidgetAttribute.WA_Resized):         # its own size was meant without the strip
        dialog.resize(dialog.width(), dialog.height() + titlebar.HEIGHT)
    hint = Qt.WindowType
    dialog.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)
    dialog.setWindowFlags(hint.Dialog | (dialog.windowFlags() & hint.WindowStaysOnTopHint) | hint.ExpandedClientAreaHint
                          | hint.NoTitleBarBackgroundHint | hint.CustomizeWindowHint | hint.WindowSystemMenuHint)
    dialog.installEventFilter(_Watch(dialog, bar))
    bar.place()
    bar.show()
