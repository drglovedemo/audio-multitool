"""Screenshot scenes of the four list pages (Library & Tags, Convert, BPM & Key, Download) with real content: short
tagged songs made with ffmpeg in the scene's temp folder, a selection, unsaved edits, a failed row, long names, a run
in progress. Picked up by ``design/scenes.py``; run ``python design/shots_qt.py --only library-edits,...``.

Development only: nothing here is imported by the app. Scenes never open a dialog (nobody could close it in the
hidden window) and never touch the network: the Download rows are fed to the page the way its download thread does.
"""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

# (file name, tags): the Library's songs, as in the style tile
KHRUANGBIN = {'artist': 'Khruangbin', 'album': 'Con Todo El Mundo', 'date': '2018', 'genre': 'Psychedelic Soul'}
BONOBO = {'artist': 'Bonobo', 'album': 'Migration', 'date': '2017', 'genre': 'Electronic'}
NUJABES = {'artist': 'Nujabes', 'album': 'Modal Soul', 'date': '2005', 'genre': 'Hip Hop'}
LONG_NAME = 'Khruangbin & Leon Bridges - Texas Sun (Official Visualizer) [HQ Audio Remaster 2020].m4a'
SONGS = [
    ('01 Como Me Quieres.flac', dict(KHRUANGBIN, title='Cómo Me Quieres', track='1')),
    ('02 Lady and Man.flac', dict(KHRUANGBIN, title='Lady and Man', track='2')),
    ('03 Maria Tambien.flac', dict(KHRUANGBIN, title='Maria También', track='3')),
    ('04 Evan Finds the Third Room.flac', dict(KHRUANGBIN, title='Evan Finds the Third Room', track='4')),
    ('05 Shades of Man.flac', dict(KHRUANGBIN, title='Shades of Man', track='5')),
    ('06 Rules.flac', dict(KHRUANGBIN, title='Rules', track='6')),
    ('Bonobo - 02 Break Apart.flac', dict(BONOBO, title='Break Apart', track='2')),
    ('Bonobo - 04 Kerala.flac', dict(BONOBO, title='Kerala', track='4')),
    (LONG_NAME, {'title': 'Texas Sun', 'artist': 'Khruangbin & Leon Bridges', 'album': 'Texas Sun', 'track': '1',
                 'date': '2020', 'genre': 'Soul'}),
    ('Nujabes - 01 Feather.mp3', dict(NUJABES, title='Feather', track='1')),
    ('Nujabes - 05 Luv(sic) Part 3.mp3', dict(NUJABES, title='Luv(sic) Part 3', track='5')),
    ('Unknown - track_0042.m4a', {}),
]
FORMATS = {'flac': ['-c:a', 'flac'], 'mp3': ['-c:a', 'libmp3lame', '-b:a', '128k'], 'm4a': ['-c:a', 'aac', '-b:a', '96k']}


# ---------- helpers ----------

def ffmpeg(*args):
    subprocess.run([shutil.which('ffmpeg'), '-hide_banner', '-v', 'error', '-nostdin', '-y', *map(str, args)],
                   check=True, capture_output=True, creationflags=NO_WINDOW)


def songs(temp: Path) -> list[Path]:
    """The scene songs (1 s tones with their tags), made once per run."""
    folder = temp / 'Music'
    folder.mkdir(exist_ok=True)
    made = []
    for number, (name, tags) in enumerate(SONGS):
        path = folder / name
        if not path.exists():
            meta = [arg for key, value in tags.items() for arg in ('-metadata', f'{key}={value}')]
            ffmpeg('-f', 'lavfi', '-i', f'sine=frequency={220 + 40 * number}:sample_rate=44100:duration=1', '-ac', 2,
                   *meta, *FORMATS[path.suffix.lstrip('.')], path)
        made.append(path)
    return made


def cover(temp: Path) -> bytes:
    """A square picture for the cover preview (a dark green to ink gradient)."""
    from core.theme import PALETTE
    teal, ink = (PALETTE[key].replace('#', '0x') for key in ('teal', 'text'))
    path = temp / 'cover.jpg'
    if not path.exists():
        try:
            ffmpeg('-f', 'lavfi', '-i', f'gradients=s=300x300:c0={teal}:c1={ink}:x0=0:y0=0:x1=300:y1=300',
                   '-frames:v', 1, path)
        except subprocess.CalledProcessError:
            ffmpeg('-f', 'lavfi', '-i', f'color=c={teal}:s=300x300', '-frames:v', 1, path)
    return path.read_bytes()


def wait(condition, seconds: float = 30.0):
    from PySide6.QtWidgets import QApplication
    end = time.monotonic() + seconds
    while not condition():
        if time.monotonic() > end:
            raise TimeoutError('scene did not get ready')
        QApplication.processEvents()
        time.sleep(0.02)


# ---------- Library & Tags ----------

def _library(window, temp):
    tab = window.tool_widgets['library']
    window.show_tool('library')
    tab.set_busy(False)
    tab._left_behind = []                           # (library_recovery pretends some)
    tab._show_left_behind()
    tab.can_close = lambda: True                    # the pretend edits must not ask "Close anyway?" at the end
    if len(tab.model.tracks) != len(SONGS):
        tab.model.remove(list(tab.model.tracks))
        tab.load(songs(temp))
        wait(lambda: not tab.busy())
    for track in tab.model.tracks:
        track.revert()
        track.status = ''
    return tab


def _select(tab, rows):
    from PySide6.QtCore import QItemSelection, QItemSelectionModel
    from tools.library.ui import COLUMNS
    selection = QItemSelection()
    for row in rows:
        index = tab.model.index_of(tab.model.tracks[row])
        selection.select(index, index.siblingAtColumn(len(COLUMNS) - 1))
    tab.view.selectionModel().select(selection, QItemSelectionModel.SelectionFlag.ClearAndSelect
                                     | QItemSelectionModel.SelectionFlag.Rows)
    tab.update_editor()


def _edit(tab, rows, key, text):
    _select(tab, rows)
    tab.boxes[key].setText(text)
    tab.field_edited(key, text)


def library_edits(window, temp):
    """Rows, three selected, unsaved edits on two of them, one saved, one failed, a long file name."""
    from tools.library import texts
    tab = _library(window, temp)
    _edit(tab, [10], 'title', 'Luv(sic) Pt. 3')
    _edit(tab, [9, 10], 'genre', 'Jazz Hop')
    tab.model.tracks[7].status = texts.STATUS_SAVED
    tab.model.tracks[11].status = texts.STATUS_FAILED
    tab.refresh()
    _select(tab, [8, 9, 10])
    tab.view.scrollToBottom()
    tab.status.setText('Read 12 songs')


def _library_layout(layout: str, scene=None, more: bool = False):
    """Library's page in one of the button layouts; ``more``: the picture is Minimal's "…" menu."""
    def shown(window, temp):
        from PySide6.QtCore import Qt
        from core.settings import BUTTON_LAYOUT
        tab = window.tool_widgets['library']
        tab.ctx.settings.update_section(BUTTON_LAYOUT, library=layout)
        result = (scene or library_edits)(window, temp)
        if not more:
            return result
        menu = tab.buttons.more.menu
        menu.aboutToShow.emit()
        menu.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        return menu
    return shown


def library_one(window, temp):
    """One song selected, with a new cover waiting to be saved."""
    from tools.library import logic
    tab = _library(window, temp)
    _select(tab, [7])
    logic.set_cover([tab.model.tracks[7]], cover(temp))
    tab.refresh()
    tab.update_editor()


def library_saving(window, temp):
    """Saving in progress: the editor and the tools are greyed out, Cancel shows."""
    from tools.library import texts
    tab = _library(window, temp)
    _edit(tab, [0, 1, 2, 3, 4, 5], 'album', 'Con Todo El Mundo (Deluxe)')
    _select(tab, [0, 1, 2, 3, 4, 5])
    tab.set_busy(True)
    tab.status.setText(texts.SAVING.format(count=6))


# A few songs as they come from the internet: (title, artist)
MESSY = [('Khruangbin - Maria También (Official Video)', 'KhruangbinVEVO'), ('Lady and Man [HD]', 'Khruangbin - Topic'),
         ('Bonobo - Kerala', 'Some Radio Station'), ('', ''), ('FEATHER (FEAT. CISE STARR)', 'NUJABES')]


def _export_window(window, temp, key):
    from PySide6.QtCore import Qt
    from tools.library import logic
    from tools.library.export_ui import ExportDialog
    tab = _library(window, temp)
    _edit(tab, [0, 1], 'album', 'Con Todo El Mundo (Deluxe)')
    dialog = ExportDialog(tab, tab.ctx, logic.TARGETS[key], list(tab.model.tracks), names='track_title')
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    dialog.show()
    return dialog


def library_export(window, temp):
    """The Export for Apple Music window: unsaved edits, names from tags."""
    return _export_window(window, temp, 'apple')


def library_export_spotify(window, temp):
    return _export_window(window, temp, 'spotify')


def library_rename(window, temp):
    """The Rename files… window: new names, one taken, an original, one without tags."""
    from PySide6.QtCore import Qt
    from tools.library import rename
    from tools.library.rename_ui import RenameDialog
    tab = _library(window, temp)
    songs = list(tab.model.tracks)
    seen = rename.Look({rename.key_of(song.path): {} for song in songs[1:]},
                       {rename.key_of(song.path.parent): set() for song in songs}, set())
    rename.look = lambda _paths, _guard: seen           # (the pictures' songs are on no list)
    dialog = RenameDialog(tab, tab.ctx, songs, 'track_artist_title')
    dialog._looked(seen)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    dialog.show()
    return dialog


def library_find(window, temp):
    """Some songs hidden by Find: the counts and the buttons say so."""
    tab = library_edits(window, temp) or window.tool_widgets['library']
    tab.find_bar.box.setText('nujabes')
    tab.find_bar._now()


def library_tidy(window, temp):
    """The Tidy names… window: extras, a channel's name, a guess (no tick), a song without tags."""
    from PySide6.QtCore import Qt
    from tools.library.tidy_ui import TidyDialog
    tab = _library(window, temp)
    chosen = [tab.model.tracks[row] for row in (0, 1, 7, 6, 9)]
    for track, (title, artist) in zip(chosen, MESSY):
        track.current.update(title=title, artist=artist)
    dialog = TidyDialog(tab, list(tab.model.tracks))
    for name in ('capitals', 'album_artist', 'number', 'totals'):
        dialog.switches[name].setChecked(True)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    dialog.show()
    return dialog


def library_recovery(window, temp):
    """The offer after a crash: 12 songs had unsaved edits, some with a new cover."""
    tab = _library(window, temp)
    tab._left_behind = [{'path': str(n), 'cover': 'new'} for n in range(12)]
    tab._show_left_behind()
    _select(tab, [7])


# ---------- Convert ----------

def _converter(window, temp):
    tab = window.tool_widgets['converter']
    window.show_tool('converter')
    wait(lambda: tab.engine is not None)
    tab._set_busy(False)                            # (an earlier scene may have left a pretend run going)
    if len(tab.items) != 6:
        tab.clear_list()
        tab.load(songs(temp)[1:6] + [songs(temp)[8]])
        wait(lambda: not tab.busy() and len(tab.items) == 6)
    return tab


def convert_running(window, temp):
    """A run in progress: one done, one converting, one waiting, one failed; Cancel shows."""
    from core.widgets import PROGRESS_ROLE
    from tools.converter import texts
    from tools.converter.ui import STATUS
    tab = _converter(window, temp)
    for row in range(len(tab.items)):
        tab._song(row).setData(STATUS, PROGRESS_ROLE, None)
    tab._row_status(0, texts.STATUS_DONE_AS.format(name='02 Lady and Man.mp3'))
    tab._row_status(1, texts.STATUS_CONVERTING_PERCENT.format(percent=45))
    tab._row_status(2, texts.STATUS_WAITING)
    tab._row_status(3, texts.STATUS_FAILED_WITH.format(error='the audio stream could not be read'))
    tab._row_status(4, texts.STATUS_WAITING)
    tab._row_status(5, texts.STATUS_CONVERTING_PERCENT.format(percent=12))
    tab.table.songs()[1].setSelected(True)
    tab._set_busy(True)
    tab._say(texts.CONVERTING_FILES.format(count=5))


def convert_done(window, temp):
    """After a run: done rows, a warning, a failure; Play and Send wake up."""
    from core.widgets import PROGRESS_ROLE
    from tools.converter import texts
    from tools.converter.ui import STATUS
    tab = _converter(window, temp)
    names = ['02 Lady and Man.mp3', '03 Maria Tambien.mp3', '04 Evan Finds the Third Room.mp3',
             '05 Shades of Man.mp3', '06 Rules.mp3', 'Texas Sun.mp3']
    for row, name in enumerate(names):
        tab._song(row).setData(STATUS, PROGRESS_ROLE, None)
        tab._row_status(row, texts.STATUS_DONE_AS.format(name=name))
    tab._row_status(2, texts.STATUS_WARNING_AS.format(name=names[2], warnings='the cover was left out'))
    tab._row_status(4, texts.STATUS_FAILED_WITH.format(error='disk full'))
    for item in tab.items:
        item.output = item.path                     # as if made: Play and Send count them
    tab._update_result_buttons()
    tab._say(texts.CONVERTED_INTO.format(count=5, folder='Converted') + texts.CONVERTED_FAILED.format(count=1))


def _bpm_layout(layout: str, running: bool = False, more: bool = False):
    """BPM & Key's page in one of the button layouts; ``more``: the picture is Minimal's "…" menu."""
    def shown(window, temp):
        from PySide6.QtCore import Qt
        from core.settings import BUTTON_LAYOUT
        tab = window.tool_widgets['analyzer']
        tab.ctx.settings.update_section(BUTTON_LAYOUT, analyzer=layout)
        bpm_key(window, temp)
        tab._set_busy(running)
        if not more:
            return None
        menu = tab.buttons.more.menu
        menu.aboutToShow.emit()
        menu.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        return menu
    return shown


def _convert_layout(layout: str, scene=convert_done):
    """Convert's page in one of the button layouts (Settings → Button layout, v.8.16.0)."""
    def shown(window, temp):
        from core.settings import BUTTON_LAYOUT
        _converter(window, temp).ctx.settings.update_section(BUTTON_LAYOUT, converter=layout)
        return scene(window, temp)
    return shown


def convert_more(window, temp):
    """Minimal's "…" menu: the menu itself is the picture."""
    from PySide6.QtCore import Qt
    _convert_layout('minimal')(window, temp)
    menu = window.tool_widgets['converter'].buttons.more.menu
    menu.aboutToShow.emit()
    menu.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    return menu


def _download_layout(layout: str, scene=None, more: bool = False):
    """Download's page in one of the button layouts; ``more``: the picture is Minimal's "…" menu."""
    def shown(window, temp):
        from PySide6.QtCore import Qt
        from core.settings import BUTTON_LAYOUT
        _downloader(window).ctx.settings.update_section(BUTTON_LAYOUT, downloader=layout)
        (scene or download_running)(window, temp)
        if not more:
            return None
        menu = window.tool_widgets['downloader'].buttons.more.menu
        menu.aboutToShow.emit()
        menu.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        return menu
    return shown


def settings_layout_different(window, temp):
    """The same while the pages have different layouts."""
    from core.settings import BUTTON_LAYOUT
    window.ctx.settings.update_section(BUTTON_LAYOUT, library='side', converter='top', analyzer='minimal')
    settings_layout(window, temp)


def settings_layout_top(window, temp):
    """... and with the Top bar for all, which Library does not have."""
    from core.settings import BUTTON_LAYOUT
    window.ctx.settings.update_section(BUTTON_LAYOUT, library='classic', converter='top', analyzer='top')
    settings_layout(window, temp)


def settings_layout(window, temp):
    """Settings scrolled to Button layout."""
    window.show_tool('settings')
    page = window.settings_page
    page.overview.go_to(page.layout_rows.all_row)
    page.layout_rows.all_row.set_open(True)
    until = time.monotonic() + 0.5
    wait(lambda: time.monotonic() > until)


def convert_capabilities(window, temp):
    """What this computer's FFmpeg can write and read."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialog
    tab = _converter(window, temp)
    shown = QDialog.open
    QDialog.open = lambda dialog: (dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen), shown(dialog))
    try:
        return tab.show_capabilities()
    finally:
        QDialog.open = shown


# ---------- BPM & Key ----------

BPM_ROWS = [('Khruangbin - Maria También.flac', 98.0, 'A minor', '8A', True),
            ('Khruangbin - Evan Finds the Third Room.flac', 112.0, 'C major', '8B', True),
            ('Bonobo - Kerala.flac', 122.0, 'E minor', '9A', True),
            ('Bonobo - Break Apart.flac', 84.0, 'F♯ minor', '11A', False),
            ('Nujabes - Feather.mp3', 89.5, 'D minor', '7A', True),
            ('Nujabes - Luv(sic) Part 3.mp3', None, None, None, True),
            (LONG_NAME, 117.0, 'G major', '9B', True),
            ('Unknown - track_0042.m4a', None, None, None, True)]


def bpm_key(window, temp):
    """Results with Camelot chips, an unsure tempo, one song waiting, one failed, a selection."""
    from tools.analyzer import logic, texts
    tab = window.tool_widgets['analyzer']
    window.show_tool('analyzer')
    tab._set_busy(False)
    tab.clear_list()
    folder = temp / 'Analyze'
    folder.mkdir(exist_ok=True)
    paths = []
    for name, *_ in BPM_ROWS:
        (folder / name).write_bytes(b'RIFF')
        paths.append(folder / name)
    tab.analyze = lambda ids: None                  # rows only: the results below are made up
    tab.load(paths)
    wait(lambda: not tab.busy() and len(tab.entries) == len(BPM_ROWS))
    del tab.analyze
    entries = list(tab.entries.values())
    tab._queued = {entries[5].id}
    for entry, (_name, bpm, key, code, sure) in zip(entries, BPM_ROWS):
        if entry is entries[-1]:
            tab._show_result(entry.id, RuntimeError('The audio could not be read: the file is damaged.'))
        elif bpm is not None:
            tab._show_result(entry.id, logic.Result(entry.path, bpm=bpm, bpm_alternative=None if sure else bpm * 2,
                                                    beat_strength=0.9 if sure else 0.3, key=key, camelot=code,
                                                    key_score=0.9, key_margin=0.9 if sure else 0.05))
    tab._queued = {entries[5].id}
    tab._refresh_rows({entries[5].id})
    tab.table.songs()[2].setSelected(True)
    tab.status.setText(texts.ANALYZED.format(count=6) + texts.ANALYZED_FAILED.format(count=1))


def bpm_from_tags(window, temp):
    """Songs just added: the BPM and key their own tags hold, dim, before the app's own result."""
    from tools.analyzer import tagging
    bpm_key(window, temp)
    tab = window.tool_widgets['analyzer']
    for entry, bpm, key in zip(tab.entries.values(), ('98', '112', '', '84.5', '', '90'), ('Am', '8B', 'Em', '', '', '7A')):
        entry.result, entry.error, entry.in_tags = None, '', tagging.InTags(bpm, key)
    tab._queued = set()
    tab._refresh_rows()
    tab._set_enabled()
    tab.status.setText('')


def bpm_save_tags(window, temp):
    """Save to tags with every kind of note: replaced values, unsure ones, a song that cannot be saved."""
    from PySide6.QtCore import Qt
    from tools.analyzer import tag_window, tagging
    bpm_key(window, temp)
    tab = window.tool_widgets['analyzer']
    songs = [tagging.Song(entry.path, entry.result, tab.shown_result(entry), None, tagging.InTags(bpm, key, 'mp4'))
             for entry, bpm, key in zip([e for e in tab.entries.values() if e.result],
                                        ('98', '', '61', '', '', '120'), ('Am', '', 'Em', '', '', 'C'))]
    songs[1].problem = tag_window.texts.TAGS_CHANGED
    dialog = tag_window.TagWindow(tab, songs)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    dialog.replace.setChecked(True)
    dialog.show()
    return dialog


def bpm_mix(window, temp):
    """Only the songs that mix with one song (v.8.10.0), a changing tempo and a long mix in the notes."""
    from tools.analyzer import logic
    bpm_key(window, temp)
    tab = window.tool_widgets['analyzer']
    entries = list(tab.entries.values())
    for entry, bpm, code, more in ((entries[0], 118.0, '9B', {'bpm_slowest': 115.0, 'bpm_fastest': 121.4}),
                                   (entries[1], 58.5, '10B', {'partial': True, 'places': 10})):
        tab._show_result(entry.id, logic.Result(entry.path, bpm=bpm, beat_strength=0.9, key='G major', camelot=code,
                                                key_score=0.9, key_margin=0.9, **more))
    tab.mix_bar.show_for(next(entry for entry in entries if entry.path.name == LONG_NAME))


# ---------- BPM & Key: the DJ set (invented songs) ----------

SET_ROWS = [
    ('Luz de Barrio', 'Marea Baja', 92, 'A minor', '8A'), ('Callejón', 'Tres Vientos', 94, 'E minor', '9A'),
    ('Ceniza y Sal', 'Nadia Roldán', 96, 'E minor', '9A'), ('Slow Current', 'Harbour Kids', 98, 'B minor', '10A'),
    ('Tinta Negra', 'Los Faroles', 95, 'A minor', '8A'), ('Half Moon Dub', 'Ostrander', 118, 'F# minor', '11A'),
    ('Night Bus Home', 'Pale Avenue', 107, 'B minor', '10A'), ('Glasshouse', 'Mira Volt', 116, 'F# minor', '11A'),
    ('Paper Boats (Extended Mix)', 'Juno & Vale', 120, 'F# minor', '11A'), ('Terraza', 'Sol Quintero', 121, 'C# minor', '12A'),
    ('Copper Wire', 'Anders Lind', 122, 'C# minor', '12A'), ('Volver a Verte', 'Casa Norte', 122, 'G# minor', '1A'),
    ('Undertow', 'Mira Volt', 124, 'G# minor', '1A'), ('Second Sunrise', 'The Lanterns', 124, 'Eb minor', '2A'),
    ('Mercado', 'Tres Vientos', 125, 'Bb minor', '3A'), ('Nueve Lunas', 'Sol Quintero', 126, 'Bb minor', '3A'),
    ('Static Bloom', 'Ostrander', 126, 'F minor', '4A'), ('Kilometer Zero', 'Pale Avenue', 128, 'C minor', '5A'),
    ('Fuego Lento', 'Casa Norte', 128, 'C minor', '5A'), ('Overpass', 'Anders Lind', 130, 'G minor', '6A'),
    ('Amanecer', 'Los Faroles', 131, 'D minor', '7A')]


def _set_song(temp, title, artist, bpm, key, code, **more):
    from tools.analyzer import logic, setlist
    sure, key_sure = more.pop('sure', True), more.pop('key_sure', True)
    path = temp / 'Set' / f'{artist} - {title}'[:90]
    path = path.with_name(path.name.replace('/', ' ') + '.mp3')
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(b'x')
    found = logic.Result(path, bpm=bpm and float(bpm), beat_strength=0.9 if sure else 0.1, key=key, camelot=code, key_score=0.9,
                         key_margin=0.9 if key_sure else 0.01, key_alternative='' if key_sure else 'C major',
                         energy=bpm and round(2 + (bpm - 70) / 9 + len(title) % 3, 1))
    return setlist.song(path, found, title=title, artist=artist, seconds=222, **more)


def _set(change=None, layout: str = 'classic', rows=None, after=None):
    """The DJ set view with ``rows`` in order; ``change(songs)`` alters them first, ``after(view)`` does something with the set."""
    def shown(window, temp):
        from core.settings import BUTTON_LAYOUT
        from tools.analyzer import texts
        tab = window.tool_widgets['analyzer']
        window.show_tool('analyzer')
        tab.ctx.settings.update_section(BUTTON_LAYOUT, analyzer=layout)
        view = tab.set_view
        view.close_swap()
        songs = [_set_song(temp, *row) for row in (SET_ROWS if rows is None else rows)]
        view.transition.close()
        view.player._stopped()
        view.coming = []
        view.set.__init__()
        view._speeds_changed = False
        view.set.start(change(songs, temp) if change else songs)
        tab.pages.setCurrentWidget(view)
        view.refresh(texts.SET_MADE.format(count=len(view.set)) if len(view.set) else '')
        view.table.verticalScrollBar().setValue(0)
        if after:
            after(view)
        view.table.setFocus()
    return shown


def _by_hand(view):
    """As after some work: one song in the wrong place, two pinned."""
    places = {one.name: n for n, one in enumerate(view.set.songs)}
    if 'Mercado' in places and 'Half Moon Dub' in places:
        view.set.swap(view.set.songs[places['Half Moon Dub']].id, view.set.songs[places['Mercado']])
        view.set.pin([one.id for one in view.set.songs if one.name in ('Luz de Barrio', 'Terraza')], True)
        view.refresh()
        view.table.go_to([next(one.id for one in view.set.songs if one.name == 'Mercado')])


def _unsure(songs, temp):
    songs[2] = _set_song(temp, *SET_ROWS[2], sure=False)
    songs[9] = _set_song(temp, *SET_ROWS[9], key_sure=False)
    return [*songs, _set_song(temp, 'Interludio', 'Marea Baja', None, 'A minor', '8A'), _set_song(temp, 'Rain Study No. 4', 'Mira Volt', 90, '', '')]


def _named(view):
    _by_hand(view)
    view.rename('Friday night')


def _playing(view):
    """Song 5 is in the Player, song 2 is chosen."""
    view.table.go_to([view.set.songs[1].id])
    view._show_playing(str(view.set.songs[4].path))


def _studied(plan, how, clear: bool = True):
    """What the app would find out about two songs: (what can be chosen, what will be done)."""
    from tools.analyzer.live import knobs
    beat = 60 / 98
    works = {kind: '' if clear or kind not in plan.ON_BEAT else plan.NO_BEAT for kind in knobs.KINDS[1:]}

    def mix(kind, beats):
        beats = beats or plan.USUAL.get(kind, 0)
        return plan.Mix(kind, 197.0 - 19.0, 0.0, beats * beat or 0.06, 1.02, on_beat=True, beats=beats)
    return plan.Look(works, 32, beat, plan.BLEND if clear else plan.FADE, 'bass' if clear else 'beat'), mix(how[0] or (plan.BLEND if clear else plan.FADE), how[1])


def _transition(wide: bool, how=('filter', 32), at: float = 77.0, spread: float | None = None, mixing: bool = False, clear: bool = True,
                number: int = 4, real: bool = False):
    """The card for one transition, small or wide, or half-way between (``spread``)."""
    def shown(view):
        from core import motion
        view.transition.close()
        _set_player(at, how=how, mixing=mixing, number=number, real=real)(view)
        if not clear:
            view.player.study = lambda _one, _other, chosen, answer: answer(*_studied(__import__('tools.analyzer.live.plan', fromlist=['plan']), chosen, False))
        place, before = view.transition, motion.enabled
        motion.enabled = lambda: False
        place.wide = wide
        place.show(number)
        if spread is not None:                      # as in the middle of the change of its size
            tween, motion.tween = motion.tween, lambda _owner, _key, _start, _end, step, **_more: step(spread)
            place.resize(not wide)
            motion.tween = tween
        motion.enabled = before
        place.follow_sound()
    return shown


def _set_player(at: float = 77.0, state: str = 'playing', number: int = 4, how: str = '', knobs=(0.5, 0, -0.35, 0), mixing: bool = False, real: bool = False):
    """The set's own player in the middle of a song. Nothing is heard and no file is read: what it knows is made up (``real``: the song's own
    shape and cover, for the pictures of the front page)."""
    def shown(view):
        import math
        import random

        import numpy as np

        from tools.analyzer.live import heard, mixer, plan
        player, song, following = view.player, view.set.songs[number], view.set.songs[number + 1]
        dice, long = random.Random(7), 197.0
        levels = np.array([(0.35 + 0.6 * abs(math.sin(n / 61)) * (0.7 + 0.3 * dice.random())) * (0.4 if n < 190 or 1500 < n < 1720 or n > 3700 else 1)
                           for n in range(int(long / heard.LEVEL_S))]) * 0.4
        player.songs, player.current, player.state = view.set.songs, song.id, state
        player._last_song, player._last_number = song, number
        known = heard.listen(song.path) if real else heard.Heard(song.path, long, levels, 0.0, long, long, -9.0, levels[:0], levels[:0], 0.0)
        player._known = {str(song.path): known}
        player.mix, player._mix_for = plan.Mix(plan.BLEND, known.full_to - 19.0 if real else 178.0, 0.0, 15.0, 1.02), (song.id, following.id)
        player.audio = type('Quiet', (), {'position': 0.0, 'state': state, **{name: (lambda *_a, **_k: None) for name in ('stop', 'pause', 'resume', 'seek', 'close', 'set_volume', 'set_output', 'play')}})()
        player.stream = type('Still', (), {'mixing': mixing, 'where': lambda _s, _t: mixer.Place(song.id, at, 1.0, following.id if mixing else 0, 4.0, 0.3), 'knobs': None})()
        player.plan_again = lambda: None
        player.study = lambda _one, _other, chosen, answer: answer(*_studied(plan, chosen))
        if how:
            view.set.set_how(song.id, how if isinstance(how, tuple) else (how, 0))
            player.mix = _studied(plan, view.set.how(song, following))[1]
        for knob, turn in zip((view.deck.low, view.deck.mid, view.deck.high, view.deck.filter), knobs):
            knob.setValue(round(turn * 100))
        from PySide6.QtGui import QImage

        from design.scenes_player import _cover
        for place, one in enumerate(() if real else (song, following)):
            picture = song.path.with_name(f'cover{place}.png')
            _cover(picture, place + 1)
            view.deck._cover_read(str(one.path), QImage(str(picture)))
        view._player_changed()
        view.refresh()
        player.changed.emit()
        if real:
            wait(lambda: {str(song.path), str(following.path)} <= set(view.deck._covers), 20)
        view.table.go_to([view.set.songs[number + 1].id])
    return shown


def _arriving(view):
    """A folder is being read: some songs are known, the last ones are being listened to."""
    from dataclasses import replace
    from tools.analyzer import logic, texts
    songs = list(view.set.songs)
    view.set.__init__()
    view._expecting, view.coming = True, [one if n < 5 else replace(one, found=logic.Result(one.path), why='not_done') for n, one in enumerate(songs[:9])]
    view._set_busy(True)
    view.refresh(texts.SET_LISTENING.format(done=5, total=9))
    view._expecting, view.busy = False, False


def _cleared(view):
    """New set pressed: how to begin, and Undo."""
    view.new_set()


def _swap_open(view):
    _by_hand(view)
    view.swap()


def _save_window(window, temp, as_mix: bool = False):
    """What "Save set…" asks, with every kind of note."""
    from PySide6.QtCore import Qt
    from tools.analyzer import savewindow
    _set(_unsure)(window, temp)
    view = window.tool_widgets['analyzer'].set_view
    songs = list(view.set.songs)
    songs[4].path.unlink()
    other = _set_song(temp, 'Interludio', 'Marea Baja', 120, 'A minor', '8A')
    path = other.path.with_suffix('.opus')
    path.write_bytes(b'x' * 4_000_000)
    songs[5] = type(other)(path, other.found, title='Interludio', artist='Marea Baja', seconds=200, id=999)
    dialog = savewindow.SaveWindow(view, songs, 2, temp)
    if as_mix:
        dialog.what_box.set_value(savewindow.MIX)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    dialog.show()
    return dialog


def _listening(view):
    from tools.analyzer import texts
    view.table.go_to([view.set.songs[3].id])
    view.table.set_heard(3)
    view.folder_button.setVisible(True)
    view._say(texts.LISTEN_PLAYING.format(one=view.set.songs[3].name, other=view.set.songs[4].name))


def _end(view):
    view._show_aside()


def _long_names(songs, temp):
    songs[1] = _set_song(temp, 'Nueve Lunas (feat. Nadia Roldán, Los Faroles & The Harbour Kids Orchestra) [Club Edit 2024 Remaster] ' * 2,
                         'Sol Quintero y su Conjunto de la Terraza del Puerto', 94, 'E minor', '9A')
    return songs


def _missing(view):
    view.set.know({view.set.songs[2].id: {'missing': True}})
    view.refresh()


CLASHING = [(f'Song {n + 1}', 'Marea Baja', bpm, 'A minor', code) for n, (bpm, code) in enumerate(
    [(74, '1A'), (98, '6B'), (118, '10A'), (133, '3B'), (155, '8A'), (163, '12B')])]
MANY = [(f'{SET_ROWS[n % 21][0]} {n + 1}', SET_ROWS[n % 21][1], 88 + n * 37 % 50, *SET_ROWS[n * 5 % 21][3:]) for n in range(230)]


# ---------- Download ----------

def _downloader(window):
    tab = window.tool_widgets['downloader']
    window.show_tool('downloader')
    tab._set_busy(False)
    tab.clear_list()
    tab.left_over.say('')
    tab.old_ytdlp.say('')
    tab.mode_switch.buttons['audio'].click()
    tab.urls.clear()
    return tab


def download_empty(window, temp):
    """Nothing pasted yet: the empty list says what to do first."""
    _downloader(window)


def download_offers(window, temp):
    """The two quiet lines above the list: links left over from the last time, and an old yt-dlp after a failure."""
    from core import programs
    from tools.downloader import texts
    tab = _downloader(window)
    tab.left_over.say(texts.LEFT_OVER.format(count=3))
    tab.old_ytdlp.say(texts.OLD_YTDLP.format(age=programs.age_text(200)))


def download_video(window, temp):
    """Video chosen: the quality limit stands where the audio format was."""
    tab = _downloader(window)
    tab.mode_switch.buttons['video'].click()
    tab.quality.setCurrentIndex(1)


def download_clipboard(window, temp):
    """A link on the clipboard and an empty box: the box offers it."""
    from PySide6.QtGui import QGuiApplication
    tab = _downloader(window)
    QGuiApplication.clipboard().setText('https://www.youtube.com/watch?v=Ug6Xv8pKy4A&list=PLkhruangbin-con-todo-el-mundo')
    tab._offer_clipboard()
    QGuiApplication.clipboard().clear()


def download_links(window, temp):
    """Links pasted, nothing downloaded yet."""
    tab = _downloader(window)
    tab.urls.setPlainText('https://www.youtube.com/watch?v=Ug6Xv8pKy4A\n'
                          'https://soundcloud.com/bonobo/kerala\n'
                          'https://nujabes.bandcamp.com/album/modal-soul')


def download_options(window, temp):
    """More options unfolded, with the longest rule chosen."""
    tab = _downloader(window)
    tab.rule.setCurrentIndex(tab.rule.findData('original'))
    tab.set_more_open(True)


def download_album(window, temp):
    """Download as album: a SoundCloud set whose later tracks came without a name, still being read."""
    import time
    from PySide6.QtCore import Qt
    from tools.downloader import logic
    from tools.downloader.album_ui import AlbumDialog
    link = 'https://soundcloud.com/bonobo/sets/migration'
    numbers = [f'https://api-v2.soundcloud.com/tracks/{n}' for n in (46364310, 48030532, 48031525)]
    infos = [{'title': title, 'url': f'{link}/{title}', 'uploader': 'Bonobo', 'duration': 300}
             for title in ('Migration', 'Break Apart', 'Outlier')]
    infos += [{'url': url, 'playlist_index': n} for n, url in enumerate(numbers, 4)]
    tab = _downloader(window)
    listing = logic.Listing(link, 'Migration', [logic.album_track(info, link) for info in infos])
    dialog = AlbumDialog(tab, tab.ctx, [link], lister=lambda *a, **kw: [listing], namer=lambda *a, **kw: time.sleep(3))
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    dialog.show()
    return dialog


def download_paste_error(window, temp):
    """Download pressed with no link in the box: the note is red (the error style)."""
    tab = _downloader(window)
    tab.start()


def download_running(window, temp):
    """A playlist half-way, a song done, one failed, one waiting; Cancel shows."""
    from tools.downloader import logic, texts
    tab = _downloader(window)
    made = songs(temp)
    links = ['https://www.youtube.com/playlist?list=PLkhruangbin-con-todo-el-mundo',
             'https://soundcloud.com/bonobo/kerala',
             'https://www.youtube.com/watch?v=private-video',
             'https://nujabes.bandcamp.com/track/feather']
    base = len(tab.batch_urls)
    tab.batch_urls.extend(links)
    tab.batch_kinds.extend(['download'] * len(links))
    for offset, url in enumerate(links):
        tab.url_rows[base + offset] = tab._add_row(url, texts.STATUS_WAITING, bold=True)
    playlist = [('Cómo Me Quieres', 100, made[0]), ('Lady and Man', 100, made[1]), ('Maria También', 64, None),
                ('Evan Finds the Third Room', 0, None)]
    for number, (title, progress, file) in enumerate(playlist, 1):
        done = progress == 100
        tab._on_item(base, f'k{number}', logic.Item(
            id=f'k{number}', title=title, playlist_index=number, n_entries=6, progress=progress,
            status=texts.STATUS_DONE if done else texts.STATUS_DOWNLOADING if progress else texts.STATUS_WAITING,
            speed='' if done or not progress else '2.4 MiB/s', eta='' if done or not progress else '0:07',
            file=str(file) if file else ''))
    tab._on_item(base + 1, 'b1', logic.Item(id='b1', title='Bonobo - Kerala', status=texts.STATUS_DONE, progress=100,
                                           file=str(made[7])))
    tab._on_url_done(base + 1, logic.Result(links[1], files=[made[7]]))
    tab._on_item(base + 2, 'x1', logic.Item(id='x1', title=links[2], status=texts.STATUS_FAILED, progress=0,
                                           error='Failed: this video is private'))
    tab._on_url_done(base + 2, logic.Result(links[2], errors=['This video is private.']))
    tab.table.selectRow(tab.url_rows[base + 1])
    tab._set_busy(True)
    tab._say(texts.MSG_DOWNLOADING)


SCENES = {
    'library-edits': library_edits,
    'library-one': library_one,
    'library-saving': library_saving,
    'library-recovery': library_recovery,
    'library-tidy': library_tidy,
    'library-rename': library_rename,
    'library-export': library_export,
    'library-export-spotify': library_export_spotify,
    'library-find': library_find,
    'library-side': _library_layout('side'),
    'library-side-saving': _library_layout('side', library_saving),
    'library-minimal': _library_layout('minimal'),
    'library-minimal-saving': _library_layout('minimal', library_saving),
    'library-minimal-more': _library_layout('minimal', more=True),
    'library-classic': _library_layout('classic'),
    'convert-running': convert_running,
    'convert-done': convert_done,
    'convert-top': _convert_layout('top'),
    'convert-top-running': _convert_layout('top', convert_running),
    'convert-side': _convert_layout('side'),
    'convert-side-running': _convert_layout('side', convert_running),
    'convert-minimal': _convert_layout('minimal'),
    'convert-minimal-running': _convert_layout('minimal', convert_running),
    'convert-minimal-more': convert_more,
    'settings-layout': settings_layout,
    'settings-layout-different': settings_layout_different,
    'settings-layout-top': settings_layout_top,
    'convert-classic': _convert_layout('classic'),
    'convert-capabilities': convert_capabilities,
    'bpm-key-results': bpm_key,
    'bpm-top': _bpm_layout('top'),
    'bpm-top-running': _bpm_layout('top', running=True),
    'bpm-side': _bpm_layout('side'),
    'bpm-side-running': _bpm_layout('side', running=True),
    'bpm-minimal': _bpm_layout('minimal'),
    'bpm-minimal-running': _bpm_layout('minimal', running=True),
    'bpm-minimal-more': _bpm_layout('minimal', more=True),
    'bpm-classic': _bpm_layout('classic'),
    'bpm-from-tags': bpm_from_tags,
    'bpm-save-tags': bpm_save_tags,
    'bpm-mix': bpm_mix,
    'set-ready': _set(),
    'set-work': _set(_unsure, after=_by_hand),
    'set-aside': _set(_unsure, after=_end),
    'set-named': _set(_unsure, after=_named),
    'set-cleared': _set(after=_cleared),
    'set-playing': _set(_unsure, after=_playing),
    'set-player': _set(after=_set_player()),
    'set-player-mix': _set(_unsure, after=_set_player(181.0, how='fade', knobs=(-1, 0.4, 1, -0.6), mixing=True)),
    'set-player-paused': _set(_long_names, after=_set_player(3.0, 'paused', 1, 'cut', (0, 0, 0, 0))),
    'mix-small': _set(after=_transition(False)),
    'mix-wide': _set(after=_transition(True)),
    'mix-half': _set(after=_transition(False, spread=0.5)),
    'mix-auto': _set(after=_transition(True, ('', 0), 181.0, mixing=True)),
    'mix-no-beat': _set(after=_transition(False, ('fade', 0), clear=False)),
    'set-orders': _set(after=lambda view: view.shape_box.showPopup()),
    'set-arriving': _set(after=_arriving),
    'set-swap': _set(after=_swap_open),
    'set-names': _set(_long_names),
    'set-missing': _set(after=_missing),
    'set-clash': _set(rows=CLASHING),
    'set-one': _set(rows=SET_ROWS[:1]),
    'set-empty': _set(rows=[]),
    'set-many': _set(rows=MANY),
    'set-top': _set(_unsure, 'top', after=_by_hand),
    'set-side': _set(_unsure, 'side', after=_by_hand),
    'set-minimal': _set(_unsure, 'minimal', after=_by_hand),
    'set-classic': _set(),
    'set-listen': _set(after=_listening),
    'set-save': _save_window,
    'set-save-mix': lambda window, temp: _save_window(window, temp, True),
    'download-empty': download_empty,
    'download-clipboard': download_clipboard,
    'download-links': download_links,
    'download-video': download_video,
    'download-offers': download_offers,
    'download-options': download_options,
    'download-album': download_album,
    'download-paste-error': download_paste_error,
    'download-running': download_running,
    'download-top': _download_layout('top'),
    'download-top-links': _download_layout('top', download_links),
    'download-side': _download_layout('side'),
    'download-side-links': _download_layout('side', download_links),
    'download-minimal': _download_layout('minimal'),
    'download-minimal-links': _download_layout('minimal', download_links),
    'download-minimal-more': _download_layout('minimal', more=True),
    'download-classic': _download_layout('classic'),
}
