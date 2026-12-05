"""Command line: python -m tools.downloader [--video] [--format original|mp3|m4a_else_mp3] URL..."""
from __future__ import annotations

import argparse
import sys

from core.safety import current_guard

from . import logic


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog='python -m tools.downloader', description='Download audio or video.')
    parser.add_argument('urls', nargs='+')
    parser.add_argument('--video', action='store_true', help='download MP4 video instead of audio')
    parser.add_argument('--format', default=logic.options()['format'], choices=list(logic.AUDIO_RULES))
    parser.add_argument('--playlist', choices=['video', 'playlist'], help='for video links inside a playlist')
    args = parser.parse_args(argv)
    guard = current_guard()
    failed = 0
    for url in args.urls:
        request = logic.Request(url, 'video' if args.video else 'audio', args.format, args.playlist)
        result = logic.download(request, guard, log=lambda line: None,
                                on_update=lambda item: print(f'  {item.status:<28} {item.title}')
                                if item.status in ('Done', 'Failed') or item.status.startswith('Skipped') else None)
        for path in result.files:
            print(f'saved: {path}')
        for error in result.errors:
            print(f'error: {error}', file=sys.stderr)
        failed += bool(result.errors)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
