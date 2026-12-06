"""Command line: python -m tools.analyzer FILE_OR_FOLDER... [--range 70-140] [--csv]
Prints one line per file: BPM, key, Camelot code, file name and notes (tab-separated)."""
from __future__ import annotations

import argparse
import sys

from core.errors import MultitoolError
from core.safety import current_guard

from . import logic


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog='python -m tools.analyzer', description='Find the BPM and key of songs.')
    parser.add_argument('files', nargs='+')
    parser.add_argument('--range', default=logic.AUTOMATIC, dest='bpm_range',
                        help=f'BPM range: {", ".join(r.replace("–", "-") for r in logic.RANGES)}')
    parser.add_argument('--csv', action='store_true', help='also save the results as a CSV file in Reports')
    args = parser.parse_args(argv)
    bpm_range = args.bpm_range.replace('-', '–')
    if bpm_range not in logic.RANGES:
        parser.error(f'unknown range {args.bpm_range!r}')
    files, skipped = logic.collect(args.files)
    for line in skipped:
        print(f'skipped: {line}', file=sys.stderr)
    try:
        outcomes = logic.analyze_many(files)
    except MultitoolError as error:
        print(f'error: {error}', file=sys.stderr)
        return 1
    results = []
    for path, outcome in zip(files, outcomes):
        if isinstance(outcome, logic.Result):
            outcome = logic.in_range(outcome, bpm_range)
            results.append(outcome)
            print('\t'.join([outcome.bpm_text() or '-', outcome.key or '-', outcome.camelot or '-', path.name,
                             '; '.join(outcome.notes())]))
        else:
            print(f'error: {path.name}: {outcome}', file=sys.stderr)
    if args.csv and results:
        print(f'saved: {logic.save_csv(results, current_guard())}')
    return 0 if len(results) == len(files) and not skipped else 1
