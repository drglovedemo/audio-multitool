"""Rows of buttons that stay on one line in a narrow window (v.8.10.0): some buttons drop their words and keep their icon,
or say it shorter ("Save all"), before the row has to wrap. The full words are then the first line of the tooltip and
stay the name for screen readers.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QPushButton, QWidget

from core.flow import FlowRow
from core.widgets import set_words


class OneLine(QObject):
    """Keeps ``row`` on one line of ``inside`` (the widget whose width counts, less ``margins``).

    ``steps``: what gives way, first to last; every step is {button: its short words, or '' for the icon alone}. The
    buttons of a step change together, so a group never looks half and half."""

    def __init__(self, row: FlowRow, inside: QWidget, margins: int, steps: list[dict[QPushButton, str]]):
        super().__init__(inside)
        self.row, self.inside, self.margins, self.steps = row, inside, margins, steps
        self.words = {button: button.text() for step in steps for button in step}
        self.tips = {button: button.toolTip() for button in self.words}
        self._fitted = None             # what the last look was for: most calls change nothing
        for button, words in self.words.items():
            button.setAccessibleName(words)
        inside.installEventFilter(self)

    def eventFilter(self, watched, event):      # noqa: N802 (Qt's name)
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.StyleChange, QEvent.Type.FontChange):
            if event.type() not in (QEvent.Type.Resize, QEvent.Type.Show):
                self._fitted = None
            self.fit()
        return False

    def say(self, button: QPushButton, words: str, short: str, tip: str | None = None):
        """New words for one of the buttons; ``fit`` afterwards shows them."""
        self.words[button] = words
        if tip is not None:
            self.tips[button] = tip
        for step in self.steps:
            if button in step:
                step[button] = short
        button.setAccessibleName(words)

    def fit(self):
        """As many full words as there is room for (all of them while the page is not shown: its size means nothing)."""
        room = self.inside.width() - self.margins if self.inside.isVisible() else 1 << 20
        others = [item.widget() for item in map(self.row.itemAt, range(self.row.count())) if item.widget() is not None]
        now = (room, tuple(self.words.values()), tuple(self.tips.values()),
               tuple(tuple(step.values()) for step in self.steps),
               tuple((w.isHidden(), '' if w in self.words else getattr(w, 'text', str)()) for w in others))
        if now == self._fitted:
            return
        self._fitted = now
        for given in range(len(self.steps) + 1):        # how many steps give way
            shown = dict(self.words)
            for step in self.steps[:given]:
                shown.update(step)
            for button, words in shown.items():
                if button.text() != words:
                    set_words(button, words)
            self.row.invalidate()
            if self.row.sizeHint().width() <= room:
                break
        for button, words in shown.items():
            full = self.words[button]
            button.setToolTip(self.tips[button] if words == full else f'{full}\n{self.tips[button]}'.strip())
