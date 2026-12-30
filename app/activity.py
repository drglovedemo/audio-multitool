"""Bottom bar (what is happening now), the Activity drawer (every job, any tool) and the technical log."""
from __future__ import annotations

import html
from datetime import datetime

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QAccessible, QAccessibleAnnouncementEvent, QColor, QDesktopServices, QGuiApplication, QIcon,
                           QPainter)
from PySide6.QtWidgets import (QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QMenu, QPlainTextEdit,
                               QProgressBar, QPushButton, QSizePolicy, QTabWidget, QToolTip, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from core import applog, icons
from core import jobs as jobs_module
from core import motion, theme
from core import texts as core_texts
from core.columns import Columns
from core.details import add_details_action, add_details_key, job_text, show_details
from core.errors import ToolMissing
from core.settings import config_path
from core.widgets import add_shortcut, button, label, set_role, show_file, tab_focus

from . import texts

def _state(state: str) -> str:
    """A job's state as shown (it is kept in English: ``core.jobs.DONE`` and the others)."""
    return core_texts.JOB_STATES.get(state, state)


ACTIVITY_KEYS = 'Ctrl+J'        # opens and closes Activity anywhere in the window (Cmd+J on a Mac; redesign step 4)
STATE_ICONS = {jobs_module.DONE: ('check', 'ok'), jobs_module.FAILED: ('error', 'danger')}   # a job's state: icon + words


def strip_icon(key: str, colour: str = 'vfd_text') -> QIcon:
    """An icon for a key on the display strip: phosphor (or ``colour``), dim when the key is off."""
    p = theme.PALETTE
    return icons.icon(key, p[colour], 16, disabled=p['vfd_dim'])


class ActivityPanel(QWidget):
    """Every job from every tool, newest first, with progress and Cancel. Double-click, Enter, ⌘I / Ctrl+I or
    right-click → Details… shows a job's whole message and its log lines (``show_details``)."""

    def __init__(self, manager: jobs_module.JobManager, parent=None, open_settings=None):
        super().__init__(parent)
        self.manager = manager
        self.open_settings = open_settings          # offered as the fix when a program is missing
        self.items: dict[jobs_module.Job, QTreeWidgetItem] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tree = QTreeWidget()
        self.tree.setAccessibleName(texts.JOBS_NAME)
        self.tree.setRootIsDecorated(False)
        self.tree.setHeaderLabels([*texts.JOBS_COLUMNS, ''])
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        header = self.tree.header()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.columns = Columns(self.tree, [*texts.JOBS_COLUMNS, ''], keys=['Job', 'Status', 'Progress', 'Cancel'],
                               key=('activity', 'hidden_columns'), widths={0: 180, 2: 150, 3: 86}, fixed=(2, 3), fill=1,
                               weights={0: 1, 1: 1.4})
        layout.addWidget(self.tree)
        self.tree.itemDoubleClicked.connect(lambda item, _column: self.show_details(item))
        for keys in ('Return', 'Enter'):            # a WidgetShortcut: Qt on a Mac would start renaming instead
            add_shortcut(self.tree, keys, self.show_details, what=core_texts.DETAILS_KEY).setContext(
                Qt.ShortcutContext.WidgetShortcut)
        add_details_key(self.tree, self.show_details)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._context_menu)
        manager.added.connect(self.add)
        manager.removed.connect(self.remove)
        self.retheme = lambda: [self.update_job(job) for job in list(self.items)]    # row colours and signs

    def add(self, job: jobs_module.Job):
        item = QTreeWidgetItem([job.title, _state(job.state), '', ''])
        item.setToolTip(0, texts.JOB_TOOLTIP.format(tool=texts.JOB_TOOLS.get(job.tool, job.tool), title=job.title))
        self.tree.insertTopLevelItem(0, item)
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setTextVisible(False)
        bar.setProperty('role', 'thin')
        bar.setAccessibleName(texts.JOB_PROGRESS_NAME.format(title=job.title))
        holder = QWidget()
        box = QHBoxLayout(holder)
        box.setContentsMargins(4, 0, 12, 0)
        box.addWidget(bar)
        self.tree.setItemWidget(item, 2, holder)
        cancel = QPushButton(texts.JOB_CANCEL)
        cancel.setProperty('role', 'ghost')
        cancel.setAccessibleName(texts.JOB_CANCEL_NAME.format(title=job.title))
        cancel.setToolTip(texts.JOB_CANCEL_TIP.format(title=job.title))
        tab_focus(cancel)
        policy = cancel.sizePolicy()            # hidden, it keeps its room: every row is as high as the newest one's, and
        policy.setRetainSizeWhenHidden(True)    # low rows cut the other buttons off or put them beside the wrong job
        cancel.setSizePolicy(policy)
        cancel.clicked.connect(job.cancel)
        keep = cancel.sizePolicy()              # every row is as high as the first one: a finished job on top, without
        keep.setRetainSizeWhenHidden(True)      # its Cancel, made the rows below too low for theirs
        cancel.setSizePolicy(keep)
        # In a holder: the list shows every widget placed in a row again each time it lays its rows out, so a Cancel
        # hidden directly came back on finished jobs. The holder is what the list shows; the button inside stays hidden.
        holder = QWidget()
        box = QHBoxLayout(holder)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(cancel)
        self.tree.setItemWidget(item, 3, holder)
        self.items[job] = item
        job.changed.connect(lambda job=job: self.update_job(job))
        self.update_job(job)

    def update_job(self, job: jobs_module.Job):
        item = self.items.get(job)
        if item is None:
            return
        state = _state(job.state)
        status = state if not job.message else texts.JOB_STATUS.format(state=state, message=job.message)
        try:
            item.setText(0, job.title)          # (links added to a running download change it)
            item.setText(1, status)
        except RuntimeError:        # the window was closed while the job was still finishing
            self.items.pop(job, None)
            return
        item.setToolTip(1, job.error or status)
        item.setForeground(1, QColor(theme.ERROR if job.state == jobs_module.FAILED else theme.LIST_DIM))
        sign = STATE_ICONS.get(job.state)
        item.setIcon(1, QIcon(icons.line_icon(sign[0], theme.PALETTE[sign[1]], 14)) if sign else QIcon())
        holder = self.tree.itemWidget(item, 2)
        bar = holder.findChild(QProgressBar) if holder else None
        if bar is not None:
            bar.setVisible(job.state != jobs_module.FAILED)     # (its last value says nothing)
            if job.progress is None and job.active:
                bar.setRange(0, 0)          # busy indicator
            else:
                bar.setRange(0, 100)
                bar.setValue(int(job.progress or 0))
        cancel = self.cancel_button(job)
        if cancel is not None:
            cancel.setVisible(job.active)

    def cancel_button(self, job: jobs_module.Job) -> QPushButton | None:
        """The Cancel button on a job's row (inside its holder, see ``add``)."""
        item = self.items.get(job)
        holder = self.tree.itemWidget(item, 3) if item is not None else None
        return holder.findChild(QPushButton) if holder is not None else None

    def job_at(self, item: QTreeWidgetItem | None):
        return next((job for job, shown in self.items.items() if shown is item), None) if item else None

    def show_details(self, item: QTreeWidgetItem | None = None):
        """The Details window of a job (the current row when no row is given)."""
        job = self.job_at(item or self.tree.currentItem())
        if job is None:
            return None
        summary, details = job_text(job)
        action = None
        if isinstance(job.problem, ToolMissing) and self.open_settings is not None:
            action = (texts.JOB_OPEN_SETTINGS, self.open_settings)
        return show_details(self, texts.JOB_DETAILS_TITLE, summary, details, action)

    def _context_menu(self, point):
        item = self.tree.itemAt(point)
        if item is None:
            return
        menu = QMenu(self)
        add_details_action(menu, lambda: self.show_details(item))
        menu.exec(self.tree.viewport().mapToGlobal(point))

    def remove(self, job: jobs_module.Job):
        item = self.items.pop(job, None)
        if item is not None:
            self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(item))

    def clear_finished(self):
        for job in list(self.items):
            if not job.active:
                self.remove(job)
        self.manager.clear_finished()


class LogView(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('Log')
        self.setAccessibleName(texts.LOG_NAME)
        self.setReadOnly(True)
        self.setMaximumBlockCount(5000)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

    def append_line(self, text: str):
        self.appendPlainText(f'{datetime.now():%H:%M:%S}  {text}')


class ActivityDrawer(QFrame):
    """Opens above the bottom bar: the job list and the technical log. Its height can be dragged (it shares the window
    with the page through a splitter); it opens at ``HEIGHT``, or less on a small window."""
    HEIGHT = 240
    MIN_HEIGHT = 120

    def __init__(self, manager: jobs_module.JobManager, log_view: LogView, parent=None, open_settings=None):
        super().__init__(parent)
        self.setObjectName('Drawer')
        self.setMinimumHeight(self.MIN_HEIGHT)       # drag the line above it to make it taller (V4.7)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 8, 20, 8)
        self.panel = ActivityPanel(manager, open_settings=open_settings)
        self.tabs = tabs = QTabWidget()
        tabs.setAccessibleName(texts.ACTIVITY)
        tabs.setDocumentMode(True)
        tabs.tabBar().setDrawBase(False)            # no loose line above the tabs (it showed in the dark)
        tabs.addTab(self.panel, texts.TAB_JOBS)
        tabs.addTab(log_view, texts.TAB_LOG)
        corner = QWidget()
        corner_box = QHBoxLayout(corner)
        corner_box.setContentsMargins(0, 0, 0, 4)
        cancel_all = button(texts.CANCEL_ALL, manager.cancel_all, 'ghost', icon='close')
        cancel_all.setAccessibleName(texts.CANCEL_ALL_NAME)
        clear = button(texts.CLEAR_FINISHED, self.panel.clear_finished, 'ghost', icon='clear')
        clear.setAccessibleName(texts.CLEAR_FINISHED_NAME)
        # The log's own two, only while the log is shown (v.8.10.0)
        self.log_view = log_view
        self.copy_log = button(texts.LOG_COPY, self.copy_the_log, 'ghost', texts.LOG_COPY_TIP, icon='copy')
        self.copy_log.setAccessibleName(texts.LOG_COPY_NAME)
        self.open_log = button(texts.LOG_OPEN, self.open_the_log, 'ghost',
                               texts.LOG_OPEN_TIP.format(path=config_path().with_name(applog.LOG)), icon='open_window')
        self.open_log.setAccessibleName(texts.LOG_OPEN_NAME)
        for key in (self.copy_log, self.open_log):
            corner_box.addWidget(key)
            key.setVisible(False)
        corner_box.addWidget(cancel_all)
        corner_box.addWidget(clear)
        tabs.setCornerWidget(corner, Qt.Corner.TopRightCorner)
        tabs.currentChanged.connect(self._tab_changed)
        layout.addWidget(tabs)
        # Backwards-compatible names
        self.tree = self.panel.tree

    def _tab_changed(self, index: int):
        on_log = self.tabs.widget(index) is self.log_view
        for key in (self.copy_log, self.open_log):
            key.setVisible(on_log)

    def copy_the_log(self):
        QGuiApplication.clipboard().setText(self.log_view.toPlainText())
        self.copy_log.setText(texts.LOG_COPIED)
        QTimer.singleShot(2000, self.copy_log, lambda: self.copy_log.setText(texts.LOG_COPY))

    def open_the_log(self):
        path = applog.file()
        if path is None:
            self.log_view.append_line(texts.LOG_NO_FILE)
        elif not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            show_file(path, self)               # nothing opens .log files here: show where it is

    def focus_content(self):
        """Put the keyboard focus on what the open tab shows (the job list or the log)."""
        shown = self.tabs.currentWidget()
        (self.tree if shown is self.panel else shown).setFocus(Qt.FocusReason.TabFocusReason)


HEIGHT = 28                     # px: the status strip (the style tile's display strip)
BAR_WIDTH, BAR_SMALL = 180, 60  # px: the running job's progress bar; the least it gets in a narrow window
WORDS_ROOM = 150                # px the job's own words keep while there is something else that can give way


class StatusText(QLabel):
    """The strip's words on one line (v.8.10.0): too long for the room, they end in "…" and the tooltip has all of them.
    ``text()`` and screen readers always give the whole message; only what is painted is shortened. A click opens
    Activity; a right-click offers Copy."""
    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def is_cut(self) -> bool:
        return self.fontMetrics().horizontalAdvance(self._line()) > self.contentsRect().width()

    def _line(self) -> str:
        return ' '.join(self.text().split())

    def shown_text(self) -> str:
        return self.fontMetrics().elidedText(self._line(), Qt.TextElideMode.ElideRight, self.contentsRect().width())

    def tip(self) -> str:
        """The whole message when it is cut off (as rich text, so a long one wraps), and what a click does."""
        whole = f'<p>{html.escape(self.text())}</p>' if self.is_cut() else ''
        return f'{whole}<p>{html.escape(texts.MESSAGE_TIP)}</p>'

    def paintEvent(self, _event):                   # noqa: N802 (Qt's name)
        painter = QPainter(self)
        self.style().drawItemText(painter, self.contentsRect(), int(Qt.AlignmentFlag.AlignLeft
                                  | Qt.AlignmentFlag.AlignVCenter), self.palette(), self.isEnabled(),
                                  self.shown_text(), self.foregroundRole())
        painter.end()

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:     # made when asked for: the words change with every progress report
            if self.text():
                QToolTip.showText(event.globalPos(), self.tip(), self)
            return True
        return super().event(event)

    def mouseReleaseEvent(self, event):             # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()

    def contextMenuEvent(self, event):              # noqa: N802
        if not self.text():
            return
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.addAction(texts.COPY_MESSAGE, lambda text=self.text(): QGuiApplication.clipboard().setText(text))
        menu.popup(event.globalPos())


class BottomBar(QFrame):
    """The running job or latest status message, update note and Activity toggle. ``announced`` gives each new message
    or finished job once (words and role), so the pop-up can show it while the bar is off (Settings → Status bar).
    v.8.5.0: one of the two display strips (dark glass, phosphor dot-matrix words); a problem shows the error sign and
    its words in the strip's alert colour; Activity has its icon and is lit (outlined) while the drawer is open.
    ``message_clicked`` (v.8.10.0): the words were clicked; it carries the job they are about, or None."""
    toggle = Signal()
    note_clicked = Signal()
    message_clicked = Signal(object)
    announced = Signal(str, str)

    def __init__(self, manager: jobs_module.JobManager, parent=None):
        super().__init__(parent)
        self.setObjectName('BottomBar')
        self.setFixedHeight(HEIGHT)
        self.manager = manager
        self._message = ''
        self._error = False
        self._message_after = None
        self._message_serial = 0            # counts show_message calls, so the same words twice are announced twice
        self._announced = None
        self._note, self._room_for = '', None
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 6, 0)
        layout.setSpacing(8)
        self._opened = False
        self.dot = QFrame()
        self.dot.setObjectName('StatusDot')
        self.dot.setFixedSize(6, 6)
        policy = self.dot.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.dot.setSizePolicy(policy)
        layout.addWidget(self.dot)
        self.dot.hide()
        self.dot_timer = QTimer(self)
        self.dot_timer.setSingleShot(True)
        self.dot_timer.setInterval(4000)
        self.dot_timer.timeout.connect(self._fade_dot)
        self.sign = QLabel()                    # the error sign before a problem's words
        theme.bind(self.sign, lambda: self.sign.setPixmap(icons.line_icon('error', theme.PALETTE['vfd_alert'], 14)))
        self.sign.setFixedSize(14, 14)
        layout.addWidget(self.sign)
        self.sign.setVisible(False)             # only once it is in the bar (docs/lessons.md)
        self.text = StatusText()
        self.text.setProperty('role', 'dim')
        self.text.clicked.connect(lambda: self.message_clicked.emit(self.job))
        self.job = None                         # the job the words are about
        # The job or message line gives way first when the window is narrow (it never pushes the buttons off).
        self.text.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.text.setMinimumWidth(60)
        layout.addWidget(self.text, 1)
        self.bar = QProgressBar()
        self.bar.setProperty('role', 'thin')
        self.bar.setTextVisible(False)
        self.bar.setFixedWidth(BAR_WIDTH)
        self.bar.setVisible(False)
        layout.addWidget(self.bar)
        self.percent = label('', 'percent')
        self.percent.setVisible(False)
        layout.addWidget(self.percent)
        # A short note that stays until it is dealt with, e.g. "Update available: 7.45" (V7.45); hidden when empty.
        self.note = button('', self.note_clicked.emit, 'ghost')
        theme.bind(self.note, lambda: self.note.setIcon(strip_icon('install')))
        self.note.setIconSize(QSize(14, 14))
        self.note.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.note)
        self.note.setVisible(False)                     # only once it is in the bar (docs/lessons.md)
        self.button = button(texts.ACTIVITY, self.toggle.emit, 'ghost', texts.ACTIVITY_TIP)
        theme.bind(self.button, lambda: self.button.setIcon(strip_icon('activity')))
        self.button.setIconSize(QSize(16, 16))
        self.button.setProperty('open', False)
        layout.addWidget(self.button)
        manager.added.connect(self._watch)

    def show_note(self, text: str, tip: str = ''):
        """The note button ('' hides it); pressing it emits ``note_clicked``."""
        self._note = text
        self.note.setToolTip(tip)
        self.note.setAccessibleName(text)
        self.note.setVisible(bool(text))
        self._make_room()

    def _make_room(self):
        """In a narrow window the running job's bar gets shorter first, then the note keeps only its icon (its tooltip
        says the rest): no word in the strip is ever cut off by its neighbour (v.8.10.0)."""
        busy, note = not self.bar.isHidden(), bool(self._note)
        key = (self.width(), self._note, self.button.text(), busy, len(self.percent.text()), theme.skin().key)
        if key == self._room_for:
            return
        self._room_for = key
        self.note.setText(self._note)
        margins = self.layout().contentsMargins()
        taken = margins.left() + margins.right() + WORDS_ROOM + self.button.sizeHint().width() + 6 * self.layout().spacing()
        room = self.width() - taken - self.dot.width() - (self.percent.sizeHint().width() if busy else 0)
        if note and self.note.sizeHint().width() + (BAR_SMALL if busy else 0) > room:
            self.note.setText('')
        if note:
            room -= self.note.sizeHint().width()
        self.bar.setFixedWidth(max(BAR_SMALL, min(BAR_WIDTH, room)))

    def resizeEvent(self, event):                   # noqa: N802
        super().resizeEvent(event)
        self._make_room()

    def _watch(self, job):
        job.changed.connect(self.refresh)
        self.refresh()

    def _last_finished(self):
        finished = [j for j in self.manager.jobs if not j.active and not j.quiet]
        return finished[-1] if finished else None

    def show_message(self, text: str, error: bool = False, announce: bool = True):
        """``announce=False`` shows the words without telling a screen reader, for a message that is not news, such as
        "Ready" at start-up."""
        self._message, self._error = text, error
        self._message_serial += 1
        if not announce or not text:
            self._clear_dot()
        if not announce:
            self._announced = ('message', self._message_serial)
        self._message_after = self._last_finished()     # newer jobs replace this message
        self.refresh()

    def set_open(self, opened: bool):
        self._show_button(opened)

    def _show_button(self, opened: bool):
        """The button's words, lit while Activity is open, and what a screen reader says instead of that look."""
        self._opened = opened
        self.button.setText(self._button_text())
        if self.button.property('open') != opened:
            self.button.setProperty('open', opened)
            self.button.style().unpolish(self.button)
            self.button.style().polish(self.button)
        self.button.setAccessibleName(self._button_text().replace(' · ', ', ')
                                      + (texts.ACTIVITY_SHOWN if opened else texts.ACTIVITY_HIDDEN))

    def _text_role(self, role: str):
        """Restyle the status text only when its look changes (v.8.6.1): ``refresh`` runs on every progress report of
        a job (a download reports each line of yt-dlp), and restyling was over half of its time."""
        if self.text.property('role') != role:
            set_role(self.text, role)

    def _button_text(self) -> str:
        active = self.manager.active()
        running = sum(job.state == jobs_module.RUNNING for job in active)
        if 0 < running < len(active):
            return texts.ACTIVITY_BOTH.format(running=running, count=len(active))
        if active:
            return (texts.ACTIVITY_RUNNING if running else texts.ACTIVITY_WAITING).format(count=len(active))
        return texts.ACTIVITY

    def refresh(self):
        active = [job for job in self.manager.active() if not job.quiet]
        opened = self._opened
        if active:
            self._clear_dot()
            job = next((j for j in reversed(active) if j.state == jobs_module.RUNNING), active[-1])   # not one that waits
            self.job = job
            text = texts.JOB_RUNNING_LINE.format(title=job.title, message=job.message) if job.message else job.title
            self.text.setText(text)
            self._text_role('dim')
            self.bar.setVisible(True)
            if job.progress is None:
                self.bar.setRange(0, 0)
            else:
                self.bar.setRange(0, 100)
                self.bar.setValue(int(job.progress))
            self.percent.setText('' if job.progress is None else f'{int(job.progress)}%')
            self.percent.setVisible(job.progress is not None)
        else:
            self.bar.setVisible(False)
            self.percent.setVisible(False)
            last = self._last_finished()
            if last is self._message_after:
                last = None
            self.job = last if last is not None and (last.state == jobs_module.FAILED or last.message) else None
            if last is not None and last.state == jobs_module.FAILED:
                self.text.setText(texts.JOB_FAILED_LINE.format(title=last.title, message=last.message))
                self._text_role('error')
                self._announce(('job', id(last)))
            elif last is not None and last.state == jobs_module.DONE and last.message:
                # Only the result (v.8.8.2): "Read 12 files", not "Read 12 items · Read 12 files"
                self.text.setText(last.message)
                self._text_role('dim')
                self._announce(('job', id(last)))
            else:
                self.text.setText(self._message)
                self._text_role('error' if self._error else 'dim')
                self._announce(('message', self._message_serial))
        self.sign.setVisible(self.text.property('role') == 'error' and bool(self.text.text()))
        self._show_button(opened)
        self._make_room()

    def _announce(self, key):
        """Tell a screen reader about a finished job or a new message, once. Progress while a job runs is never
        announced (this is only reached when nothing is running)."""
        if key != self._announced and self.text.text():
            self._announced = key
            self._clear_dot()
            self.dot.show()
            self.dot_timer.start()
            self._tell_reader()
            self.announced.emit(self.text.text(), self.text.property('role') or 'dim')

    def _clear_dot(self):
        self.dot_timer.stop()
        motion.stop(self.dot, 'status')
        self.dot.hide()
        self.dot.setGraphicsEffect(None)

    def _fade_dot(self):
        if not motion.enabled():
            self._clear_dot()
            return
        effect = QGraphicsOpacityEffect(self.dot)
        effect.setOpacity(1.0)
        self.dot.setGraphicsEffect(effect)
        motion.tween(self.dot, 'status', 1, 0, effect.setOpacity, done=self._clear_dot)

    def _tell_reader(self):
        tell_reader(self.text, self.text.text(), urgent=self.text.property('role') == 'error')

    # The window's message API (also used by tests)
    def currentMessage(self) -> str:
        return self.text.text()


def tell_reader(widget: QWidget, words: str, urgent: bool = False):
    """Have a screen reader say ``words``, without a sound. Never ``QAccessible.Event.Alert`` for this: with it Windows
    plays its error sound for every message, also "Saved 1 song"."""
    if QAccessible.isActive():
        event = QAccessibleAnnouncementEvent(widget, words)
        if urgent:
            event.setPoliteness(QAccessible.AnnouncementPoliteness.Assertive)
        QAccessible.updateAccessibility(event)


class MessagePopup(QFrame):
    """With the status bar off (Settings → Look → Status bar, redesign step 4): each new message pops up in the window's
    bottom-right corner for ``SHOWN_MS``, with an Activity button. It rises 6 px and fades in, and fades out at the
    end (``core.motion``: no movement with Reduce Motion). While the mouse is over it, it stays. A click on its words
    closes it."""
    SHOWN_MS = 4000
    MARGIN = 16                 # px from the window's edges
    RISE = 6                    # px it moves up while appearing
    MAX_TEXT = 420              # px: longer messages wrap
    activity = Signal()

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName('MessagePopup')
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 6, 6)
        layout.setSpacing(8)
        self.sign = QLabel()                    # v.8.5.0: the message's sign (info, or the error sign) instead of a dot
        self.sign.setFixedSize(16, 16)
        self._sign_look = ('info', 'muted')
        self.retheme = lambda: self.sign.setPixmap(icons.line_icon(
            self._sign_look[0], theme.PALETTE[self._sign_look[1]], 16))
        layout.addWidget(self.sign)
        self.text = label('', None, True)
        self.text.setMaximumWidth(self.MAX_TEXT)
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        layout.addWidget(self.text, 1)
        self.button = button(texts.ACTIVITY, self.activity.emit, 'ghost', texts.ACTIVITY_TIP, icon='activity')
        layout.addWidget(self.button)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(self.SHOWN_MS)
        self.timer.timeout.connect(self.fade_out)
        self._lift = 0.0
        parent.installEventFilter(self)
        self.hide()

    def show_message(self, text: str, role: str = 'dim'):
        """Show ``text`` (an 'error' in the error colour) for ``SHOWN_MS`` from now; a newer message replaces it."""
        if not text:
            return
        self.text.setText(text)
        set_role(self.text, 'error' if role == 'error' else None)
        key, colour = ('error', 'danger') if role == 'error' else ('info', 'muted')
        self._sign_look = (key, colour)
        self.sign.setPixmap(icons.line_icon(key, theme.PALETTE[colour], 16))
        self.text.ensurePolished()                  # the style sheet's font decides the width
        wide = self.text.fontMetrics().horizontalAdvance(text) + 4
        self.text.setMinimumWidth(min(self.MAX_TEXT, wide))     # one line when it fits, else wrapped at MAX_TEXT
        motion.stop(self, 'fade')
        self.setGraphicsEffect(None)
        appearing = self.isHidden()
        self.adjustSize()
        if appearing:
            self._rise(self.RISE)
            motion.fade_in(self, duration=motion.NORMAL)
            motion.tween(self, 'rise', self.RISE, 0, self._rise, duration=motion.NORMAL)
        else:
            self.place()
        self.raise_()
        if not self.underMouse():
            self.timer.start()
        tell_reader(self.text, text, urgent=role == 'error')

    def message(self) -> str:
        return self.text.text() if self.isVisible() else ''

    def place(self):
        """Bottom-right corner of the window (``_lift`` px higher while it rises)."""
        parent = self.parentWidget()
        self.move(parent.width() - self.width() - self.MARGIN,
                  parent.height() - self.height() - self.MARGIN + round(self._lift))

    def _rise(self, lift: float):
        self._lift = lift
        self.place()

    def fade_out(self):
        self.timer.stop()
        motion.stop(self, 'rise')
        self._lift = 0.0
        if not motion.enabled() or self.isHidden():
            self.close_now()
            return
        effect = QGraphicsOpacityEffect(self)
        effect.setOpacity(1.0)
        self.setGraphicsEffect(effect)
        motion.tween(self, 'fade', 1, 0, effect.setOpacity, duration=motion.NORMAL, done=self.close_now)

    def close_now(self):
        self.timer.stop()
        for key in ('fade', 'rise'):
            motion.stop(self, key)
        self.hide()
        self.setGraphicsEffect(None)

    def eventFilter(self, obj, event):
        if obj is self.parentWidget() and event.type() == QEvent.Type.Resize and not self.isHidden():
            self.place()
        return False

    def enterEvent(self, event):
        self.timer.stop()                       # it stays while the mouse is over it
        super().enterEvent(event)

    def leaveEvent(self, event):
        if not self.isHidden() and motion.running(self, 'fade') is None:
            self.timer.start()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        self.close_now()
        super().mouseReleaseEvent(event)
