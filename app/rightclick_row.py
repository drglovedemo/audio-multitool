"""Settings → Windows → "Right-click menu" (v.8.42.0): one row that opens to a switch for each line Explorer can show (``app/rightclick.py``), All on,
All off, and one to group them. The tools bring their own lines; nothing here knows them."""
from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, Signal

from core import applog
from core.widgets import FoldRow, SettingRow, Switch, button, label, set_role

from . import rightclick, texts
from .parts import StatusLabel


def _show(switch: Switch, on: bool):
    """Only shown, not chosen."""
    with QSignalBlocker(switch):
        switch.setChecked(on)


class RightClickRow(FoldRow):
    changed = Signal()          # after everything that alters how it stands

    def __init__(self, settings, here: bool):
        """``here``: this computer has such a menu (Windows)."""
        self.settings, self._here, self.state = settings, here, 'off'
        self._in_page = False
        self.summary = label('', 'dim')
        self.again = button(texts.RIGHT_CLICK_AGAIN, self.put_right)
        super().__init__(texts.RIGHT_CLICK, texts.RIGHT_CLICK_MORE if rightclick.under_more_options() else '', self.summary, self.again)
        self.note = self.add_note(StatusLabel())
        self.switches: dict[str, Switch] = {}
        for entry in rightclick.entries():
            self.switches[entry.id] = self._line(entry.line.name, lambda on, key=entry.id: self.choose(key, on))
        self.group = self._line(texts.RIGHT_CLICK_GROUP, self.choose_group, texts.RIGHT_CLICK_GROUP_NOTE)
        self.all_on = button(texts.RIGHT_CLICK_ALL_ON, lambda: self._do(rightclick.turn_all_on))
        self.all_off = button(texts.RIGHT_CLICK_ALL_OFF, lambda: self._do(rightclick.turn_off))
        self.all_row = SettingRow('', '', self.all_on, self.all_off, sub=True)
        self.body_layout.insertWidget(0, self.all_row)
        self.read()

    def _line(self, title: str, chosen, note: str = '') -> Switch:
        switch = Switch()
        switch.setAccessibleName(title)
        switch.toggled.connect(chosen)
        self.body_layout.addWidget(SettingRow(title, note, switch, sub=True))
        return switch

    def on(self) -> list[str]:
        return [key for key, switch in self.switches.items() if switch.isChecked()]

    def read(self, problem: str = ''):
        """How things are now: setup, or another copy of the app, may have changed them. ``problem``: what just went wrong."""
        found = {}
        if self._here:
            try:
                found = rightclick.states()
            except OSError as error:
                problem = problem or texts.RIGHT_CLICK_FAILED.format(error=error)
        for key, switch in self.switches.items():
            _show(switch, found.get(key, 'off') != 'off')
        self.state = next((one for one in ('moved', 'on') if one in found.values()), 'off')
        count = len(self.on())
        _show(self.group, rightclick.grouped(count))
        self.all_on.setEnabled(count < len(self.switches))
        self.all_off.setEnabled(count > 0)
        self.summary.setText(texts.RIGHT_CLICK_ON.format(count=count) if count else texts.RIGHT_CLICK_OFF)
        self.note.setText(problem or (texts.RIGHT_CLICK_MOVED if self.state == 'moved' else ''))
        set_role(self.note, 'error' if problem else 'warning')
        if self._in_page:
            self.placed()
        self.changed.emit()

    def placed(self):
        """What only shows when it is needed. Called once the row is in the page (never shown before that: docs/lessons.md)."""
        self._in_page = True
        self.note.setVisible(bool(self.note.text()))
        self.again.setVisible(self.state == 'moved')

    def _do(self, change):
        """``change`` writes for Explorer; then everything is shown as it really is, whether that worked or not."""
        try:
            change()
        except (OSError, RuntimeError) as error:
            applog.write(f'Explorer’s menu could not be changed: {error}')
            self.read(texts.RIGHT_CLICK_FAILED.format(error=error))
            return
        self.read()

    def choose(self, key: str, on: bool):
        self._do(lambda: rightclick.turn_on(entry=key) if on else rightclick.turn_off(entry=key))

    def choose_group(self, on: bool):
        self.settings.set(rightclick.GROUP, on)
        self._do(rightclick.write_again)

    def put_right(self):
        self._do(rightclick.write_again)
