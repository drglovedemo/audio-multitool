"""Putting finished downloads into the output folder without ever touching a file that is already there (v.8.10.0).

yt-dlp never writes into the real folder: after "has already been downloaded" it would still write tags and the cover into
the file it found, which may be another song of the same name, or one the owner corrected by hand. Every song is made in
a folder of its own inside the run's temp folder and handed over here the moment it is finished, so Cancel or a crash
later in a playlist costs nothing. A taken name means either
  * the very same song (``Publisher._same_song``): the file there stays as it is and the new download is dropped, or
  * a different one: the new song is saved as "name (1).ext".
"""
from __future__ import annotations

import os
import re
import threading
from pathlib import Path

from core import links, media, playlist, safety, tags
from core.errors import MultitoolError, explain

from . import texts

# In front of yt-dlp's output template: a folder per song (autonumber counts the songs of a run), so two songs with one
# name never meet in the temp folder either.
SONG_FOLDER = 'song-%(autonumber)s/'
_SONG_FOLDER = re.compile(r'song-\d+')

_publishing = threading.Lock()      # one "is the name free? save it" at a time, also when links download together
_history = threading.Lock()


class Publisher:
    """Saves the songs of one yt-dlp run. ``fresh``: the temp folder yt-dlp finishes them in; ``home``: the real one."""

    def __init__(self, guard: safety.OutputGuard, fresh: Path, home: Path, url: str, *, audio: bool, always_new: bool,
                 log=lambda line: None):
        self.guard, self.fresh, self.home, self.url, self.log = guard, fresh, home, url, log
        self.audio = audio
        self.always_new = always_new        # an "again" download: a song that is already there gets a new copy
        self._saved = {}                    # (folder, link, id) of the songs this run saved -> where
        self.there: Path | None = None      # after ``save`` returned None: the song's file that was there already

    def save(self, path: Path, link: str = '', ident: str = '', *, untidied: str = '') -> Path | None:
        """Move a finished song into the real folder (playlist subfolders kept) and record it. Returns where it is, or
        None when the song is there already. ``link``/``ident``: the song's own page and id on the site.
        ``untidied``: its name before its names were tidied; it may be there under that one."""
        if not path.is_file():
            raise MultitoolError(texts.FINISHED_FILE_GONE.format(name=path.name))
        inside = path.relative_to(self.fresh).parts
        if len(inside) > 1 and _SONG_FOLDER.fullmatch(inside[0]):
            inside = inside[1:]
        folder = self.guard.check(self.home.joinpath(*inside).parent)
        folder.mkdir(parents=True, exist_ok=True)
        with _publishing:
            if (link or ident) and (folder, link, ident) in self._saved:        # listed twice in one playlist
                self.there = self._saved[(folder, link, ident)]
                return None
            target = self._free_place(path, path.name, folder, link, ident)
            if untidied not in ('', path.name) and self._free_place(path, untidied, folder, link, ident) is None:
                target = None
            if target is None:
                self.log(f'{path.name} is already there; it was left as it is.')
                return None
            saved = self.guard.finalize(path, folder, path.name, source=link or self.url, kind='download')
            self._saved[(folder, link, ident)] = saved
        if saved.name != path.name:
            self.log(f'{path.name} was already there: saved the new download as {saved.name}.')
        try:
            path.unlink()                   # saved as a copy on drives without hard links: free the space now
        except OSError:
            pass                            # goes with the temp folder
        return saved

    def _free_place(self, path: Path, name: str, folder: Path, link: str, ident: str) -> Path | None:
        """The first free name, "name (1)"… when taken; None if one of the files with that name is this very song."""
        name = safety.safe_filename(name)
        stem, suffix, number = Path(name).stem, Path(name).suffix, 0
        while os.path.lexists(target := folder / (f'{stem} ({number}){suffix}' if number else name)):
            if not self.always_new and self._same_song(target, path, link, ident):
                self.there = target
                return None
            number += 1
        return target


    def _same_song(self, there: Path, new: Path, link: str, ident: str) -> bool:
        """Is the file already there this very song? Yes if it came from the same link (also when the owner edited it
        since) or holds the same sound (a video: the same bytes). A link only counts when it names the song: one page
        can hold several. Anything uncertain is another song: a copy too many is better than a song lost."""
        if _names(link, ident) and from_link(there, link, self.guard):
            return True
        try:
            if there.stat().st_size == new.stat().st_size and safety.file_sha256(there) == safety.file_sha256(new):
                return True
            return self.audio and media.audio_fingerprint(there) == media.audio_fingerprint(new)
        except Exception:       # a damaged or strange file with that name: not this song, whatever reading it raised
            return False


def _names(link: str, ident: str) -> bool:
    """Does the link stand for this one song (its id is a part of it, as in YouTube's watch?v=…)?"""
    return len(ident) >= 6 and ident in re.split(r'[^\w-]+', link)


def from_link(path: Path, link: str, guard: safety.OutputGuard) -> bool:
    """Was this file downloaded from ``link``? Read from the file itself (yt-dlp writes the song's page as its comment;
    it survives a corrected title or cover), else from the app's list of created files."""
    try:
        if tags.read_tags(path).fields['comment'].strip() == link:
            return True
    except Exception:           # not readable as audio (whatever the reader raised): the list may still know it
        pass
    wanted = os.path.normcase(str(path))
    return any(entry.get('source') == link and os.path.normcase(str(guard.root / str(entry.get('path')))) == wanted
               for entry in guard.entries())


class Earlier:
    """Where the songs of earlier downloads are, from the app's list of created files (read once, when first needed)."""

    def __init__(self, guard: safety.OutputGuard, *, audio: bool):
        self.guard, self.audio = guard, audio
        self._by_id: dict[str, list[Path]] | None = None
        self._by_link: dict[tuple, list[Path]] = {}

    def find(self, ident: str, link: str = '') -> str:
        """The song's newest file that is still there, or ''. ``link``: also try it, for a link that is one song (its
        file only counts when it is the only one: a page can hold several)."""
        if self._by_id is None:
            self._read()
        for path in self._by_id.get(ident, []):
            if path.is_file():
                return str(path)
        made = [path for path in self._by_link.get(links.same(link), []) if path.is_file()] if link else []
        return str(made[0]) if len(made) == 1 else ''

    def only_other(self, ident: str, suffixes: tuple[str, ...], link: str = '') -> bool:
        """Is the song still there, but in none of these formats (v.8.38.0)? Then asking for it in another one is no repeat.
        ``link`` instead of its id: for a link that is the song itself (SoundCloud's do not hold the id)."""
        if self._by_id is None:
            self._read()
        found = self._by_link.get(links.same(link), []) if link else self._by_id.get(ident, [])
        there = [path for path in found if path.is_file()] if suffixes else []
        return bool(there) and not any(path.suffix.lower() in suffixes for path in there)

    def _read(self):
        self._by_id = {}
        for entry in self.guard.entries():                          # newest first
            place, source = Path(str(entry.get('path') or '')), str(entry.get('source') or '')
            if (entry.get('kind') != 'download' or not source.startswith('http')
                    or (place.parts[:1] == (safety.VIDEOS,)) == self.audio):
                continue
            path = self.guard.root / place
            self._by_link.setdefault(links.same(source), []).append(path)
            for word in set(re.split(r'[^\w-]+', source)):          # an id is a part of the link (``_names``)
                if len(word) >= 6:
                    self._by_id.setdefault(word, []).append(path)


# ---------- a playlist file ----------

def save_playlist(items, guard: safety.OutputGuard) -> str:
    """The songs of a downloaded playlist, in its order, as a playlist file in "Playlists": also those an earlier download
    has saved, when they are still there. Returns what came of it in words; '' for a link that was one song."""
    songs = [Path(item.file or item.there) for item in items if item.playlist_index and (item.file or item.there)]
    if not songs:
        return ''
    title = next((item.info['playlist_title'] for item in items if item.info.get('playlist_title')), '')
    try:
        saved = playlist.save(guard, str(title or songs[0].parent.name), [(path, '', path.stem, None) for path in songs])
    except (MultitoolError, OSError) as error:
        return texts.PLAYLIST_FILE_FAILED.format(reason=explain(error) or error)
    return texts.PLAYLIST_FILE_SAVED.format(name=saved.name, folder=safety.PLAYLISTS)


# ---------- the download history ----------

def add_to_history(history: Path, lines) -> int:
    """Add the lines a yt-dlp archive file does not have yet. Returns how many."""
    with _history:
        text = history.read_text('utf-8', errors='replace') if history.is_file() else ''
        known = {line.strip() for line in text.splitlines()}
        added = [line for line in dict.fromkeys(line.strip() for line in lines) if line and line not in known]
        if added:
            history.parent.mkdir(parents=True, exist_ok=True)
            with open(history, 'a', encoding='utf-8', newline='\n') as handle:
                handle.write(('\n' if text and not text.endswith('\n') else '') + '\n'.join(added) + '\n')
    return len(added)


def copy_history(history: Path, target: Path, without=lambda ident: False):
    """The history as yt-dlp gets it: a copy, less the songs ``without`` says True for (their id). yt-dlp marks a song as downloaded in it before the song is saved; the
    real history gets a song only once its own file exists (``add_to_history``)."""
    with _history:
        lines = history.read_text('utf-8', errors='replace').splitlines() if history.is_file() else []
    kept = [line for line in lines if not without(line.strip().rpartition(' ')[2])]
    target.write_bytes(''.join(line + '\n' for line in kept).encode('utf-8'))
