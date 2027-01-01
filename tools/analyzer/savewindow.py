""""Save set…" (v.8.27.0): the window that says what will be made of a DJ set, with the few choices there are: a folder with its songs, or (v.9.1.0) one
file with the whole mix."""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QHBoxLayout, QLineEdit, QStackedWidget, QVBoxLayout, QWidget

from core import safety
from core.flow import FlowRow
from core.widgets import Segmented, button, label

from . import logic, mixfile, setsave, tagging, texts

FOLDER, MIX = 'folder', 'mix'
SMALL = 'small'
KIND_NAMES = {'AAC / M4A': 'M4A', 'WAV / PCM': 'WAV', 'ALAC / M4A': 'ALAC (M4A)', 'AIFF / PCM': 'AIFF'}        # the same in every language


def time_words(seconds: float) -> str:
    minutes = max(1, round(seconds / 60))
    return f'{minutes // 60} h {minutes % 60} min' if minutes >= 60 else f'{minutes} min'


def size_words(count: int) -> str:
    megabytes = count / (1024 * 1024)
    return f'{megabytes / 1024:.1f} GB' if megabytes >= 1000 else f'{max(1, round(megabytes))} MB'


class SaveWindow(QDialog):
    """Accepted: ``as_mix`` with ``songs_there``, ``kind`` and ``small``, or ``plan.items`` and ``key_style``; and ``name``."""

    def __init__(self, parent, songs, aside: int, root, name: str = '', whole: bool = False):
        super().__init__(parent)
        self.songs, self.aside, self.root, self.whole = songs, aside, root, whole
        self.setWindowTitle(texts.SAVESET_TITLE)
        self.setMinimumWidth(540)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        kept = logic.options()
        row = QHBoxLayout()
        self.what_box = Segmented(list(texts.SAVESET_AS.items()), kept['save_as'])
        self.what_box.setAccessibleName(texts.SAVESET_TITLE)
        row.addWidget(self.what_box)
        row.addStretch()
        layout.addLayout(row)
        self.summary = label('', 'section', wrap=True)
        layout.addWidget(self.summary)
        self.about = label('', 'dim', wrap=True)
        layout.addWidget(self.about)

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

        self.choices = QStackedWidget()                 # (both are as high as the higher one, so nothing jumps)
        self.choices.addWidget(self._for_folder(kept))
        self.choices.addWidget(self._for_mix(kept))
        layout.addWidget(self.choices)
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
        self.what_box.on_change(self._update)
        self._update()
        self.name_box.setFocus(Qt.FocusReason.OtherFocusReason)

    def _for_folder(self, kept: dict) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(label(texts.SAVESET_KEYS, 'dim'))
        self.style_box = Segmented(list(tagging.KEY_STYLES.items()), kept['key_style'])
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
        layout.addStretch()
        return page

    def _for_mix(self, kept: dict) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.setSpacing(8)
        words = label(texts.MIXFILE_KIND, 'dim')
        self.kind_box = QComboBox()
        for kind in mixfile.kinds():
            self.kind_box.addItem(KIND_NAMES.get(kind, kind), kind)
        self.kind_box.setCurrentIndex(max(0, self.kind_box.findData(kept['mix_kind'])))
        self.kind_box.currentIndexChanged.connect(self._update)
        words.setBuddy(self.kind_box)
        self.size_box = Segmented(list(texts.MIXFILE_SIZES.items()), kept['mix_size'])
        self.size_box.setAccessibleName(texts.MIXFILE_SIZE_NAME)
        self.size_box.on_change(self._update)
        for part in (words, self.kind_box, self.size_box):
            row.addWidget(part)
        row.addStretch()
        layout.addLayout(row)
        layout.addStretch()
        return page

    @property
    def as_mix(self) -> bool:
        return self.what_box.value() == MIX

    @property
    def kind(self) -> str:
        return self.kind_box.currentData()

    @property
    def small(self) -> bool:
        return mixfile.has_sizes(self.kind) and self.size_box.value() == SMALL

    @property
    def songs_there(self) -> list:
        """The songs whose files are there, in order."""
        return [item.song for item in self.plan.items]

    def accept(self):
        logic.save_options(save_as=self.what_box.value(), mix_kind=self.kind, mix_size=self.size_box.value())
        super().accept()

    def showEvent(self, event):
        super().showEvent(event)
        for page in (self.choices.widget(0), self.choices.widget(1)):       # its words are as wide as the skin's letters, known only now
            page.ensurePolished()
        self.setMinimumWidth(max(self.minimumWidth(), self.mp3.sizeHint().width() + 48))

    @property
    def name(self) -> str:
        return self.name_box.text().strip()

    @property
    def key_style(self) -> str:
        return self.style_box.value()

    def _update(self, *_):
        plan = self.plan = setsave.plan(self.songs, to_mp3=self.mp3.isChecked(), root=self.root)
        needed = plan.bytes
        if self.as_mix:
            seconds, needed = mixfile.estimate(self.songs_there, self.kind, self.small, self.whole)
            self.summary.setText(texts.MIXFILE_SUMMARY.format(count=len(plan.items), time=time_words(seconds), size=size_words(needed)))
            needed = mixfile.room(self.kind, needed)
        else:
            self.summary.setText(texts.SAVESET_SUMMARY.format(count=len(plan.items), size=size_words(plan.bytes)))
        fits = plan.free is None or needed + setsave.SPARE < plan.free
        self.about.setText(texts.MIXFILE_WHAT if self.as_mix else texts.SAVESET_WHAT)
        self.choices.setCurrentIndex(int(self.as_mix))
        self.size_box.setVisible(mixfile.has_sizes(self.kind))
        self.save_button.setText(texts.MIXFILE_DO if self.as_mix else texts.SAVESET_DO)
        self.mp3.setText(texts.SAVESET_MP3.format(count=plan.unusual))
        self.mp3.setVisible(bool(plan.unusual))
        problems = []
        if plan.missing:
            problems.append(texts.SAVESET_MISSING.format(count=len(plan.missing), name=plan.missing[0].name))
        if self.aside:
            problems.append(texts.SAVESET_ASIDE.format(count=self.aside))
        if not fits:
            problems.append(texts.SAVESET_FULL.format(size=size_words(needed), free=size_words(plan.free)))
        self.problems.setText(' '.join(problems))
        self.problems.setVisible(bool(problems))
        self.save_button.setEnabled(bool(plan.items) and fits and bool(self.name))
