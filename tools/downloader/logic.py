"""Downloading audio (or video) from any site yt-dlp supports. No window code here.

yt-dlp runs as the installed yt-dlp.exe (so `yt-dlp -U` keeps working) and reports
everything as JSON lines, marked with MT_ prefixes:
  MT_ITEM      an item is about to download (id, title, playlist info)
  MT_PROGRESS  download progress (bytes, speed, ETA)
  MT_PP        a post-processing step (extract audio, embed cover, ...)
  MT_FILE      the final file path
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from core import proc, safety, settings
from core.errors import Cancelled, MultitoolError

TOOL_ID = 'downloader'

AUDIO_RULES = {
    'm4a_else_mp3': ('M4A if available, else MP3 (V0)',
                     ['-f', 'ba[ext=m4a]/ba', '-x', '--audio-format', 'm4a>best/mp3', '--audio-quality', '0']),
    'original': ('Keep original stream (no re-encoding)', ['-f', 'ba', '-x']),
    'mp3': ('Always MP3 (V0)', ['-f', 'ba', '-x', '--audio-format', 'mp3', '--audio-quality', '0']),
}
VIDEO_ARGS = ['-f', 'bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b', '--merge-output-format', 'mp4']
AUDIO_TEMPLATE = '%(playlist_title|.)s/%(artist,uploader)s - %(title)s.%(ext)s'
VIDEO_TEMPLATE = '%(playlist_title|.)s/%(uploader)s - %(title)s.%(ext)s'

PLAYLIST_ASK, PLAYLIST_VIDEO, PLAYLIST_ALL = 'ask', 'video', 'playlist'
DEFAULTS = {'mode': 'audio', 'format': 'm4a_else_mp3', 'playlist': PLAYLIST_ASK, 'archives_imported': False}

PROGRESS_TEMPLATE = ('download:MT_PROGRESS %(progress.{status,downloaded_bytes,total_bytes,total_bytes_estimate,'
                     'speed,eta,fragment_index,fragment_count})j')
PP_TEMPLATE = 'postprocess:MT_PP %(progress.{status,postprocessor})j'
ITEM_PRINT = ('before_dl:MT_ITEM %(.{id,title,uploader,artist,playlist_title,playlist_index,n_entries,'
              'webpage_url,extractor_key})j')
FILE_PRINT = 'after_move:MT_FILE %(filepath)j'

ANSI = re.compile(r'\x1b\[[0-9;]*[A-Za-z]')
ERRORS = [
    ('private video', 'Private video'),
    ('members-only', 'Members-only'),
    ('join this channel', 'Members-only'),
    ("confirm you're not a bot", "The site asked to confirm you're not a bot. Try Update yt-dlp, then retry."),
    ('confirm your age', 'Age-restricted (needs a signed-in account)'),
    ('drm', "DRM-protected: this can't be downloaded"),
    ('not available in your country', 'Blocked in your country'),
    ('geo restrict', 'Blocked in your country'),
    ('unsupported url', 'This link or site is not supported'),
    ('requested format is not available', 'No downloadable audio format was offered'),
    ('http error 404', 'Not found (404)'),
    ('http error 403', 'Access denied (403). Try Update yt-dlp, then retry.'),
    ('video unavailable', 'Unavailable'),
    ('this track is not available', 'Unavailable'),
    ('premium', 'Needs a paid subscription'),
    ('unable to download', 'Download failed (network?)'),
]

_ARCHIVE_SKIP = re.compile(r'\[download\] (.+?): has already been recorded in the archive')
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
    """One URL per line (or separated by spaces). Keeps order, drops duplicates and non-links."""
    seen, urls = set(), []
    for token in re.split(r'\s+', text or ''):
        token = token.strip().strip('"\'<>')
        if not re.match(r'https?://', token, re.I):
            continue
        if token not in seen:
            seen.add(token)
            urls.append(token)
    return urls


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
    existing = []
    if target.is_file():
        existing = [line.strip() for line in target.read_text('utf-8', errors='replace').splitlines() if line.strip()]
    known = set(existing)
    added = []
    for source in sources:
        source = Path(source)
        if not source.is_file():
            continue
        for line in source.read_text('utf-8', errors='replace').splitlines():
            line = line.strip()
            if line and line not in known:
                known.add(line)
                added.append(line)
    if added:
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, 'a', encoding='utf-8', newline='\n') as handle:
            if existing and not target.read_text('utf-8', errors='replace').endswith('\n'):
                handle.write('\n')
            handle.write('\n'.join(added) + '\n')
    return len(added)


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


def build_command(request: Request, home: Path, temp: Path, *, ytdlp: str | None = None,
                  ffmpeg: str | None = None, archive: Path | None = None) -> list[str]:
    if request.mode not in ('audio', 'video'):
        raise MultitoolError(f'Unknown mode {request.mode!r}')
    if request.mode == 'audio' and request.audio_rule not in AUDIO_RULES:
        raise MultitoolError(f'Unknown audio format rule {request.audio_rule!r}')
    args = [ytdlp or proc.exe('yt-dlp'),
            '--encoding', 'utf-8', '--newline', '--progress', '--no-quiet', '--no-colors',
            '--progress-template', PROGRESS_TEMPLATE, '--progress-template', PP_TEMPLATE,
            '--print', ITEM_PRINT, '--print', FILE_PRINT]
    if request.mode == 'audio':
        args += AUDIO_RULES[request.audio_rule][1]
        template = AUDIO_TEMPLATE
    else:
        args += VIDEO_ARGS
        template = VIDEO_TEMPLATE
    args += ['--embed-metadata', '--embed-thumbnail', '--convert-thumbnails', 'jpg',
             '--download-archive', str(archive or archive_path(request.mode)),
             '--no-overwrites', '--no-post-overwrites',
             '-P', f'home:{home}', '-P', f'temp:{temp}', '-o', template]
    try:
        args += ['--ffmpeg-location', ffmpeg or proc.exe('ffmpeg')]
    except MultitoolError:
        pass
    if request.playlist == PLAYLIST_VIDEO:
        args.append('--no-playlist')
    elif request.playlist == PLAYLIST_ALL:
        args.append('--yes-playlist')
    args += ['--', request.url]
    return args


# ---------- output parsing ----------

def friendly_error(line: str) -> str:
    text = ANSI.sub('', line)
    lower = text.lower()
    for needle, message in ERRORS:
        if needle in lower:
            return message
    text = re.sub(r'^ERROR:\s*', '', text).strip()
    return text[:200] or 'Failed'


@dataclass
class Item:
    id: str = ''
    title: str = ''
    status: str = 'Waiting'
    progress: float | None = 0.0
    speed: str = ''
    eta: str = ''
    file: str = ''
    error: str = ''
    playlist_index: int | None = None
    n_entries: int | None = None


@dataclass
class Result:
    url: str
    items: list[Item] = field(default_factory=list)
    files: list[Path] = field(default_factory=list)
    skipped: int = 0
    errors: list[str] = field(default_factory=list)
    exit_code: int = 0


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

    def __init__(self, result: Result, on_update=lambda item: None, log=lambda line: None):
        self.result = result
        self.on_update = on_update
        self.log = log
        self.current: Item | None = None

    def _item(self) -> Item:
        if self.current is None:
            self.current = Item(status='Starting')
            self.result.items.append(self.current)
        return self.current

    def stdout(self, line: str):
        line = ANSI.sub('', line)
        if line.startswith('MT_ITEM '):
            data = self._json(line)
            self.current = Item(id=str(data.get('id') or ''), title=str(data.get('title') or data.get('id') or ''),
                                status='Downloading', playlist_index=data.get('playlist_index'),
                                n_entries=data.get('n_entries'))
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
            item.status = 'Downloading' if data.get('status') != 'finished' else 'Processing'
            self.on_update(item)
        elif line.startswith('MT_PP '):
            data = self._json(line)
            item = self._item()
            if data.get('status') == 'started':
                step = {'ExtractAudio': 'Extracting audio', 'EmbedThumbnail': 'Embedding cover',
                        'Metadata': 'Writing tags', 'FFmpegMetadata': 'Writing tags', 'Merger': 'Merging video',
                        'ThumbnailsConvertor': 'Preparing cover', 'FixupM4a': 'Fixing container'}
                item.status = step.get(data.get('postprocessor'), 'Processing')
                item.progress = None
                item.speed = item.eta = ''
                self.on_update(item)
        elif line.startswith('MT_FILE '):
            path = self._json(line)
            item = self._item()
            if isinstance(path, str) and path:
                item.file = path
                item.status = 'Done'
                item.progress = 100.0
                self.result.files.append(Path(path))
                self.on_update(item)
            self.current = None
        else:
            skip = _ARCHIVE_SKIP.search(line)
            if skip:
                self.result.skipped += 1
                self.result.items.append(Item(id=skip[1], title=skip[1], status='Skipped (already downloaded)',
                                              progress=100.0))
                self.on_update(self.result.items[-1])
            elif _EXISTS.search(line):
                item = self._item()
                item.status = 'Skipped (file already exists)'
                item.progress = 100.0
                self.on_update(item)
                self.current = None
            self.log(line)

    def stderr(self, line: str):
        line = ANSI.sub('', line)
        self.log(line)
        if line.startswith('ERROR:'):
            message = friendly_error(line)
            self.result.errors.append(message)
            item = self.current
            if item is None or item.status in ('Done',):
                item = Item(title=self._error_subject(line), status='Failed')
                self.result.items.append(item)
            item.status = 'Failed'
            item.error = message
            item.progress = 0.0
            self.on_update(item)
            self.current = None

    @staticmethod
    def _error_subject(line: str) -> str:
        match = re.match(r'ERROR:\s*\[[^\]]+\]\s*([^:]+):', line)
        return match[1] if match else 'Link'

    @staticmethod
    def _json(line: str):
        try:
            return json.loads(line.split(' ', 1)[1])
        except (IndexError, ValueError):
            return {}


# ---------- running ----------

def download(request: Request, guard: safety.OutputGuard, *, on_update=lambda item: None,
             log=lambda line: None, cancel=None) -> Result:
    """Download one URL (a track, playlist, set, channel...) into the output folder."""
    subfolder = safety.VIDEOS if request.mode == 'video' else safety.DOWNLOADS
    home = guard.folder(subfolder)
    archive = archive_path(request.mode)
    archive.parent.mkdir(parents=True, exist_ok=True)
    result = Result(request.url)
    parser = OutputParser(result, on_update, log)
    with guard.workspace(subfolder) as temp:
        args = build_command(request, home, temp, archive=archive)
        log('yt-dlp ' + ' '.join(json.dumps(a, ensure_ascii=False) if ' ' in a else a for a in args[1:]))
        result.exit_code = proc.stream(args, on_stdout=parser.stdout, on_stderr=parser.stderr, cancel=cancel)
    for path in result.files:
        try:
            if path.is_file():
                guard.record(path, source=request.url, kind='download')
            else:
                log(f'Finished file not found: {path}')
        except MultitoolError as error:
            log(f'Not recorded: {error}')
    if result.exit_code and not result.errors:
        result.errors.append(f'yt-dlp exited with code {result.exit_code}; see the Technical log.')
    return result


def update_ytdlp(log=lambda line: None, cancel=None) -> str:
    """Run `yt-dlp -U`. Returns its last output line."""
    lines = []

    def collect(line):
        lines.append(line)
        log(line)

    code = proc.stream([proc.exe('yt-dlp'), '-U'], on_stdout=collect, on_stderr=collect, cancel=cancel)
    last = next((l for l in reversed(lines) if l.strip()), '')
    if code:
        raise MultitoolError(f'yt-dlp update failed: {ANSI.sub("", last)}')
    return ANSI.sub('', last)
