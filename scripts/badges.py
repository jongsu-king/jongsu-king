"""Flat badges, the kind every README has, drawn here so no badge service has to answer.

Text is set to the width Verdana gives it, so a badge fits whichever font the viewer has.
"""
import re
from xml.sax.saxutils import escape

HEIGHT, SIZE, PAD = 20, 11, 6
COLORS = {
    "label": "#555555", "blue": "#007ec6", "green": "#4c8a00", "orcid": "#6c8f1b", "grey": "#7a7f87",
}
# Advance widths of Verdana in thousandths of an em.
WIDTHS = dict(zip("abcdefghijklmnopqrstuvwxyz", (
    601, 623, 521, 623, 596, 352, 623, 633, 274, 344, 592, 274, 973, 633, 607, 623, 623, 427, 521, 394, 633, 592, 818, 592, 592, 525)))
WIDTHS |= dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (
    684, 686, 698, 771, 632, 575, 775, 751, 421, 455, 693, 557, 843, 748, 787, 603, 787, 695, 684, 616, 732, 684, 989, 685, 615, 685)))
WIDTHS |= {c: 636 for c in "0123456789"} | {" ": 352, ".": 364, ",": 364, "-": 454, "/": 454, ":": 454, "|": 454, "+": 818, "#": 818}
LICENSE_NAMES = {"CC-BY-4.0": "CC BY 4.0", "CC0-1.0": "CC0 1.0"}


def license_name(spdx):
    return LICENSE_NAMES.get(spdx, spdx)


def slug(*parts):
    return re.sub(r"[^a-z0-9.]+", "-", "-".join(parts).lower()).strip("-")


def badge(segments, alt, dot=None):
    """Draw segments [(text, color name)]; dot puts a disc in that colour in front of the first."""
    x, back, front = 0.0, "", ""
    for i, (words, color) in enumerate(segments):
        lead = 13 if dot and i == 0 else 0
        length = sum(WIDTHS.get(ch, 640) for ch in words) * SIZE / 1000
        width = round(length + 2 * PAD + lead, 1)
        back += f'<path fill="{COLORS[color]}" d="M{x:.1f} 0h{width}v{HEIGHT}h-{width}z"/>'
        if lead:
            front += f'<circle cx="{x + PAD + 4:.1f}" cy="10" r="4" fill="{dot}" stroke="#fff" stroke-opacity=".6"/>'
        place = f'x="{x + PAD + lead:.1f}" textLength="{length:.1f}" lengthAdjust="spacingAndGlyphs"'
        front += f'<text {place} y="15" fill="#010101" fill-opacity=".3">{escape(words)}</text><text {place} y="14">{escape(words)}</text>'
        x += width
    width = round(x, 1)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{HEIGHT}" role="img" aria-label="{escape(alt)}">'
        '<linearGradient id="b" x2="0" y2="100%"><stop offset="0" stop-color="#bbb" stop-opacity=".1"/><stop offset="1" stop-opacity=".1"/></linearGradient>'
        f'<clipPath id="a"><rect width="{width}" height="{HEIGHT}" rx="3"/></clipPath>'
        f'<g clip-path="url(#a)">{back}<path fill="url(#b)" d="M0 0h{width}v{HEIGHT}H0z"/></g>'
        f'<g fill="#fff" font-family="Verdana,Geneva,\'DejaVu Sans\',sans-serif" font-size="{SIZE}">{front}</g></svg>\n'
    )
