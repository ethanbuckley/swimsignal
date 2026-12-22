"""Build the SwimSignal swimmer mark (approved by Ethan, 19 December 2026) as plain SVG files,
and with --site the site's icons and share card from them.

The mark is drawn by hand as three shapes (arm, wave, head). The wordmark is Figtree
(SIL Open Font License 1.1) at weight 750, turned into outlines so the files need no font.
Run from the repository root:  python3 assets/brand/swimmer-2026-12/build.py [--site]
--site needs Google Chrome (headless) and Pillow; it writes src/dipcast/site/icons/icon.svg,
icon-192.png, icon-512.png, apple-touch-icon.png and share.jpg, and this folder's png/ renders.
"""
import base64
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
FONT = ROOT / "src/dipcast/pages/fonts/Figtree-latin.woff2"

TEAL = "#0f5a61"    # brand teal, DESIGN.md "Colour" (Ethan, 19 Dec 2026)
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
    # The browser tab icon (icons/icon.svg): full bleed like the app icon, but the mark fills
    # 86% of the width so it still reads at 16 and 32 px. Home-screen icons keep the
    # maskable-safe app icon above.
    ts = 440 / MARK_W
    tab = svg(512, 512, f'<rect width="512" height="512" fill="{TEAL}"/>'
              + mark(WHITE, ORANGE, 256 - MARK_W * ts / 2, 256 - MARK_H * ts / 2 + 8, ts), "SwimSignal")
    (OUT / "swimsignal-tab-icon.svg").write_text(tab)
    if "--site" in sys.argv:
        site(tab)


CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
ICONS = ROOT / "src/dipcast/site/icons"


def shoot(html: str, w: int, h: int, out: Path, transparent=False):
    with tempfile.TemporaryDirectory() as t:
        page = Path(t) / "p.html"
        page.write_text(html)
        args = [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                f"--window-size={w},{h}", f"--screenshot={out}", page.as_uri()]
        if transparent:
            args.insert(4, "--default-background-color=00000000")
        subprocess.run(args, check=True, capture_output=True)


def img(src: Path, w: int, h: int) -> str:
    return (f'<html><body style="margin:0"><img src="{src.as_uri()}" width="{w}" height="{h}" '
            f'style="display:block"></body></html>')


def site(icon_svg: str):
    from PIL import Image

    (ICONS / "icon.svg").write_text(icon_svg)
    # Home-screen and manifest icons: RGB with no alpha (iOS paints transparency black).
    for name, n in (("icon-512.png", 512), ("icon-192.png", 192), ("apple-touch-icon.png", 180)):
        out = ICONS / name
        shoot(img(OUT / "swimsignal-app-icon.svg", n, n), n, n, out)
        Image.open(out).convert("RGB").save(out, optimize=True)
    # The link-preview card, 1200 x 630: our own lake photograph (share-photo.jpg), darkened on the
    # left, with the lockup, the headline and one line on how the forecast works, in Figtree.
    font = (ROOT / "src/dipcast/pages/fonts/Figtree-latin.woff2").as_uri()
    # The reversed lockup without its teal panel, to sit on the photograph.
    lockup = re.sub(r"<rect [^>]*/>", "", (OUT / "swimsignal-lockup-reversed.svg").read_text(), count=1)
    lockup = "data:image/svg+xml;base64," + base64.b64encode(lockup.encode()).decode()
    card = f'''<html><head><style>@font-face{{font-family:F;src:url({font}) format("woff2");font-weight:300 900}}
body{{margin:0;width:1200px;height:630px;overflow:hidden;font-family:F;color:#fff;position:relative}}
h1,p,img,div{{margin:0;position:absolute}}
h1{{left:66px;top:142px;font-size:96px;line-height:1.02;font-weight:850}}
p{{left:68px;top:462px;font-size:36px;line-height:1.28;font-weight:500}}</style></head>
<body><img src="{(OUT / "share-photo.jpg").as_uri()}" width="1200" height="630">
<div style="left:0;top:0;width:1200px;height:630px;background:linear-gradient(90deg,rgba(3,32,42,.93) 0%,rgba(3,32,42,.76) 52%,rgba(3,32,42,0) 84%)"></div>
<img src="{lockup}" width="340" style="left:52px;top:47px">
<h1>Your wild<br>swimming<br>companion</h1>
<p>Machine learning forecasts sewage spills<br>five days ahead and traces them<br>down the river</p></body></html>'''
    # A JPEG, so a photograph stays small enough for the apps that skip a large preview.
    out = ICONS / "share.jpg"
    with tempfile.TemporaryDirectory() as t:
        shot = Path(t) / "share.png"
        shoot(card, 1200, 630, shot)
        Image.open(shot).convert("RGB").save(out, quality=88, optimize=True, progressive=True)
    # This folder's renders.
    png = OUT / "png"
    png.mkdir(exist_ok=True)
    for name, w, h in (("swimsignal-mark", 640, 330), ("swimsignal-mark-mono-ink", 640, 330),
                       ("favicon-32", 32, 32), ("favicon-16", 16, 16)):
        shoot(img(OUT / f"{name}.svg", w, h), w, h, png / f"{name}.png", transparent=True)
    for name in ("swimsignal-lockup", "swimsignal-lockup-reversed", "swimsignal-lockup-mono-ink"):
        shoot(img(OUT / f"{name}.svg", 1200, 255), 1200, 255, png / f"{name}.png", transparent=True)
    for name, n in (("swimsignal-app-icon-512", 512), ("swimsignal-app-icon-192", 192),
                    ("swimsignal-apple-touch-icon-180", 180)):
        shoot(img(OUT / "swimsignal-app-icon.svg", n, n), n, n, png / f"{name}.png")
    shoot((OUT / "preview.html").read_text().replace('src="', f'src="{OUT.as_uri()}/').replace(
        "url(../../../", f"url({ROOT.as_uri()}/"), 1440, 1700, png / "preview-1440.png")
    shoot((OUT / "preview.html").read_text().replace('src="', f'src="{OUT.as_uri()}/').replace(
        "url(../../../", f"url({ROOT.as_uri()}/"), 375, 3000, png / "preview-375.png")
    print("site icons, share.jpg and png/ renders written")


if __name__ == "__main__":
    main()
