# What SwimSignal holds about each place

Made by `scripts/location_coverage.py`; rerun it after the data changes. Each cell is the number of places with at least one sourced item. The rest are unknown, not "none".

This table and `coverage.csv` draw on OpenStreetMap, © OpenStreetMap contributors, so they are under the Open Database Licence 1.0. Other sources and their licences are in `LICENSE-DATA.md`.

| Attribute | All forecast places (142) | Cumbria and the Lake District (29) | Yorkshire (14) | Thames Valley (12) | Official bathing waters (906) |
|---|---:|---:|---:|---:|---:|
| toilets | 94 (66%) | 15 (52%) | 9 (64%) | 9 (75%) | 732 (81%) |
| parking | 120 (85%) | 24 (83%) | 12 (86%) | 10 (83%) | 859 (95%) |
| accessible toilet | 52 (37%) | 7 (24%) | 5 (36%) | 4 (33%) | 434 (48%) |
| disabled parking | 34 (24%) | 5 (17%) | 6 (43%) | 3 (25%) | 275 (30%) |
| pub | 80 (56%) | 13 (45%) | 10 (71%) | 10 (83%) | 526 (58%) |
| ice cream | 19 (13%) | 4 (14%) | 4 (29%) | 2 (17%) | 221 (24%) |
| sauna or baths | 4 (3%) | 0 (0%) | 0 (0%) | 0 (0%) | 47 (5%) |
| cafe | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| changing room | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| shower | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| drinking water | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| swimming club | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| bus | 137 (96%) | 27 (93%) | 13 (93%) | 12 (100%) | not collected |
| rail | 138 (97%) | 29 (100%) | 14 (100%) | 12 (100%) | not collected |
| national park or landscape | 65 (46%) | 27 (93%) | 9 (64%) | 1 (8%) | 98 (11%) |
| nature site | 82 (58%) | 17 (59%) | 9 (64%) | 5 (42%) | 318 (35%) |
| wildlife | 142 (100%) | 29 (100%) | 14 (100%) | 12 (100%) | 540 (60%) |
| photo | 131 (92%) | 26 (90%) | 14 (100%) | 12 (100%) | not collected |
| published access fact | 74 (52%) | 24 (83%) | 13 (93%) | 11 (92%) | not collected |

## Guide facts by topic, forecast places

| Topic | Places with a published fact |
|---|---:|
| parking | 65 of 142 |
| transport | 1 of 142 |
| path | 44 of 142 |
| entry | 33 of 142 |
| exit | 1 of 142 |
| toilets | 54 of 142 |
| changing | 11 of 142 |
| fees | 13 of 142 |
| hours | 14 of 142 |
| rules | 66 of 142 |

## Swimming permission

| Status | Forecast places |
|---|---:|
| not assessed | 53 |
| designated bathing water | 38 |
| unconfirmed | 24 |
| statutory access | 20 |
| restricted guidance | 7 |

## Forecast places with no published access fact (68)

- River Duddon, Birks Bridge (`duddon-birks-bridge`, Cumbria and the Lake District)
- River Eden, Armathwaite (`eden-armathwaite`, Cumbria and the Lake District)
- River Eden, Lazonby (`eden-lazonby`, Cumbria and the Lake District)
- River Esk, Tongue Pot, Upper Eskdale (`esk-tongue-pot`, Cumbria and the Lake District)
- River Lune, Devil's Bridge, Kirkby Lonsdale (`lune-devils-bridge`, Cumbria and the Lake District)
- River Windrush, Minster Lovell Hall (`windrush-minster-lovell`, Thames Valley)
- River Wharfe, Greenholme, Burley-in-Wharfedale (`osm-wharfe-greenholme`, Yorkshire)
- Little Ouse, St Helen's, Santon Downham (`little-ouse-santon-downham`, East of England)
- River Cam, Grantchester Meadows (`cam-grantchester`, East of England)
- River Great Ouse, Houghton Mill (`great-ouse-houghton`, East of England)
- River Great Ouse, Overcote (`osm-great-ouse-overcote`, East of England)
- River Stour, Dedham (`stour-dedham`, East of England)
- River Waveney, Outney Common, Bungay (`waveney-outney-common`, East of England)
- River Lune, Crook o' Lune, Caton (`lune-crook-o-lune`, Lancashire)
- River Ribble, Brungerley Park, Clitheroe (`ribble-brungerley`, Lancashire)
- River Tame, Dosthill, Tamworth (`osm-tame-dosthill`, Midlands)
- River Allen, Plankey Mill (`allen-plankey-mill`, North East)
- River Coquet, Rothbury (`coquet-rothbury`, North East)
- River South Tyne, Featherstone Castle (`south-tyne-featherstone`, North East)
- River Tees, Low Force (`tees-low-force`, North East)
- Burbage Brook, Padley Gorge (`osm-burbage-padley-gorge`, Peak District and Sheffield)
- River Bradford, Bradford Dale, Youlgrave (`osm-bradford-youlgrave`, Peak District and Sheffield)
- River Dane, Panniers Pool, Three Shires Head (`osm-dane-three-shires-head`, Peak District and Sheffield)
- River Derwent, Slippery Stones (Howden) (`derwent-slippery-stones`, Peak District and Sheffield)
- River Lathkill, Lathkill Dale, Over Haddon (`osm-lathkill-dale`, Peak District and Sheffield)
- River Rivelin, plunge pool, Rivelin Valley (`osm-rivelin-plunge-pool`, Peak District and Sheffield)
- River Wye, Chee Dale, Derbyshire (`osm-wye-chee-dale`, Peak District and Sheffield)
- Balloch Castle Country Park, Loch Lomond (`scot-lomond-balloch`, Scotland)
- Cambus o' May, River Dee (`scot-dee-cambus-o-may`, Scotland)
- Dores, Loch Ness (`sepa-200305`, Scotland)
- Duck Bay, Loch Lomond (`scot-lomond-duck-bay`, Scotland)
- Linn of Tummel, River Tummel (`scot-tummel-linn`, Scotland)
- Loch Lubnaig, south end (`scot-lubnaig-strathyre`, Scotland)
- Loch Morlich (`sepa-366986`, Scotland)
- Luss Bay, Loch Lomond (`sepa-125079`, Scotland)
- Manse Bay, Balmaha, Loch Lomond (`scot-lomond-balmaha`, Scotland)
- Milarrochy Bay, Loch Lomond (`scot-lomond-milarrochy`, Scotland)
- Neidpath, River Tweed, Peebles (`scot-tweed-neidpath`, Scotland)
- River Almond, Almondell (`scot-almond-almondell`, Scotland)
- River Dee, Aboyne (`scot-dee-aboyne`, Scotland)
- River Dee, Banchory (`scot-dee-banchory`, Scotland)
- River Spey, Carron (`scot-spey-carron`, Scotland)
- Rowardennan, Loch Lomond (`scot-lomond-rowardennan`, Scotland)
- Sallochy, Loch Lomond (`scot-lomond-sallochy`, Scotland)
- Soldier's Leap, River Garry, Killiecrankie (`scot-garry-soldiers-leap`, Scotland)
- Tollie Bay, Loch Maree (`scot-maree-tollie-bay`, Scotland)
- Hatchmere, Delamere (`hatchmere`, Severn and the Welsh borders)
- River Wye, Bishop's Meadow, Hereford (`wye-hereford`, Severn and the Welsh borders)
- River Wye, Symonds Yat (`wye-symonds-yat`, Severn and the Welsh borders)
- Blackaton Brook, Shilley Pool, Dartmoor (`osm-blackaton-shilley-pool`, South West)
- River Avon, Barton Farm Country Park, Bradford on Avon (`avon-barton-farm`, South West)
- River Avon, Warleigh Weir, Bath (`avon-warleigh-weir`, South West)
- River Barle, Landacre Bridge (`barle-landacre`, South West)
- River Barle, Tarr Steps (`barle-tarr-steps`, South West)
- River Dart, Dartington Pontoon (`osm-dart-dartington`, South West)
- River Dart, Sharrah Pool (`dart-sharrah-pool`, South West)
- River Dart, Spitchwick (Deeper Marsh) (`dart-spitchwick`, South West)
- River Fowey, Golitha Falls (`fowey-golitha-falls`, South West)
- River Fowey, Respryn Bridge, Lanhydrock (`fowey-respryn`, South West)
- River Frome, Tellisford Weir (`frome-tellisford-weir`, South West)
- River Plym, Cadover Bridge (`plym-cadover-bridge`, South West)
- River Teign, Drogo Weir (`osm-teign-drogo-weir`, South West)
- River Teign, Fingle Bridge (`teign-fingle-bridge`, South West)
- River Itchen, Compton Lock (`osm-itchen-compton-lock`, South and South East)
- River Medway, Tonbridge (`medway-tonbridge`, South and South East)
- River Ouse (Sussex), Barcombe Mills (`ouse-barcombe-mills`, South and South East)
- River Test, Chilbolton Cow Common (`osm-test-chilbolton`, South and South East)
- River Wey, Waverley, near Farnham (`osm-wey-waverley`, South and South East)
