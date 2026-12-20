"""Check the links on SwimSignal's pages: every internal link and #anchor, and each external link once.

    python scripts/check_links.py https://swimsignal.co.uk            # the live site, a sample of every page type
    python scripts/check_links.py http://localhost:8766 --per-type 0  # a local build, every page in the sitemap
    python scripts/check_links.py https://swimsignal.co.uk --no-external --out links.json

Pages come from the site's sitemap.xml: every page whose first path part is unique (About, Privacy, Lab...) and
`--per-type` pages, evenly spaced, from each directory of many (spot/, water/, river/, overflow/, lab/). Links are
read from the page as served, so a link only app.js draws is not seen here (tests/site_support.test.cjs and the
browser checks cover those).

Each failure is put in one class, so a website that turns away scripts is not reported as a broken link:

- broken: 404 or 410, a name that does not resolve, or an #anchor the target page lacks;
- error: any other 4xx or 5xx;
- blocked: 401, 403, 405, 429 or 999 (sites that refuse automated requests; open in a browser to be sure);
- network: a timeout or a connection reset (try again later).

External sites are asked one at a time per host, at most once a second, with GET (some refuse HEAD): one address
per host and path, and at most PER_HOST paths a host. Exit status 1 if any internal link is broken, else 0: an external site's state is reported, not
failed on, since the build cannot fix another website.
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import html.parser
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (compatible; SwimSignal link check; +https://swimsignal.co.uk/about)"
BLOCKED = {401, 403, 405, 429, 999}
PER_HOST = 25
SKIP_SCHEMES = ("mailto:", "tel:", "javascript:", "data:", "sms:", "geo:")


class Links(html.parser.HTMLParser):
    """The links (a, area, link, img, script, source, iframe) and the ids (id=, a name=) of one page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []   # (tag, url)
        self.ids: set[str] = set()
        self.base: str | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("name"):
            self.ids.add(a["name"])
        if tag == "base" and a.get("href"):
            self.base = a["href"]
        if tag in ("a", "area", "link") and a.get("href"):
            if tag == "link" and (a.get("rel") or "") in ("preconnect", "dns-prefetch"):
                return
            self.links.append((tag, a["href"]))
        if tag in ("img", "script", "source", "iframe", "audio", "video") and a.get("src"):
            self.links.append((tag, a["src"]))
        if tag in ("img", "source") and a.get("srcset"):
            for part in a["srcset"].split(","):
                if part.strip():
                    self.links.append((tag, part.strip().split()[0]))


def parse(text: str) -> Links:
    p = Links()
    p.feed(text)
    return p


def classify(status: int | None, error: str | None = None) -> str:
    """ok, broken, blocked, error or network, for one response (status None: no response, see error)."""
    if status is None:
        return "broken" if error and ("Name or service not known" in error or "nodename nor servname" in error
                                      or "getaddrinfo" in error or "No address" in error) else "network"
    if 200 <= status < 400:
        return "ok"
    if status in (404, 410):
        return "broken"
    if status in BLOCKED:
        return "blocked"
    return "error"


def sample(urls: list[str], base: str, per_type: int) -> list[str]:
    """Every page alone at its first path part, and per_type evenly spaced pages of each directory of many
    (0: every page)."""
    groups: dict[str, list[str]] = collections.defaultdict(list)
    for u in urls:
        path = urllib.parse.urlsplit(u).path.lstrip("/")
        groups[path.split("/")[0] if "/" in path else path].append(u)
    out = []
    for _, us in sorted(groups.items()):
        if per_type <= 0 or len(us) <= per_type:
            out += us
        else:
            step = len(us) / per_type
            out += [us[int(i * step)] for i in range(per_type)]
    return out


class Fetcher:
    """GET with one UA, a cache per address, and at most one request a second to each outside host."""

    def __init__(self, own_host: str, timeout: float = 20) -> None:
        self.own, self.timeout = own_host, timeout
        self.cache: dict[str, tuple[int | None, str | None, str, str]] = {}
        self.locks: dict[str, threading.Lock] = collections.defaultdict(threading.Lock)
        self.last: dict[str, float] = {}

    def get(self, url: str, want_body: bool = False) -> tuple[int | None, str | None, str, str]:
        """(status, error, final url, body if want_body and HTML)."""
        if url in self.cache:
            return self.cache[url]
        host = urllib.parse.urlsplit(url).netloc
        with self.locks[host]:
            if url in self.cache:
                return self.cache[url]
            if host != self.own:
                wait = 1.0 - (time.monotonic() - self.last.get(host, 0))
                if wait > 0:
                    time.sleep(wait)
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*;q=0.8"})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    ctype = r.headers.get("Content-Type", "")
                    body = r.read().decode("utf-8", "replace") if want_body and "html" in ctype else ""
                    res = (r.status, None, r.geturl(), body)
            except urllib.error.HTTPError as e:
                res = (e.code, None, url, "")
            except Exception as e:  # noqa: BLE001 - every failure is classified, none stops the run
                res = (None, f"{type(e).__name__}: {e}", url, "")
            self.last[host] = time.monotonic()
            self.cache[url] = res
            return res


def run(base: str, per_type: int = 12, external: bool = True, workers: int = 8) -> dict:
    base = base.rstrip("/") + "/"
    own = urllib.parse.urlsplit(base).netloc
    f = Fetcher(own)
    st, err, _, sm = f.get(base + "sitemap.xml", want_body=False)
    if st != 200:
        raise SystemExit(f"no sitemap at {base}sitemap.xml ({st or err})")
    with urllib.request.urlopen(urllib.request.Request(base + "sitemap.xml", headers={"User-Agent": UA})) as r:
        locs = re.findall(r"<loc>([^<]+)</loc>", r.read().decode())
    live = urllib.parse.urlsplit(locs[0]).netloc if locs else own
    pages = [base + urllib.parse.urlsplit(u).path.lstrip("/") for u in locs]   # the sitemap's live addresses, served here
    pages = sample([base.rstrip("/")] + pages, base, per_type)

    found: dict[str, list[str]] = collections.defaultdict(list)   # target (with fragment) -> pages linking it
    ids: dict[str, set[str]] = {}

    def read(page: str) -> None:
        st, err, final, body = f.get(page, want_body=True)
        if classify(st, err) != "ok":
            found[page].append("(sitemap)")
            return
        p = parse(body)
        ids[final.split("#")[0]] = p.ids
        ids[page] = p.ids
        for _, href in p.links:
            href = href.strip()
            if not href or href.startswith(SKIP_SCHEMES) or "__" in href:
                continue
            url = urllib.parse.urljoin(p.base and urllib.parse.urljoin(final, p.base) or final, href)
            if urllib.parse.urlsplit(url).netloc == live and live != own:   # absolute links to the live site
                url = base + urllib.parse.urlsplit(url).path.lstrip("/") + (
                    "#" + urllib.parse.urlsplit(url).fragment if urllib.parse.urlsplit(url).fragment else "")
            if urllib.parse.urlsplit(url).scheme in ("http", "https"):
                found[url].append(page)

    with cf.ThreadPoolExecutor(workers) as ex:
        list(ex.map(read, pages))

    targets = sorted({u.split("#")[0] for u in found})
    inside = [u for u in targets if urllib.parse.urlsplit(u).netloc == own]
    # Outside: one address per host and path (an OpenStreetMap link per point differs only in its query), and at
    # most PER_HOST paths a host, so no site is asked hundreds of times. The rest take their representative's result.
    rep: dict[str, str] = {}
    outside: list[str] = []
    per_host: collections.Counter = collections.Counter()
    for u in (t for t in targets if urllib.parse.urlsplit(t).netloc != own) if external else ():
        s = urllib.parse.urlsplit(u)
        key = s.netloc + s.path
        if key not in rep and per_host[s.netloc] < PER_HOST:
            rep[key] = u
            per_host[s.netloc] += 1
            outside.append(u)
        if key in rep:
            rep[u] = rep[key]
    print(f"{len(pages)} pages read; checking {len(inside)} internal and {len(outside)} external addresses", file=sys.stderr)

    def check(u: str):
        st, err, final, body = f.get(u, want_body=urllib.parse.urlsplit(u).netloc == own)
        if u not in ids and body:
            ids[u] = parse(body).ids
        return u, st, err, final

    results = {}
    with cf.ThreadPoolExecutor(workers) as ex:
        for u, st, err, final in ex.map(check, inside + outside):
            results[u] = {"status": st, "error": err, "class": classify(st, err),
                          **({"redirect": final} if final.rstrip("/") != u.rstrip("/") else {})}

    problems = []
    for target, pages_from in sorted(found.items()):
        url, _, frag = target.partition("#")
        r = results.get(url) or results.get(rep.get(url, ""))
        if r is None:
            if pages_from == ["(sitemap)"]:
                st, err, _, _ = f.get(url)
                problems.append({"url": url, "class": classify(st, err), "status": st, "from": ["sitemap.xml"]})
            continue
        side = "internal" if urllib.parse.urlsplit(url).netloc == own else "external"
        if r["class"] != "ok":
            problems.append({"url": url, "side": side, **r, "from": sorted(set(pages_from))[:5], "n_pages": len(set(pages_from))})
        elif frag and side == "internal" and url in ids and frag not in ids[url] and not frag.startswith(("day=", "within=", "!")) \
                and "=" not in frag:
            problems.append({"url": target, "side": side, "class": "broken", "status": r["status"],
                             "error": f"no #{frag} on the page", "from": sorted(set(pages_from))[:5], "n_pages": len(set(pages_from))})
    return {"base": base, "pages_read": len(pages), "internal_targets": len(inside), "external_targets": len(outside),
            "problems": problems}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("base")
    ap.add_argument("--per-type", type=int, default=12)
    ap.add_argument("--no-external", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    rep = run(a.base, a.per_type, not a.no_external)
    if a.out:
        with open(a.out, "w") as fh:
            json.dump(rep, fh, indent=1)
    by = collections.Counter((p.get("side", "internal"), p["class"]) for p in rep["problems"])
    print(f"{rep['pages_read']} pages, {rep['internal_targets']} internal and {rep['external_targets']} external addresses")
    for (side, cls), n in sorted(by.items()):
        print(f"  {side} {cls}: {n}")
    for p in rep["problems"]:
        print(f"{p.get('side', 'internal')}\t{p['class']}\t{p.get('status') or p.get('error')}\t{p['url']}\t<- {', '.join(p['from'][:2])}")
    return 1 if any(p.get("side", "internal") == "internal" and p["class"] == "broken" for p in rep["problems"]) else 0


if __name__ == "__main__":
    sys.exit(main())
