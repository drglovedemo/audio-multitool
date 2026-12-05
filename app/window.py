"""Main window: a tab per tool, Settings, and the Activity / Log panel at the bottom."""
from __future__ import annotations

import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (QHBoxLayout, QMainWindow, QPlainTextEdit, QSplitter, QTabWidget, QVBoxLayout,
                               QWidget)

from core import proc, safety, settings
from core.bus import Bus
from core.errors import MultitoolError
from core.jobs import JobManager
from core.theme import app_icon
from core.toolkit import Context
from core.widgets import button, confirm, label, page, show_in_explorer

from . import registry
from .activity import ActivityPanel, LogView
from .settings_page import SettingsPage


class LogSink(QObject):
    """Thread-safe log: any thread may call write(); lines are shown on the GUI thread."""
    line = Signal(str)

    def write(self, text: str):
        self.line.emit(str(text))


class ToolError(QWidget):
    """Shown in place of a tool that failed to load. Other tools keep working."""

    def __init__(self, name: str, details: str):
        super().__init__()
        page(self)
        layout = QVBoxLayout(self)
        layout.addWidget(label(f'The “{name}” tool could not be loaded. The other tools still work.', 'error', True))
        text = QPlainTextEdit(details)
        text.setReadOnly(True)
        layout.addWidget(text, 1)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Audio Multitool')
        self.setWindowIcon(app_icon())
        self.resize(1440, 920)
        self.setMinimumSize(1100, 720)
        self.setAcceptDrops(True)

        self.sink = LogSink()
        self.log_view = LogView()
        self.sink.line.connect(self.log_view.append_line)
        self.settings = settings.current()
        self.bus = Bus()
        self.jobs = JobManager(log=self.sink.write)
        self.ctx = Context(settings=self.settings, jobs=self.jobs, bus=self.bus, log=self.sink.write,
                           guard=safety.current_guard)
        self.tool_widgets: dict[str, QWidget] = {}

        central = QWidget()
        page(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(14, 10, 14, 8)
        header = QHBoxLayout()
        title = label('Audio Multitool', 'title')
        header.addWidget(title)
        header.addWidget(label('download · tag · convert · edit — originals are never changed', 'dim'))
        header.addStretch()
        self.output_label = label('', 'dim')
        header.addWidget(self.output_label)
        header.addWidget(button('Open output folder', lambda: show_in_explorer(self.ctx.guard().root)))
        outer.addLayout(header)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.bottom = QTabWidget()
        self.bottom.setDocumentMode(True)
        self.bottom.addTab(ActivityPanel(self.jobs), 'Activity')
        self.bottom.addTab(self.log_view, 'Technical log')
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(self.tabs)
        splitter.addWidget(self.bottom)
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([700, 170])
        outer.addWidget(splitter, 1)
        self.setCentralWidget(central)

        self.load_tools()
        self.tabs.addTab(SettingsPage(self.ctx), 'Settings')
        self.bus.show_tool.connect(self.show_tool)
        self.bus.files.connect(self.route_files)
        self.settings.on_change(lambda key: QTimer.singleShot(0, self.update_output_label))
        self.update_output_label()
        self.statusBar().showMessage('Ready')
        QTimer.singleShot(200, self.check_programs)

    # ----- tools -----
    def load_tools(self):
        for loaded in registry.discover():
            if loaded.spec is None:
                self.tabs.addTab(ToolError(loaded.name, loaded.error), f'⚠ {loaded.name}')
                self.sink.write(f'Tool {loaded.name} failed to load:\n{loaded.error}')
                continue
            spec = loaded.spec
            try:
                widget = registry.widget_class(spec)(self.ctx)
            except Exception:
                details = traceback.format_exc()
                widget = ToolError(spec.title, details)
                self.sink.write(f'Tool {spec.title} failed to start:\n{details}')
            widget.setProperty('tool_id', spec.id)
            self.tool_widgets[spec.id] = widget
            index = self.tabs.addTab(widget, spec.title)
            if spec.description:
                self.tabs.setTabToolTip(index, spec.description)

    def show_tool(self, tool_id: str):
        widget = self.tool_widgets.get(tool_id)
        if widget is not None:
            self.tabs.setCurrentWidget(widget)

    def route_files(self, target: str, paths: list):
        widget = self.tool_widgets.get(target)
        handler = getattr(widget, 'accept_files', None)
        if handler is None:
            self.sink.write(f'No tool “{target}” to receive {len(paths)} item(s).')
            return
        try:
            handler(paths)
        except Exception:
            self.sink.write(traceback.format_exc())

    # ----- drag and drop (files, folders or web links) -----
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() or event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event):
        data = event.mimeData()
        local, web = [], []
        for url in data.urls():
            (local if url.isLocalFile() else web).append(url.toLocalFile() if url.isLocalFile() else url.toString())
        if not data.hasUrls() and data.hasText():
            web = [line.strip() for line in data.text().splitlines() if line.strip().startswith('http')]
        current = self.tabs.currentWidget()
        if web:
            self.bus.send('downloader', web)
        if local:
            handler = getattr(current, 'accept_files', None)
            if handler:
                handler(local)
            else:
                self.bus.send('library', local)
        event.acceptProposedAction()

    # ----- misc -----
    def update_output_label(self):
        self.output_label.setText(f'Output: {self.ctx.guard().root}')

    def check_programs(self):
        missing = []
        for name in proc.TOOLS:
            try:
                proc.exe(name)
            except MultitoolError:
                missing.append(name)
        if missing:
            self.statusBar().showMessage(f'Missing: {", ".join(missing)} — set their paths in Settings.')
        else:
            self.statusBar().showMessage('ffmpeg, ffprobe and yt-dlp found. Ready.')

    def closeEvent(self, event):
        active = self.jobs.active()
        if active and not confirm(self, 'Audio Multitool',
                                  f'{len(active)} job(s) are still running. Cancel them and close?'):
            event.ignore()
            return
        self.jobs.cancel_all()
        for widget in self.tool_widgets.values():
            check = getattr(widget, 'can_close', None)
            if check and not check():
                event.ignore()
                return
        event.accept()


def install_excepthook(window: MainWindow):
    """Unexpected errors in the window are logged instead of closing the app."""
    def hook(kind, value, tb):
        window.sink.write(''.join(traceback.format_exception(kind, value, tb)))
        window.statusBar().showMessage(f'Unexpected error: {value} (details in the Technical log)')
    sys.excepthook = hook
