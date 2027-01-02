# Links to live webcams (26 December 2026)

A "Live webcam" row, first under "In the water", on 24 places' pages: 21 beaches, Coniston, Ullswater at Glenridding and
the Thames at Kingston. Behind `DIPCAST_WEBCAMS`, off. Turning it on is Ethan's decision.

- **A link and words only.** It opens the operator's own public page in a new tab. No picture, player or script of theirs is
  on our pages, and our pages ask their site for nothing (docs/DESIGN.md, rule 8).
- **No page says a camera works now.** It says the day one last did.
- **The list** is `data/raw/webcams.json`: the place, who has the camera, its page, what it shows, and each check.
- All 24 are on Camsecure. Its terms (read 25 December 2026) say nothing about linking. They forbid copying without written
  consent, and allow a player on another site only where the camera's owner has switched that on.

## How the 24 were chosen

111 Camsecure pages near listed places were opened on 25 December after dark and 26 December in daylight. A camera is on the
list if it was playing, showed the water at or beside the place, and nobody came close enough to recognise. It was a wet
winter morning, so look again on a busy summer day.

## When a camera stops

| What the checks found | The page shows |
| --- | --- |
| A picture at the last check | The row, with the day |
| No picture at the last check | "No picture", the day, and the link to try |
| No picture at two checks in a row | No row |
| No check for 21 days | No row |
| A picture again | The row comes back |
| Its owner asks us to stop, or closes it (`"retired": true`) | No row |

## Before it is switched on

- **The weekly check must run.** `node scripts/check_webcams.cjs` opens each page and adds the day's answer to the list, which
  is then committed. It takes about three minutes. Nothing runs it yet. Without it every row goes on 17 January 2027.
- The check spots Camsecure's "Offline" and "Channel not active" screens, which play as videos. It cannot tell a badly blurred
  view, so a person should open the 24 about once a month.
