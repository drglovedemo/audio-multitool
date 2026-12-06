"""Bottom bar (what is happening now), the Activity drawer (every job, any tool) and the technical log."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QHeaderView, QPlainTextEdit, QProgressBar, QPushButton,
                               QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from core import jobs as jobs_module
from core import theme
from core.widgets import button, label, set_role


class ActivityPanel(QWidget):
    """Every job from every tool, newest first, with progress and Cancel."""

    def __init__(self, manager: jobs_module.JobManager, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.items: dict[jobs_module.Job, QTreeWidgetItem] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tree = QTreeWidget()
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
        manager.added.connect(self.add)

    def add(self, job: jobs_module.Job):
        item = QTreeWidgetItem([job.title, job.state, '', ''])
        item.setToolTip(0, f'{job.tool}: {job.title}')
        self.tree.insertTopLevelItem(0, item)
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setTextVisible(False)
        bar.setProperty('role', 'thin')
        holder = QWidget()
        box = QHBoxLayout(holder)
        box.setContentsMargins(4, 0, 12, 0)
        box.addWidget(bar)
        self.tree.setItemWidget(item, 2, holder)
        cancel = QPushButton('Cancel')
        cancel.setProperty('role', 'ghost')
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
        self.setReadOnly(True)
        self.setMaximumBlockCount(5000)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

    def append_line(self, text: str):
        self.appendPlainText(text)


class ActivityDrawer(QFrame):
    """Opens above the bottom bar: the job list and the technical log."""

    def __init__(self, manager: jobs_module.JobManager, log_view: LogView, parent=None):
        super().__init__(parent)
        self.setObjectName('Drawer')
        self.setFixedHeight(240)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 8, 20, 8)
        self.panel = ActivityPanel(manager)
        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.addTab(self.panel, 'Jobs')
        tabs.addTab(log_view, 'Log')
        corner = QWidget()
        corner_box = QHBoxLayout(corner)
        corner_box.setContentsMargins(0, 0, 0, 4)
        corner_box.addWidget(button('Cancel all', manager.cancel_all, 'ghost'))
        corner_box.addWidget(button('Clear finished', self.panel.clear_finished, 'ghost'))
        tabs.setCornerWidget(corner, Qt.Corner.TopRightCorner)
        layout.addWidget(tabs)
        # Backwards-compatible names
        self.tree = self.panel.tree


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
        self._message_after = self._last_finished()     # newer jobs replace this message
        self.refresh()

    def set_open(self, opened: bool):
        self.button.setText(self._button_text() + ('  ▾' if opened else ''))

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
            elif last is not None and last.state == jobs_module.DONE and last.message:
                self.text.setText(f'{last.title} · {last.message}')
                set_role(self.text, 'dim')
            else:
                self.text.setText(self._message)
                set_role(self.text, 'error' if self._error else 'dim')
        self.button.setText(self._button_text() + ('  ▾' if opened else ''))

    # The window's message API (also used by tests)
    def currentMessage(self) -> str:
        return self.text.text()
