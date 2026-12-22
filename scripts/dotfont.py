"""A 5x7 dot-matrix typeface drawn as SVG paths, for the hero, the board and the headings.

A run of text is one path: every lit dot is a zero-length line with a round cap, so the dot
size is just the stroke width and a glow is the same path again with a wider stroke. That is
far smaller than a circle per dot, and needs no blur filter while things are moving.
"""

# Five columns per glyph, least significant bit at the top.
COLUMNS = {
    " ": "0000000000", "!": "00005F0000", "#": "147F147F14", "%": "2313086462", "&": "3649562050", "'": "0008070300",
    "(": "001C224100", ")": "0041221C00", "+": "08083E0808", ",": "0000503000", "-": "0808080808", ".": "0000606000",
    "/": "2010080402", ":": "0000360000", "0": "3E5149453E", "1": "00427F4000", "2": "4261514946", "3": "2141454B31",
    "4": "1814127F10", "5": "2745454539", "6": "3C4A494930", "7": "0171090503", "8": "3649494936", "9": "064949291E",
    "A": "7E1111117E", "B": "7F49494936", "C": "3E41414122", "D": "7F4141221C", "E": "7F49494941", "F": "7F09090901",
    "G": "3E4149497A", "H": "7F0808087F", "I": "00417F4100", "J": "2040413F01", "K": "7F08142241", "L": "7F40404040",
    "M": "7F020C027F", "N": "7F0408107F", "O": "3E4141413E", "P": "7F09090906", "Q": "3E4151215E", "R": "7F09192946",
    "S": "4649494931", "T": "01017F0101", "U": "3F4040403F", "V": "1F2040201F", "W": "3F4038403F", "X": "6314081463",
    "Y": "0708700807", "Z": "6151494543", "·": "0000080000", "*": "0008080800", "?": "0201510906",
}
ADVANCE = 6  # columns from one glyph to the next


def columns(s):
    """Width of s in dots, without the gap after the last glyph."""
    return len(s) * ADVANCE - 1


def cells(s):
    """Yield (column, row, lit) for every dot position of s."""
    for i, ch in enumerate(s.upper()):
        glyph = bytes.fromhex(COLUMNS.get(ch, COLUMNS["?"]))
        for c, bits in enumerate(glyph):
            for r in range(7):
                yield i * ADVANCE + c, r, bool(bits >> r & 1)


def num(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def dots(s, x, y, pitch, lit=True):
    """Path data for the lit (or the unlit) dots of s, with the top left dot centred on x, y."""
    return "".join(f"M{num(x + c * pitch)} {num(y + r * pitch)}h.01" for c, r, on in cells(s) if on == lit)
