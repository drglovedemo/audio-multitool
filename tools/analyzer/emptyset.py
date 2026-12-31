"""The DJ sets page before there is a set (v.8.42.0): what a set is in three steps, and the one thing to press."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from core import icons, theme
from core.widgets import label

from . import texts

STEP_WIDTH = 168            # px: three of them fit the smallest window also with a Mac's wide letters
ICONS = ('plus', 'sort', 'save')


class EmptySet(QWidget):
    def __init__(self, keys, more):
        """``keys``: the buttons under the steps, the main one first; ``more``: quieter ones, in a line of their own."""
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(20, 8, 20, 24)
        column.setSpacing(24)
        column.addStretch(2)
        self.title = label(texts.EMPTY_TITLE, 'title', wrap=True)
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        column.addWidget(self.title)
        steps = QHBoxLayout()
        steps.setSpacing(24)
        steps.addStretch()
        for icon, (name, words) in zip(ICONS, zip(texts.EMPTY_STEPS, texts.EMPTY_STEPS_MORE)):
            step = QVBoxLayout()
            step.setSpacing(6)
            sign = QLabel()
            sign.setFixedSize(QSize(26, 26))
            theme.bind(sign, lambda sign=sign, icon=icon: sign.setPixmap(icons.line_icon(icon, theme.PALETTE['text'], 26)))
            step.addWidget(sign)
            for text, role in ((name, 'strong'), (words, 'dim')):
                line = label(text, role, wrap=True)
                line.setFixedWidth(STEP_WIDTH)
                step.addWidget(line)
            step.addStretch()
            steps.addLayout(step)
        steps.addStretch()
        column.addLayout(steps)
        under = QVBoxLayout()
        under.setSpacing(8)
        for line in (keys, more):
            foot = QHBoxLayout()
            foot.setSpacing(8)
            foot.addStretch()
            for key in line:
                foot.addWidget(key)
            foot.addStretch()
            under.addLayout(foot)
        column.addLayout(under)
        column.addStretch(3)

    def show_again(self, again: bool):
        """Not everybody makes their first one."""
        self.title.setText(texts.EMPTY_TITLE_AGAIN if again else texts.EMPTY_TITLE)
