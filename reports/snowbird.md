# Pack report: Snowbird (`snowbird`)

Build `20261230T195251Z-fd4801`, pipeline `744e9f2`, format 1. Report 2026-12-30T19:54:01Z by `pipeline/pack_report.py`.

**Tier: silver** (the weakest layer's)

| Layer | Source | Tier |
|---|---|---|
| terrain | 3DEP 1 m | gold |
| trees | lidar crowns + stands | silver |
| surface | NAIP | gold |

Canopy height: Lang et al. 2023, ETH Global Sentinel-2 10m Canopy Height 2020 (CC BY 4.0)

**Playable**: every MVP line passes.

| # | Item | | Detail |
|---|---|---|---|
| F | Pack format current | ✅ | formatVersion 1 |
| 1 | Resort config | ⚠️ | EPSG:26912 (12N); no start_run |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ✅ | EVT, EVC and EVH; 2.1% of the forest in EVT classes the species rules don't name (west rules) |
| 5 | Heights fine, mid, far | ✅ | 2239 to 3501 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ⚠️ | rock 13.9% (reference 1.1%), canopy 21% : more rock than the reference by over 3x, check the thresholds |
| 7 | Trees and shrubs with species | ⚠️ | 0.07 M crowns + 0.31 M stems = 7.3 k per km2 (19% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.45 M crowns in 176 cells |
| 9 | features.json | ✅ | 14 lifts, 22 terminals, 2 boundary, 283 runs, 225 buildings, 648 roads, 30 water, 669 peaks, 142 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Path To Paradise, top of Aerial Tram |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 126 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | 3 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ❌ | 0% of runs with a grooming record, 0 reports in raw; 5% of the green and blue run length groomed (few groomers: a grooming source missing or its names not matched to OSM) |
| 16 | Place names | ✅ | GNIS UT, WY; 669 peaks, 142 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/snowbird/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/snowbird/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 2950 m measured; canopy.grow_ndvi 0.15; canopy.leaf_ndvi 0.3481; canopy.veg_ndvi 0.2862; rock.bare_ndvi 0.2862; rock.dark 65.6667; rock.grey_sat 0.1262; rock.ndvi 0.18; treeline 2950 |
| 21 | Published figures | ✅ | 6 figures match (Wikipedia: Snowbird, Utah; table below) |
| 22 | Terrain parks | ✅ | the resort has none (No winter park found for 2026-27: Wikipedia's Snowbird page lists 0 terrain parks (read 2026-12-29). What was found is old or spring only: dailyutahchronicle.com, Nobody beats the Bird (2008-02-05, very old, read 2026-12-29): 'downsized its terrain park this year to just a few jibs and the Superpipe on Big Emma'; skiutah.com, The Different Sides of Snowbird (2021-02-26, old, read 2026-12-29): 'a well-manicured terrain park with jumps, rails and a halfpipe in Gad Valley' that 'you can quickly lap from either Mid-Gad or Gadzoom'; kpcw.org, New Woodward Mountain Park coming to Snowbird this spring (2023-03-15, read 2026-12-29): 'located off Baldy Express in Mineral Basin', 'small- to medium-sized terrain park features'; skiresort.com's undated Snowbird test says it is 'only open in the spring'); generated lineup: Snowboard Anywhere Park, Snowboard Anywhere Park - Lower |
| 23 | Groomed ground | ✅ | 9 ha smoothed, median 6 cm, 99% under 43 cm; 44 places (452 m2) moved over 50 cm, the largest by run: Bird's Nest +1.09 m at 1660, -140; Chip's Run +0.95 m at 250, 566; Chip's Bypass +0.73 m at 240, 562; Luckey Boy +0.73 m at 1534, -224; Upper Chip's Run +0.61 m at 556, -8; Ski Patrol Gully +0.52 m at 1716, -76 |
| 24 | Trail signs | ✅ | 156 stand, 11 have no place (9 offMap, 1 run, 1 sight); 181 of 218 named downhill runs are on one (83%); the rest: 15 noPlace, 11 climb, 10 far, 1 flat; rule 588abb4c |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 51.8 |  |
| Trees (crowns + stems) per km2 | 7,306 | 39,201 |
| Rock share | 13.9% | 1.1% |
| Canopy share | 21% | 66% |
| Canopy on run centre lines | 5.1% | 3.7% |
| Groomed share | 0.1% |  |
| Crowns per km within 5 m of lift lines | 7.4 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 0% |  |
| Runs groomed in OSM | 1% |  |
| Green and blue run length groomed | 5% |  |
| Groomed mask on groomed run centre lines | 100% |  |
| Far ring crowns | 453,274 |  |
| Mean mogulScore by difficulty | advanced 0.44, easy 0.0, expert 0.42, extreme 0.27, freeride 0.0, intermediate 0.19, none 0.0, novice 0.0 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** Bookends Bowl Return Road (advanced, 7 deg; nothing explains it; [way 776844958](https://www.openstreetmap.org/way/776844958)), Red Lens Line (advanced, 12 deg; nothing explains it, and it is joined by Bananas (intermediate); [way 266494887](https://www.openstreetmap.org/way/266494887)), Jack Dog (advanced, 13 deg; nothing explains it; [way 557342027](https://www.openstreetmap.org/way/557342027))

**Advanced or harder runs never over 15 deg, for a reason:** Regulator Johnson (advanced, 5 deg; a piece of a run that reaches 31 deg; [way 518596513](https://www.openstreetmap.org/way/518596513)), Bookends Traverse (advanced, 6 deg; a traverse across 29 deg ground; [way 1566310674](https://www.openstreetmap.org/way/1566310674)), Regulator Johnson (advanced, 7 deg; a piece of a run that reaches 31 deg; [way 1039145191](https://www.openstreetmap.org/way/1039145191)), Bookends Traverse (advanced, 8 deg; a traverse across 29 deg ground; [way 978281031](https://www.openstreetmap.org/way/978281031)), Bookends Bowl (expert, 8 deg; a traverse across 29 deg ground; [way 1566310675](https://www.openstreetmap.org/way/1566310675)), Regulator Johnson (advanced, 10 deg; a piece of a run that reaches 31 deg; [way 1039145190](https://www.openstreetmap.org/way/1039145190)), Mid-Baldy Traverse (expert, 12 deg; a traverse across 26 deg ground; [way 557341988](https://www.openstreetmap.org/way/557341988)), Fluffy Bunny (advanced, 13 deg; a traverse across 29 deg ground; [way 994105790](https://www.openstreetmap.org/way/994105790)), and 1 more

**Lifts with the most crowns on the line:** Aerial Tram (37), Peruvian (11), Little Cloud (10), Gadzoom (9), Gad 2 (9)

**Named downhill runs on no trail sign:** Baldy Chutes, Black Bess, Black Bess Chutes, Boundary Bowl, Buckeye Junior, Cathedral Cirque, Chip's Access, East Baldy, and 29 more

## Published figures (gathered 2026-11-14 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Summit | 3,353 m (11,001 ft) | Wikipedia: Snowbird, Utah | 3,342 m (10,965 ft) | ✅ | highest of the lift stations, -11 m |
| Base | 2,365 m (7,759 ft) | Wikipedia: Snowbird, Utah | 2,365 m (7,759 ft) | ✅ | lowest of the lift stations, +0 m |
| Vertical | 988 m (3,241 ft) | Wikipedia: Snowbird, Utah | 977 m (3,205 ft) | ✅ | -11 m (-1%) |
| Lifts | 13 | Wikipedia: Snowbird, Utah | 14 | ✅ | every lift (11 chairs and gondolas) |
| Runs | 169 | Wikipedia: Snowbird, Utah | 223 | ✅ | 223 run names over 283 segments, 21 unnamed; 132% of the published count |
| Skiable area | 10.1 km2 (2,501 acres) | Wikipedia: Snowbird, Utah | 9.3 km2 (2,303 acres) | ✅ | run lines widened 50 m each side, plus the area runs, 0.92 times the published |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 2300 | 1.11 | 814 | 11,058 | 10,686 |
| 2400 | 1.81 | 3,126 | 31,951 | 19,397 |
| 2500 | 2.55 | 4,433 | 35,167 | 15,518 |
| 2600 | 4.0 | 7,935 | 51,507 | 14,872 |
| 2700 | 5.93 | 12,678 | 79,386 | 15,521 |
| 2800 | 7.57 | 14,927 | 54,344 | 9,149 |
| 2900 | 8.51 | 13,484 | 26,495 | 4,696 |
| 3000 | 8.16 | 8,751 | 11,945 | 2,535 |
| 3100 | 6.36 | 3,935 | 3,847 | 1,224 |
| 3200 | 3.88 | 1,716 | 806 | 650 |
| 3300 | 1.36 | 268 | 68 | 248 |
| 3400 | 0.38 | 6 | 0 | 16 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-aerial-tram | 89 |
| base-of-gadzoom | 95 |
| base-of-mineral-basin | 5 |
| top-of-aerial-tram | 12 |
| top-of-baldy | 3 |
| top-of-gad-2 | 51 |
| top-of-gadzoom | 23 |
| top-of-peruvian | 12 |
| twin-peaks-east | 0 |
| twin-peaks-west | 0 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 210 | 62.8 | 2026-12-30 |
| mid heights | yes | 25 | 11.5 | 2026-12-30 |
| far heights | yes | 16 | 2.2 | 2026-12-30 |
| mask | yes | 56 | 8.6 | 2026-12-30 |
| AO | yes | 56 | 4.5 | 2026-12-30 |
| piste directions | yes | 56 | 0.0 | 2026-12-30 |
| moguls | yes | 56 | 0.7 | 2026-12-30 |
| afternoon bumps | yes | 16 | 0.0 | 2026-12-30 |
| cover | yes | 4 | 10.7 | 2026-12-30 |
| trees (crowns) | yes | 56 | 1.7 | 2026-12-30 |
| stands (stems) | yes | 55 | 4.1 | 2026-12-30 |
| far tree ring | yes | 176 | 10.9 | 2026-12-30 |
| shrubs | yes | 64 | 0.6 | 2026-12-30 |
| rocks | yes | 64 | 2.7 | 2026-12-30 |
