"""Panel j: downloads per project as horizontal bars, busiest first.

update_readme.py calls this with the numbers it has just fetched. A narrow screen gets a
version as narrow as the other portrait panels.
"""
from figstyle import THEMES, document, text

WIDE, NARROW = 820, 524
NAMES = 212  # x of the axis; the names sit to the left of it
TOP, ROW, BAR = 34, 23, 11


def downloads(mode, counts, narrow=False):
    """counts is [(name, number)]."""
    theme, width = THEMES[mode], NARROW if narrow else WIDE
    rows = sorted((c for c in counts if c[1]), key=lambda c: -c[1])
    total = sum(n for _, n in rows)
    body = text(2, 16, "j", theme["ink"], 13, weight=700) + text(18, 16, "Downloads per project", theme["ink"], 12.5)
    body += text(width - 8, 16, f"n = {total:,}", theme["sub"], 12, "end")
    top = max((n for _, n in rows), default=1)
    room = width - NAMES - 48
    for i, (name, n) in enumerate(rows):
        y = TOP + i * ROW
        body += text(NAMES - 10, y + BAR - 1.5, name, theme["ink"], 12.5, "end")
        body += f'<rect x="{NAMES}" y="{y}" width="{max(1.5, n / top * room):.1f}" height="{BAR}" fill="{theme["accent"]}"/>'
        body += text(NAMES + max(1.5, n / top * room) + 7, y + BAR - 1, f"{n:,}", theme["sub"], 12)
    bottom = TOP + len(rows) * ROW - ROW + BAR + 6
    body += f'<path d="M{NAMES} {TOP - 6}V{bottom}" stroke="{theme["axis"]}"/>'
    return document(width, bottom + 6, theme, body, f"{total} downloads: " + ", ".join(f"{name} {n}" for name, n in rows))
