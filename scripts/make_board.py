"""The board under the hero: three big counters, four small ones and a ticker of releases.

Dark mode is an LED sign, light mode a dot-matrix printout. The big digits spin and lock in
from left to right when the board loads and once per cycle after that; the number they stop
at is the real one. The ticker moves one column of dots at a time, as a real sign does, so
its dots always sit on the unlit ones behind them. Nothing moves for a viewer who asks for
reduced motion.

A narrow screen gets a portrait version, with the big counters under each other, so that the
labels aren't shrunk to half their size. update_readme.py calls this with the numbers it has just fetched.
"""
import random

from dotfont import ADVANCE, dots, num
from figstyle import FONT, THEMES

EDGE = 14
BIG_PITCH = 8.2
# Rows are the y of the first dot. "per_row" is how many counters sit side by side.
WIDE = {
    "size": (820, 244), "rules": (116, 194), "ticker": 209,
    "big": {"per_row": 3, "top": 25, "row": 0, "label": (-2, 77), "font": 14},
    "small": {"per_row": 4, "top": 134, "row": 0, "label": 46, "font": 12.5, "pitch": 3.9},
}
NARROW = {
    "size": (440, 470), "rules": (274, 418), "ticker": 433,
    "big": {"per_row": 1, "top": 26, "row": 86, "label": (268, 33), "font": 19},
    "small": {"per_row": 2, "top": 293, "row": 66, "label": 45, "font": 15.5, "pitch": 3.9},
}
TICKER_PITCH = 3.4
COLUMNS_PER_SECOND = 15
CYCLE = 14  # seconds between spins
FRAME = 0.07  # seconds each passing digit shows
FIRST_STOP, NEXT_STOP = 7, 5  # frames before the first digit locks in, and between digits
ICON_PITCH = 4.6
ICONS = {
    "download": "...#... ...#... .#.#.#. ..###.. ...#... ....... #######",
    "eye": "..#####.. .#.....#. #...#...# #..###..# #...#...# .#.....#. ..#####..",
    "star": "...#... ...#... ####### .#####. ..###.. .##.##. .#...#.",
}
LOOKS = {
    "dark": {"fill": "#0b0b09", "edge": "#2e2a1a", "off": "#211c0e", "rule": "#2e2a1a", "spin": "#a87400"},
    "light": {"fill": "#f8f3e7", "edge": "#e5bba4", "off": "#efe3d3", "rule": "#e5bba4", "spin": "#e08a70"},
}


def icon_dots(name, x, y):
    rows = ICONS[name].split()
    return "".join(
        f"M{num(x + c * ICON_PITCH)} {num(y + r * ICON_PITCH)}h.01" for r, row in enumerate(rows) for c, cell in enumerate(row) if cell == "#"
    )


def big_counter(x, y, width, icon, number, label, place, theme, look, dark, rng):
    """One counter: icon, digits that spin before they stop, and a label."""
    shown = "----" if number is None else str(number)
    cells = shown.rjust(4)
    left = x + 9 * ICON_PITCH + 16
    room = width if place["per_row"] > 1 else place["label"][0] - 12
    pitch = min(BIG_PITCH, (room - (left - x)) / (len(cells) * ADVANCE - 1))
    out = f'<path d="{dots(cells, left, y, pitch, lit=False)}" stroke="{look["off"]}" stroke-width="{num(pitch * 0.72)}"/>'
    icon_y = y + 3 * pitch - 3 * ICON_PITCH
    out += f'<path d="{icon_dots(icon, x, icon_y)}" stroke="{theme["accent"]}" stroke-width="3.6"/>'
    if dark:
        out += f'<path d="{icon_dots(icon, x, icon_y)}" stroke="{theme["accent"]}" stroke-width="8" opacity=".15"/>'
    out += f'<text x="{num(x + place["label"][0])}" y="{num(y + place["label"][1])}" fill="{theme["sub"]}" font-size="{place["font"]}">{label}</text>'
    position = 0
    for i, ch in enumerate(cells):
        if ch == " ":
            continue
        cell_x = left + i * ADVANCE * pitch
        stop = FIRST_STOP + position * NEXT_STOP
        if ch.isdigit():
            for frame in range(stop):
                passing = dots(str(rng.randrange(10)), cell_x, y, pitch)
                out += f'<path class="spin" style="animation-delay:{num(frame * FRAME)}s" d="{passing}" stroke="{look["spin"]}" stroke-width="{num(pitch * 0.78)}"/>'
        lit = dots(ch, cell_x, y, pitch)
        out += f'<g class="stop p{position}">'
        if dark:
            out += f'<path d="{lit}" stroke="{theme["accent"]}" stroke-width="{num(pitch * 1.9)}" opacity=".16"/>'
        out += f'<path d="{lit}" stroke="{theme["accent"]}" stroke-width="{num(pitch * 0.8)}"/></g>'
        position += 1
    return out, position


def ticker(releases, width, y, theme, look):
    p = TICKER_PITCH
    text = "".join(f"{r}  *  " for r in releases)
    while len(text) * ADVANCE * p < width:
        text *= 2
    total = len(text) * ADVANCE  # columns in one round
    names = {ch: f"g{i}" for i, ch in enumerate(sorted(set(text.upper()) - {" "}))}
    glyphs = "".join(f'<path id="{name}" d="{dots(ch, 0, 0, p)}"/>' for ch, name in names.items())
    # Repeat the start after the end, so the sign never shows a gap at the turn.
    shown = text + text[: int(width / p / ADVANCE) + 2]
    run = "".join(f'<use href="#{names[ch]}" x="{num(i * ADVANCE * p)}"/>' for i, ch in enumerate(shown.upper()) if ch != " ")
    left, top = num(EDGE - p / 2), num(y - p / 2)
    body = (
        f'<defs>{glyphs}<pattern id="unlit" patternUnits="userSpaceOnUse" x="{left}" y="{top}" width="{p}" height="{p}">'
        f'<circle cx="{p / 2}" cy="{p / 2}" r="1.15" fill="{look["off"]}"/></pattern>'
        f'<clipPath id="sign"><rect x="{left}" y="{top}" width="{num(int((width - 2 * EDGE) / p) * p)}" height="{num(7 * p)}"/></clipPath></defs>'
        f'<g clip-path="url(#sign)"><rect y="{top}" width="{width}" height="{num(7 * p)}" fill="url(#unlit)"/>'
        f'<g transform="translate({EDGE} {y})"><g class="run" stroke="{theme["accent"]}" stroke-width="2.9">{run}</g></g></g>'
    )
    style = (
        f".run{{animation:run {total / COLUMNS_PER_SECOND:.1f}s steps({total}) infinite}}"
        f"@keyframes run{{to{{transform:translateX(-{num(total * p)}px)}}}}"
    )
    return body, style


def board(mode, big, small, releases, narrow=False):
    """big is [(icon, number or None, label)], small is [(number, label)], releases is [text]."""
    theme, look, dark = THEMES[mode], LOOKS[mode], mode == "dark"
    layout = NARROW if narrow else WIDE
    width, height = layout["size"]
    rng = random.Random(3)
    body = f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="{8 if dark else 0}" fill="{look["fill"]}" stroke="{look["edge"]}"/>'
    rules = "".join(f"M0 {y}H{width}" for y in layout["rules"])
    marks, positions = "", 0

    place = layout["big"]
    slot = (width - 2 * EDGE) / place["per_row"]
    for i, (icon, number, label) in enumerate(big):
        row, column = divmod(i, place["per_row"])
        x, y = EDGE + column * slot, place["top"] + row * place["row"]
        svg, used = big_counter(x + 12, y, slot - 30, icon, number, label, place, theme, look, dark, rng)
        marks += svg
        positions = max(positions, used)
        if column:
            rules += f"M{num(x)} 16V{layout['rules'][0] - 14}"

    place = layout["small"]
    slot, pitch = (width - 2 * EDGE) / place["per_row"], place["pitch"]
    digits = max(2, max(len(str(n)) for n, _ in small))
    ink = theme["accent"] if dark else theme["ink"]
    for i, (number, label) in enumerate(small):
        row, column = divmod(i, place["per_row"])
        x, y = EDGE + column * slot + 11, place["top"] + row * place["row"]
        text = str(number).ljust(digits)
        marks += f'<path d="{dots(text, x, y, pitch, lit=False)}" stroke="{look["off"]}" stroke-width="2.8"/>'
        marks += f'<path d="{dots(text, x, y, pitch)}" stroke="{ink}" stroke-width="3.1"/>'
        marks += f'<text x="{num(x - 1)}" y="{y + place["label"]}" fill="{theme["sub"]}" font-size="{place["font"]}">{label}</text>'

    run, run_style = ticker(releases, width, layout["ticker"], theme, look)
    body += f'<path d="{rules}" stroke="{look["rule"]}"/><g fill="none" stroke-linecap="round">{marks}{run}</g>'

    share = lambda frames: f"{frames * FRAME / CYCLE * 100:.3f}%"
    style = f"text{{font-family:{FONT}}}.spin{{visibility:hidden;animation:spin {CYCLE}s step-end infinite}}"
    style += f"@keyframes spin{{0%{{visibility:visible}}{share(1)},100%{{visibility:hidden}}}}"
    for i in range(positions):
        style += f".p{i}{{animation:p{i} {CYCLE}s step-end infinite}}@keyframes p{i}{{0%{{visibility:hidden}}{share(FIRST_STOP + i * NEXT_STOP)},100%{{visibility:visible}}}}"
    style += run_style + "@media (prefers-reduced-motion:reduce){.spin,.stop,.run{animation:none}}"
    alt = ", ".join([f"{'unknown' if n is None else n} {label}" for _, n, label in big] + [f"{n} {label}" for n, label in small])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{alt}">'
        f"<style>{style}</style>{body}</svg>\n"
    )
