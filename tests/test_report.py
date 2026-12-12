"""Tests for the text, JSON and HTML output."""

import datetime as dt
import json
import os
import unittest

from meetingcost.analyze import analyze
from meetingcost.ics import read_calendar
from meetingcost.report import build_report, render_json, render_text

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(HERE, "examples", "week.ics")
MONDAY = dt.date(2026, 12, 7)
SUNDAY = dt.date(2026, 12, 13)


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.analysis = analyze(read_calendar(EXAMPLE), MONDAY, SUNDAY, hourly_rate=2500.0)

    def test_text_header_and_totals(self):
        text = render_text(self.analysis, currency="INR ")
        self.assertIn("Codifyre AI meetingcost", text)
        self.assertIn("Meetings: 14", text)
        self.assertIn("11h 30m", text)
        self.assertIn("Load: 23%", text)

    def test_text_day_lines(self):
        text = render_text(self.analysis)
        self.assertIn("Mon 07 Dec", text)
        self.assertIn("x Sat 12 Dec", text)

    def test_text_cost_line(self):
        text = render_text(self.analysis, currency="INR ")
        self.assertIn("INR 28,750", text)

    def test_text_notes(self):
        text = render_text(self.analysis)
        self.assertIn("Busiest day: Thu 10 Dec", text)
        self.assertIn("outside working hours", text)

    def test_text_without_rate(self):
        analysis = analyze(read_calendar(EXAMPLE), MONDAY, SUNDAY)
        self.assertNotIn("Cost of meeting time", render_text(analysis))

    def test_json_shape(self):
        payload = json.loads(render_json(self.analysis))
        self.assertEqual(payload["meetings"], 14)
        self.assertAlmostEqual(payload["meeting_hours"], 11.5)
        self.assertEqual(payload["window"]["working_days"], 5)
        self.assertTrue(payload["top_meetings"])

    def test_html_shell_and_branding(self):
        page = build_report(self.analysis, currency="INR ", generated_at=dt.datetime(2026, 12, 12, 9, 30))
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn("Codifyre AI", page)
        self.assertIn("MIT licensed", page)
        self.assertIn("2026-12-12 09:30", page)

    def test_html_theme_toggle(self):
        page = build_report(self.analysis)
        self.assertIn('id="theme-toggle"', page)
        self.assertIn("localStorage", page)
        self.assertIn("try {", page)
        self.assertNotIn('<body class="light"', page)

    def test_html_has_no_external_assets(self):
        page = build_report(self.analysis)
        for marker in ("<link", 'src="http', "@import"):
            self.assertNotIn(marker, page)

    def test_html_escapes_values(self):
        events = read_calendar(EXAMPLE)
        events[0].summary = "<script>alert(1)</script>"
        page = build_report(analyze(events, MONDAY, SUNDAY))
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)

    def test_html_day_rows(self):
        page = build_report(self.analysis)
        self.assertIn("Mon 07 Dec", page)
        self.assertIn("Where the time went", page)

    def test_empty_calendar_report(self):
        analysis = analyze([], MONDAY, SUNDAY)
        self.assertIn("No meetings in this window.", build_report(analysis))
        self.assertIn("Meetings: 0", render_text(analysis))


if __name__ == "__main__":
    unittest.main()
