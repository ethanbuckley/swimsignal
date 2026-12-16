# Prototype B: immersive outdoor exploration

**Idea.** A field guide to the UK's swimming water that answers first. Every place reads in one order: the level in words with its mark, what to do, the issue time, then the place: its photo, its river, its overflows. Discovery leads into the forecast: low risk on Saturday, rivers, lakes, bathing waters, nothing monitored upstream (teal, "not a clean bill"), 13 areas, nearest a town.

**Type.** Archivo, one variable font (wdth 75–100, 52 KB): condensed and heavy for names and headings, like trail signage, and normal width for text. Newsreader italic (37 KB) for the words that belong to a place: photo captions and river lines. Both are SIL OFL (`fonts/OFL.txt`).

**Colour.** Warm paper and limestone, peat-navy ink, lake teal, freshwater blue for rain and rivers, a slate-and-paper map. Strong colour only for raised levels and official advice. The level mark is a ring filled by quarters, so it reads in greyscale. A barred ring means nothing monitored upstream, a dashed ring means no forecast, and the word is always beside the mark.

**Photos.** Never wider than about 480 CSS px. While a place is at high or very high risk, its photo shows without colour, and the page says why. The 33 places without a photo get their own water drawn from OS Open Rivers, with the traced path in teal where it exists.

**Strongest.**
- The place page: the answer card, then a row of four changes (since yesterday, the next five days, upstream now, how sure), then evidence with one glyph per kind of information: measured, live, modelled, forecast, past, official, experimental.
- The five-days chart: level bands, the issued index, and the three rain runs as ticks and a range.
- Official advice outranks the forecast everywhere, including a red square on the map.

**Weakest.**
- Shared grid clustering overlaps neighbouring clusters, and labels collide near zoom 9.
- The desktop home leans on a dense map.
- The place page is a long scroll on a phone.
- The certainty bars on the days page (3, 2, 1) are a qualitative order, not a measured confidence.
- Not checked: Safari, a screen reader, real geolocation.

**Found in the data and shared code.**
1. `SS.changeSince` compares history with `now.nowLevel`, not today's issued level. At 18 places this contradicts the headline: Sheep's Green says "Up from low risk yesterday" under "High risk: rated poor". The text also reads "since on Monday". I prefix "Sewage spills right now:" and drop "on".
2. `p.level` is not today's level: Wye at Hereford is "very high" there but low today. `SS.level(p)` with no day returns it.
3. In 205 of 428 day-1-to-4 points, the issued `risk` is outside its three `members` (Wharfe, Thursday: 0.355 against 0.44–0.71). My ranges include the issued value.
4. `SS.plainName` needs a "/": "NEAR SAWREY WwTW" becomes "Near Sawrey Wwtw storm overflow". A local `ovName` handles it.
5. Contributors are capped at 15, so Lune shows 15 of 26. Lakes have no water temperature. Windermere is missing from the Natural Earth lakes layer.
