"""Paging of the live overflow layers (docs/LIVE-FEED-PAGING-2026-11.md).

The build of 29 Nov 2026 21:50 UTC read 1,000 of South West Water's usual 1,342 rows. Exactly 1,000
looked like a record cap. It was not ours: on 29 Nov 22:44 UTC South West Water's layer had a
maxRecordCount of 2,000 and one query returned all 1,342 rows. Southern Water's layer caps at 1,000
(maxRecordCount) and holds 1,004; its first page came back with 1,000 rows and exceededTransferLimit
true, and fetch_all read the other 4 from the next page. These tests pin that paging with fake layers
that behave like ArcGIS: a page holds at most min(resultRecordCount, maxRecordCount) rows, and
exceededTransferLimit is true only when more rows follow."""

import logging

import pytest

T0 = 1_795_990_000_000   # epoch ms, 29 Nov 2026


def _feature(i: int) -> dict:
    return {"attributes": {"Id": f"SW{i:05d}", "Status": 0, "StatusStart": T0, "LatestEventStart": None,
                           "LatestEventEnd": None, "Latitude": 50.8, "Longitude": -1.0 + 0.0001 * i,
                           "ReceivingWaterCourse": "River Test", "LastUpdated": T0},
            "geometry": {"x": -1.0 + 0.0001 * i, "y": 50.8}}


def _layer(monkeypatch, n_rows: int, max_record_count: int, flag_every_full_page: bool = False):
    """A fake layer of `n_rows` rows capped at `max_record_count` per query. Returns the list of
    (resultOffset, rows returned) for each query, in order. With `flag_every_full_page` the layer sets
    exceededTransferLimit on every full page, even the last, as some servers do."""
    from dipcast import arcgis
    calls: list[tuple[int, int]] = []

    def get(client, url, params):
        off = params["resultOffset"]
        n = min(params["resultRecordCount"], max_record_count)
        feats = [_feature(i) for i in range(off, min(off + n, n_rows))]
        calls.append((off, len(feats)))
        body = {"features": feats}
        if off + len(feats) < n_rows or (flag_every_full_page and len(feats) == n):
            body["exceededTransferLimit"] = True
        return body

    monkeypatch.setattr(arcgis, "_get", get)
    monkeypatch.setattr(arcgis.time, "sleep", lambda s: None)
    return calls


def test_a_layer_capped_below_the_page_asked_for_is_paged_by_its_flag(monkeypatch):
    """Southern Water on 29 Nov 2026: maxRecordCount 1,000, 1,004 rows, and we ask for 2,000 a page.
    The first page is short of what we asked for but says exceededTransferLimit, so the read goes on."""
    from dipcast import arcgis
    calls = _layer(monkeypatch, n_rows=1004, max_record_count=1000)
    rows = arcgis.fetch_all("https://x/0", geometry=True, key="Id")
    assert len({r["Id"] for r in rows}) == 1004
    assert calls == [(0, 1000), (1000, 4)]


def test_exceeded_transfer_limit_true_then_false_over_several_pages(monkeypatch):
    from dipcast import arcgis
    calls = _layer(monkeypatch, n_rows=2500, max_record_count=1000)
    rows = list(arcgis.iter_features("https://x/0"))
    assert len(rows) == 2500 and len({r["Id"] for r in rows}) == 2500
    assert calls == [(0, 1000), (1000, 1000), (2000, 500)]


def test_one_page_of_a_layer_under_its_cap_is_one_request(monkeypatch):
    """South West Water on 29 Nov 2026: maxRecordCount 2,000 and 1,342 rows, one query."""
    from dipcast import arcgis
    calls = _layer(monkeypatch, n_rows=1342, max_record_count=2000)
    assert len(arcgis.fetch_all("https://x/0", key="Id")) == 1342
    assert calls == [(0, 1342)]


@pytest.mark.parametrize("flag_every_full_page", [False, True])
def test_a_layer_holding_exactly_a_full_page_asks_once_more(monkeypatch, flag_every_full_page):
    """A page exactly as long as the page asked for may have more behind it, flag or not, so the
    read asks for the next offset and stops on the empty page."""
    from dipcast import arcgis
    calls = _layer(monkeypatch, n_rows=2000, max_record_count=2000, flag_every_full_page=flag_every_full_page)
    assert len(arcgis.fetch_all("https://x/0", key="Id")) == 2000
    assert calls == [(0, 2000), (2000, 0)]


def test_a_layer_holding_exactly_its_cap_below_the_page_asked_for(monkeypatch):
    """A layer of exactly maxRecordCount rows (1,000) when we ask for 2,000: the server has nothing
    more and says so by leaving exceededTransferLimit out, so one request is the whole layer. The
    layer's own count (arcgis.count) agrees, which is what a still-short read now checks."""
    from dipcast import arcgis
    calls = _layer(monkeypatch, n_rows=1000, max_record_count=1000)
    assert len(arcgis.fetch_all("https://x/0", key="Id")) == 1000
    assert calls == [(0, 1000)]


def _short_feed(monkeypatch, read: int, layer_count):
    from dipcast.ingest import live
    rows = [_feature(i) for i in range(read)]
    flat = [dict(f["attributes"], _x=f["geometry"]["x"], _y=f["geometry"]["y"]) for f in rows]
    reads = []

    def fetch_all(url, **kw):
        reads.append(url)
        return [dict(r) for r in flat]

    def count(url):
        if isinstance(layer_count, Exception):
            raise layer_count
        return layer_count

    monkeypatch.setattr(live, "fetch_all", fetch_all)
    monkeypatch.setattr(live, "count", count)
    monkeypatch.setattr(live.time, "sleep", lambda s: None)
    return reads


def test_a_still_short_feed_is_still_carried_and_names_the_layers_own_count(monkeypatch, caplog):
    """The short-feed rule is unchanged: 1,000 of a usual 1,342 is read three times and kept short.
    The warning now says what the layer itself counted, which tells a shrunken feed from a missed read."""
    from dipcast.ingest import live
    usual = {"South West Water": 1342.0}
    reads = _short_feed(monkeypatch, 1000, 1342)
    with caplog.at_level(logging.WARNING, logger="dipcast.ingest.live"):
        df = live.fetch_live({"South West Water": "https://x/0"}, expected=usual)
    assert len(df) == 1000 and len(reads) == live.SHORT_READ_ATTEMPTS + 1
    assert live.is_short(len(df), "South West Water", usual)
    assert "layer counts 1342 rows, 342 more than were read" in caplog.text

    caplog.clear()
    _short_feed(monkeypatch, 1000, 1000)
    with caplog.at_level(logging.WARNING, logger="dipcast.ingest.live"):
        live.fetch_live({"South West Water": "https://x/0"}, expected=usual)
    assert "layer counts 1000 rows itself: the feed held that few" in caplog.text

    caplog.clear()
    _short_feed(monkeypatch, 1000, RuntimeError("timed out"))
    with caplog.at_level(logging.WARNING, logger="dipcast.ingest.live"):
        df = live.fetch_live({"South West Water": "https://x/0"}, expected=usual)
    assert len(df) == 1000 and "own count could not be read (timed out)" in caplog.text


def test_a_feed_short_in_one_request_is_read_in_smaller_pages(monkeypatch):
    """23 Dec 2026, South West Water: 1,000 rows three times while the layer counted 1,342. The page of 2,000 is cut
    to 1,000 with no exceededTransferLimit; pages of 1,000 get every row."""
    from dipcast import arcgis
    from dipcast.ingest import live
    calls = []

    def _get(client, url, params):
        if params.get("returnCountOnly"):
            return {"count": 1342}
        off, n = params["resultOffset"], min(params["resultRecordCount"], 1000)
        calls.append((off, params["resultRecordCount"]))
        return {"features": [_feature(i) for i in range(off, min(off + n, 1342))]}

    monkeypatch.setattr(arcgis, "_get", _get)
    monkeypatch.setattr(live.time, "sleep", lambda s: None)
    df = live.fetch_live({"South West Water": "https://x/0"}, expected={"South West Water": 1342.0})
    assert len(df) == 1342
    assert calls == [(0, 2000)] * live.SHORT_READ_ATTEMPTS + [(0, 1000), (1000, 1000)]


def test_a_full_read_asks_for_no_count(monkeypatch):
    from dipcast.ingest import live
    _short_feed(monkeypatch, 1342, AssertionError("count asked for a full read"))
    assert len(live.fetch_live({"South West Water": "https://x/0"}, expected={"South West Water": 1342.0})) == 1342
