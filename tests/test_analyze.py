"""Tests for the calendar load numbers."""

import datetime as dt
import os
import unittest

from meetingcost.analyze import analyze
from meetingcost.ics import read_calendar

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(HERE, "examples", "week.ics")

MONDAY = dt.date(2026, 12, 7)
SUNDAY = dt.date(2026, 12, 13)


class WeekAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.events = read_calendar(EXAMPLE)
        self.analysis = analyze(self.events, MONDAY, SUNDAY, hourly_rate=2500.0)

    def test_meeting_count(self):
        self.assertEqual(self.analysis.meeting_count, 14)

    def test_total_hours(self):
        self.assertAlmostEqual(self.analysis.total_hours, 11.5, places=2)

    def test_in_hours_excludes_evening_call(self):
        self.assertAlmostEqual(self.analysis.in_hours, 10.5, places=2)

    def test_available_hours(self):
        self.assertEqual(self.analysis.working_days, 5)
        self.assertAlmostEqual(self.analysis.available_hours, 45.0)

    def test_focus_hours(self):
        self.assertAlmostEqual(self.analysis.focus_hours, 34.5, places=2)

    def test_load_ratio(self):
        self.assertAlmostEqual(self.analysis.load_ratio, 10.5 / 45.0, places=4)

    def test_busiest_day(self):
        busiest = self.analysis.busiest_day
        self.assertEqual(busiest.date, dt.date(2026, 12, 10))
        self.assertAlmostEqual(busiest.in_hours, 4.25, places=2)

    def test_longest_block(self):
        self.assertAlmostEqual(self.analysis.longest_block, 3.0, places=2)

    def test_outside_hours_counted(self):
        self.assertEqual(self.analysis.outside_hours_count, 1)

    def test_cost(self):
        self.assertAlmostEqual(self.analysis.cost, 11.5 * 2500.0, places=2)

    def test_average_per_working_day(self):
        self.assertAlmostEqual(self.analysis.average_per_working_day, 2.1, places=2)

    def test_top_meeting_is_the_workshop(self):
        self.assertTrue(self.analysis.meetings[0].title.startswith("Quarterly planning"))
        self.assertAlmostEqual(self.analysis.meetings[0].hours, 3.0)

    def test_recurring_flag(self):
        standup = [item for item in self.analysis.meetings if item.title == "Team standup"][0]
        self.assertTrue(standup.recurring)
        self.assertEqual(standup.count, 5)

    def test_weekend_days_present(self):
        weekend = [day for day in self.analysis.days if not day.working_day]
        self.assertEqual(len(weekend), 2)

    def test_all_day_events_ignored(self):
        self.assertNotIn("Public holiday", [meeting.title for meeting in self.analysis.meetings])

    def test_to_dict_shape(self):
        payload = self.analysis.to_dict()
        self.assertEqual(payload["meetings"], 14)
        self.assertIn("window", payload)
        self.assertEqual(len(payload["days"]), 7)
        self.assertTrue(payload["top_meetings"])


class EdgeCaseTests(unittest.TestCase):
    def test_no_events(self):
        analysis = analyze([], MONDAY, SUNDAY)
        self.assertEqual(analysis.meeting_count, 0)
        self.assertEqual(analysis.total_hours, 0.0)
        self.assertIsNone(analysis.cost)
        self.assertIsNone(analysis.busiest_day)

    def test_single_day_window(self):
        events = read_calendar(EXAMPLE)
        analysis = analyze(events, MONDAY, MONDAY)
        self.assertEqual(analysis.working_days, 1)
        self.assertEqual(len(analysis.days), 1)

    def test_custom_working_hours(self):
        events = read_calendar(EXAMPLE)
        analysis = analyze(events, MONDAY, SUNDAY, work_start=10.0, work_end=16.0)
        self.assertAlmostEqual(analysis.available_hours, 30.0)
        # the 9:15 standups now fall outside the working window
        self.assertLess(analysis.in_hours, 10.5)

    def test_reversed_window_rejected(self):
        with self.assertRaises(ValueError):
            analyze([], SUNDAY, MONDAY)

    def test_bad_working_hours_rejected(self):
        with self.assertRaises(ValueError):
            analyze([], MONDAY, SUNDAY, work_start=18.0, work_end=9.0)

    def test_overlapping_meetings_merge_into_one_block(self):
        events = read_calendar(EXAMPLE)
        analysis = analyze(events, dt.date(2026, 12, 9), dt.date(2026, 12, 9))
        # 10:00-11:00 interview, 13:30-14:15 critique, 15:00-15:30 1:1
        self.assertAlmostEqual(analysis.days[0].longest_block, 1.0, places=2)


if __name__ == "__main__":
    unittest.main()
