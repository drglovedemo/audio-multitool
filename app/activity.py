"""Activity panel (every running job, from any tab) and the shared technical log."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QHeaderView, QPlainTextEdit, QProgressBar, QPushButton,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from core import jobs as jobs_module
from core.widgets import button


class ActivityPanel(QWidget):
    def __init__(self, manager: jobs_module.JobManager, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.items: dict[jobs_module.Job, QTreeWidgetItem] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        self.tree = QTreeWidget()
        self.tree.setRootIsDecorated(False)
        self.tree.setHeaderLabels(['Job', 'Tool', 'Status', 'Progress', ''])
        self.tree.setAlternatingRowColors(True)
        header = self.tree.header()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for column, width in ((1, 110), (3, 170), (4, 90)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
            self.tree.setColumnWidth(column, width)
        layout.addWidget(self.tree)
        bar = QHBoxLayout()
        bar.addStretch()
        bar.addWidget(button('Cancel all', manager.cancel_all, 'danger'))
        bar.addWidget(button('Clear finished', self.clear_finished))
        layout.addLayout(bar)
        manager.added.connect(self.add)

    def add(self, job: jobs_module.Job):
        item = QTreeWidgetItem([job.title, job.tool, job.state, '', ''])
        item.setToolTip(0, job.title)
        self.tree.insertTopLevelItem(0, item)
        bar = QProgressBar()
        bar.setRange(0, 100)
        self.tree.setItemWidget(item, 3, bar)
        cancel = QPushButton('Cancel')
        cancel.clicked.connect(job.cancel)
        self.tree.setItemWidget(item, 4, cancel)
        self.items[job] = item
        job.changed.connect(lambda job=job: self.update_job(job))
        self.update_job(job)

    def update_job(self, job: jobs_module.Job):
        item = self.items.get(job)
        if item is None:
            return
        status = job.state if not job.message else f'{job.state} — {job.message}'
        item.setText(2, status)
        item.setToolTip(2, job.error or status)
        bar = self.tree.itemWidget(item, 3)
        if isinstance(bar, QProgressBar):
            if job.progress is None and job.active:
                bar.setRange(0, 0)          # busy indicator
            else:
                bar.setRange(0, 100)
                bar.setValue(int(job.progress or 0))
        cancel = self.tree.itemWidget(item, 4)
        if cancel is not None:
            cancel.setEnabled(job.active)

    def clear_finished(self):
        for job, item in list(self.items.items()):
            if not job.active:
                self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(item))
                del self.items[job]
        self.manager.clear_finished()


class LogView(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setMaximumBlockCount(5000)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

    def append_line(self, text: str):
        self.appendPlainText(text)
