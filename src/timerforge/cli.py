'''Command line entry point for timerforge.'''

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .render import render_units, write_units
from .spec import SpecError, load_spec


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='timerforge',
        description='Render a systemd service and timer pair from a job spec.',
    )
    parser.add_argument('spec', type=Path, help='path to the job INI file')
    parser.add_argument(
        '--out',
        type=Path,
        default=Path('units'),
        help='directory for generated units',
    )
    parser.add_argument('--force', action='store_true', help='overwrite existing unit files')
    parser.add_argument(
        '--print',
        dest='print_only',
        action='store_true',
        help='print units to stdout instead of writing them',
    )
    parser.add_argument(
        '--check',
        action='store_true',
        help='validate the spec and print the schedule, writing nothing',
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        spec = load_spec(args.spec)
    except SpecError as exc:
        print(f'timerforge: {exc}', file=sys.stderr)
        return 2

    if args.check:
        print(f'{spec.timer_name}: {spec.on_calendar}')
        return 0

    if args.print_only:
        for name, text in render_units(spec).items():
            print(f'# {name}')
            print(text, end='')
        return 0

    try:
        paths = write_units(spec, args.out, force=args.force)
    except FileExistsError as exc:
        print(f'timerforge: {exc}', file=sys.stderr)
        return 1

    for path in paths:
        print(path)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
