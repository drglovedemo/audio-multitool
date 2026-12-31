"""The very first question (v.8.42.0): the language, before the main window is built, so the whole app is in it from the start and nothing asks
for a restart. ``app.main`` calls ``ask``; the setup window goes on with the skin once the app is up. The same step stands in the setup window for
Run setup again (``step``)."""
from __future__ import annotations

from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QVBoxLayout, QWidget

from core import language
from core.widgets import Segmented, button, label

from . import texts

WIDTH = 560         # px, as the setup window


def step(chosen: str, done) -> tuple[QWidget, Segmented, QWidget]:
    """(the step, its two choices, its Continue)."""
    widget = QWidget()
    column = QVBoxLayout(widget)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(16)
    column.addWidget(label(texts.LANGUAGE_TITLE, 'title'))
    column.addWidget(label(texts.LANGUAGE_INTRO, 'dim', wrap=True))
    choice = Segmented(list(language.LANGUAGES.items()), chosen)
    choice.setAccessibleName(texts.LANGUAGE_TITLE)
    row = QHBoxLayout()
    row.addWidget(choice)
    row.addStretch()
    column.addLayout(row)
    column.addStretch()
    buttons = QHBoxLayout()
    buttons.addStretch()
    go_on = button(texts.BUTTON_CONTINUE, done, 'primary')
    go_on.setDefault(True)
    buttons.addWidget(go_on)
    column.addLayout(buttons)
    return widget, choice, go_on


class FirstLanguage(QDialog):
    def __init__(self):
        super().__init__()
        self.setProperty('own_heading', True)       # the step says its title itself (app/dialogbar.py)
        self.setMinimumWidth(WIDTH)
        self.setWindowTitle(texts.LANGUAGE_TITLE)
        column = QVBoxLayout(self)
        column.setContentsMargins(20, 18, 20, 18)
        widget, self.choice, self.go_on = step(language.current(), self.accept)
        column.addWidget(widget)


def ask(settings) -> bool:
    """Ask and save the answer. False: closed without one (the computer's language stays, and the next start asks again)."""
    app, window = QApplication.instance(), FirstLanguage()
    quits = app.quitOnLastWindowClosed()
    app.setQuitOnLastWindowClosed(False)            # this window closes before the app's own one is there
    try:
        answered = window.exec() == QDialog.DialogCode.Accepted
    finally:
        app.setQuitOnLastWindowClosed(quits)
    if answered:
        settings.set(language.SETTING, window.choice.value())
    window.deleteLater()
    return answered
