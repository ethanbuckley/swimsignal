"""Action counts (actions/, the Worker; countAction in src/dipcast/site/index.html): off until DIPCAST_ACTIONS_URL is
set; then the app's head names the Worker and the privacy notice says what is counted. The Worker's own tests are in
actions/test (node --test); the page's in tests/site_action_counts.test.cjs."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = "https://swimsignal-actions.swimsignal-push.workers.dev/"
SPOTS = [{"id": "a", "name": "A", "kind": "river", "days": []}]


def _build_site():
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_site
    return build_site


def test_off_unless_the_worker_address_is_set(monkeypatch):
    bs = _build_site()
    monkeypatch.delenv(bs.ACTIONS_URL_ENV, raising=False)
    assert bs.actions_url() is None
    monkeypatch.setenv(bs.ACTIONS_URL_ENV, URL)
    assert bs.actions_url() == URL
    for bad in ("http://example.org/", "https://example.org/x", 'https://a"b/', "javascript:alert(1)//"):
        monkeypatch.setenv(bs.ACTIONS_URL_ENV, bad)
        assert bs.actions_url() is None


def test_off_the_app_names_no_worker_and_the_notice_is_unchanged(tmp_path):
    bs = _build_site()
    bs.write_pages(tmp_path, SPOTS, root="https://example.org/")
    for page in ("index.html", "plan/index.html", "saved/index.html", "spot/a/index.html"):
        assert "swimsignal-actions" not in (tmp_path / page).read_text(), page
    privacy = (tmp_path / "privacy.html").read_text()
    assert 'id="action-counts"' not in privacy and "Last updated 17 November 2026." in privacy
    assert "There is no analytics script and no third-party tracking." in privacy


def test_on_the_app_names_the_worker_and_the_notice_says_what_is_counted(tmp_path):
    bs = _build_site()
    bs.write_pages(tmp_path, SPOTS, root="https://example.org/", actions=URL)
    meta = f'<meta name="swimsignal-actions" content="{URL}">'
    for page in ("index.html", "plan/index.html", "saved/index.html", "spot/a/index.html"):
        assert (tmp_path / page).read_text().count(meta) == 1, page
    privacy = (tmp_path / "privacy.html").read_text()
    assert privacy.index('<h2 id="action-counts">Action counts</h2>') < privacy.index("<h2>The server version</h2>")
    assert "Last updated 17 November 2026 (action counts)." in privacy
    assert "There is no analytics script" not in privacy
    assert "There is no third-party tracking. Eleven actions" in privacy
    for words in ("not your IP address", "no cookie and no identifier", "Nothing is stored on your device",
                  "Don't count my visits", "Global Privacy Control", "how often eleven things",
                  "for a date", "back to low risk", '"Log a swim here" pressed', "spill feed on the home page",
                  "search opened on a phone", "a day picked on a phone's map", "for the first three, which spot"):
        assert words in privacy, words
    assert "(action counts)" not in (tmp_path / "terms.html").read_text()


def test_with_the_page_view_counter_too_both_are_described(tmp_path):
    bs = _build_site()
    bs.write_pages(tmp_path, SPOTS, token="abcdefghij0123456789", root="https://example.org/", actions=URL)
    privacy = (tmp_path / "privacy.html").read_text()
    assert "Last updated 17 November 2026 (page-view counter, action counts)." in privacy
    assert "Cloudflare Web Analytics" in privacy
    assert "are also counted as daily totals that hold nothing about who did them (see Action counts). There is no other analytics or tracking." in privacy


def test_the_notice_names_as_many_actions_as_the_worker_takes():
    """The privacy section's count and its "for the first three, which spot" follow actions/src/index.js. The twelfth,
    embed (the card on another site), is said only with DIPCAST_EMBED_COUNT on (EMBED_PRIVACY)."""
    import re
    bs = _build_site()
    worker = (ROOT / "actions" / "src" / "index.js").read_text()
    events = re.findall(r"'(\w+)'", re.search(r"export const EVENTS = \[([^\]]*)\]", worker)[1])
    with_spot = re.findall(r"'(\w+)'", re.search(r"const WITH_SPOT = new Set\(\[([^\]]*)\]\)", worker)[1])
    words = {5: "five", 11: "eleven", 12: "twelve"}
    site = [e for e in events if e != "embed"]
    assert len(site) in words, "say the new number in ACTIONS_PRIVACY and ACTIONS_SWAPS, then add it here"
    assert f"how often {words[len(site)]} things" in bs.ACTIONS_PRIVACY
    assert all(f"{words[len(site)].capitalize()} actions" in new for _, new in bs.ACTIONS_SWAPS)
    assert with_spot == events[:3] + ["embed"] and "for the first three, which spot" in bs.ACTIONS_PRIVACY
    assert events[-1] == "embed" and f"how often {words[len(events)]} things" in bs.EMBED_PRIVACY[0][1]


def test_the_cards_count_is_off_until_switched_on_and_then_the_notice_says_so(tmp_path, monkeypatch):
    bs = _build_site()
    meta = f'<meta name="swimsignal-actions" content="{URL}">'
    monkeypatch.delenv(bs.EMBED_COUNT_ENV, raising=False)
    bs.write_pages(tmp_path, SPOTS, root="https://example.org/", actions=URL)
    assert meta not in (tmp_path / "embed.html").read_text()   # the counter on, the card's count still off
    assert "how often eleven things" in (tmp_path / "privacy.html").read_text()
    monkeypatch.setenv(bs.EMBED_COUNT_ENV, "1")
    bs.write_pages(tmp_path, SPOTS, root="https://example.org/")
    assert meta not in (tmp_path / "embed.html").read_text()   # switched on, but no counter address: nothing to send to
    bs.write_pages(tmp_path, SPOTS, root="https://example.org/", actions=URL)
    assert (tmp_path / "embed.html").read_text().split("</head>")[0].count(meta) == 1
    privacy = (tmp_path / "privacy.html").read_text()
    for words in ("how often twelve things", "forecast card shown on another website", "for the first three and the card, which spot",
                  "Twelve actions", "only Global Privacy Control and Do Not Track are sure to stop the card's count"):
        assert words in privacy, words
    assert "eleven" not in privacy.lower()
