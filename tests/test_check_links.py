"""scripts/check_links.py: what it reads from a page, how it sorts failures, and which pages it samples."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_links as cl  # noqa: E402


def test_reads_links_and_ids():
    p = cl.parse('<a href="about.html#tips">x</a><a name="old"></a><h2 id="tips">T</h2><img src="a.jpg" srcset="b.jpg 2x, c.jpg 3x">'
                 '<link rel="preconnect" href="https://x.example"><link rel="stylesheet" href="s.css"><script src="app.js"></script>')
    assert [u for _, u in p.links] == ["about.html#tips", "a.jpg", "b.jpg", "c.jpg", "s.css", "app.js"]
    assert p.ids == {"old", "tips"}


def test_sorts_failures_so_a_blocking_site_is_not_called_broken():
    assert cl.classify(200) == "ok" and cl.classify(301) == "ok"
    assert cl.classify(404) == "broken" and cl.classify(410) == "broken"
    assert {cl.classify(s) for s in (401, 403, 405, 429, 999)} == {"blocked"}
    assert cl.classify(500) == "error"
    assert cl.classify(None, "URLError: <urlopen error [Errno 8] nodename nor servname provided, or not known>") == "broken"
    assert cl.classify(None, "TimeoutError: timed out") == "network"


def test_samples_every_lone_page_and_a_spread_of_each_directory():
    urls = [f"https://s/{x}" for x in ("about.html", "privacy.html")] + [f"https://s/water/{i}/" for i in range(100)]
    got = cl.sample(urls, "https://s/", 4)
    assert "https://s/about.html" in got and "https://s/privacy.html" in got
    water = [u for u in got if "/water/" in u]
    assert water == ["https://s/water/0/", "https://s/water/25/", "https://s/water/50/", "https://s/water/75/"]
    assert len(cl.sample(urls, "https://s/", 0)) == len(urls)
