#!/usr/bin/env python3
"""Generate the activity figure from GitHub's GraphQL API, in both themes.

Panel g is the last 16 weeks of the contribution calendar, with bigger and stronger dots for
busier days. Under it, on the same time axis, a stick spectrum with one line per active day.
GitHub's own calendar sits further down the profile and shows the full year.

Panel h is the year's totals, then commits per repository as bars. On a
narrow screen the README swaps in a portrait version with h under g, so that the text
isn't shrunk to half the size it would be in the wide one.

Panel i is its own figure: one trace per repository, stacked the way a series of diffraction
patterns is, so a new public repository adds a trace by itself. Each day's commits are drawn
as a Gaussian peak, with height going as the square root of the count. It has a portrait
version too, as wide as the portrait g and h, for the same reason.

Every dot and stick is a day's real count. Private repositories are dropped from the
commit list even when the token can see them, and the profile repository is named after
the user and isn't one of the projects.

Usage: GH_TOKEN=... make_signal.py USER OUTPUT_DIR   (standard library only)
"""
import datetime as dt
import json
import math
import os
import sys
import urllib.request
from pathlib import Path

from figstyle import THEMES, document, ramp_color, text

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
      commitContributionsByRepository(maxRepositories: 25) {
        repository { name isPrivate }
        contributions(first: 100) { totalCount nodes { occurredAt commitCount } }
      }
    }
  }
}
"""
WEEKS_SHOWN = 16
W, H = 820, 352
X0, PITCH = 40, 30
X1 = X0 + WEEKS_SHOWN * PITCH
PANEL_TOP = 28
PANEL_BOTTOM = PANEL_TOP + 7 * PITCH
STICKS = (PANEL_BOTTOM + 18, PANEL_BOTTOM + 86)  # y of the tallest possible stick, y of the axis
SIDE = (560, 812)  # x range of panel h
NARROW_W = X1 + 4  # the portrait version is as wide as panel g
SIDE_H = 336  # height panel h takes up under panel g in the portrait version
METER_ROWS = 6
METER_ROW_HEIGHT = 41

PANELS = {"dark": {"grid": "#21262d", "off": "#30363d"}, "light": {"grid": "#eaeef2", "off": "#d1d9e0"}}
STACK_X = (212, 812)  # x range of panel i's traces
STACK_PANEL_TOP = 28
STACK_PITCH = 27  # y distance between baselines
STACK_AMPLITUDE = 46  # height of the tallest peak
STACK_MAX_ROWS = 14
# The names the README's software table uses.
DISPLAY_NAMES = {
    name: info["title"]
    for name, info in json.loads((Path(__file__).parent / "projects.json").read_text(encoding="utf-8"))["projects"].items()
}


def fetch(user):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GH_TOKEN']}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if payload.get("errors"):
        raise SystemExit(f"GraphQL error: {payload['errors']}")
    return payload["data"]["user"]["contributionsCollection"]


def nice_ticks(value):
    for step in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500):
        top = math.ceil(value / step) * step
        if top / step <= 3:
            return top, list(range(0, top + 1, step))
    return value, [0, value]


def heading(theme, x, letter, title):
    return text(x, 16, letter, theme["ink"], 13, weight=700) + text(x + 16, 16, title, theme["ink"], 12.5)


def public_commits(data, user):
    """Commit contributions to public repositories other than the profile repository, busiest first."""
    return sorted(
        (r for r in data["commitContributionsByRepository"]
         if not r["repository"]["isPrivate"] and r["repository"]["name"] != user),
        key=lambda r: -r["contributions"]["totalCount"],
    )


def trace_points(x0, x1, base, peaks, sigma):
    """Sample a sum of Gaussian peaks from x0 to x1, leaving out the middle of flat runs."""
    samples = []
    x = x0
    while x <= x1:
        y = base - sum(h * math.exp(-0.5 * ((x - px) / sigma) ** 2) for px, h in peaks)
        samples.append((x, round(y, 1)))
        x += 1.5
    kept = [p for i, p in enumerate(samples) if i in (0, len(samples) - 1) or not samples[i - 1][1] == p[1] == samples[i + 1][1]]
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in kept)


def stacked(mode, theme, data, user, today, narrow=False):
    panel = PANELS[mode]
    width = NARROW_W if narrow else W
    rows = []
    for r in public_commits(data, user)[:STACK_MAX_ROWS]:
        days = {dt.date.fromisoformat(n["occurredAt"][:10]): n["commitCount"] for n in r["contributions"]["nodes"]}
        if days:
            rows.append((min(days), r["repository"]["name"], days))
    rows.sort(key=lambda row: row[0])  # earliest on top; the sort is stable, so ties stay busiest first
    if not rows:
        return document(width, 40, theme, "", "No public commits in the last 12 months.")

    x0, x1 = (STACK_X[0], X1) if narrow else STACK_X
    start = rows[0][0] - dt.timedelta(days=6)
    span = (today - start).days + 4
    per_day = (x1 - x0) / span
    sigma = max(3.2, 0.5 * per_day)
    fx = lambda date: x0 + (date - start).days * per_day
    top_count = max(max(days.values()) for _, _, days in rows)
    first_base = STACK_PANEL_TOP + STACK_AMPLITUDE + 10
    bottom = first_base + (len(rows) - 1) * STACK_PITCH + 12
    height = bottom + 26

    body = heading(theme, 2, "i", "Commits per repository")
    months = []
    day = start
    while (day - start).days <= span:
        if day.day == 1:
            months.append(day)
        day += dt.timedelta(days=1)
    lines = "".join(f"M{fx(m):.1f} {STACK_PANEL_TOP} V{bottom}" for m in months)
    body += f'<path d="{lines}" stroke="{panel["grid"]}" fill="none"/>'

    for i, (_, name, days) in enumerate(rows):
        base = first_base + i * STACK_PITCH
        peaks = [(fx(date), STACK_AMPLITUDE * math.sqrt(count / top_count)) for date, count in days.items()]
        line = trace_points(x0, x1, base, peaks, sigma)
        closed = f"{line} L{x1} {base} L{x0} {base} Z"
        body += f'<path d="{closed}" fill="{theme["bg"]}"/><path d="{closed}" fill="{theme["accent"]}" fill-opacity=".22"/>'
        body += f'<path d="{line}" fill="none" stroke="{theme["accent"]}" stroke-width="1.3" stroke-linejoin="round"/>'
        body += text(x0 - 10, base + 4, DISPLAY_NAMES.get(name, name), theme["ink"], 12.5, "end")

    for month in months:
        body += f'<path d="M{fx(month):.1f} {bottom} v4" stroke="{theme["axis"]}"/>' + text(fx(month), bottom + 18, f"{month:%b}", theme["sub"], 12, "middle")
    body += f'<path d="M{x0} {bottom} H{x1}" stroke="{theme["axis"]}"/>'
    label = f"Commits per day for {len(rows)} public repositories, one stacked trace each."
    return document(width, height, theme, body, label)


def side_panel(mode, theme, panel, calendar, repos, span=SIDE):
    x0, x1 = span
    counts = [d["contributionCount"] for w in calendar["weeks"] for d in w["contributionDays"]]
    stats = (
        (calendar["totalContributions"], "contributions"),
        (sum(c > 0 for c in counts), "active days"),
        (max(counts, default=0), "most in a day"),
    )
    out = heading(theme, x0, "h", "Last 12 months")
    for i, (value, label) in enumerate(stats):
        x = x0 + i * (x1 - x0) / 3
        out += text(x, PANEL_TOP + 26, str(value), theme["accent"], 28, weight=600)
        out += text(x, PANEL_TOP + 44, label, theme["sub"], 11.5)

    shown = repos[:METER_ROWS]
    top = max((n for _, n in shown), default=1)
    y = PANEL_TOP + 76
    for name, n in shown:
        out += text(x0, y, DISPLAY_NAMES.get(name, name), theme["ink"], 12.5)
        out += text(x1, y, str(n), theme["sub"], 12.5, "end")
        out += f'<rect x="{x0}" y="{y + 7}" width="{x1 - x0}" height="6" fill="{panel["grid"]}"/>'
        out += f'<rect x="{x0}" y="{y + 7}" width="{max(2, n / top * (x1 - x0)):.1f}" height="6" fill="{theme["accent"]}"/>'
        y += METER_ROW_HEIGHT
    return out


def activity(mode, theme, data, user, today, narrow=False):
    calendar = data["contributionCalendar"]
    panel = PANELS[mode]
    weeks = calendar["weeks"][-WEEKS_SHOWN:]
    shown = [d["contributionCount"] for w in weeks for d in w["contributionDays"]]
    top_count = max(shown, default=0) or 1
    active_days = sum(d["contributionCount"] > 0 for w in calendar["weeks"] for d in w["contributionDays"])

    off, dots, active = "", "", []
    positions = {}
    for column, week in enumerate(weeks):
        for day in week["contributionDays"]:
            date = dt.date.fromisoformat(day["date"])
            row = date.isoweekday() % 7  # GitHub's calendar starts its weeks on Sunday
            cx = X0 + (column + 0.5) * PITCH
            cy = PANEL_TOP + (row + 0.5) * PITCH
            positions[date] = (cx, cy)
            count = day["contributionCount"]
            if not count:
                off += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="2"/>'
                continue
            active.append((date, count))
            k = math.sqrt(count / top_count)
            r, fill = 4 + 8.6 * k, ramp_color(theme, 0.5 + 0.3 * k)
            dots += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}"/>'

    body = heading(theme, 2, "g", f"Contributions, last {WEEKS_SHOWN} weeks")
    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        body += text(X0 - 8, PANEL_TOP + (row + 0.5) * PITCH + 4, name, theme["sub"], 11.5, "end")
    body += f'<g fill="{panel["off"]}">{off}</g>{dots}'

    if today in positions:
        cx, cy = positions[today]
        body += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{PITCH / 2 - 1.2:.1f}" fill="none" stroke="{theme["ink"]}" stroke-width="1.2"/>'

    y0, y1 = STICKS
    top, yticks = nice_ticks(top_count * 1.25)
    fy = lambda v: y1 - v / top * (y1 - y0)
    stick_x = lambda date: positions[date][0] - PITCH / 2 + (date.isoweekday() % 7 + 0.5) / 7 * PITCH
    for date, count in active:
        body += f'<path d="M{stick_x(date):.1f} {y1:.1f} V{fy(count):.1f}" stroke="{theme["accent"]}" stroke-width="2.4"/>'
    placed = []
    for date, count in sorted(active, key=lambda item: -item[1]):
        x = stick_x(date)
        if len(placed) < 6 and all(abs(x - other) > 66 for other in placed):
            placed.append(x)
            anchor = "end" if x > X1 - 34 else "middle"
            body += text(x, fy(count) - 5, f"{date:%b} {date.day}: {count}", theme["ink"], 11.5, anchor)

    body += f'<path d="M{X0} {y1:.1f} H{X1}" stroke="{theme["axis"]}"/><path d="M{X0} {y0:.1f} V{y1:.1f}" stroke="{theme["axis"]}"/>'
    for v in yticks:
        body += f'<path d="M{X0} {fy(v):.1f} h-4" stroke="{theme["axis"]}"/>' + text(X0 - 7, fy(v) + 4, str(v), theme["sub"], 11.5, "end")
    for date in sorted(positions):
        if date.day == 1:
            x = stick_x(date)
            body += f'<path d="M{x:.1f} {y1:.1f} v4" stroke="{theme["axis"]}"/>' + text(x, y1 + 18, f"{date:%b}", theme["sub"], 12, "middle")

    repos = [(r["repository"]["name"], r["contributions"]["totalCount"]) for r in public_commits(data, user)]
    summary = f"{calendar['totalContributions']} contributions on {active_days} days in the last 12 months."
    if narrow:
        body += f'<g transform="translate(0 {H})">{side_panel(mode, theme, panel, calendar, repos, (X0, X1))}</g>'
        return document(NARROW_W, H + SIDE_H, theme, body, summary)
    body += side_panel(mode, theme, panel, calendar, repos)
    return document(W, H, theme, body, summary)


def main(user, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    data = fetch(user)
    today = dt.datetime.now(dt.timezone.utc).date()
    for mode, theme in THEMES.items():
        (out / f"activity-{mode}.svg").write_text(activity(mode, theme, data, user, today), encoding="utf-8")
        (out / f"activity-narrow-{mode}.svg").write_text(activity(mode, theme, data, user, today, narrow=True), encoding="utf-8")
        (out / f"stack-{mode}.svg").write_text(stacked(mode, theme, data, user, today), encoding="utf-8")
        (out / f"stack-narrow-{mode}.svg").write_text(stacked(mode, theme, data, user, today, narrow=True), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
