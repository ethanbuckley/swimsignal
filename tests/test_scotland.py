"""Scottish bathing waters from SEPA's OGL points layer (scotland.py): names, latest ratings and
links to SEPA's pages. Samples, signs and advice stay on SEPA's site, whose conditions differ."""

from datetime import datetime

import httpx

from dipcast import scotland

NOW = datetime.fromisoformat("2026-10-03T22:45:00+01:00")


def feature(code="472272", name="Largs (Pencil Beach)", rating="Excellent", year=2025):
    return {"attributes": {"description": name, "year": year, "class_description": rating,
                           "bw_url": f"https://bathingwaters.sepa.org.uk/locations-and-results/results?location={code}"},
            "geometry": {"x": -4.860739943881484, "y": 55.78241501900373}}


def test_ratings_unrated_waters_and_links_are_kept_as_sepa_gives_them():
    sites = scotland.parse([feature(), feature("100001", "Ballachulish", "Unclassified", 2026)])
    assert [(s["id"], s["name"], s["rating"], s["unrated_year"]) for s in sites] == [
        ("sepa-100001", "Ballachulish", None, 2026),
        ("sepa-472272", "Largs (Pencil Beach)", {"value": "Excellent", "year": 2025}, None)]
    assert sites[1]["page"] == "https://bathingwaters.sepa.org.uk/locations-and-results/results?location=472272"
    assert (sites[1]["lat"], sites[1]["lon"]) == (55.78242, -4.86074)


def test_a_link_off_sepas_site_or_a_repeated_water_stops_the_list():
    for bad in ([feature(), feature()], [{**feature(), "attributes": {**feature()["attributes"], "bw_url": "https://evil.example/?location=1"}}],
                [{"attributes": {"bw_url": feature()["attributes"]["bw_url"]}}]):
        try:
            scotland.parse(bad)
            raise AssertionError("must not publish")
        except ValueError:
            pass


def test_fetch_is_one_request_and_a_failure_says_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(scotland, "RETRY_WAIT_S", 0)
    cache = tmp_path / "none.json"
    asked = []

    def ok(request):
        asked.append(request)
        return httpx.Response(200, json={"features": [feature(name="Loch <b>Morlich</b>")]})

    with httpx.Client(transport=httpx.MockTransport(ok)) as c:
        snap = scotland.fetch(NOW, c, cache=tmp_path / "scotland.json")
    assert len(asked) == 1 and snap["state"] == "live" and len(snap["sites"]) == 1
    html = scotland.render(snap)
    assert "Loch &lt;b&gt;Morlich&lt;/b&gt;" in html and "2025 rating: Excellent" in html
    assert "Signs, samples and current advice: on SEPA's page" in html and "not today's water quality" in html
    assert "Open Government Licence v2.0" in html

    def down(request):
        return httpx.Response(503)

    with httpx.Client(transport=httpx.MockTransport(down)) as c:
        gone = scotland.fetch(NOW, c, cache=cache)
    assert gone["state"] == "unavailable" and gone["error"] == "HTTP 503" and gone["sites"] == []
    assert "could not be loaded" in scotland.render(gone)

    def truncated(request):
        return httpx.Response(200, json={"features": [feature()], "exceededTransferLimit": True})

    with httpx.Client(transport=httpx.MockTransport(truncated)) as c:
        assert scotland.fetch(NOW, c, cache=cache)["state"] == "unavailable"   # a partial list is not published as the whole


# December 2026: SEPA's server did not answer a build in time, and the site went out with no Scottish waters.
def test_a_timeout_is_asked_again_once_and_then_the_last_list_is_kept_with_its_date(tmp_path, monkeypatch):
    monkeypatch.setattr(scotland, "RETRY_WAIT_S", 0)
    cache, asked = tmp_path / "scotland.json", []

    def slow_then_ok(request):
        asked.append(request)
        if len(asked) == 1:
            raise httpx.ReadTimeout("slow", request=request)
        return httpx.Response(200, json={"features": [feature()]})

    with httpx.Client(transport=httpx.MockTransport(slow_then_ok)) as c:
        snap = scotland.fetch(NOW, c, cache=cache)
    assert len(asked) == 2 and snap["state"] == "live" and cache.exists()

    later, asked[:] = datetime.fromisoformat("2026-10-05T07:00:00+01:00"), []

    def slow(request):
        asked.append(request)
        raise httpx.ReadTimeout("slow", request=request)

    with httpx.Client(transport=httpx.MockTransport(slow)) as c:
        kept = scotland.fetch(later, c, cache=cache)
    assert len(asked) == 2, "asked twice, no more"
    assert kept["state"] == "kept" and kept["error"] == "ReadTimeout" and len(kept["sites"]) == 1
    assert kept["fetched_at"] == NOW.isoformat() and kept["checked_at"] == later.isoformat()
    assert "kept from an earlier build because SEPA did not answer" in scotland.render(kept)

    # Older than three days: not used, and the page says the list could not be loaded.
    with httpx.Client(transport=httpx.MockTransport(slow)) as c:
        old = scotland.fetch(datetime.fromisoformat("2026-10-07T23:00:00+01:00"), c, cache=cache)
    assert old["state"] == "unavailable" and old["sites"] == []


def test_a_wrong_answer_or_a_refusal_is_not_asked_again(tmp_path, monkeypatch):
    monkeypatch.setattr(scotland, "RETRY_WAIT_S", 0)
    for answer in (httpx.Response(404), httpx.Response(200, json={"features": [feature()], "exceededTransferLimit": True})):
        asked = []

        def once(request, answer=answer):
            asked.append(request)
            return answer

        with httpx.Client(transport=httpx.MockTransport(once)) as c:
            assert scotland.fetch(NOW, c, cache=tmp_path / "none.json")["state"] == "unavailable"
        assert len(asked) == 1
