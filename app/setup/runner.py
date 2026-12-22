"""Runs program installs as background jobs (V7.3) and tells the setup window and Settings → Programs when anything
changes. One install per group at a time (ffmpeg and ffprobe are one group). The work itself is ``app.setup.install``,
imported only when an install starts, so nothing of it is loaded while the window starts.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from core import programs, settings
from core.jobs import DONE, FAILED, Job
from core.toolkit import Context

from . import sources, texts

TOOL = 'Setup'          # the jobs' tool name in Activity
# What the app can do for a program now (``Installs.offer``); '' = nothing
INSTALL, REINSTALL, UPDATE = 'install', 'reinstall', 'update'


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
    """``progress``: a running install moved on; ``changed``: one started or ended (look at every program again);
    ``checked``: the list of programs that do not start changed (v.8.10.0)."""
    progress = Signal()
    changed = Signal()
    checked = Signal()

    def __init__(self, ctx: Context, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self._jobs: dict[str, Job] = {}
        self.broken: set[str] = set()       # programs that are there but did not start when last checked
        self.newest: set[str] = set()       # programs that were the newest version when this run of the app got them
        self._ends: dict[str, list] = {}    # group → who asked for its update from another page (``update``)

    def set_broken(self, names) -> None:
        """A check (Settings, or after start-up) found: these programs are there but do not start."""
        broken = set(names)
        if broken != self.broken:
            self.broken = broken
            self.checked.emit()

    def offer(self, program: str) -> str:
        """What the app can do for a program: INSTALL one that is missing, REINSTALL a copy of its own that does not
        start, or UPDATE its own copy (yt-dlp: any copy found by itself, because an old one stops working). A path set
        in Settings that works or not is the owner's choice and left alone. Fast: nothing is started."""
        if not can_install(sources.unit_of(program)):
            return ''
        if programs.find(program) is None:
            return INSTALL
        if (settings.current().get('tool_paths') or {}).get(program):
            return ''
        own = programs.installed(program) is not None
        if program in self.broken:
            return REINSTALL if own else INSTALL
        return UPDATE if own or program == 'yt-dlp' else ''

    def needed(self, unit: str) -> list[str]:
        """The group's programs that have to be installed (again) before they work."""
        missing = missing_programs(unit)
        return [name for name in sources.UNITS[unit] if name in missing or name in self.broken and self.offer(name)]

    def job(self, unit: str) -> Job | None:
        """The group's latest install job (running or ended), if there was one."""
        return self._jobs.get(unit)

    def running(self, unit: str) -> bool:
        job = self._jobs.get(unit)
        return job is not None and job.active

    def start(self, unit: str, update: bool = False) -> Job:
        """Install the group's missing and broken programs in the background, or with ``update`` get the newest version
        of the ones the app may update (a running install is returned as it is). The app's own copy is only replaced by
        a new one that was downloaded, checked and started first (``install``)."""
        if self.running(unit):
            return self._jobs[unit]
        # A program whose path in Settings is gone may still have its own copy here: that one is not downloaded again
        wanted = [name for name in self.needed(unit) if name in self.broken or programs.installed(name) is None]
        if update:
            wanted = [name for name in sources.UNITS[unit] if name in wanted or self.offer(name) == UPDATE]

        def work(job):
            from . import install            # loaded only now: it brings the internet and zip code along
            placed = install.install(unit, only=wanted, replace=True, newest=update, cancel=job.token,
                                     report=job.report, log=job.log)
            job.setup_new = bool(placed)
            return placed

        title = texts.JOB_TITLE_UPDATE if update else texts.JOB_TITLE
        job = self.ctx.jobs.submit(title.format(unit=texts.UNIT_NAMES[unit]), TOOL, work, start=False)
        job.setup_programs = wanted
        job.changed.connect(self.progress)
        job.finished.connect(self._ended)
        self._jobs[unit] = job
        self.changed.emit()         # before it starts: one that ends at once must have been seen running (v.8.10.0)
        job.start()
        return job

    def update(self, program: str, ended) -> bool:
        """``Context.update_program``: Update, asked for from another page; ``ended(message, failed)`` hears how it went.
        False when the app leaves that copy alone (a path set in Settings) or has no download for this computer."""
        if not self.offer(program):
            return False
        unit = sources.unit_of(program)
        self._ends.setdefault(unit, []).append(ended)
        self.start(unit, update=True)
        return True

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
                self.broken -= set(job.setup_programs)
                self.newest |= set(job.setup_programs)
                self._clear_broken_paths(unit)
            message = job.error
            if job.state == DONE:
                message = (texts.UPDATED if job.setup_new else texts.ALREADY_NEWEST).format(unit=texts.UNIT_NAMES[unit])
            for ended in self._ends.pop(unit, []):
                ended(message, job.state == FAILED)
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
