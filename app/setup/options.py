"""The setup's options step (v.8.18.0): the switches of Settings that many people want and that start switched off, so
nobody has to find them there.

Nothing is decided here: every switch is a copy of the one in Settings (``SettingsPage``), and Continue sets that one, which
does the work. Until then nothing changes, so closing the window changes nothing. The Start menu's switch starts on the first
time (the owner's choice); all others show how things are. The visualizer (v.8.39.0) is a drop-down in Settings: its switch here is only
on or off, and on brings back the shape chosen there. Open audio files (a button in Settings) is a switch here since v.8.42.0; Windows' own page, where
the person chooses, opens when setup is over (``opens_audio``)."""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QHBoxLayout, QToolTip, QVBoxLayout, QWidget

from core import motion, system
from core.widgets import SettingGroup, SettingRow, Switch, button, label, set_icon, set_role

from .. import startmenu
from .. import texts as app_texts
from ..moving import texts as moving_texts
from ..moving.mover import MOVE_THEN, SAID_KEY, named
from ..openwith import standard
from ..parts import StatusLabel
from . import texts


class OptionsStep(QWidget):
    def __init__(self, page, go_on):
        super().__init__()
        self.page, self.go_on = page, go_on
        self.switches: dict[Switch, tuple[Switch, StatusLabel]] = {}   # here -> in Settings, and what went wrong here
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(16)
        column.addWidget(label(texts.OPTIONS_TITLE, 'title'))
        column.addWidget(label(texts.OPTIONS_INTRO, 'dim', wrap=True))
        self.group = SettingGroup('')
        self.group.heading.setVisible(False)
        column.addWidget(self.group)
        first = not page.ctx.settings.get(startmenu.OFFERED)
        self.move = None                    # the app moves itself to Programs (app/moving, v.8.42.0): on for a new copy that just landed somewhere
        if page.mover.offered:
            self.move = Switch(checked=bool(first and page.mover.usual))
            self.move.setAccessibleName(named(texts.MOVE))
            row = self.group.add(SettingRow(named(texts.MOVE), named(texts.MOVE_NOTE), self.move))
            self.move_said = row.add_note(StatusLabel())
            self.move_said.setVisible(False)
        if system.IS_WINDOWS:
            self.start_menu = self._add(page.start_menu, app_texts.START_MENU)
            if first:
                self.start_menu.setChecked(True)
        self.close_to_tray = self._add(page.close_to_tray, app_texts.TRAY, texts.TRAY_NOTE)
        if system.IS_WINDOWS:
            self.start_with_windows = self._add(page.start_with_windows, app_texts.START_WITH_WINDOWS)
            self.right_click = self._add(page.right_click, texts.RIGHT_CLICK, texts.RIGHT_CLICK_NOTE)
        self.reopen_list = self._add(page.reopen_list, app_texts.REOPEN_LIST)
        self.visualizer = Switch(checked=page.visualizer.on())
        self.visualizer.setAccessibleName(app_texts.VISUALIZER)
        words = texts.VISUALIZER_WHERE.format(layout=app_texts.LAYOUT_CHOICES['side'])
        self.where = button('', self._say_where, 'icon', words)     # the tooltip, also on a click
        set_icon(self.where, 'info')
        self.where.setAccessibleName(words)
        self.group.add(SettingRow(app_texts.VISUALIZER, '' if motion.enabled() else app_texts.VISUALIZER_NOTE, self.where, self.visualizer))
        self.save_originals = self._add(page.save_originals, app_texts.SAVE_ORIGINALS, texts.SAVE_ORIGINALS_NOTE)
        self.opens_audio = False                # its switch was turned on: Windows' own page follows when setup is over
        if system.IS_WINDOWS or system.IS_MAC:
            self.open_with_was = page.open_with_state == 'on'
            self.open_with = Switch(checked=self.open_with_was)
            self.open_with.setAccessibleName(app_texts.OPEN_WITH)
            now = page.open_with_now
            note = standard.sentence(now) if now and now.ours else texts.OPEN_WITH_NOTE if system.IS_WINDOWS else app_texts.OPEN_WITH_MAC_ABOUT
            self.group.add(SettingRow(app_texts.OPEN_WITH, note, self.open_with))
        self.group.line_up()
        column.addStretch()
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.continue_button = button(texts.BUTTON_CONTINUE, self.apply, 'primary')
        buttons.addWidget(self.continue_button)
        column.addLayout(buttons)

    def _add(self, original: Switch, title: str, note: str = '') -> Switch:
        switch = Switch(checked=original.isChecked())
        switch.setAccessibleName(title)
        switch.setEnabled(original.isEnabled())
        row = self.group.add(SettingRow(title, note, switch))
        problem = StatusLabel()
        row.add_note(problem).setVisible(False)
        self.switches[switch] = original, problem
        return switch

    def _say_where(self):
        QToolTip.showText(self.where.mapToGlobal(QPoint(0, self.where.height())), self.where.toolTip(), self.where)

    def apply(self):
        """Continue: what differs from Settings is set there. If something fails it is said here, once; Continue then goes on."""
        failed = False
        for switch, (original, problem) in self.switches.items():
            if switch.isChecked() == original.isChecked():
                continue
            original.setChecked(switch.isChecked())
            wrong = self.page.option_problem(original)
            problem.setText(wrong)
            set_role(problem, 'error')
            problem.setVisible(bool(wrong))
            failed = failed or bool(wrong)
        if self.visualizer.isChecked() != self.page.visualizer.on():
            self.page.visualizer.set_on(self.visualizer.isChecked())
        self.page.ctx.settings.set(startmenu.OFFERED, True)
        if failed:
            self.window().fit()
            return
        if self.page.mover.offered:
            self.page.ctx.settings.set(SAID_KEY, True)      # asked here: the window does not ask again
        opens = hasattr(self, 'open_with') and self.open_with.isChecked() != self.open_with_was
        if opens and not self.open_with.isChecked() and system.IS_WINDOWS:      # (a Mac has nothing to take back)
            self.page.remove_open_with()
        if self.move is not None and self.move.isChecked():
            self._move(opens and self.open_with.isChecked())
            return
        if opens:
            self.opens_audio = self.open_with.isChecked()
            if self.opens_audio:
                self.page.set_up_open_with(choose=False)
        self.go_on()

    # ----- moving: what was switched on above follows the app there; the new copy goes on after this step -----
    def _move(self, opens_audio: bool):
        self._busy(True)
        mover = self.page.mover
        mover.changed.connect(self._moving)
        mover.failed.connect(self._failed)
        self._say(moving_texts.STEP_COPYING)
        mover.start({'setup': True, MOVE_THEN: opens_audio})

    def _moving(self):
        job = self.page.mover.job
        if job is not None and job.message:
            self._say(job.message)

    def _failed(self, why: str):
        mover = self.page.mover
        mover.changed.disconnect(self._moving)
        mover.failed.disconnect(self._failed)
        self._busy(False)
        self.stays(why)

    def stays(self, why: str):
        """It could not be moved: said once, and the next Continue goes on without it."""
        if self.move is None:
            return
        self.move.setChecked(False)
        self._say(moving_texts.STAYS.format(reason=why) if why else '', 'error')

    def _say(self, words: str, role: str = 'dim'):
        self.move_said.setText(words)
        set_role(self.move_said, role)
        self.move_said.setVisible(bool(words))
        if self.window() is not self:
            self.window().fit()

    def _busy(self, busy: bool):
        self.group.setEnabled(not busy)
        self.continue_button.setEnabled(not busy)
