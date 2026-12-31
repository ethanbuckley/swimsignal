"""The design system's tokens live in page.css for the prose pages and in preview.css for the swimmer pages: one look
(docs/DESIGN.md, "The app look", 8 December 2026), checked here value by value. The older app at classic/
(index.html) holds the same token names with the values it had before that day. These checks catch the sets
drifting apart, and the rules a token stands for being bypassed in a rule."""

import base64
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "src" / "dipcast" / "site" / "index.html"
CSS = ROOT / "src" / "dipcast" / "pages" / "page.css"
PREVIEW = ROOT / "src" / "dipcast" / "site" / "preview" / "preview.css"
# What makes the look: the typeface, the page, the ink, the teal, the bar, the levels and the corners.
LOOK = ("--font-text", "--font-display", "--bg", "--card", "--ink", "--muted", "--line", "--hair", "--hover", "--active", "--brand", "--brand-deep",
        "--link", "--focus", "--bar", "--bar-ink", "--bar-hover", "--low", "--moderate", "--high", "--veryhigh", "--unknown", "--clear",
        "--k-low", "--k-moderate", "--k-high", "--k-veryhigh", "--k-clear", "--radius", "--radius-mark", "--radius-ring", "--on-fill",
        "--fs-meta", "--fs-note", "--fs-body", "--fs-head")
STATIC = CSS.parent
# The app's own layout and its SVG filter, which only index.html has.
APP_ONLY = {"--header-h", "--nav-h"}


def styles(path: Path) -> str:
    """Every <style> block of a page, joined."""
    return "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", path.read_text(), flags=re.DOTALL))


def app_css() -> str:
    return styles(APP)


def parts(value: str) -> list[str]:
    """A value's space-separated parts, with anything in brackets kept whole."""
    out, depth, cur = [], 0, ""
    for c in value:
        depth += (c == "(") - (c == ")")
        if c.isspace() and depth == 0:
            if cur:
                out.append(cur)
            cur = ""
        else:
            cur += c
    return out + ([cur] if cur else [])


RADIUS_OK = re.compile(r"0|50%|999px|inherit|var\(--radius(-mark|-ring)?\)|calc\([^;]*var\(--radius(-mark|-ring)?\)[^;]*\)")
# Properties that take a colour, for the named-colour check (a word like "teal" may be a font name elsewhere).
COLOUR_PROPS = re.compile(r"(-webkit-)?(color|background(-color)?|border(-(top|right|bottom|left|block|inline)(-(start|end))?)?(-color)?|outline(-color)?|fill|stroke|"
                          r"box-shadow|text-shadow|text-decoration(-color)?|caret-color|accent-color|column-rule(-color)?)")
NAMED = re.compile(r"\b(white|black|red|green|blue|gr[ae]y|silver|orange|yellow|purple|navy|teal|maroon|olive|lime|aqua|fuchsia|pink|brown|gold|beige|ivory|tan)\b", re.IGNORECASE)


def tokens(css: str) -> dict[tuple[str, str], str]:
    """Every `--name: value` declared in a :root rule, keyed by (the @media it sits in, or "", name),
    with the value's spacing normalised. A small scanner: comments out, quoted strings skipped,
    each block's prelude kept on a stack."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    out, stack, buf, i = {}, [], "", 0
    while i < len(css):
        c = css[i]
        if c in "\"'":
            j = css.index(c, i + 1)
            buf += css[i: j + 1]
            i = j + 1
            continue
        if c == "{":
            stack.append(buf.strip())
            buf = ""
        elif c == "}":
            if stack and stack[-1] == ":root":
                media = next((p for p in reversed(stack[:-1]) if p.startswith("@media")), "")
                for name, value in re.findall(r"(--[\w-]+)\s*:\s*([^;]+)", buf):
                    out[(re.sub(r"\s+", " ", media), name)] = norm(value)
            stack.pop()
            buf = ""
        else:
            buf += c
        i += 1
    return out


def norm(value: str) -> str:
    v = re.sub(r"\s+", " ", value.strip())
    v = re.sub(r"\s*,\s*", ",", v)
    return re.sub(r"#[0-9a-fA-F]{3,6}\b", lambda m: m.group().lower(), v)


def rules(css: str) -> str:
    """The stylesheet without its comments and its :root token blocks (and :root.dark, the embed's dark palette, which
    a site that shows the card may choose: docs/DESIGN.md, "The widget and its page")."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    return re.sub(r":root(?:\.dark)?\s*\{[^}]*\}", "", css)


def test_the_prose_pages_and_the_swimmer_pages_share_one_look():
    prose, swim = tokens(CSS.read_text()), tokens(PREVIEW.read_text())
    # Waterline's own values (21 December 2026) are over preview.css's, in its first rule, "the bank".
    bank = re.sub(r"/\*.*?\*/", "", (PREVIEW.parent / "waterline.css").read_text(), flags=re.DOTALL).split("{", 1)[1].split("}", 1)[0]
    swim |= {("", n): norm(v) for n, v in re.findall(r"(--[\w-]+)\s*:\s*([^;]+)", bank)}
    for name in LOOK:
        assert prose[("", name)] == swim[("", name)], (name, prose[("", name)], swim[("", name)])
    assert '"Figtree"' in prose[("", "--font-text")] and "Source S" not in CSS.read_text()


def test_the_older_app_keeps_the_same_token_names():
    app, prose = tokens(app_css()), tokens(CSS.read_text())
    assert app and prose
    names = lambda t: {k for k in t if k[1] not in APP_ONLY}
    assert names(app) == names(prose), ("only in index.html", sorted(names(app) - names(prose)),
                                        "only in page.css", sorted(names(prose) - names(app)))
    # "30 on phones", at one step in both. The prose pages give it in rem, so it grows with the browser's text size.
    assert app[("@media (max-width: 800px)", "--fs-title")] == "30px"
    assert prose[("@media (max-width: 800px)", "--fs-title")] == "1.875rem"


def test_rules_use_the_tokens():
    sheets = {"index.html": app_css(), "page.css": CSS.read_text(), "verification.html": styles(STATIC / "verification.html"),
              "embed.html": styles(APP.parent / "embed.html"), "organisers.html": styles(APP.parent / "organisers.html"), "widget.html": styles(APP.parent / "widget.html"),
              "sign.html": styles(APP.parent / "sign.html"), "sites.html": styles(APP.parent / "sites.html"),
              "record.html": styles(APP.parent / "record.html"),
              "event.html": styles(APP.parent / "event.html"),
              "methods.html": styles(STATIC / "methods.html"),
              "samples.html": styles(APP.parent / "samples.html"),
              "profile.html": styles(APP.parent / "profile.html"), "durations.html": styles(APP.parent / "durations.html"),
              "sampling-planner.html": styles(APP.parent / "sampling-planner.html"),
              "clubs.html": styles(STATIC / "clubs.html"), "partners.html": styles(STATIC / "partners.html"),
              "research.html": styles(STATIC / "research.html"), "data.html": styles(STATIC / "data.html")}
    # The six prose pages on the wide frame keep their page-only rules in their own <style> (5 Dec 2026).
    sheets |= {f"{p}.html": styles(STATIC / f"{p}.html") for p in ("coverage", "testing", "feedback", "support", "terms", "privacy")}
    for name, css in sheets.items():
        body = rules(css)
        # One radius (and the mark's and a link's focus ring, as tokens); circles and round badges.
        # The shorthand and the longhands (border-top-left-radius, border-start-end-radius...).
        for value in re.findall(r"border(?:-(?:top|bottom|start|end)-(?:left|right|start|end))?-radius\s*:\s*([^;}]+)", body):
            assert all(RADIUS_OK.fullmatch(p) for p in parts(value.replace("!important", ""))), (name, value)
        # Six sizes: no font size written as a number.
        assert not re.search(r"font-size\s*:\s*[\d.]+(px|rem|em)", body), name
        assert not re.search(r"\bfont\s*:\s*(?:[a-z]+\s+|\d{3}\s+)*[\d.]+(px|rem|em)\b", body), name   # the size, not the line height
        # No colour written in a rule: a mask's black is its alpha, not a colour; url(#id) names an
        # SVG element, and rgba(0,0,0,0) is "transparent".
        for decl in re.findall(r"[\w-]+\s*:[^;{}]*", body):
            prop = decl.split(":")[0].strip()
            if prop in {"mask", "-webkit-mask"}:
                continue
            v = re.sub(r"url\(\s*['\"]?#[^)]*\)", "", decl)
            v = re.sub(r"rgba\(\s*0\s*,\s*0\s*,\s*0\s*,\s*0\s*\)", "", v)
            assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\b(rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(", v), (name, decl)
            if COLOUR_PROPS.fullmatch(prop):
                assert not NAMED.search(v.split(":", 1)[1]), (name, decl)


def test_the_mark_is_the_icons_teal_and_the_browser_bar_the_pages_colour():
    teal = re.search(r'<rect width="512" height="512" fill="(#[0-9A-Fa-f]{6})"/>', (ROOT / "src/dipcast/site/icons/icon.svg").read_text()).group(1).lower()
    # The header is glass over the page, so the browser's own bar takes the page's colour; the older app keeps its slate.
    page, slate = tokens(CSS.read_text())[("", "--bg")], tokens(app_css())[("", "--bar")]
    pages = [APP, ROOT / "scripts" / "build_site.py", *sorted(STATIC.glob("*.html"))]
    for p in pages:
        s = p.read_text()
        fills = re.findall(r'<rect width="512" height="512" fill="(#[0-9A-Fa-f]{6})"/>', s)
        assert fills and {f.lower() for f in fills} == {teal}, (p.name, fills)
        for colour in re.findall(r'<meta name="theme-color" content="([^"]+)"', s):
            assert colour.lower() == (slate if p == APP else page), (p.name, colour)


def test_the_map_library_is_served_from_the_site_and_matches_its_pinned_hashes():
    page = APP.read_text()
    assert "unpkg.com" not in page and "unpkg.com" not in (ROOT / "src/dipcast/site/sw.js").read_text()
    vendor = ROOT / "src" / "dipcast" / "site" / "vendor" / "leaflet"
    for f in ("leaflet.css", "leaflet.js"):
        m = re.search(rf'(?:href|src)="vendor/leaflet/{f}" integrity="(sha256-[^"]+)"', page)
        assert m, f
        digest = "sha256-" + base64.b64encode(hashlib.sha256((vendor / f).read_bytes()).digest()).decode()
        assert m.group(1) == digest, f
    for img in re.findall(r"url\((images/[^)]+)\)", (vendor / "leaflet.css").read_text()):
        assert (vendor / img).exists(), img
    assert "BSD 2-Clause" in (vendor / "LICENSE").read_text() and "1.9.4" in (vendor / "VERSION.txt").read_text()
