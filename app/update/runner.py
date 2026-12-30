"""The update's state for the window (V7.45): checking (the quiet check a few seconds after start-up, as often as Settings
says, and Check for updates), the update job, the restart, and what the last update reported. The work is in
``prepare.py`` and ``swap.py`` (no Qt), loaded only when used (start-up rule); checks run on a plain thread, the
update as a Job (Activity shows it).

Only a packaged copy for which GitHub has a download (Windows, Apple silicon Mac) updates itself; the source version
is updated with git, so it never checks (``supported``).

What the app's own check finds (never one asked for with Check for updates, v.8.36.0) is made ready in the background unless Settings says "Just tell me" (v.8.34.0, ``get_ready``): the same job as
the Update button's, but it never opens a window. When it is done ``ready_quietly`` lets the window show its question as a strip
that takes no focus. A problem is only logged, and the next check that finds the release tries again.
"""
from __future__ import annotations

import dataclasses
import os
import threading
import time
import traceback

from PySide6.QtCore import QObject, QTimer, Signal

from core import __version__, shown_version
from core.errors import MultitoolError
from core.jobs import CANCELLED, DONE, Job
from core.toolkit import Context

from . import releases, texts, where

TOOL = 'Updates'                    # the job's tool name in Activity
QUIET_CHECK_MS = 5000               # the quiet check waits this long after start-up (never slows it down)
AGAIN_MS = 3 * 3600 * 1000          # an app left open for weeks looks again this often whether it is time (v.8.10.0)
CHECKED_KEY = 'update_checked'      # settings.json: when the app last asked GitHub (seconds since 1970)
FOUND_KEY = 'update_found'          # settings.json: the newer release found then (or None)
EVERY_KEY, THEN_KEY = 'update_every', 'update_then'     # settings.json: how often, and what then (releases.EVERY, releases.THEN)
UNDER_WAY_KEY = 'update_under_way'  # settings.json: the version being made ready in the background ('': none)

IDLE, CHECKING, CURRENT, AVAILABLE, FAILED, RUNNING, READY = (
    'idle', 'checking', 'current', 'available', 'failed', 'running', 'ready')


class Updates(QObject):
    """``changed``: anything Settings → General → Updates shows; ``note_changed``: the bottom-bar note; ``ready``: an update is
    downloaded and tested (ask to restart); ``restart_wanted``: "Restart now" was chosen (the window closes)."""
    changed = Signal()
    note_changed = Signal()
    ready = Signal()
    ready_quietly = Signal()            # the same, made ready in the background: ask without getting in the way
    restart_wanted = Signal()
    _checked = Signal(object, object, bool, list)       # release or None, error text or None, quiet, log lines
    _swept = Signal(list)
    _looked = Signal(object, list)                      # what find_ready found, log lines
    _replaceable = Signal(object, object)               # the release to get ready, why the app cannot be replaced or None

    def __init__(self, ctx: Context, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.copy = where.this_copy()
        self.supported = self.copy is not None and releases.this_system() is not None
        self.state = IDLE
        self.release: releases.Release | None = None
        self.message, self.message_role = '', 'dim'
        self.blocked = False                # the app's folder cannot be replaced: offer the releases page
        self.job: Job | None = None
        self.prepared = None                # a prepare.Prepared once an update is ready
        self.from_earlier = False           # it was made ready before this start (v.8.10.0)
        self._look_done = False
        self._first_check_done = False      # since this start
        self.background = False             # the job was started by the app itself, not with Update
        self.note, self.note_role = '', 'dim'
        self._checked.connect(self._on_checked)
        self._swept.connect(self._log_lines)
        self._looked.connect(self._on_looked)
        self._replaceable.connect(self._on_replaceable)
        ctx.settings.on_change(self._setting_changed)
        self._load_found()

    # ----- start-up -----
    def startup(self):
        """A moment after the window is up (``app.main``; never in the start-up check or the tests): confirm a
        finished update to its helper, show what the last update reported, then the quiet check a few seconds later."""
        self.after_update()
        QTimer.singleShot(QUIET_CHECK_MS, self.quiet_check)
        again = QTimer(self)
        again.timeout.connect(self.quiet_check)
        again.start(AGAIN_MS)

    def after_update(self):
        from . import swap
        started = swap.confirm_started(__version__)
        if started:
            self.message = texts.STATUS_UPDATED.format(old=started.get('from'), new=__version__)
            self.message_role = 'ok'
            self._set_note(texts.NOTE_UPDATED.format(version=shown_version()))
            self.ctx.log(self.message)
        result = swap.take_result()
        if result is not None:
            self.ctx.log(texts.LOG_RESULT.format(old=result.old_version, new=result.new_version,
                                                 message=result.message))
            for line in result.log:
                self.ctx.log(texts.LOG_HELPER_LINE.format(line=line))
            if result.code == 'unconfirmed':
                self.message, self.message_role = result.message, 'dim'
            elif result.code != 'ok':
                self.message = texts.STATUS_NOT_FINISHED.format(new=result.new_version, reason=result.message)
                self.message_role = 'error'
                self._set_note(texts.NOTE_NOT_FINISHED.format(version=result.new_version), 'error')
        self.changed.emit()

    def _load_found(self):
        """A newer release found by an earlier check (kept in settings.json) shows without asking GitHub again."""
        found = self.ctx.settings.get(FOUND_KEY)
        if not self.supported or not isinstance(found, dict):
            return
        try:
            release = releases.Release(**found)
        except TypeError:
            return
        if releases.newer(release.version, __version__):
            self._show_available(release)

    # ----- what Settings says (v.8.34.0) -----
    @property
    def every(self) -> str:
        chosen = self.ctx.settings.get(EVERY_KEY)
        return chosen if chosen in releases.EVERY else releases.USUAL_EVERY

    @property
    def then(self) -> str:
        chosen = self.ctx.settings.get(THEN_KEY)
        return chosen if chosen in releases.THEN else releases.GET_READY

    def _setting_changed(self, key: str):
        if key == THEN_KEY and self.then == releases.GET_READY:
            try:
                self.get_ready()                # one that was only told about until now
            except RuntimeError:                # the page is gone
                pass

    def _time_to_check(self) -> bool:
        """Once per start, or when long enough has passed since the last check that reached GitHub."""
        first, self._first_check_done = not self._first_check_done, True
        if self.every == releases.AT_START:
            return first
        seconds = releases.EVERY[self.every]
        return seconds is not None and releases.due(self.ctx.settings.get(CHECKED_KEY), time.time(), seconds)

    # ----- checking -----
    def quiet_check(self):
        """As often as Settings says (counted from the last check that reached GitHub, so a start before the internet is up
        tries again at the next start), in the background; problems are only logged. First it looks whether an earlier
        session made the update ready (then Restart now shows at once), and deletes what else an earlier update left
        next to the app."""
        if (not self.supported or self.state in (CHECKING, RUNNING)
                or self.state == READY and not self.from_earlier):
            return
        if not self._look_done and self.state == AVAILABLE:
            self._look_for_ready()          # comes back here when it has looked
            return
        self._sweep()
        if self._time_to_check():
            self._check(quiet=True)
        elif self.release is not None and self.ctx.settings.get(UNDER_WAY_KEY) == self.release.version:
            self.get_ready(again=True)      # the app was closed while it got this one ready: finish that, whatever Settings says

    def _look_for_ready(self):
        self._look_done = True
        release, copy, emit = self.release, self.copy, self._looked.emit

        def work():                             # reads every file of the prepared copy: a second or so
            from . import prepare, swap
            lines, found = [], None
            try:
                found = prepare.find_ready(release, copy, busy=swap.busy, log=lines.append)
            except Exception:
                lines.append(traceback.format_exc())
            try:
                emit(found, lines)
            except RuntimeError:                # the window closed meanwhile
                pass
        threading.Thread(target=work, name='update-look', daemon=True).start()

    def _on_looked(self, found, lines: list):
        self._log_lines(lines)
        if found is not None and self.state in (AVAILABLE, CHECKING):       # not when Update was pressed meanwhile
            self.prepared, self.from_earlier = found, True
            if self.state == AVAILABLE:
                if self.message_role == 'error':        # why the last try did not finish stays readable
                    self.state = READY
                else:
                    self._show_ready()
                self.changed.emit()
        self.quiet_check()

    def check_now(self):
        """Check for updates (the button)."""
        if not self.supported or self.state in (CHECKING, RUNNING):
            return
        self.state, self.message, self.message_role = CHECKING, texts.STATUS_CHECKING, 'dim'
        self.changed.emit()
        self._check(quiet=False)

    def _check(self, quiet: bool):
        self._first_check_done = True
        emit = self._checked.emit

        def work():
            from . import prepare
            lines = []
            try:
                found = prepare.check(prepare.source(lines.append), __version__, lines.append)
                result = (found, None)
            except MultitoolError as error:
                result = (None, str(error))
            except Exception as error:          # unexpected: logged with its details, the app carries on
                lines.append(traceback.format_exc())
                result = (None, f'{type(error).__name__}: {error}')
            try:
                emit(result[0], result[1], quiet, lines)
            except RuntimeError:                # the window closed meanwhile
                pass
        threading.Thread(target=work, name='update-check', daemon=True).start()

    def _on_checked(self, release, error, quiet: bool, lines: list):
        self._log_lines(lines)
        if error is not None:
            self.ctx.log(texts.LOG_CHECK_FAILED.format(reason=error))
        else:
            self.ctx.settings.set(CHECKED_KEY, time.time())
        if self.state == RUNNING or self.state == READY and not self.from_earlier:      # only the log changes
            return
        if error is not None:
            if not quiet:
                self.state, self.message_role = READY if self.prepared else FAILED, 'error'
                self.message = texts.STATUS_CHECK_FAILED.format(reason=error)
                self.changed.emit()
            return
        self.blocked = False
        if release is None:
            self.ctx.settings.set(FOUND_KEY, None)
            self.release = self.prepared = None
            self.state = CURRENT
            now = time.localtime()
            when = texts.WHEN.format(day=now.tm_mday, month=texts.MONTHS[now.tm_mon - 1],
                                     time=time.strftime('%H:%M', now))
            self.message, self.message_role = texts.STATUS_NEWEST.format(when=when), 'dim'
            if self.note and self.note_role != 'error':
                self._set_note('')
        else:
            self.ctx.settings.set(FOUND_KEY, dataclasses.asdict(release))
            ready = self.prepared.release if self.prepared else None
            if ready is None or (ready.version, ready.sha256) != (release.version, release.sha256):
                self.prepared = None            # none, or an older one: the newest is offered
                self._show_available(release)
                if quiet:                       # the button only looks: installing is then the person's own press on Update
                    self.get_ready()
            elif self.state != READY:
                self.release = release
                self._show_ready()
        self.changed.emit()

    def _show_available(self, release):
        self.release, self.state = release, AVAILABLE
        self.message, self.message_role = texts.STATUS_AVAILABLE.format(version=release.version), 'ok'
        self._set_note(texts.NOTE_AVAILABLE.format(version=release.version))

    def _show_ready(self):
        version = self.prepared.release.version
        self.state = READY
        self.message, self.message_role = texts.STATUS_READY.format(version=version), 'ok'
        self._set_note(texts.NOTE_READY.format(version=version))

    # ----- updating -----
    def get_ready(self, again: bool = False):
        """Make the release found ready in the background, if Settings says so (``again``: it was under way already). Where
        the app's folder cannot be replaced it is only told about."""
        if self.state != AVAILABLE or not (again or self.then == releases.GET_READY):
            return
        release, copy, emit = self.release, self.copy, self._replaceable.emit

        def work():
            from . import prepare
            try:
                problem = prepare.cannot_write(copy)
            except Exception as error:
                problem = f'{type(error).__name__}: {error}'
            try:
                emit(release, problem)
            except RuntimeError:                # the window closed meanwhile
                pass
        threading.Thread(target=work, name='update-may', daemon=True).start()

    def _on_replaceable(self, release, problem):
        if self.state != AVAILABLE or release is not self.release:      # Update was pressed meanwhile
            return
        if not problem:
            self.start_update(background=True)
            return
        self.ctx.settings.set(UNDER_WAY_KEY, '')
        self.ctx.log(texts.LOG_ONLY_TOLD.format(version=release.version, reason=problem))
        self.blocked = True
        self.message = f'{texts.STATUS_AVAILABLE.format(version=release.version)} {problem}'
        self.changed.emit()

    def start_update(self, background: bool = False) -> Job | None:
        """Download, check and test the release found, as a background job (Cancel stops it; nothing is left).
        ``background``: the app does it by itself; closing the app then stops it without a question, and the next start goes on."""
        if self.release is None or self.copy is None or self.state in (RUNNING, READY):
            return None
        release, copy = self.release, self.copy

        def work(job):
            from . import prepare
            problem = prepare.cannot_write(copy)
            if problem:
                raise prepare.CannotReplace(problem)
            return prepare.prepare(release, copy, web=prepare.source(job.log), cancel=job.token, report=job.report,
                                   log=job.log)

        job = self.ctx.jobs.submit(texts.JOB_TITLE.format(version=release.version), TOOL, work, start=False,
                                   ask_before_close=not background)
        job.quiet = background
        job.changed.connect(self.changed)
        job.finished.connect(lambda _result, job=job: self._update_ended(job))
        self.job, self.state, self.blocked, self.background = job, RUNNING, False, background
        if background:
            self.ctx.settings.set(UNDER_WAY_KEY, release.version)
        self.message, self.message_role = texts.STEP_DOWNLOADING_SIZE_UNKNOWN.format(done=0), 'dim'
        job.start()
        self.changed.emit()
        return job

    def cancel(self):
        if self.job is not None and self.job.active:
            self.job.cancel()

    def _update_ended(self, job: Job):
        from . import prepare
        if job is not self.job:
            return
        if self.ctx.settings.get(UNDER_WAY_KEY):
            self.ctx.settings.set(UNDER_WAY_KEY, '')
        if job.state == DONE and isinstance(job.result, prepare.Prepared):
            self.prepared, self.from_earlier = job.result, False
            self._show_ready()
            self.changed.emit()
            (self.ready_quietly if self.background else self.ready).emit()
            return
        if isinstance(job.result, prepare.Prepared):        # cancelled after it was ready: nothing may stay behind
            work = job.result.work
            threading.Thread(target=prepare.remove_tree, args=(work,), daemon=True).start()
        self.state = AVAILABLE if self.release is not None else IDLE
        if job.state == CANCELLED:
            self.message, self.message_role = texts.STATUS_CANCELLED, 'dim'
        else:
            self.blocked = isinstance(job.problem, prepare.CannotReplace)
            reason = job.error or job.message
            self.message = reason if self.blocked else texts.STATUS_FAILED.format(reason=reason)
            self.message_role = 'error'
            if self.background and self.release is not None:        # nobody asked for it: the log says why, the page offers Update
                self.ctx.log(texts.LOG_LATER.format(version=self.release.version, reason=reason))
                if not self.blocked:
                    self._show_available(self.release)
        self.changed.emit()

    def restart_now(self):
        if self.state == READY:
            self.restart_wanted.emit()

    def finish(self, **timeouts):
        """Start the finishing step (it waits for this copy to close). Raises UpdateFailed if it cannot start."""
        from . import prepare, swap
        prepared = self.prepared
        if prepared is None or self.copy is None:
            raise prepare.UpdateFailed(texts.HELPER_FAILED.format(reason='no update is ready'))
        plan = swap.Plan(pid=os.getpid(), install=prepared.copy.folder, new=prepared.new, work=prepared.work,
                         old_version=__version__, new_version=prepared.release.version,
                         start=(str(where.program_in(prepared.copy.folder)),))
        helper = swap.start_helper(plan, prepare.child_env(prepared.copy.folder), **timeouts)
        self.ctx.log(texts.LOG_HELPER.format(script=plan.script, folder=plan.install))
        return helper

    def abort_finish(self, helper):
        """The window stayed open after all (its close was refused): stop the finishing step again."""
        from . import swap
        try:
            helper.kill()
        except OSError:
            pass
        try:
            (swap.state_folder() / swap.RUNNING).unlink()
        except OSError:
            pass

    def finish_failed(self, error: str):
        self.message, self.message_role = error, 'error'
        self.changed.emit()

    # ----- leftovers, the bottom bar -----
    def _sweep(self):
        copy, keep, emit = self.copy, self.prepared.work if self.prepared else None, self._swept.emit

        def work():
            from . import prepare, swap
            lines = []
            try:
                prepare.sweep(copy, keep=keep, busy=swap.busy, log=lines.append)
            except Exception:
                lines.append(traceback.format_exc())
            if lines:
                try:
                    emit(lines)
                except RuntimeError:
                    pass
        if copy is not None:
            threading.Thread(target=work, name='update-sweep', daemon=True).start()

    def _log_lines(self, lines: list):
        for line in lines:
            self.ctx.log(line)

    def _set_note(self, text: str, role: str = 'dim'):  # role: 'error' when it is about a failed update
        self.note, self.note_role = text, role
        self.note_changed.emit()
