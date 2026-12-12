"""Tests for the iCalendar reader and recurrence expansion."""

import datetime as dt
import os
import unittest

from meetingcost.ics import (
    Event,
    IcsError,
    expand,
    parse_datetime,
    parse_duration,
    parse_events,
    parse_property,
    parse_rrule,
    read_calendar,
    unescape,
    unfold,
)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(HERE, "examples", "week.ics")


def event(summary="Sync", start="20261207T100000", end="20261207T110000", rrule=""):
    start_dt, _ = parse_datetime(start, {})
    end_dt, _ = parse_datetime(end, {})
    return Event(
        uid="x",
        summary=summary,
        start=start_dt,
        end=end_dt,
        rrule=parse_rrule(rrule) if rrule else {},
    )


class LineTests(unittest.TestCase):
    def test_unfold_joins_continuation(self):
        text = "SUMMARY:Quarterly planning workshop with the platform and\n  data teams\nDTSTART:20261207T090000"
        lines = unfold(text)
        self.assertEqual(
            lines[0], "SUMMARY:Quarterly planning workshop with the platform and data teams"
        )
        self.assertEqual(len(lines), 2)

    def test_unescape(self):
        self.assertEqual(unescape("a\\, b\\; c\\nd"), "a, b; c\nd")

    def test_parse_property_with_params(self):
        name, params, value = parse_property("DTSTART;TZID=Asia/Kolkata:20261207T091500")
        self.assertEqual(name, "DTSTART")
        self.assertEqual(params["TZID"], "Asia/Kolkata")
        self.assertEqual(value, "20261207T091500")

    def test_parse_property_without_params(self):
        name, params, value = parse_property("SUMMARY:Team standup")
        self.assertEqual((name, params, value), ("SUMMARY", {}, "Team standup"))

    def test_parse_property_rejects_junk(self):
        self.assertIsNone(parse_property("not a property line"))

    def test_parse_duration(self):
        self.assertEqual(parse_duration("PT45M"), dt.timedelta(minutes=45))
        self.assertEqual(parse_duration("PT1H30M"), dt.timedelta(hours=1, minutes=30))
        self.assertEqual(parse_duration("P1D"), dt.timedelta(days=1))
        self.assertEqual(parse_duration("P2W"), dt.timedelta(weeks=2))
        self.assertIsNone(parse_duration("soon"))


class DateTests(unittest.TestCase):
    def test_floating_datetime(self):
        moment, all_day = parse_datetime("20261207T091500", {})
        self.assertEqual(moment, dt.datetime(2026, 12, 7, 9, 15))
        self.assertFalse(all_day)

    def test_utc_datetime(self):
        moment, _ = parse_datetime("20261207T091500Z", {})
        self.assertEqual(moment, dt.datetime(2026, 12, 7, 9, 15))

    def test_date_only(self):
        moment, all_day = parse_datetime("20261207", {})
        self.assertTrue(all_day)
        self.assertEqual(moment.date(), dt.date(2026, 12, 7))

    def test_value_date_param(self):
        _, all_day = parse_datetime("20261207", {"VALUE": "DATE"})
        self.assertTrue(all_day)

    def test_invalid(self):
        self.assertEqual(parse_datetime("tomorrow", {}), (None, False))


class EventParsingTests(unittest.TestCase):
    def setUp(self):
        self.events = read_calendar(EXAMPLE)

    def test_event_count(self):
        self.assertEqual(len(self.events), 11)

    def test_titles_unescaped_and_unfolded(self):
        workshop = [item for item in self.events if item.summary.startswith("Quarterly")][0]
        self.assertEqual(
            workshop.summary,
            "Quarterly planning workshop with the platform and data teams to agree on the roadmap",
        )

    def test_duration_used_when_no_dtend(self):
        critique = [item for item in self.events if item.summary == "Design critique"][0]
        self.assertAlmostEqual(critique.hours, 0.75)

    def test_all_day_detected(self):
        holiday = [item for item in self.events if item.summary == "Public holiday"][0]
        self.assertTrue(holiday.all_day)

    def test_rrule_parsed(self):
        standup = [item for item in self.events if item.summary == "Team standup"][0]
        self.assertEqual(standup.rrule["FREQ"], "WEEKLY")
        self.assertEqual(standup.rrule["BYDAY"], "MO,TU,WE,TH,FR")
        self.assertEqual(standup.rrule["COUNT"], "20")

    def test_missing_file(self):
        with self.assertRaises(IcsError):
            read_calendar("/tmp/definitely-not-a-calendar.ics")

    def test_not_a_calendar(self):
        path = "/tmp/meetingcost-not-calendar.txt"
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("hello")
        self.addCleanup(os.unlink, path)
        with self.assertRaises(IcsError):
            read_calendar(path)


class ExpansionTests(unittest.TestCase):
    window_start = dt.datetime(2026, 12, 7)
    window_end = dt.datetime(2026, 12, 14)

    def expand(self, item):
        return list(expand(item, self.window_start, self.window_end))

    def test_single_event_inside_window(self):
        occurrences = self.expand(event())
        self.assertEqual(len(occurrences), 1)
        self.assertFalse(occurrences[0].recurring)

    def test_single_event_outside_window(self):
        self.assertEqual(self.expand(event(start="20261101T100000", end="20261101T110000")), [])

    def test_weekly_byday_count(self):
        occurrences = self.expand(
            event(start="20261207T091500", end="20261207T093000",
                  rrule="FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;COUNT=20")
        )
        self.assertEqual(len(occurrences), 5)  # Mon to Fri of this week
        self.assertTrue(all(item.start.time() == dt.time(9, 15) for item in occurrences))

    def test_weekly_interval(self):
        occurrences = self.expand(
            event(start="20261210T160000", end="20261210T170000",
                  rrule="FREQ=WEEKLY;INTERVAL=2;BYDAY=TH;COUNT=6")
        )
        self.assertEqual(len(occurrences), 1)
        self.assertEqual(occurrences[0].start.date(), dt.date(2026, 12, 10))

    def test_weekly_until(self):
        occurrences = self.expand(
            event(start="20261209T150000", end="20261209T153000",
                  rrule="FREQ=WEEKLY;BYDAY=WE;UNTIL=20261231T000000Z")
        )
        self.assertEqual(len(occurrences), 1)

    def test_daily(self):
        occurrences = self.expand(
            event(start="20261207T080000", end="20261207T081500", rrule="FREQ=DAILY;COUNT=3")
        )
        self.assertEqual(len(occurrences), 3)

    def test_monthly(self):
        occurrences = self.expand(
            event(start="20261211T170000", end="20261211T180000",
                  rrule="FREQ=MONTHLY;BYMONTHDAY=11;COUNT=3")
        )
        self.assertEqual(len(occurrences), 1)

    def test_count_stops_series(self):
        occurrences = self.expand(
            event(start="20261207T091500", end="20261207T093000",
                  rrule="FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;COUNT=2")
        )
        self.assertEqual(len(occurrences), 2)


if __name__ == "__main__":
    unittest.main()
