"""A small, dependency-free iCalendar (.ics) reader.

Covers what calendar exports actually contain: folded lines, escaped text,
timed and all-day events, DURATION instead of DTEND, and the recurring-meeting
patterns people really use (daily, weekly with BYDAY, monthly, COUNT/UNTIL).
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional, Sequence, Tuple

WEEKDAYS = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}

_PROP_RE = re.compile(r"^(?P<name>[A-Za-z0-9-]+)(?P<params>(?:;[^:]*)?):(?P<value>.*)$", re.DOTALL)
_DURATION_RE = re.compile(
    r"^P(?:(?P<weeks>\d+)W)?(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?$"
)


class IcsError(Exception):
    """Raised when a file cannot be read as iCalendar."""


@dataclass
class Event:
    """One VEVENT, before recurrence is expanded."""

    uid: str
    summary: str
    start: dt.datetime
    end: dt.datetime
    all_day: bool = False
    rrule: Dict[str, str] = field(default_factory=dict)
    organizer: str = ""
    attendees: int = 0

    @property
    def duration(self) -> dt.timedelta:
        return self.end - self.start

    @property
    def hours(self) -> float:
        return self.duration.total_seconds() / 3600.0

    @property
    def recurring(self) -> bool:
        return bool(self.rrule)


@dataclass
class Occurrence:
    """One dated instance of an event, after recurrence is expanded."""

    summary: str
    start: dt.datetime
    end: dt.datetime
    recurring: bool = False

    @property
    def hours(self) -> float:
        return (self.end - self.start).total_seconds() / 3600.0


def unfold(text: str) -> List[str]:
    """Join RFC 5545 folded lines (continuations start with a space or tab)."""
    lines: List[str] = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
            continue
        lines.append(raw)
    return lines


def unescape(value: str) -> str:
    return (
        value.replace("\\n", "\n")
        .replace("\\N", "\n")
        .replace("\\,", ",")
        .replace("\\;", ";")
        .replace("\\\\", "\\")
    )


def parse_property(line: str) -> Optional[Tuple[str, Dict[str, str], str]]:
    match = _PROP_RE.match(line)
    if not match:
        return None
    name = match.group("name").upper()
    params: Dict[str, str] = {}
    for chunk in match.group("params").split(";"):
        if "=" in chunk:
            key, _, value = chunk.partition("=")
            params[key.strip().upper()] = value.strip().strip('"')
    return name, params, match.group("value")


def parse_duration(value: str) -> Optional[dt.timedelta]:
    match = _DURATION_RE.match(value.strip().upper())
    if not match:
        return None
    parts = {key: int(number) for key, number in match.groupdict().items() if number}
    return dt.timedelta(
        weeks=parts.get("weeks", 0),
        days=parts.get("days", 0),
        hours=parts.get("hours", 0),
        minutes=parts.get("minutes", 0),
        seconds=parts.get("seconds", 0),
    )


def parse_datetime(value: str, params: Dict[str, str]) -> Tuple[Optional[dt.datetime], bool]:
    """Parse a DTSTART/DTEND value. Returns (datetime, is_all_day).

    UTC values are converted to naive local-clock time only if no timezone is
    given; TZID values are kept as the wall-clock time written in the file,
    which is what the calendar showed the person.
    """
    text = value.strip()
    if not text:
        return None, False
    all_day = params.get("VALUE", "").upper() == "DATE" or (len(text) == 8 and text.isdigit())
    for fmt in ("%Y%m%dT%H%M%SZ", "%Y%m%dT%H%M%S", "%Y%m%dT%H%M", "%Y%m%d"):
        try:
            parsed = dt.datetime.strptime(text, fmt)
        except ValueError:
            continue
        if fmt.endswith("Z"):
            # Keep the UTC instant but drop the tzinfo so comparisons stay simple.
            return parsed.replace(tzinfo=None), all_day
        return parsed, all_day
    return None, all_day


def parse_rrule(value: str) -> Dict[str, str]:
    rule: Dict[str, str] = {}
    for chunk in value.split(";"):
        if "=" in chunk:
            key, _, item = chunk.partition("=")
            rule[key.strip().upper()] = item.strip().upper()
    return rule


def parse_events(text: str) -> List[Event]:
    """Parse every VEVENT in an iCalendar document."""
    events: List[Event] = []
    current: Optional[Dict[str, object]] = None
    in_event = False

    for line in unfold(text):
        stripped = line.strip()
        if stripped.upper() == "BEGIN:VEVENT":
            in_event = True
            current = {"params": {}, "values": {}, "attendees": 0}
            continue
        if stripped.upper() == "END:VEVENT":
            if in_event and current is not None:
                event = _build_event(current)
                if event is not None:
                    events.append(event)
            in_event = False
            current = None
            continue
        if not in_event or current is None:
            continue

        parsed = parse_property(stripped)
        if parsed is None:
            continue
        name, params, value = parsed
        if name == "ATTENDEE":
            current["attendees"] = int(current.get("attendees", 0)) + 1
            continue
        if name in ("DTSTART", "DTEND", "DURATION", "SUMMARY", "UID", "RRULE", "ORGANIZER"):
            values = current["values"]
            params_map = current["params"]
            assert isinstance(values, dict) and isinstance(params_map, dict)
            values[name] = value
            if name in ("DTSTART", "DTEND"):
                params_map[name] = params
    return events


def _build_event(data: Dict[str, object]) -> Optional[Event]:
    values = data.get("values") or {}
    params = data.get("params") or {}
    if not isinstance(values, dict) or not isinstance(params, dict):
        return None

    start_value = values.get("DTSTART")
    if not start_value:
        return None
    start, all_day = parse_datetime(str(start_value), params.get("DTSTART", {}))
    if start is None:
        return None

    end: Optional[dt.datetime] = None
    if values.get("DTEND"):
        end, _ = parse_datetime(str(values["DTEND"]), params.get("DTEND", {}))
    if end is None and values.get("DURATION"):
        delta = parse_duration(str(values["DURATION"]))
        if delta is not None:
            end = start + delta
    if end is None:
        end = start + (dt.timedelta(days=1) if all_day else dt.timedelta(hours=1))
    if end < start:
        end = start

    return Event(
        uid=str(values.get("UID", "")),
        summary=unescape(str(values.get("SUMMARY", ""))).strip() or "(no title)",
        start=start,
        end=end,
        all_day=all_day,
        rrule=parse_rrule(str(values.get("RRULE", ""))) if values.get("RRULE") else {},
        organizer=unescape(str(values.get("ORGANIZER", ""))),
        attendees=int(data.get("attendees", 0) or 0),
    )


def _parse_until(value: str) -> Optional[dt.datetime]:
    moment, _ = parse_datetime(value, {})
    return moment


def expand(
    event: Event,
    window_start: dt.datetime,
    window_end: dt.datetime,
    limit: int = 5000,
) -> Iterator[Occurrence]:
    """Yield the occurrences of an event that overlap the window."""
    duration = event.duration

    def overlaps(start: dt.datetime) -> bool:
        return start + duration > window_start and start < window_end

    if not event.rrule:
        if overlaps(event.start):
            yield Occurrence(event.summary, event.start, event.end, False)
        return

    rule = event.rrule
    freq = rule.get("FREQ", "").upper()
    interval = max(1, int(rule.get("INTERVAL", "1") or 1))
    count = int(rule["COUNT"]) if rule.get("COUNT", "").isdigit() else None
    until = _parse_until(rule["UNTIL"]) if rule.get("UNTIL") else None
    byday = [WEEKDAYS[token[-2:]] for token in rule.get("BYDAY", "").split(",") if token[-2:] in WEEKDAYS]

    emitted = 0
    produced = 0
    start_time = event.start.time()

    if freq == "WEEKLY" and byday:
        day = event.start.date()
        week_index = 0
        week_anchor = day - dt.timedelta(days=day.weekday())
        while day < window_end.date() + dt.timedelta(days=1) and produced < limit:
            current_week = (day - dt.timedelta(days=day.weekday()) - week_anchor).days // 7
            if day.weekday() in byday and current_week % interval == 0 and day >= event.start.date():
                start = dt.datetime.combine(day, start_time)
                if until and start > until:
                    break
                if count is not None and emitted >= count:
                    break
                emitted += 1
                produced += 1
                if overlaps(start):
                    yield Occurrence(event.summary, start, start + duration, True)
            day += dt.timedelta(days=1)
        return

    step_days = 1 if freq == "DAILY" else 7 if freq == "WEEKLY" else 0
    current = event.start
    while current < window_end and produced < limit:
        if until and current > until:
            break
        if count is not None and emitted >= count:
            break
        if overlaps(current):
            yield Occurrence(event.summary, current, current + duration, True)
        emitted += 1
        produced += 1
        if freq == "DAILY":
            current = current + dt.timedelta(days=interval)
        elif freq == "WEEKLY":
            current = current + dt.timedelta(weeks=interval)
        elif freq == "MONTHLY":
            current = _add_months(current, interval)
        elif freq == "YEARLY":
            current = _add_months(current, 12 * interval)
        else:
            break


def _add_months(moment: dt.datetime, months: int) -> dt.datetime:
    month_index = moment.month - 1 + months
    year = moment.year + month_index // 12
    month = month_index % 12 + 1
    day = min(moment.day, [31, 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
                           31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1])
    return moment.replace(year=year, month=month, day=day)


def read_calendar(path: str) -> List[Event]:
    """Read an .ics file from disk."""
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            text = handle.read()
    except OSError as error:
        raise IcsError(f"cannot read {path}: {error}") from error
    if "BEGIN:VCALENDAR" not in text.upper() and "BEGIN:VEVENT" not in text.upper():
        raise IcsError(f"{path} does not look like an iCalendar file")
    return parse_events(text)
