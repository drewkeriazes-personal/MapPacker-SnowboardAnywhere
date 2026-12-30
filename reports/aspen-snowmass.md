# Pack report: Aspen Snowmass (`aspen-snowmass`)

Build `20261230T191822Z-222eb5`, pipeline `273df5a`, format 1. Report 2026-12-30T19:19:18Z by `pipeline/pack_report.py`.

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
| 1 | Resort config | ⚠️ | EPSG:26913 (13N); no start_run |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ✅ | EVT, EVC and EVH; 0.0% of the forest in EVT classes the species rules don't name (west rules) |
| 5 | Heights fine, mid, far | ✅ | 2406 to 3994 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ⚠️ | rock 5.4% (reference 1.1%), canopy 11% : more rock than the reference by over 3x, check the thresholds |
| 7 | Trees and shrubs with species | ⚠️ | 0.05 M crowns + 0.35 M stems = 5.8 k per km2 (15% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.28 M crowns in 124 cells |
| 9 | features.json | ✅ | 18 lifts, 28 terminals, 1 boundary, 209 runs, 1329 buildings, 648 roads, 46 water, 994 peaks, 82 labels (1 lifts with towers spaced by the pipeline, no OSM pylons) |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on High Pass, top of Cirque T-Bar |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 120 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | 3 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ❌ | 0% of runs with a grooming record, 0 reports in raw; 15% of the green and blue run length groomed (few groomers: a grooming source missing or its names not matched to OSM) |
| 16 | Place names | ✅ | GNIS CO; 994 peaks, 82 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/aspen-snowmass/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/aspen-snowmass/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 3600 m measured; canopy.grow_ndvi 0.1319; canopy.leaf_ndvi 0.3263; canopy.veg_ndvi 0.2336; rock.bare_ndvi 0.2336; rock.dark 65.6667; rock.grey_sat 0.2; rock.ndvi 0.1545; treeline 3600 |
| 21 | Published figures | ➖ | no English Wikipedia article with an Infobox ski area for Aspen Snowmass |
| 22 | Terrain parks | ⚠️ | 2 placed, 0 estimated (a guess), 1 not placed; generated lineup: Lowdown Park, Snowmass Park Cabin, Snowmass Park Cabin - Lower, Snowmass Park 2 |
| 23 | Groomed ground | ✅ | 73.4 ha smoothed, median 2 cm, 99% under 21 cm; 6 places (12 m2) moved over 50 cm, the largest by run: 63 +0.60 m at 2518, 3570; High Pass +0.54 m at -800, -2616; 60 +0.53 m at 1752, 3298; Terminator +0.53 m at 2810, 1888; Cabin +0.53 m at -908, 1238 |
| 24 | Trail signs | ✅ | 111 stand; 128 of 131 named downhill runs are on one (97%); the rest: 3 far; rule 588abb4c |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 68.9 |  |
| Trees (crowns + stems) per km2 | 5,774 | 39,201 |
| Rock share | 5.4% | 1.1% |
| Canopy share | 11% | 66% |
| Canopy on run centre lines | 0.0% | 3.7% |
| Groomed share | 0.9% |  |
| Crowns per km within 5 m of lift lines | 0.0 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 0% |  |
| Runs groomed in OSM | 24% |  |
| Green and blue run length groomed | 15% |  |
| Groomed mask on groomed run centre lines | 100% |  |
| Far ring crowns | 275,208 |  |
| Mean mogulScore by difficulty | advanced 0.47, easy 0.0, expert 0.53, extreme 0.34, intermediate 0.13 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** Hanging Valley Exit (expert, 10 deg; nothing explains it; [way 1451781843](https://www.openstreetmap.org/way/1451781843)), Weird Woods (expert, 12 deg; nothing explains it; [way 1451781846](https://www.openstreetmap.org/way/1451781846)), Wildcat (Lower) (advanced, 13 deg; nothing explains it; [way 556749711](https://www.openstreetmap.org/way/556749711))

**Advanced or harder runs never over 15 deg, for a reason:** Hanging Valley Exit (expert, 9 deg; a traverse across 19 deg ground; [way 1451781842](https://www.openstreetmap.org/way/1451781842))

**Named downhill runs on no trail sign:** Frog Pond Glades, Powerline Glades, Sneaky's Glades

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| Lowdown Park | park | placed | [1566844037](https://www.openstreetmap.org/way/1566844037) | a source names its runs |
| Makaha Park | park | not placed |  | Lowdown Park has the better claim to way 1566844037 |
| Snowmass Park | park | placed | [556749560](https://www.openstreetmap.org/way/556749560), [1566844032](https://www.openstreetmap.org/way/1566844032), [1566844033](https://www.openstreetmap.org/way/1566844033), [1566844034](https://www.openstreetmap.org/way/1566844034) | a source names its runs |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 2400 | 2.69 | 0 | 0 | 0 |
| 2500 | 7.16 | 0 | 0 | 0 |
| 2600 | 6.6 | 3 | 10 | 2 |
| 2700 | 6.67 | 965 | 10,868 | 1,775 |
| 2800 | 5.54 | 3,130 | 29,641 | 5,916 |
| 2900 | 5.56 | 4,284 | 41,821 | 8,292 |
| 3000 | 6.1 | 6,350 | 59,114 | 10,732 |
| 3100 | 5.47 | 6,479 | 55,427 | 11,310 |
| 3200 | 5.17 | 6,957 | 52,555 | 11,517 |
| 3300 | 4.99 | 7,411 | 48,546 | 11,215 |
| 3400 | 3.87 | 5,217 | 29,868 | 9,059 |
| 3500 | 3.35 | 4,073 | 20,237 | 7,267 |
| 3600 | 3.01 | 1,361 | 3,376 | 1,575 |
| 3700 | 1.75 | 24 | 7 | 18 |
| 3800 | 0.78 | 1 | 0 | 1 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-elk-camp | 0 |
| base-of-two-creeks | 0 |
| base-of-village-express | 0 |
| burnt-mountain | 0 |
| eagle-mountain | 0 |
| top-of-cirque-t-bar | 0 |
| top-of-elk-camp | 0 |
| top-of-high-alpine | 0 |
| top-of-sam-s-knob | 0 |
| top-of-sheer-bliss | 0 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 289 | 69.3 | 2026-12-30 |
| mid heights | yes | 25 | 12.1 | 2026-12-30 |
| far heights | yes | 16 | 2.8 | 2026-12-30 |
| mask | yes | 81 | 5.1 | 2026-12-30 |
| AO | yes | 81 | 4.2 | 2026-12-30 |
| piste directions | yes | 81 | 0.1 | 2026-12-30 |
| moguls | yes | 81 | 1.0 | 2026-12-30 |
| afternoon bumps | yes | 25 | 0.0 | 2026-12-30 |
| cover | yes | 4 | 8.9 | 2026-12-30 |
| trees (crowns) | yes | 24 | 1.1 | 2026-12-30 |
| stands (stems) | yes | 24 | 2.2 | 2026-12-30 |
| far tree ring | yes | 124 | 6.6 | 2026-12-30 |
| shrubs | yes | 80 | 0.5 | 2026-12-30 |
| rocks | yes | 79 | 1.5 | 2026-12-30 |
