"""Screenshot scenes of the Player (``design/shots_qt.py`` picks them up). Development only, never imported by the app.

The songs are short tagged MP3 files made with ffmpeg in the run's temp folder (some with a painted cover); their
lengths are then set to real-looking values. Each state is set straight on the page (queue, state, position): no
sound is played and no dialog opens. The mini player is built with ``WA_DontShowOnScreen`` so it never appears.

    python design/shots_qt.py --only player-empty,player-playing,player-paused,player-long,player-eq,player-big,player-big-long,dock-playing,dock-paused,dock-long,mini-playing,mini-paused
"""
from __future__ import annotations

import math
import shutil
import subprocess
from pathlib import Path

NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)     # no console window on the screen

ALBUM = 'Con Todo El Mundo'
SONGS = [   # file, title, artist, album, length (s), cover number (None: no cover)
    ('01 Como Me Quieres.mp3', 'Cómo Me Quieres', 'Khruangbin', ALBUM, 215, 0),
    ('02 Lady and Man.mp3', 'Lady and Man', 'Khruangbin', ALBUM, 223, 0),
    ('03 Maria Tambien.mp3', 'Maria También', 'Khruangbin', ALBUM, 185, 0),
    ('04 Friday Morning.mp3', 'Friday Morning', 'Khruangbin', ALBUM, 247, 0),
    ('05 Evan Finds the Third Room.mp3', 'Evan Finds the Third Room', 'Khruangbin', ALBUM, 248, 0),
    ('06 Kerala.mp3', 'Kerala', 'Bonobo', 'Migration', 269, 1),
    ('07 Break Apart.mp3', 'Break Apart', 'Bonobo', 'Migration', 256, 1),
    ('08 Ontario.mp3', 'Ontario', 'Bonobo', 'Migration', 361, 1),
    ('09 Untitled demo.mp3', 'Untitled demo', '', '', 94, None),
]
LONG = ('10 Long.mp3', 'Maria También (Live at the Sydney Opera House with the Australian Chamber Orchestra, '
        'Extended Version)', 'Khruangbin & The Australian Chamber Orchestra featuring Leon Bridges',
        'Live Recordings from the Southern Hemisphere Tour, Volume II', 412, None)


def _ffmpeg(*args):
    subprocess.run([shutil.which('ffmpeg'), '-hide_banner', '-v', 'error', '-nostdin', '-y', *map(str, args)],
                   check=True, creationflags=NO_WINDOW)


def _cover(path: Path, number: int):
    """A plain painted album cover (user content, so its colours are not the app's palette)."""
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QImage, QPainter
    image = QImage(500, 500, QImage.Format.Format_RGB32)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if number == 0:
        image.fill(QColor.fromHsv(28, 120, 225))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor.fromHsv(12, 190, 170))
        painter.drawEllipse(QPointF(250, 300), 170, 170)
        painter.setBrush(QColor.fromHsv(45, 60, 245))
        painter.drawEllipse(QPointF(250, 300), 60, 60)
    else:
        image.fill(QColor.fromHsv(200, 90, 70))
        painter.setPen(Qt.PenStyle.NoPen)
        for row in range(8):
            painter.setBrush(QColor.fromHsv(170 + row * 6, 110, 120 + row * 15))
            painter.drawRect(QRectF(60 + row * 22, 60 + row * 44, 380 - row * 44, 30))
    painter.end()
    image.save(str(path))


def _make_songs(temp: Path) -> Path:
    folder = temp / 'Music' / 'Khruangbin & Bonobo'
    if folder.is_dir():
        return folder
    folder.mkdir(parents=True)
    covers = []
    for number in (0, 1):
        covers.append(temp / f'cover{number}.png')
        _cover(covers[-1], number)
    for name, title, artist, album, _length, cover in SONGS + [LONG]:
        target = (temp / 'Single') if name == LONG[0] else folder
        target.mkdir(exist_ok=True)
        meta = []
        for key, value in (('title', title), ('artist', artist), ('album', album)):
            if value:
                meta += ['-metadata', f'{key}={value}']
        inputs = ['-f', 'lavfi', '-i', 'sine=frequency=440:duration=1']
        if cover is not None:
            inputs += ['-i', covers[cover], '-map', '0:a', '-map', '1', '-c:v', 'png', '-disposition:v',
                       'attached_pic']
        _ffmpeg(*inputs, *meta, '-c:a', 'libmp3lame', '-id3v2_version', '3', target / name)
    return folder


def _tab(window):
    return window.tool_widgets['player']


def _fill(window, temp, long_too=False):
    """The list: the album folder (and the long-named single), with real-looking lengths."""
    from tools.player import logic
    tab = _tab(window)
    folder = _make_songs(temp)
    tab.finder.clear()                          # (left by another scene, like the sleep timer)
    tab.row_drag.stop()
    tab.row_buttons.away()
    if tab.tall_list:
        tab.toggle_tall_list()
    tab.sleep.choose(None)
    tab.clear_list()
    paths = [folder] + ([temp / 'Single' / LONG[0]] if long_too else [])
    tracks, notes = logic.load_many(paths)
    lengths = {title: length for _n, title, _a, _al, length, _c in SONGS + [LONG]}
    for track in tracks:
        track.length = lengths.get(track.title, track.length)
    tab._loaded((tracks, notes))
    tab._open_folders.update(t.folder for t in tracks if t.folder)
    tab._refill()
    tab._say('')
    return tab


def _play(tab, title, state='playing', at=72.0):
    """Show this song as playing (or paused) at ``at`` seconds, without any sound."""
    row = next(i for i, t in enumerate(tab.queue.tracks) if t.title == title)
    tab.queue.select(row)
    tab.state = state
    tab._show_now_playing(tab.queue.current)
    tab._mark_all()
    tab.levels.set_playing(state == 'playing')
    for bars in tab.visualizer.sides:           # a moment of music
        bars.show_levels([0.55 + 0.4 * math.sin(n * 0.9) * math.cos(n * 0.37) for n in range(80)] if state == 'playing' else [])
    tab._position_changed(at)
    tab._update_buttons()


def _view(tab, big=False, bands=False, eq_on=True, preset=None):
    from tools.player.eq_presets import preset_gains
    panel = tab.eq_panel
    if tab.big_view != big:
        tab.set_big_view(big)
    gains = preset_gains(preset, panel.freqs()) if preset else panel.gains()
    panel.set_state(gains, eq_on)
    if panel._sliders_shown != bands:
        panel.toggle_sliders()


def _player_page(window):
    window.show_tool('player')


def player_empty(window, temp):
    tab = _tab(window)
    tab.clear_list()
    _view(tab)
    _player_page(window)


def player_playing(window, temp):
    tab = _fill(window, temp)
    _view(tab, preset='Bass boost')
    _play(tab, 'Maria También')
    _player_page(window)


def player_paused(window, temp):
    tab = _fill(window, temp)
    _view(tab, eq_on=False)
    _play(tab, 'Kerala', 'paused', at=151)
    tab.queue.set_shuffle(True)
    tab._update_buttons()
    _player_page(window)


def player_long(window, temp):
    tab = _fill(window, temp, long_too=True)
    _view(tab)
    tab.queue.set_shuffle(False)
    _play(tab, LONG[1], at=251)
    _player_page(window)


def player_drag(window, temp):
    """A song on its way to another place in the list."""
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication
    player_playing(window, temp)
    tab = _tab(window)
    QApplication.processEvents()
    songs = {song.payload.title: song for song in tab.table.songs()}
    tab.list_menu.select([songs['Friday Morning'].payload])
    rect = tab.table.visualItemRect(songs['Lady and Man'])
    tab.row_drag.mark.words = 'Friday Morning'
    tab.row_drag._mouse = QPoint(rect.left() + 120, rect.top() + 4)
    tab.row_drag._show()


def player_tall(window, temp):
    """The taller list, with the mouse on a song."""
    from PySide6.QtWidgets import QApplication
    tab = _fill(window, temp)
    _view(tab, preset='Bass boost')
    tab.toggle_tall_list()
    tab.queue.set_shuffle(False)
    _play(tab, 'Friday Morning')
    _player_page(window)
    QApplication.processEvents()
    song = next(song for song in tab.table.songs() if song.payload.title == 'Break Apart')
    tab.row_buttons.over(tab.table.visualItemRect(song).center())
    tab.list_menu.select([s.payload for s in tab.table.songs() if s.payload.title == 'Ontario'])


def player_eq(window, temp):
    tab = _fill(window, temp)
    _view(tab, bands=True, preset='Vocal')
    _play(tab, 'Maria También')
    _player_page(window)


def player_big(window, temp):
    tab = _fill(window, temp)
    _view(tab, big=True)
    _play(tab, 'Maria También')
    _player_page(window)


def player_big_long(window, temp):
    tab = _fill(window, temp, long_too=True)
    _view(tab, big=True)
    _play(tab, LONG[1], 'paused', at=20)
    _player_page(window)


def _select(tab, *titles):
    tab.table.clearSelection()
    for song in tab.table.songs():
        if song.payload.title in titles:
            tab.table.setCurrentItem(song)
            song.setSelected(True)


def player_undo(window, temp):
    """Two songs were just removed: the message with Undo beside it."""
    tab = _fill(window, temp)
    _view(tab)
    _play(tab, 'Maria También')
    _select(tab, 'Kerala', 'Ontario')
    tab.remove_selected()
    _player_page(window)


def player_list_menu(window, temp):
    """The list's right-click menu (never opened: only its picture)."""
    player_undo(window, temp)
    tab = _tab(window)
    _select(tab, 'Friday Morning')
    tab.list_menu.fill(tab.list_menu.menu)
    return tab.list_menu.menu


def player_file_info(window, temp):
    """The technical side of one song."""
    player_playing(window, temp)
    tab = _tab(window)
    _select(tab, 'Lady and Man')
    from PySide6.QtCore import Qt
    from tools.player import fileinfo
    dialog = fileinfo.FileInfo(tab, tab.selected_tracks()[0].path)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    dialog.show()
    return dialog


def player_find(window, temp):
    """Finding in the list: two songs match, the rest are hidden."""
    tab = _fill(window, temp)
    _view(tab)
    _play(tab, 'Maria También')
    tab.finder.open()
    tab.finder.box.setText('bonobo mig')
    _player_page(window)


def player_sleep(window, temp):
    """A sleep timer is set: it shows at the right end of the status line."""
    player_undo(window, temp)
    _tab(window).sleep.choose('song')


def player_sleep_menu(window, temp):
    player_undo(window, temp)
    tab = _tab(window)
    tab.sleep.choose(30)
    return tab.sleep.menu


def player_more_menu(window, temp):
    player_undo(window, temp)
    tab = _tab(window)
    tab._fill_more_menu()
    return tab.more_menu


def _dock(window, temp, title, state, at):
    tab = _fill(window, temp, long_too=True)
    _view(tab)
    window.show_tool('library')
    _play(tab, title, state, at)


def dock_playing(window, temp):
    _dock(window, temp, 'Maria También', 'playing', 72)


def dock_paused(window, temp):
    _dock(window, temp, 'Kerala', 'paused', 151)
    return window.player_panel


def dock_long(window, temp):
    _dock(window, temp, LONG[1], 'playing', 251)
    return window.player_panel


def _mini(window, temp, title, state, at):
    from PySide6.QtCore import Qt
    from tools.player.mini import MiniPlayer
    tab = _fill(window, temp, long_too=True)
    _view(tab)
    _player_page(window)
    _play(tab, title, state, at)
    if tab.mini is None:
        tab.mini = MiniPlayer(tab)
        tab.mini.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    tab.mini.sync()
    tab.mini._position(at)
    tab.mini.show()
    return tab.mini


def mini_playing(window, temp):
    return _mini(window, temp, 'Maria También', 'playing', 72)


def mini_paused(window, temp):
    return _mini(window, temp, LONG[1], 'paused', 20)


def _player_layout(layout: str, scene=player_playing, place: str = 'centre', menu: bool = False):
    """The Player in one of the button layouts (Settings → Button layout, v.8.17.0), the cover at ``place``."""
    def shown(window, temp):
        from core.settings import BUTTON_LAYOUT
        settings = window.ctx.settings
        settings.update_section(BUTTON_LAYOUT, player=layout)
        settings.update_section('player', cover_place=place)
        result = scene(window, temp)
        if not menu:
            return result
        return player_more_menu(window, temp)
    return shown


SCENES = {
    'player-empty': player_empty,
    'player-playing': player_playing,
    'player-paused': player_paused,
    'player-long': player_long,
    'player-drag': player_drag,
    'player-tall': player_tall,
    'player-eq': player_eq,
    'player-big': player_big,
    'player-big-long': player_big_long,
    'player-undo': player_undo,
    'player-file-info': player_file_info,
    'player-find': player_find,
    'player-sleep': player_sleep,
    'player-sleep-menu': player_sleep_menu,
    'player-list-menu': player_list_menu,
    'player-more-menu': player_more_menu,
    'player-top': _player_layout('top'),
    'player-top-left': _player_layout('top', place='left'),
    'player-top-eq': _player_layout('top', player_eq),
    'player-bottom': _player_layout('bottom'),
    'player-bottom-left': _player_layout('bottom', place='left'),
    'player-bottom-eq': _player_layout('bottom', player_eq),
    'player-side': _player_layout('side'),
    'player-side-right': _player_layout('side', place='right'),
    'player-side-eq': _player_layout('side', player_eq),
    'player-side-long': _player_layout('side', player_long),
    'player-minimal': _player_layout('minimal'),
    'player-minimal-right': _player_layout('minimal', place='right'),
    'player-minimal-more': _player_layout('minimal', menu=True),
    'player-classic': _player_layout('classic'),
    'dock-playing': dock_playing,
    'dock-paused': dock_paused,
    'dock-long': dock_long,
    'mini-playing': mini_playing,
    'mini-paused': mini_paused,
}
