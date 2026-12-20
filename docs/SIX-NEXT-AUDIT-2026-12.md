# Audit of the local six-next branch, December 2026

Audited 19 December 2026 against `main` at 89fefb7b. The branch is `research/pilot-readiness-20261217` in a local
checkout (head dc3ccec3). It has 46 commits that are on no remote. They branch from main at 0846d553, 16 December.
This audit only read that checkout. Nothing was written to it.

## Result in one paragraph

The 46 commits add 555 files under `research/swimsignal-2026-12/` (13.4 MB, none on `main`) and edit the research
recovery register in 24 commits. Of the 555 files, 189 are byte-identical to files on private ProjectGalileo
branches and 24 more exist only inside a zip on one of them. 342 files (9.1 MB) are preserved nowhere I could find.
All of the research files are labelled private development work, and none belongs in this public repo. The one
public item is the register text (about 94 lines), which this PR adds with its broken local links removed.

## Method

1. Listed every file each commit touched (`git log --numstat`) and took each path's final blob.
2. Compared blob hashes against every branch of this repo (`git rev-list --objects --remotes=origin`, 1,045 branches
   after a fetch on 19 December): no match. `research/wharfe-validation-20261216` does not exist on origin, so it
   could not be compared.
3. Compared blob hashes against the 14 branches of ProjectGalileo that the GitHub tree API listed (read only, no
   clone): `main` and 13 `research/*` branches. A match means identical bytes.
4. Unpacked `research/swimsignal-2026-12/SwimSignal-research.zip` from the branch
   `research/swimsignal-backup-20261216`, in a scratch directory, and hashed its 27 files. Its hash equals the
   zip in the local `github-backup` folder.

An exact-bytes test misses a file that exists privately in a changed form. The 342 "not preserved" files may
overlap in substance with `research/early-notice/` on ProjectGalileo, which holds later versions of some of this
work under other names. I could not check that without opening each file. Treat 342 as an upper bound.

## Classes

- a: preserved elsewhere (same bytes on a ProjectGalileo branch, or inside the backup zip).
- b-public: useful, not preserved, passes the privacy screen, belongs here. Only the register text.
- b-private: useful, not preserved, labelled private development. Belongs in ProjectGalileo.
- c: superseded or noise. None found. No path is deleted by a later commit. I did not test for near-duplicate files.

File counts: 189 in ProjectGalileo branches, 24 zip-only, 342 not preserved, 1 register file (24 commits).
Commit counts by their research files: 3 all preserved (a), 19 part preserved and part not, 8 not preserved at all,
16 touch only the register. 8 of the 46 touch both research files and the register.

Where the 342 sit, by folder: upstream 21, spill_pooling 21, six_capture 18, replication 15, spill_state 15,
regional_replay 14, six_trial 13, six_hour 12, spill_memory 11, flow_quantiles 10, hourly 10, shadow 10, plus 33
smaller folders. The largest files are `flow_quantiles/Scores.csv` (3.4 MB) and `onset/Years.csv` (2.0 MB).
`gauge_fallback` (49 files) and `peak_notice` (84 of 85) are fully preserved on `research/galileo-pilot-20261217`
and `research/galileo-peak-notice-20261217`.

## Privacy screen

Searched every added line for keys, tokens, emails and local paths.

- Credentials, tokens, keys: none. (The word "token" appears only in the register, as a data term.)
- Email addresses: none. The one regex hit is Python code (`clf.intercept_[0]`).
- Local paths: `research/swimsignal-2026-12/README.md` and `wharfe/README.md` name a local project folder.
  Not for publication. The register diff had no local paths.
- EA consents register: no mention and no overflow join data. Nothing here conflicts with the internal-use limit.
- Company spill data: results are scores and counts per outlet, and the frozen manifests I opened list hashed ids. They
  are derived from company event data. Southern Water, Thames Water and the other English companies are named in
  `regional_replay`, `six_hour`, `six_capture`, `six_trial`, `spill_pooling` and `integration`. LICENSE-DATA.md
  covers the English company layers and EA records used elsewhere in this repo. It says nothing about these
  derived per-outlet tables, so check licences before publishing any of them.
- Private-labelled: nearly every README, readout and HTML page in the folder says "Private historical
  development". `six_capture` holds an adapter for a private input capture, disabled unless
  `SWIMSIGNAL_PRIVATE_CAPTURE=1`. It contains code only, with no captured data.
- Third-party data embedded: `burnsall/Burnsall.html` and `explorer/Wharfe.html` embed iWharfe records (UKCEH,
  OGL v3.0, credited in the page). These pages are preserved in the backup zip, so they stay out of this PR.
- The register text names private ProjectGalileo URLs. The register on `main` already does this (six other docs do
  too). The links open only for the repo owner.

## What this PR changes

- Adds this file.
- Adds the 17 and 18 December register paragraphs (a new section in `RESEARCH-RECOVERY-2026-10.md`). Six links to
  folders that exist only in the local checkout are turned into the plain words "local, unpublished". The figures
  were copied from the checkout and have not been re-run. The section says so.
- No research files, data, tools or pages are added.

## Left out on purpose

- Tools in `sample_time`, `wharfe` and `calibration`: small, tested and free of private data, but already in the
  backup zip. Restoring them as public scripts would also need their paths and pinned commit rewritten. Say if you
  want that as a separate PR.
- `ensemble` scorer: it checks the frozen weather trial. Keep it with the private work until the trial's score date.
- Burnsall and Explorer pages: preserved in the zip, built on a local data layout, not wanted on the public site.

## Private destination

Import the 342 files (or the whole `research/swimsignal-2026-12/` folder, which is simpler and harmless) into a new
branch of ProjectGalileo. Nothing has been pushed. Steps, with `SIXNEXT` the local six-next checkout and `GALILEO`
a clone of ProjectGalileo:

```sh
cd "$GALILEO"
git fetch origin main
git worktree add ../galileo-six-next-recovery -b research/six-next-recovery-20261219 origin/main
mkdir -p ../galileo-six-next-recovery/research/six-next-recovery
git -C "$SIXNEXT" archive HEAD research/swimsignal-2026-12 | tar -x -C ../galileo-six-next-recovery/research/six-next-recovery
cd ../galileo-six-next-recovery
git add research/six-next-recovery
git commit -m "Keep the six-next research checkpoint of 17 and 18 December"
git push -u origin research/six-next-recovery-20261219
```

`git archive` only reads the source checkout. Check afterwards that the new branch lists the files, and that no
public repo ref was touched.

## Per commit

Columns: files touched, class, where preserved, privacy flag, recommended destination.

| Commit | Subject | Files | Class | Where preserved | Privacy flag | Destination |
|---|---|---|---|---|---|---|
| `d3eb1278` | Add offline SwimSignal validation tools and historical Burnsall replay | 27 | a + b-private | 24 file(s) only inside the zip on ProjectGalileo research/swimsignal-backup-20261216; 3 file(s) not preserved | labelled private development; README holds local paths; Burnsall page embeds credited OGL iWharfe data | private ProjectGalileo |
| `39c9d272` | Add offline Wharfe Explorer, skill decomposition and weather-event diagnostics | 18 | a + b-private | 3 file(s) in ProjectGalileo branches; 15 file(s) not preserved | labelled private development | private ProjectGalileo |
| `4fd578d7` | Test upstream flow and one-day delays on eight years of Wharfe data | 7 | a + b-private | 1 file(s) in ProjectGalileo branches; 6 file(s) not preserved | labelled private development | private ProjectGalileo |
| `5248f059` | Compare next-day flow on 179 gauge pairs and build British river atlas | 11 | a + b-private | 2 file(s) in ProjectGalileo branches; 9 file(s) not preserved | labelled private development | private ProjectGalileo |
| `739cc9e0` | Evaluate second upstream feeds with matched dates, delays and outage fallback | 11 | a + b-private | 2 file(s) in ProjectGalileo branches; 9 file(s) not preserved | labelled private development | private ProjectGalileo |
| `4c56645d` | Benchmark Wharfe hourly graph, reporting delays and peak trade-offs; add weather adapter and quality audit | 27 | a + b-private | 3 file(s) in ProjectGalileo branches; 24 file(s) not preserved | labelled private development | private ProjectGalileo |
| `467165e4` | Compare ten hourly river systems, test graph ordering and measure event timing, rain and quality coverage | 32 | a + b-private | 3 file(s) in ProjectGalileo branches; 29 file(s) not preserved | labelled private development | private ProjectGalileo |
| `792c1eca` | Freeze 12 additional hourly pairs and 6-hour primary comparison before retrieval | 3 | b-private | 3 file(s) not preserved | labelled private development | private ProjectGalileo |
| `425f5079` | Replicate hourly flow forecasts across 12 further pairs, audit warning lead and test offline receipt ledger | 111 | a + b-private | 7 file(s) in ProjectGalileo branches; 104 file(s) not preserved | labelled private development | private ProjectGalileo |
| `3ece4b8c` | Test rain memory and seasonal calibration against United Utilities spill starts | 11 | b-private | 11 file(s) not preserved | labelled private development; company spill data derived, licence check before any publishing | private ProjectGalileo |
| `4120f98d` | Record Wharfe and historical spill comparison designs before model scoring | 2 | a + b-private | 1 file(s) in ProjectGalileo branches; 1 file(s) not preserved | labelled private development; company spill data derived, licence check before any publishing | private ProjectGalileo |
| `281daf5c` | Specify retrospective status and continuation diagnostics before scoring | 1 | b-private | 1 file(s) not preserved | labelled private development; company spill data derived, licence check before any publishing | private ProjectGalileo |
| `3bf77a98` | Set the outlet polling replay contract before fitting | 1 | b-private | 1 file(s) not preserved | labelled private development; company spill data derived, licence check before any publishing | private ProjectGalileo |
| `b5bf6dbe` | Set the multi-operator six-hour status replay and date cut | 1 | a | 1 file(s) in ProjectGalileo branches | labelled private development; company spill data derived, licence check before any publishing | drop (already preserved) |
| `2d4a651d` | Connect gauges and spill archives, replay status across seven operators and freeze offline six-hour scorers | 68 | a + b-private | 10 file(s) in ProjectGalileo branches; 58 file(s) not preserved | labelled private development; company spill data derived, licence check before any publishing | private ProjectGalileo |
| `d9665c25` | Rehearse six-hour decisions and test chronological probability calibration | 16 | a + b-private, b-public (register) | 2 file(s) in ProjectGalileo branches; 13 file(s) not preserved; register text not on main | labelled private development; company spill data derived, licence check before any publishing; register text links private repo URLs | public: register paragraph (this PR); private ProjectGalileo |
| `df95d98a` | Capture private current-run weather and status inputs and test advance decision timing | 15 | a + b-private, b-public (register) | 2 file(s) in ProjectGalileo branches; 12 file(s) not preserved; register text not on main | labelled private development; company spill data derived, licence check before any publishing; private capture code (disabled adapter); register text links private repo URLs | public: register paragraph (this PR); private ProjectGalileo |
| `e48ac716` | Define delayed flow interval and direct onset studies and fit quantiles | 4 | a + b-private | 3 file(s) in ProjectGalileo branches; 1 file(s) not preserved | labelled private development | private ProjectGalileo |
| `d061bfe2` | Freeze geographic replication and onset evaluation before additional hourly retrieval | 4 | a + b-private | 2 file(s) in ProjectGalileo branches; 2 file(s) not preserved | labelled private development | private ProjectGalileo |
| `6a051ab4` | Fix spill probability calibration comparisons before scoring | 1 | b-private | 1 file(s) not preserved | labelled private development; company spill data derived, licence check before any publishing | private ProjectGalileo |
| `9540e785` | Define panel-held-out transfer comparison for rare high-flow episodes | 1 | b-private | 1 file(s) not preserved | labelled private development | private ProjectGalileo |
| `8608bfbe` | Specify previous-year-only spill calibration sensitivity | 1 | b-private | 1 file(s) not preserved | labelled private development; company spill data derived, licence check before any publishing | private ProjectGalileo |
| `3d6d0a7c` | Verify delayed flow ranges, event alerts, spill correction and private capture readiness | 65 | a + b-private, b-public (register) | 15 file(s) in ProjectGalileo branches; 49 file(s) not preserved; register text not on main | labelled private development; company spill data derived, licence check before any publishing; private capture code (disabled adapter); register text links private repo URLs | public: register paragraph (this PR); private ProjectGalileo |
| `da95b81b` | Check original gauge receipts against the paired replay inputs and flag unresolved overlap | 6 | a + b-private | 4 file(s) in ProjectGalileo branches; 2 file(s) not preserved | labelled private development; company spill data derived, licence check before any publishing | private ProjectGalileo |
| `5256a312` | Exercise the Dove availability notice during every dashboard filter change | 1 | b-private | 1 file(s) not preserved | labelled private development; company spill data derived, licence check before any publishing | private ProjectGalileo |
| `463b142c` | Evaluate delayed and missing gauge inputs with a verified six-route historical replay | 47 | a, b-public (register) | 46 file(s) in ProjectGalileo branches; register text not on main | labelled private development; register text links private repo URLs | public: register paragraph (this PR); drop (already preserved) |
| `1727255f` | Exercise late receipts at clock changes and verify release totals | 5 | a, b-public (register) | 4 file(s) in ProjectGalileo branches; register text not on main | labelled private development; register text links private repo URLs | public: register paragraph (this PR); drop (already preserved) |
| `7f8ee4b9` | Test historical high-flow notice, rainfall latency and sample time alignment | 54 | a + b-private, b-public (register) | 52 file(s) in ProjectGalileo branches; 1 file(s) not preserved; register text not on main | labelled private development; register text links private repo URLs | public: register paragraph (this PR); private ProjectGalileo |
| `ae77bfb0` | Record severe episode results and late river responses | 8 | a + b-private, b-public (register) | 6 file(s) in ProjectGalileo branches; 1 file(s) not preserved; register text not on main | labelled private development; register text links private repo URLs | public: register paragraph (this PR); private ProjectGalileo |
| `bddcb9f2` | Record early notice trade-offs and severe event audit | 28 | a + b-private, b-public (register) | 26 file(s) in ProjectGalileo branches; 1 file(s) not preserved; register text not on main | labelled private development; register text links private repo URLs | public: register paragraph (this PR); private ProjectGalileo |
| `79dc55eb` | Link the three-lake satellite screen and atmospheric quality finding | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `8e87e69c` | Record soil moisture and rainfall interaction comparison | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `69b4320e` | Record hourly interactions and volume sensitivity | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `a2485555` | Record satellite, extreme event and Wharfe spill-link results | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `d6b61001` | Record radar and regional response results separately | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `3f289662` | Record the linked radar and spill replay | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `0622b6ad` | Record the storage, catchment and river graph replay | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `854a6a92` | Record Galileo paired river replay and transfer limits | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `348418d2` | Record upstream timing sensitivity and spill replay limits | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `f81304b8` | Record upstream delivery and national transfer findings | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `38685dfa` | Record Avon measured-flow result and upstream transfer limits | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `88ebf617` | Record Frome replication and Avon spill sensitivity | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `4f23eb7d` | Record rainfall timing and morning sample caveats | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `6f3fe871` | Record rainfall availability and post-2022 replay limits | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `e69f09dc` | Record observatory receipts and Wye transfer limitations | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |
| `dc3ccec3` | Record the private storm replay and interval study checkpoint | 1 | b-public (register) | register text not on main | text links private repo URLs | public: register paragraph (this PR) |

## Not established

- Whether the 342 files overlap in substance with later private work under other names.
- Whether the Galileo branches I compared are the complete set: the GitHub API listed 14 `research/*` and `main`
  branches, and a direct `git ls-remote` failed twice with a connection reset.
- Whether the figures in the register paragraphs are right. I did not re-run any study.
