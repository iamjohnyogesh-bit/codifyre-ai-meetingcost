"""Turn calendar occurrences into the numbers people actually ask about."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from .ics import Event, Occurrence, expand

BACK_TO_BACK_GAP = dt.timedelta(minutes=15)


@dataclass
class DayLoad:
    """One day's meeting load."""

    date: dt.date
    working_day: bool
    hours: float = 0.0
    in_hours: float = 0.0
    meetings: int = 0
    longest_block: float = 0.0
    first_start: Optional[dt.time] = None
    last_end: Optional[dt.time] = None

    @property
    def label(self) -> str:
        return f"{self.date:%a %d %b}"


@dataclass
class MeetingSummary:
    """Totals for one recurring meeting title."""

    title: str
    hours: float
    count: int
    recurring: bool

    @property
    def label(self) -> str:
        suffix = " (recurring)" if self.recurring else ""
        return f"{self.title}{suffix}"


@dataclass
class Analysis:
    """Everything a report needs about one calendar window."""

    window_start: dt.date
    window_end: dt.date
    work_start: float
    work_end: float
    hourly_rate: Optional[float]
    occurrences: List[Occurrence]
    days: List[DayLoad]
    meetings: List[MeetingSummary]
    outside_hours: List[Occurrence] = field(default_factory=list)

    @property
    def workday_hours(self) -> float:
        return max(0.0, self.work_end - self.work_start)

    @property
    def working_days(self) -> int:
        return sum(1 for day in self.days if day.working_day)

    @property
    def available_hours(self) -> float:
        return self.working_days * self.workday_hours

    @property
    def total_hours(self) -> float:
        return sum(occurrence.hours for occurrence in self.occurrences)

    @property
    def in_hours(self) -> float:
        return sum(day.in_hours for day in self.days)

    @property
    def meeting_count(self) -> int:
        return len(self.occurrences)

    @property
    def focus_hours(self) -> float:
        return max(0.0, self.available_hours - self.in_hours)

    @property
    def load_ratio(self) -> float:
        return self.in_hours / self.available_hours if self.available_hours else 0.0

    @property
    def busiest_day(self) -> Optional[DayLoad]:
        working = [day for day in self.days if day.working_day and day.in_hours > 0]
        if not working:
            return None
        return max(working, key=lambda day: day.in_hours)

    @property
    def average_per_working_day(self) -> float:
        return self.in_hours / self.working_days if self.working_days else 0.0

    @property
    def longest_block(self) -> float:
        return max((day.longest_block for day in self.days), default=0.0)

    @property
    def cost(self) -> Optional[float]:
        if self.hourly_rate is None:
            return None
        return self.total_hours * self.hourly_rate

    @property
    def outside_hours_count(self) -> int:
        return len(self.outside_hours)

    def to_dict(self) -> dict:
        return {
            "window": {
                "start": self.window_start.isoformat(),
                "end": self.window_end.isoformat(),
                "working_days": self.working_days,
                "work_hours": [self.work_start, self.work_end],
            },
            "meetings": self.meeting_count,
            "meeting_hours": round(self.total_hours, 2),
            "in_hours_hours": round(self.in_hours, 2),
            "available_hours": round(self.available_hours, 2),
            "focus_hours": round(self.focus_hours, 2),
            "load_ratio": round(self.load_ratio, 4),
            "average_per_working_day": round(self.average_per_working_day, 2),
            "longest_block_hours": round(self.longest_block, 2),
            "outside_hours_meetings": self.outside_hours_count,
            "cost": None if self.cost is None else round(self.cost, 2),
            "days": [
                {
                    "date": day.date.isoformat(),
                    "working_day": day.working_day,
                    "meetings": day.meetings,
                    "hours": round(day.hours, 2),
                    "in_hours": round(day.in_hours, 2),
                    "longest_block": round(day.longest_block, 2),
                }
                for day in self.days
            ],
            "top_meetings": [
                {
                    "title": meeting.title,
                    "count": meeting.count,
                    "hours": round(meeting.hours, 2),
                    "recurring": meeting.recurring,
                }
                for meeting in self.meetings
            ],
        }


def _clip(occurrence: Occurrence, start: dt.datetime, end: dt.datetime) -> float:
    """Hours of an occurrence that fall inside [start, end)."""
    latest_start = max(occurrence.start, start)
    earliest_end = min(occurrence.end, end)
    seconds = (earliest_end - latest_start).total_seconds()
    return max(0.0, seconds / 3600.0)


def _day_bounds(day: dt.date, work_start: float, work_end: float) -> Tuple[dt.datetime, dt.datetime]:
    start = dt.datetime.combine(day, dt.time()) + dt.timedelta(hours=work_start)
    end = dt.datetime.combine(day, dt.time()) + dt.timedelta(hours=work_end)
    return start, end


def _longest_block(intervals: Sequence[Tuple[dt.datetime, dt.datetime]]) -> float:
    """Longest run of meetings that touch or nearly touch each other."""
    if not intervals:
        return 0.0
    ordered = sorted(intervals)
    best_start, best_end = ordered[0]
    longest = (best_end - best_start).total_seconds() / 3600.0
    for start, end in ordered[1:]:
        if start - best_end <= BACK_TO_BACK_GAP:
            if end > best_end:
                best_end = end
                longest = max(longest, (best_end - best_start).total_seconds() / 3600.0)
        else:
            best_start, best_end = start, end
            longest = max(longest, (best_end - best_start).total_seconds() / 3600.0)
    return longest


def analyze(
    events: Sequence[Event],
    window_start: dt.date,
    window_end: dt.date,
    work_start: float = 9.0,
    work_end: float = 18.0,
    hourly_rate: Optional[float] = None,
) -> Analysis:
    """Expand recurring events and compute the load for the window."""
    if window_end < window_start:
        raise ValueError("window_end must not be before window_start")
    if work_end <= work_start:
        raise ValueError("work_end must be after work_start")

    start_dt = dt.datetime.combine(window_start, dt.time())
    end_dt = dt.datetime.combine(window_end + dt.timedelta(days=1), dt.time())

    occurrences: List[Occurrence] = []
    for event in events:
        if event.all_day:
            continue
        for occurrence in expand(event, start_dt, end_dt):
            if occurrence.hours > 0:
                occurrences.append(occurrence)
    occurrences.sort(key=lambda item: item.start)

    days: List[DayLoad] = []
    day = window_start
    while day <= window_end:
        days.append(DayLoad(date=day, working_day=day.weekday() < 5))
        day += dt.timedelta(days=1)

    by_date: Dict[dt.date, DayLoad] = {load.date: load for load in days}
    intervals: Dict[dt.date, List[Tuple[dt.datetime, dt.datetime]]] = {}

    outside: List[Occurrence] = []
    for occurrence in occurrences:
        load = by_date.get(occurrence.start.date())
        if load is not None:
            load.hours += occurrence.hours
            load.meetings += 1
            if load.first_start is None or occurrence.start.time() < load.first_start:
                load.first_start = occurrence.start.time()
            if load.last_end is None or occurrence.end.time() > load.last_end:
                load.last_end = occurrence.end.time()

        day_start, day_end = _day_bounds(occurrence.start.date(), work_start, work_end)
        in_hours = _clip(occurrence, day_start, day_end)
        if load is not None:
            load.in_hours += in_hours
        if in_hours < occurrence.hours - 1e-9:
            outside.append(occurrence)

        if in_hours > 0:
            clipped_start = max(occurrence.start, day_start)
            clipped_end = min(occurrence.end, day_end)
            intervals.setdefault(occurrence.start.date(), []).append((clipped_start, clipped_end))

    for date, spans in intervals.items():
        if date in by_date:
            by_date[date].longest_block = _longest_block(spans)

    grouped: Dict[str, List[Occurrence]] = {}
    for occurrence in occurrences:
        grouped.setdefault(occurrence.summary, []).append(occurrence)
    meetings = [
        MeetingSummary(
            title=title,
            hours=sum(item.hours for item in items),
            count=len(items),
            recurring=any(item.recurring for item in items),
        )
        for title, items in grouped.items()
    ]
    meetings.sort(key=lambda item: (-item.hours, item.title.lower()))

    return Analysis(
        window_start=window_start,
        window_end=window_end,
        work_start=work_start,
        work_end=work_end,
        hourly_rate=hourly_rate,
        occurrences=occurrences,
        days=days,
        meetings=meetings,
        outside_hours=outside,
    )
