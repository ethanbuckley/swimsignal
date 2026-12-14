# Posts on the Facebook Page on their own

Code: `src/dipcast/autopost.py`, `scripts/autopost.py`, `scripts/fetch_post_photos.py`, `tests/test_autopost.py`.
Posting is off. Nothing in the repository sets `DIPCAST_AUTOPOST`, and a test checks the workflows and scripts for it.
The job that would post is a patch Ethan applies himself (`docs/autopost-page-post.patch`, below).

## What it does

From one forecast issue (the issued-forecast history, `issued-YYYY-MM.parquet` in the state, so a post says what
each place's page said at that issue), it looks for something worth a post in a region:

| Kind | When |
|---|---|
| rise | A place low or moderate now goes to high risk or above tomorrow or the day after, and the issue about 18 hours earlier did not have it high on that date. Two places in a region, or one where a region has three or fewer. A level held by a "poor" rating or official advice never counts. |
| storm | Overflows discharging upstream now at 30% or more of a region's places: three or more of them (or half), and one place with two or more running. |
| clearing | A place at high risk now that the model has back to low within 36 hours if nothing new spills, and low every day after. |
| weekend | Thursday or Friday: places low risk on both days, with the ones at high risk named. |
| week | Sunday: places low risk on all five days. |

Then it picks at most one post a UK day, from the first issue between 17:00 and 22:00 UK time, best score first,
after these limits read from the post log: a region at most every 2 days, the same kind in a region every 5, a place
pictured every 7. Scotland is left out while its forecast is a trial.

The caption follows Ethan's hand-made posts of 13 and 14 December (`swimsignal-private/outreach/posts-2026-12-14/
CAPTIONS.md`): 80 to 120 words, the useful fact first, one small human line (the sunset there that day, the driest
day, or a plain line like "Bring the flask."), the site named once ("the site I've been building" or close to it),
one caveat, a question about the reader's own swimming, and the link on its own line last. No name, no "safe" or
"clean", and every level word followed by "risk": a check refuses a caption that breaks that, and the next candidate
is tried. Place names are left out of that check, so "Low Force" is not read as a level.

No sentence of a caption may repeat one used in the last 90 days. Each sentence has several wordings (14 for the line
naming the site, about 20 questions, 10 explanations of what an overflow is), and most carry a place's name or a
number. If a sentence the post needs has no unused wording left, the post is held, never repeated. A test makes 28
daily storm posts across five regions, the four-week trial at the most repetitive: none is held and no sentence
repeats.

The picture is 1080 x 1350, laid out as `swimsignal-private/outreach/posts-2026-12-14/build/make.py` does: the
place's Geograph photo (its guide's opening photo) over a white panel. The panel has the name with its river on the
same line, one coloured level line, a sentence, four days as bars under "Sewage spill risk this week" (or "Sewage
spill risk, Friday to Monday" when the days run into the next week), and the address with the photo's credit
beside it. A place without a photo gets the big-figure card on the pale ground. 109 of the 141 forecast places have
a photo. DESIGN.md, "Posts on the Page on their own", marks each choice.

## Larger photos

The guides keep each photo at 640 px, which looks soft across a 1,080 px picture. `scripts/fetch_post_photos.py` asks
Geograph for the 1,024 px copy the photographer uploaded (its address comes from Geograph's oEmbed answer), then
Wikimedia Commons' copy of the same Geograph photo, and keeps the larger, at most 1,600 px wide. The credit and
licence are the guide's own (CC BY-SA 2.0), written to `manifest.json` beside the photos.

Sized first: two to five requests a place, one a second to each host. Run on 14 December for all 109 places: about
four minutes, 17 MB. 77 got a larger copy (65 from Geograph, 12 from Commons); 32 have none over 640 px and keep the
guide's. The copy for local runs is `swimsignal-private/post-photos/` (pass `--photos` to `scripts/autopost.py`).

The posting job does not need that folder. With `--fetch-photo` it asks for the larger copy of the one photo it is
about to use: two requests a day. If Geograph does not answer, the picture uses the guide's copy and the post still
goes. Nothing is published to a release for this.

## The dry run, 1 to 14 December 2026 (second version)

Run again on 14 December after the change to the hand-made style, over the same file (SHA-256 beb15090..., unchanged
after the run) and with the larger photos. The same 8 posts on the same days: 4 December storm in the South West,
5 storm Thames Valley, 6 week Lake District, 9 rise Lancashire, 10 weekend Lake District, 11 weekend East of
England, 12 storm Lake District, 13 clearing East of England. Captions run 83 to 111 words with the link. No sentence
repeats, and slopcheck flags nothing. 14 December's evening issue had not run by 13:30 UTC. The posts are in
`swimsignal-private/outreach/autopost-dry-run-2026-12-14-v2/`, and a sheet puts each next to the first version's.

## The first dry run, 1 to 14 December 2026

```
PYTHONPATH=src DIPCAST_ROOT=$PWD DIPCAST_STATE=<scratch> DIPCAST_CACHE=<scratch> \
  python scripts/autopost.py dry-run --issued <folder with issued-2026-12.parquet> \
  --from 2026-12-01 --to 2026-12-14 --out <folder>
```

Run on 14 December from a copy of the state release's `issued-2026-12.parquet` (SHA-256 beb15090..., unchanged
after the run). Result: 8 posts on 10 days that had an evening issue. 1 to 3 December have none kept (one or two
issues a day, none in the evening), and 14 December's evening issue had not run. 7 and 8 December met no trigger.
No sentence repeated across the 8. Captions run 61 to 94 words. The posts, pictures, log and a contact sheet are in
`swimsignal-private/outreach/autopost-dry-run-2026-12-14/`.

## Where posting would run

In the site workflow, as its own job after the deploy, so a post never links to a forecast the site is not showing
yet, and a failed post never fails the site. Not on the Mac: launchd misses runs while it sleeps. Not in the push
Worker: it cannot draw the picture, and it would need the issued history it does not have.

The job is `docs/autopost-page-post.patch`, for Ethan to apply (the GitHub token the sessions use cannot change
workflow files). It adds two things to `.github/workflows/site.yml`:

- a step at the end of the build job that hands the month's issued-forecast files to the new job as an artifact,
  only while the repository variable `DIPCAST_AUTOPOST` is `page`;
- a job `page-post` after the deploy (GitHub Pages or Cloudflare, whichever ran). It reads the post log from the
  state release, runs `scripts/autopost.py today --post --fetch-photo`, writes the log back, and keeps the picture
  with the run for 30 days. A run that cannot read the log stops, rather than risk a second post that day.

The site's tests pass with the patch applied and without it.

The log goes back to the state release after every run, so a lost cache cannot mean a second post the same day
(`--also-log` reads another copy too). The log is public with the release. It holds only the posts' own captions.

## What Meta needs

Checked on Meta's developer pages on 14 December 2026 (Graph API v27.0, released 4 November 2026):

- **The call.** `POST https://graph.facebook.com/v27.0/{page-id}/photos` with the picture as a multipart file,
  `caption` and `published=true`, and a Page access token. The reference page marks `message` as deprecated in
  favour of `caption`; the posts guide still shows `message`. The code sends `caption`. A first test settles it.
  Files up to 10 MB; the pictures are about 1 MB.
- **Permissions.** `pages_manage_posts`, `pages_read_engagement`, `pages_show_list`, and the CREATE_CONTENT task on
  the Page (an admin has it).
- **App Review.** Not needed for this. Meta gives every app Standard Access, which works for people with a role on
  the app. You would be the app's admin and the Page's admin. Business Verification and Live mode are for Advanced
  Access, which is for other people's Pages. That this works in Development mode is my reading of Meta's access-level
  page, not something Meta states for this exact case. The unpublished test in step 4 settles it.
- **Expiry.** A user token from the Graph API Explorer lasts an hour or two; a long-lived one about 60 days. A Page
  token got with a long-lived user token has no expiry date. It stops working if you change your Facebook password,
  lose your admin role on the Page, or remove the app (error subcodes 460, 492, 458). Then the post fails, the job
  prints Meta's message, and nothing posts until a new token is stored. A system user token in Business Manager also
  never expires, but needs App Review and Business Verification. Not worth it for one Page.
- **Rate limits.** No posts-a-day limit is documented. One a day is far below the call limits.
- **Groups.** An app cannot post into Facebook groups. Meta removed the Groups API and `publish_to_groups` on
  22 April 2024. Group posts stay by hand.
- **AI label.** The captions and pictures are written by code from data, not made by an AI model, so the label does
  not apply. Since v27.0 a Page post can be labelled after it is made (`is_ai_generated` on the post), if that ever
  changes.

## Steps only Ethan can take

1. **Make the app.** At developers.facebook.com, My Apps, Create app. Pick the use case for managing a Page (its
   exact name on the form is not checked). You'll know it worked when the app's dashboard shows an App ID and
   "Development" mode.
2. **Get a Page token that does not expire.** In the Graph API Explorer (developers.facebook.com/tools/explorer),
   pick the app, add `pages_manage_posts`, `pages_read_engagement` and `pages_show_list`, press Generate Access Token
   and tick the SwimSignal Page. Paste that token into the Access Token Debugger
   (developers.facebook.com/tools/debug/accesstoken) and press "Extend Access Token". Back in the Explorer, with the
   extended token, run `GET me/accounts`. Copy the SwimSignal row's `access_token` and `id`. You'll know it worked
   when the Debugger shows that token as Type "Page" and Expires "Never". The likely mistake: copying the user token
   from the Explorer's box instead of the Page token from `me/accounts`. The Debugger then says Type "User".
3. **Store it.** github.com/ethanbuckley/swimsignal, Settings, Secrets and variables, Actions, New repository secret:
   `FB_PAGE_TOKEN` (the token) and `FB_PAGE_ID` (the id). You'll know it worked when both names are listed. Never
   paste the token into a chat, an issue, a commit or a file in the repository: the repository is public.
4. **Test it unpublished, on your Mac.** In Terminal, in the repository, with the token in your shell only for that
   command:
   `DIPCAST_AUTOPOST=page FB_PAGE_ID=<id> FB_PAGE_TOKEN=<token> PYTHONPATH=src .venv/bin/python scripts/autopost.py today --issued <folder with this month's issued-*.parquet> --log /tmp/autopost-test.json --out /tmp/autopost-test --photos ../swimsignal-private/post-photos --post --unpublished`
   It prints a line with `"status": "unpublished-test"` and a post id. The photo shows in the Page's Meta Business
   Suite content list as unpublished, and nowhere public. If it prints "post refused", Meta's message follows. If it
   prints "no post today", nothing met a trigger that evening: try again after 17:00 UK another day.
5. **Add the job.** In Terminal, in your checkout of main, after this PR is merged:
   `git pull && git checkout -b page-post-job && git apply docs/autopost-page-post.patch && git commit -am "Add the Page post job" && git push -u origin page-post-job`,
   then open the PR on GitHub and merge it once its checks pass. You'll know it worked when `git apply` prints
   nothing and `git diff main --stat` shows only `.github/workflows/site.yml`. The likely mistake: running it in a
   worktree whose branch is behind main, where the patch does not apply ("patch does not apply"). Pull first.
   Nothing posts yet: the job does not run until step 6.
6. **Switch it on.** Settings, Secrets and variables, Actions, Variables, New repository variable: `DIPCAST_AUTOPOST`,
   value `page`. You'll know it is on when an evening run of the site workflow (after 17:00 UK) has a `page-post` job
   whose "Post to the Page" step prints `"status": "posted"`, and the post is on the Page. Most runs print "no post
   today": one post a UK day at most. To stop it, delete the variable.
   For the four-week trial, put a reminder in your calendar for four weeks on to decide whether to keep it.

## WhatsApp Channels

There is no API to post to a WhatsApp Channel. Meta's Cloud API feature table lists Channels as "Not supported", and
the WhatsApp platform changelog has no Channels entry. Some third-party gateways claim to do it; they work outside
Meta's API and put the WhatsApp account at risk of a ban. A Channel would stay by hand: the Page post's picture and
caption can be pasted into it.

## What it cannot do

- Page posts reach the Page's followers. The visits in November came from posts in groups, which this cannot make.
  A Page post can be shared into a group by hand in two taps, so this saves writing, not posting.
- A post has no opinion or story of yours. It has one useful line drawn from the data instead.
- It does not know about events (a swim, a festival) or the sea: the triggers read the river and lake forecast only.
