"""Bottom bar (what is happening now), the Activity drawer (every job, any tool) and the technical log."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAccessible, QAccessibleEvent, QColor
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QHeaderView, QMenu, QPlainTextEdit, QProgressBar, QPushButton,
                               QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from core import jobs as jobs_module
from core import theme
from core.details import add_details_action, add_details_key, job_text, show_details
from core.errors import ToolMissing
from core.widgets import add_shortcut, button, label, set_role, tab_focus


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
        self.tree.setAccessibleName('Jobs')
        self.tree.setRootIsDecorated(False)
        self.tree.setHeaderLabels(['Job', 'Status', 'Progress', ''])
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tree.setColumnWidth(0, 300)
        for column, width in ((2, 150), (3, 86)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
            self.tree.setColumnWidth(column, width)
        layout.addWidget(self.tree)
        self.tree.itemDoubleClicked.connect(lambda item, _column: self.show_details(item))
        for keys in ('Return', 'Enter'):            # a WidgetShortcut: Qt on a Mac would start renaming instead
            add_shortcut(self.tree, keys, self.show_details).setContext(Qt.ShortcutContext.WidgetShortcut)
        add_details_key(self.tree, self.show_details)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._context_menu)
        manager.added.connect(self.add)

    def add(self, job: jobs_module.Job):
        item = QTreeWidgetItem([job.title, job.state, '', ''])
        item.setToolTip(0, f'{job.tool}: {job.title}')
        self.tree.insertTopLevelItem(0, item)
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setTextVisible(False)
        bar.setProperty('role', 'thin')
        bar.setAccessibleName(f'Progress of {job.title}')
        holder = QWidget()
        box = QHBoxLayout(holder)
        box.setContentsMargins(4, 0, 12, 0)
        box.addWidget(bar)
        self.tree.setItemWidget(item, 2, holder)
        cancel = QPushButton('Cancel')
        cancel.setProperty('role', 'ghost')
        cancel.setAccessibleName(f'Cancel job: {job.title}')
        cancel.setToolTip(f'Cancel: {job.title}')
        tab_focus(cancel)
        cancel.clicked.connect(job.cancel)
        self.tree.setItemWidget(item, 3, cancel)
        self.items[job] = item
        job.changed.connect(lambda job=job: self.update_job(job))
        self.update_job(job)

    def update_job(self, job: jobs_module.Job):
        item = self.items.get(job)
        if item is None:
            return
        status = job.state if not job.message else f'{job.state} · {job.message}'
        try:
            item.setText(1, status)
        except RuntimeError:        # the window was closed while the job was still finishing
            self.items.pop(job, None)
            return
        item.setToolTip(1, job.error or status)
        item.setForeground(1, QColor(theme.ERROR if job.state == jobs_module.FAILED else theme.DIM))
        holder = self.tree.itemWidget(item, 2)
        bar = holder.findChild(QProgressBar) if holder else None
        if bar is not None:
            if job.progress is None and job.active:
                bar.setRange(0, 0)          # busy indicator
            else:
                bar.setRange(0, 100)
                bar.setValue(int(job.progress or 0))
        cancel = self.tree.itemWidget(item, 3)
        if cancel is not None:
            cancel.setVisible(job.active)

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
            action = ('Open Settings', self.open_settings)
        return show_details(self, 'Job details', summary, details, action)

    def _context_menu(self, point):
        item = self.tree.itemAt(point)
        if item is None:
            return
        menu = QMenu(self)
        add_details_action(menu, lambda: self.show_details(item))
        menu.exec(self.tree.viewport().mapToGlobal(point))

    def clear_finished(self):
        for job, item in list(self.items.items()):
            if not job.active:
                self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(item))
                del self.items[job]
        self.manager.clear_finished()


class LogView(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('Log')
        self.setAccessibleName('Technical log')
        self.setReadOnly(True)
        self.setMaximumBlockCount(5000)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

    def append_line(self, text: str):
        self.appendPlainText(text)


class ActivityDrawer(QFrame):
    """Opens above the bottom bar: the job list and the technical log."""

    def __init__(self, manager: jobs_module.JobManager, log_view: LogView, parent=None, open_settings=None):
        super().__init__(parent)
        self.setObjectName('Drawer')
        self.setFixedHeight(240)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 8, 20, 8)
        self.panel = ActivityPanel(manager, open_settings=open_settings)
        self.tabs = tabs = QTabWidget()
        tabs.setAccessibleName('Activity')
        tabs.setDocumentMode(True)
        tabs.addTab(self.panel, 'Jobs')
        tabs.addTab(log_view, 'Log')
        corner = QWidget()
        corner_box = QHBoxLayout(corner)
        corner_box.setContentsMargins(0, 0, 0, 4)
        cancel_all = button('Cancel all', manager.cancel_all, 'ghost')
        cancel_all.setAccessibleName('Cancel all running jobs')
        clear = button('Clear finished', self.panel.clear_finished, 'ghost')
        clear.setAccessibleName('Clear finished jobs from the list')
        corner_box.addWidget(cancel_all)
        corner_box.addWidget(clear)
        tabs.setCornerWidget(corner, Qt.Corner.TopRightCorner)
        layout.addWidget(tabs)
        # Backwards-compatible names
        self.tree = self.panel.tree

    def focus_content(self):
        """Put the keyboard focus on what the open tab shows (the job list or the log)."""
        shown = self.tabs.currentWidget()
        (self.tree if shown is self.panel else shown).setFocus(Qt.FocusReason.TabFocusReason)


class BottomBar(QFrame):
    """One line at the bottom: the running job (or the last message) and the Activity toggle."""
    toggle = Signal()

    def __init__(self, manager: jobs_module.JobManager, parent=None):
        super().__init__(parent)
        self.setObjectName('BottomBar')
        self.setFixedHeight(36)
        self.manager = manager
        self._message = ''
        self._error = False
        self._message_after = None
        self._message_serial = 0            # counts show_message calls, so the same words twice are announced twice
        self._announced = None
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 0, 12, 0)
        layout.setSpacing(12)
        self.text = label('', 'dim')
        layout.addWidget(self.text, 1)
        self.bar = QProgressBar()
        self.bar.setProperty('role', 'thin')
        self.bar.setTextVisible(False)
        self.bar.setFixedWidth(180)
        self.bar.setVisible(False)
        layout.addWidget(self.bar)
        self.button = button('Activity', self.toggle.emit, 'ghost', 'Show every job and the technical log.')
        layout.addWidget(self.button)
        manager.added.connect(self._watch)

    def _watch(self, job):
        job.changed.connect(self.refresh)
        self.refresh()

    def _last_finished(self):
        finished = [j for j in self.manager.jobs if not j.active]
        return finished[-1] if finished else None

    def show_message(self, text: str, error: bool = False):
        self._message, self._error = text, error
        self._message_serial += 1
        self._message_after = self._last_finished()     # newer jobs replace this message
        self.refresh()

    def set_open(self, opened: bool):
        self._show_button(opened)

    def _show_button(self, opened: bool):
        """The button's words, and what a screen reader says instead of the ▾ sign."""
        self.button.setText(self._button_text() + ('  ▾' if opened else ''))
        self.button.setAccessibleName(self._button_text().replace(' · ', ', ') + (', shown' if opened else ', hidden'))

    def _button_text(self) -> str:
        running = len(self.manager.active())
        return f'Activity · {running} running' if running else 'Activity'

    def refresh(self):
        active = self.manager.active()
        opened = self.button.text().endswith('▾')
        if active:
            job = active[-1]
            text = job.title + (f' · {job.message}' if job.message else '')
            self.text.setText(text)
            set_role(self.text, 'dim')
            self.bar.setVisible(True)
            if job.progress is None:
                self.bar.setRange(0, 0)
            else:
                self.bar.setRange(0, 100)
                self.bar.setValue(int(job.progress))
        else:
            self.bar.setVisible(False)
            last = self._last_finished()
            if last is self._message_after:
                last = None
            if last is not None and last.state == jobs_module.FAILED:
                self.text.setText(f'{last.title} failed: {last.message}')
                set_role(self.text, 'error')
                self._announce(('job', id(last)))
            elif last is not None and last.state == jobs_module.DONE and last.message:
                self.text.setText(f'{last.title} · {last.message}')
                set_role(self.text, 'dim')
                self._announce(('job', id(last)))
            else:
                self.text.setText(self._message)
                set_role(self.text, 'error' if self._error else 'dim')
                self._announce(('message', self._message_serial))
        self._show_button(opened)

    def _announce(self, key):
        """Tell a screen reader about a finished job or a new message, once. Progress while a job runs is never
        announced (this is only reached when nothing is running)."""
        if key != self._announced and self.text.text():
            self._announced = key
            self._alert()

    def _alert(self):
        if QAccessible.isActive():
            QAccessible.updateAccessibility(QAccessibleEvent(self.text, QAccessible.Event.Alert))

    # The window's message API (also used by tests)
    def currentMessage(self) -> str:
        return self.text.text()
