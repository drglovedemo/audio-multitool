"""Command line: python -m tools.converter FILE... [--preset MP3] [--bitrate 192 | --quality 2] [--rate 48000]
[--channels 2] [--bits 24] [--keep-folders] [--encoder E --muxer M --extension X]   (results go to the Converted folder)"""
from __future__ import annotations

import argparse
import sys

from core.errors import MultitoolError
from core.safety import current_guard

from . import logic


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog='python -m tools.converter', description='Convert audio files.')
    parser.add_argument('files', nargs='+')
    parser.add_argument('--preset', default='FLAC', help=f'one of: {", ".join([logic.CAR, *logic.PRESETS])} (or use --encoder)')
    parser.add_argument('--encoder', help='any FFmpeg audio encoder (with --muxer and --extension)')
    parser.add_argument('--muxer')
    parser.add_argument('--extension')
    parser.add_argument('--rate', default='Preserve')
    parser.add_argument('--channels', default='Preserve')
    parser.add_argument('--bits', default=logic.PRESERVE, choices=logic.BITS,
                        help='bit depth for WAV / AIFF presets (default: the source\'s own)')
    parser.add_argument('--keep-folders', action='store_true', help='a folder per added folder inside Converted')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--bitrate', help='kbps')
    group.add_argument('--quality')
    args = parser.parse_args(argv)
    encoder = args.encoder or (logic.PRESETS[args.preset][0] if args.preset in logic.PRESETS else '')
    mode, amount = logic.rate_for({}, args.preset, encoder)         # --preset MP3 alone: 320 kbps, as on the page
    choice = logic.Choice(preset=logic.ADVANCED if args.encoder else args.preset, encoder=args.encoder or '',
                          muxer=args.muxer or '', extension=args.extension or args.muxer or '', rate=args.rate,
                          channels=args.channels, bits=args.bits,
                          mode=logic.BITRATE_MODE if args.bitrate else logic.QUALITY_MODE if args.quality else mode,
                          amount=args.bitrate or args.quality or amount)
    try:
        settings = logic.build_settings(choice)
        folder_of = {}
        files, skipped = logic.collect(args.files, folder_of=folder_of)
        for line in skipped:
            print(f'skipped: {line}', file=sys.stderr)
        items, unreadable = logic.inspect_many(files)
        for line in unreadable:
            print(f'skipped: {line}', file=sys.stderr)
        for item in items:
            item.folder = folder_of.get(item.path)
        statuses = {}
        outputs = logic.convert_many(items, settings, current_guard(), keep_folders=args.keep_folders,
                                     on_status=lambda i, text: statuses.__setitem__(i, text))
    except MultitoolError as error:
        print(f'error: {error}', file=sys.stderr)
        return 1
    for index, (item, output) in enumerate(zip(items, outputs)):
        print(f'saved: {output}' if output else f'error: {item.path.name}: {statuses.get(index, "")}')
    return 0 if all(outputs) and not skipped else 1
