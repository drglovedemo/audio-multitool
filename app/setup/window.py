"""The setup window (V7.3): one row per program group (found, missing, or installing), Install / Cancel / Try again,
Install all and Continue. It opens a moment after the main window whenever a needed program is missing
(``MainWindow.offer_setup``), and from Settings → Programs → Run setup again. It does not wait for an answer: the
app stays usable, and installs keep running in Activity when it is closed. Texts: ``app.setup.texts``.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QGridLayout, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from core import programs
from core.jobs import CANCELLED, DONE, FAILED, Job
from core.widgets import button, label, set_role

from . import runner, sources, texts


class _Row:
    """The widgets of one program group: name, what it is for and where it comes from, its status (a message gets the
    whole width) and a progress bar under each other; the button on the right."""

    def __init__(self, unit: str, grid: QGridLayout, row: int, window: 'SetupWindow'):
        self.unit = unit
        recipe = sources.recipe(unit)
        column = QVBoxLayout()
        column.setSpacing(3)
        self.name = label(texts.UNIT_NAMES[unit])
        column.addWidget(self.name)
        detail = (texts.FROM.format(purpose=texts.PURPOSE[unit], publisher=recipe.publisher) if recipe
                  else texts.PURPOSE[unit])
        self.detail = label(detail, 'dim', wrap=True)
        column.addWidget(self.detail)
        self.status = label('', None, wrap=True)
        column.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.setProperty('role', 'thin')
        self.bar.setTextVisible(False)
        self.bar.setAccessibleName(f'{texts.UNIT_NAMES[unit]} progress')
        column.addWidget(self.bar)
        self.bar.setVisible(False)
        grid.addLayout(column, row, 0)
        self.action = button(texts.BUTTON_INSTALL, lambda _=False: window.press(unit))
        grid.addWidget(self.action, row, 1, Qt.AlignmentFlag.AlignTop)

    def say(self, text: str, role: str | None, tip: str = ''):
        self.status.setText(text)
        self.status.setToolTip(tip)
        set_role(self.status, role)

    def offer(self, text: str | None):
        """Show the row's button with this text (Install, Try again, Cancel), or hide it (None)."""
        self.action.setVisible(text is not None)
        if text is not None:
            self.action.setText(text)
            name = texts.CANCEL_NAME if text == texts.BUTTON_CANCEL else texts.INSTALL_NAME
            self.action.setAccessibleName(name.format(unit=texts.UNIT_NAMES[self.unit]))

    def show_job(self, job: Job):
        self.say(job.message or texts.STATUS_WAITING, None)
        if job.progress is None:
            self.bar.setRange(0, 0)              # busy, no percentage
        else:
            self.bar.setRange(0, 100)
            self.bar.setValue(int(job.progress))
        self.bar.setVisible(True)


class SetupWindow(QDialog):
    def __init__(self, installs: runner.Installs, parent: QWidget | None = None):
        super().__init__(parent)
        self.installs = installs
        self.setWindowTitle(texts.WINDOW_TITLE)
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(20)
        layout.addWidget(label(texts.INTRO, 'dim', wrap=True))
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(18)
        grid.setColumnStretch(0, 1)
        self.rows = {unit: _Row(unit, grid, index, self) for index, unit in enumerate(sources.UNITS)}
        layout.addLayout(grid)
        self.summary = label(texts.ALL_READY, 'ok')
        layout.addWidget(self.summary)
        self.summary.setVisible(False)
        layout.addStretch()
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.install_all = button(texts.BUTTON_INSTALL_ALL, self.start_all, 'primary')
        buttons.addWidget(self.install_all)
        self.done_button = button(texts.BUTTON_CONTINUE, self.close, None, texts.CONTINUE_TIP)
        buttons.addWidget(self.done_button)
        layout.addLayout(buttons)
        self._sized = False
        installs.changed.connect(self.refresh)
        installs.progress.connect(self.show_progress)
        self.refresh()

    def fit(self, exactly: bool = False):
        """As tall as the texts need at the current width (Qt would size wrapped texts for a narrower window and
        spread the rest between the rows). Only grows afterwards, so a size the user chose is kept."""
        self.ensurePolished()                     # the style sheet's fonts first: they decide where texts wrap
        self.layout().activate()
        needed = self.layout().totalHeightForWidth(self.width())
        if exactly or self.height() < needed:
            self.resize(self.width(), needed)

    def showEvent(self, event):
        super().showEvent(event)
        self.fit(exactly=not self._sized)
        self._sized = True

    def press(self, unit: str):
        if self.installs.running(unit):
            self.installs.cancel(unit)
        else:
            self.installs.start(unit)

    def start_all(self):
        for unit in self.installable():
            self.installs.start(unit)

    def installable(self) -> list[str]:
        """Groups with a missing program that this computer can install and that are not being installed."""
        return [unit for unit in sources.UNITS if runner.can_install(unit) and not self.installs.running(unit)
                and runner.missing_programs(unit)]

    def refresh(self):
        """Look at every program again (after an install started or ended, or when the window is opened)."""
        everything_found = True
        for unit, row in self.rows.items():
            job = self.installs.job(unit)
            missing = runner.missing_programs(unit)
            everything_found = everything_found and not missing
            if job is not None and job.active:
                row.show_job(job)
                row.offer(texts.BUTTON_CANCEL)
                continue
            row.bar.setVisible(False)
            if not missing:
                found = '\n'.join(f'{name}: {programs.find(name)}' for name in sources.UNITS[unit])
                row.say(texts.STATUS_INSTALLED if job is not None and job.state == DONE else texts.STATUS_FOUND,
                        'ok', found)
                row.offer(None)
            elif not runner.can_install(unit):
                row.say(texts.STATUS_MISSING_MANUAL.format(manual=sources.manual(unit)), 'error')
                row.offer(None)
            elif job is not None and job.state == FAILED:
                row.say(job.error, 'error')
                row.offer(texts.BUTTON_TRY_AGAIN)
            else:
                cancelled = job is not None and job.state == CANCELLED
                row.say(texts.STATUS_CANCELLED if cancelled else texts.STATUS_MISSING, 'dim' if cancelled else 'error')
                row.offer(texts.BUTTON_INSTALL)
        waiting = self.installable()
        self.install_all.setVisible(len(waiting) >= 2)
        self.summary.setVisible(everything_found)
        set_role(self.done_button, None if waiting else 'primary')
        (self.install_all if len(waiting) >= 2 else self.done_button).setDefault(True)
        if self._sized:
            self.fit()

    def show_progress(self):
        """A running install moved on: only its row changes (nothing is looked up)."""
        for unit, row in self.rows.items():
            job = self.installs.job(unit)
            if job is not None and job.active:
                row.show_job(job)
