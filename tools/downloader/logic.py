"""Downloading audio (or video) from any site yt-dlp supports. No window code here.

yt-dlp runs as the installed yt-dlp.exe (so `yt-dlp -U` keeps working) and reports
everything as JSON lines, marked with MT_ prefixes:
  MT_ITEM      an item is about to download (id, title, playlist info)
  MT_PROGRESS  download progress (bytes, speed, ETA)
  MT_PP        a post-processing step (extract audio, embed cover, ...)
  MT_FILE      the final file path
"""
from __future__ import annotations

import dataclasses
import filecmp
import hashlib
import json
import math
import os
import queue
import re
import shutil
import struct
import tempfile
import threading
from collections import deque
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from core import links, media, parallel, proc, safety, settings, system, tags
from core.errors import Cancelled, MultitoolError, ProcessFailed, TagError, explain

from . import texts, tidy
from .publish import SONG_FOLDER, Earlier, Publisher, add_to_history, copy_history, from_link, save_playlist

TOOL_ID = 'downloader'

# key -> the yt-dlp arguments; the name shown is texts.AUDIO_RULES[key] (see rule_name). The last resort "b" is for sites
# that only offer picture and sound together: -x takes the sound out (from an MP4 as M4A, without re-encoding its AAC).
# 'original': a WAV or AIFF becomes FLAC (the same sound); yt-dlp cannot put a cover into them and would drop the song.
# yt-dlp never converts sound that has the format already (an MP3 stays as it is, whatever the quality asked for).
AUDIO_RULES = {
    'm4a_else_mp3': ['-f', 'ba[ext=m4a]/ba/b', '-x', '--audio-format', 'm4a>best/mp4>m4a/mp3', '--audio-quality', '0'],
    'mp3': ['-f', 'ba/b', '-x', '--audio-format', 'mp3'],
    'm4a': ['-f', 'ba[ext=m4a]/ba/b', '-x', '--audio-format', 'm4a', '--audio-quality', '256K'],
    'wav': ['-f', 'ba/b', '-x', '--audio-format', 'wav'],
    'flac': ['-f', 'ba/b', '-x', '--audio-format', 'flac'],
    'opus': ['-f', 'ba[acodec=opus]/ba/b', '-x', '--audio-format', 'opus', '--audio-quality', '160K'],
    'original': ['-f', 'ba/b', '-x', '--audio-format', 'wav>flac/aiff>flac/aif>flac/best'],
}
# Only MP3 has a choice: the others keep the site's own sound, or lose nothing. 'best' is V0, a variable bit rate.
MP3_QUALITY = {'best': '0', '320': '320K', '256': '256K', '192': '192K', '128': '128K'}
# What a file of each format is called; a format that can come out as more than one kind has several, 'original' any.
AUDIO_SUFFIXES = {'m4a_else_mp3': ('.m4a', '.mp3'), 'mp3': ('.mp3',), 'm4a': ('.m4a',), 'wav': ('.wav',), 'flac': ('.flac',),
                  'opus': ('.opus',)}
VIDEO_FORMATS = {
    'mp4': ['-f', 'bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b', '--merge-output-format', 'mp4'],
    'mkv': ['-f', 'bv*+ba/b', '--merge-output-format', 'mkv', '--remux-video', 'mkv'],
}
# The most lines a video may have ('' = no limit); one that is only offered larger is still downloaded, in its smallest size.
VIDEO_QUALITY = {'best': '', '2160': '2160', '1440': '1440', '1080': '1080', '720': '720', '480': '480', '360': '360'}
H264_UP_TO = 1080               # YouTube has H.264, which every device plays, only up to here
# Streams delivered in pieces (SoundCloud's HLS, YouTube/DASH fragments) download this many pieces at once.
CONCURRENT_FRAGMENTS = 4
# File names: very long ones are cut (Windows and Mac allow 255 characters, and yt-dlp adds its own endings while it
# works); without an artist or uploader the name is just the title, not "NA - Title".
PLAYLIST_NAME = '%(playlist_title|.).150s'
ARTIST_NAME = '%(artist,uploader&{:.80} - |)s'
TITLE_NAME = '%(title).140s'
AUDIO_TEMPLATE = f'{PLAYLIST_NAME}/{ARTIST_NAME}{TITLE_NAME}.%(ext)s'
VIDEO_TEMPLATE = f'{PLAYLIST_NAME}/%(uploader&{{:.80}} - |)s{TITLE_NAME}.%(ext)s'

PLAYLIST_ASK, PLAYLIST_VIDEO, PLAYLIST_ALL = 'ask', 'video', 'playlist'
DEFAULTS = {'video_quality': 'best', 'video_format': 'mp4', 'mode': 'audio', 'format': 'm4a_else_mp3', 'audio_quality': 'best', 'playlist': PLAYLIST_ASK, 'archives_imported': False,
            'more_open': False, 'tidy': True, 'playlist_file': False}

PROGRESS_TEMPLATE = ('download:MT_PROGRESS %(progress.{status,downloaded_bytes,total_bytes,total_bytes_estimate,'
                     'speed,eta,fragment_index,fragment_count})j')
PP_TEMPLATE = 'postprocess:MT_PP %(progress.{status,postprocessor})j'
ITEM_PRINT = ('before_dl:MT_ITEM %(.{id,title,uploader,channel,artist,track,release_date,release_year,categories,'
              'playlist_title,playlist_index,n_entries,playlist_count,webpage_url,extractor_key})j')
# YouTube playlists (PL…) and albums (OLAK5uy_…) keep their order, so a playlist can be downloaded in parts at the same
# time (V6.4): part k takes songs k, k+W, k+2W… Mixes (RD…) change each time they are opened, channels can gain a song
# meanwhile, and other sites are left alone: those download in one go, as before.
SPLIT_LISTS = ('PL', 'OLAK5uy_')
FILE_PRINT = 'after_move:MT_FILE %(filepath)j'

ANSI = re.compile(r'\x1b\[[0-9;]*[A-Za-z]')
# What to look for in yt-dlp's (lower-case) output -> the key of the plain message in texts.ERRORS / texts.COOKIE_ERRORS.
COOKIE_ERRORS = [
    ('could not find', 'cookies database', 'not_found'),
    ('unsupported browser', '', 'unsupported_browser'),
    ('could not copy', 'cookie database', 'locked'),
    ('database is locked', '', 'locked'),
    ('operation not permitted', 'cookies', 'safari'),
    ('failed to decrypt', '', 'encrypted'),
]
ERRORS = [              # searched as regular expressions, in this order
    ('rate-limited|too many requests|http error 429', 'rate'),      # YouTube says "video unavailable" in it too
    ('live event will begin|premieres in|premiere will begin|has not started', 'upcoming'),
    ('private video|video is private', 'private'),
    ('members-only', 'members'),
    ('join this channel', 'members'),
    ("confirm you're not a bot", 'bot'),
    ('confirm your age', 'age'),
    (r'\bdrm\b', 'drm'),
    ('available in your country', 'geo'),       # "not available in…", "has not made this video available in…"
    ('geo.?restrict', 'geo'),
    ('unsupported url', 'unsupported'),
    ('requested format is not available', 'format'),
    ('http error 404', 'http404'),
    ('http error 403', 'http403'),
    ('video unavailable', 'unavailable'),
    ('this track is not available', 'unavailable'),
    ('premium', 'premium'),
    ('only available for registered users|use --cookies', 'login'),
    ('playlist does not exist', 'no_playlist'),
    ('no space left|errno 28|not enough space', 'disk'),
    ('ff(mpeg|probe) (is not installed|not found)', 'ffmpeg'),
    ('unable to download', 'network'),
]


def rule_name(key: str, quality: str = '') -> str:
    """The audio format's name in the language in use ('' for an unknown key), with its quality where it has one."""
    name = texts.AUDIO_RULES.get(key, '')
    return f'{name}, {texts.AUDIO_QUALITIES[quality]}' if key == 'mp3' and quality in texts.AUDIO_QUALITIES else name


def quality_args(video_format: str, quality: str) -> list[str]:
    """The limit for a video's size. The language stays first, as in yt-dlp's own order, or a dubbed copy could win. An MP4
    of up to 1080 lines prefers H.264: yt-dlp's own order takes AV1, which older TVs, phones and editors do not play."""
    lines = VIDEO_QUALITY[quality]
    if not lines:
        return []
    return ['-S', f'lang,res:{lines}' + (',fps,vcodec:h264' if video_format == 'mp4' and int(lines) <= H264_UP_TO else '')]


def suffixes(request: Request) -> tuple[str, ...]:
    """The endings a file of what is asked for can have; () when it can be any."""
    return (f'.{request.video_format}',) if request.mode == 'video' else AUDIO_SUFFIXES.get(request.audio_rule, ())

# Older yt-dlp: '[download] ID: has already…'; newer: '[download] ID: Title has already…'
_ARCHIVE_SKIP = re.compile(r'\[download\] ([^:\s]+):\s*(.*?)\s*has already been recorded in the archive')
# (yt-dlp adds the time to the title of a stream that is on)
_LIVE_NOW = re.compile(r'\[download\] (.+?)(?: \d{4}-\d\d-\d\d \d\d:\d\d)? does not pass filter \(!is_live\)')
_ITEM_OF = re.compile(r'\[download\] Downloading item (\d+) of (\d+)')
_EXISTS = re.compile(r'\[download\] (.+?) has already been downloaded')


def config_dir() -> Path:
    return settings.config_path().parent


def archive_path(mode: str) -> Path:
    return config_dir() / ('video-archive.txt' if mode == 'video' else 'download-archive.txt')


def options() -> dict:
    return settings.current().section(TOOL_ID, DEFAULTS)


def save_options(**values):
    settings.current().update_section(TOOL_ID, **values)


# ---------- URLs ----------

def parse_urls(text: str) -> list[str]:
    """The links in a text (``core.links``), in order, each once."""
    return links.find(text).urls


def is_video_in_playlist(url: str) -> bool:
    """True for links like youtube.com/watch?v=X&list=Y: one video that also points to a playlist."""
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    if 'list' not in query:
        return False
    return 'v' in query or parsed.netloc.lower().endswith('youtu.be')


# ---------- archives ----------

def merge_archives(target: Path, sources) -> int:
    """Add lines from older archive files to ``target`` (sources are only read). Returns lines added."""
    lines = []
    for source in map(Path, sources):
        if source.is_file():
            lines += source.read_text('utf-8', errors='replace').splitlines()
    return add_to_history(target, lines)


def import_old_archives(projects_folder: Path | None = None) -> int:
    """One-time import of the old YouTube/SoundCloud downloaders' archives (read-only)."""
    opts = options()
    if opts.get('archives_imported'):
        return 0
    base = projects_folder or Path(__file__).resolve().parents[3]
    audio = merge_archives(archive_path('audio'), [base / 'soundcloud-downloader' / 'archive.txt',
                                                   base / 'youtube-downloader' / 'audio-archive.txt'])
    video = merge_archives(archive_path('video'), [base / 'youtube-downloader' / 'video-archive.txt'])
    save_options(archives_imported=True)
    return audio + video


# ---------- command ----------

@dataclass
class Request:
    url: str
    mode: str = 'audio'                 # 'audio' or 'video'
    audio_rule: str = 'm4a_else_mp3'
    playlist: str | None = None         # None (yt-dlp default), PLAYLIST_VIDEO or PLAYLIST_ALL
    use_history: bool = True            # False: download again even if it was downloaded before
    folder: tuple[str, ...] = ()        # output folders inside the output root; () = Downloads / Videos
    template: str | None = None         # yt-dlp output template; None = AUDIO_TEMPLATE / VIDEO_TEMPLATE
    thumbnail: bool = True              # embed the site's thumbnail as cover art
    # V4.3 (the "again" buttons): a song whose file is still in the folder is saved next to it as "name (1).ext" (never
    # replacing it), instead of being skipped.
    new_copy: bool = False
    # Songs already downloaded by an earlier run of this request (yt-dlp archive lines, "youtube dQw4w9WgXcQ"): a retry
    # leaves exactly these out, without using the long-term download history.
    done: tuple[str, ...] = ()
    quality: str = 'best'               # of a video: a key of VIDEO_QUALITY
    audio_quality: str = 'best'         # of an MP3: a key of MP3_QUALITY
    video_format: str = 'mp4'           # a key of VIDEO_FORMATS
    tidy: bool = False                  # correct names, release date and cover of songs (``tidy.py``); never of videos
    playlist_file: bool = False         # a playlist's songs also as an .m3u8 file in "Playlists" (``publish.save_playlist``)


def asked_for(request: Request) -> tuple:
    """What a request downloads, to notice the same thing behind two links: a video, or a whole playlist whichever of
    its videos the link names (``core.links.same``), as audio or as video."""
    key = links.same(request.url)
    if key[0] == 'youtube' and all(key) and request.playlist is not None:
        whole = request.playlist == PLAYLIST_ALL
        key = ('youtube', '' if whole else key[1], key[2] if whole else '')
    return request.mode, key


def finished_songs(result: Result) -> list[str]:
    """The archive names of the songs a run finished (downloaded, or left out because an earlier run had)."""
    return [item.archive_id for item in result.items
            if item.archive_id and (item.file or item.status == texts.STATUS_DONE_EARLIER)]


def retry(request: Request, result: Result) -> Request:
    """Retry failed / Download skipped again: the original request again (same link, audio/video, format and playlist
    choice, whatever the controls say now), leaving out only the songs that run already finished. Nothing is skipped
    because of the download history or because its file is still there (a new copy is saved)."""
    return again(request, done=(*request.done, *finished_songs(result)))


def proceed(request: Request | Album, result: Result) -> Request | Album:
    """Continue after Cancel: the same request, without the songs that are finished. Unlike ``retry`` it goes on
    skipping songs downloaded before, because the owner never asked for those again."""
    if isinstance(request, Album):
        return retry_album(request, result) if result.missing else request
    return dataclasses.replace(request, done=tuple(dict.fromkeys((*request.done, *finished_songs(result)))))


def again(request: Request, done=()) -> Request:
    """The same request (link, audio/video, format, playlist choice) for an "again" button: it ignores the download
    history and never skips a song whose file is still there (a new copy is saved). ``done``: songs to leave out."""
    return dataclasses.replace(request, use_history=False, new_copy=True, done=tuple(dict.fromkeys(done)))


def cookies_browser() -> str:
    """The browser chosen in Settings → "Use sign-in from browser", or '' (none, or not on this computer)."""
    name = str(settings.current().get('cookies_browser') or '')
    return name if name in dict(system.COOKIE_BROWSERS) else ''


def _ytdlp(program: str | None = None) -> list[str]:
    """The start of every yt-dlp command: its own settings files (yt-dlp.conf) must not change how the app downloads, and
    the sign-in chosen in Settings counts for reading a link too (a private playlist as an album, v.8.10.0). yt-dlp
    reads the sign-in itself; the app never sees it, and log lines go through ``hide_cookies``."""
    args = [program or proc.exe('yt-dlp'), '--ignore-config', '--encoding', 'utf-8', '--no-colors']
    browser = cookies_browser()
    return args + ['--cookies-from-browser', browser] if browser else args


def build_command(request: Request, home: Path, temp: Path, *, ytdlp: str | None = None,
                  ffmpeg: str | None = None, archive: Path | None = None, items: str | None = None) -> list[str]:
    """``home``: the (temporary) folder yt-dlp finishes songs in, never the real one (``publish.py``). ``items``: only
    these songs of a playlist (``--playlist-items``, e.g. ``2::3``: songs 2, 5, 8…)."""
    if request.mode not in ('audio', 'video'):
        raise MultitoolError(f'Unknown mode {request.mode!r}')
    if request.mode == 'audio' and request.audio_rule not in AUDIO_RULES:
        raise MultitoolError(f'Unknown audio format rule {request.audio_rule!r}')
    if request.audio_quality not in MP3_QUALITY or request.video_format not in VIDEO_FORMATS:
        raise MultitoolError(f'Unknown quality or format {request.audio_quality!r}, {request.video_format!r}')
    args = [*_ytdlp(ytdlp), '--newline', '--progress', '--no-quiet',
            '--progress-template', PROGRESS_TEMPLATE, '--progress-template', PP_TEMPLATE,
            '--print', ITEM_PRINT, '--print', FILE_PRINT]
    if request.mode == 'audio':
        args += AUDIO_RULES[request.audio_rule]
        if request.audio_rule == 'mp3':
            args += ['--audio-quality', MP3_QUALITY[request.audio_quality]]
        template = request.template or AUDIO_TEMPLATE
    else:
        if request.quality not in VIDEO_QUALITY:
            raise MultitoolError(f'Unknown video quality {request.quality!r}')
        args += [*VIDEO_FORMATS[request.video_format], *quality_args(request.video_format, request.quality)]
        template = request.template or VIDEO_TEMPLATE
    args += ['--concurrent-fragments', str(CONCURRENT_FRAGMENTS), '--embed-metadata']
    if request.thumbnail and request.mode == 'audio' and request.audio_rule == 'wav':
        # yt-dlp cannot put a picture into a WAV, and would drop the song: the picture is left beside it (tidy.add_cover)
        args += ['--write-thumbnail', '--no-write-playlist-metafiles', '--convert-thumbnails', 'jpg']
    elif request.thumbnail:
        args += ['--embed-thumbnail', '--convert-thumbnails', 'jpg']
    args += ['--match-filters', '!is_live']         # a stream that is on now would download until it ends, maybe never
    args += ['--no-overwrites', '--no-post-overwrites',
             '-P', f'home:{home}', '-P', f'temp:{temp}', '-o', SONG_FOLDER + template]
    if request.use_history or request.done:     # a retry's list of finished songs is passed as the archive
        args += ['--download-archive', str(archive or archive_path(request.mode))]
    try:
        args += ['--ffmpeg-location', ffmpeg or proc.exe('ffmpeg')]
    except MultitoolError:
        pass
    if request.playlist == PLAYLIST_VIDEO:
        args.append('--no-playlist')
    elif request.playlist == PLAYLIST_ALL:
        args.append('--yes-playlist')
    if items:
        args += ['--playlist-items', items]
    args += ['--', request.url]
    return args


# ---------- a playlist in parts at the same time (V6.4) ----------

def split_candidate(request: Request) -> bool:
    """Could this link download in parts at the same time? Only a YouTube playlist or album (``SPLIT_LISTS``), and a
    song link inside one only when the whole playlist was chosen."""
    if request.playlist == PLAYLIST_VIDEO:
        return False
    parsed = urlparse(request.url)
    host = parsed.netloc.lower().rsplit('@', 1)[-1].split(':')[0]
    if host not in ('youtu.be', 'youtube.com') and not host.endswith('.youtube.com'):
        return False
    lists = parse_qs(parsed.query).get('list') or []
    if len(lists) != 1 or not lists[0].startswith(SPLIT_LISTS):
        return False
    return request.playlist == PLAYLIST_ALL or not is_video_in_playlist(request.url)


def split_parts(listing: Listing, workers: int) -> list[str]:
    """The ``--playlist-items`` of each part (part k: songs k, k+W, k+2W…), or [] to download in one go: fewer than
    two songs or parts, a problem while listing, or two songs with the same title (in one go they are saved in the
    playlist's order: the first as "name", the second as "name (1)")."""
    count = len(listing.tracks)
    parts = min(workers, count)
    if listing.errors or parts < 2:
        return []
    titles = [track.title.strip().casefold() for track in listing.tracks]
    if len(set(titles)) != len(titles):
        return []
    return [f'{k}::{parts}' for k in range(1, parts + 1)]


class _Slots:
    """At most ``parallel.download_workers()`` ("Downloads at once") yt-dlp programs downloading at the same time in
    the whole app, also when links and their playlist parts run together. Read at every start, so a new setting
    applies to the next download."""

    def __init__(self):
        self._busy = 0
        self._changed = threading.Condition()

    @contextmanager
    def use(self, cancel=None):
        with self._changed:
            while self._busy >= max(1, parallel.download_workers()):
                if cancel is not None and cancel.cancelled:
                    raise Cancelled()
                self._changed.wait(0.2)
            self._busy += 1
        try:
            yield
        finally:
            with self._changed:
                self._busy -= 1
                self._changed.notify_all()


SLOTS = _Slots()


def _split_plan(request: Request, log, cancel) -> list[str]:
    """List a playlist first (about a second) to decide whether it downloads in parts (``split_parts``)."""
    if not split_candidate(request) or parallel.download_workers() < 2:
        return []
    try:
        with SLOTS.use(cancel):
            listing = list_tracks(request.url, playlist=request.playlist, log=log, cancel=cancel)
    except Cancelled:
        raise
    except (MultitoolError, OSError) as error:
        log(f'Could not list the playlist first ({explain(error) or error}); it downloads in one go.')
        return []
    parts = split_parts(listing, parallel.download_workers())
    if parts:
        log(f'The playlist has {len(listing.tracks)} songs: downloading them {len(parts)} at a time.')
    else:
        log('The playlist downloads in one go (too few songs, a song listed twice, or a problem while listing).')
    return parts


# ---------- output parsing ----------

# "[youtube] dQw4w9WgXcQ: " in front of a message, and links in it: an id or a name may contain "drm" or "premium".
_NOT_THE_MESSAGE = re.compile(r'^\s*(?:error:\s*)?(?:\[[^\]]+\]\s+(?:\S+:\s)?)?|https?://\S+')
# Typographic apostrophes some yt-dlp messages use; matched as a plain ' (e.g. "you’re not a bot").
_APOSTROPHES = str.maketrans({'\u2019': "'", '\u2018': "'", '\u02bc': "'"})


def friendly_error(line: str) -> str:
    text = ANSI.sub('', line).translate(_APOSTROPHES)
    lower = text.lower()
    message = cookie_error(lower)
    if message:
        return message
    lower = _NOT_THE_MESSAGE.sub('', lower)
    for pattern, key in ERRORS:
        if re.search(pattern, lower):
            return texts.ERRORS[key].format(setting=texts.BROWSER_SETTING)
    text = re.sub(r'^ERROR:\s*', '', text).strip()
    return text[:200] or texts.ERROR_FALLBACK


# Problems a newer yt-dlp may solve; the words are in messages that friendly_error passes on as they are.
_UPDATE_HELPS = ('bot', 'format', 'http403', 'unsupported', 'unavailable', 'network')
_OLD_YTDLP = re.compile(r'unable to extract|signature|nsig|report this issue|latest version', re.I)


def update_may_help(errors) -> bool:
    """Whether one of these messages can come from a yt-dlp that is too old (a private video never does)."""
    known = [texts.ERRORS[key].format(setting=texts.BROWSER_SETTING) for key in _UPDATE_HELPS] + [texts.UNREADABLE]
    return any(_OLD_YTDLP.search(error) or any(text in error for text in known) for error in errors)


def _reading_problem(line: str, known: list[str]) -> str:
    """The plain message for a problem in yt-dlp's output while it only reads a link, or ''. A sign-in problem can come as
    a plain Python error line and is often printed twice: it is one problem (``known``: the messages so far)."""
    trouble = cookie_error(line.translate(_APOSTROPHES).lower())
    if trouble:
        return '' if trouble in known else trouble
    return friendly_error(line) if line.startswith('ERROR:') else ''


def cookie_error(lower: str) -> str:
    """The plain message for a "sign-in from browser" problem in a lower-case output line, or ''."""
    for first, second, key in COOKIE_ERRORS:
        if first in lower and second in lower:
            return texts.COOKIE_ERRORS[key].format(setting=texts.BROWSER_SETTING)
    return ''


def is_sign_in_problem(text: str) -> bool:
    """True when a message is about "Use sign-in from browser" (it names that setting), so the Details window can
    offer Open Settings as the fix."""
    return texts.BROWSER_SETTING in text


def run_summary(saved: int, skipped: int, failed: int, *, artwork: bool = False, unfinished: int = 0) -> str:
    """One line for a finished run of the Download page that never makes failures look like success:
    "8 downloaded, 2 failed, 3 skipped (downloaded before)." or "Nothing downloaded: 2 failed."
    ``unfinished``: links that a Cancel stopped before they ended."""
    parts = []
    if saved:
        parts.append((texts.SUMMARY_ARTWORK_SAVED if artwork else texts.SUMMARY_DOWNLOADED).format(count=saved))
    if failed:
        parts.append(texts.SUMMARY_FAILED.format(count=failed))
    if skipped:
        parts.append((texts.SUMMARY_SKIPPED_DUPLICATE if artwork else texts.SUMMARY_SKIPPED_BEFORE)
                     .format(count=skipped))
    if unfinished:
        parts.append(texts.SUMMARY_NOT_FINISHED.format(count=unfinished))
    if not parts:
        return texts.SUMMARY_NOTHING
    text = ', '.join(parts)
    if not saved:
        text = (texts.SUMMARY_NOTHING_SAVED if artwork else texts.SUMMARY_NOTHING_DOWNLOADED).format(parts=text)
    return text + '.'


_COOKIE_HEADER = re.compile(r'((?:set-)?cookie\s*:\s*).*', re.I)


def hide_cookies(line: str) -> str:
    """A log line with any cookie value replaced, so sign-in data never ends up in the log."""
    return _COOKIE_HEADER.sub(r'\1[hidden]', line)


@dataclass
class Item:
    id: str = ''
    title: str = ''
    status: str = field(default_factory=lambda: texts.STATUS_WAITING)
    progress: float | None = 0.0
    speed: str = ''
    eta: str = ''
    file: str = ''
    error: str = ''
    playlist_index: int | None = None
    n_entries: int | None = None
    link: str = ''                      # the song's own page
    info: dict = field(default_factory=dict, repr=False)    # what yt-dlp said about it (ITEM_PRINT)
    archive_id: str = ''                # how yt-dlp's archive names it ("youtube dQw4w9WgXcQ"); '' if not known
    there: str = ''                     # a skipped song: its file from an earlier download (never ``file``), if found


class Stopped(Cancelled):
    """Cancelled, with what was finished until then (``result``): those songs are saved and stay."""

    def __init__(self, result: Result):
        super().__init__()
        result.cancelled = True
        self.result = result


@dataclass
class Result:
    url: str
    items: list[Item] = field(default_factory=list)
    files: list[Path] = field(default_factory=list)
    skipped: int = 0
    errors: list[str] = field(default_factory=list)
    already: int = 0                    # a retry: songs left out because the earlier run had finished them
    exit_code: int = 0
    kind: str = 'download'              # 'download', 'artwork' or 'album'
    missing: list[int] = field(default_factory=list)    # an album: the numbers of the tracks that did not make it
    cancelled: bool = False             # stopped before its end (``Stopped``)
    playlist_note: str = ''             # what came of its playlist file, for the summary line


def human_bytes(value) -> str:
    try:
        value = float(value)
    except (TypeError, ValueError):
        return ''
    for unit in ('B', 'KB', 'MB', 'GB'):
        if value < 1024 or unit == 'GB':
            return f'{value:.0f} {unit}' if unit == 'B' else f'{value:.1f} {unit}'
        value /= 1024
    return ''


def human_eta(seconds) -> str:
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        return ''
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f'{hours}:{minutes:02d}:{seconds:02d}' if hours else f'{minutes}:{seconds:02d}'


class OutputParser:
    """Turns yt-dlp's output lines into Item updates. ``on_update(item)`` is called after every change."""

    def __init__(self, result: Result, on_update=lambda item: None, log=lambda line: None, done=(), save=None,
                 items: str | None = None, find=lambda ident, link: ''):
        self.result = result
        self.find = find            # find(id, link): where an earlier download put this song ('' if not known)
        self.on_update = on_update
        self.log = log
        self.done = {name.split(' ', 1)[-1] for name in done}       # ids of songs an earlier run finished (Request.done)
        self.save = save            # save(item, path): puts a finished song into the real folder, or says why not
        self.current: Item | None = None
        self.place: dict = {}       # where yt-dlp is in a playlist, for a song it skips or fails before MT_ITEM
        self.part = tuple(map(int, items.split('::'))) if items else None       # "2::3": songs 2, 5, 8…

    def _skipped(self, ident: str, title: str, status: str):
        """A song yt-dlp left out because it is in its archive: say so, and where it is."""
        there = self.find(ident, '' if self.place else self.result.url)
        title = title or (Path(there).stem if there else ident)
        self.result.items.append(Item(id=ident, title=title, progress=100.0, status=status, there=there, **self.place))
        self.on_update(self.result.items[-1])

    def _playlist_place(self, number: int, count: int) -> dict:
        if self.part is None:
            return {'playlist_index': number, 'n_entries': count}
        return {'playlist_index': self.part[0] + (number - 1) * self.part[1]}       # (``count``: only this part's)

    def _item(self) -> Item:
        if self.current is None:
            self.current = Item(status=texts.STATUS_STARTING)
            self.result.items.append(self.current)
        return self.current

    def stdout(self, line: str):
        line = ANSI.sub('', line)
        if line.startswith('MT_ITEM '):
            data = self._json(line)
            key, ident = str(data.get('extractor_key') or ''), str(data.get('id') or '')
            # playlist_count: the whole playlist. n_entries counts only the songs this yt-dlp was given (a part).
            self.current = Item(id=ident, title=str(data.get('title') or data.get('id') or ''),
                                status=texts.STATUS_DOWNLOADING, playlist_index=data.get('playlist_index'),
                                n_entries=data.get('playlist_count') or data.get('n_entries'),
                                link=str(data.get('webpage_url') or ''), info=data,
                                archive_id=f'{key.lower()} {ident}' if key and ident else '')
            self.result.items.append(self.current)
            self.on_update(self.current)
        elif line.startswith('MT_PROGRESS '):
            data = self._json(line)
            item = self._item()
            total = data.get('total_bytes') or data.get('total_bytes_estimate')
            done = data.get('downloaded_bytes')
            if data.get('fragment_count') and data.get('fragment_index'):
                item.progress = min(99.0, data['fragment_index'] / data['fragment_count'] * 100)
            elif total and done is not None:
                item.progress = min(99.0, done / total * 100)
            else:
                item.progress = None
            item.speed = f'{human_bytes(data.get("speed"))}/s' if data.get('speed') else ''
            item.eta = human_eta(data.get('eta'))
            item.status = texts.STATUS_DOWNLOADING if data.get('status') != 'finished' else texts.STATUS_PROCESSING
            self.on_update(item)
        elif line.startswith('MT_PP '):
            data = self._json(line)
            item = self.current
            # without a song: steps for the whole playlist, or before a song's details are known; no row of their own
            if item is not None and data.get('status') == 'started':
                item.status = texts.STATUS_STEPS.get(data.get('postprocessor'), texts.STATUS_PROCESSING)
                item.progress = None
                item.speed = item.eta = ''
                self.on_update(item)
        elif line.startswith('MT_FILE '):
            path = self._json(line)
            item = self._item()
            self.current = None                 # what comes from now on is about another song
            if isinstance(path, str) and path:
                if self.save is not None:
                    self.save(item, Path(path))
                else:
                    self._saved(item, Path(path))
                self.on_update(item)
        else:
            if place := _ITEM_OF.search(line):
                self.place = self._playlist_place(int(place[1]), int(place[2]))
            skip = _ARCHIVE_SKIP.search(line)
            if skip and skip[1] in self.done:   # left out on purpose: finished by the run being retried or continued
                self.result.already += 1
                self._skipped(skip[1], skip[2], texts.STATUS_DONE_EARLIER)
            elif skip:
                self.result.skipped += 1
                self._skipped(skip[1], skip[2], texts.STATUS_SKIPPED_HISTORY)
            elif live := _LIVE_NOW.search(line):
                item = Item(title=live[1], status=texts.STATUS_FAILED, error=texts.ERRORS['live'], **self.place)
                self.result.items.append(item)
                self.result.errors.append(item.error)
                self.on_update(item)
            elif _EXISTS.search(line):
                item = self._item()
                item.status = texts.STATUS_SKIPPED_EXISTS
                item.progress = 100.0
                self.result.skipped += 1        # since V4.3 counted: Download skipped again can fetch it anyway
                self.on_update(item)
                self.current = None
            self.log(hide_cookies(line))

    def stderr(self, line: str):
        line = ANSI.sub('', line)
        self.log(hide_cookies(line))
        # A sign-in problem can also arrive as a plain Python error line (e.g. Safari's PermissionError).
        cookie_trouble = cookie_error(line.translate(_APOSTROPHES).lower())
        # yt-dlp may print the same browser failure again while unwinding its exception.
        # It is one setup failure, not another failed song. Keep both raw lines in the log.
        if cookie_trouble and cookie_trouble in self.result.errors and self.current is None:
            return
        if line.startswith('ERROR:') or cookie_trouble:
            message = friendly_error(line)
            self.result.errors.append(message)
            item = self.current
            other = item is not None and self._about_another(line, item)
            if item is None or item.status in (texts.STATUS_DONE,) or other:
                subject = self._error_subject(line)
                item = Item(id=subject, title=subject, status=texts.STATUS_FAILED, **self.place)
                self.result.items.append(item)
            item.status = texts.STATUS_FAILED
            item.error = message
            item.progress = 0.0
            self.on_update(item)
            if not other:
                self.current = None

    def _saved(self, item: Item, path: Path):
        item.file = str(path)
        item.status = texts.STATUS_DONE
        item.progress = 100.0
        self.result.files.append(path)

    @staticmethod
    def _about_another(line: str, item: Item) -> bool:
        """Does the error name a song (``[youtube] ID:``) that is certainly not this one?"""
        named = re.match(r'ERROR:\s*\[[^\]]+\]\s*([^:\s]+):', line)
        return bool(named and item.id and item.id not in named[1] and named[1] not in item.id)

    @staticmethod
    def _error_subject(line: str) -> str:
        match = re.match(r'ERROR:\s*\[[^\]]+\]\s*([^:]+):', line)
        return match[1] if match else texts.ROW_SUBJECT_DEFAULT

    @staticmethod
    def _json(line: str):
        try:
            return json.loads(line.split(' ', 1)[1])
        except (IndexError, ValueError):
            return {}


# ---------- running ----------

def download(request: Request, guard: safety.OutputGuard, *, on_update=lambda item: None,
             log=lambda line: None, cancel=None) -> Result:
    """Download one URL (a track, playlist, set, channel...) into the output folder. A YouTube playlist or album is
    listed first and, when that is safe, downloaded in parts at the same time (V6.4, ``split_parts``): every part
    sees the whole playlist, so folders, file names, tags and the "3/16" numbers are the same as in one go."""
    subfolder = safety.VIDEOS if request.mode == 'video' else safety.DOWNLOADS
    if request.folder:
        subfolder = request.folder[0]
    home = guard.folder(*(request.folder or (subfolder,)))
    archive = archive_path(request.mode)
    archive.parent.mkdir(parents=True, exist_ok=True)

    def part(items=None):
        return _download_part(request, guard, subfolder, home, archive, items, on_update, log, cancel)

    parts = _split_plan(request, log, cancel)
    if not parts:
        result = part()
    else:
        outcomes = parallel.run_all(lambda _number, items: part(items), parts, workers=len(parts), cancel=cancel)
        result = Result(request.url)
        problem = None
        for outcome in outcomes:
            if outcome is parallel.NOT_RUN or isinstance(outcome, Cancelled):
                problem = Stopped(result)
                outcome = getattr(outcome, 'result', None)      # what this part finished before that
            if outcome is None:
                continue
            if isinstance(outcome, Result):
                result.items += outcome.items
                result.files += outcome.files
                result.errors += outcome.errors
                result.skipped += outcome.skipped
                result.already += outcome.already
                result.exit_code = result.exit_code or outcome.exit_code
            elif problem is None:
                problem = outcome
        _in_playlist_order(result)
        if problem is not None:
            raise problem
    if result.exit_code and not result.errors:
        result.errors.append(texts.EXIT_CODE.format(code=result.exit_code))
    elif not result.exit_code and not (result.files or result.errors or result.skipped or result.already
                                       or any(i.status.startswith(texts.STATUS_SKIPPED) for i in result.items)):
        # Success, but no file, no "already downloaded" and no error: yt-dlp's output has changed.
        result.errors.append(texts.UNREADABLE)
    if request.playlist_file:
        result.playlist_note = save_playlist(result.items, guard)
    return result


@contextmanager
def _in_order(parser: OutputParser):
    """(on_stdout, on_stderr) for ``proc.stream``: a helper thread hands the lines to ``parser`` one by one, in the order
    they came. yt-dlp goes on while a finished song is tidied and saved, and an error it reports meanwhile is about a
    later song. At the end (also after Cancel) every line that came is dealt with first: a finished song is saved."""
    lines, faults = queue.SimpleQueue(), []

    def work():
        while (entry := lines.get()) is not None:
            if faults:
                continue
            handle, line = entry
            try:
                handle(line)
            except BaseException as error:      # raised again below, in the download's own thread
                faults.append(error)

    def on_stdout(line):
        if faults:                              # stops yt-dlp
            raise faults[0]
        lines.put((parser.stdout, line))

    helper = threading.Thread(target=work, name='yt-dlp output', daemon=True)
    helper.start()
    try:
        yield on_stdout, lambda line: lines.put((parser.stderr, line))
    finally:
        lines.put(None)
        helper.join()
    if faults:
        raise faults[0]


def _in_playlist_order(result: Result):
    """Parts end in any order; Play and Send to Library take the songs as the playlist has them."""
    number = {item.file: item.playlist_index for item in result.items if item.file and item.playlist_index}
    result.items.sort(key=lambda item: item.playlist_index or math.inf)     # (without a number: last)
    result.files.sort(key=lambda path: number.get(str(path), math.inf))


def _download_part(request: Request, guard: safety.OutputGuard, subfolder: str, home: Path, archive: Path,
                   items: str | None, on_update, log, cancel) -> Result:
    """One yt-dlp run: the whole link, or one part of a playlist (``items``). Each run has its own temp folder.
    Raises ``Stopped`` when cancelled."""
    result = Result(request.url)

    with guard.workspace(subfolder) as temp:
        fresh = temp / 'finished'
        fresh.mkdir()
        known = temp / ('history.txt' if request.use_history else 'finished-before.txt')
        earlier = Earlier(guard, audio=request.mode == 'audio')
        if request.use_history:
            endings = suffixes(request)
            other = earlier.only_other('', endings, link=request.url)
            copy_history(archive, known, without=lambda ident: other or earlier.only_other(ident, endings))
        add_to_history(known, request.done)
        publisher = Publisher(guard, fresh, home, request.url, audio=request.mode == 'audio',
                              always_new=request.new_copy, log=log)

        def save(item: Item, path: Path):
            """A song yt-dlp finished: into the real folder, and only then into the history."""
            untidied = path.name
            try:
                if request.mode == 'audio' and request.thumbnail and path.suffix == '.wav':
                    tidy.add_cover(path, guard, log=log)
                if request.tidy and request.mode == 'audio' and path.is_file():
                    prefix = (request.template or '').removesuffix(ALBUM_FILE)              # an album's "01 - "
                    path = tidy.tidy_song(path, item.info, guard, prefix=prefix, cover=request.thumbnail, log=log)
                saved = publisher.save(path, item.link, item.id, untidied=untidied)
            except (MultitoolError, OSError, ValueError) as error:
                item.status, item.progress = texts.STATUS_FAILED, 0.0
                item.error = texts.NOT_SAVED.format(error=explain(error) or error)
                result.errors.append(item.error)
                return
            if saved is None:
                item.status, item.progress = texts.STATUS_SKIPPED_EXISTS, 100.0
                item.there = str(publisher.there or '')
                result.skipped += 1
            else:
                parser._saved(item, saved)
            if item.archive_id and (request.use_history or request.new_copy):       # not albums
                try:
                    add_to_history(archive, [item.archive_id])
                except OSError as error:
                    log(f'Not added to the download history: {explain(error) or error}')

        parser = OutputParser(result, on_update, log, done=request.done, save=save, items=items,
                              find=earlier.find)
        args = build_command(request, fresh, temp, archive=known, items=items)
        log('yt-dlp ' + ' '.join(json.dumps(a, ensure_ascii=False) if ' ' in a else a for a in args[1:]))
        try:
            with SLOTS.use(cancel), _in_order(parser) as (on_stdout, on_stderr):
                result.exit_code = proc.stream(args, on_stdout=on_stdout, on_stderr=on_stderr, cancel=cancel)
        except Cancelled:
            raise Stopped(result) from None
    return result


def _pip_python(program: str) -> str | None:
    """The Python that a pip-installed yt-dlp script runs with (named on its first line), if any."""
    try:
        with open(program, 'rb') as handle:
            first = handle.readline(300).decode('utf-8', 'ignore').strip()
    except OSError:
        return None
    if not first.startswith('#!'):
        return None
    parts = first[2:].split()
    return parts[0] if parts and os.path.isfile(parts[0]) else None


@contextmanager
def _spare_copy(program: Path):
    """A copy of a one-file yt-dlp in a temporary folder beside it, to update instead of the one in use; None when it
    cannot be one (a folder build, whose program does not start without its ``_internal``; a folder without write access,
    where yt-dlp says so itself)."""
    if (program.parent / '_internal').is_dir():
        yield None
        return
    try:
        folder = Path(tempfile.mkdtemp(prefix='.yt-dlp-update-', dir=program.parent))
    except OSError:
        yield None
        return
    try:
        yield Path(shutil.copy2(program, folder / program.name))
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def update_ytdlp(log=lambda line: None, cancel=None) -> str:
    """Update a yt-dlp that is the owner's (``app.setup`` updates every other one, ``Context.update_program``): `yt-dlp -U`,
    or pip when yt-dlp was installed with pip (it refuses to update itself). Returns the last output line.

    Never leaves it half replaced (v.8.10.0): a copy updates itself and must start, then takes the old one's place in one
    step. Where that is not possible (``_spare_copy``, pip), Cancel no longer stops it once it began.
    """
    lines = []

    def collect(line):
        lines.append(line)
        log(line)

    def last_line():
        return ANSI.sub('', next((l for l in reversed(lines) if l.strip()), ''))

    program = proc.exe('yt-dlp')
    place = Path(os.path.realpath(program))
    with _spare_copy(place) as spare:
        code = proc.stream([str(spare or program), '-U'], on_stdout=collect, on_stderr=collect,
                           cancel=cancel if spare else None)
        if spare and not code and not filecmp.cmp(spare, place, shallow=False):
            proc.run([spare, '--version'], cancel=cancel, timeout=120)
            os.replace(spare, place)
    if code and 'pip' in last_line().lower():
        python = _pip_python(program)
        if not python:
            raise MultitoolError(texts.UPDATE_PIP)
        lines.clear()
        code = proc.stream([python, '-m', 'pip', 'install', '-U', 'yt-dlp'], on_stdout=collect, on_stderr=collect)
    if code:
        raise MultitoolError(texts.UPDATE_FAILED.format(line=last_line()))
    return last_line()


# ---------- SoundCloud artwork ----------

ARTWORK_SIZES = ('original', 't500x500', 'crop', 't300x300', 'large')
ARTWORK_FETCHES = 6        # images downloaded at the same time; they are still saved in the set's order
IMAGE_TYPES = [(b'\xff\xd8\xff', '.jpg'), (b'\x89PNG', '.png'), (b'GIF8', '.gif'), (b'RIFF', '.webp')]
USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AudioMultitool'


def is_soundcloud(url: str) -> bool:
    host = urlparse(url).netloc.lower().split(':')[0]
    return host == 'snd.sc' or host == 'soundcloud.com' or host.endswith('.soundcloud.com')


def artwork_candidates(info: dict) -> list[str]:
    """Artwork links for one track, best first: the original upload, then the largest fixed sizes."""
    thumbs = [t for t in info.get('thumbnails') or [] if t.get('url')]
    by_id = {t.get('id'): t['url'] for t in thumbs}
    urls = [by_id[i] for i in ARTWORK_SIZES if i in by_id]
    urls += [t['url'] for t in sorted(thumbs, key=lambda t: -(t.get('width') or 0))]
    if info.get('thumbnail'):
        urls.append(info['thumbnail'])
    seen, ordered = set(), []
    for url in urls:
        if url not in seen:
            seen.add(url)
            ordered.append(url)
    return ordered


def image_extension(data: bytes) -> str | None:
    for magic, ext in IMAGE_TYPES:
        if data.startswith(magic):
            return ext
    return None


def fetch(url: str, cancel=None, timeout: float = 30) -> bytes:
    """Download an image. Only http and https links are opened (never file:, ftp: …): ValueError otherwise."""
    if urlparse(str(url)).scheme.lower() not in ('http', 'https'):
        raise ValueError(f'not a web link: {url}')
    from core import net    # here, not at the top: it costs ~30 ms of start-up and is only needed for covers
    request = net.Request(url, agent=USER_AGENT, cancel=cancel)
    chunks = []
    with net.opener(system.ssl_context()).open(request, timeout=timeout) as response:
        while block := response.read(256 * 1024):
            chunks.append(block)
    return b''.join(chunks)


def best_artwork(info: dict, cancel=None, log=lambda line: None, fetcher=fetch) -> tuple[bytes, str, str]:
    """Download the best artwork that works. Returns (data, extension, link)."""
    for url in artwork_candidates(info):
        try:
            data = fetcher(url, cancel)
        except (OSError, ValueError) as error:      # HTTP errors, timeouts, malformed or non-web links
            log(f'Artwork {url}: {error}')
            continue
        ext = image_extension(data)
        if ext:
            return data, ext, url
        log(f'Artwork {url}: not an image')
    raise MultitoolError(texts.NO_ARTWORK)


def artwork(url: str, guard: safety.OutputGuard, *, on_update=lambda item: None, log=lambda line: None,
            cancel=None, fetcher=fetch) -> Result:
    """Save the full-size artwork of a SoundCloud track, set, or profile into "Artwork"."""
    result = Result(url, kind='artwork')
    if not is_soundcloud(url):
        result.errors.append(texts.NOT_SOUNDCLOUD)
        return result
    saved: dict[str, dict] = {}             # image hash -> {'path', 'items'}: a shared cover is saved once
    parser_errors = []
    waiting: deque = deque()                # (info, item, image future), in yt-dlp's order
    pool = ThreadPoolExecutor(max_workers=ARTWORK_FETCHES, thread_name_prefix='artwork')

    def entry(line: str):
        line = ANSI.sub('', line).strip()
        if not line.startswith('{'):
            if line:
                log(hide_cookies(line))
            return
        try:
            info = json.loads(line)
        except ValueError:
            return
        title = str(info.get('title') or info.get('id') or texts.ARTWORK_TITLE_DEFAULT)
        item = Item(id=str(info.get('id') or ''), title=title, status=texts.STATUS_GETTING_ARTWORK, progress=None,
                    playlist_index=info.get('playlist_index'), n_entries=info.get('n_entries'))
        result.items.append(item)
        on_update(item)
        # The image downloads in the background while yt-dlp reads the next tracks.
        waiting.append((info, item, pool.submit(best_artwork, info, cancel, log, fetcher)))
        save_finished(limit=ARTWORK_FETCHES * 2)

    def save_finished(limit: int):
        """Save images in yt-dlp's order (that order decides the set-cover names): every one at
        the front that is ready, and wait for more while over ``limit`` are pending."""
        while waiting and (len(waiting) > limit or waiting[0][2].done()):
            if cancel is not None:
                cancel.check()
            info, item, future = waiting.popleft()
            save(info, item, future)

    def save(info, item, future):
        title = item.title
        artist = str(info.get('uploader') or info.get('artist') or '')
        try:
            data, ext, link = future.result()
        except MultitoolError as error:
            item.status, item.error, item.progress = texts.STATUS_FAILED, str(error), 0.0
            result.errors.append(f'{title}: {error}')
            on_update(item)
            return
        digest = hashlib.sha256(data).hexdigest()
        avatar = '/avatars-' in link
        if digest in saved:
            shared = saved[digest]
            set_title = info.get('playlist_title')
            if set_title and len(shared['items']) == 1:
                # A cover shared by tracks of a set is the set's cover: name the file after the set.
                old = shared['path']
                new = guard.rename_own(old, f'{set_title}{old.suffix}', source=url, kind='artwork')
                shared['path'] = new
                result.files[result.files.index(old)] = new
                first = shared['items'][0]
                first.file = str(new)
                if first.status.startswith(texts.STATUS_DONE):
                    first.status = texts.STATUS_DONE_SET_COVER + first.status[len(texts.STATUS_DONE):]
                on_update(first)
            shared['items'].append(item)
            item.status, item.progress, item.file = (texts.STATUS_SAME_COVER_AS.format(name=shared['path'].name), 100.0,
                                                     str(shared['path']))
            result.skipped += 1
            on_update(item)
            return
        parts = [safety.ARTWORK]
        if info.get('playlist_title'):
            parts.append(str(info['playlist_title']))
        folder = guard.folder(*parts)
        name = (f'{artist} - {title}' if artist else title) + ext
        with guard.workspace(safety.ARTWORK) as temp:
            temp_file = temp / ('artwork' + ext)
            temp_file.write_bytes(data)
            path = guard.finalize(temp_file, folder, name, source=info.get('webpage_url') or url,
                                  kind='artwork', cancel=cancel)
        saved[digest] = {'path': path, 'items': [item]}
        size = _image_size(data)
        item.status = (texts.STATUS_DONE_AVATAR if avatar else texts.STATUS_DONE) + \
            (f' · {size[0]}×{size[1]}' if size else '')
        item.progress, item.file = 100.0, str(path)
        result.files.append(path)
        on_update(item)

    def stderr(line: str):
        line = ANSI.sub('', line)
        log(hide_cookies(line))
        if problem := _reading_problem(line, parser_errors):
            parser_errors.append(problem)

    # --ignore-no-formats-error: read the track's details even when its audio can't be downloaded
    # (DRM, Go+ only, region locked). Only the public artwork image is fetched, never the audio.
    args = [*_ytdlp(), '--ignore-errors', '--ignore-no-formats-error', '-j', '--', url]
    try:
        result.exit_code = proc.stream(args, on_stdout=entry, on_stderr=stderr, cancel=cancel)
        save_finished(limit=0)
        if cancel is not None:
            cancel.check()
    except Cancelled:
        raise Stopped(result) from None
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    result.errors.extend(parser_errors)
    if result.exit_code and not result.errors and not result.files:
        result.errors.append(texts.EXIT_CODE.format(code=result.exit_code))
    return result


def _image_size(data: bytes) -> tuple[int, int] | None:
    """Width and height of a PNG or JPEG, read from its header."""
    if data.startswith(b'\x89PNG') and len(data) >= 24:
        return struct.unpack('>II', data[16:24])
    if data.startswith(b'\xff\xd8'):
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            length = struct.unpack('>H', data[i + 2:i + 4])[0]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack('>HH', data[i + 5:i + 9])
                return width, height
            i += 2 + length
    return None


# ---------- albums ----------

ALBUM_FILE = f'{ARTIST_NAME}{TITLE_NAME}.%(ext)s'      # after the track number: "01 - Artist - Title.m4a"
VARIOUS = 'Various Artists'


@dataclass
class AlbumTrack:
    url: str
    title: str
    artist: str = ''
    duration: float | None = None
    source: str = ''                    # the link it was found in (a set, a playlist, or the track itself)
    named: bool = True                  # False: the site listed only a number (see ``read_names``)


@dataclass
class Listing:
    """The tracks behind one link."""
    url: str
    title: str = ''                     # the set's / playlist's title ('' for a single track)
    tracks: list[AlbumTrack] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


@dataclass
class Album:
    name: str                           # album tag and folder name (inside "Albums")
    tracks: list[AlbumTrack]            # in album order
    audio_rule: str = 'm4a_else_mp3'
    audio_quality: str = 'best'         # as in Request
    cover: bytes | None = None          # embedded in every song; None keeps each song's own artwork
    tidy: bool = False                  # as in Request
    only: tuple[int, ...] = ()          # a retry: just the tracks with these numbers; () = all


def retry_album(album: Album, result: Result) -> Album:
    """Retry failed for an album: the same album, but only the tracks that did not make it, with their own numbers."""
    return dataclasses.replace(album, only=tuple(result.missing))


def title_from_link(url: str) -> str:
    """'https://soundcloud.com/forss/city-ports' -> 'city ports'. SoundCloud lists a set's
    tracks without titles; the real title appears as soon as the track downloads."""
    slug = urlparse(url).path.rstrip('/').rsplit('/', 1)[-1]
    return re.sub(r'[-_]+', ' ', slug).strip() or url


def album_track(info: dict, source: str) -> AlbumTrack | None:
    url = str(info.get('webpage_url') or info.get('url') or '')
    if not re.match(r'https?://', url, re.I):
        return None
    duration = info.get('duration')
    title = str(info.get('title') or '')
    named = bool(title) or not _track_number(url)
    if not named:
        title = texts.TRACK_UNNAMED.format(number=info.get('playlist_index') or _track_number(url))
    return AlbumTrack(url=url, title=title or title_from_link(url), named=named,
                      artist=str(info.get('artist') or info.get('uploader') or info.get('channel') or ''),
                      duration=float(duration) if isinstance(duration, (int, float)) else None, source=source)


def _track_number(url: str) -> str:
    """The number a link ends in when that is all it says: SoundCloud lists the tracks of a set after the fifth as
    "api-v2.soundcloud.com/tracks/46364310", without a title. '' for a link with a name in it."""
    last = urlparse(url).path.rstrip('/').rsplit('/', 1)[-1]
    return last if last.isdigit() else ''


def read_names(tracks: list[AlbumTrack], *, on_name=lambda track, found: None, log=lambda line: None, cancel=None):
    """Read the tracks the site listed only as a number: ``on_name(track, found)`` for each, ``found`` being the same
    track with its title, artist and length (the tracks themselves are not changed). Nothing is downloaded. The tracks
    are shared out over at most "Downloads at once" yt-dlp programs, so a big set does not start one per track."""
    waiting = [track for track in tracks if not track.named]
    groups = [waiting[start::parallel.download_workers()] for start in range(parallel.download_workers())]

    def read(_index, group):
        by_number = {_track_number(track.url): track for track in group}

        def stdout(line: str):
            line = ANSI.sub('', line).strip()
            try:
                info = json.loads(line) if line.startswith('{') else {}
            except ValueError:
                return
            track = by_number.get(str(info.get('id')))
            if track is not None and info.get('title'):
                found = album_track({**info, 'webpage_url': track.url}, track.source)
                on_name(track, found)

        with SLOTS.use(cancel):
            proc.stream([*_ytdlp(), '--ignore-errors', '--ignore-no-formats-error', '-j', '--',
                         *(track.url for track in group)], on_stdout=stdout,
                        on_stderr=lambda line: log(hide_cookies(ANSI.sub('', line))), cancel=cancel)

    outcomes = parallel.run_all(read, [group for group in groups if group], workers=parallel.download_workers(),
                                cancel=cancel)
    for outcome in outcomes:
        if isinstance(outcome, MultitoolError) and not isinstance(outcome, Cancelled):
            log(f'Some track names could not be read: {outcome}')


def list_tracks(url: str, *, playlist: str | None = None, log=lambda line: None, cancel=None) -> Listing:
    """List the tracks behind a link without downloading anything (a set or playlist is listed
    quickly, without opening every track)."""
    listing = Listing(url)

    def stdout(line: str):
        line = ANSI.sub('', line).strip()
        if not line.startswith('{'):
            if line:
                log(hide_cookies(line))
            return
        try:
            info = json.loads(line)
        except ValueError:
            return
        track = album_track(info, url)
        if track is None:
            return
        if info.get('playlist_title') and not listing.title:
            listing.title = str(info['playlist_title'])
        listing.tracks.append(track)

    def stderr(line: str):
        line = ANSI.sub('', line)
        log(hide_cookies(line))
        if problem := _reading_problem(line, listing.errors):
            listing.errors.append(problem)

    args = [*_ytdlp(), '--ignore-errors', '--flat-playlist', '-j']
    if playlist == PLAYLIST_VIDEO:
        args.append('--no-playlist')
    elif playlist == PLAYLIST_ALL:
        args.append('--yes-playlist')
    code = proc.stream(args + ['--', url], on_stdout=stdout, on_stderr=stderr, cancel=cancel)
    if code and not listing.tracks and not listing.errors:
        listing.errors.append(texts.EXIT_CODE.format(code=code))
    return listing


def list_album(urls, *, playlist: str | None = None, log=lambda line: None, cancel=None,
               report=lambda done, total: None) -> list[Listing]:
    """list_tracks for several links at once; one Listing per link, in the given order.

    ``playlist`` applies to links that are a video inside a playlist (…watch?v=…&list=…):
    PLAYLIST_VIDEO lists just the video, anything else lists the whole playlist."""
    urls = list(urls)
    finished = []

    def one(number, url):
        choice = None
        if is_video_in_playlist(url):
            choice = PLAYLIST_VIDEO if playlist == PLAYLIST_VIDEO else PLAYLIST_ALL
        try:
            return list_tracks(url, playlist=choice, log=log, cancel=cancel)
        finally:
            finished.append(number)
            report(len(finished), len(urls))

    outcomes = parallel.run_all(one, urls, workers=parallel.download_workers(), cancel=cancel)
    if cancel is not None:
        cancel.check()
    return [outcome if isinstance(outcome, Listing) else Listing(url, errors=[str(outcome)])
            for url, outcome in zip(urls, outcomes)]


def album_tracks(listings: list[Listing]) -> list[AlbumTrack]:
    """Every track of every link, in order, each once."""
    seen, tracks = set(), []
    for listing in listings:
        for track in listing.tracks:
            if track.url not in seen:
                seen.add(track.url)
                tracks.append(track)
    return tracks


def default_album_name(listings: list[Listing]) -> str:
    for listing in listings:
        if listing.title:
            return listing.title
    tracks = album_tracks(listings)
    return tracks[0].title if len(tracks) == 1 else ''


def album_cover(data: bytes, guard: safety.OutputGuard, cancel=None) -> bytes:
    """A cover every format accepts: JPEG and PNG as they are, any other image (WebP, BMP…) as JPEG."""
    try:
        tags.image_mime(data)
        return bytes(data)
    except TagError:
        pass
    with guard.workspace(safety.ALBUMS) as workspace:
        # No extension: FFmpeg must probe the bytes (.img can select the GEM image decoder).
        source, output = workspace / 'cover-in', workspace / 'cover.jpg'
        source.write_bytes(data)
        try:
            proc.run([proc.exe('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'error', '-y', '-i', str(source),
                      '-frames:v', '1', '-q:v', '2', '-f', 'mjpeg', str(output)], cancel=cancel)
        except ProcessFailed as error:
            raise TagError(texts.COVER_UNREADABLE.format(error=error)) from error
        return output.read_bytes()


def tag_album_file(path, guard: safety.OutputGuard, changes: dict, cover: bytes | None, *, source=None,
                   cancel=None) -> tags.TagInfo:
    """Write album tags into a song this app downloaded. The tags are written on a copy, checked
    (tags as asked, the cover there, the audio untouched) and only then swapped in."""
    path = guard.check(path)
    with guard.workspace(safety.ALBUMS) as workspace:
        temp, stamp = guard.copy_original_in(path, workspace, cancel)
        before = tags.read_tags(temp)
        audio_before = media.audio_fingerprint(temp, cancel)
        after = tags.write_tags(temp, guard, changes, cover=tags.KEEP if cover is None else cover)
        problems = tags.same_fields(tags.expected_fields(before.fields, changes, False, before.can_explicit),
                                    after.fields)
        if problems:
            raise TagError('; '.join(problems))
        if cover is not None and after.cover_count != 1:
            raise TagError(texts.COVER_CHECK_FAILED.format(count=after.cover_count))
        if media.audio_fingerprint(temp, cancel) != audio_before:
            raise TagError(texts.AUDIO_CHANGED)
        if cancel is not None:
            cancel.check()
        guard.replace_own(temp, path, loaded=stamp.sha256, source=source, kind='album')
    return after


def _in_album(folder: Path, prefix: str, track: AlbumTrack, rule: str, guard: safety.OutputGuard) -> bool:
    """Does a reused album folder have this track at this number already? Known without downloading it again when its
    file has the format the rule makes for sure; otherwise the finished download is compared (``Publisher``)."""
    ending = next(iter(AUDIO_SUFFIXES.get(rule, ())), None)
    return any(path.name.startswith(prefix) and path.suffix.lower() == ending and from_link(path, track.url, guard)
               for path in folder.iterdir())


def download_album(album: Album, guard: safety.OutputGuard, *, on_update=lambda item: None,
                   log=lambda line: None, cancel=None) -> Result:
    """Download an album's tracks into "Albums/<name>" (several at a time), named
    "01 - Artist - Title" in album order, then tag every song: album, track number (3/12),
    album artist, and the album cover if one was chosen.

    Tracks are always downloaded (the download history is not used, so an album is never left
    with holes), but files already in the album folder are never replaced. After Cancel the songs that were finished
    still get their album tags, and ``Stopped`` says which tracks are missing.
    """
    name = album.name.strip()
    if not name:
        raise MultitoolError(texts.ALBUM_NAME_NEEDED)
    if not album.tracks:
        raise MultitoolError(texts.ALBUM_TRACKS_NEEDED)
    result = Result(name, kind='album')
    cover = album_cover(album.cover, guard, cancel) if album.cover else None
    folder = (safety.ALBUMS, name)
    album_folder = guard.folder(*folder)        # the first album also creates "Albums"
    folder = (safety.ALBUMS, album_folder.name)
    total = len(album.tracks)
    width = max(2, len(str(total)))

    wanted = [(number, track) for number, track in enumerate(album.tracks, 1) if not album.only or number in album.only]
    saved: dict[int, list] = {}                 # track number -> [(path, item)], also of a download that was cancelled

    def fetch(_index, numbered):
        position, track = numbered

        def update(item):
            if item.status == texts.STATUS_DONE and item.file:
                saved.setdefault(position, []).append((Path(item.file), item))
            item.playlist_index, item.n_entries = position, total
            item.title = item.title or track.title
            if item.status == texts.STATUS_DONE:
                item.status = texts.STATUS_DOWNLOADED      # "Done" once the album tags are in
            on_update(item)

        prefix = f'{position:0{width}d} - '
        if _in_album(album_folder, prefix, track, album.audio_rule, guard):     # made by an earlier run: left as it is
            item = Item(title=track.title, status=texts.STATUS_SKIPPED_EXISTS, progress=100.0)
            update(item)
            return Result(track.url, items=[item], skipped=1)
        request = Request(track.url, 'audio', album.audio_rule, PLAYLIST_VIDEO, use_history=False, folder=folder,
                          template=prefix + ALBUM_FILE, thumbnail=cover is None, tidy=album.tidy,
                          audio_quality=album.audio_quality)
        return download(request, guard, on_update=update, log=log, cancel=cancel)

    outcomes = parallel.run_all(fetch, wanted, workers=parallel.download_workers(), cancel=cancel)
    songs = []                                  # (track number, path, item, link), in album order
    for (number, track), outcome in zip(wanted, outcomes):
        songs += [(number, path, item, track.url) for path, item in saved.get(number, []) if path.is_file()]
        if isinstance(outcome, Result):
            result.items.extend(outcome.items)
            result.errors.extend(f'{number}. {track.title}: {e}' for e in outcome.errors)
            result.skipped += outcome.skipped
            if not outcome.files and not outcome.skipped:
                result.missing.append(number)
        elif cancel is not None and cancel.cancelled:
            result.items.extend(outcome.result.items if isinstance(outcome, Stopped) else ())
            if number not in saved:
                result.missing.append(number)
        else:
            item = Item(title=track.title, status=texts.STATUS_FAILED, error=str(outcome), progress=0.0,
                        playlist_index=number, n_entries=total)
            result.items.append(item)
            result.errors.append(f'{number}. {track.title}: {outcome}')
            result.missing.append(number)
            on_update(item)

    artists = set()
    whole = [path for _, path, _, _ in songs]
    if album.only and songs:                    # a retry: the album artist is that of the whole album
        others = tuple(f'{number:0{width}d} - ' for number in range(1, total + 1) if number not in album.only)
        whole += [path for path in album_folder.iterdir() if path.name.startswith(others)]
    for path in whole:
        try:
            artists.add(tags.read_tags(path).fields['artist'].strip())
        except MultitoolError:
            pass
    artists.discard('')
    album_artist = next(iter(artists)) if len(artists) == 1 else (VARIOUS if artists else '')

    def tag(_index, song):
        position, path, item, link = song
        if item is not None:
            item.status, item.progress = texts.STATUS_WRITING_ALBUM_TAGS, None
            on_update(item)
        changes = {'album': name, 'track': f'{position}/{total}'}
        if album_artist:
            changes['album_artist'] = album_artist
        try:
            tag_album_file(path, guard, changes, cover, source=link)
        except MultitoolError as error:
            log(f'{path.name}: album tags not written: {error}')
            result.errors.append(texts.ALBUM_TAGS_FAILED_ERROR.format(position=position, name=path.name, error=error))
            if item is not None:
                item.status, item.progress = texts.STATUS_DOWNLOADED_TAGS_FAILED, 100.0
                item.error = texts.ALBUM_TAGS_FAILED_ITEM.format(error=error)
                on_update(item)
            return
        if item is not None:
            item.status, item.progress = texts.STATUS_DONE, 100.0
            on_update(item)

    parallel.run_all(tag, songs, workers=parallel.file_workers())       # Cancel never leaves a song half an album's
    result.files = [path for _, path, _, _ in songs]
    if cancel is not None and cancel.cancelled:
        raise Stopped(result)
    return result
