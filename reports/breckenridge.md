# Pack report: Breckenridge (`breckenridge`)

Build `20261230T110941Z-b0f56b`, pipeline `79389bd`, format 1. Report 2026-12-30T11:10:38Z by `pipeline/pack_report.py`.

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
| 5 | Heights fine, mid, far | ✅ | 2829 to 4223 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ⚠️ | rock 3.5% (reference 1.1%), canopy 48% : more rock than the reference by over 3x, check the thresholds |
| 7 | Trees and shrubs with species | ✅ | 0.32 M crowns + 2.50 M stems = 26.6 k per km2 (68% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 1.01 M crowns in 332 cells |
| 9 | features.json | ✅ | 37 lifts, 47 terminals, 2 boundary, 411 runs, 5450 buildings, 2535 roads, 163 water, 1341 peaks, 168 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | Starts at the top of Imperial Bowl (placed, resorts/breckenridge/start.json), on Imperial Bowl |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 157 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | 2 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ✅ | 29% of runs with a grooming record, 36 reports in raw; 92% of the green and blue run length groomed |
| 16 | Place names | ✅ | GNIS CO; 1341 peaks, 168 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/breckenridge/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/breckenridge/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 3525 m measured; canopy.grow_ndvi 0.1187; canopy.leaf_ndvi 0.3796; canopy.veg_ndvi 0.2575; rock.bare_ndvi 0.2575; rock.dark 60.0; rock.grey_sat 0.2; rock.ndvi 0.1523; treeline 3525 |
| 21 | Published figures | ✅ | 6 figures match (Wikipedia: Breckenridge Ski Resort; breckenridge.com terrain status, 2026-04-01; table below) |
| 22 | Terrain parks | ⚠️ | 3 placed, 0 estimated (a guess), 1 not placed |
| 23 | Groomed ground | ✅ | 404 ha smoothed, median 4 cm, 99% under 33 cm; 617 places (3286 m2) moved over 50 cm, the largest by run: Gondola Ski Back +1.43 m at 2818, 952; Lower Sawmill +1.42 m at 2594, -240; unnamed +1.16 m at 2276, -496; Get Away +1.09 m at 2654, 1688; Upper Lehman +1.00 m at 1286, -1730; Columbine +0.99 m at -240, -78; Lower Sundown +0.99 m at 1786, -662; Pioneer +0.97 m at -1002, 734; Sawmill +0.96 m at 990, -200; Snowflake +0.94 m at 2216, -74 |
| 24 | Trail signs | ✅ | 183 stand, 9 have no place (7 offMap, 1 lift, 1 trees); 194 of 225 named downhill runs are on one (86%); the rest: 21 area, 10 noPlace; rule c880a468 |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 106.0 |  |
| Trees (crowns + stems) per km2 | 26,606 | 39,201 |
| Rock share | 3.5% | 1.1% |
| Canopy share | 48% | 66% |
| Canopy on run centre lines | 4.8% | 3.7% |
| Groomed share | 3.1% |  |
| Crowns per km within 5 m of lift lines | 5.7 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 29% |  |
| Runs groomed in OSM | 52% |  |
| Green and blue run length groomed | 92% |  |
| Groomed mask on groomed run centre lines | 97% |  |
| Far ring crowns | 1,011,056 |  |
| Mean mogulScore by difficulty | advanced 0.43, easy 0.0, expert 0.77, extreme 0.36, intermediate 0.03, none 0.0 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** unnamed (advanced, 12 deg; nothing explains it; [way 469497483](https://www.openstreetmap.org/way/469497483)), unnamed (advanced, 13 deg; nothing explains it, and it is joined by 4 O'Clock (intermediate) and Springmeier (intermediate); [way 1572315485](https://www.openstreetmap.org/way/1572315485))

**Advanced or harder runs never over 15 deg, for a reason:** North Bowl Traverse (advanced, 8 deg; a traverse across 23 deg ground; [way 1577504524](https://www.openstreetmap.org/way/1577504524)), unnamed (advanced, 10 deg; a traverse across 16 deg ground; [way 1572315489](https://www.openstreetmap.org/way/1572315489)), Tunnel (advanced, 10 deg; the resort's trail list rates it advanced; [way 128932724](https://www.openstreetmap.org/way/128932724)), Wanderlust (advanced, 12 deg; the resort's trail list rates it advanced; [way 776343582](https://www.openstreetmap.org/way/776343582)), Flapjack (advanced, 14 deg; the resort's trail list rates it advanced; [way 128952694](https://www.openstreetmap.org/way/128952694))

**Lifts with the most crowns on the line:** BreckConnect Gondola (51), Snowflake (36), Peak 8 SuperConnect Lower (17), Freedom Superchair (14), Horseshoe Bowl T-Bar (10)

**Named downhill runs on no trail sign:** Art's Bowl, Black Bear Glade, Boneyard, Cabin Chute, Contest Bowl, Cucumber Bowl, Elysian Fields, Far East, and 23 more

## Published figures (gathered 2026-11-13 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Summit | 3,962 m (12,999 ft) | Wikipedia: Breckenridge Ski Resort | 3,914 m (12,841 ft) | ✅ | highest of the lift stations, -48 m |
| Base | 2,926 m (9,600 ft) | Wikipedia: Breckenridge Ski Resort | 2,913 m (9,557 ft) | ✅ | lowest of the lift stations, -13 m |
| Vertical | 1,036 m (3,399 ft) | Wikipedia: Breckenridge Ski Resort | 1,001 m (3,284 ft) | ✅ | -35 m (-3%) |
| Lifts | 20 | Wikipedia: Breckenridge Ski Resort | 37 | ✅ | 23 chairs and gondolas match: the published count leaves out surface lifts (37 in all) |
| Runs | 187 | Wikipedia: Breckenridge Ski Resort | 256 | ✅ | 256 run names over 411 segments, 49 unnamed; 137% of the published count; of the 192 trails on breckenridge.com terrain status, 2026-04-01, 189 have an OSM run and 3 have none (the OSM to-do below: not mapped in OSM, or named differently); 68 OSM names are not on the list |
| Skiable area | 11.8 km2 (2,908 acres) | Wikipedia: Breckenridge Ski Resort | 17.7 km2 (4,374 acres) | ✅ | run lines widened 50 m each side, plus the area runs, 1.50 times the published |

**OSM to-do: published trails with no OSM run** (3 of 192 on breckenridge.com terrain status, 2026-04-01). Map each one in OpenStreetMap (or fix its name there) and the next build has it; the link opens the editor where the trail's area's other runs are.

| Trail | Area | Difficulty | Where |
|---|---|---|---|
| Freeway | Peak 8 | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.47517/-106.07396) |
| Freeway Terrain Park | Peak 8 | terrain park | [edit](https://www.openstreetmap.org/edit#map=16/39.47517/-106.07396) |
| Toyota Banked Slalom | Peak 8 | terrain park | [edit](https://www.openstreetmap.org/edit#map=16/39.47517/-106.07396) |

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| Freeway Terrain Park | park | placed | [127129007](https://www.openstreetmap.org/way/127129007) | the hand layout |
| Eldorado Terrain Park | park | placed | [129586765](https://www.openstreetmap.org/way/129586765) | the hand layout |
| Freeway Superpipe | pipe | placed |  | the hand layout; in Freeway Terrain Park |
| Toyota Banked Slalom | race | not placed | [edit](https://www.openstreetmap.org/edit#map=16/39.47546/-106.07467) | a race course, not a park |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 2800 | 3.69 | 7,633 | 38,060 | 12,382 |
| 2900 | 14.57 | 42,834 | 322,271 | 25,067 |
| 3000 | 17.84 | 67,732 | 599,078 | 37,369 |
| 3100 | 12.27 | 56,938 | 498,925 | 45,311 |
| 3200 | 9.58 | 48,065 | 404,262 | 47,220 |
| 3300 | 8.61 | 42,502 | 320,311 | 42,153 |
| 3400 | 7.96 | 33,374 | 235,887 | 33,823 |
| 3500 | 7.47 | 16,090 | 79,810 | 12,834 |
| 3600 | 7.87 | 2,283 | 5,221 | 953 |
| 3700 | 7.13 | 33 | 5 | 5 |
| 3800 | 4.9 | 76 | 0 | 16 |
| 3900 | 2.41 | 96 | 0 | 40 |
| 4000 | 1.3 | 64 | 0 | 49 |
| 4100 | 0.36 | 33 | 0 | 91 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-colorado-superchair | 3 |
| base-of-peak-8-superconnect | 150 |
| base-of-quicksilver-superchair | 144 |
| crystal-peak | 3 |
| peak-10 | 2 |
| top-of-6-chair | 1 |
| top-of-falcon-superchair | 233 |
| top-of-horseshoe-bowl-t-bar | 0 |
| top-of-imperial-superchair | 0 |
| top-of-kensho-superchair | 0 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 420 | 109.0 | 2026-12-30 |
| mid heights | yes | 25 | 11.6 | 2026-12-30 |
| far heights | yes | 16 | 2.7 | 2026-12-30 |
| mask | yes | 110 | 10.5 | 2026-12-30 |
| AO | yes | 110 | 7.7 | 2026-12-30 |
| piste directions | yes | 110 | 0.4 | 2026-12-30 |
| moguls | yes | 110 | 0.7 | 2026-12-30 |
| afternoon bumps | yes | 30 | 0.0 | 2026-12-30 |
| cover | yes | 4 | 17.9 | 2026-12-30 |
| trees (crowns) | yes | 120 | 7.6 | 2026-12-30 |
| stands (stems) | yes | 111 | 12.5 | 2026-12-30 |
| far tree ring | yes | 332 | 24.3 | 2026-12-30 |
| shrubs | yes | 120 | 0.6 | 2026-12-30 |
| rocks | yes | 109 | 1.5 | 2026-12-30 |
