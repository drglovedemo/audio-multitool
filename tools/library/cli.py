"""Command line for Library & Tags.

  python -m tools.library show FILE...
  python -m tools.library tag FILE... [--set title=X --set artist=Y ...] [--cover IMAGE | --no-cover] [--clear-all]
  python -m tools.library export apple|spotify FILE... [--explicit]

Tagging writes copies into the Tagged folder (files the app made itself are updated in place).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from core.errors import MultitoolError
from core.safety import current_guard
from core.tags import FIELD_KEYS

from . import logic


def _tracks(paths):
    files, skipped, _ = logic.collect(paths)
    for line in skipped:
        print(f'skipped: {line}', file=sys.stderr)
    return [logic.load_track(f) for f in files]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog='python -m tools.library', description='Tags and exports.')
    sub = parser.add_subparsers(dest='command', required=True)
    show = sub.add_parser('show', help='print the tags of files')
    show.add_argument('files', nargs='+')
    tag = sub.add_parser('tag', help='write tags (to copies in the Tagged folder)')
    tag.add_argument('files', nargs='+')
    tag.add_argument('--set', action='append', default=[], metavar='FIELD=VALUE',
                     help=f'fields: {", ".join(FIELD_KEYS)} (empty value removes the tag)')
    tag.add_argument('--cover', type=Path, help='JPEG or PNG to use as the only cover')
    tag.add_argument('--no-cover', action='store_true', help='remove all cover art')
    tag.add_argument('--clear-all', action='store_true', help='remove every tag and picture first')
    export = sub.add_parser('export', help='export for Apple Music or Spotify')
    export.add_argument('target', choices=list(logic.TARGETS))
    export.add_argument('files', nargs='+')
    export.add_argument('--explicit', action='store_true', help='mark every exported file as Explicit')
    args = parser.parse_args(argv)

    try:
        tracks = _tracks(args.files)
        if args.command == 'show':
            for t in tracks:
                print(f'{t.path}  [{t.format}, {logic.cover_label(t) or "no"} cover]')
                for key in FIELD_KEYS:
                    if t.current.get(key):
                        print(f'  {key:<13}{t.current[key]}')
            return 0
        guard = current_guard()
        if args.command == 'tag':
            changes = {}
            for item in args.set:
                key, _, value = item.partition('=')
                if key not in FIELD_KEYS:
                    parser.error(f'unknown field {key!r}')
                changes[key] = value
            cover = args.cover.read_bytes() if args.cover else None
            for t in tracks:
                if args.clear_all:
                    logic.clear_metadata([t])
                t.current.update(changes)
                if cover is not None:
                    logic.set_cover([t], cover)
                elif args.no_cover:
                    logic.remove_cover([t])
            failed = 0
            for t, outcome in zip(tracks, logic.save_many(tracks, guard)):
                if isinstance(outcome, logic.Saved):
                    print(f'saved: {outcome.path}')
                else:
                    failed += 1
                    print(f'error: {t.path.name}: {outcome}', file=sys.stderr)
            return 1 if failed else 0
        results, report = logic.export_many(tracks, logic.TARGETS[args.target], guard, explicit=args.explicit,
                                            log=lambda line: None)
        for r in results:
            print(f'saved: {r.path}' if r.path else f'error: {r.source.name}: {r.error}')
        print(f'report: {report}')
        return 1 if any(r.error for r in results) else 0
    except MultitoolError as error:
        print(f'error: {error}', file=sys.stderr)
        return 1
