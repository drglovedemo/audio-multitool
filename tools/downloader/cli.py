"""Command line: python -m tools.downloader [--video] [--format mp3|m4a|wav|flac|opus|original|m4a_else_mp3] URL..."""
from __future__ import annotations

import argparse
import sys

from core import parallel
from core.errors import MultitoolError
from core.safety import current_guard

from . import logic


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog='python -m tools.downloader', description='Download audio or video.')
    parser.add_argument('urls', nargs='+')
    parser.add_argument('--video', action='store_true', help='download video instead of audio')
    parser.add_argument('--format', default=logic.options()['format'], choices=list(logic.AUDIO_RULES))
    parser.add_argument('--mp3-quality', default=logic.options()['audio_quality'], choices=list(logic.MP3_QUALITY))
    parser.add_argument('--video-format', default=logic.options()['video_format'], choices=list(logic.VIDEO_FORMATS))
    parser.add_argument('--video-quality', default=logic.options()['video_quality'], choices=list(logic.VIDEO_QUALITY))
    parser.add_argument('--playlist', choices=['video', 'playlist'], help='for video links inside a playlist')
    parser.add_argument('--tidy', action=argparse.BooleanOptionalAction, default=logic.options()['tidy'],
                        help='correct names, release date and cover of songs (as "Tidy names and covers" in the app)')
    args = parser.parse_args(argv)
    guard = current_guard()

    def one(_number, url):
        request = logic.Request(url, 'video' if args.video else 'audio', args.format, args.playlist,
                                tidy=args.tidy, audio_quality=args.mp3_quality, video_format=args.video_format,
                                quality=args.video_quality)
        result = logic.download(request, guard, log=lambda line: None,
                                on_update=lambda item: print(f'  {item.status:<28} {item.title}', flush=True)
                                if item.status in ('Done', 'Failed') or item.status.startswith('Skipped') else None)
        for path in result.files:
            print(f'saved: {path}', flush=True)
        for error in result.errors:
            print(f'error: {error}', file=sys.stderr, flush=True)
        return result

    # Several links at once, as in the window (Settings: parallel_downloads).
    outcomes = parallel.run_all(one, args.urls, workers=parallel.download_workers())
    failed = 0
    for url, outcome in zip(args.urls, outcomes):
        if isinstance(outcome, MultitoolError):
            print(f'error: {url}: {outcome}', file=sys.stderr)
        failed += isinstance(outcome, MultitoolError) or bool(outcome.errors)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
