#!/usr/bin/env python3
"""Generate the activity figure from GitHub's GraphQL API, in both themes.

Panel g is the last 16 weeks of the contribution calendar as a dot-matrix display, the same
two instruments as the hero: an LED display in dark mode, halftone print on chart paper in
light mode. Under it, on the same time axis, a stick spectrum with one line per active day.
GitHub's own calendar sits further down the profile and shows the full year.

Panel h is the year's totals, then commits per repository as dot-matrix meters. On a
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
METER_DOTS = 28
METER_ROWS = 6
METER_ROW_HEIGHT = 41
CYCLE = 12  # seconds between beam passes
SWEEP = 2.6  # seconds a pass takes

PANELS = {
    "dark": {"fill": "#0b0b09", "edge": "#2e2a1a", "grid": None, "off": "#272112", "meter_off": "#272112"},
    "light": {"fill": "#f8f3e7", "edge": "#e5bba4", "grid": "#f0ddcd", "off": None, "meter_off": "#f3e4d7"},
}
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


def sweep_style(distance=X1 - X0):
    share = SWEEP / CYCLE * 100
    return (
        f".beam{{stroke-width:1.5;opacity:0;animation:beam {CYCLE}s linear infinite}}"
        f"@keyframes beam{{0%{{transform:translateX(0);opacity:.8}}{share:.1f}%{{transform:translateX({distance}px);opacity:.8}}"
        f"{share + 0.01:.2f}%,100%{{transform:translateX({distance}px);opacity:0}}}}"
        f".lit{{transform-box:fill-box;transform-origin:center;animation:flash {CYCLE}s linear infinite}}"
        "@keyframes flash{0%{transform:scale(1.3)}5%,100%{transform:scale(1)}}"
        "@media (prefers-reduced-motion:reduce){.beam,.lit{animation:none}}"
    )


def panel_background(panel):
    out = f'<rect x="{X0}" y="{PANEL_TOP}" width="{X1 - X0}" height="{7 * PITCH:.1f}" rx="{4 if panel["grid"] is None else 0}" fill="{panel["fill"]}"/>'
    if panel["grid"]:
        lines = "".join(f'M{X0 + c * PITCH:.1f} {PANEL_TOP} V{PANEL_BOTTOM:.1f}' for c in range(1, WEEKS_SHOWN))
        lines += "".join(f'M{X0} {PANEL_TOP + r * PITCH:.1f} H{X1}' for r in range(1, 7))
        out += f'<path d="{lines}" stroke="{panel["grid"]}" fill="none"/>'
    return out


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

    body = '<defs><filter id="glow" x="-5%" y="-40%" width="110%" height="180%"><feGaussianBlur stdDeviation="2.4"/></filter></defs>'
    body += heading(theme, 2, "i", "Commits per repository")
    body += f'<rect x="{x0}" y="{STACK_PANEL_TOP}" width="{x1 - x0}" height="{bottom - STACK_PANEL_TOP}" rx="{4 if panel["grid"] is None else 0}" fill="{panel["fill"]}"/>'

    months = []
    day = start
    while (day - start).days <= span:
        if day.day == 1:
            months.append(day)
        day += dt.timedelta(days=1)
    if panel["grid"]:
        lines = "".join(f"M{x:.1f} {STACK_PANEL_TOP} V{bottom}" for x in (x0 + 30 * i for i in range(1, int((x1 - x0) // 30) + 1)))
        lines += "".join(f"M{x0} {y} H{x1}" for y in range(STACK_PANEL_TOP + 30, bottom, 30))
        body += f'<path d="{lines}" stroke="{panel["grid"]}" fill="none"/>'
    else:
        lines = "".join(f"M{fx(m):.1f} {STACK_PANEL_TOP} V{bottom}" for m in months)
        body += f'<path d="{lines}" stroke="{panel["off"]}" fill="none"/>'

    for i, (_, name, days) in enumerate(rows):
        base = first_base + i * STACK_PITCH
        peaks = [(fx(date), STACK_AMPLITUDE * math.sqrt(count / top_count)) for date, count in days.items()]
        line = trace_points(x0, x1, base, peaks, sigma)
        closed = f"{line} L{x1} {base} L{x0} {base} Z"
        body += f'<path d="{closed}" fill="{panel["fill"]}"/><path d="{closed}" fill="{theme["accent"]}" fill-opacity=".16"/>'
        if mode == "dark":
            body += f'<path d="{line}" fill="none" stroke="{theme["accent"]}" stroke-width="2.4" opacity=".55" filter="url(#glow)"/>'
        body += f'<path d="{line}" fill="none" stroke="{ramp_color(theme, 0.76)}" stroke-width="1.3" stroke-linejoin="round"/>'
        body += text(x0 - 10, base + 4, DISPLAY_NAMES.get(name, name), theme["ink"], 12.5, "end")

    for month in months:
        body += f'<path d="M{fx(month):.1f} {bottom} v4" stroke="{theme["axis"]}"/>' + text(fx(month), bottom + 18, f"{month:%b}", theme["sub"], 12, "middle")
    body += f'<path d="M{x0} {bottom} H{x1}" stroke="{theme["axis"]}"/>'
    body += f'<path class="beam" d="M{x0} {STACK_PANEL_TOP} V{bottom}" stroke="{theme["accent"]}"/>'
    label = f"Commits per day for {len(rows)} public repositories, one stacked trace each."
    return document(width, height, theme, body, label, sweep_style(x1 - x0))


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
    pitch = (x1 - x0 - 6) / (METER_DOTS - 1)
    off, lit, bloom = "", "", ""
    y = PANEL_TOP + 76
    for name, n in shown:
        out += text(x0, y, DISPLAY_NAMES.get(name, name), theme["ink"], 12.5)
        out += text(x1, y, str(n), theme["sub"], 12.5, "end")
        filled = max(1, round(n / top * METER_DOTS))
        for i in range(METER_DOTS):
            cx, cy = x0 + 3 + i * pitch, y + 10
            if i < filled:
                lit += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="3.1"/>'
                bloom += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5"/>'
            else:
                off += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.6"/>'
        y += METER_ROW_HEIGHT
    out += f'<g fill="{panel["meter_off"]}">{off}</g>'
    if mode == "dark":
        out += f'<g filter="url(#bloom)" fill="{theme["accent"]}" opacity=".4">{bloom}</g>'
    out += f'<g fill="{ramp_color(theme, 0.78)}">{lit}</g>'
    return out


def activity(mode, theme, data, user, today, narrow=False):
    calendar = data["contributionCalendar"]
    panel = PANELS[mode]
    weeks = calendar["weeks"][-WEEKS_SHOWN:]
    shown = [d["contributionCount"] for w in weeks for d in w["contributionDays"]]
    top_count = max(shown, default=0) or 1
    active_days = sum(d["contributionCount"] > 0 for w in calendar["weeks"] for d in w["contributionDays"])

    off, bloom, dots, active = "", "", "", []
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
                if panel["off"]:
                    off += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5.4"/>'
                continue
            active.append((date, count))
            k = math.sqrt(count / top_count)
            delay = (cx - X0) / (X1 - X0) * SWEEP
            if mode == "dark":
                # An LED says it with brightness: every lit dot is about the same size.
                r = 8.2 + 3 * k
                fill = ramp_color(theme, 0.52 + 0.33 * k)
                bloom += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r + 3.5:.1f}" fill="{theme["accent"]}" opacity="{0.22 + 0.33 * k:.2f}"/>'
            else:
                # Halftone print says it with dot size.
                r = 4 + 8.6 * k
                fill = ramp_color(theme, 0.66 + 0.2 * k)
            dots += f'<circle class="lit" style="animation-delay:{delay:.2f}s" cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}"/>'

    body = '<defs><filter id="bloom" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="4.5"/></filter></defs>'
    body += heading(theme, 2, "g", f"Contributions, last {WEEKS_SHOWN} weeks")
    body += panel_background(panel)
    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        body += text(X0 - 8, PANEL_TOP + (row + 0.5) * PITCH + 4, name, theme["sub"], 11.5, "end")
    if off:
        body += f'<g fill="{panel["off"]}">{off}</g>'
    if bloom:
        body += f'<g filter="url(#bloom)">{bloom}</g>'
    body += dots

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
    body += f'<path class="beam" d="M{X0} {PANEL_TOP} V{y1:.1f}" stroke="{theme["accent"]}"/>'
    if narrow:
        body += f'<g transform="translate(0 {H})">{side_panel(mode, theme, panel, calendar, repos, (X0, X1))}</g>'
        return document(NARROW_W, H + SIDE_H, theme, body, summary, sweep_style())
    body += side_panel(mode, theme, panel, calendar, repos)
    return document(W, H, theme, body, summary, sweep_style())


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
