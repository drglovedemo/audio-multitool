"""The pictures of the app in README.md, all made again with one command (development tool, not part of the app).

    python design/preview.py [--only player,library] [--music FOLDER] [--out docs/screenshots]

Nothing opens on the screen and nothing is heard. The songs come from ``design/preview-music`` (git ignores it: never commit
music), a folder per album with tagged songs that have a cover; copy a few there first. They are only read. A picture with a
name or folder of this computer in it is not saved. Each picture is made in a program of its own, so that none shows what
another left behind. Look at every picture before committing it.
"""
from __future__ import annotations

import argparse
import getpass
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FOLDER = ROOT / 'docs' / 'screenshots'
MUSIC = ROOT / 'design' / 'preview-music'
KINDS = ('.mp3', '.m4a', '.flac', '.opus', '.ogg')


def songs(music: Path) -> list[Path]:
    return sorted(path for path in music.rglob('*') if path.suffix.lower() in KINDS)


def mixed(paths: list[Path]) -> list[Path]:
    """One song of each album in turn, so that a list shows different covers."""
    albums: dict[Path, list[Path]] = {}
    for path in paths:
        albums.setdefault(path.parent, []).append(path)
    return [album[n] for n in range(max(map(len, albums.values()), default=0)) for album in albums.values() if n < len(album)]


def _index(titles, title: str) -> int:
    """The place of this title, or 0 (another collection of songs)."""
    return next((n for n, given in enumerate(titles) if given.strip().lower() == title.lower()), 0)


# ----- the scenes: the pages' own from design/scenes_*.py, with real songs -----
def _player(window, music, title, preset, at=71.0, roomy=True, bands=False, folders=True):
    from design import scenes_player as scenes
    from tools.player import logic
    window.ctx.settings.update_section('player', folder_rows='roomy' if roomy else 'compact')
    tab = scenes._tab(window)
    tab.clear_list()
    albums = sorted(path for path in music.iterdir() if path.is_dir())
    tracks, notes = logic.load_many(albums if folders and albums else mixed(songs(music)))
    tab._loaded((tracks, notes))
    tab._open_folders.update(track.folder for track in tracks if track.folder)
    tab._refill()
    tab._say('')
    tab.volume_slider.setValue(60)
    scenes._view(tab, preset=preset, bands=bands)
    titles = [track.title for track in tab.queue.tracks]
    scenes._play(tab, titles[_index(titles, title)], at=at)
    window.show_tool('player')
    tab.follower.song_changed()                 # (as when a song really starts: the list goes to it)


def player(window, music, temp):
    _player(window, music, 'Blakk Rokkstar', 'Bass boost', folders=False)


def equalizer(window, music, temp):
    _player(window, music, 'nylon', 'Bass boost', at=48.0, bands=True, roomy=False)


def skin(window, music, temp):
    _player(window, music, 'Phoenix Nights at 20', 'Bass boost', at=33.0, roomy=False)


def library(window, music, temp):
    from design import scenes_lists as scenes
    tab = window.tool_widgets['library']
    window.show_tool('library')
    tab.can_close = lambda: True
    tab.load(mixed(songs(music)))
    scenes.wait(lambda: not tab.busy() and tab.model.tracks)
    # a song without a comment: downloads keep their link there
    row = next((n for n, track in enumerate(tab.model.tracks) if not track.current.get('comment')), None)
    if row is None:
        raise SystemExit('Every song has a comment (often the link it came from). Add one without.')
    scenes._select(tab, [row])


def bpm_key(window, music, temp):
    """The real results: the songs are analyzed now."""
    from design import scenes_lists as scenes
    tab = window.tool_widgets['analyzer']
    window.show_tool('analyzer')
    tab.load(mixed(songs(music)))
    scenes.wait(lambda: not tab.busy() and tab.entries and all(e.result or e.error for e in tab.entries.values()), 240)


ALONE = ('nylon', 'rose gold ice', 'Phoenix Nights', 'Skeletrix Island', 'Confetti', 'MOTHERLAND')


def dj_set(window, music, temp):
    """The same songs, put in order for mixing; without the few that fit none of the others."""
    bpm_key(window, music, temp)
    from design import scenes_lists as scenes
    tab = window.tool_widgets['analyzer']
    tab.table.clearSelection()
    for entry in tab.entries.values():
        if not any(title in entry.path.stem for title in ALONE):
            tab.table.song_for(entry).setSelected(True)
    tab.set_button.click()
    scenes.wait(lambda: len(tab.set_view.set) > 0, 20)


def convert(window, music, temp):
    from PySide6.QtCore import Qt
    from core.widgets import PROGRESS_ROLE
    from design import scenes_lists as scenes
    from tools.converter import texts
    from tools.converter.ui import STATUS
    tab = window.tool_widgets['converter']
    window.show_tool('converter')
    scenes.wait(lambda: tab.engine is not None)
    tab.preset.setCurrentIndex(max(0, tab.preset.findText('MP3', Qt.MatchFlag.MatchStartsWith)))
    tab._apply_preset()
    tab.load(mixed([path for path in songs(music) if path.suffix.lower() != '.mp3'] or songs(music)))
    scenes.wait(lambda: not tab.busy() and tab.items)
    for row, item in enumerate(tab.items):
        tab._song(row).setData(STATUS, PROGRESS_ROLE, None)
        if row < 4:
            tab._row_status(row, texts.STATUS_DONE_AS.format(name=item.path.with_suffix('.mp3').name))
        elif row < 6:
            tab._row_status(row, texts.STATUS_CONVERTING_PERCENT.format(percent=(62, 35)[row - 4]))
        else:
            tab._row_status(row, texts.STATUS_WAITING)
    tab._set_busy(True)
    tab._say(texts.CONVERTING_FILES.format(count=len(tab.items)))


# file in docs/screenshots: scene, skin, light or dark
PICTURES = {'player': (player, 'mono', 'dark'), 'library': (library, 'silver', 'light'), 'bpm-key': (bpm_key, 'silver', 'dark'),
            'equalizer': (equalizer, 'pocket', 'light'), 'convert': (convert, 'jukebox', 'dark'),
            'playlist-98': (skin, 'playlist', 'dark'), 'dj-set': (dj_set, 'silver', 'light')}


# ----- nothing of this computer in a picture -----
def _words(window):
    """(text, a way to change it) of everything on the page; the lists' cells only to look at."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QAbstractButton, QAbstractItemView, QLabel, QLineEdit
    for part in [*window.findChildren(QLabel), *window.findChildren(QAbstractButton), *window.findChildren(QLineEdit)]:
        if part.isVisible():
            yield part.text(), part.setText
    for view in window.findChildren(QAbstractItemView):
        if view.isVisible() and view.model() is not None:
            for index in view.model().match(view.model().index(0, 0), Qt.ItemDataRole.DisplayRole, '', -1,
                                            Qt.MatchFlag.MatchContains | Qt.MatchFlag.MatchRecursive):
                for column in range(view.model().columnCount(index.parent())):
                    yield str(index.siblingAtColumn(column).data() or ''), None


def neutral(window, *folders: Path):
    """The throw-away folder is shown as an everyday one. Any other sign of this computer stops the work."""
    private = [str(Path.home()), Path.home().name, getpass.getuser(), socket.gethostname()]
    for words, change in list(_words(window)):
        for folder in {str(place) for given in folders for place in (given, given.resolve())}:
            if change and folder in words:
                words = words.replace(folder, 'D:' if os.name == 'nt' else '/Volumes/Media')
                change(words)
        if any(word.lower() in words.lower() for word in private if len(word) > 2):
            raise SystemExit('A picture would show a name or folder of this computer. Nothing was saved.')


def one(name: str, music: Path, out: Path) -> int:
    """In a program of its own: one picture."""
    from design import scenes, shots_qt
    scene, look, mode = PICTURES[name]

    def shown(window, temp):
        from core import programs
        from design import scenes_app
        programs.missing = lambda: []               # what this computer lacks does not belong in the picture
        shots_qt.settle(shots_qt_app())             # (the start-up check has answered)
        window.check_programs()
        scenes_app._reset(window)
        scene(window, music, temp)
        shots_qt.settle(shots_qt_app())
        neutral(window, temp, music)

    def shots_qt_app():
        from PySide6.QtWidgets import QApplication
        return QApplication.instance()
    scenes.SCENES = {name: shown}
    return shots_qt.main(['--out', str(out), '--size', '1280x800', '--skin', look, '--mode', mode, '--only', name])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--only', default='', help='comma-separated: ' + ', '.join(PICTURES))
    parser.add_argument('--music', default=str(MUSIC), help='a folder with tagged songs, one folder per album')
    parser.add_argument('--out', default=str(FOLDER))
    parser.add_argument('--one', help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    music, out = Path(args.music), Path(args.out)
    if args.one:
        return one(args.one, music, out)
    names = [name for name in args.only.split(',') if name] or list(PICTURES)
    if unknown := set(names) - set(PICTURES):
        parser.error(f'no such picture: {", ".join(sorted(unknown))}; there are {", ".join(PICTURES)}')
    if not songs(music):
        parser.error(f'no songs in {music}. Copy a few tagged songs with covers there first, a folder per album.')
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='audio-multitool-preview-', ignore_cleanup_errors=True) as base:
        for name in names:
            done = subprocess.run([sys.executable, __file__, '--one', name, '--music', str(music), '--out', str(out)], cwd=ROOT,
                                  capture_output=True, encoding='utf-8', errors='replace',
                                  creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                                  env=os.environ | {'TEMP': base, 'TMP': base, 'TMPDIR': base, 'PYTHONUTF8': '1'})
            if done.returncode:
                print(f'{name} could not be made:\n{(done.stdout + done.stderr)[-3000:]}')
                return 1
            print(f'{name}.png', (out / f'{name}.png').stat().st_size // 1024, 'KB', flush=True)
    print('Now look at each picture, then commit them with the change.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
