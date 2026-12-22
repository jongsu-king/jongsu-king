"""Badges in the two looks of the hero, drawn here so no badge service has to answer.

A badge is a row of segments. Every segment sets its text to a fixed length, so it fits
whichever monospace font the viewer has.
"""
import re
from xml.sax.saxutils import escape

FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace"
HEIGHT, SIZE, CHAR, PAD = 22, 11, 6.6, 8

# name: (background, text)
COLORS = {
    "dark": {
        "edge": "#4a3f22", "label": ("#17140c", "#c79a45"), "doi": ("#ffb000", "#1a1300"), "id": ("#a6ce39", "#141a04"),
        "permissive": ("#1f6f43", "#e9fff2"), "cc": ("#2b5fa8", "#eef5ff"), "other": ("#4b4f57", "#f0f2f5"),
        "version": ("#7a4a00", "#ffe9b0"), "plain": ("#262116", "#e6d3a3"),
    },
    "light": {
        "edge": "#d9c3ad", "label": ("#f8f3e7", "#5b5048"), "doi": ("#cf2f0e", "#ffffff"), "id": ("#a6ce39", "#141a04"),
        "permissive": ("#1a7f4b", "#ffffff"), "cc": ("#2459a6", "#ffffff"), "other": ("#59636e", "#ffffff"),
        "version": ("#202c60", "#ffffff"), "plain": ("#eee4d3", "#33302c"),
    },
}
LICENSE_NAMES = {"CC-BY-4.0": "CC BY 4.0", "CC0-1.0": "CC0 1.0"}


def license_name(spdx):
    return LICENSE_NAMES.get(spdx, spdx)


def license_kind(spdx):
    if spdx.startswith("CC"):
        return "cc"
    return "permissive" if spdx in ("MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC") else "other"


def slug(*parts):
    return re.sub(r"[^a-z0-9.]+", "-", "-".join(parts).lower()).strip("-")


# Drawn in a 10 by 10 box.
ICONS = {
    "star": "M5 .2l1.5 3.2 3.5.4-2.6 2.4.7 3.5L5 8 1.9 9.7l.7-3.5L0 3.8l3.5-.4z",
    "download": "M4 0h2v4.4h2.4L5 7.8 1.6 4.4H4zM.8 8.4h8.4v1.5H.8z",
}


def badge(mode, segments, alt, dot=None, icon=None):
    """Draw segments [(text, color name)], with a coloured lamp or an icon in front of the first."""
    colors = COLORS[mode]
    x, back, front = 0.0, "", ""
    for i, (words, kind) in enumerate(segments):
        fill, ink = colors[kind]
        lamp = 14 if (dot or icon) and i == 0 else 0
        length = len(words) * CHAR
        width = length + 2 * PAD + lamp
        back += f'<rect x="{x:.1f}" width="{width + 0.5:.1f}" height="{HEIGHT}" fill="{fill}"/>'
        if lamp and icon:
            front += f'<path transform="translate({x + PAD - 1:.1f} 6)" d="{ICONS[icon]}" fill="{ink}"/>'
        elif lamp:
            front += f'<circle cx="{x + PAD + 4:.1f}" cy="11" r="4" fill="{dot}" stroke="{ink}" stroke-opacity=".45"/>'
        weight = 400 if kind in ("label", "plain") else 700
        front += (
            f'<text x="{x + PAD + lamp:.1f}" y="15" fill="{ink}" font-weight="{weight}" textLength="{length:.1f}" '
            f'lengthAdjust="spacingAndGlyphs">{escape(words)}</text>'
        )
        x += width
    width = round(x, 1)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{HEIGHT}" viewBox="0 0 {width} {HEIGHT}" role="img" aria-label="{escape(alt)}">'
        f'<clipPath id="c"><rect width="{width}" height="{HEIGHT}" rx="5"/></clipPath><g clip-path="url(#c)">{back}</g>'
        f'<rect x=".5" y=".5" width="{width - 1:.1f}" height="{HEIGHT - 1}" rx="4.5" fill="none" stroke="{colors["edge"]}"/>'
        f'<g font-family="{FONT}" font-size="{SIZE}" xml:space="preserve">{front}</g></svg>\n'
    )
