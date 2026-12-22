"""Runs program installs as background jobs (V7.3) and tells the setup window and Settings → Programs when anything
changes. One install per group at a time (ffmpeg and ffprobe are one group). The work itself is ``app.setup.install``,
imported only when an install starts, so nothing of it is loaded while the window starts.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from core import programs, settings
from core.jobs import DONE, Job
from core.toolkit import Context

from . import sources, texts

TOOL = 'Setup'          # the jobs' tool name in Activity


def missing_programs(unit: str) -> list[str]:
    """The group's programs that are not found anywhere (fast: nothing is started)."""
    return programs.missing(sources.UNITS[unit])


def can_install(unit: str) -> bool:
    return sources.recipe(unit) is not None


def broken_path(program: str) -> str:
    """The path set in Settings for a program when that path no longer leads anywhere, else ''."""
    configured = (settings.current().get('tool_paths') or {}).get(program) or ''
    if configured and programs.find(program) is None:
        return configured
    return ''


class Installs(QObject):
    """``progress``: a running install moved on; ``changed``: one started or ended (look at every program again)."""
    progress = Signal()
    changed = Signal()

    def __init__(self, ctx: Context, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self._jobs: dict[str, Job] = {}

    def job(self, unit: str) -> Job | None:
        """The group's latest install job (running or ended), if there was one."""
        return self._jobs.get(unit)

    def running(self, unit: str) -> bool:
        job = self._jobs.get(unit)
        return job is not None and job.active

    def start(self, unit: str) -> Job:
        """Install the group's missing programs in the background (a running install is returned as it is)."""
        if self.running(unit):
            return self._jobs[unit]

        def work(job):
            from . import install            # loaded only now: it brings the internet and zip code along
            wanted = [name for name in missing_programs(unit) if programs.installed(name) is None]
            return install.install(unit, only=wanted, cancel=job.token, report=job.report, log=job.log)

        job = self.ctx.jobs.submit(texts.JOB_TITLE.format(unit=texts.UNIT_NAMES[unit]), TOOL, work, start=False)
        job.changed.connect(self.progress)
        job.finished.connect(self._ended)
        self._jobs[unit] = job
        self.changed.emit()             # first: a job that ends at once must have been seen running (Settings)
        job.start()
        return job

    def cancel(self, unit: str) -> None:
        job = self._jobs.get(unit)
        if job is not None:
            job.cancel()

    def _ended(self, _result=None):
        """A job ended (on the window's thread). After an install, a Settings path that no longer exists is
        cleared, so the app's new copy is the one used (``core.proc.exe`` stops at a set path)."""
        for unit, job in list(self._jobs.items()):
            if job.active or getattr(job, 'setup_handled', False):
                continue
            job.setup_handled = True
            if job.state == DONE:
                self._clear_broken_paths(unit)
        self.changed.emit()

    def _clear_broken_paths(self, unit: str) -> None:
        paths = dict(self.ctx.settings.get('tool_paths') or {})
        cleared = False
        for program in sources.UNITS[unit]:
            gone = broken_path(program)
            if gone and programs.installed(program) is not None:
                paths[program] = ''
                cleared = True
                self.ctx.log(texts.LOG_CLEARED_PATH.format(program=program, path=gone))
        if cleared:
            self.ctx.settings.set('tool_paths', paths)
