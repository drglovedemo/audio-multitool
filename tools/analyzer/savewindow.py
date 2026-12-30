""""Save set…" (v.8.27.0): the window that says what the folder of a DJ set will hold, with the few choices there are."""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLineEdit, QVBoxLayout

from core import safety
from core.flow import FlowRow
from core.widgets import Segmented, button, label

from . import logic, setsave, tagging, texts


def size_words(count: int) -> str:
    megabytes = count / (1024 * 1024)
    return f'{megabytes / 1024:.1f} GB' if megabytes >= 1000 else f'{max(1, round(megabytes))} MB'


class SaveWindow(QDialog):
    """Accepted: ``plan.items``, ``name`` and ``key_style`` say what to do."""

    def __init__(self, parent, songs, aside: int, root, name: str = ''):
        super().__init__(parent)
        self.songs, self.aside, self.root = songs, aside, root
        self.setWindowTitle(texts.SAVESET_TITLE)
        self.setMinimumWidth(540)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        self.summary = label('', 'section', wrap=True)
        layout.addWidget(self.summary)
        layout.addWidget(label(texts.SAVESET_WHAT, 'dim', wrap=True))

        row = QHBoxLayout()
        row.setSpacing(8)
        words = label(texts.SAVESET_NAME, 'dim')
        self.name_box = QLineEdit(name or texts.SETSAVE_NAME.format(date=date.today().isoformat()))
        self.name_box.setMaxLength(120)
        self.name_box.selectAll()
        self.name_box.textChanged.connect(self._update)
        words.setBuddy(self.name_box)
        row.addWidget(words)
        row.addWidget(self.name_box, 1)
        layout.addLayout(row)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(label(texts.SAVESET_KEYS, 'dim'))
        self.style_box = Segmented(list(tagging.KEY_STYLES.items()), logic.options()['key_style'])
        self.style_box.setAccessibleName(texts.SAVESET_KEYS)
        self.style_box.setToolTip(texts.SAVESET_KEYS_TIP)
        row.addWidget(self.style_box)
        row.addStretch()
        layout.addLayout(row)

        self.mp3 = QCheckBox()
        self.mp3.setToolTip(texts.SAVESET_MP3_TIP)
        self.mp3.setChecked(True)
        self.mp3.toggled.connect(self._update)
        layout.addWidget(self.mp3)
        self.problems = label('', 'warning', wrap=True)
        layout.addWidget(self.problems)
        layout.addWidget(label(texts.SAVESET_WHERE.format(folder=safety.DJ_SETS), 'dim', wrap=True))
        layout.addStretch()

        foot = FlowRow(spacing=6, align='right')
        foot.addWidget(button(texts.CANCEL, self.reject, 'ghost'))
        self.save_button = button(texts.SAVESET_DO, self.accept, 'primary', icon='save')
        self.save_button.setDefault(True)
        foot.addWidget(self.save_button)
        layout.addLayout(foot)
        self._update()
        self.name_box.setFocus(Qt.FocusReason.OtherFocusReason)

    @property
    def name(self) -> str:
        return self.name_box.text().strip()

    @property
    def key_style(self) -> str:
        return self.style_box.value()

    def _update(self, *_):
        plan = self.plan = setsave.plan(self.songs, to_mp3=self.mp3.isChecked(), root=self.root)
        self.summary.setText(texts.SAVESET_SUMMARY.format(count=len(plan.items), size=size_words(plan.bytes)))
        self.mp3.setText(texts.SAVESET_MP3.format(count=plan.unusual))
        self.mp3.setVisible(bool(plan.unusual))
        problems = []
        if plan.missing:
            problems.append(texts.SAVESET_MISSING.format(count=len(plan.missing), name=plan.missing[0].name))
        if self.aside:
            problems.append(texts.SAVESET_ASIDE.format(count=self.aside))
        if not plan.fits:
            problems.append(texts.SAVESET_FULL.format(size=size_words(plan.bytes), free=size_words(plan.free)))
        self.problems.setText(' '.join(problems))
        self.problems.setVisible(bool(problems))
        self.save_button.setEnabled(bool(plan.items) and plan.fits and bool(self.name))
