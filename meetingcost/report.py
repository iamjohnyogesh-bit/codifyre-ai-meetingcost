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

/* ---- Codifyre AI · craft pass ---------------------------------------------
   Light-first craft layer. Off-white canvas, flat white surfaces with no
   border and no shadow (separation is the surface step alone), one accent,
   Geist type with tracking that tightens as size grows, a 4/8/16/24/32/48
   spacing rhythm, pill controls, tabular numerals, visible focus.
   Codifyre name, logo and data stay as they are; only the craft changes.
   Appended after each dashboard's own CSS so it wins on equal specificity.
   -------------------------------------------------------------------------- */
:root{
  color-scheme:light;
  --canvas:#f6f6f4; --surface:#ffffff; --fill:#f0f0ee;
  --text:#0e0e0e; --secondary:#6b6b6b; --border:#e4e4e2;
  --accent:#fece00; --accent-ink:#0e0e0e; --accent-soft:rgba(254,206,0,.18);
  --ok:#1a7f37; --warn:#9a6700; --bad:#c02b1d;
  /* aliases: the dashboard CSS and markup already speak these names */
  --bg:var(--canvas); --panel:var(--surface); --panel2:var(--fill); --panel-2:var(--fill);
  --card:var(--surface); --fg:var(--text); --mut:var(--secondary); --bd:var(--border);
  --acc:var(--text); --good:var(--ok); --track:var(--fill);
  --border-subtle:var(--border); --muted:var(--secondary);
  --high:#c02b1d; --medium:#9a6700; --low:#6b6b6b;
  --brand:var(--accent); --brand-2:var(--accent);
  --radius-card:24px; --radius-pill:999px; --radius-sm:12px;
  --space-1:4px; --space-2:8px; --space-3:16px; --space-4:24px; --space-5:32px; --space-6:48px;
  --shadow:none;
  --font-sans:"Geist",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  --font-mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
}
body.dark{
  color-scheme:dark;
  --canvas:#0e0e0e; --surface:#161616; --fill:#1e1e1c;
  --text:#f6f6f4; --secondary:#9b9b96; --border:#2a2a28;
  --accent:#fece00; --accent-ink:#0e0e0e; --accent-soft:rgba(254,206,0,.2);
  --ok:#5fbf7a; --warn:#e0b341; --bad:#f2726a;
  --high:#f2726a; --medium:#e0b341; --low:#9b9b96;
  --shadow:none;
}
html,body{background:var(--canvas);}
body{
  font-family:var(--font-sans); font-size:16px; line-height:24px; letter-spacing:-.16px;
  color:var(--text); -webkit-font-smoothing:antialiased; text-rendering:optimizeLegibility;
  transition:background-color .2s ease,color .2s ease;
}
.wrap{max-width:1200px; margin:0 auto; padding:0 20px 96px;}
/* top bar: one hairline, generous air */
.topbar{display:flex; align-items:center; gap:12px; padding:28px 0 24px; border-bottom:1px solid var(--border); margin-bottom:48px;}
.brand{gap:12px;}
.logo{width:36px; height:36px; border-radius:12px; background:var(--accent); color:var(--accent-ink);
  font-size:16px; font-weight:600; letter-spacing:-.03em; box-shadow:none;}
.brand-name{font-size:16px; line-height:24px; font-weight:500; letter-spacing:-.03em;}
.brand-sub{font-size:13px; line-height:20px; color:var(--secondary); letter-spacing:-.13px;}
/* controls: pill, quiet hover, visible focus */
.toggle,.btn,button.toggle{
  border:1px solid var(--border); background:var(--surface); color:var(--text);
  border-radius:var(--radius-pill); padding:8px 16px; font-size:14px; line-height:20px;
  font-weight:500; letter-spacing:-.14px; font-family:inherit; cursor:pointer;
  transition:background-color .18s ease,border-color .18s ease,color .18s ease;
}
.toggle:hover,.btn:hover{background:var(--fill); border-color:var(--border);}
:focus-visible{outline:2px solid var(--accent); outline-offset:2px; border-radius:12px;}
/* display and section type: weight 500, tracking tightens with size */
h1{font-size:clamp(2rem,4.4vw,3.25rem); line-height:1.05; font-weight:500; letter-spacing:-.04em; margin:0 0 12px;}
.sub{color:var(--secondary); font-size:16px; line-height:24px; letter-spacing:-.16px; margin:0 0 32px; font-variant-numeric:tabular-nums;}
section{margin-bottom:48px;}
section>h2,section h2{font-size:1.5rem; line-height:1.15; font-weight:500; letter-spacing:-.03em;
  text-transform:none; color:var(--text); margin:0 0 20px;}
h3{font-size:17px; line-height:24px; font-weight:500; letter-spacing:-.03em;}
a{color:inherit; text-decoration:underline; text-underline-offset:3px; text-decoration-thickness:1px;
  text-decoration-color:var(--border);}
a:hover{text-decoration-color:var(--text);}
/* stat cards: flat white on off-white, no border, no shadow */
.grid{display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:16px; margin-bottom:48px;}
@media (max-width:900px){.grid{grid-template-columns:repeat(2,minmax(0,1fr));}}
.card,.panel,.group,.issue,.day,.stat{
  background:var(--surface); border:none; border-radius:var(--radius-card); box-shadow:none;
}
.card{padding:24px 24px 22px;}
.card .k{font-size:11px; line-height:16px; font-weight:600; text-transform:uppercase; letter-spacing:.09em; color:var(--secondary);}
.card .v{font-size:2rem; line-height:1.1; font-weight:500; letter-spacing:-.03em; margin:12px 0 4px; font-variant-numeric:tabular-nums;}
.card .n{font-size:13px; line-height:20px; color:var(--secondary); letter-spacing:-.13px; overflow-wrap:anywhere;}
/* panels */
.panel{overflow:hidden; margin-bottom:16px;}
.panel h3{margin:0; padding:20px 24px; background:transparent; border-bottom:1px solid var(--border);
  display:flex; gap:12px; align-items:center; flex-wrap:wrap;}
.panel h3 .muted{color:var(--secondary); font-weight:400; font-size:13px; line-height:20px; letter-spacing:-.13px;}
/* tables: hairline rows, tabular figures, no vertical rules */
table{width:100%; border-collapse:collapse; font-size:14px; line-height:22px;}
th,td{text-align:left; padding:12px 24px; border-bottom:1px solid var(--border); white-space:nowrap;
  font-variant-numeric:tabular-nums;}
th{background:transparent; color:var(--secondary); font-size:11px; line-height:16px; font-weight:600;
  text-transform:uppercase; letter-spacing:.09em; border-bottom:1px solid var(--border);}
tbody tr{transition:background-color .15s ease;}
tbody tr:hover td{background:var(--fill);}
tbody tr:last-child td{border-bottom:none;}
.mono,code,pre{font-family:var(--font-mono);}
td.mono{font-size:13px; letter-spacing:-.1px;}
.note{padding:12px 24px; color:var(--secondary); font-size:13px; line-height:20px; letter-spacing:-.13px;
  border-top:1px solid var(--border);}
.panel>.note:first-child{border-top:none;}
.sample{border-top:1px solid var(--border);}
/* pills */
.tag,.badge,.chip{display:inline-flex; align-items:center; height:22px; padding:0 10px;
  border-radius:var(--radius-pill); border:none; background:var(--fill); color:var(--text);
  font-size:11px; line-height:16px; font-weight:500; letter-spacing:.02em; text-transform:none;}
.tag.pk{background:var(--accent); color:var(--accent-ink); font-weight:600; letter-spacing:.04em;}
.badge.high{background:rgba(192,43,29,.12); color:var(--high);}
.badge.medium{background:rgba(154,103,0,.12); color:var(--medium);}
.badge.low{background:var(--fill); color:var(--secondary);}
.chip{background:var(--fill); color:var(--text);}
.null{color:var(--secondary); font-style:normal;}
.scroll{overflow-x:auto;}
.track,.bar,.meter{border-radius:var(--radius-pill); background:var(--fill); overflow:hidden;}
.track>i,.bar>i,.meter>i{border-radius:var(--radius-pill);}
footer{border-top:1px solid var(--border); color:var(--secondary); font-size:13px; line-height:20px;
  letter-spacing:-.13px; padding-top:24px; margin-top:8px;}
.empty,.empty-state{color:var(--secondary); padding:24px;}
@media (max-width:640px){
  .wrap{padding:0 16px 64px;}
  .topbar{padding:20px 0 16px; margin-bottom:32px;}
  .grid{grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; margin-bottom:32px;}
  .card{padding:20px; border-radius:20px;}
  .card .v{font-size:1.65rem; margin:8px 0 2px;}
  .panel{border-radius:20px;}
  .panel h3{padding:16px;}
  th,td{padding:10px 16px;}
  .note{padding:10px 16px;}
  section{margin-bottom:32px;}
}
@media (prefers-reduced-motion:reduce){*{transition:none !important; animation:none !important;}}

/* ---- craft bridge: this dashboard's own layout, wearing the craft tokens --- */
body{padding:0; background:var(--canvas);}
header{max-width:1200px; margin:0 auto 48px; padding:28px 20px 24px; border-bottom:1px solid var(--border);
  display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap;}
main{max-width:1200px; margin:0 auto; padding:0 20px 96px;}
h1{font-size:clamp(1.75rem,3.6vw,2.5rem); font-weight:500; letter-spacing:-.04em; margin:0;}
h1 span{color:var(--secondary);}
h2{font-size:1.125rem; line-height:1.3; font-weight:500; letter-spacing:-.02em; text-transform:none;
  color:var(--text); margin:0 0 16px;}
section{background:var(--surface); border:none; border-radius:24px; padding:24px; margin-bottom:16px;}
.card{background:var(--surface); border:none; border-radius:24px; padding:24px; box-shadow:none;}
.card .label,.card .k{font-size:11px; line-height:16px; font-weight:600; text-transform:uppercase;
  letter-spacing:.09em; color:var(--secondary);}
.card .value,.kpi b{display:block; font-size:2rem; line-height:1.1; font-weight:500; letter-spacing:-.03em;
  margin-top:12px; font-variant-numeric:tabular-nums;}
.card .sub,.card .n{font-size:13px; line-height:20px; color:var(--secondary); margin-top:4px;}
button,.theme-btn{border:1px solid var(--border); background:var(--surface); color:var(--text);
  border-radius:var(--radius-pill); padding:8px 16px; font-family:var(--font-sans); font-size:14px;
  line-height:20px; font-weight:500; letter-spacing:-.14px; cursor:pointer;}
button:hover,.theme-btn:hover{background:var(--fill); border-color:var(--border); color:var(--text);}
th,td{padding:12px 16px;}
th{font-size:11px; text-transform:uppercase; letter-spacing:.09em; color:var(--secondary); font-weight:600;
  background:transparent; border-bottom:1px solid var(--border);}
td{border-bottom:1px solid var(--border);}
.bar-track,.track{background:var(--fill); border-radius:var(--radius-pill); height:8px; overflow:hidden;}
.bar-fill{background:var(--text); border-radius:var(--radius-pill); height:100%;}
.bar-fill.err{background:var(--bad);}
.bar-row{font-size:13px; letter-spacing:-.13px;}
.col i{background:var(--text); border-radius:6px 6px 0 0;}
.col .o i{background:var(--warn);}
.col .r i{background:var(--bad);}
.col small{color:var(--secondary);}
.tag,.badge{border-radius:var(--radius-pill); padding:2px 10px; font-size:11px; font-weight:500; text-transform:none;}
.muted,.date{color:var(--secondary);}
.expr{background:var(--fill); border-radius:16px;}
footer{max-width:1200px; margin:0 auto; padding:24px 20px 64px; border-top:1px solid var(--border);
  color:var(--secondary); font-size:13px; line-height:20px; text-align:left;}
@media (max-width:640px){
  header{padding:20px 16px 16px; margin-bottom:32px;}
  main{padding:0 16px 64px;}
  section,.card{border-radius:20px; padding:20px;}
  footer{padding:20px 16px 48px;}
}

/* logo chip and grid alignment */
.logo{flex:0 0 auto; display:flex; align-items:center; justify-content:center; width:36px; height:36px;}
main{align-items:start;}
.brand{align-items:center;}

/* top bar, logo chip, grid and bar rows */
.brand{display:flex; align-items:center; gap:12px;}
.logo{display:flex; align-items:center; justify-content:center; flex:0 0 auto; width:36px; height:36px; line-height:1;}
main{align-items:start;}
.bar-row{grid-template-columns:minmax(160px,240px) 1fr 100px;}
.bar-row .name{white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}

/* charts: let the column labels sit above the bars without colliding */
.col{height:auto; min-height:180px; padding-top:8px;}
.col div{height:auto;}
.col small{display:block; font-size:12px; line-height:16px; color:var(--secondary); margin:2px 0;}

/* grid items shrink so wide tables scroll inside their card instead of widening the page */
main>*{min-width:0;}
section{min-width:0;}
.scroll{max-width:100%;}
@media (max-width:640px){
  th,td{white-space:normal; padding:10px 12px;}
  .card,.panel,section{border-radius:18px;}
}
"""

_JS = """
(function(){var KEY='codifyre-meetingcost-theme';var btn=document.getElementById('theme-toggle');
if(!btn)return;
try{if(window.localStorage.getItem(KEY)==='dark'){document.body.classList.add('dark');}}catch(e){}
function label(){btn.textContent=document.body.classList.contains('dark')?'Light mode':'Dark mode';}
label();
btn.addEventListener('click',function(){var dark=document.body.classList.toggle('dark');
try{window.localStorage.setItem(KEY,dark?'dark':'light');}catch(e){}label();});})();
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
