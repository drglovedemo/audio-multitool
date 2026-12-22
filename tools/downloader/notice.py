"""A quiet line above the Download list that offers something to do; it never does it by itself (v.8.10.0)."""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout

from core.widgets import button, label


class Notice(QFrame):
    """Words, the button that does it, and a quiet one that drops the offer. Hidden until ``say``."""

    def __init__(self, do, do_text: str, do_tip: str, icon: str, drop, drop_text: str, drop_tip: str = ''):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.text = label('', wrap=True)
        row.addWidget(self.text, 1)
        self.do_button = button(do_text, do, None, do_tip, icon=icon)
        row.addWidget(self.do_button)
        self.drop_button = button(drop_text, drop, 'ghost', drop_tip)
        row.addWidget(self.drop_button)
        self.setVisible(False)

    def say(self, words: str, tip: str = ''):
        """Show it with these words ('' hides it)."""
        self.text.setText(words)
        self.text.setToolTip(tip)
        self.setVisible(bool(words))
