"""The move's state for the window: where this copy stands, the job, the restart, and what the new copy says when it has arrived. The work is in
``work.py`` and ``arrive.py`` (no Qt), loaded when it is used."""
from __future__ import annotations

import threading
import traceback
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from core import __version__, applog, system
from core.errors import MultitoolError
from core.jobs import DONE, Job
from core.toolkit import Context

from .. import launch
from ..update import where
from . import note, place, texts

SAID_KEY = 'move_said'                  # settings.json: the line that offers it was shown, or setup asked: it is not said again
KEEP_KEY = 'move_keep'                  # settings.json: copies somebody wants to keep
TOOL = 'settings'
MOVE_THEN = 'open_with'                 # in a note's ``then``: setup's switch for the audio files was turned on, and the new copy does it


def named(text: str, **more) -> str:
    """A text with the names this system uses for the place and the bin."""
    mac = system.IS_MAC
    return text.format(place=texts.PLACE_MAC if mac else texts.PLACE, bin=texts.BIN_MAC if mac else texts.BIN, **more)


def this_copy() -> where.Copy | None:
    """The packaged copy that runs, by where it really is: macOS runs a download from a random place until somebody moves it."""
    copy = where.this_copy()
    if copy is not None and place.translocated(copy.folder) and (real := launch.original_bundle(copy.folder)) is not None:
        return where.Copy(real, where.program_in(real))
    return copy


def setup_waits() -> note.Note | None:
    """Setup was open when the app moved, or tried to: it goes on in this copy."""
    copy, said = this_copy(), note.read()
    if copy is None or said is None or said.then.get('setup') is not True:
        return None
    if said.step == note.FAILED:
        return said if said.source and place.same(said.source, copy.folder) else None
    return note.for_copy(copy.folder, __version__)


class Mover(QObject):
    """``changed``: something the row in Settings or setup shows. ``failed(sentence)``: the app stays where it is. ``close_wanted``: a tested copy
    waits, and the window may close (``MainWindow.restart_for_move``). ``tell(kind, what)``: a line for the window (``panel.show``)."""
    changed = Signal()
    failed = Signal(str)
    close_wanted = Signal()
    tell = Signal(str, object)
    said = Signal(str)                      # words for the bottom bar
    _looked = Signal(str, object)

    def __init__(self, ctx: Context, parent=None):
        super().__init__(parent)
        self.ctx, self.copy = ctx, this_copy()
        self.standing = place.standing(self.copy) if self.copy is not None else place.THERE
        self.there = None                   # a ``work.There``, once it was looked at
        self.job: Job | None = None
        self.ready = None                   # a ``work.Ready``
        self.then: dict = {}
        self._looked.connect(self._on_looked)

    @property
    def offered(self) -> bool:
        """Whether this copy could be moved at all."""
        return self.standing != place.THERE

    @property
    def usual(self) -> bool:
        """Whether that is what most people want here. Not on a stick or another drive: somebody keeps it there on purpose."""
        return self.standing == place.LOOSE

    @property
    def working(self) -> bool:
        return self.job is not None and self.job.active or self.ready is not None

    # ----- the start -----
    def startup(self):
        """A moment after the window is there (``app.main``): this copy has just arrived in its place, or a move was cut off, or it is offered."""
        if self.copy is None:
            return
        said = note.for_copy(self.copy.folder, __version__)
        if said is not None:
            self._arrived(said)
            return
        offer = self.usual and self.ctx.settings.get(SAID_KEY) is not True

        def look():
            from . import work
            words, there = '', None
            try:
                words = work.recover(self.copy.folder)
                there = work.look(self.copy) if offer else None
            except MultitoolError:
                pass                            # something else has its place: nothing to offer
            except Exception:
                applog.write('A look at the app\'s place failed:\n' + traceback.format_exc())
            try:
                self._looked.emit(words, there)
            except RuntimeError:                # the window closed meanwhile
                pass
        threading.Thread(target=look, name='move-look', daemon=True).start()

    def _on_looked(self, words: str, there):
        self.there = there
        if words:
            self.tell.emit('stays', words)
        elif there is not None:
            self.tell.emit('offer', there)

    def look_again(self):
        """For the row in Settings: what is in the app's place. Quick."""
        from . import work
        try:
            self.there = work.look(self.copy)
        except (MultitoolError, OSError):
            self.there = None

    # ----- moving -----
    def start(self, then: dict | None = None) -> Job | None:
        """``then``: what goes on in the new copy (``note.Note.then``)."""
        if self.copy is None or not self.offered:
            return None
        if self.working:                        # it was asked for elsewhere already: what was chosen here goes along
            self.then = then or self.then
            return self.job
        if self.ctx.jobs.active():
            self.failed.emit(texts.AT_WORK)
            return None
        self.then, copy = then or {}, self.copy
        self.ctx.settings.set(SAID_KEY, True)

        def run(job):
            from . import work
            return work.prepare(copy, cancel=job.token, report=job.report, log=job.log)
        job = self.job = self.ctx.jobs.submit(named(texts.JOB), TOOL, run, start=False)
        job.changed.connect(self.changed)
        job.finished.connect(lambda _result, job=job: self._prepared(job))
        job.start()
        self.changed.emit()
        return job

    def _prepared(self, job: Job):
        self.job = None
        if job.state != DONE:
            self.failed.emit(job.error or '')
        else:
            self.ready = job.result
            self.close_wanted.emit()
        self.changed.emit()

    def stay(self):
        """The window stayed open (somebody said no to closing): the copy that waits is thrown away."""
        ready, self.ready = self.ready, None
        if ready is not None and ready.work is not None:
            from ..update.prepare import remove_tree
            threading.Thread(target=remove_tree, args=(ready.work,), name='move-drop', daemon=True).start()
        self.failed.emit('')
        self.changed.emit()

    def go(self, **options) -> bool:
        """The window is closed and no other start is listened to. False: this copy must come back; the note tells it why."""
        from . import work
        ready = self.ready
        try:
            said = work.put_in_place(ready, self.then)
            if work.start_there(ready, said, **options):
                return True
            why = texts.DID_NOT_START
        except MultitoolError as error:
            why = str(error)
        except OSError as error:
            applog.write(f'The app could not be moved: {type(error).__name__}: {error}')
            why = texts.NOT_FINISHED
        if (left := note.read()) is not None and left.step != note.FAILED:
            return False                        # the older copy could not be put back yet: that note is needed for it, and says enough
        try:
            note.write(note.Note(note.FAILED, str(self.copy.folder), why=why, then=self.then))
        except OSError:
            pass                                # then it comes back without a word
        return False

    # ----- arrived -----
    def _arrived(self, said: note.Note):
        from . import arrive
        try:
            arrive.confirm(said)
        except OSError as error:                # the old copy waits a while, then it ends as well
            applog.write(f'The start could not be confirmed: {type(error).__name__}')
        copy = self.copy

        def done(result):
            if result is not None:
                self.tell.emit('opened' if said.step == note.OPENED else 'arrived', result if said.step != note.OPENED else Path(said.source or '.'))
            self.changed.emit()
        self.ctx.jobs.submit(texts.JOB_ARRIVED, TOOL, lambda job: arrive.settle(said, copy), on_done=done, ask_before_close=False)

    # ----- a copy that is not needed any more -----
    def unneeded(self, other: where.Copy) -> bool:
        from . import arrive, files
        kept = self.ctx.settings.get(KEEP_KEY)
        if isinstance(kept, list) and str(other.folder) in kept or place.translocated(other.folder) or not arrive.may_go(other.folder, self.copy):
            return False
        from ..update import releases
        version = files.version_of(other.folder)
        return place.standing(other) == place.LOOSE and bool(version) and releases.version_key(version) is not None and not releases.newer(version, __version__)

    def offers_removal(self, folder: Path) -> bool:
        return self.unneeded(where.Copy(folder, where.program_in(folder)))

    def keep(self, folder: Path):
        kept = self.ctx.settings.get(KEEP_KEY)
        self.ctx.settings.set(KEEP_KEY, [*(kept if isinstance(kept, list) else [])[-9:], str(folder)])

    def remove(self, folder: Path):
        from . import arrive
        copy = self.copy
        self.ctx.jobs.submit(named(texts.JOB_REMOVE), TOOL, lambda job: arrive.remove(folder, copy),
                             on_done=lambda result: self.tell.emit('removed', result) if result is not None else None, ask_before_close=False)
