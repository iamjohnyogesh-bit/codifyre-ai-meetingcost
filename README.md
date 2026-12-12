# Codifyre AI meetingcost

**Find out what your calendar is actually costing you.**

`meetingcost` reads an `.ics` calendar export and answers the questions a full
calendar raises: how many hours went to meetings, how much of the working week
that is, which day was swallowed, how long the longest unbroken meeting block
was, and what that time cost at your hourly rate.

It handles the parts of real calendars that break naive tools: recurring
meetings (`RRULE` with `BYDAY`, `INTERVAL`, `COUNT` and `UNTIL`), all-day events,
`DURATION` instead of an end time, folded lines and escaped text.

No dependencies. Python 3.9+ and the standard library.

---

## Why this exists

Everyone says the week was full of meetings. Almost nobody knows the number.
Calendar exports carry exact start and end times, so the number is right there:
you just need to expand the recurring series and add up the hours inside the
working day. That is what this does, in one command, and it puts a price on the
total if you tell it an hourly rate.

## Quickstart

```bash
git clone https://github.com/iamjohnyogesh-bit/codifyre-ai-meetingcost.git
cd codifyre-ai-meetingcost

# this week's load, priced at an hourly rate, with an HTML dashboard
python3 -m meetingcost examples/week.ics \
  --from 2026-12-07 --to 2026-12-13 \
  --rate 2500 --currency "INR " \
  --out report.html
```

Export your own calendar as `.ics` from Google Calendar, Outlook or Apple
Calendar and pass that file instead. Nothing to install; `pip install -e .` gives
you a `meetingcost` console script if you prefer.

## What the output looks like

Real output for `examples/week.ics`, a week with five daily standups, a leadership
sync, a 1:1, a biweekly sprint review, a monthly all-hands, three one-off
meetings, a three-hour workshop and one evening call:

```text
Codifyre AI meetingcost 1.0.0
Window: Mon 07 Dec 2026 to Sun 13 Dec 2026 (5 working days, 9:00-18:00)
Meetings: 14   Time in meetings: 11h 30m   Load: 23% of working hours
Focus time left: 34h 30m of 45h   Average per working day: 2h 6m
Cost of meeting time: INR 28,750 at INR 2,500/hour

Day by day
    Mon 07 Dec  ########....................  1h 15m  2 meetings
    Tue 08 Dec  ########....................  1h 15m  2 meetings
    Wed 09 Dec  ################............  2h 30m  4 meetings
    Thu 10 Dec  ############################  4h 15m  3 meetings
    Fri 11 Dec  ########....................  1h 15m  3 meetings
  x Sat 12 Dec  ............................      0m  0 meetings
  x Sun 13 Dec  ............................      0m  0 meetings
  (x = weekend, bars are meeting time inside working hours)

Where the time went
      3h   1x  Quarterly planning workshop with the platform and data teams to agree on the roadmap
  1h 15m   5x  Team standup (recurring)
      1h   1x  Company all-hands (recurring)
      1h   1x  Customer escalation call
      1h   1x  Interview: backend engineer
      1h   1x  Leadership sync (recurring)
      1h   1x  Sprint review (recurring)
      1h   1x  Vendor call (US timezone)

Notes
  - Busiest day: Thu 10 Dec with 4h 15m.
  - Longest unbroken meeting block: 3h.
  - 1 meeting touches time outside working hours.
```

## The HTML dashboard

`--out report.html` writes one self-contained file: summary cards (meetings, time
in meetings, load, focus time left, longest block, cost), a day-by-day table with
bars coloured by how full the day is, a "where the time went" table, and notes for
the week. Dark by default, with a light toggle remembered in `localStorage`
inside a `try/catch`. No CDN, no fonts, no build step, so it opens offline and
survives being emailed.

## Options

| flag | meaning |
| --- | --- |
| `--from YYYY-MM-DD` | window start (default: the Monday of the week of the last event) |
| `--to YYYY-MM-DD` | window end, inclusive (default: the last event's date) |
| `--rate N` | hourly cost, used to price meeting time |
| `--currency SYM` | prefix for money values, e.g. `INR ` or `$` |
| `--work-start H` | working day start hour (default 9) |
| `--work-end H` | working day end hour (default 18) |
| `--out FILE` | write the self-contained HTML dashboard |
| `--json` | print the numbers as JSON |
| `--quiet` | print nothing on success |

Exit codes: `0` the analysis ran, `2` the file could not be read as a calendar or
an argument was invalid.

## What it measures

- **Time in meetings** and **load**: meeting hours inside working hours as a
  percentage of the working hours available in the window.
- **Focus time left**: working hours minus in-hours meeting time.
- **Day by day**: hours, meeting count and longest block for each day, with
  weekends marked.
- **Busiest day** and **average per working day**.
- **Longest unbroken block**: meetings that touch, or come within 15 minutes of
  each other, merged into one run. This is the number that explains why a day
  felt impossible.
- **Where the time went**: hours and occurrences per meeting title, flagged
  recurring or one-off.
- **Outside hours**: meetings that touch time before or after the working day.
- **Cost**: total meeting hours times your rate.

## How it works

The parser unfolds RFC 5545 continuation lines, then walks `VEVENT` blocks,
pulling `DTSTART`, `DTEND`, `DURATION`, `SUMMARY`, `UID`, `ATTENDEE` and `RRULE`.
Timed values keep the wall-clock time written in the file, which is what the
calendar showed you. All-day events are recognised but excluded from meeting
hours, because a holiday is not a meeting.

Recurrence is expanded inside the window only: weekly rules with `BYDAY` walk the
days of the window and keep the matching weekdays, daily and monthly rules step
forward by `INTERVAL`, and `COUNT` and `UNTIL` stop the series. Expansion is
bounded so a broken rule cannot spin forever.

## Project layout

```text
meetingcost/
  __init__.py     version
  __main__.py     python -m meetingcost
  cli.py          arguments, defaults, exit codes, file output
  ics.py          the iCalendar reader and recurrence expansion
  analyze.py      day loads, blocks, focus time, cost
  report.py       text, JSON and the HTML dashboard
examples/
  week.ics        a realistic week with recurring and one-off meetings
tests/
  test_ics.py      parsing, dates, durations, recurrence
  test_analyze.py  totals, blocks, edges
  test_report.py   text, JSON and HTML output
  test_cli.py      end-to-end CLI behaviour
```

## Tests

71 unit and end-to-end tests on the standard library `unittest`:

```bash
python3 -m unittest discover -s tests -t . -v
```

## License

MIT. Copyright (c) 2026 Yogesh Ramasubbu. See [LICENSE](LICENSE).

---

Built by [Codifyre AI](https://github.com/iamjohnyogesh-bit).
