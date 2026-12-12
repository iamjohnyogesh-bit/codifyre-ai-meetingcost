"""Render a calendar load analysis as text, JSON or a single-file HTML dashboard."""

from __future__ import annotations

import datetime as dt
import html
import json
from typing import List, Optional

from . import __version__
from .analyze import Analysis


def _money(value: Optional[float], currency: str = "") -> str:
    if value is None:
        return "not set"
    text = f"{value:,.0f}"
    return f"{currency}{text}".strip()


def _hours(value: float) -> str:
    total_minutes = int(round(value * 60))
    hours, minutes = divmod(total_minutes, 60)
    if hours and minutes:
        return f"{hours}h {minutes}m"
    if hours:
        return f"{hours}h"
    return f"{minutes}m"


def _bar(value: float, maximum: float, width: int = 28) -> str:
    if maximum <= 0:
        return ""
    filled = int(round(width * min(1.0, value / maximum)))
    return "#" * filled + "." * (width - filled)


def render_text(analysis: Analysis, currency: str = "") -> str:
    """Terminal report."""
    lines: List[str] = []
    lines.append(f"Codifyre AI meetingcost {__version__}")
    lines.append(
        f"Window: {analysis.window_start:%a %d %b %Y} to {analysis.window_end:%a %d %b %Y} "
        f"({analysis.working_days} working days, {analysis.work_start:g}:00-{analysis.work_end:g}:00)"
    )
    lines.append(
        f"Meetings: {analysis.meeting_count}   Time in meetings: {_hours(analysis.total_hours)}   "
        f"Load: {analysis.load_ratio * 100:.0f}% of working hours"
    )
    lines.append(
        f"Focus time left: {_hours(analysis.focus_hours)} of {_hours(analysis.available_hours)}   "
        f"Average per working day: {_hours(analysis.average_per_working_day)}"
    )
    if analysis.cost is not None:
        lines.append(f"Cost of meeting time: {_money(analysis.cost, currency)} at {_money(analysis.hourly_rate, currency)}/hour")
    lines.append("")

    maximum = max((day.in_hours for day in analysis.days), default=0.0)
    lines.append("Day by day")
    for day in analysis.days:
        marker = " " if day.working_day else "x"
        lines.append(
            f"  {marker} {day.label}  {_bar(day.in_hours, maximum)}  "
            f"{_hours(day.in_hours):>6}  {day.meetings} meeting{'s' if day.meetings != 1 else ''}"
        )
    lines.append("  (x = weekend, bars are meeting time inside working hours)")

    if analysis.meetings:
        lines.append("")
        lines.append("Where the time went")
        for meeting in analysis.meetings[:8]:
            lines.append(f"  {_hours(meeting.hours):>6}  {meeting.count:>2}x  {meeting.label}")

    notes: List[str] = []
    busiest = analysis.busiest_day
    if busiest and busiest.in_hours:
        notes.append(f"Busiest day: {busiest.label} with {_hours(busiest.in_hours)}.")
    if analysis.longest_block >= 2:
        notes.append(f"Longest unbroken meeting block: {_hours(analysis.longest_block)}.")
    if analysis.outside_hours_count:
        word = "meeting touches" if analysis.outside_hours_count == 1 else "meetings touch"
        notes.append(f"{analysis.outside_hours_count} {word} time outside working hours.")
    if analysis.load_ratio >= 0.5:
        notes.append("More than half of the working week is booked; there is little room for focused work.")
    if notes:
        lines.append("")
        lines.append("Notes")
        for note in notes:
            lines.append(f"  - {note}")
    return "\n".join(lines)


def render_json(analysis: Analysis) -> str:
    return json.dumps(analysis.to_dict(), indent=2, ensure_ascii=False)


_CSS = """
:root {
  --bg:#0d1117; --panel:#161b22; --panel2:#1c2129; --border:#30363d;
  --text:#e6edf3; --muted:#8b949e; --accent:#2f81f7; --accent-soft:rgba(47,129,247,0.14);
  --good:#3fb950; --warn:#d29922; --bad:#f85149; --shadow:0 1px 0 rgba(255,255,255,0.03);
}
body.light {
  --bg:#f6f8fa; --panel:#ffffff; --panel2:#f0f3f6; --border:#d0d7de;
  --text:#1f2328; --muted:#59636e; --accent:#0969da; --accent-soft:rgba(9,105,218,0.10);
  --good:#1a7f37; --warn:#9a6700; --bad:#cf222e; --shadow:0 1px 3px rgba(31,35,40,0.06);
}
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--text);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  font-size:15px; line-height:1.5; transition:background 120ms ease,color 120ms ease; }
.wrap { max-width:1080px; margin:0 auto; padding:0 20px 56px; }
.topbar { display:flex; align-items:center; gap:14px; padding:18px 0 16px;
  border-bottom:1px solid var(--border); margin-bottom:26px; }
.brand { display:flex; align-items:center; gap:10px; }
.logo { width:32px; height:32px; border-radius:8px; background:linear-gradient(135deg,#2f81f7,#8250df);
  color:#fff; font-weight:700; display:flex; align-items:center; justify-content:center; }
.brand-name { font-weight:650; }
.brand-sub { color:var(--muted); font-size:13px; }
.spacer { flex:1; }
.toggle { border:1px solid var(--border); background:var(--panel); color:var(--text);
  border-radius:8px; padding:7px 12px; font-size:13px; cursor:pointer; font-family:inherit; }
.toggle:hover { border-color:var(--accent); color:var(--accent); }
h1 { font-size:22px; margin:0 0 4px; font-weight:650; }
.sub { color:var(--muted); font-size:13px; margin:0 0 22px; }
.grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin-bottom:26px; }
.card { background:var(--panel); border:1px solid var(--border); border-radius:10px; padding:14px 16px; box-shadow:var(--shadow); }
.card .k { color:var(--muted); font-size:12px; text-transform:uppercase; letter-spacing:0.06em; }
.card .v { font-size:23px; font-weight:650; margin-top:4px; }
.card .n { color:var(--muted); font-size:12px; }
section { margin-bottom:28px; }
section > h2 { font-size:16px; margin:0 0 12px; font-weight:650; }
.panel { background:var(--panel); border:1px solid var(--border); border-radius:10px; overflow:hidden; box-shadow:var(--shadow); }
table { width:100%; border-collapse:collapse; font-size:13.5px; }
th,td { text-align:left; padding:9px 12px; border-bottom:1px solid var(--border); }
th { background:var(--panel2); font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:0.05em; }
tbody tr:last-child td { border-bottom:none; }
td.num { text-align:right; font-variant-numeric:tabular-nums; }
.track { background:var(--panel2); border-radius:4px; height:8px; overflow:hidden; min-width:80px; }
.track > i { display:block; height:100%; }
.weekend { color:var(--muted); }
footer { color:var(--muted); font-size:12.5px; border-top:1px solid var(--border); padding-top:16px; }
"""

_JS = """
(function () {
  var KEY = 'codifyre-meetingcost-theme';
  var btn = document.getElementById('theme-toggle');
  try { if (window.localStorage.getItem(KEY) === 'light') { document.body.classList.add('light'); } } catch (e) {}
  function label() { btn.textContent = document.body.classList.contains('light') ? 'Dark mode' : 'Light mode'; }
  label();
  btn.addEventListener('click', function () {
    var light = document.body.classList.toggle('light');
    try { window.localStorage.setItem(KEY, light ? 'light' : 'dark'); } catch (e) {}
    label();
  });
})();
"""


def _esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _bar_color(ratio: float) -> str:
    if ratio >= 0.6:
        return "var(--bad)"
    if ratio >= 0.35:
        return "var(--warn)"
    return "var(--good)"


def build_report(analysis: Analysis, currency: str = "", generated_at: Optional[dt.datetime] = None) -> str:
    """Self-contained HTML dashboard, dark by default with a light toggle."""
    stamp = generated_at or dt.datetime.now()
    maximum = max((day.in_hours for day in analysis.days), default=0.0)
    ratio = analysis.load_ratio

    cards = [
        ("Meetings", f"{analysis.meeting_count}", f"{len(analysis.meetings)} distinct titles"),
        ("Time in meetings", _hours(analysis.total_hours), f"{_hours(analysis.in_hours)} inside working hours"),
        ("Load", f"{ratio * 100:.0f}%", f"of {_hours(analysis.available_hours)} available"),
        ("Focus time", _hours(analysis.focus_hours), "left after meetings"),
        ("Longest block", _hours(analysis.longest_block), "unbroken meeting run"),
    ]
    if analysis.cost is not None:
        cards.append(("Cost", _money(analysis.cost, currency), f"at {_money(analysis.hourly_rate, currency)}/hour"))

    card_html = "".join(
        f'<div class="card"><div class="k">{_esc(k)}</div><div class="v">{_esc(v)}</div><div class="n">{_esc(n)}</div></div>'
        for k, v, n in cards
    )

    rows = []
    for day in analysis.days:
        width = (day.in_hours / maximum * 100) if maximum else 0
        color = _bar_color(day.in_hours / analysis.workday_hours) if analysis.workday_hours else "var(--good)"
        rows.append(
            "<tr>"
            f'<td class="{"weekend" if not day.working_day else ""}">{_esc(day.label)}</td>'
            f'<td><div class="track"><i style="width:{width:.0f}%;background:{color}"></i></div></td>'
            f'<td class="num">{_hours(day.in_hours)}</td>'
            f'<td class="num">{day.meetings}</td>'
            f'<td class="num">{_hours(day.longest_block) if day.longest_block else "-"}</td>'
            "</tr>"
        )
    day_table = (
        '<div class="panel"><table><thead><tr><th>Day</th><th>Meeting time</th><th>Inside hours</th>'
        "<th>Meetings</th><th>Longest block</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )

    if analysis.meetings:
        meeting_rows = "".join(
            "<tr>"
            f"<td>{_esc(m.title)}</td>"
            f'<td class="num">{m.count}</td>'
            f'<td class="num">{_hours(m.hours)}</td>'
            f'<td>{"recurring" if m.recurring else "one-off"}</td>'
            "</tr>"
            for m in analysis.meetings[:12]
        )
        meeting_table = (
            '<div class="panel"><table><thead><tr><th>Meeting</th><th>Times</th><th>Hours</th>'
            f"<th>Kind</th></tr></thead><tbody>{meeting_rows}</tbody></table></div>"
        )
    else:
        meeting_table = '<div class="panel"><div style="padding:18px;color:var(--muted)">No meetings in this window.</div></div>'

    notes: List[str] = []
    busiest = analysis.busiest_day
    if busiest and busiest.in_hours:
        notes.append(f"Busiest day is {busiest.label} with {_hours(busiest.in_hours)} of meetings.")
    if analysis.outside_hours_count:
        notes.append(f"{analysis.outside_hours_count} meeting(s) touch time outside the working day.")
    if ratio >= 0.5:
        notes.append("Over half the working week is booked. Deep work has to be defended, not scheduled.")
    elif ratio and ratio <= 0.15:
        notes.append("A light week: most of the calendar is free for focused work.")
    note_html = (
        '<section><h2>Notes</h2><div class="panel"><div style="padding:14px 16px">'
        + "".join(f'<div style="margin:4px 0">- {_esc(note)}</div>' for note in notes)
        + "</div></div></section>"
        if notes
        else ""
    )

    head = (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>meetingcost - calendar load</title>\n<style>" + _CSS + "</style>\n</head>\n<body>\n"
    )
    body = (
        '<div class="wrap">'
        '<div class="topbar"><div class="brand"><div class="logo">C</div>'
        '<div><div class="brand-name">Codifyre AI</div>'
        f'<div class="brand-sub">meetingcost {_esc(__version__)}</div></div></div>'
        '<div class="spacer"></div>'
        '<button class="toggle" id="theme-toggle" type="button">Light mode</button></div>'
        f"<h1>Calendar load</h1>"
        f'<p class="sub">{analysis.window_start:%a %d %b %Y} to {analysis.window_end:%a %d %b %Y} '
        f"&middot; {analysis.working_days} working days &middot; {analysis.work_start:g}:00-{analysis.work_end:g}:00 "
        f"&middot; generated {_esc(stamp.strftime('%Y-%m-%d %H:%M'))}</p>"
        f'<div class="grid">{card_html}</div>'
        f'<section><h2>Day by day</h2>{day_table}</section>'
        f'<section><h2>Where the time went</h2>{meeting_table}</section>'
        f"{note_html}"
        "<footer>Built by Codifyre AI &middot; meetingcost "
        + _esc(__version__)
        + " &middot; MIT licensed &middot; self-contained report, safe to email or archive.</footer>"
        "</div>"
    )
    return head + body + "\n<script>" + _JS + "</script>\n</body>\n</html>\n"
