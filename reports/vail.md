# Pack report: Vail (`vail`)

Build `20261227T141502Z-1f27ae`, pipeline `3c504f1`, format 1. Report 2026-12-27T14:15:28Z by `pipeline/pack_report.py`.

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
| 1 | Resort config | ✅ | EPSG:26913 (13N) |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ✅ | EVT, EVC and EVH; 0.0% of the forest in EVT classes the species rules don't name (west rules) |
| 5 | Heights fine, mid, far | ✅ | 2409 to 3603 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ✅ | rock 1.1% (reference 1.1%), canopy 66% |
| 7 | Trees and shrubs with species | ✅ | 0.52 M crowns + 3.83 M stems = 32.1 k per km2 (82% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 1.31 M crowns in 363 cells |
| 9 | features.json | ✅ | 33 lifts, 46 terminals, 1 boundary, 369 runs, 1963 buildings, 1409 roads, 42 water, 1324 peaks, 116 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | Starts at The Legendary Back Bowls (landmark, resorts/vail/landmarks.json), on Timberline Catwalk |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 180 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 10 lines |
| 14 | Validated | ⚠️ | 5 advanced+ runs never over 15 deg; 18 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ✅ | 52% of runs with a grooming record, 46 reports in raw; 90% of the green and blue run length groomed |
| 16 | Place names | ✅ | GNIS CO; 1324 peaks, 116 town labels |
| 17 | Main menu shot and ghosts | ✅ | hand-made, resorts/vail/attract/: 52 ghost takes in the pack |
| 18 | Landmark | ✅ | 1 in the pack (The Legendary Back Bowls) |
| 19 | Compare spots against photos | ✅ | 15 spots with a Street View or photo in resorts/vail/compare, 3 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 3550 m measured; canopy.grow_ndvi 0.15; canopy.leaf_ndvi 0.45; canopy.veg_ndvi 0.3; rock.bare_ndvi 0.3; rock.dark 60.0; rock.grey_sat 0.2; rock.ndvi 0.18; treeline 3550 |
| 21 | Published figures | ✅ | 6 figures match (Wikipedia: Vail Ski Resort; vail.com terrain status, 2026-04-01; table below) |
| 22 | Terrain parks | ✅ | 1 placed, 0 estimated (a guess), 0 not placed |
| 23 | Groomed ground | ✅ | 524.6 ha smoothed, median 4 cm, 99% under 36 cm; 1145 places (6528 m2) moved over 50 cm, the largest by run: Simba +1.32 m at -3856, 3418; Whistle Pig +1.13 m at -1346, 1326; Sundown Catwalk +1.11 m at -1588, -226; Sun Up Catwalk +1.08 m at -316, -618; Windisch Way +1.07 m at -1896, 3966; Chair 15 +1.04 m at -3106, 2306; Riva Catwalk +1.02 m at -1954, 4082; Cold Feet +0.98 m at -1984, 2018; Mill Creek Road +0.96 m at -1652, 3242; Meadows +0.95 m at -1590, 1448 |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 135.7 |  |
| Trees (crowns + stems) per km2 | 32,092 | 39,201 |
| Rock share | 1.1% | 1.1% |
| Canopy share | 66% | 66% |
| Canopy on run centre lines | 3.8% | 3.7% |
| Groomed share | 3.2% |  |
| Crowns per km within 5 m of lift lines | 12.7 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 52% |  |
| Runs groomed in OSM | 55% |  |
| Green and blue run length groomed | 90% |  |
| Groomed mask on groomed run centre lines | 99% |  |
| Far ring crowns | 1,307,506 |  |
| Mean mogulScore by difficulty | advanced 0.45, easy 0.0, expert 0.88, intermediate 0.05 | |

**Advanced or harder runs never over 15 deg:** Windows Road (advanced, 3 deg), Resolution (advanced, 8 deg), Windows Road (advanced, 12 deg), Ptarmigan Ridge (advanced, 14 deg), Sundown Catwalk (advanced, 15 deg)

**Lifts with the most crowns on the line:** Orient Express Lift (104), Riva Bahn Express Lift (57), Skyline Express Lift (44), Northwoods Express Lift (36), High Noon Express Lift (35)

## Published figures (gathered 2026-11-13 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Summit | 3,527 m (11,572 ft) | Wikipedia: Vail Ski Resort | 3,526 m (11,568 ft) | ✅ | highest of the lift stations, -1 m |
| Base | 2,475 m (8,120 ft) | Wikipedia: Vail Ski Resort | 2,454 m (8,051 ft) | ✅ | lowest of the lift stations, -21 m |
| Vertical | 1,052 m (3,451 ft) | Wikipedia: Vail Ski Resort | 1,072 m (3,517 ft) | ✅ | +20 m (+2%) |
| Lifts | 31 | Wikipedia: Vail Ski Resort | 33 | ✅ | every lift (23 chairs and gondolas) |
| Runs | 195 | Wikipedia: Vail Ski Resort | 212 | ✅ | 212 run names over 369 segments, 65 unnamed; 109% of the published count; of the 277 trails on vail.com terrain status, 2026-04-01, 247 have an OSM run and 30 have none (the OSM to-do below: not mapped in OSM, or named differently); 12 OSM names are not on the list |
| Skiable area | 21.5 km2 (5,318 acres) | Wikipedia: Vail Ski Resort | 17.7 km2 (4,374 acres) | ✅ | run lines widened 50 m each side, plus the area runs, 0.82 times the published |

**OSM to-do: published trails with no OSM run** (30 of 277 on vail.com terrain status, 2026-04-01). Map each one in OpenStreetMap (or fix its name there) and the next build has it; the link opens the editor where the trail's area's other runs are.

| Trail | Area | Difficulty | Where |
|---|---|---|---|
| 10% Road | Game Creek Bowl | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.60724/-106.38066) |
| 12 to 1 Connector | Golden Peak | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.62851/-106.36189) |
| Buckskin Glade | Mid-Vail | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.62133/-106.36857) |
| Bwana Junction | Lionshead | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.62876/-106.38545) |
| Faro Glade | Game Creek Bowl | advanced | [edit](https://www.openstreetmap.org/edit#map=16/39.60724/-106.38066) |
| G-Force Alley | Mid-Vail | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.62133/-106.36857) |
| Ha Ha - West | Lionshead | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.62876/-106.38545) |
| Headwall Ridge | Sun Up Bowl | advanced | [edit](https://www.openstreetmap.org/edit#map=16/39.59756/-106.35080) |
| High Noon Ridge | Sun Up Bowl | advanced | [edit](https://www.openstreetmap.org/edit#map=16/39.59756/-106.35080) |
| Highline Runout | North East Bowl | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.61159/-106.34606) |
| Inner Mongolia | Mongolia Bowl | advanced |  |
| Lionsway - Lower | Mid-Vail | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.62133/-106.36857) |
| Lionsway - Upper | Mid-Vail | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.62133/-106.36857) |
| Lodgepole Gulch Cutoff | Lionshead | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.62876/-106.38545) |
| Magic Forest | Lionshead | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.62876/-106.38545) |
| Marmot South Gate | Tea Cup Bowl | advanced | [edit](https://www.openstreetmap.org/edit#map=16/39.59190/-106.34133) |
| Outer Mongolia | Mongolia Bowl | advanced |  |
| Owl's Roost 1 | Lionshead | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.62876/-106.38545) |
| Owl's Roost 2 | Lionshead | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.62876/-106.38545) |
| Poker Flats | Game Creek Bowl | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.60724/-106.38066) |
| Powerline | Mid-Vail | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.62133/-106.36857) |
| Ricky's Tube | Sun Down Bowl | advanced | [edit](https://www.openstreetmap.org/edit#map=16/39.59790/-106.36645) |
| Rip's Ride Teaching Area | Golden Peak | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.62851/-106.36189) |
| Spring Catwalk | Lionshead | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.62876/-106.38545) |
| Swingsville Ridge | Mid-Vail | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.62133/-106.36857) |
| The Divide Ridge | Blue Sky Basin | advanced | [edit](https://www.openstreetmap.org/edit#map=16/39.57473/-106.32699) |
| Timberline Face - East | North East Bowl | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.61159/-106.34606) |
| Timberline Face - South | North East Bowl | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.61159/-106.34606) |
| Tin Pants Connector | North East Bowl | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.61159/-106.34606) |
| Two Elk Ridge | Tea Cup Bowl | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.59190/-106.34133) |

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| Golden Peak Terrain Park | park | placed | [191547027](https://www.openstreetmap.org/way/191547027) | the hand layout |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 2400 | 6.34 | 11,812 | 61,040 | 11,490 |
| 2500 | 10.0 | 24,562 | 156,602 | 18,123 |
| 2600 | 8.35 | 28,541 | 172,683 | 24,091 |
| 2700 | 10.03 | 41,517 | 270,526 | 31,119 |
| 2800 | 11.94 | 53,309 | 374,409 | 35,834 |
| 2900 | 13.43 | 59,399 | 443,519 | 37,452 |
| 3000 | 15.39 | 64,062 | 503,017 | 36,843 |
| 3100 | 18.2 | 71,542 | 580,054 | 35,801 |
| 3200 | 17.8 | 72,082 | 567,532 | 35,941 |
| 3300 | 15.26 | 61,034 | 451,578 | 33,588 |
| 3400 | 7.54 | 29,037 | 221,525 | 33,213 |
| 3500 | 1.39 | 4,274 | 31,929 | 26,003 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| back-bowls-campbells | 4 |
| back-bowls-sign | 23 |
| back-bowls-yonder | 0 |
| blue-sky-belles-camp | 248 |
| blue-sky-hornsilver | 211 |
| blue-sky-in-the-wuides | 33 |
| blue-sky-petes-express | 232 |
| blue-sky-the-divide | 276 |
| born-free | 112 |
| china-bowl-north-rim | 0 |
| china-bowl-poppyfields | 0 |
| eagles-nest-deck | 18 |
| mid-vail-wildwood | 109 |
| mongolia-bowl | 2 |
| prima-browns-face | 214 |
| sleepy-time-road | 2 |
| the-slot-corner | 2 |
| the-slot-lower | 1 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 529 | 144.1 | 2026-12-27 |
| mid heights | yes | 25 | 12.0 | 2026-12-27 |
| far heights | yes | 16 | 2.8 | 2026-12-27 |
| mask | yes | 144 | 12.2 | 2026-12-27 |
| AO | yes | 144 | 9.3 | 2026-12-27 |
| piste directions | yes | 144 | 0.5 | 2026-12-27 |
| moguls | yes | 144 | 1.1 | 2026-12-27 |
| afternoon bumps | yes | 36 | 0.1 | 2026-12-27 |
| cover | yes | 4 | 23.2 | 2026-12-27 |
| trees (crowns) | yes | 144 | 12.5 | 2026-12-27 |
| stands (stems) | yes | 144 | 22.0 | 2026-12-27 |
| far tree ring | yes | 363 | 31.4 | 2026-12-27 |
| shrubs | yes | 144 | 1.1 | 2026-12-27 |
| rocks | yes | 140 | 0.7 | 2026-12-27 |
