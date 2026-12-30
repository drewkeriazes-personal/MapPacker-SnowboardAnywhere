# Pack report: Park City Mountain (`park-city-mountain`)

Build `20261230T195334Z-b515a1`, pipeline `a13d519`, format 1. Report 2026-12-30T19:55:19Z by `pipeline/pack_report.py`.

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
| 1 | Resort config | ✅ | EPSG:26912 (12N) |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ✅ | EVT, EVC and EVH; 7.2% of the forest in EVT classes the species rules don't name (west rules) |
| 5 | Heights fine, mid, far | ✅ | 1952 to 3174 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ✅ | rock 0.7% (reference 1.1%), canopy 46% |
| 7 | Trees and shrubs with species | ✅ | 0.27 M crowns + 2.66 M stems = 22.3 k per km2 (57% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.14 M crowns in 82 cells |
| 9 | features.json | ⚠️ | 40 runs without a difficulty; 43 lifts, 78 terminals, 3 boundary, 616 runs, 6188 buildings, 5077 roads, 94 water, 687 peaks, 146 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Panorama, top of Dreamscape |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 309 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | 2 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ✅ | 40% of runs with a grooming record, 43 reports in raw; 64% of the green and blue run length groomed |
| 16 | Place names | ✅ | GNIS UT, WY; 687 peaks, 146 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/park-city-mountain/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/park-city-mountain/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 3150 m measured; canopy.grow_ndvi 0.08; canopy.leaf_ndvi 0.3857; canopy.veg_ndvi 0.3; rock.bare_ndvi 0.3; rock.dark 66.3333; rock.grey_sat 0.1136; rock.ndvi 0.1549; treeline 3150 |
| 21 | Published figures | ✅ | 6 figures match (Wikipedia: Park City Mountain Resort; parkcitymountain.com terrain status, 2026-04-01; table below) |
| 22 | Terrain parks | ⚠️ | 4 placed, 0 estimated (a guess), 3 not placed; generated lineup: 3 Kings, Pick 'N Shovel, Pick Axe, Transitions Terrain Park |
| 23 | Groomed ground | ✅ | 553.9 ha smoothed, median 5 cm, 99% under 38 cm; 1479 places (8714 m2) moved over 50 cm, the largest by run: White Water +1.26 m at -782, 746; Rhapsody +1.21 m at -1916, 1400; Harmony +1.18 m at -988, 2072; Homerun +1.18 m at 2404, -3058; Bugle Ridge Bypass +1.16 m at -622, -714; Another World +1.15 m at -2622, 1296; Boomer +1.13 m at -2756, 3344; Sanctuary +1.13 m at -1504, 1226; King's Crown +1.13 m at 3496, -486; First Time +1.08 m at 3204, -602 |
| 24 | Trail signs | ✅ | 285 stand, 8 have no place (3 offMap, 3 trees, 1 gate, 1 lift); 360 of 373 named downhill runs are on one (96%); the rest: 9 noPlace, 4 far; rule 588abb4c |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 131.8 |  |
| Trees (crowns + stems) per km2 | 22,283 | 39,201 |
| Rock share | 0.7% | 1.1% |
| Canopy share | 46% | 66% |
| Canopy on run centre lines | 9.9% | 3.7% |
| Groomed share | 3.4% |  |
| Crowns per km within 5 m of lift lines | 19.5 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 40% |  |
| Runs groomed in OSM | 40% |  |
| Green and blue run length groomed | 64% |  |
| Groomed mask on groomed run centre lines | 96% |  |
| Far ring crowns | 142,790 |  |
| Mean mogulScore by difficulty | advanced 0.51, easy 0.0, expert 0.68, freeride 0.3, intermediate 0.08, none 0.0 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** Sleep Walker (advanced, 11 deg; nothing explains it; [way 266245956](https://www.openstreetmap.org/way/266245956)), Pick Axe (freeride, 11 deg; nothing explains it; [way 10158573](https://www.openstreetmap.org/way/10158573))

**Advanced or harder runs never over 15 deg, for a reason:** Ligity Split (advanced, 8 deg; a traverse across 28 deg ground; [way 1103646549](https://www.openstreetmap.org/way/1103646549)), unnamed (expert, 10 deg; the foot of War Zone; [way 168469188](https://www.openstreetmap.org/way/168469188)), Illusion (advanced, 11 deg; the resort's trail list rates it advanced; [way 266245967](https://www.openstreetmap.org/way/266245967)), West Scott's Bowl (expert, 13 deg; the resort's trail list rates it expert; [way 1421199837](https://www.openstreetmap.org/way/1421199837)), End Zone (expert, 14 deg; the resort's trail list rates it expert; [way 266249435](https://www.openstreetmap.org/way/266249435)), STH (advanced, 14 deg; the resort's trail list rates it advanced; [way 1421197295](https://www.openstreetmap.org/way/1421197295)), Pipe Dream (advanced, 14 deg; the resort's trail list rates it advanced; [way 990515800](https://www.openstreetmap.org/way/990515800))

**Lifts with the most crowns on the line:** Orange Bubble Express (65), Crescent Hi-Speed Quad (60), Sunrise Gondola (51), Red Pine Gondola (41), Jupiter Lift (40)

**Named downhill runs on no trail sign:** 1st Bowl, Black Bess Chutes, Boundry Chutes, Chimera, Crystal Point, Day Dream, Highway to Heaven, Honeycomb Chutes, and 5 more

## Published figures (gathered 2026-11-13 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Summit | 3,056 m (10,026 ft) | Wikipedia: Park City Mountain Resort | 3,041 m (9,977 ft) | ✅ | highest of the lift stations, -15 m |
| Base | 2,103 m (6,900 ft) | Wikipedia: Park City Mountain Resort | 2,050 m (6,726 ft) | ✅ | lowest of the lift stations, -53 m |
| Vertical | 975 m (3,199 ft) | Wikipedia: Park City Mountain Resort | 991 m (3,251 ft) | ✅ | +16 m (+2%) |
| Lifts | 41 | Wikipedia: Park City Mountain Resort | 43 | ✅ | every lift (39 chairs and gondolas) |
| Runs | 324 | Wikipedia: Park City Mountain Resort | 418 | ✅ | 418 run names over 616 segments, 77 unnamed; 129% of the published count; of the 349 trails on parkcitymountain.com terrain status, 2026-04-01, 326 have an OSM run and 23 have none (the OSM to-do below: not mapped in OSM, or named differently); 96 OSM names are not on the list |
| Skiable area | 27.1 km2 (6,699 acres) | Wikipedia: Park City Mountain Resort | 28.2 km2 (6,963 acres) | ✅ | run lines widened 50 m each side, plus the area runs, 1.04 times the published |

**OSM to-do: published trails with no OSM run** (23 of 349 on parkcitymountain.com terrain status, 2026-04-01). Map each one in OpenStreetMap (or fix its name there) and the next build has it; the link opens the editor where the trail's area's other runs are.

| Trail | Area | Difficulty | Where |
|---|---|---|---|
| Alloy Alley | Payday/Town/Crescent | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/40.63880/-111.51466) |
| Berg's Bowl | Bonanza/McConkey's/Pioneer | expert | [edit](https://www.openstreetmap.org/edit#map=16/40.62106/-111.52639) |
| Bonanza Access | Payday/Town/Crescent | easy | [edit](https://www.openstreetmap.org/edit#map=16/40.63880/-111.51466) |
| Half Pipe | Payday/Town/Crescent | terrain park | [edit](https://www.openstreetmap.org/edit#map=16/40.63880/-111.51466) |
| Homerun (Full) | Bonanza/McConkey's/Pioneer | easy | [edit](https://www.openstreetmap.org/edit#map=16/40.62106/-111.52639) |
| Ladies' Slalom | Payday/Town/Crescent | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/40.63880/-111.51466) |
| Lite's Out | Jupiter | expert | [edit](https://www.openstreetmap.org/edit#map=16/40.62353/-111.54750) |
| Little Kings | Bonanza/McConkey's/Pioneer | terrain park | [edit](https://www.openstreetmap.org/edit#map=16/40.62106/-111.52639) |
| Men's Slalom | Payday/Town/Crescent | advanced | [edit](https://www.openstreetmap.org/edit#map=16/40.63880/-111.51466) |
| Mid-Mountain | Bonanza/McConkey's/Pioneer | easy | [edit](https://www.openstreetmap.org/edit#map=16/40.62106/-111.52639) |
| Mid-Mountain Cutoff | Bonanza/McConkey's/Pioneer | easy | [edit](https://www.openstreetmap.org/edit#map=16/40.62106/-111.52639) |
| Mini Pipe | Payday/Town/Crescent | terrain park | [edit](https://www.openstreetmap.org/edit#map=16/40.63880/-111.51466) |
| OO2 | Day Break / Dreamscape / Dreamcatcher | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/40.65148/-111.56440) |
| One Hundred Turns | Condor | expert | [edit](https://www.openstreetmap.org/edit#map=16/40.69057/-111.58630) |
| Paradise Bowl | Peak 5/9990/Tombstone | advanced | [edit](https://www.openstreetmap.org/edit#map=16/40.66437/-111.57372) |
| Pinecone Bowl | Jupiter | expert | [edit](https://www.openstreetmap.org/edit#map=16/40.62353/-111.54750) |
| Rendezvous Bowl | Condor | advanced | [edit](https://www.openstreetmap.org/edit#map=16/40.69057/-111.58630) |
| Snowonder | Iron Mountain | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/40.65809/-111.54926) |
| Sweet Pea | OBX/Saddleback/Sun Peak | easy | [edit](https://www.openstreetmap.org/edit#map=16/40.68249/-111.57814) |
| The Chutes | Bonanza/McConkey's/Pioneer | expert | [edit](https://www.openstreetmap.org/edit#map=16/40.62106/-111.52639) |
| The Drain | OBX/Saddleback/Sun Peak | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/40.68249/-111.57814) |
| Tombstone Alley | Peak 5/9990/Tombstone | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/40.66437/-111.57372) |
| Tube | OBX/Saddleback/Sun Peak | advanced | [edit](https://www.openstreetmap.org/edit#map=16/40.68249/-111.57814) |

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| 3 Kings | park | placed | [770890707](https://www.openstreetmap.org/way/770890707) | the same name |
| Pick 'N Shovel | park | placed | [770890708](https://www.openstreetmap.org/way/770890708) | a source names its runs |
| Pick Axe | park | placed | [10158573](https://www.openstreetmap.org/way/10158573) | the same name |
| Transitions Terrain Park | park | placed | [260779445](https://www.openstreetmap.org/way/260779445) | the same name but for the park words, in the listed area |
| Half Pipe | pipe | not placed | [edit](https://www.openstreetmap.org/edit#map=16/40.63858/-111.51490) | no run of that name |
| Little Kings | park | not placed | [edit](https://www.openstreetmap.org/edit#map=16/40.62652/-111.52690) | 4 runs fit it equally well (in the listed area; not on the list as another trail; a park's length and pitch; the park's level) |
| Mini Pipe | pipe | not placed | [edit](https://www.openstreetmap.org/edit#map=16/40.63858/-111.51490) | no run of that name |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 1900 | 7.1 | 4,212 | 28,147 | 4,558 |
| 2000 | 16.89 | 23,604 | 170,109 | 11,470 |
| 2100 | 10.55 | 20,292 | 185,089 | 19,465 |
| 2200 | 8.33 | 20,862 | 216,297 | 28,483 |
| 2300 | 8.41 | 22,011 | 226,896 | 29,582 |
| 2400 | 11.02 | 27,209 | 285,986 | 28,414 |
| 2500 | 13.21 | 31,345 | 318,306 | 26,468 |
| 2600 | 17.57 | 43,494 | 433,188 | 27,133 |
| 2700 | 17.94 | 37,622 | 380,253 | 23,288 |
| 2800 | 13.05 | 27,810 | 283,434 | 23,849 |
| 2900 | 6.36 | 12,434 | 114,015 | 19,888 |
| 3000 | 1.22 | 2,280 | 18,817 | 17,304 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| 10420 | 237 |
| base-of-eagle-lift | 31 |
| base-of-orange-bubble-express | 7 |
| base-of-tombstone-express | 203 |
| scott-hill | 104 |
| top-of-jupiter-lift | 276 |
| top-of-mcconkey-s-hi-speed-six-pack | 67 |
| top-of-ninety-nine-90-express | 12 |
| top-of-peak-5 | 354 |
| top-of-pioneer-lift | 147 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 528 | 137.3 | 2026-12-30 |
| mid heights | yes | 25 | 11.7 | 2026-12-30 |
| far heights | yes | 16 | 2.3 | 2026-12-30 |
| mask | yes | 132 | 11.1 | 2026-12-30 |
| AO | yes | 132 | 8.7 | 2026-12-30 |
| piste directions | yes | 132 | 0.6 | 2026-12-30 |
| moguls | yes | 132 | 0.8 | 2026-12-30 |
| afternoon bumps | yes | 36 | 0.1 | 2026-12-30 |
| cover | yes | 4 | 17.5 | 2026-12-30 |
| trees (crowns) | yes | 125 | 6.6 | 2026-12-30 |
| stands (stems) | yes | 125 | 15.6 | 2026-12-30 |
| far tree ring | yes | 82 | 3.4 | 2026-12-30 |
| shrubs | yes | 142 | 1.3 | 2026-12-30 |
| rocks | yes | 138 | 0.4 | 2026-12-30 |
