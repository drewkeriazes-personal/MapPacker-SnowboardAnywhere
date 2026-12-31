# Pack report: Killington (`killington`)

Build `20261231T210757Z-0e7d8d`, pipeline `ec8d5f8`, format 1. Report 2026-12-31T21:08:55Z by `pipeline/pack_report.py`.

**Tier: gold** (the weakest layer's)

| Layer | Source | Tier |
|---|---|---|
| terrain | 3DEP 1 m | gold |
| trees | lidar crowns + stands | gold |
| surface | NAIP | gold |

Canopy height: Lang et al. 2023, ETH Global Sentinel-2 10m Canopy Height 2020 (CC BY 4.0)

**Playable**: every MVP line passes.

| # | Item | | Detail |
|---|---|---|---|
| F | Pack format current | ✅ | formatVersion 1 |
| 1 | Resort config | ⚠️ | EPSG:26918 (18N); no start_run |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ✅ | EVT, EVC and EVH; 0.6% of the forest in EVT classes the species rules don't name (east rules) |
| 5 | Heights fine, mid, far | ✅ | 309 to 1289 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ✅ | rock 0.1% (reference 1.1%), canopy 80% |
| 7 | Trees and shrubs with species | ✅ | 0.20 M crowns + 1.10 M stems = 24.7 k per km2 (63% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.73 M crowns in 199 cells |
| 9 | features.json | ⚠️ | 1 of 19 chairs and gondolas without towers; 25 lifts, 38 terminals, 2 boundary, 228 runs, 275 buildings, 378 roads, 9 water, 2994 peaks, 266 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Great Northern, top of K-1 Express Gondola |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 118 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | canopy 16% on run centre lines (trail cuts missing?); 5 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ❌ | 0% of runs with a grooming record, 0 reports in raw; 81% of the green and blue run length groomed |
| 16 | Place names | ✅ | GNIS MA, NH, NY, VT; 2994 peaks, 266 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/killington/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/killington/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 1200 m measured; canopy.grow_ndvi 0.08; canopy.leaf_ndvi 0.3; canopy.veg_ndvi 0.2185; rock.bare_ndvi 0.2185; rock.dark 88.0; rock.grey_sat 0.2; rock.ndvi 0.0927; treeline 1200 |
| 21 | Published figures | ✅ | 5 figures match (Wikipedia: Killington Ski Resort; table below) |
| 22 | Terrain parks | ✅ | 7 placed, 0 estimated (a guess), 0 not placed; generated lineup: Timberline, Dream Maker, Mouse Run Park, Full House |
| 23 | Groomed ground | ✅ | 209.8 ha smoothed, median 5 cm, 99% under 38 cm; 811 places (5517 m2) moved over 50 cm, the largest by run: Sundog +1.37 m at 52, -1650; Home Stretch - Upper +1.29 m at 1084, 244; Great Eastern +1.19 m at 1562, 100; Great Northern +1.15 m at -2534, -804; Touch Down +1.12 m at 2268, 350; Caper +1.07 m at -2506, 1314; Launch Pad +1.02 m at -1398, -272; Snowshed Crossover +1.02 m at -712, -586; Great Northern - Lower +1.01 m at -1704, 852; Sassafras +0.99 m at -1804, -1264 |
| 24 | Trail signs | ✅ | 133 stand, 8 have no place (3 park, 2 offMap, 2 trees, 1 gate); 156 of 163 named downhill runs are on one (95%); the rest: 6 noPlace, 1 flat; rule 996b1de9 |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 52.9 |  |
| Trees (crowns + stems) per km2 | 24,669 | 39,201 |
| Rock share | 0.1% | 1.1% |
| Canopy share | 80% | 66% |
| Canopy on run centre lines | 15.8% | 3.7% |
| Groomed share | 2.9% |  |
| Crowns per km within 5 m of lift lines | 11.1 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 0% |  |
| Runs groomed in OSM | 36% |  |
| Green and blue run length groomed | 81% |  |
| Groomed mask on groomed run centre lines | 89% |  |
| Far ring crowns | 725,063 |  |
| Mean mogulScore by difficulty | advanced 0.36, easy 0.0, expert 0.51, freeride 0.26, intermediate 0.16, none 0.0, novice 0.0 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** Old Sunrise Trail (freeride, 9 deg; nothing explains it, and it is joined by Sunrise Trail (easy); [way 1509391101](https://www.openstreetmap.org/way/1509391101)), Horn (freeride, 11 deg; nothing explains it; [way 1509284160](https://www.openstreetmap.org/way/1509284160)), Cascade Runout (advanced, 12 deg; nothing explains it; [way 204493074](https://www.openstreetmap.org/way/204493074)), Old Sundog (freeride, 13 deg; nothing explains it, and it is joined by Sundog (easy); [way 1509390700](https://www.openstreetmap.org/way/1509390700)), Cascade Runout (advanced, 14 deg; nothing explains it; [way 1367956869](https://www.openstreetmap.org/way/1367956869))

**Advanced or harder runs never over 15 deg, for a reason:** OL Express (expert, 8 deg; a traverse across 20 deg ground; [way 204852243](https://www.openstreetmap.org/way/204852243)), Nivis Walk (advanced, 9 deg; a traverse across 24 deg ground; [way 204689779](https://www.openstreetmap.org/way/204689779)), Conclusion (advanced, 11 deg; a piece of a run that reaches 23 deg; [way 1508746077](https://www.openstreetmap.org/way/1508746077))

**Lifts with the most crowns on the line:** Snowshed Double (39), Snowshed Express Quad (34), Canyon Quad (32), K-1 Express Gondola (21), Superstar Express Six (20)

**Named downhill runs on no trail sign:** Chop Chop, Juanita, Royal Flush - Upper, Superpipe, Upper Giant Killer, Upper Pike Glade, Upper Pike Glades

## Published figures (gathered 2026-11-14 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Summit | 1,293 m (4,242 ft) | Wikipedia: Killington Ski Resort | 1,262 m (4,140 ft) | ✅ | highest of the lift stations, -31 m |
| Base | 355 m (1,165 ft) | Wikipedia: Killington Ski Resort | 356 m (1,168 ft) | ✅ | lowest of the lift stations, +1 m |
| Vertical | 938 m (3,077 ft) | Wikipedia: Killington Ski Resort | 906 m (2,972 ft) | ✅ | -32 m (-3%) |
| Runs | 155 | Wikipedia: Killington Ski Resort | 164 | ✅ | 164 run names over 228 segments, 27 unnamed; 106% of the published count |
| Skiable area | 6.1 km2 (1,510 acres) | Wikipedia: Killington Ski Resort | 9.3 km2 (2,305 acres) | ✅ | run lines widened 50 m each side, plus the area runs, 1.53 times the published |

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| Timberline | park | placed | [203956143](https://www.openstreetmap.org/way/203956143) | the same name |
| Dream Maker | park | placed | [204851365](https://www.openstreetmap.org/way/204851365) | the same name |
| Lil' Stash | park | placed | [203956140](https://www.openstreetmap.org/way/203956140) | the same name |
| The Stash | park | placed | [204851362](https://www.openstreetmap.org/way/204851362), [1509279995](https://www.openstreetmap.org/way/1509279995) | the same name |
| Superpipe | pipe | placed | [204851358](https://www.openstreetmap.org/way/204851358) | the same name |
| Mouse Run Park | park | placed | [1351094131](https://www.openstreetmap.org/way/1351094131) | a source names its runs |
| Full House | park | placed | [204492356](https://www.openstreetmap.org/way/204492356) | a source names its runs |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 300 | 3.99 | 11,352 | 25,830 | 9,328 |
| 400 | 3.93 | 14,118 | 27,870 | 10,672 |
| 500 | 6.0 | 21,210 | 56,074 | 12,880 |
| 600 | 11.73 | 39,436 | 153,364 | 16,443 |
| 700 | 8.06 | 28,304 | 160,557 | 23,422 |
| 800 | 4.84 | 19,049 | 181,189 | 41,355 |
| 900 | 6.01 | 27,362 | 267,010 | 48,954 |
| 1000 | 5.22 | 26,498 | 166,669 | 37,015 |
| 1100 | 2.84 | 14,537 | 62,829 | 27,283 |
| 1200 | 0.25 | 771 | 1,685 | 9,724 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-k-1-express-gondola | 72 |
| base-of-skye-peak-express-quad | 23 |
| base-of-skyeship-express-gondola-stage-2 | 78 |
| little-killington | 184 |
| ramshead-peak | 316 |
| top-of-k-1-express-gondola | 35 |
| top-of-skye-peak-express-quad | 165 |
| top-of-snowdon-six | 228 |
| top-of-south-ridge-quad | 132 |
| top-of-superstar-express-six | 197 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 224 | 58.4 | 2026-12-31 |
| mid heights | yes | 25 | 11.1 | 2026-12-31 |
| far heights | yes | 16 | 2.4 | 2026-12-31 |
| mask | yes | 56 | 4.0 | 2026-12-31 |
| AO | yes | 56 | 4.1 | 2026-12-31 |
| piste directions | yes | 56 | 0.3 | 2026-12-31 |
| moguls | yes | 56 | 0.2 | 2026-12-31 |
| afternoon bumps | yes | 16 | 0.0 | 2026-12-31 |
| cover | yes | 4 | 10.8 | 2026-12-31 |
| trees (crowns) | yes | 56 | 4.9 | 2026-12-31 |
| stands (stems) | yes | 56 | 9.0 | 2026-12-31 |
| far tree ring | yes | 199 | 17.4 | 2026-12-31 |
| shrubs | yes | 51 | 0.0 | 2026-12-31 |
| rocks | yes | 45 | 0.0 | 2026-12-31 |
