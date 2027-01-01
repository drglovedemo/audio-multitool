"""The made-up songs the tour of DJ sets shows (``tour.py``), on a BPM & Key page of their own.

That page is a second ``AnalyzerTab``, laid over the person's while the tour runs and thrown away after it. It is cut off from
everything that lasts: its set is remembered nowhere (``Nowhere``), it cannot start a job, so it never analyzes, orders or saves
(``NoJobs``), its bus leads to no Player, and it is given no output folder. The songs have no files. The person's own page
stays behind it as it is, and goes on with what it was doing."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from PySide6.QtWidgets import QApplication

from core.bus import Bus
from core.toolkit import Context

from . import logic, setlist, setorder, setstore

# (title, artist, BPM, the BPM it could also be, key, Camelot, energy, seconds), in the order the app itself gives them
SONGS = [('Luz de Barrio', 'Marea Baja', 84, None, 'A minor', '8A', 3, 214), ('Callejón', 'Tres Vientos', 86, None, 'E minor', '9A', 4, 198),
         ('Half Moon Dub', 'Ostrander', 87, 174, 'E minor', '9A', 4, 241), ('Slow Current', 'Harbour Kids', 90, None, 'B minor', '10A', 5, 226),
         ('Paper Boats', 'Juno & Vale', 92, None, 'B minor', '10A', 6, 205), ('Terraza', 'Sol Quintero', 94, None, 'C# minor', '12A', 7, 233),
         ('Fuego Lento', 'Casa Norte', 97, None, 'C minor', '5A', 8, 219)]
OUTSIDE = ('Undertow', 'Mira Volt', 96, None, 'G# minor', '1A', 8, 228)        # not in the set: Swap offers it for the last song
NOT_PLACED = ('Interludio', 'Nadia Roldán', None, None, 'A minor', '8A', None, 95)
PINNED, UNSURE, HARD, ASIDE = 0, 2, 6, 7       # places in the set; the song that is not placed comes after them
MIX_WITH = 1                                    # the song whose matches the tour shows


class Nowhere(setstore.Store):
    """A store without a file: nothing is read, nothing is written."""

    def __init__(self):
        self.path, self._unread = None, None
        self._data = {'version': setstore.VERSION, 'name': '', 'songs': [], 'aside': [], 'whole': False, 'saved': []}

    def save(self):
        pass


class NoJobs:
    """The example does no work. Asking for some is a mistake in the tour, and does nothing but say so."""

    def submit(self, title: str, *_args, **_more):
        raise RuntimeError(f'The tour\'s example was asked to work: {title}')


class SeenSettings:
    """The person's settings to look at (where the buttons stand), not to change, and without listening for changes."""

    def __init__(self, settings):
        self._settings = settings

    def get(self, key):
        return self._settings.get(key)

    def section(self, name, *defaults):
        return self._settings.section(name, *defaults)

    def on_change(self, _listener):
        pass


def _no_folder():
    raise RuntimeError('The tour\'s example has no output folder')


def _result(song) -> logic.Result:
    title, artist, bpm, other, key, camelot, energy, seconds = song
    return logic.Result(Path(f'{artist} - {title}.mp3'), bpm=bpm and float(bpm), bpm_alternative=other and float(other),
                        beat_strength=0 if bpm is None else 0.9, key=key, camelot=camelot, key_score=0.9, key_margin=0.9,
                        seconds=float(seconds), energy=energy and float(energy))


def _in_set(song) -> setlist.SetSong:
    result = _result(song)
    return setlist.song(result.path, result, title=song[0], artist=song[1], seconds=song[7])


class Example:
    def __init__(self, page):
        self.page = page                # the person's page
        self.tab = None                 # the example's
        self._shown = None              # what the person's page showed: its list or its set

    @property
    def view(self):
        return self.tab.set_view

    # ----- there and gone again -----
    def begin(self):
        page = self.page
        ctx = Context(settings=SeenSettings(page.ctx.settings), jobs=NoJobs(), bus=Bus(), log=page.ctx.log, guard=_no_folder,
                      tours=SimpleNamespace(start=lambda *_args: None))
        self._shown = page.pages.currentWidget()
        self.tab = tab = type(page)(ctx, parent=page, store=Nowhere())
        page.pages.addWidget(tab)
        tab.under_shown.connect(page.under_shown)       # the sidebar shows where the tour is
        for box, value in ((tab.range_box, logic.AUTOMATIC), (tab.set_view.shape_box, setorder.SLOW_TO_FAST)):
            quiet = box.blockSignals(True)      # (a choice made here would be saved)
            box.setCurrentIndex(max(0, box.findData(value)))
            box.blockSignals(quiet)
        results = [_result(song) for song in (*SONGS, OUTSIDE, NOT_PLACED)]
        tab.analyze = lambda _ids, again=False: None
        tab._loaded(([result.path for result in results], [], {}, {}, 0))
        tab._show_known(dict(zip(tab.entries, results)))
        page.pages.setCurrentWidget(tab)

    def end(self):
        tab, self.tab = self.tab, None
        if tab is None:
            return
        tab.under_shown.disconnect(self.page.under_shown)
        self.page.pages.setCurrentWidget(self._shown)
        self.page.pages.removeWidget(tab)
        tab.hide()
        tab.set_view._keep.stop()
        QApplication.instance().aboutToQuit.disconnect(tab.set_view._leave)
        tab.deleteLater()

    # ----- how the page looks in a step -----
    def songs(self, mix: bool = False):
        """The list of songs, before there is a set; ``mix``: only those that mix with one of them."""
        tab, view = self.tab, self.view
        view.close_swap()
        view.set.__init__()
        view.refresh('')
        tab.table.clearSelection()
        tab.mix_bar.show_all()
        if mix:
            tab.mix_bar.show_for(self.row(MIX_WITH).payload)
        tab._set_enabled()
        self._front(tab.list_page)
        tab.table.scrollToTop()

    def set(self, *, select: int | None = None, decided: bool = False, pinned: bool = False, swap: bool = False):
        """The set of these songs. ``select``: the place of a song; ``decided``: its unsure speed was chosen; ``swap``: with the
        songs that fit better at the selected place."""
        tab, view = self.tab, self.view
        tab.mix_bar.show_all()
        view.close_swap()
        songs = [_in_set(song) for song in SONGS]
        view.set.__init__()
        view.set.put(songs, [_in_set(NOT_PLACED)])
        if decided:
            view.set.count_as(songs[UNSURE].id, songs[UNSURE].found.bpm)
        if pinned:
            view.set.pin([songs[PINNED].id], True)
        view._speeds_changed = False
        view.table.clearSelection()
        view.refresh('')
        self._front(view)
        view.table.scrollToTop()
        if select is not None:
            view.table.go_to([view.set.everything()[select].id])
            if select == ASIDE:
                view.table.scrollToBottom()
        if swap:
            view.swap()

    def _front(self, which):
        """Without the fade between the two: the tour's step changes at once."""
        self.tab.pages.setCurrentWidget(which)
        self.page.under_shown.emit(self.tab.shown_under())
        if self.page.pages.currentWidget() is not self.tab:        # (songs came in from outside meanwhile)
            self.page.pages.setCurrentWidget(self.tab)

    # ----- its rows -----
    def row(self, number: int):
        """A song's row in the list, whatever the list is sorted by."""
        return self.tab.table.song_for(self.tab.entries[number])

    def placed(self) -> list:
        return [self.view.table.topLevelItem(n) for n in range(self.view.table.placed)]
