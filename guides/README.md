# Practical guides

A spot's practical guide answers what the pollution forecast cannot: where to park, the path to the
water, where to get in and out, toilets, changing, fees and opening times. One file per spot,
`guides/<spot id>.toml`, written by hand. The build (`src/dipcast/guides.py`) checks each file,
attaches it to the spot in `site/data/spots.json`, and copies the photos it uses; the spot's page
draws it as the "Practical guide" tile (`src/dipcast/site/guide.js`). A spot without a file shows a
short tile asking swimmers what they know.

## The one rule: say who says so

Every fact and every photo is one of two kinds, and the page shows which, in words, beside it.

| `status` | Means | Needs | The page says |
| --- | --- | --- | --- |
| `confirmed` | The landowner's, operator's or council's own page says so, or someone from SwimSignal saw it on site | `source` (an https page) and `source_name` (who publishes it), or `seen` (the day), or both | "Verified: Example Council" with the page linked, under a first line giving the day it was checked, or "seen on site 20 Aug 2026" |
| `suggested` | A swimmer told us. Not checked | `from` (the name or initials they agreed to) and `on` (the day they told us, or swam) | "A swimmer's suggestion, from Sam, 12 Sept 2026. Not yet checked by SwimSignal." |

The file says `confirmed`, and the page says "Verified". "Verified" is the word the notes on a visit
use for a fact checked against an official source. There, "confirmed" means a swimmer saying a note
is still true.

A fact from a dated record rather than a page kept current, such as a Defra designation
consultation, is still `confirmed` with its `source`, and also has `source_date`, the record's month
as a quoted string (`source_date = "2026-02"`). The page then says "Source: Defra, February 2026."
instead of "Verified": the fact is as that record listed it, not a current check. Use it whenever the
fact's words say it is a listing from a past date. `tests/test_guides.py` fails any fact that says
"not a current check" without it.

Facts next to each other under one topic, with the same line, share it: the page shows it once, after
the last of them. A guide with more than five topics shows the first four, and "Show all" opens the
rest.

Things that are not a source: a wild-swimming directory, a blog, a review site, a map tag, a news
story (with one exception, below). A mapped footpath or a swim tag does not establish permission to swim (see `src/dipcast/access.py`).
When a suggestion is checked, change it to `confirmed` with its `source` or `seen`, and drop `from`
and `on`.

**An owner's warning in the news** (22 December 2026) is the exception. Where an owner has no page of their
own, a news report that quotes them may be the source of a warning or a request not to swim. It is never a
source for permission. Give `source_date`, so the page says "Source" with the month and not "Verified". Say in the
text when it was said and by whom, whether it was a ban or a request, and that it has not been checked since.

`checked` at the top is the day every `confirmed` fact in the file was last checked against its page.
Recheck the whole file when you change any fact; prices and hours change every season. The page
warns readers once a guide is more than a year old. A good time to recheck all of them is May,
before the season.

`how` is `desk` when the confirmed facts come from published pages only, and `visit` when someone
from SwimSignal checked them on site. The page's first line says which: "Checked 3 Oct 2026 from the
published pages linked below, not on site."

## The format

```toml
checked = 2026-10-03     # a bare date, no quotes
how = "desk"             # "desk" or "visit"

[[fact]]
topic = "parking"        # parking, transport, path, entry, exit, toilets, changing, fees, hours, rules
text = "Pay and display car park on Denton Road, a few minutes' walk from the river."
status = "confirmed"
source = "https://www.example.gov.uk/ilkley-bathing"
source_name = "Bradford Council"
lat = 53.9317            # optional: adds an "On a map" link (OpenStreetMap). Only from the source, or seen
lon = -1.8163

[[fact]]
topic = "toilets"
text = "Defra's February 2026 designation consultation listed public toilets near the site. This is a February 2026 listing, not a current check."
status = "confirmed"
source = "https://consult.defra.gov.uk/example.pdf"
source_name = "Defra"
source_date = "2026-02"  # a dated record's month: the page says "Source", not "Verified"

[[fact]]
topic = "entry"
text = "Shallow shingle on the south bank, upstream of the stepping stones."
status = "suggested"
from = "Sam R."
on = 2026-09-12
```

Topics and their headings on the page, in this order: `parking` Parking, `transport` Bus and train, `path` Path to the water,
`entry` Getting in, `exit` Getting out, `toilets` Toilets, `changing` Changing, `fees` Fees and booking,
`hours` Opening times, `rules` Who can swim; then, for boats and boards, `launch` Launching a boat or board,
`carry` Carrying to the water and `paddle` Paddling here (where you may land, zones to keep out of). A topic with
no fact is listed under "Not in this guide yet", so a reader takes it as unknown rather than as none; the three
paddling topics are not, since most spots are swim spots, and nor is `transport`, which came later (30 October
2026): listing it on every guide written before it would add the same gap to all of them. Write "There are no toilets"
only when a source says so.

`no_paddling = true` goes on a confirmed `paddle` fact where canoes, kayaks and paddleboards are not allowed, permits are
suspended, or the owner says they are not encouraged. Plan a swim then never suggests the place for a paddle or a board, and lists
it apart with the fact's words. Leave it out where a permit is needed and can be had.

`closed = "10-01 to 04-30"` goes on the confirmed `hours` fact that says when a place is closed to swimmers: two days of the year,
both closed, every year. Plan a swim never suggests the place on one, and lists it apart with the fact's words. Where the
next opening day is not known, write `closed = "from 2026-09-28"`: the place stays out of suggestions until someone changes the guide, so
recheck each of these in early spring. `terms = true`, on a confirmed `hours` or `rules` fact, marks who may swim or only when (members,
women, booked sessions). It hides nothing: Plan prints the words beside the place.

`danger = "The council warns of strong currents and hidden rocks here."` goes on a confirmed `entry` fact that names a danger in the
water. It is one short line, at most 170 characters, shown above the forecast on the place's page with its source, so a phone reader
sees it without a tap. The fact's own `text` can say more. Name only dangers the source names, and say where the source speaks of a
wider area and not this place. The source is a page from a coroner, the council, the park authority or the fire service. Do not
mention a death: no guide's words do (Ethan, 26 December 2026). A place without such a line has not been shown to be safe.

`transport` is getting there without a car: a rail or bus operator's own page, or a council's or transport authority's
timetable. Say what the page says (the station, the route, the usual journey time) and, as for parking, whether it
names the swim spot; most do not. A journey planner such as Traveline is a link, not a source: it computes a
journey rather than saying a fact. The arrival guide (`?arrive=1` on a spot's page, `src/dipcast/site/arrive.js`,
docs/ARRIVAL-GUIDE-2026-10.md) shows the topics as a journey and lists `transport` as unknown where a guide lacks it.

There is no free text without a source: every sentence on the tile is a fact with its status, or
the page's own words. Keep each fact to one or two plain sentences (400 characters at most). Put prices and hours in the
words the page uses, with the season they apply to.

## Photos

Photos make entry and exit points findable: a numbered label on the picture, the same number in the
list under it.

1. Take the photo on site, or have the swimmer's agreement in writing (the email they sent it with)
   that they took it, that it may be published with their credit, and that anyone recognisable in it
   is happy to be online. Or use a historical photo from Geograph (below, "Historical photos").
2. Prepare it. This turns it upright, shrinks it to 1600 px on the long side, and removes everything
   else in the file, including where it was taken and the phone's details:

   ```
   uv run --with pillow python scripts/guide_photo.py ~/Downloads/IMG_1234.jpg cromwheel-shingle.jpg
   ```

   It saves `guides/photos/cromwheel-shingle.jpg` and prints the lines to paste, with the size filled in.
3. Paste and fill in:

   ```toml
   [[photo]]
   file = "cromwheel-shingle.jpg"
   width = 1600
   height = 1200
   topic = "entry"   # the topic it shows, or "overview" for the whole place
   caption = "The shingle beach from the riverside path, looking upstream."
   credit = "Ethan Buckley"
   taken = 2026-08-20
   status = "confirmed"
   seen = 2026-08-20

   [[photo.label]]
   x = 32        # per cent across the photo, from the left
   y = 70        # per cent down, from the top
   text = "Shingle: the easiest way in"

   [[photo.label]]
   x = 71
   y = 58
   text = "Steps up to the path"
   ```

   A swimmer's photo is `status = "suggested"` with `from` and `on`; the page then says the labels are
   theirs and not checked. Up to six photos a guide and nine labels a photo. To find `x` and `y`,
   open the photo in Preview, hover over the point and read its position against the size.

Every photo names the `topic` it shows: one of the topics above, or `overview`. The arrival guide
(`?arrive=1`) puts a photo in its own step only, so an overview never stands in for a missing photo of
the path, the way in or the way out.

After adding or changing a place's opening photo, run `scripts/photo_sizes.py` (its first lines say how): the pages take
a row's small picture and the wide ones from `guides/photos/sizes/`, and fall back to the file above without them.

### Historical photos (30 October 2026)

A third kind, besides SwimSignal's and a swimmer's: a photo someone else published under an open licence.
For now that is Geograph (geograph.org.uk), whose photos are under CC BY-SA 2.0: they may be reused with
the photographer's credit, and a changed copy must be under the same licence. Ethan's reviewer checked
Geograph's terms and the licence's deed before this was allowed.

From 31 December 2026 Wikimedia Commons is a publisher too, for places Geograph's candidates did not show. The
licences allowed are those in `guides.py`, `LICENCES`: CC BY 2.0 and CC BY-SA 2.0, 3.0 and 4.0, each of which
allows commercial use with the photographer's credit. Read the file's own page on Commons for the licence and
the photographer, and look at the picture.

- Use one only when its place and what it shows are checked against the photo's title, its words, its
  grid reference and the picture itself, and against an official page (the Environment Agency's
  profile, the council's leaflet). Say in the pull request how.
- Download the 640 px copy into a new, empty folder of its own and prepare it with
  `scripts/guide_photo.py` as above (run Python with `-I` on downloaded files). It does not enlarge a
  small photo.
- No labels: a label would be SwimSignal's word for where to go, at a place with no on-site check
  recorded. The caption describes what the picture shows, not what to do there.

```toml
[[photo]]
file = "cromwheel-gravel-bridge-2023.jpg"
width = 640
height = 480
topic = "entry"
caption = "Gravel at the water's edge, with the suspension bridge downstream of it, in May 2023."
credit = "Oliver Dixon"            # the photographer, as Geograph names them
taken = 2023-05-16                 # the day taken, as Geograph gives it
status = "historical"
title = "Foot suspension bridge over the River Wharfe"   # the photo's own title
source = "https://www.geograph.org.uk/photo/7486475"
source_name = "Geograph"
licence = "https://creativecommons.org/licenses/by-sa/2.0/"   # the deed's exact link
changes = "Re-encoded as a JPEG at the same size, 640 x 480, with all metadata removed."
```

A guide may hold a historical photo and no facts yet (10 November 2026: 108 spots got one this way, see
`guides/photo-candidates/README.md`). Its tile then says "No facts checked here yet: only a photo of the place,
below." and lists every topic under "Not in this guide yet". It still needs `checked` (the day the photo was chosen)
and `how = "desk"`. A guide with neither a fact nor a photo is an error.

The page says "Historical photo by Oliver Dixon, taken 16 May 2023", links the title to its page and
the licence to its deed, gives the changes, says the copy here is under the same licence, and says
beside it that it is not SwimSignal's and shows that day only: not today's access, permission, water
level or conditions. It never says "Verified" or "seen on site".

## A spot's opening

`guides/openings/openings.toml` holds a short opening for the most-visited spots: one or two sentences of plain fact about the
place, with the pages they come from and the day they were read. The build adds a sentence on the overflows upstream
from its own trace. Same rule as a guide: every fact says who says so. The file's head has the format and the rules;
`uv run pytest -q tests/test_openings.py` checks it.

## Where facts come from

- Swimmers send details and photos from the "Tell us" link on the tile, which opens the feedback form
  set to "Add to or correct a spot's practical guide". It arrives as an email to hello@swimsignal.co.uk.
- Before publishing a swimmer's name, use only what they asked to be credited as. With no answer, use
  "a swimmer" and the day.
- Check a file before a pull request: `uv run pytest -q tests/test_guides.py` lists anything wrong,
  file by file. A file that fails is left out of the published site with a warning, and the forecasts
  still publish.
