"""End-to-end tests for the command line interface."""

import contextlib
import io
import json
import os
import tempfile
import unittest

from meetingcost.cli import main

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(HERE, "examples", "week.ics")


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_text_report(self):
        code, out, err = self.run_cli([EXAMPLE, "--from", "2026-12-07", "--to", "2026-12-13"])
        self.assertEqual(code, 0, err)
        self.assertIn("Codifyre AI meetingcost", out)
        self.assertIn("Meetings: 14", out)

    def test_json_report(self):
        code, out, err = self.run_cli(
            [EXAMPLE, "--from", "2026-12-07", "--to", "2026-12-13", "--json", "--rate", "2500"]
        )
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["meetings"], 14)
        self.assertAlmostEqual(payload["cost"], 28750.0)

    def test_html_written(self):
        target = os.path.join(self.tmp.name, "report.html")
        code, out, err = self.run_cli(
            [EXAMPLE, "--from", "2026-12-07", "--to", "2026-12-13", "--out", target]
        )
        self.assertEqual(code, 0, err)
        self.assertIn("HTML dashboard written", out)
        with open(target, encoding="utf-8") as handle:
            page = handle.read()
        self.assertIn("<!DOCTYPE html>", page)
        self.assertIn("Codifyre AI", page)

    def test_quiet_mode(self):
        code, out, err = self.run_cli(
            [EXAMPLE, "--from", "2026-12-07", "--to", "2026-12-13", "--quiet"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(out, "")

    def test_default_window_is_the_week_of_the_last_event(self):
        code, out, err = self.run_cli([EXAMPLE])
        self.assertEqual(code, 0, err)
        self.assertIn("Mon 07 Dec 2026", out)

    def test_missing_file(self):
        code, out, err = self.run_cli([os.path.join(self.tmp.name, "nope.ics")])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_not_a_calendar(self):
        path = os.path.join(self.tmp.name, "notes.txt")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("just some notes")
        code, out, err = self.run_cli([path])
        self.assertEqual(code, 2)
        self.assertIn("iCalendar", err)

    def test_bad_working_hours(self):
        code, out, err = self.run_cli([EXAMPLE, "--work-start", "18", "--work-end", "9"])
        self.assertEqual(code, 2)
        self.assertIn("--work-end", err)

    def test_negative_rate(self):
        code, out, err = self.run_cli([EXAMPLE, "--rate", "-5"])
        self.assertEqual(code, 2)
        self.assertIn("--rate", err)

    def test_bad_date(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                main([EXAMPLE, "--from", "next monday"])
        self.assertEqual(caught.exception.code, 2)

    def test_version_flag(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            with self.assertRaises(SystemExit) as caught:
                main(["--version"])
        self.assertEqual(caught.exception.code, 0)
        self.assertIn("meetingcost 1.0.0", out.getvalue())


if __name__ == "__main__":
    unittest.main()
