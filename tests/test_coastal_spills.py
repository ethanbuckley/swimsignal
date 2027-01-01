"""Sewage overflows near each coastal bathing water (coastal_spills): which count, what they reported, the row's words."""

import geopandas as gpd
import networkx as nx
import pandas as pd
from pyproj import Transformer
from shapely.geometry import Point

from dipcast import coastal, coastal_spills

TO_BNG = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
TO_LL = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)
SITE = (50.79, -0.98)                       # a point on the Hampshire coast
SX, SY = TO_BNG.transform(SITE[1], SITE[0])
NOW = pd.Timestamp("2026-11-21T22:46:00Z")


def ll(dx_m, dy_m):
    lon, lat = TO_LL.transform(SX + dx_m, SY + dy_m)
    return lat, lon


class Net:
    """A river running south to the coast: n3 (25 km north) -> n2 (12 km) -> n1 (1 km north of the site), links r3,
    r2; and a river that ends 8 km east of the site, link e1, whose water never comes near it."""
    def __init__(self):
        self.pos = {"n1": (SX, SY + 1000), "n2": (SX, SY + 12000), "n3": (SX, SY + 25000), "n4": (SX, SY + 45000),
                    "e0": (SX + 8000, SY), "e1": (SX + 8000, SY + 6000)}
        self.graph = nx.DiGraph()
        for a, b, link in [("n2", "n1", "r2"), ("n3", "n2", "r3"), ("n4", "n3", "r4"), ("e1", "e0", "e1")]:
            (xa, ya), (xb, yb) = self.pos[a], self.pos[b]
            self.graph.add_edge(a, b, link=link, length=((xa - xb) ** 2 + (ya - yb) ** 2) ** 0.5)

    def node_points(self):
        return gpd.GeoSeries([Point(*p) for p in self.pos.values()], index=list(self.pos), crs=27700)


def overflows(rows):
    df = pd.DataFrame(rows)
    for col, default in [("link_id", None), ("snap_confidence", None), ("status", 0), ("data_state", "live"),
                         ("latest_event_start", None), ("latest_event_end", None)]:
        df[col] = df[col].where(df[col].notna(), default) if col in df else default
    return df


def place(site_id, dx, dy, **kw):
    lat, lon = ll(dx, dy)
    return {"site_id": site_id, "lat": lat, "lon": lon, **kw}


def test_near_group_is_two_km_in_a_straight_line():
    ov = overflows([place("A", 1500, 0), place("B", 0, -2500), place("C", -1900, 300)])
    got = coastal_spills.link({"s": SITE}, ov)["s"]
    assert ov.loc[got, "site_id"].tolist() == ["A", "C"]


def test_river_group_follows_the_network_down_to_the_beach_within_30_km():
    ov = overflows([
        place("UP12", 50, 12000, link_id="r2", snap_confidence="high"),     # on r2, 1 to 12 km up: counts
        place("UP25", 50, 25000, link_id="r3", snap_confidence="high"),     # on r3, 12 to 25 km up: counts
        place("UP45", 50, 44000, link_id="r4", snap_confidence="high"),     # r4 starts 25 km up the river: under 30, counts
        place("EAST", 8000, 5000, link_id="e1", snap_confidence="high"),    # another river: no
        place("SEA", 50, 12000, link_id="r2", snap_confidence="marine"),    # marine snap: not on the river
    ])
    got = coastal_spills.link({"s": SITE}, ov, Net())["s"]
    assert sorted(ov.loc[got, "site_id"]) == ["UP12", "UP25", "UP45"]


def test_river_walk_stops_past_30_km():
    net = Net()
    net.pos["n5"] = (SX, SY + 70000)
    net.graph.add_edge("n5", "n4", link="r5", length=25000)
    ov = overflows([place("FAR", 50, 60000, link_id="r5", snap_confidence="high")])
    assert coastal_spills.link({"s": SITE}, ov, net)["s"] == []


def test_summary_counts_running_and_recent_spills_and_who_can_see():
    ov = overflows([
        {"site_id": "RUN", "status": 1, "latest_event_start": "2026-11-21T20:00:00Z"},
        {"site_id": "ENDED", "latest_event_start": "2026-11-20T08:00:00Z", "latest_event_end": "2026-11-20T09:00:00Z"},
        {"site_id": "OLD", "latest_event_start": "2026-11-19T10:00:00Z", "latest_event_end": "2026-11-19T20:00:00Z"},
        {"site_id": "QUIET"},
        {"site_id": "STALE", "data_state": "stale"},
        {"site_id": "STALE_RUN", "data_state": "stale", "status": 1},
        {"site_id": "OFF", "data_state": "offline", "status": -1},
    ])
    s = coastal_spills.summarise(ov, NOW)
    assert s == {"overflows": 7, "reporting": 5, "spilled": 3, "running": 2,
                 "spilled_ids": ["RUN", "ENDED", "STALE_RUN"]}


def test_a_spill_whose_monitor_went_offline_is_counted_and_its_end_is_not_guessed():
    # Meols, 25 Dec 2026: a works 1.1 km away began to spill at 12:05 and its monitor went offline. The beach's page
    # said "None reported" that night.
    row = {"data_state": "offline", "status": -1, "site_name": "Meols Works"}
    ov = overflows([
        place("LOST", 0, 1100, latest_event_start="2026-11-21T12:05:00Z", **row),
        place("SEEN", 0, 1200, latest_event_start="2026-11-19T10:00:00Z", last_seen_spilling="2026-11-20T10:00:00Z", **row),
        place("LONG_AGO", 0, 1300, latest_event_start="2026-11-19T10:00:00Z", **row),
        place("QUIET", 0, 1400)])
    sites = [{"id": "s"}]
    coastal_spills.attach(sites, {"s": list(SITE)}, ov, None, NOW)
    s = sites[0]["spills_nearby"]
    assert (s["spilled_ids"], s["running"], s["reporting"]) == (["LOST", "SEEN"], 0, 3)
    assert s["spilled_list"][0]["end"] is None and s["spilled_list"][0]["end_unknown"] is True
    assert "2 of 4 sewage overflows" in coastal_spills.line(sites[0])
    said = coastal_spills.facts(sites[0])[0]
    assert "reported a spill that began" in said and "When it stopped is not known" in said and "ended" not in said
    from dipcast import scotland_spills
    assert "indicated an overflow that began" in scotland_spills.facts(sites[0])[0]


def test_line_words():
    """Ethan's review (15 Dec 2026): never an unqualified "none"; the reporting monitors' count after every line."""
    base = {"window_h": 48, "to": "2026-11-21T22:46:00+00:00"}
    assert coastal_spills.line({}) == ""
    assert coastal_spills.line({"spills_nearby": {**base, "overflows": 0, "reporting": 0, "spilled": 0, "running": 0}}) \
        == "No sewage overflow on our map near or upstream of the sampling point"
    quiet = coastal_spills.line({"spills_nearby": {**base, "overflows": 5, "reporting": 5, "spilled": 0, "running": 0}})
    assert quiet.startswith("No spills reported by reporting monitors in the 48 hours to <time")
    assert "21 Nov 2026, 22:46" in quiet and quiet.endswith(". 5 of 5 monitors reporting, near or upstream of the sampling point")
    partial = coastal_spills.line({"spills_nearby": {**base, "overflows": 10, "reporting": 7, "spilled": 0, "running": 0}})
    assert partial.startswith("No spills reported by reporting monitors") and ". 7 of 10 monitors reporting" in partial
    some = coastal_spills.line({"spills_nearby": {**base, "overflows": 7, "reporting": 5, "spilled": 3, "running": 1}})
    assert some.startswith("3 of 7 sewage overflows near or upstream of the sampling point reported a spill in the 48 hours")
    assert "(1 still spilling at the last update)" in some and some.endswith(". 5 of 7 monitors reporting")
    one = coastal_spills.line({"spills_nearby": {**base, "overflows": 1, "reporting": 0, "spilled": 0, "running": 0}})
    assert one == ("Spills unavailable: the sewage overflow near or upstream of the sampling point is not reporting live, "
                   "so a spill could have gone unseen")
    dark = coastal_spills.line({"spills_nearby": {**base, "overflows": 4, "reporting": 0, "spilled": 0, "running": 0}})
    assert dark.startswith("Spills unavailable: none of the 4 sewage overflows")
    one_ran = coastal_spills.line({"spills_nearby": {**base, "overflows": 1, "reporting": 1, "spilled": 1, "running": 1}})
    assert one_ran == ("The sewage overflow near or upstream of the sampling point reported a spill in the 48 hours to "
                       f"{one_ran.split('48 hours to ')[1].split(' (')[0]} (still spilling at the last update). 1 of 1 monitor reporting")


def test_attach_skips_sites_without_a_point_and_reports_counts():
    sites = [{"id": "s"}, {"id": "nowhere"}]
    ov = overflows([place("A", 500, 0, status=1, latest_event_start="2026-11-21T21:00:00Z"), place("B", 900, 0)])
    health = coastal_spills.attach(sites, {"s": list(SITE)}, ov, None, NOW)
    assert health == {"sites": 1, "with_overflows": 1, "with_spill": 1, "no_point": 1, "added_by_return": 0}
    assert sites[0]["spills_nearby"]["spilled_ids"] == ["A"] and sites[0]["spills_nearby"]["to"] == NOW.isoformat()
    assert "spills_nearby" not in sites[1]


def snapshot(sites):
    return {"fetched_at": "2026-11-21T22:00:00+00:00", "sites": sites}


def row(**kw):
    return {"id": "s", "name": "Hayling West", "kind": "coast", "profile": "https://example.org/p",
            "rating": {"value": "Good", "year": 2025}, "advice": {"state": "no_current_advice"}, **kw}


def test_render_shows_the_line_and_the_note_only_when_attached():
    near = {"window_h": 48, "to": "2026-11-21T22:46:00+00:00", "overflows": 4, "reporting": 4, "spilled": 1,
            "running": 0, "spilled_ids": ["X"]}
    with_spills = coastal.render(snapshot([row(spills_nearby=near)]))
    assert "1 of 4 sewage overflows near or upstream of the sampling point reported a spill in the 48 hours to <time" in with_spills
    assert "within 2 km of the EA&#x27;s sampling point" not in with_spills   # the note is HTML we wrote, not escaped
    assert "within 2 km of the EA's sampling point" in with_spills and "not a water test, a forecast" in with_spills
    without = coastal.render(snapshot([row()]))
    assert "near or upstream of the sampling point" not in without


def test_the_spilled_overflows_are_listed_nearest_first_with_plain_names_and_their_latest_spill():
    sites = [{"id": "s"}]
    ov = overflows([
        place("FAR", 1500, 0, site_name="SEATON CAREW SPS", latest_event_start="2026-11-21T08:00:00Z", latest_event_end="2026-11-21T11:10:00Z"),
        place("NEAR", 300, 0, site_name="Zetland CSO", status=1, latest_event_start="2026-11-21T20:00:00Z"),
        place("QUIET", 100, 0, site_name="Quiet CSO")])
    coastal_spills.attach(sites, {"s": list(SITE)}, ov, None, NOW)
    got = sites[0]["spills_nearby"]["spilled_list"]
    assert [x["km"] for x in got] == [0.3, 1.5] and got[0]["running"] and got[0]["end"] is None
    assert got[1] == {"name": got[1]["name"], "km": 1.5, "running": False, "start": "2026-11-21T08:00:00+00:00",
                      "end": "2026-11-21T11:10:00+00:00"}
    assert "SPS" not in got[1]["name"] and "Seaton Carew" in got[1]["name"], "the plain name, as the spot pages print it"
    a, b = coastal_spills.facts(sites[0])
    assert a.startswith("<b>") and "0.3 km from the sampling point in a straight line: spilling at the last update, since <time" in a
    assert "1.5 km from the sampling point in a straight line: spilled for 3 h 10 min, ending <time" in b
    quiet = [{"id": "s"}]
    coastal_spills.attach(quiet, {"s": list(SITE)}, overflows([place("Q", 100, 0, site_name="Quiet CSO")]), None, NOW)
    assert "spilled_list" not in quiet[0]["spills_nearby"] and coastal_spills.facts(quiet[0]) == []


def test_how_long_a_spill_lasted_in_words():
    f = coastal_spills._lasted
    assert f("2026-11-21T08:00:00Z", "2026-11-21T08:00:20Z") == "under a minute"
    assert f("2026-11-21T08:00:00Z", "2026-11-21T08:45:00Z") == "45 min"
    assert f("2026-11-21T08:00:00Z", "2026-11-21T10:00:00Z") == "2 h"
    assert f("2026-11-18T08:00:00Z", "2026-11-21T10:00:00Z") == "3 days"
    assert f(None, "2026-11-21T10:00:00Z") == "" and f("2026-11-21T10:00:00Z", "2026-11-21T08:00:00Z") == ""


def test_the_waters_own_page_gets_a_section_with_the_named_spills_and_what_was_tested():
    from dipcast import water_pages
    sites = [row(id="ukc1101-06000", name="Seaton Carew")]
    ov = overflows([place("A", 300, 0, site_name="Zetland CSO", status=1, latest_event_start="2026-11-21T20:00:00Z"),
                    place("B", 900, 0, site_name="Quiet CSO")])
    coastal_spills.attach(sites, {"ukc1101-06000": list(SITE)}, ov, None, NOW)
    sec = "\n".join(coastal_spills.section(sites[0]))
    assert "<h2>Sewage overflows near this water</h2>" in sec and "1 of 2 sewage overflows near or upstream of the sampling point reported a spill in the 48 hours to" in sec
    assert "spilling at the last update" in sec and "<b>What we tested.</b>" in sec
    assert "not a risk level for the water" in sec and "about 14,000 official samples" in sec
    assert coastal_spills.C2_DOC in sec and coastal_spills.C3_DOC in sec
    assert coastal_spills.section({"spills_nearby": {"overflows": 0, "spilled": 0}}) == [] and coastal_spills.section({}) == []
    body = water_pages.body("england", sites[0], snapshot(sites))
    assert body.count("reported a spill in the 48 hours to") == 1, "the line moves from the list to its own section"
    assert body.index("<h2>Sewage overflows near this water</h2>") < body.index("<h2>What these lines are</h2>")
    none = [row(id="ukc1101-06000", name="Seaton Carew",
                spills_nearby={"overflows": 0, "reporting": 0, "spilled": 0, "running": 0, "window_h": 48, "to": NOW.isoformat()})]
    plain = water_pages.body("england", none[0], snapshot(none))
    assert "Sewage overflows near this water" not in plain and "No sewage overflow on our map" in plain


def test_overflows_listed_for_the_water_are_counted_apart_from_the_nearby_ones():
    sites = [row(id="ukc1101-06000", name="West Beach, Whitstable")]
    ov = overflows([place("NEAR", 300, 0),
                    place("LISTED", 9000, 0, bathing_water="Ventnor; West Beach, Whitstable", status=1,
                          latest_event_start="2026-11-21T20:00:00Z"),
                    place("OTHER", 9000, 100, bathing_water="West Beach"),            # another name: no near matches
                    place("WRONG", 90000, 0, bathing_water="West Beach, Whitstable")])  # too far to be believed
    health = coastal_spills.attach(sites, {"ukc1101-06000": list(SITE)}, ov, None, NOW)
    s = sites[0]["spills_nearby"]
    assert (s["overflows"], s["spilled"], health["added_by_return"]) == (1, 0, 1), "the nearby count is as before"
    assert s["listed_wider"] == {"overflows": 1, "reporting": 1, "spilled": 1, "running": 1, "near_km": 9.0, "far_km": 9.0}
    assert "listed" not in coastal_spills.line(sites[0])
    sec = "\n".join(coastal_spills.section(sites[0]))
    assert "Further off, 9 km away" in sec and "1 of them reported a spill" in sec and "does not show that sewage" in sec


def test_nothing_listed_adds_nothing():
    sites = [row(id="ukc1101-06000", name="Seaton Carew")]
    coastal_spills.attach(sites, {"ukc1101-06000": list(SITE)}, overflows([place("A", 300, 0, bathing_water=None)]), None, NOW)
    assert "listed_wider" not in sites[0]["spills_nearby"]
    assert coastal_spills.listed_note(sites[0]["spills_nearby"]) == ""


def test_summary_counts_a_monitor_that_has_read_as_running_for_over_thirty_days():
    ov = overflows([
        {"site_id": "STUCK", "status": 1, "latest_event_start": "2026-09-28T10:00:00Z"},
        {"site_id": "NEW", "status": 1, "latest_event_start": "2026-11-21T20:00:00Z"},
    ])
    assert coastal_spills.summarise(ov, NOW)["long"] == 1


def test_a_listed_overflow_reading_as_spilling_for_over_thirty_days_is_doubted():
    wider = {"overflows": 3, "reporting": 3, "spilled": 2, "running": 1, "long": 1, "near_km": 5.0, "far_km": 9.0}
    said = coastal_spills.wider_line({"window_h": 48, "listed_wider": wider})
    assert "1 has read as spilling for over 30 days without a break, so that monitor may be faulty." in said
    del wider["long"]
    assert "faulty" not in coastal_spills.wider_line({"window_h": 48, "listed_wider": wider})


def test_the_tile_does_not_head_with_none_nearby_when_one_further_off_has_spilled():
    from dipcast import water_tiles

    def tile(start, status):
        sites = [row(id="ukc1101-06000", name="West Beach, Whitstable")]
        ov = overflows([place("LISTED", 9000, 0, bathing_water="West Beach, Whitstable", status=status,
                              latest_event_start=start)])
        coastal_spills.attach(sites, {"ukc1101-06000": list(SITE)}, ov, None, NOW)
        return water_tiles.overflows_tile(sites[0], tuple(SITE))

    spilled = tile("2026-11-21T20:00:00Z", 1)
    assert "Spill further off" in spilled and "None nearby" not in spilled
    # Only a monitor that has read as spilling for weeks: doubted, so the heading stays.
    assert "None nearby" in tile("2026-09-28T10:00:00Z", 1)


def test_a_built_pages_bar_counts_saved_places_and_beaches():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("build_site_bar", Path(__file__).parents[1] / "scripts" / "build_site.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    page = b.with_phone_nav("<body></body>", "../")
    assert "dipcast.saved" in page and "swimsignal.waters" in page and "Saved</a></nav><script>" in page
    assert "<script" not in b.with_phone_nav("<body></body>", count=False)
