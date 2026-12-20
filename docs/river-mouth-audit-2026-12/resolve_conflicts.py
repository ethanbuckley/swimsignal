"""Write a per-case resolution for the 65 overflows whose company-recorded receiving water disagrees with the page."""
import sys
import pandas as pd

d = pd.read_csv(sys.argv[1])
out = sys.argv[2]
GRID10 = {"AWS01002", "AWS01003", "YWS00631", "UUP00032"}  # annual-return grid references rounded to 10 m

SAME_WATER = {"lake-lothing": "OS Open Rivers gives these links the alternative name Inner Harbour, the name the company records use",
              "the-horse-shoe": "OS Open Rivers gives The Horse Shoe links the alternative name River Tees; the records say Tees estuary",
              "woolwich-reach": "OS Open Rivers gives Woolwich Reach links the alternative name River Thames; the records say River Thames (tidal)"}
MANUAL = {
    "UUP00073": ("confirmed", "Returns for 2023 to 2025 name Micker Brook. The overflow sits on a Chorlton Brook link at Cheadle that is not part of this page's Chorlton Brook in south Manchester: a different stream of the same name."),
    "UUP01309": ("confirmed", "The overflow's Chorlton Brook link is not part of this page's Chorlton Brook (own_link_in_page_river is false): a different stream of the same name."),
    "WXW00101": ("confirmed", "Baltonsborough's Mill Stream is a different stream from this page's Mill Stream at Glastonbury (about 6 km apart; its links are not in the page's river). The 2023 to 2025 returns also place this site 912 m from the feed."),
    "WXW00102": ("confirmed", "Baltonsborough's Mill Stream is a different stream from this page's Mill Stream at Glastonbury; its links are not in the page's river."),
    "WXW00828": ("confirmed", "Baltonsborough's Mill Stream is a different stream from this page's Mill Stream at Glastonbury; its links are not in the page's river."),
    "NWL00245": ("confirmed", "The feed and 2021 to 2022 returns say River Tees, but the 2023 to 2025 returns say Ormsby Beck. The position snaps 20 m from Ormesby Beck. The most recent records support keeping it on the Ormesby Beck page."),
    "SWS00851": ("confirmed", "The feed says Medway but every annual return says River Beult (trib of Medway), and the position snaps 3 m from the Beult. The returns support keeping it on the Beult page."),
    "YWS01508": ("uncertain", "Feed and return positions are 1,800 m apart, so the position cannot settle which river receives it."),
    "YWS01023": ("uncertain", "The returns name both rivers (River Calder and River Spen); the feed says Calder. The position is 3 m from the Spen and 23 m from the Calder."),
    "SVT01743": ("uncertain", "No annual return; only the feed names the Arrow. The position is 54 m from the Alne and 55 m from the Arrow, at the confluence."),
    "AWS00233": ("uncertain", "The feed says River Brain, every return says River Pant. The records disagree."),
    "YWS00908": ("uncertain", "The feed says Bagley Dike via Duke of Norfolk's Culvert; the returns name only the culvert. Where the culvert discharges is not in the records."),
    "YWS00092": ("uncertain", "The feed says Shirtcliff Brook; the returns say a tributary of Shire Brook. The records disagree."),
    "YWS00872": ("uncertain", "The feed says Shirtcliff Brook; the returns say a tributary of it, 115 m from the feed position."),
    "YWS00750": ("uncertain", "The feed says a tributary of The Moss; the returns say a tributary of the River Drone. The records disagree."),
    "YWS00751": ("uncertain", "The feed says a tributary of The Moss; the returns say a tributary of the River Drone. The records disagree."),
    "YWS01186": ("uncertain", "The records say a ditch or tributary to the tidal Ouse; the position snaps 326 m away onto Bishopsoil Drain. The ditch is not drawn in OS Open Rivers."),
}


def resolve(r):
    if r.site_id in MANUAL:
        return MANUAL[r.site_id]
    if r.slug in SAME_WATER:
        return ("same water", SAME_WATER[r.slug] + ". Pages and records describe the same water, so no change.")
    if r.feed_says_trib:
        return ("uncertain", f"The records name an unnamed tributary ({r.feed_receiving}). OS Open Rivers does not draw it and the position snaps {r.snap_m:.0f} m away. "
                "A join would need the tributary's course from OS OpenMap Local, which was not checked here.")
    if pd.isna(r.own_link_m) or r.own_link_m > 30:
        far = "no link of that name nearby" if pd.isna(r.own_link_m) else f"the nearest link of that name is {r.own_link_m:.0f} m away"
        return ("uncertain", f"The records agree on {r.feed_receiving}, but the position snaps {r.snap_m:.0f} m from {r.snapped_link_name if isinstance(r.snapped_link_name, str) else 'an unnamed link'} and {far}. "
                "The outfall pipe's route is not in the records, so the position cannot settle it.")
    grid = " The return grid reference is rounded to 10 m." if r.site_id in GRID10 else ""
    return ("uncertain", f"The records agree on {r.feed_receiving}, and that river's link is {r.own_link_m:.0f} m away, but the position is "
            f"{r.snap_m:.0f} m from {r.snapped_link_name} and {r.to_mouth_m:.0f} m from the confluence.{grid} "
            "Its nearest point on the named link is at or within 12 m of the confluence node, inside the position's uncertainty, so position cannot show which side of the confluence it enters.")


rows = []
for _, r in d.iterrows():
    res, why = resolve(r)
    effect = {"excluded": "stays off this page", "retained": "stays on this page"}[r.kind]
    rows.append(dict(list=r.kind, page=r.slug, into=r.into, site_id=r.site_id, company=r.company, feed_receiving=r.feed_receiving,
                     returns_receiving=r.ar_receiving, resolution=res, page_effect=effect + " (no change made)", reason=why))
o = pd.DataFrame(rows)
o.to_csv(out, index=False)
print(o.groupby(["list", "resolution"]).size().to_string())
