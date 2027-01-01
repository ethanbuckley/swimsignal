"""Standing advice or rules against swimming at a listed place, from whoever runs it: a council, a park authority or
the owner.

Apart from official_advice.py, whose notices are an authority's dated pollution notices, with a start, a reviewer and a
daily re-check. These stand all year, and each was read on the day in CHECKED, or in its own `checked`. The site puts them before the
forecast and never suggests these places (site/eatoday.js, eaTodayRestricts). They never change a level.

kind: what it is, never run together:
  advice      the council or estate advises against swimming; it is not a ban
  restricted  the authority or owner says swimming is not permitted; `title` replaces the page's heading for this kind
              ("... without a sign that allows it"), which is the Peak District's rule
  request     the owner has asked people not to swim; reported, with its date, and access today is not confirmed
  ask         swimmers should ask whoever runs the place before going in; no rule either way was found

A place whose guide or access note says swimming is advised against or not permitted must be here, or in EXEMPT with the
reason (tests/test_local_advice.py).
"""

CHECKED = "2026-12-22"
KINDS = {"advice", "restricted", "request", "ask"}

_PEAK = {
    "kind": "restricted", "by": "Peak District National Park Authority",
    "brief": "The park authority does not permit river swimming unless signs on site allow it",
    "line": "The Peak District National Park Authority says river swimming is not permitted unless signs on site allow it in "
            "a marked area. Its page does not name this place, and we have not confirmed any such sign here.",
    "link": "https://www.peakdistrict.gov.uk/visiting/planning-your-visit/swimming"}

# General advice for the whole river, given in a press release of 8 June 2022: it names none of these places. Wallingford,
# Pangbourne, and Ham and Kingston are left out, because they are official bathing waters, so recognised swimming areas.
_THAMES = {
    "kind": "advice", "by": "Environment Agency", "checked": "2026-12-25",
    "brief": "The Environment Agency said in 2022 to swim in the Thames only at recognised places",
    "line": "The Environment Agency said in 2022 that swimming in the Thames should be confined to recognised swimming areas. "
            "This place is not an official bathing water. This is advice, not a ban.",
    "link": "https://www.gov.uk/government/news/environment-agency-warns-thames-users-to-stay-safe-on-the-river-this-summer"}

LOCAL_ADVICE: dict[str, dict] = {
    "thames-port-meadow": {
        "kind": "advice", "by": "Oxford City Council",
        "brief": "Oxford City Council advises against swimming here",
        "line": "Oxford City Council advises against swimming at Port Meadow, because of water quality risks and objects under "
                "the water. This is advice, not a ban.",
        "link": "https://www.oxford.gov.uk/portmeadow"},
    "osm-thames-long-bridges": {
        "kind": "advice", "by": "Oxford City Council",
        "brief": "Oxford City Council advises against swimming here",
        "line": "Oxford City Council advises against swimming at Longbridges, because of water quality risks, hidden depths and "
                "objects under the water. This is advice, not a ban.",
        "link": "https://www.oxford.gov.uk/directory-record/680/longbridges-nature-park"},
    "bw-ukj1402-11946": {
        "kind": "advice", "by": "Oxford City Council",
        "brief": "Oxford City Council says this stream is not suitable for bathing",
        "line": "Oxford City Council says the Wolvercote Mill Stream is not suitable for bathing, because tests since 2022 have "
                "repeatedly rated the water poor. This is advice, not a ban.",
        "link": "https://www.oxford.gov.uk/directory-record/2683/wolvercote-former-bathing-area"},
    "bw-ukd6300-40752": {
        "kind": "advice", "by": "Cheshire West and Chester Council",
        "brief": "The council does not encourage swimming in the River Dee",
        "line": "Cheshire West and Chester Council says swimming in the River Dee is not encouraged at present, because the "
                "river can contain sewage and pollution from farms or industry. This is advice, not a ban.",
        "link": "https://www.cheshirewestandchester.gov.uk/residents/leisure-parks-and-events/parks-and-open-spaces/river-dee"},
    "wharfe-bolton-abbey": {
        "kind": "advice", "by": "Bolton Abbey Estate",
        "brief": "The Bolton Abbey estate does not recommend swimming here",
        "line": "The Bolton Abbey estate does not recommend swimming in the Wharfe, because the river is fast, has strong "
                "undercurrents and can rise very quickly. This is advice, not a ban.",
        "link": "https://boltonabbey.com/your-visit/faqs/"},
    "great-ouse-houghton": {
        "kind": "advice", "by": "National Trust", "checked": "2026-10-26",   # the day of the copy read
        "brief": "The National Trust strongly advises against entering the water at Houghton Mill",
        "line": "The National Trust strongly advises against entering the water at Houghton Mill, because of strong currents from "
                "the sluice gates and mill machinery, and objects under the water. This is advice, not a ban.",
        "link": "https://www.nationaltrust.org.uk/visit/cambridgeshire/houghton-mill-and-waterclose-meadows/"
                "outdoor-activities-at-houghton-mill-and-waterclose-meadows"},
    "bw-ukg2100-36070": {
        "kind": "advice", "by": "Telford & Wrekin Council", "checked": "2026-12-25",
        "brief": "Telford & Wrekin Council says there is advice against bathing here",
        "line": "Telford & Wrekin Council says there is advice against bathing here, because the water is rated poor. This is "
                "advice, not a ban.",
        "link": "https://www.telford.gov.uk/health-protection/water-safety/health-and-safety-around-the-river"},
    "medway-tonbridge": {
        "kind": "advice", "by": "Environment Agency", "checked": "2026-11-13",   # the day of the copy read
        "brief": "The Environment Agency's 2013 river guide asks swimmers to use a swimming pool",
        "line": "The Environment Agency's guide to the River Medway asks people who want to swim to use a swimming pool. The guide "
                "is from 2013. This is advice, not a ban.",
        "link": "https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/289771/"
                "LIT_7923_c83d71.pdf"},
    # Advice for the whole council area: it does not name this place.
    "scot-tummel-linn": {
        "kind": "advice", "by": "Perth and Kinross Council", "checked": "2026-12-25",
        "brief": "The council's best advice is not to go into the water",
        "line": "Perth and Kinross Council says the best advice is not to go into the water. A small burn can become a fast "
                "rapid when a dam releases water. Its page does not name this place. This is advice, not a ban.",
        "link": "https://www.pkc.gov.uk/article/19209/Water-safety-advice"},
    **{sid: _THAMES for sid in ("thames-lechlade", "thames-buscot-weir", "thames-clifton-hampden", "thames-henley", "thames-hurley")},
    **{sid: _PEAK for sid in ("dove-dovedale", "derwent-slippery-stones", "osm-burbage-padley-gorge", "osm-wye-chee-dale",
                              "osm-dane-three-shires-head", "osm-lathkill-dale", "osm-bradford-youlgrave")},
    "hatchmere": {
        "kind": "restricted", "by": "Cheshire Wildlife Trust", "checked": "2026-12-23",
        "title": "Swimming is not allowed here",
        "brief": "Cheshire Wildlife Trust does not allow swimming here",
        "line": "Hatch Mere is a Cheshire Wildlife Trust nature reserve, and the Trust's rules say no swimming in the lake. It "
                "ended access for swimmers in November 2019, to protect public health and wildlife.",
        "link": "https://www.cheshirewildlifetrust.org.uk/nature-reserves/hatchmere"},
    "ladyburn-lake": {
        "kind": "ask", "by": "Northumberland County Council", "checked": "2027-01-01",
        "brief": "Ask at the visitor centre before swimming here",
        "line": "We suggest you ask at the visitor centre before you swim. Northumberland County Council offers watersports on this lake with "
                "a permit, and its park page does not mention swimming. We found no rule either way, so this is not a ban.",
        "link": "https://www.northumberland.gov.uk/parks/country-parks-visitor-centres-coastal-sites/druridge-bay-country-park-and-cafe"},
    "frome-tellisford-weir": {
        "kind": "request", "by": "ITV News",
        "brief": "A co-owner of the weir said in June 2022 that people should not swim here",
        "line": "In June 2022 a co-owner of Tellisford Weir told ITV News that people should not swim here, because the water is "
                "dirty. The report does not mention a ban. We found nothing newer, so whether you may swim today is not confirmed.",
        "link": "https://www.itv.com/news/westcountry/2022-06-18/owner-warns-of-somerset-beauty-spot-that-is-too-polluted-to-swim-in"},
    "avon-warleigh-weir": {
        "kind": "advice", "by": "Warleigh Weir Project", "checked": "2026-12-25",
        "brief": "The Warleigh Weir Project, which manages the site, says swimming here is dangerous",
        "line": "The Warleigh Weir Project, which manages this private land, says swimming here is dangerous and at your own risk. "
                "It lists sudden floods, snags under the water and banks that cannot be climbed, and says there are no lifeguards "
                "and no right of access across the field to the river. This is a warning, not a ban.",
        "link": "https://warleighweir.co.uk/safety/"},
    "dart-spitchwick": {
        "kind": "request", "by": "Totnes Today",
        "brief": "Signs from the estate asked people in September 2023 not to swim here",
        "line": "In September 2023 signs at Spitchwick asked people not to swim. The estate's owner told Totnes Today it was a "
                "request, not a ban, to protect the riverbanks and wildlife. We have not checked what the signs say now.",
        "link": "https://www.totnes-today.co.uk/news/mixed-messages-for-spitchwick-swimmers-637962"},
}

# Places whose guide has such words but where swimming is not advised against as a whole.
EXEMPT: dict[str, str] = {
    "bw-ukf1400-09750": "Colwick: swimming is allowed in the organised sessions, and its guide says so.",
}


def attach_local_advice(spots: list[dict]) -> int:
    """Each place's `local_advice`: {kind, by, brief, line, link, checked}. Returns how many got it."""
    n = 0
    for spot in spots:
        if (a := LOCAL_ADVICE.get(spot.get("id"))) and not spot.get("unlisted"):
            spot["local_advice"] = {"checked": CHECKED, **a}   # an entry read on a later day carries its own
            n += 1
    return n
