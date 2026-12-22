#!/usr/bin/env python3
"""Draw assets/hero-{dark,light}.svg and assets/avatar.png.

The hero is a figure with the two materials the software is for, a perovskite and an organic
semiconductor, each as a model and as the powder pattern calculated from it.

alpha-FAPbI3 comes from the structure factors of the cubic cell, with its reflections marked
under the trace. The model has the colours VESTA gives the elements: Pb octahedra in grey, I
in purple. The formamidinium ion is a sphere, because in the cubic phase it has no fixed
orientation. P3HT comes from make_p3ht.py, which builds the chain and sums over a small
crystallite of it. Above the traces are the same two calculations as Debye-Scherrer arcs on
strips of film, in the same order and lined up with the axis.

The models are flipbooks. The cubic cell looks the same after a quarter turn, so 90 degrees
of frames make an endless rotation; the chain rocks back and forth. A viewer who asks for
reduced motion gets one frame of each. Nothing else moves.

avatar.png is one PbI6 octahedron of the same model.

Usage: make_hero.py OUTPUT_DIR [--avatar]
Standard library only, except that --avatar needs Pillow. Run by hand, never in CI.
"""
import itertools
import json
import math
import random
import sys
from pathlib import Path

from figstyle import FONT, THEMES, subscripts

W, H = 1280, 660
STRIPS = ((290, 332), (332, 374))  # y of the film for the perovskite and for P3HT
PLOT = (64, 374, 1262, 606)
BASES = (492, 594)  # y of the zero line of each trace
HEIGHTS = (92, 72)  # px from there to the tallest peak
TWO_THETA = (4.4, 52.0)
CELL = 6.36  # lattice parameter in angstrom

NAME = "jongsu-king"
TAGLINE = "Analysis software for thin-film solar cells"

MODEL_XY = (1122, 134)
MODEL_CELL = 90  # px per lattice parameter
COMPASS_XY = (984, 224)
COMPASS_SIZE = 30
TILT = math.radians(17)
FRAMES = 90
TURN = 7.2  # seconds for the 90 degrees the flipbook covers; TURN / FRAMES must be exact to 0.01 s
START = math.radians(28)  # the first frame, turned so that no two axes of the compass overlap
SHADES = 9
CHAIN_XY = (764, 134)
CHAIN_SCALE = 11.4  # px per angstrom
CHAIN_FRAMES = 40
ROCK = math.radians(38)
P3HT = json.loads((Path(__file__).parent / "p3ht.json").read_text(encoding="utf-8"))
P3HT_PEAKS = (("100", 5.52), ("200", 11.12), ("010", 23.36))

LOOKS = {
    "dark": {
        "faces": ("#3b3f48", "#b9bfca"), "face_opacity": 0.84, "edge": "#d5dae2",
        "carbon": "#aab1bc", "film": "#07090d", "arc": "#e6edf3", "frame": "#9198a1",
        "axes": (("a", "#f0716b"), ("b", "#6cc17a"), ("c", "#79aee0")),
    },
    "light": {
        "faces": ("#5a5e69", "#d9dde4"), "face_opacity": 0.84, "edge": "#3a3d45",
        "carbon": "#4d515b", "film": "#ececea", "arc": "#1a1a1a", "frame": "#1f2328",
        "axes": (("a", "#c8322b"), ("b", "#2c8a3d"), ("c", "#1f5a9e")),
    },
}
# Highlight, body and shaded edge of each kind of ball.
BALLS = {"i": ("#e7b3ea", "#94259a", "#4f0d55"), "fa": ("#ffffff", "#b0b9e6", "#6d78ad"), "pb": ("#c9ccd4", "#575961", "#2b2c31"), "s": ("#fff3b0", "#e3b81a", "#8a6a00")}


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


def perovskite(two_theta, peaks):
    """Pseudo-Voigt peaks, the strongest 1 high."""
    v, fwhm = 0.0, 0.17
    for _, c, h in peaks:
        d = (two_theta - c) / (fwhm / 2)
        v += h * (0.5 / (1 + d * d) + 0.5 * math.exp(-math.log(2) * d * d))
    return v


def polymer(two_theta):
    """The P3HT pattern, linear between the calculated points."""
    start, step = P3HT["two_theta"]
    k = (two_theta - start) / step
    i = max(0, min(int(k), len(P3HT["intensity"]) - 2))
    a, b = P3HT["intensity"][i : i + 2]
    return a + (b - a) * (k - i)


def trace(pattern, base, height, seed):
    """Return [(x, y)] in px on a square root scale, with a low background and counting noise."""
    x0, _, x1, _ = PLOT
    rng = random.Random(seed)
    floor, out = 0.004, []
    for px in range(int(x0), int(x1) + 1):
        t = TWO_THETA[0] + (px - x0) / (x1 - x0) * (TWO_THETA[1] - TWO_THETA[0])
        v = pattern(t) + floor
        v += rng.gauss(0, 0.0006 + 0.006 * math.sqrt(v))
        out.append((px, base - (math.sqrt(max(v, 0)) - math.sqrt(floor)) * height))
    return out


def smooth_noise(rng, n, lo, hi):
    """Slowly varying grain statistics along a ring: real powder is never perfectly even."""
    raw = [rng.uniform(lo, hi) for _ in range(n)]
    return [(raw[i - 1] + raw[i] + raw[(i + 1) % n]) / 3 for i in range(n)]


def num(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def mix(a, b, k):
    pair = [[int(c[i : i + 2], 16) for i in (1, 3, 5)] for c in (a, b)]
    return "#" + "".join(f"{round(p + (q - p) * k):02x}" for p, q in zip(*pair))


def polyline(points):
    return "M" + "L".join(f"{num(round(x, 1))} {num(round(y, 1))}" for x, y in points)


def label(x, y, s, fill, size, anchor="start", extra=""):
    return f'<text x="{num(x)}" y="{num(y)}" fill="{fill}" font-size="{size}" text-anchor="{anchor}"{extra}>{subscripts(s, size)}</text>'


# The model ------------------------------------------------------------------------------

def turn(p, angle):
    """Turn p about the vertical axis and tip it towards the viewer."""
    x, y, z = p
    x, z = x * math.cos(angle) + z * math.sin(angle), -x * math.sin(angle) + z * math.cos(angle)
    return x, y * math.cos(TILT) - z * math.sin(TILT), y * math.sin(TILT) + z * math.cos(TILT)


def project(p, angle, centre=MODEL_XY, scale=MODEL_CELL):
    """turn() with mild perspective, in px."""
    x, y, z = turn(p, angle)
    k = 8 / (8 - z)
    return centre[0] + x * k * scale, centre[1] - y * k * scale, z


def octahedron(centre):
    axes = [tuple(0.5 * s if i == axis else 0 for i in range(3)) for axis in range(3) for s in (1, -1)]
    return centre, [tuple(c + d for c, d in zip(centre, a)) for a in axes]


def faces(centre, corners, angle, view=(MODEL_XY, MODEL_CELL)):
    """Yield (points, light from 0 to 1) for the faces of an octahedron that face the viewer."""
    base = turn(centre, angle)
    for trio in itertools.product((0, 1), (2, 3), (4, 5)):
        middle = tuple(sum(corners[i][k] for i in trio) / 3 for k in range(3))
        normal = [a - b for a, b in zip(turn(middle, angle), base)]
        size = math.sqrt(sum(n * n for n in normal))
        # With perspective the viewer sits 8 cells away on the z axis.
        to_viewer = [-turn(middle, angle)[0], -turn(middle, angle)[1], 8 - turn(middle, angle)[2]]
        if sum(n * v for n, v in zip(normal, to_viewer)) <= 0:
            continue
        lit = max(0.0, (-0.42 * normal[0] + 0.62 * normal[1] + 0.66 * normal[2]) / size)
        yield [project(corners[i], angle, *view)[:2] for i in trio], 0.1 + 0.9 * lit


def model_frame(angle):
    """SVG for the crystal at one angle, back to front."""
    def ball(p, radius, kind):
        x, y, z = project(p, angle)
        return z, f'<circle class="{kind}" cx="{num(round(x, 1))}" cy="{num(round(y, 1))}" r="{num(round(radius * 8 / (8 - z), 1))}"/>'

    items, iodine = [ball((0, 0, 0), 15, "fa")], set()
    for centre in itertools.product((-0.5, 0.5), repeat=3):
        centre, corners = octahedron(centre)
        depth = turn(centre, angle)[2]
        out = "".join(
            f'<path class="s{round(light * (SHADES - 1))}" d="{polyline(points)}z"/>' for points, light in faces(centre, corners, angle)
        )
        items.append((depth, out))
        iodine.update(corners)
    items += [ball(p, 7, "i") for p in iodine]
    return "".join(svg for _, svg in sorted(items, key=lambda item: item[0]))


def model(look):
    frames = "".join(
        f'<g class="f{" f0" if i == 0 else ""}" style="animation-delay:{num(i * TURN / FRAMES - TURN)}s">{model_frame(START + math.pi / 2 * i / FRAMES)}</g>'
        for i in range(FRAMES)
    )
    return f'<g class="model">{frames}</g>' + compass(look)


def chain_model():
    """The P3HT chain, rocking about the vertical axis. A frame shows on the way there and back."""
    middle = [(min(p[k] for p in P3HT["xyz"]) + max(p[k] for p in P3HT["xyz"])) / 2 for k in range(3)]
    atoms = [tuple((v - m) / 10 for v, m in zip(p, middle)) for p in P3HT["xyz"]]
    out = ""
    for i in range(CHAIN_FRAMES):
        angle = -ROCK * math.cos(math.pi * i / (CHAIN_FRAMES - 1))
        places = [project(p, angle, CHAIN_XY, CHAIN_SCALE * 10) for p in atoms]
        sticks = "".join(polyline([places[a][:2], places[b][:2]]) for a, b in P3HT["bonds"])
        carbon = "".join(f"M{num(round(x, 1))} {num(round(y, 1))}h.01" for (x, y, _), kind in zip(places, P3HT["symbols"]) if kind == "C")
        sulfur = "".join(f'<circle cx="{num(round(x, 1))}" cy="{num(round(y, 1))}" r="5.6"/>' for (x, y, _), kind in zip(places, P3HT["symbols"]) if kind == "S")
        out += f'<g class="k k{i}"><path class="sticks" d="{sticks}"/><path class="carbon" d="{carbon}"/>{sulfur}</g>'
    return f'<g class="chain">{out}</g>'


def chain_style(look):
    slots = 2 * CHAIN_FRAMES - 2
    at = lambda slot: f"{slot / slots * 100:.3f}%"
    style = f".chain path{{fill:none;stroke:{look['carbon']};stroke-linecap:round}}.sticks{{stroke-width:2.6}}.carbon{{stroke-width:6.4}}.chain circle{{fill:url(#s)}}"
    style += f".k{{visibility:hidden;animation:{num(TURN)}s step-end infinite}}"
    for i in range(CHAIN_FRAMES):
        turns = sorted({i, (slots - i) % slots})
        steps = "" if turns[0] == 0 else "0%{visibility:hidden}"
        for slot in turns:
            steps += f"{at(slot)}{{visibility:visible}}{at(slot + 1)}{{visibility:hidden}}"
        style += f".k{i}{{animation-name:k{i}}}@keyframes k{i}{{{steps}}}"
    return style + f"@media (prefers-reduced-motion:reduce){{.k{{animation:none}}.k{CHAIN_FRAMES // 4}{{visibility:visible}}}}"


def compass(look):
    """The crystal axes, turning with the model. They need the full circle, a quarter isn't enough."""
    out, steps, still = "", 72, ""
    for (name, color), p in zip(look["axes"], ((1, 0, 0), (0, 0, -1), (0, 1, 0))):
        ends = [project(p, START + math.pi * 2 * i / steps, COMPASS_XY, COMPASS_SIZE)[:2] for i in range(steps + 1)]
        names = [project(tuple(1.36 * c for c in p), START + math.pi * 2 * i / steps, COMPASS_XY, COMPASS_SIZE)[:2] for i in range(steps + 1)]

        def move(attribute, values):
            return f'<animate attributeName="{attribute}" dur="{num(TURN * 4)}s" repeatCount="indefinite" values="{";".join(num(round(v, 1)) for v in values)}"/>'

        def draw(animated):
            line = f'<line x1="{COMPASS_XY[0]}" y1="{COMPASS_XY[1]}" x2="{num(round(ends[0][0], 1))}" y2="{num(round(ends[0][1], 1))}" stroke="{color}" stroke-width="2.6" stroke-linecap="round">'
            word = f'<text x="{num(round(names[0][0], 1))}" y="{num(round(names[0][1] + 5, 1))}" fill="{color}" font-size="16" font-style="italic" text-anchor="middle">'
            if animated and name != "c":
                line += move("x2", [e[0] for e in ends]) + move("y2", [e[1] for e in ends])
                word += move("x", [e[0] for e in names]) + move("y", [e[1] + 5 for e in names])
            return f"{line}</line>{word}{name}</text>"

        out += draw(True)
        still += draw(False)
    return f'<g class="turning">{out}</g><g class="still">{still}</g>'


def model_style(look):
    shades = "".join(f".s{i}{{fill:{mix(*look['faces'], i / (SHADES - 1))}}}" for i in range(SHADES))
    return (
        f".model path{{fill-opacity:{look['face_opacity']};stroke:{look['edge']};stroke-opacity:.7;stroke-width:.9;stroke-linejoin:round}}"
        f"{shades}.i{{fill:url(#i)}}.fa{{fill:url(#fa)}}.still{{display:none}}"
        f".f{{visibility:hidden;animation:flip {num(TURN)}s step-end infinite}}"
        f"@keyframes flip{{0%{{visibility:visible}}{100 / FRAMES + 0.002:.4f}%,100%{{visibility:hidden}}}}"
        "@media (prefers-reduced-motion:reduce){.f{animation:none}.f0{visibility:visible}.turning{display:none}.still{display:inline}}"
    )


# The figure -----------------------------------------------------------------------------

def frame(theme, look):
    """A closed frame with ticks pointing inwards, the way these patterns are usually printed."""
    x0, y0, x1, y1 = PLOT
    ticks = ""
    for d in range(math.ceil(TWO_THETA[0]), math.ceil(TWO_THETA[1])):
        ticks += f"M{num(round(fx(d), 1))} {y1}v-{9 if d % 10 == 0 else 7 if d % 5 == 0 else 4}"
    rules = "".join(f"M{x0} {bottom}H{x1}" for _, bottom in STRIPS)
    out = f'<path d="M{x0} {STRIPS[0][0]}H{x1}V{y1}H{x0}z{rules}" fill="none" stroke="{look["frame"]}" stroke-width="1.4"/><path d="{ticks}" stroke="{look["frame"]}" stroke-width="1.2"/>'
    for d in range(10, int(TWO_THETA[1]) + 1, 10):
        out += label(fx(d), y1 + 22, str(d), theme["ink"], 17, "middle")
    out += label((x0 + x1) / 2, y1 + 45, "2θ (deg)", theme["ink"], 18, "middle")
    cy = (y0 + y1) / 2
    return out + label(x0 - 20, cy, "√Intensity (a.u.)", theme["ink"], 18, "middle", f' transform="rotate(-90 {x0 - 20} {num(cy)})"')


def arc(two_theta, strip):
    """Points of a Debye-Scherrer arc, bending the way it does on a cylindrical film.

    An arc leaves the equator by y^2 / (2 R tan 2-theta), so low angles curve hardest and
    high angles straighten out. R is shorter than the strip's 2-theta scale implies, which
    exaggerates the curve enough to read at this height.
    """
    (top, bottom), film_radius, steps = strip, 200, 24
    middle, bend = (top + bottom) / 2, 2 * film_radius * math.tan(math.radians(two_theta))
    ys = [top + (bottom - top) * i / steps for i in range(steps + 1)]
    return [(fx(two_theta) - (y - middle) ** 2 / bend, y) for y in ys]


def sharp_arcs(peaks, strip):
    """The perovskite's lines, grainy because the crystallites are few and large."""
    rng, out = random.Random(5), ""
    for _, c, h in peaks:
        points, strength = arc(c, strip), h ** 0.55
        out += f'<path d="{polyline(points[::2])}" stroke-width="8" opacity="{num(strength * 0.13)}"/>'
        for i, grain in enumerate(smooth_noise(rng, len(points) - 1, 0.4, 1.15)):
            out += f'<path d="{polyline(points[i : i + 2])}" stroke-width="3" opacity="{num(min(1, strength * grain))}"/>'
    return out


def broad_arcs(strip, step=0.14):
    """P3HT's, smooth and wide, drawn from the pattern itself."""
    out, width = "", step / (TWO_THETA[1] - TWO_THETA[0]) * (PLOT[2] - PLOT[0]) + 0.35
    for i in range(int(28 / step)):
        t = TWO_THETA[0] + (i + 0.5) * step
        strength = min(0.92, 0.95 * max(polymer(t), 0) ** 0.6)
        if strength > 0.015:
            out += f'<path d="{polyline(arc(t, strip)[::4])}" stroke-width="{num(width)}" opacity="{num(strength)}"/>'
    return out


def hero(mode):
    theme, look = THEMES[mode], LOOKS[mode]
    peaks = reflections()
    x0, y0, x1, y1 = PLOT
    top_y, bottom_y = STRIPS[0][0], STRIPS[-1][1]
    balls = "".join(
        f'<radialGradient id="{k}" cx=".36" cy=".32" r=".72"><stop offset="0" stop-color="{a}"/><stop offset=".45" stop-color="{b}"/><stop offset="1" stop-color="{c}"/></radialGradient>'
        for k, (a, b, c) in BALLS.items() if k != "pb"
    )
    clips = "".join(f'<clipPath id="film{i}"><rect x="{x0}" y="{a}" width="{x1 - x0}" height="{b - a}"/></clipPath>' for i, (a, b) in enumerate(STRIPS))
    out = f'<defs>{balls}{clips}<clipPath id="plot"><rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}"/></clipPath>'
    out += f'<linearGradient id="fog"><stop offset="0" stop-color="{look["arc"]}" stop-opacity=".22"/><stop offset=".3" stop-color="{look["arc"]}" stop-opacity=".05"/><stop offset="1" stop-color="{look["arc"]}" stop-opacity=".02"/></linearGradient></defs>'
    out += f'<rect width="{W}" height="{H}" fill="{theme["bg"]}"/>'

    out += label(x0 - 4, 132, NAME, theme["ink"], 76, extra=' font-weight="700" letter-spacing="-2"')
    out += label(x0, 176, TAGLINE, theme["sub"], 26)

    film = f'x="{x0}" y="{top_y}" width="{x1 - x0}" height="{bottom_y - top_y}"'
    out += f'<rect {film} fill="{look["film"]}"/><rect {film} fill="url(#fog)"/>'
    for i, lines in enumerate((sharp_arcs(peaks, STRIPS[0]), broad_arcs(STRIPS[1]))):
        out += f'<g clip-path="url(#film{i})" fill="none" stroke="{look["arc"]}">{lines}</g>'

    first = trace(lambda t: perovskite(t, peaks), BASES[0], HEIGHTS[0], 7)
    second = trace(polymer, BASES[1], HEIGHTS[1], 8)
    for points, color in ((first, theme["ink"]), (second, theme["accent"])):
        out += f'<path d="{polyline(points)}" fill="none" stroke="{color}" stroke-width="1.6" stroke-linejoin="round" clip-path="url(#plot)"/>'
    marks = "".join(f"M{num(round(fx(c), 1))} {BASES[0] + 5}v8" for _, c, _ in peaks)
    out += f'<path d="{marks}" stroke="{theme["sub"]}" stroke-width="1.6"/>'

    def name_peak(points, hkl, c, color):
        top = min(y for x, y in points if abs(x - fx(c)) < 5)
        words = "/".join(f"({part})" for part in hkl.split("/"))
        return label(fx(c), top - 7, words, color, 15, "middle")

    out += "".join(name_peak(first, hkl, c, theme["ink"]) for hkl, c, h in peaks if h > 0.05 and fx(c) < x1 - 24)
    out += "".join(name_peak(second, hkl, c, theme["accent"]) for hkl, c in P3HT_PEAKS)
    out += label(x1 - 12, BASES[1] - 48, "P3HT", theme["accent"], 18, "end", ' font-weight="600"')
    out += label(x1 - 12, BASES[1] - 27, "model crystallite, Cu Kα", theme["sub"], 15, "end")
    out += label(x0 + 12, BASES[0] - 60, "α-FAPbI_{3}", theme["ink"], 18, extra=' font-weight="600"')
    out += label(x0 + 12, BASES[0] - 39, f"Pm-3m, a = {CELL} Å", theme["sub"], 15)
    out += frame(theme, look) + chain_model() + model(look)
    out += label(CHAIN_XY[0], 270, "P3HT", theme["sub"], 18, "middle") + label(MODEL_XY[0], 270, "α-FAPbI_{3}", theme["sub"], 18, "middle")

    alt = f"{NAME}: {TAGLINE.lower()}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{alt}">'
        f"<style>text{{font-family:{FONT}}}{model_style(look)}{chain_style(look)}</style>{out}</svg>\n"
    )


def build_avatar(path, size=800):
    """One octahedron on white, drawn at three times the size and scaled down."""
    from PIL import Image, ImageDraw

    s = size * 3
    look, view, angle = LOOKS["light"], ((s / 2, s / 2), s * 0.7), math.radians(27)
    img = Image.new("RGB", (s, s), "#ffffff")
    rgb = lambda c: tuple(int(c[i : i + 2], 16) for i in (1, 3, 5))

    def ball(p, radius, kind):
        x, y, z = project(p, angle, *view)
        r = int(radius * 8 / (8 - z))
        shade = Image.new("RGB", (2 * r, 2 * r))
        px = shade.load()
        colors = [rgb(c) for c in BALLS[kind]]
        for j in range(2 * r):
            for i in range(2 * r):
                d = min(1.0, math.hypot(i / (2 * r) - 0.36, j / (2 * r) - 0.32) / 0.72)
                a, b, k = (colors[0], colors[1], d / 0.45) if d < 0.45 else (colors[1], colors[2], (d - 0.45) / 0.55)
                px[i, j] = tuple(round(a[n] + (b[n] - a[n]) * k) for n in range(3))
        mask = Image.new("L", (2 * r, 2 * r), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, 2 * r - 1, 2 * r - 1), fill=255)
        img.paste(shade, (round(x - r), round(y - r)), mask)

    centre, corners = octahedron((0, 0, 0))
    order = sorted(corners, key=lambda p: turn(p, angle)[2])
    for p in order[:3]:
        ball(p, s * 0.062, "i")
    ball(centre, s * 0.085, "pb")
    for points, light in faces(centre, corners, angle, view):
        layer = Image.new("L", (s, s), 0)
        ImageDraw.Draw(layer).polygon(points, fill=round(255 * 0.62))
        img.paste(rgb(mix(*look["faces"], light)), (0, 0), layer)
        ImageDraw.Draw(img).line(points + points[:1], fill=rgb(look["edge"]), width=round(s * 0.0045), joint="curve")
    for p in order[3:]:
        ball(p, s * 0.062, "i")
    img.resize((size, size), Image.LANCZOS).save(path, optimize=True)


def main(out, avatar=False):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for mode in THEMES:
        (out / f"hero-{mode}.svg").write_text(hero(mode), encoding="utf-8")
    if avatar:
        build_avatar(out / "avatar.png")
    for name, c, h in reflections():
        print(f"{name:>8}  2θ={c:6.2f}  I={h:5.3f}")


if __name__ == "__main__":
    main(sys.argv[1], "--avatar" in sys.argv[2:])
