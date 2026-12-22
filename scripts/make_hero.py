#!/usr/bin/env python3
"""Draw assets/hero-{dark,light}.svg, the section headings and assets/avatar.png.

Dark mode is an oscilloscope, light mode a chart recorder. The pattern is calculated, not
decorative: cubic alpha-FAPbI3 from its structure factors. The strip above it is the same
calculation as Debye-Scherrer arcs, on a detector or on film, lined up so each arc crosses
the strip's centre at its peak's 2-theta. The model turning in the corner is the crystal that
goes into those structure factors: Pb at the body centres, I on the faces, and the
formamidinium ion as a sphere, because in the cubic phase it has no fixed orientation.

The model is a flipbook. The cubic cell looks the same after a quarter turn, so 90 degrees of
frames make an endless rotation. Frames hold finished polygons, sorted back to front, and a
viewer who asks for reduced motion gets the first one and no beam.

avatar.png has the same reflections as full rings on a 2D detector.

Usage: make_hero.py OUTPUT_DIR [--avatar]
Standard library only, except that --avatar needs Pillow. Run by hand, never in CI.
"""
import itertools
import math
import random
import sys
from pathlib import Path

from dotfont import columns, dots, num
from figstyle import THEMES, subscripts

W, H = 1280, 592
STRIP = (56, 300, 1224, 372)  # x0, y0, x1, y1
PLOT = (56, 384, 1224, 546)
TWO_THETA = (10.0, 52.0)
CELL = 6.36  # lattice parameter in angstrom
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace"

TITLE = "JONGSU-KING"
TITLE_PITCH = 12
TITLE_XY = (62, 62)
TAGLINE = "ANALYSIS SOFTWARE FOR THIN-FILM SOLAR CELLS"
NOTES = ("α-FAPbI_{3}   Pm-3m   a = 6.36 Å", "Cu Kα   simulated pattern")

MODEL_XY = (1066, 150)
MODEL_CELL = 106  # px per lattice parameter
TILT = math.radians(21)
FRAMES = 75
TURN = 5.0  # seconds for the 90 degrees the flipbook covers
SHADES = 9

CYCLE = 8.0  # seconds between beam passes
SWEEP = 0.8  # share of the cycle the beam spends crossing
TRAIL = 300  # length of the afterglow behind the beam

DARK = {
    "name": "dark", "bg": "#0b0b09", "minor": "#1c1a12", "major": "#2e291a", "off": "#211c0e",
    "title": "#ffb000", "trace": "#ffb000", "text": "#b0883a", "label": "#ffc446", "hot": "#fff0cc",
    "strip": "#060605", "strip_edge": "#2e291a", "arc": "#ffb000", "beam": "#ffe9b0",
    "faces": ("#4a3206", "#ffbe3d"), "face_opacity": 0.8, "edge": "#ffd98a", "edge_opacity": 0.75,
    "iodine": "#ffe3a3", "iodine_edge": "#7a5200", "cation": "#ff7a2f", "cation_edge": "#ffc79b",
}
LIGHT = {
    "name": "light", "bg": "#f8f3e7", "minor": "#f1e0d2", "major": "#e5bba4", "off": None,
    "title": "#1f2128", "trace": "#202c60", "text": "#46423e", "label": "#202c60", "hot": "#cf2f0e",
    "strip": "#e8e2d2", "strip_edge": "#a0947e", "arc": "#1e1c1a", "beam": "#8a7f74",
    "faces": ("#33427f", "#e9ecf6"), "face_opacity": 0.86, "edge": "#202c60", "edge_opacity": 0.8,
    "iodine": "#cf2f0e", "iodine_edge": "#f8f3e7", "cation": "#f0a63c", "cation_edge": "#8f5a0c",
}


def fx(two_theta):
    x0, _, x1, _ = PLOT
    return x0 + (two_theta - TWO_THETA[0]) / (TWO_THETA[1] - TWO_THETA[0]) * (x1 - x0)


def reflections(a=CELL, wavelength=1.5406):
    """Return [(label, two_theta, intensity)] for Pm-3m FAPbI3, strongest scaled to 1.

    FA (25 e) sits at the origin, Pb at the body centre and I on the face centres. Form
    factors fall off with a single Gaussian, which is rough but keeps the ratios honest.
    """
    groups = {}
    for h, k, l in itertools.product(range(-5, 6), repeat=3):
        n = h * h + k * k + l * l
        if not n:
            continue
        d = a / math.sqrt(n)
        s = 1 / (2 * d)
        if wavelength * s >= 1:
            continue
        two_theta = 2 * math.degrees(math.asin(wavelength * s))
        if not TWO_THETA[0] < two_theta < TWO_THETA[1]:
            continue
        form = math.exp(-6 * s * s)
        f = 25 * form + 82 * form * (-1) ** (h + k + l)
        f += 53 * form * ((-1) ** (h + k) + (-1) ** (k + l) + (-1) ** (h + l))
        theta = math.radians(two_theta / 2)
        lp = (1 + math.cos(2 * theta) ** 2) / (math.sin(theta) ** 2 * math.cos(theta))
        entry = groups.setdefault(n, {"two_theta": two_theta, "i": 0.0, "families": set()})
        entry["i"] += f * f * lp * math.exp(-6 * s * s)  # the last factor is thermal motion
        entry["families"].add(tuple(sorted(map(abs, (h, k, l)), reverse=True)))
    peak = max(e["i"] for e in groups.values())
    out = []
    for n in sorted(groups):
        e = groups[n]
        names = sorted(("".join(map(str, fam)) for fam in e["families"]), reverse=True)
        out.append(("/".join(names), e["two_theta"], e["i"] / peak))
    return out


def trace(peaks):
    """Return [(x, y)] in px: pseudo-Voigt peaks on a low background, with counting noise."""
    x0, y0, x1, y1 = PLOT
    rng = random.Random(7)
    fwhm = 0.17
    out = []
    for px in range(int(x0), int(x1) + 1):
        t = TWO_THETA[0] + (px - x0) / (x1 - x0) * (TWO_THETA[1] - TWO_THETA[0])
        v = 0.018 + 0.022 * math.exp(-(((t - 24) / 8) ** 2))
        for _, c, h in peaks:
            d = (t - c) / (fwhm / 2)
            v += h * 0.86 * (0.5 / (1 + d * d) + 0.5 * math.exp(-math.log(2) * d * d))
        v += rng.gauss(0, 0.0035 + 0.006 * math.sqrt(max(v, 0)))
        out.append((px, y1 - max(0.0, v) * (y1 - y0)))
    return out


def smooth_noise(rng, n, lo, hi):
    """Slowly varying grain statistics along a ring: real powder is never perfectly even."""
    raw = [rng.uniform(lo, hi) for _ in range(n)]
    return [(raw[i - 1] + raw[i] + raw[(i + 1) % n]) / 3 for i in range(n)]


def mix(a, b, k):
    pair = [[int(c[i : i + 2], 16) for i in (1, 3, 5)] for c in (a, b)]
    return "#" + "".join(f"{round(p + (q - p) * k):02x}" for p, q in zip(*pair))


def polyline(points):
    return "M" + "L".join(f"{num(round(x, 1))} {num(round(y, 1))}" for x, y in points)


def label(x, y, s, fill, size, anchor="start", extra=""):
    return f'<text x="{num(x)}" y="{num(y)}" fill="{fill}" font-size="{size}" text-anchor="{anchor}"{extra}>{subscripts(s, size)}</text>'


# The model ------------------------------------------------------------------------------

def project(p, angle):
    """Turn p about the vertical axis, tip it towards the viewer and add mild perspective."""
    x, y, z = p
    x, z = x * math.cos(angle) + z * math.sin(angle), -x * math.sin(angle) + z * math.cos(angle)
    y, z = y * math.cos(TILT) - z * math.sin(TILT), y * math.sin(TILT) + z * math.cos(TILT)
    k = 7 / (7 - z)
    return MODEL_XY[0] + x * k * MODEL_CELL, MODEL_XY[1] - y * k * MODEL_CELL, z


def octahedra():
    """Return [(centre, [corner])]: the PbI6 octahedra around one formamidinium site."""
    axes = [tuple(0.5 * s if i == axis else 0 for i in range(3)) for axis in range(3) for s in (1, -1)]
    return [
        (centre, [tuple(c + d for c, d in zip(centre, a)) for a in axes])
        for centre in itertools.product((-0.5, 0.5), repeat=3)
    ]


def ball(p, radius, cls, angle):
    x, y, z = project(p, angle)
    return z, f'<circle class="{cls}" cx="{num(round(x, 1))}" cy="{num(round(y, 1))}" r="{num(round(radius * 7 / (7 - z), 1))}"/>'


def model_frame(angle):
    """SVG for the crystal at one angle, back to front."""
    items = [ball((0, 0, 0), 17, "fa", angle)]
    iodine = set()
    for centre, corners in octahedra():
        depth = project(centre, angle)[2]
        faces = ""
        for ix, iy, iz in itertools.product((0, 1), (2, 3), (4, 5)):
            tri = [project(corners[i], angle) for i in (ix, iy, iz)]
            middle = [sum(corners[i][k] for i in (ix, iy, iz)) / 3 - centre[k] for k in range(3)]
            tip = project([c + m for c, m in zip(centre, middle)], angle)
            (ax, ay, _), (bx, by, _), (cx, cy, _) = tri
            base = project(centre, angle)
            if tip[2] <= base[2]:
                continue  # the face points away
            # Light from the upper left, in front of the model.
            normal = (tip[0] - base[0], base[1] - tip[1], (tip[2] - base[2]) * MODEL_CELL)
            size = math.sqrt(sum(n * n for n in normal))
            lit = max(0.0, (-0.42 * normal[0] + 0.62 * normal[1] + 0.66 * normal[2]) / size)
            shade = round((0.12 + 0.88 * lit) * (0.72 + 0.28 * (depth + 0.9) / 1.8) * (SHADES - 1))
            faces += f'<path class="s{max(0, min(SHADES - 1, shade))}" d="{polyline([(ax, ay), (bx, by), (cx, cy)])}z"/>'
        items.append((depth, faces))
        iodine.update(corners)
    items += [ball(p, 5.2, "i", angle) for p in iodine]
    return "".join(svg for _, svg in sorted(items, key=lambda item: item[0]))


def model(t):
    out = ""
    for i in range(FRAMES):
        first = " f0" if i == 0 else ""
        out += f'<g class="f{first}" style="animation-delay:{num(i * TURN / FRAMES - TURN)}s">{model_frame(math.pi / 2 * i / FRAMES)}</g>'
    return f'<g class="model">{out}</g>'


def model_style(t):
    shades = "".join(f".s{i}{{fill:{mix(*t['faces'], (i / (SHADES - 1)) ** 1.15)}}}" for i in range(SHADES))
    share = 100 / FRAMES
    return (
        f".model path{{fill-opacity:{t['face_opacity']};stroke:{t['edge']};stroke-opacity:{t['edge_opacity']};stroke-width:1.1;stroke-linejoin:round}}"
        f"{shades}.i{{fill:{t['iodine']};stroke:{t['iodine_edge']};stroke-width:1}}.fa{{fill:{t['cation']};stroke:{t['cation_edge']};stroke-width:1.6}}"
        f".f{{visibility:hidden;animation:flip {num(TURN)}s step-end infinite}}"
        f"@keyframes flip{{0%{{visibility:visible}}{share:.4f}%,100%{{visibility:hidden}}}}"
    )


# The instrument -------------------------------------------------------------------------

def background(t):
    x0, y0, x1, y1 = PLOT
    if t["name"] == "light":
        top, bottom = 30, H - 32
        lines = {"minor": "", "major": ""}
        for x in range(0, W + 1, 10):
            lines["major" if x % 50 == 0 else "minor"] += f"M{x} {top}V{bottom}"
        for y in range(top, bottom + 1, 10):
            lines["major" if (y - top) % 50 == 0 else "minor"] += f"M0 {y}H{W}"
        holes = "".join(f"M{x} {y}h.01" for x in range(25, W, 50) for y in (15, H - 16))
        out = f'<rect width="{W}" height="{H}" fill="{t["bg"]}"/>'
        out += f'<path d="{lines["minor"]}" stroke="{t["minor"]}"/><path d="{lines["major"]}" stroke="{t["major"]}"/>'
        out += f'<path d="{holes}" stroke="{t["major"]}" stroke-width="11" stroke-linecap="round"/><path d="{holes}" stroke="#fff" stroke-width="9" stroke-linecap="round"/>'
        return out
    grid = "".join(f"M{num(x0 + (x1 - x0) * i / 12)} {y0}V{y1}" for i in range(13))
    grid += "".join(f"M{x0} {num(y0 + (y1 - y0) * i / 4)}H{x1}" for i in range(5))
    glow = (
        f'<radialGradient id="lamp" gradientUnits="userSpaceOnUse" cx="{MODEL_XY[0]}" cy="{MODEL_XY[1]}" r="330">'
        '<stop offset="0" stop-color="#ffb000" stop-opacity=".2"/><stop offset=".55" stop-color="#ffb000" stop-opacity=".05"/>'
        '<stop offset="1" stop-color="#ffb000" stop-opacity="0"/></radialGradient>'
    )
    return (
        f'<defs>{glow}</defs><rect width="{W}" height="{H}" rx="14" fill="{t["bg"]}"/>'
        f'<rect width="{W}" height="{H}" rx="14" fill="url(#lamp)"/><path d="{grid}" stroke="{t["minor"]}"/>'
        f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="13.5" fill="none" stroke="{t["major"]}"/>'
    )


def axis(t):
    x0, _, x1, y1 = PLOT
    ink = t["text"]
    ticks = "".join(f"M{num(round(fx(d), 1))} {y1}v{8 if d % 5 == 0 else 4}" for d in range(int(TWO_THETA[0]), int(TWO_THETA[1]) + 1))
    out = f'<path d="M{x0} {y1}H{x1}{ticks}" stroke="{ink}" stroke-opacity=".7"/>'
    for d in range(int(TWO_THETA[0]), int(TWO_THETA[1]) + 1, 10):
        out += label(fx(d), y1 + 24, str(d), ink, 14, "middle")
    return out + label(fx(35), y1 + 24, "2θ (deg)", ink, 14, "middle")


def arcs(t):
    """Debye-Scherrer arcs, bending the way they do on a cylindrical film.

    An arc leaves the equator by y^2 / (2 R tan 2-theta), so low angles curve hardest and
    high angles straighten out. R is shorter than the strip's 2-theta scale implies, which
    exaggerates the curve enough to read at this height.
    """
    x0, y0, x1, y1 = STRIP
    cy, film_radius, steps = (y0 + y1) / 2, 300, 34
    rng = random.Random(5)
    out = ""
    for _, c, h in reflections():
        bend = 2 * film_radius * math.tan(math.radians(c))
        ys = [y0 + 1 + (y1 - y0 - 2) * i / steps for i in range(steps + 1)]
        points = [(fx(c) - (y - cy) ** 2 / bend, y) for y in ys]
        strength = h ** 0.55
        out += f'<path d="{polyline(points[::2])}" stroke-width="9" opacity="{num(strength * 0.16)}"/>'
        for i, grain in enumerate(smooth_noise(rng, steps, 0.4, 1.2)):
            out += f'<path d="{polyline(points[i : i + 2])}" stroke-width="3.4" opacity="{num(min(1, strength * grain))}"/>'
    return out


def hero(t):
    peaks = reflections()
    points = trace(peaks)
    x0, y0, x1, y1 = PLOT
    dark = t["name"] == "dark"
    title = dots(TITLE, *TITLE_XY, TITLE_PITCH)
    title_width = (columns(TITLE) - 1) * TITLE_PITCH
    out = background(t)
    out += (
        f'<defs><path id="title" d="{title}" fill="none" stroke-linecap="round"/><path id="trace" d="{polyline(points)}" fill="none" stroke-linejoin="round"/>'
        f'<g id="arcs" fill="none">{arcs(t)}</g><clipPath id="film"><rect x="{STRIP[0]}" y="{STRIP[1]}" width="{STRIP[2] - STRIP[0]}" height="{STRIP[3] - STRIP[1]}"/></clipPath>'
        f'<linearGradient id="fog"><stop offset="0" stop-color="{t["arc"]}" stop-opacity=".2"/><stop offset=".35" stop-color="{t["arc"]}" stop-opacity=".04"/><stop offset="1" stop-color="{t["arc"]}" stop-opacity=".02"/></linearGradient>'
        '<linearGradient id="fade"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".7" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff"/></linearGradient>'
        f'<mask id="pass" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect x="{-TRAIL}" y="0" width="{TRAIL}" height="{H}" fill="url(#fade)">'
        f'<animate attributeName="x" values="{-TRAIL};{W};{W}" keyTimes="0;{SWEEP};1" dur="{num(CYCLE)}s" repeatCount="indefinite"/></rect></mask></defs>'
    )

    if t["off"]:
        out += f'<path d="{dots(TITLE, *TITLE_XY, TITLE_PITCH, lit=False)}" stroke="{t["off"]}" stroke-width="8" stroke-linecap="round"/>'
        for width, opacity in ((22, 0.07), (15, 0.16)):
            out += f'<use href="#title" stroke="{t["title"]}" stroke-width="{width}" opacity="{opacity}"/>'
    out += f'<use href="#title" stroke="{t["title"]}" stroke-width="{9.2 if dark else 8.6}"/>'

    tag_y = TITLE_XY[1] + 6 * TITLE_PITCH + 48
    out += label(TITLE_XY[0] - 4, tag_y, TAGLINE, t["label"], 21, extra=f' font-weight="600" textLength="{title_width - 14}"')
    out += f'<rect class="cursor" x="{TITLE_XY[0] + title_width - 8}" y="{tag_y - 17}" width="11" height="20" fill="{t["label"]}"/>'
    for i, note in enumerate(NOTES):
        out += label(TITLE_XY[0] - 4, tag_y + 36 + i * 24, note, t["text"], 15.5, extra=' xml:space="preserve"')

    sx0, sy0, sx1, sy1 = STRIP
    out += f'<rect x="{sx0}" y="{sy0}" width="{sx1 - sx0}" height="{sy1 - sy0}" fill="{t["strip"]}"/><rect x="{sx0}" y="{sy0}" width="{sx1 - sx0}" height="{sy1 - sy0}" fill="url(#fog)"/>'
    out += f'<g clip-path="url(#film)"><use href="#arcs" stroke="{t["arc"]}"/></g>'
    out += f'<rect x="{sx0}" y="{sy0}" width="{sx1 - sx0}" height="{sy1 - sy0}" fill="none" stroke="{t["strip_edge"]}"/>'

    out += axis(t)
    if dark:
        out += f'<path d="{polyline(points)}L{x1} {y1}L{x0} {y1}z" fill="{t["trace"]}" fill-opacity=".09"/>'
        out += f'<use href="#trace" stroke="{t["trace"]}" stroke-width="7" opacity=".14"/>'
    out += f'<use href="#trace" stroke="{t["trace"]}" stroke-width="1.8"/>'
    for name, c, h in peaks:
        if h < 0.02:
            continue
        top = min(y for x, y in points if abs(x - fx(c)) < 4)
        out += label(fx(c), top - 8, name, t["label"], 14, "middle", ' font-weight="700"')

    out += model(t)

    # What the beam has just passed glows, then settles.
    out += f'<g class="pass" mask="url(#pass)"><use href="#title" stroke="{t["hot"]}" stroke-width="{9.6 if dark else 8.6}"/>'
    out += f'<g clip-path="url(#film)"><use href="#arcs" stroke="{t["hot"]}"/></g><use href="#trace" stroke="{t["hot"]}" stroke-width="2.4"/></g>'
    heights = dict((int(x), y) for x, y in points)
    stops = [round(W * i / 320) for i in range(321)]
    ride = ";".join(f"{x} {num(round(heights.get(x, y1), 1))}" for x in stops)
    keys = ";".join(f"{SWEEP * i / 320:.4f}".rstrip("0").rstrip(".") for i in range(321))
    move = (
        '<animateTransform attributeName="transform" type="translate" values="{v}" keyTimes="{k}" dur="' + num(CYCLE) + 's" repeatCount="indefinite"/>'
    )
    line_top, line_bottom = (sy0 - 8, y1) if dark else (30, H - 32)
    out += f'<g class="pass"><path d="M0 {line_top}V{line_bottom}" stroke="{t["beam"]}" stroke-width="{1.6 if dark else 1.2}" opacity=".8"/>'
    if dark:
        out += f'<path d="M0 {line_top}V{line_bottom}" stroke="{t["beam"]}" stroke-width="12" opacity=".1"/>'
    out += move.format(v=f"0 0;{W} 0;{W + 40} 0", k=f"0;{SWEEP};1") + "</g>"
    tip = '<circle r="11" fill="#ffb000" opacity=".3"/><circle r="4.6" fill="#fff6dd"/>' if dark else f'<path d="M0 0l-6 -13h12z" fill="{t["hot"]}"/>'
    out += f'<g class="pass">{tip}{move.format(v=f"{ride};{W + 40} {y1}", k=f"{keys};1")}</g>'

    style = (
        f"text{{font-family:{MONO}}}{model_style(t)}"
        ".cursor{animation:blink 1.1s step-end infinite}@keyframes blink{0%{opacity:1}55%{opacity:0}}"
        "@media (prefers-reduced-motion:reduce){.f,.cursor{animation:none}.f0{visibility:visible}.pass{display:none}}"
    )
    alt = "JONGSU-KING, analysis software for thin-film solar cells"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{alt}">'
        f"<style>{style}</style>{out}</svg>\n"
    )


def heading_svg(mode, word):
    """A section heading: the word in dots, then a rule of dots that runs out to the right."""
    theme, dark = THEMES[mode], mode == "dark"
    width, height, pitch = 820, 34, 3.6
    x, y = 3, 6
    end = x + columns(word) * pitch + 14
    lit = dots(word, x, y, pitch)
    rule = "".join(f"M{num(cx)} {num(y + 3 * pitch)}h.01" for cx in (end + i * pitch * 2 for i in range(int((width - end) / pitch / 2))))
    ink = theme["accent"]
    out = f'<linearGradient id="r" gradientUnits="userSpaceOnUse" x1="{num(end)}" x2="{width}"><stop offset="0" stop-color="{ink}" stop-opacity=".9"/><stop offset="1" stop-color="{ink}" stop-opacity=".08"/></linearGradient>'
    if dark:
        out += f'<path d="{lit}" stroke="{ink}" stroke-width="6" stroke-linecap="round" opacity=".16"/>'
    out += f'<path d="{lit}" stroke="{ink if dark else theme["ink"]}" stroke-width="2.9" stroke-linecap="round"/>'
    out += f'<path d="{rule}" stroke="url(#r)" stroke-width="2.2" stroke-linecap="round"/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{word.capitalize()}">{out}</svg>\n'


def build_avatar(path, size=800):
    """Full rings on a 2D detector, with the beam stop and its arm, on one black frame."""
    from PIL import Image, ImageFilter

    rng = random.Random(9)
    c = size / 2
    per_deg = c / 52.5
    rings = []
    for _, two_theta, h in reflections():
        rings.append((two_theta * per_deg, h ** 0.5, 2.2 + 1.8 * h, smooth_noise(rng, 720, 0.4, 1.2)))
    ramp = [(7, 7, 6), (64, 42, 6), (178, 116, 0), (255, 176, 0), (255, 236, 190)]
    arm = math.radians(38)
    ax, ay = math.cos(arm), math.sin(arm)
    img = Image.new("RGB", (size, size))
    px = img.load()
    for j in range(size):
        for i in range(size):
            x, y = i - c, j - c
            r = math.hypot(x, y)
            along, across = x * ax + y * ay, abs(-x * ay + y * ax)
            if r < 40 or (along > 0 and across < 8):  # the beam stop shadows the detector
                px[i, j] = (3, 3, 3)
                continue
            v = 0.03 + 0.16 * math.exp(-r / 120)
            azimuth = int((math.atan2(y, x) + math.pi) / (2 * math.pi) * 719)
            for radius, strength, width, grain in rings:
                d = r - radius
                if abs(d) < 16:
                    v += strength * grain[azimuth] * math.exp(-0.5 * (d / width) ** 2)
            v = min(1.0, v * rng.uniform(0.74, 1.26)) * (len(ramp) - 1)
            k = min(int(v), len(ramp) - 2)
            f = v - k
            px[i, j] = tuple(int(ramp[k][n] + (ramp[k + 1][n] - ramp[k][n]) * f) for n in range(3))
    img = img.filter(ImageFilter.GaussianBlur(0.7))
    img.quantize(colors=200, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)


def main(out, avatar=False):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for t in (DARK, LIGHT):
        (out / f"hero-{t['name']}.svg").write_text(hero(t), encoding="utf-8")
        for word in ("SOFTWARE", "ACTIVITY"):
            (out / f"head-{word.lower()}-{t['name']}.svg").write_text(heading_svg(t["name"], word), encoding="utf-8")
    if avatar:
        build_avatar(out / "avatar.png")
    for name, c, h in reflections():
        print(f"{name:>8}  2θ={c:6.2f}  I={h:5.3f}")


if __name__ == "__main__":
    main(sys.argv[1], "--avatar" in sys.argv[2:])
