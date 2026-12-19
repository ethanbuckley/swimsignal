"""Build the proposed SwimSignal swimmer mark (December 2026) as plain SVG files.

The mark is drawn by hand as three shapes (arm, wave, head). The wordmark is Figtree
(SIL Open Font License 1.1) at weight 750, turned into outlines so the files need no font.
Run from the repository root:  python3 assets/brand/proposed-2026-12/build.py
"""
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
FONT = ROOT / "src/dipcast/pages/fonts/Figtree-latin.woff2"

TEAL = "#036b61"    # sampled from the supplied design
ORANGE = "#fe782e"  # sampled from the supplied design
INK = "#00171a"     # the wordmark's near-black teal, sampled
WHITE = "#ffffff"

# The mark, in a 640 x 330 box.
ARM = ("M84,150 C79,147 78,141 84,137 C150,92 240,12 310,12 C348,14 382,85 422,130 "
       "C462,174 522,192 590,195 C525,214 382,199 300,172 L330,150 "
       "C345,125 322,86 285,86 C232,86 158,118 84,150 Z")
WAVE = ("M8,283 C3,281 3,276 8,272 C82,212 182,180 290,195 C380,207 440,232 502,230 "
        "C562,228 602,214 632,200 C604,256 532,318 420,318 C330,318 262,276 182,266 "
        "C112,257 52,272 8,283 Z")
HEAD = (494, 70, 55)
MARK_W, MARK_H = 640, 330


def mark(body, head, x=0.0, y=0.0, s=1.0):
    cx, cy, r = HEAD
    return (f'<g transform="translate({x:g} {y:g}) scale({s:g})">'
            f'<path fill="{body}" d="{ARM}"/><path fill="{body}" d="{WAVE}"/>'
            f'<circle fill="{head}" cx="{cx}" cy="{cy}" r="{r}"/></g>')


def wordmark_path(text="SwimSignal", weight=750):
    """Return (svg path d, advance width, cap height) in font units, y pointing down."""
    font = TTFont(FONT)
    font = instantiateVariableFont(font, {"wght": weight})
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    hmtx = font["hmtx"]
    kern = {}
    # Figtree carries kerning in GPOS; the pairs in this word are small, so plain advances
    # are used and the spacing is checked by eye in the preview.
    pen = SVGPathPen(gs)
    x = 0
    for ch in text:
        g = cmap[ord(ch)]
        tp = TransformPen(pen, (1, 0, 0, -1, x, 0))
        gs[g].draw(tp)
        x += hmtx[g][0] + kern.get(ch, 0)
    cap = font["OS/2"].sCapHeight
    return pen.getCommands(), x, cap


def svg(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" '
            f'width="{w:g}" height="{h:g}" role="img" aria-label="{title}">'
            f'<title>{title}</title>{body}</svg>\n')


def main():
    d, adv, cap = wordmark_path()
    # Lockup proportions taken from the supplied design: cap height about 0.41 of the
    # mark's height, a gap of 0.13 of it, the baseline 0.70 of the way down the mark.
    mh = MARK_H
    ws = 0.41 * mh / cap
    gap = 0.13 * mh
    pad = 24
    word_x = pad + MARK_W + gap
    base_y = pad + 0.70 * mh
    W = word_x + adv * ws + pad
    H = pad * 2 + mh

    def lockup(body, head, ink, title, bg=None):
        back = f'<rect width="{W:g}" height="{H:g}" fill="{bg}"/>' if bg else ""
        word = (f'<path fill="{ink}" transform="translate({word_x:.1f} {base_y:.1f}) '
                f'scale({ws:.5f})" d="{d}"/>')
        return svg(W, H, back + mark(body, head, pad, pad) + word, title)

    files = {
        "swimsignal-lockup.svg": lockup(TEAL, ORANGE, INK, "SwimSignal"),
        "swimsignal-lockup-reversed.svg": lockup(WHITE, ORANGE, WHITE, "SwimSignal", bg=TEAL),
        "swimsignal-lockup-mono-ink.svg": lockup(INK, INK, INK, "SwimSignal"),
        "swimsignal-lockup-mono-white.svg": lockup(WHITE, WHITE, WHITE, "SwimSignal", bg=INK),
        "swimsignal-mark.svg": svg(MARK_W, MARK_H, mark(TEAL, ORANGE), "SwimSignal"),
        "swimsignal-mark-mono-ink.svg": svg(MARK_W, MARK_H, mark(INK, INK), "SwimSignal"),
        "swimsignal-mark-mono-white.svg": svg(MARK_W, MARK_H, mark(WHITE, WHITE), "SwimSignal"),
    }

    # App icon, 512 square. Full bleed so iOS and Android round it themselves; the mark sits
    # inside the central circle of radius 205 that Android keeps for maskable icons
    # (mark half-diagonal at this scale: about 186).
    s = 330 / MARK_W
    ix, iy = 256 - MARK_W * s / 2, 256 - MARK_H * s / 2 + 6
    icon_body = f'<rect width="512" height="512" fill="{TEAL}"/>' + mark(WHITE, ORANGE, ix, iy, s)
    files["swimsignal-app-icon.svg"] = svg(512, 512, icon_body, "SwimSignal")
    # Rounded preview of the same icon, for documents and the store listing mock.
    files["swimsignal-app-icon-rounded.svg"] = svg(
        512, 512,
        f'<clipPath id="r"><rect width="512" height="512" rx="112"/></clipPath>'
        f'<g clip-path="url(#r)">{icon_body}</g>', "SwimSignal")

    # Favicon: same drawing, mark larger in the square so the gap between arm and wave
    # survives at 32 px. At 16 px the same drawing is used with a larger head, so the orange
    # dot still reads; the arm and wave merge into one white stroke there (see the preview).
    fs = 30 / MARK_W
    fx, fy = 16 - MARK_W * fs / 2, 16 - MARK_H * fs / 2 + 0.5
    files["favicon-32.svg"] = svg(
        32, 32, f'<rect width="32" height="32" rx="7" fill="{TEAL}"/>' + mark(WHITE, ORANGE, fx, fy, fs),
        "SwimSignal")
    files["favicon-16.svg"] = svg(
        16, 16,
        f'<rect width="16" height="16" rx="3.5" fill="{TEAL}"/>'
        f'<g transform="translate(0.6 2.6) scale({15 / MARK_W:g})">'
        f'<path fill="{WHITE}" d="{ARM}"/><path fill="{WHITE}" d="{WAVE}"/>'
        f'<circle fill="{ORANGE}" cx="{HEAD[0]}" cy="{HEAD[1] - 6}" r="{HEAD[2] + 22}"/></g>',
        "SwimSignal")

    for name, text in files.items():
        (OUT / name).write_text(text)
        print(name, len(text.encode()), "bytes")


if __name__ == "__main__":
    main()
