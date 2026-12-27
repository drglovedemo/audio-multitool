"""The tray icon (V7.05): the app keeps running there when the window is closed with "Close button keeps the app
running in the tray" on (Settings), or when it was started hidden at sign-in (``app.autostart``). Clicking the icon
shows the window; its menu has Show, Mini player (V7.55) and Quit. Windows: the notification area; Mac: the menu bar."""
from __future__ import annotations

from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from core import theme
from core.theme import app_icon

from . import texts

SETTING = 'close_to_tray'           # settings.json: True = the close button hides the window to the tray


def available() -> bool:
    """False where the desktop has no tray (some Linux desktops, the hidden test display)."""
    return QSystemTrayIcon.isSystemTrayAvailable()


class Tray:
    """The icon and its menu. ``window`` needs ``bring_forward()`` and ``quit_app()``."""

    def __init__(self, window):
        self.window = window
        self.icon = QSystemTrayIcon(app_icon(), window)
        self.icon.setToolTip('Audio Multitool')
        self.menu = QMenu(window)
        show = self.menu.addAction(texts.TRAY_SHOW, window.bring_forward)
        self.menu.setDefaultAction(show)        # in bold, like a Windows tray menu's main entry (v.8.5.0; a look only)
        entry = getattr(window, 'mini_player_entry', lambda: None)()
        if entry is not None:                               # the mini player (V7.55), when the Player loaded
            self.menu.addAction(*entry)
        self.menu.addSeparator()
        self.menu.addAction(texts.TRAY_QUIT, window.quit_app)
        self.icon.setContextMenu(self.menu)
        theme.bind(self.menu, lambda: self.icon.setIcon(app_icon()))     # the logo follows the skin
        self.icon.activated.connect(self._activated)
        self.icon.show()
        QApplication.instance().setQuitOnLastWindowClosed(False)     # a hidden window must not end the app

    def _activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.window.bring_forward()

    def remove(self):
        self.icon.hide()
        self.icon.deleteLater()
        self.menu.deleteLater()
        QApplication.instance().setQuitOnLastWindowClosed(True)
