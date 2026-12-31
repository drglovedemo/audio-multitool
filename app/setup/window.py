"""The setup window (V7.3): one row per program group (found, missing, or installing), Install / Cancel / Try again,
Install all and Continue. It opens a moment after the main window whenever a needed program is missing
(``MainWindow.offer_setup``), and from Settings → Advanced → Run setup again. It does not wait for an answer: the
app stays usable, and installs keep running in Activity when it is closed. Texts: ``app.setup.texts``.

v.8.4.0: its first step is the language (on the first start, even when every program is found, and with Run setup
again): two choices, each written in its own language, the computer's language picked to begin with. The choice is
saved and the rest of setup shows in it at once. v.8.9.0: the second step is the skin; choosing one changes the whole
app behind the window at once, and light or dark too (v.8.24.0). v.8.24.0: the third is the button layout
(``layoutstep.py``). v.8.18.0: then the options (``options.py``). The main window keeps the language it was built in until a restart:
when they differ, the programs step says so and offers Restart now. v.8.42.0: never on the first start, where the language is asked before the
main window is built (``firstlanguage.py``) and this window begins with the skin.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from core import fonts, language, programs
from core.jobs import CANCELLED, DONE, FAILED, Job
from core.skinpicker import SkinPicker
from core.widgets import Segmented, button, label, set_icon, set_role

from .. import texts as app_texts
from ..parts import StatusLabel, set_problem
from ..moving.mover import MOVE_THEN
from . import firstlanguage, runner, sources, texts
from .layoutstep import LayoutStep
from .options import OptionsStep


class _Row:
    """The widgets of one program group: name, what it is for and where it comes from, its status (a message gets the
    whole width) and a progress bar under each other; the button on the right. v.8.5.0: one row of a panel like a
    Settings group (``frame``), tinted like the error block while its programs are missing."""

    def __init__(self, unit: str, group: QVBoxLayout, window: 'SetupWindow'):
        self.unit = unit
        recipe = sources.recipe(unit)
        self.frame = QFrame()
        self.frame.setObjectName('SetupRow')
        across = QHBoxLayout(self.frame)
        across.setContentsMargins(16, 12, 16, 12)
        across.setSpacing(16)
        column = QVBoxLayout()
        column.setSpacing(3)
        self.name = label(texts.UNIT_NAMES[unit], 'strong')
        column.addWidget(self.name)
        detail = (texts.FROM.format(purpose=texts.PURPOSE[unit], publisher=sources.shown(recipe.publisher)) if recipe
                  else texts.PURPOSE[unit])
        self.detail = label(detail, 'dim', wrap=True)
        column.addWidget(self.detail)
        self.status = StatusLabel(role=None, idle=('busy', 'refresh'))
        column.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.setProperty('role', 'thin')
        self.bar.setTextVisible(False)
        self.bar.setAccessibleName(texts.PROGRESS_NAME.format(unit=texts.UNIT_NAMES[unit]))
        column.addWidget(self.bar)
        self.bar.setVisible(False)
        across.addLayout(column, 1)
        self.action = button(texts.BUTTON_INSTALL, lambda _=False: window.press(unit), icon='install')
        across.addWidget(self.action, 0, Qt.AlignmentFlag.AlignTop)
        group.addWidget(self.frame)

    def say(self, text: str, role: str | None, tip: str = ''):
        self.status.setText(text)
        self.status.setToolTip(tip)
        set_role(self.status, role)
        set_problem(self.frame, role == 'error')

    def offer(self, text: str | None):
        """Show the row's button with this text (Install, Try again, Cancel), or hide it (None)."""
        self.action.setVisible(text is not None)
        if text is not None:
            self.action.setText(text)
            set_icon(self.action, {texts.BUTTON_CANCEL: 'close', texts.BUTTON_TRY_AGAIN: 'refresh',
                                   texts.BUTTON_REINSTALL: 'refresh'}.get(text, 'install'))
            name = {texts.BUTTON_CANCEL: texts.CANCEL_NAME,
                    texts.BUTTON_REINSTALL: texts.REINSTALL_NAME}.get(text, texts.INSTALL_NAME)
            self.action.setAccessibleName(name.format(unit=texts.UNIT_NAMES[self.unit]))

    def show_job(self, job: Job):
        self.say(job.message or texts.STATUS_WAITING, 'busy')
        if job.progress is None:
            self.bar.setRange(0, 0)              # busy, no percentage
        else:
            self.bar.setRange(0, 100)
            self.bar.setValue(int(job.progress))
        self.bar.setVisible(True)


class SetupWindow(QDialog):
    language_chosen = Signal(str)       # the language step saved this language (v.8.4.0)
    restart_wanted = Signal()           # Restart now: the main window restarts the app in the new language
    choose_wanted = Signal()            # setup is over: Windows' own page for the audio files (v.8.42.0)
    tour_wanted = Signal()              # Show me around: this window closes and the tour of the app begins

    def __init__(self, installs: runner.Installs, parent: QWidget | None = None, built_language: str | None = None,
                 page=None):
        super().__init__(parent)
        self.page = page                # the Settings page, whose switches the options step offers (None: no such step)
        fonts.load()                    # the app's fonts, also if this window ever opens before the main window
        self.installs = installs
        # The language the main window was built in: a different choice needs a restart to show everywhere.
        self.built_language = built_language or language.current()
        self.setMinimumWidth(560)
        self.setProperty('own_heading', True)       # each step says its title itself (app/dialogbar.py)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        self.language_step: QWidget | None = None
        self.look_step: QWidget | None = None
        self.layout_step: LayoutStep | None = None
        self.options_step: OptionsStep | None = None
        self.programs_step: QWidget | None = None
        self._programs_language = None
        self._sized = False
        self.opens_audio = False        # "Open audio files" was switched on in the options
        self.show_programs()
        installs.changed.connect(self.refresh)
        installs.checked.connect(self.refresh)
        installs.progress.connect(self.show_progress)

    # ----- the steps -----
    def begin(self, language_step: bool = True, look_step: bool = False, goes_on=None):
        """Start with the language (Run setup again), the skin (the first start: ``firstlanguage`` asked for the language already) or the
        programs (a program is missing). ``goes_on``: the app has moved, and setup carries on after the options; or it could not, and says so there."""
        if goes_on is not None and goes_on.why:
            self.show_options()
            self.options_step.stays(goes_on.why)
            if goes_on.then.get(MOVE_THEN) is True and hasattr(self.options_step, 'open_with'):
                self.options_step.open_with.setChecked(True)            # it was chosen, and not done yet
        elif goes_on is not None:
            self.show_programs()
            if goes_on.then.get(MOVE_THEN) is True and self.page is not None:
                self.opens_audio = True
                self.page.set_up_open_with(choose=False)
        elif look_step:
            self.show_look()
        elif language_step:
            self.show_language()
        else:
            self.show_programs()

    def show_language(self):
        if self.language_step is not None:
            self._drop(self.language_step)
        self._drop_look()
        self._drop_layout()
        self._drop_options()
        chosen = language.saved(self.installs.ctx.settings) or language.current()
        self.language_step, self.language_choice, self.language_continue = firstlanguage.step(chosen, self.choose_language)
        self.layout().addWidget(self.language_step)
        if self.programs_step is not None:
            self.programs_step.setVisible(False)
            self._defaults_off()
        self.language_continue.setDefault(True)
        self.setWindowTitle(texts.LANGUAGE_TITLE)
        self._resize_to_step()

    def choose_language(self):
        """Save the chosen language, use it from here on (the rest of setup, new messages) and go on to the skin."""
        code = self.language_choice.value()
        self.installs.ctx.settings.set(language.SETTING, code)
        if code != language.current():
            language.use(code)
        self.language_chosen.emit(code)
        self.show_look()

    def show_look(self):
        """The skins; the one chosen is saved and shown at once, on this window too."""
        if self.language_step is not None:
            self._drop(self.language_step)
            self.language_step = None
        self._drop_look()
        self.look_step = step = QWidget()
        column = QVBoxLayout(step)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(16)
        column.addWidget(label(texts.LOOK_TITLE, 'title'))
        column.addWidget(label(texts.LOOK_INTRO, 'dim', wrap=True))
        self.skins = SkinPicker(self.installs.ctx.settings)
        self.skins.changed.connect(self.fit)    # another font may need more height
        column.addWidget(self.skins)
        if self.page is not None:               # light or dark, through Settings' own drop-down
            modes = QHBoxLayout()
            modes.addWidget(label(app_texts.APPEARANCE))
            modes.addStretch()
            box = self.page.appearance
            self.modes = Segmented(list(app_texts.APPEARANCE_CHOICES.items()), box.currentData())
            self.modes.setAccessibleName(app_texts.APPEARANCE)
            self.modes.group.buttonClicked.connect(lambda _button: box.setCurrentIndex(box.findData(self.modes.value())))
            modes.addWidget(self.modes)
            column.addLayout(modes)
        column.addStretch()
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.look_continue = button(texts.BUTTON_CONTINUE, self.show_layout, 'primary')
        buttons.addWidget(self.look_continue)
        column.addLayout(buttons)
        self.layout().addWidget(step)
        step.setVisible(True)                   # counted now when the window takes its new height
        self.programs_step.setVisible(False)
        self._defaults_off()
        self.look_continue.setDefault(True)
        self.setWindowTitle(texts.LOOK_TITLE)
        self._resize_to_step()

    def _drop_look(self):
        if self.look_step is not None:
            self._drop(self.look_step)
            self.look_step = None

    def show_layout(self):
        """Where the buttons stand, and the rows of the Player's list (v.8.24.0)."""
        if self.page is None:
            self.show_programs()
            return
        self._drop_look()
        self._drop_layout()
        self._drop_options()
        self.layout_step = LayoutStep(self.page, self.show_options)
        self.layout().addWidget(self.layout_step)
        self.layout_step.setVisible(True)
        self.programs_step.setVisible(False)
        self._defaults_off()
        self.layout_step.continue_button.setDefault(True)
        self.setWindowTitle(texts.LAYOUT_TITLE)
        self._resize_to_step()

    def _drop_layout(self):
        if self.layout_step is not None:
            self._drop(self.layout_step)
            self.layout_step = None

    def show_options(self):
        """The options of Settings → Windows that many people want (v.8.18.0)."""
        if self.page is None:
            self.show_programs()
            return
        self._drop_look()
        self._drop_layout()
        self._drop_options()
        self.options_step = OptionsStep(self.page, self.show_programs)
        self.layout().addWidget(self.options_step)
        self.options_step.setVisible(True)
        self.programs_step.setVisible(False)
        self._defaults_off()
        self.options_step.continue_button.setDefault(True)
        self.setWindowTitle(texts.OPTIONS_TITLE)
        self._resize_to_step()

    def _drop_options(self):
        if self.options_step is not None:
            self.opens_audio = self.opens_audio or self.options_step.opens_audio
            self._drop(self.options_step)
            self.options_step = None

    def show_programs(self):
        """The programs step, made again when the language changed since it was made (its texts are in the old one)."""
        if self.programs_step is None or self._programs_language != language.current():
            if self.programs_step is not None:
                self._drop(self.programs_step)
            self._build_programs()
        if self.language_step is not None:
            self._drop(self.language_step)
            self.language_step = None
        self._drop_look()
        self._drop_layout()
        self._drop_options()
        self.programs_step.setVisible(True)
        self.setWindowTitle(texts.WINDOW_TITLE)
        changed = language.current() != self.built_language
        self.restart_note.setText(app_texts.LANGUAGE_RESTART.format(language=language.LANGUAGES[language.current()]))
        for widget in (self.restart_note, self.restart_button):
            widget.setVisible(changed)
        self.refresh()
        self._resize_to_step()

    def _build_programs(self):
        self._programs_language = language.current()
        self.programs_step = step = QWidget()
        column = QVBoxLayout(step)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(16)
        column.addWidget(label(texts.WINDOW_TITLE, 'title'))
        restart = QHBoxLayout()                 # a new language: the rest of the app shows it after a restart
        self.restart_note = label('', 'warning', wrap=True)
        restart.addWidget(self.restart_note, 1)
        self.restart_button = button(app_texts.BUTTON_RESTART, self.restart_wanted.emit, None, app_texts.RESTART_TIP)
        restart.addWidget(self.restart_button, 0, Qt.AlignmentFlag.AlignTop)
        column.addLayout(restart)
        column.addWidget(label(texts.INTRO, 'dim', wrap=True))
        group = QFrame()                        # the program groups as rows of one panel, like a Settings group
        group.setObjectName('SetupGroup')
        rows = QVBoxLayout(group)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(0)
        self.rows = {unit: _Row(unit, rows, self) for unit in sources.UNITS}
        shown = list(self.rows.values())
        for index, row in enumerate(shown):
            row.frame.setProperty('place', 'first' if index == 0 else 'last' if index == len(shown) - 1 else 'mid')
        column.addWidget(group)
        self.summary = StatusLabel(texts.ALL_READY, 'ok')
        column.addWidget(self.summary)
        column.addStretch()
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.install_all = button(texts.BUTTON_INSTALL_ALL, self.start_all, 'primary')
        buttons.addWidget(self.install_all)
        self.tour_button = None
        if self.page is not None and self.page.ctx.tours is not None:
            self.tour_button = button(texts.BUTTON_TOUR, self.show_around, None, texts.TOUR_TIP)
            buttons.addWidget(self.tour_button)
        self.done_button = button(texts.BUTTON_CONTINUE, self.close, None, texts.CONTINUE_TIP)
        buttons.addWidget(self.done_button)
        column.addLayout(buttons)
        self.layout().addWidget(step)
        # Hidden only once they are in the window (a widget shown without a parent becomes a window: docs/lessons.md)
        for widget in (self.summary, self.restart_note, self.restart_button):
            widget.setVisible(False)

    def closeEvent(self, event):        # noqa: N802 (Qt's name)
        super().closeEvent(event)
        if self.opens_audio:
            self.opens_audio = False
            self.choose_wanted.emit()

    def show_around(self):
        self.close()
        self.tour_wanted.emit()

    def _drop(self, step: QWidget):
        step.setVisible(False)
        self.layout().removeWidget(step)
        step.deleteLater()

    def _defaults_off(self):
        for widget in (self.install_all, self.done_button):
            widget.setDefault(False)

    def _resize_to_step(self):
        if self.isVisible():
            self.fit(exactly=True)
        else:
            self._sized = False             # showEvent fits it

    # ----- size -----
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

    # ----- installing -----
    def press(self, unit: str):
        if self.installs.running(unit):
            self.installs.cancel(unit)
        else:
            self.installs.start(unit)

    def start_all(self):
        for unit in self.installable():
            self.installs.start(unit)

    def installable(self) -> list[str]:
        """Groups with a missing or broken program that this computer can install and that are not being installed."""
        return [unit for unit in sources.UNITS if runner.can_install(unit) and not self.installs.running(unit)
                and self.installs.needed(unit)]

    def refresh(self):
        """Look at every program again (after an install started or ended, or when the window is opened)."""
        everything_found = True
        for unit, row in self.rows.items():
            job = self.installs.job(unit)
            missing = runner.missing_programs(unit)
            broken = not missing and self.installs.needed(unit)     # there, but it does not start (v.8.10.0)
            everything_found = everything_found and not missing and not broken
            if job is not None and job.active:
                row.show_job(job)
                row.offer(texts.BUTTON_CANCEL)
                continue
            row.bar.setVisible(False)
            if not missing and not broken:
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
            elif broken:
                row.say(texts.STATUS_BROKEN, 'error')
                row.offer(texts.BUTTON_REINSTALL)
            else:
                cancelled = job is not None and job.state == CANCELLED
                row.say(texts.STATUS_CANCELLED if cancelled else texts.STATUS_MISSING, 'dim' if cancelled else 'error')
                row.offer(texts.BUTTON_INSTALL)
        waiting = self.installable()
        self.install_all.setVisible(len(waiting) >= 2)
        self.summary.setVisible(everything_found)
        set_role(self.done_button, None if waiting else 'primary')
        if self.language_step is self.look_step is self.options_step is None:      # on those steps their Continue is the default
            (self.install_all if len(waiting) >= 2 else self.done_button).setDefault(True)
        if self._sized and self.programs_step.isVisible():
            self.fit()

    def show_progress(self):
        """A running install moved on: only its row changes (nothing is looked up)."""
        for unit, row in self.rows.items():
            job = self.installs.job(unit)
            if job is not None and job.active:
                began = row.bar.isHidden()              # the bar needs room of its own (v.8.42.0: the line above it was cut off)
                row.show_job(job)
                if began and self._sized and self.programs_step.isVisible():
                    self.fit()
