"""Settings → General → Updates (V7.45) and the restart question. Shows ``runner.Updates``; does no work itself."""
from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QMessageBox, QProgressBar, QTextBrowser, QWidget

from core import __version__, shown_version
from core.widgets import SettingRow, button, footer, keep_until_closed, label, set_icon, set_role

from ..activity import tell_reader
from ..parts import StatusLabel, box_icon
from . import releases, runner, texts

NOTES_HEIGHT = 180          # the release notes scroll beyond this
NOTES_MIN_HEIGHT = 48


def open_releases_page():
    QDesktopServices.openUrl(QUrl(releases.RELEASES_PAGE))


class UpdatesBox(SettingRow):
    """Settings → General → Updates (a settings row since redesign step 4): version, Check for updates, and once a newer
    version is found: its notes and Update (Cancel while it runs, Restart now once it is ready) under the row. The
    source version only says it is updated with git."""

    def __init__(self, updates: runner.Updates, parent=None):
        self.version = label(texts.THIS_VERSION.format(version=shown_version()), 'dim', True)
        self.check_button = button(texts.BUTTON_CHECK, updates.check_now, None, texts.CHECK_TIP, icon='refresh')
        super().__init__(texts.GROUP_TITLE, self.version, self.check_button)
        if parent is not None:
            self.setParent(parent)
        self.updates = updates
        self.status = self.add_note(StatusLabel())
        self.notes = None               # the release notes, made when there are some to show (start-up stays fast)
        self.actions = QWidget()                # Update / Restart now (one at a time), progress, releases page
        actions = QHBoxLayout(self.actions)
        actions.setContentsMargins(0, 0, 0, 0)
        self.update_button = button(texts.BUTTON_UPDATE, self.press_update, 'primary', texts.UPDATE_TIP, icon='install')
        actions.addWidget(self.update_button)
        self.restart_button = button(texts.BUTTON_RESTART, updates.restart_now, 'primary', texts.RESTART_TIP,
                                     icon='refresh')
        actions.addWidget(self.restart_button)
        self.bar = QProgressBar()
        self.bar.setProperty('role', 'thin')
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 100)
        self.bar.setFixedWidth(180)
        actions.addWidget(self.bar)
        self.releases_button = button(texts.BUTTON_RELEASES, open_releases_page, 'ghost', texts.RELEASES_TIP,
                                      icon='external')
        actions.addWidget(self.releases_button)
        actions.addStretch()
        self.add_below(self.actions)
        self._shown_notes = None
        updates.changed.connect(self.refresh)
        self.refresh()

    def press_update(self):
        if self.updates.state == runner.RUNNING:
            self.updates.cancel()
        else:
            self.updates.start_update()

    def refresh(self):
        """Every part's text and visibility from the updates' state (only ever called once the box has a parent,
        or before it is shown: a widget shown without a parent becomes a window of its own)."""
        updates = self.updates
        if not updates.supported:
            self.status.setText(texts.SOURCE_COPY if updates.copy is None else texts.NO_DOWNLOADS_HERE)
            for widget in (self.check_button, self.update_button, self.restart_button, self.bar, self.releases_button,
                           self.actions):
                widget.setVisible(False)
            return
        state, release = updates.state, updates.release
        running = state == runner.RUNNING
        job = updates.job
        if running and job is not None:
            self.status.setText(job.message or texts.STEP_CONNECTING)
            set_role(self.status, 'dim')
            if job.progress is None:
                self.bar.setRange(0, 0)
            else:
                self.bar.setRange(0, 100)
                self.bar.setValue(int(job.progress))
        else:
            self.status.setText(updates.message)
            set_role(self.status, updates.message_role)
        self.status.setAccessibleName(self.status.text())
        self.check_button.setVisible(True)
        self.check_button.setEnabled(state not in (runner.CHECKING, runner.RUNNING))
        offer = release is not None and state in (runner.AVAILABLE, runner.RUNNING, runner.FAILED, runner.READY)
        if offer and release.notes and self.notes is None:
            self.notes = QTextBrowser()
            self.notes.setOpenExternalLinks(True)
            self.notes.setFixedHeight(NOTES_MIN_HEIGHT)
            self.notes.document().documentLayout().documentSizeChanged.connect(self._fit_notes)
            self.add_below(self.notes, at=0)          # above Update / Restart now
        if self.notes is not None:
            self.notes.setVisible(offer and bool(release.notes))
        if offer and release.notes and self._shown_notes != release.notes:
            self._shown_notes = release.notes
            self.notes.setMarkdown(release.notes)
            self.notes.setAccessibleName(texts.NOTES_NAME.format(version=release.version))
        can_update = offer and state != runner.READY and not updates.blocked
        self.update_button.setVisible(can_update)
        self.update_button.setText(texts.BUTTON_CANCEL if running else texts.BUTTON_UPDATE)
        role = None if running else 'primary'           # Cancel is no page's main button
        if self.update_button.property('role') != role:
            set_role(self.update_button, role)
        set_icon(self.update_button, 'close' if running else 'install')
        self.update_button.setAccessibleName(texts.CANCEL_NAME if running else
                                             texts.UPDATE_NAME.format(version=release.version if release else ''))
        self.restart_button.setVisible(state == runner.READY)
        self.bar.setVisible(running)
        self.releases_button.setVisible(updates.blocked)
        self.actions.setVisible(can_update or state == runner.READY or running or updates.blocked)

    def _fit_notes(self, size):
        """As tall as the notes need, up to ``NOTES_HEIGHT`` (then they scroll)."""
        wanted = int(size.height()) + 2 * self.notes.frameWidth() + 2
        self.notes.setFixedHeight(max(NOTES_MIN_HEIGHT, min(NOTES_HEIGHT, wanted)))


def choice(settings, key: str, choices: dict, shown: str, name: str) -> QComboBox:
    """A drop-down for one of the two settings; saved at once."""
    box = QComboBox()
    for value, words in choices.items():
        box.addItem(words, value)
    box.setCurrentIndex(box.findData(shown))
    box.setAccessibleName(name)
    box.currentIndexChanged.connect(lambda: settings.set(key, box.currentData()))
    return box


def setting_rows(updates: runner.Updates) -> list[SettingRow]:
    """How often the app looks for updates and what it does then (v.8.34.0). None for a copy that cannot update itself."""
    if not updates.supported:
        return []
    settings = updates.ctx.settings
    every = choice(settings, runner.EVERY_KEY, texts.EVERY_CHOICES, updates.every, texts.EVERY)
    then = choice(settings, runner.THEN_KEY, texts.THEN_CHOICES, updates.then, texts.THEN)
    return [SettingRow(texts.EVERY, texts.EVERY_NOTE, every, buddy=every), SettingRow(texts.THEN, texts.THEN_NOTE, then, buddy=then)]


class RestartStrip(QWidget):
    """The restart question for an update made ready in the background (v.8.34.0): a strip above the bottom bar. It takes no
    focus, covers nothing and waits for as long as it likes; Later puts it away."""

    def __init__(self, updates: runner.Updates):
        super().__init__()
        self.updates = updates
        strip, inner = footer()
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(strip)
        line = QHBoxLayout()
        line.setSpacing(8)
        self.words = label('', wrap=True)
        line.addWidget(self.words, 1)
        self.later_button = button(texts.BUTTON_LATER, self.hide, None, texts.LATER_TIP)
        line.addWidget(self.later_button)
        self.restart_button = button(texts.BUTTON_RESTART, updates.restart_now, 'primary', texts.RESTART_TIP, icon='refresh')
        line.addWidget(self.restart_button)
        inner.addLayout(line)
        updates.changed.connect(self._changed)

    def ask(self):
        self.words.setText(texts.STRIP_READY.format(version=self.updates.prepared.release.version))
        self.show()
        tell_reader(self.words, self.words.text())

    def _changed(self):
        if self.updates.state not in (runner.READY, runner.CHECKING):       # a newer one was found meanwhile
            self.hide()


def ask_restart(parent, updates: runner.Updates) -> QMessageBox:
    """"Restart to finish the update?" It does not wait (the window keeps working); Later leaves Restart now in
    Settings → General → Updates."""
    version = updates.prepared.release.version if updates.prepared else ''
    box = QMessageBox(QMessageBox.Icon.Question, texts.RESTART_TITLE,
                      texts.RESTART_QUESTION.format(version=version, old=__version__), parent=parent)
    restart = box.addButton(texts.BUTTON_RESTART, QMessageBox.ButtonRole.AcceptRole)
    box.addButton(texts.BUTTON_LATER, QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(restart)
    box_icon(box, 'refresh')
    box.buttonClicked.connect(lambda clicked: updates.restart_now() if clicked is restart else None)
    keep_until_closed(box)
    box.open()
    return box
