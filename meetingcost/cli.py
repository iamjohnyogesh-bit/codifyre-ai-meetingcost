"""Command line entry point for meetingcost."""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from typing import Optional, Sequence

from . import __version__
from .analyze import analyze
from .ics import IcsError, read_calendar
from .report import build_report, render_json, render_text

PROG = "meetingcost"


def _parse_date(value: str) -> dt.date:
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    raise argparse.ArgumentTypeError(f"not a date: {value!r} (use YYYY-MM-DD)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Measure how much of your week is booked, and what that meeting time costs.",
        epilog="Example: meetingcost week.ics --from 2026-12-07 --to 2026-12-13 --rate 2500 --out report.html",
    )
    parser.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    parser.add_argument("calendar", help="path to an .ics calendar export")
    parser.add_argument("--from", dest="from_date", type=_parse_date, default=None, help="window start (YYYY-MM-DD)")
    parser.add_argument("--to", dest="to_date", type=_parse_date, default=None, help="window end, inclusive (YYYY-MM-DD)")
    parser.add_argument("--rate", type=float, default=None, help="hourly cost used to price meeting time")
    parser.add_argument("--currency", default="", help="symbol or code to prefix money values, e.g. INR or $")
    parser.add_argument("--work-start", type=float, default=9.0, help="working day start hour (default 9)")
    parser.add_argument("--work-end", type=float, default=18.0, help="working day end hour (default 18)")
    parser.add_argument("--out", "-o", default=None, help="write a self-contained HTML dashboard to this path")
    parser.add_argument("--json", action="store_true", help="print the numbers as JSON")
    parser.add_argument("--quiet", action="store_true", help="print nothing on success")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))

    if args.work_end <= args.work_start:
        print("error: --work-end must be after --work-start", file=sys.stderr)
        return 2
    if args.rate is not None and args.rate < 0:
        print("error: --rate cannot be negative", file=sys.stderr)
        return 2

    try:
        events = read_calendar(args.calendar)
    except IcsError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    window_end = args.to_date or _default_end(events)
    window_start = args.from_date or _default_start(window_end)

    try:
        analysis = analyze(
            events,
            window_start=window_start,
            window_end=window_end,
            work_start=args.work_start,
            work_end=args.work_end,
            hourly_rate=args.rate,
        )
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if args.json:
        print(render_json(analysis))
    elif not args.quiet:
        print(render_text(analysis, currency=args.currency))

    if args.out:
        page = build_report(analysis, currency=args.currency)
        try:
            with open(args.out, "w", encoding="utf-8") as handle:
                handle.write(page)
        except OSError as error:
            print(f"error: cannot write report: {error}", file=sys.stderr)
            return 2
        if not args.quiet and not args.json:
            print(f"\nHTML dashboard written to {args.out} ({len(page):,} bytes)")

    return 0


def _default_end(events) -> dt.date:
    if not events:
        return dt.date.today()
    return max(event.start.date() for event in events)


def _default_start(window_end: dt.date) -> dt.date:
    monday = window_end - dt.timedelta(days=window_end.weekday())
    return monday


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
