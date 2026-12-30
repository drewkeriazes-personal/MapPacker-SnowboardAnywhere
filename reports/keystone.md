# Pack report: Keystone (`keystone`)

Build `20261230T114406Z-d998b5`, pipeline `60722fa`, format 1. Report 2026-12-30T11:44:54Z by `pipeline/pack_report.py`.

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
| 1 | Resort config | ⚠️ | EPSG:26913 (13N); no start_run |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ✅ | EVT, EVC and EVH; 0.0% of the forest in EVT classes the species rules don't name (west rules) |
| 5 | Heights fine, mid, far | ✅ | 2804 to 3845 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ✅ | rock 0.9% (reference 1.1%), canopy 67% |
| 7 | Trees and shrubs with species | ✅ | 0.30 M crowns + 2.42 M stems = 38.0 k per km2 (97% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.93 M crowns in 280 cells |
| 9 | features.json | ✅ | 20 lifts, 27 terminals, 1 boundary, 210 runs, 535 buildings, 653 roads, 38 water, 1326 peaks, 202 labels (1 lifts with towers spaced by the pipeline, no OSM pylons) |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Ten Mile, top of Bergman Express |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 128 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | 6 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ✅ | 37% of runs with a grooming record, 24 reports in raw; 87% of the green and blue run length groomed |
| 16 | Place names | ✅ | GNIS CO; 1326 peaks, 202 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/keystone/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/keystone/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 3575 m measured; canopy.grow_ndvi 0.1067; canopy.leaf_ndvi 0.3659; canopy.veg_ndvi 0.2582; rock.bare_ndvi 0.2582; rock.dark 60.0; rock.grey_sat 0.2; rock.ndvi 0.1315; treeline 3575 |
| 21 | Published figures | ✅ | 6 figures match (Wikipedia: Keystone Resort; table below) |
| 22 | Terrain parks | ⚠️ | 1 placed, 1 estimated (a guess), 0 not placed; generated lineup: A51 I-70, A51 I-70 - Lower, A51 Park Lane, A51 Park Lane - Lower, A51 Main Street, Freda's Incubator |
| 23 | Groomed ground | ✅ | 252.2 ha smoothed, median 4 cm, 99% under 32 cm; 328 places (1604 m2) moved over 50 cm, the largest by run: unnamed +1.50 m at -2116, 2356; Richter +1.33 m at -2120, 2742; Jaybird +0.87 m at -1250, 3090; Park Lane +0.85 m at -2022, 2056; Schoolmarm +0.84 m at -1230, 3340; I-70 Cross Course +0.84 m at -2114, 2344; Last Chance +0.82 m at -1228, 2840; Ina's Way +0.79 m at -1026, 3466; Jacques St. James +0.78 m at -554, 2798; Scout +0.78 m at -924, 504 |
| 24 | Trail signs | ✅ | 130 stand, 3 have no place (2 trees, 1 lift); 154 of 157 named downhill runs are on one (98%); the rest: 3 noPlace; rule c880a468 |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 71.5 |  |
| Trees (crowns + stems) per km2 | 38,003 | 39,201 |
| Rock share | 0.9% | 1.1% |
| Canopy share | 67% | 66% |
| Canopy on run centre lines | 5.2% | 3.7% |
| Groomed share | 3.0% |  |
| Crowns per km within 5 m of lift lines | 6.9 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 37% |  |
| Runs groomed in OSM | 48% |  |
| Green and blue run length groomed | 87% |  |
| Groomed mask on groomed run centre lines | 98% |  |
| Far ring crowns | 934,844 |  |
| Mean mogulScore by difficulty | advanced 0.57, easy 0.0, extreme 0.21, intermediate 0.29, novice 0.0 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** unnamed (advanced, 4 deg; nothing explains it, and it is joined by Elk Run (intermediate); [way 1563006850](https://www.openstreetmap.org/way/1563006850)), To Diamond Back (advanced, 7 deg; nothing explains it, and it is joined by Mozart (intermediate); [way 1583728784](https://www.openstreetmap.org/way/1583728784)), Coyote Caper (advanced, 10 deg; nothing explains it, and it is joined by Anticipation (intermediate); [way 185576798](https://www.openstreetmap.org/way/185576798)), Coyote Caper (advanced, 13 deg; nothing explains it; [way 1494452629](https://www.openstreetmap.org/way/1494452629)), Park Lane (advanced, 15 deg; nothing explains it; [way 889064120](https://www.openstreetmap.org/way/889064120)), Erickson line (advanced, 15 deg; nothing explains it, and it is joined by Flying Dutchman (intermediate); [way 1598340353](https://www.openstreetmap.org/way/1598340353))

**Advanced or harder runs never over 15 deg, for a reason:** sampler (advanced, 7 deg; a traverse across 20 deg ground; [way 1383601248](https://www.openstreetmap.org/way/1383601248)), to lower go devil (advanced, 11 deg; a traverse across 18 deg ground; [way 1538446015](https://www.openstreetmap.org/way/1538446015)), Richter (advanced, 11 deg; a piece of a run that reaches 20 deg; [way 1343207539](https://www.openstreetmap.org/way/1343207539))

**Lifts with the most crowns on the line:** River Run Gondola (35), Outpost Gondola (28), Summit Express (26), Wayback (16), Santiago Express (10)

**Named downhill runs on no trail sign:** Jackwhacker, Mouse Trap, Narrow Gauge

## Published figures (gathered 2026-11-13 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Summit | 3,782 m (12,408 ft) | Wikipedia: Keystone Resort | 3,742 m (12,277 ft) | ✅ | highest of the lift stations, -40 m |
| Base | 2,829 m (9,281 ft) | Wikipedia: Keystone Resort | 2,829 m (9,281 ft) | ✅ | lowest of the lift stations, +0 m |
| Vertical | 953 m (3,127 ft) | Wikipedia: Keystone Resort | 913 m (2,995 ft) | ✅ | -40 m (-4%) |
| Lifts | 21 | Wikipedia: Keystone Resort | 20 | ✅ | every lift (13 chairs and gondolas) |
| Runs | 135 | Wikipedia: Keystone Resort | 157 | ✅ | 157 run names over 210 segments, 36 unnamed; 116% of the published count |
| Skiable area | 12.7 km2 (3,148 acres) | Wikipedia: Keystone Resort | 10.3 km2 (2,550 acres) | ✅ | run lines widened 50 m each side, plus the area runs, 0.81 times the published |

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| A51 | park | placed | [889064121](https://www.openstreetmap.org/way/889064121), [889064120](https://www.openstreetmap.org/way/889064120), [889064119](https://www.openstreetmap.org/way/889064119) | a source names its runs |
| Freda's Incubator | park | **estimated, a guess** | [185329710](https://www.openstreetmap.org/way/185329710) | not on the list as another trail; a park's length and pitch; the park's level; the run a trail map draws it on |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 2800 | 5.04 | 13,109 | 93,887 | 21,220 |
| 2900 | 6.29 | 28,745 | 247,186 | 43,875 |
| 3000 | 7.95 | 37,737 | 327,256 | 45,918 |
| 3100 | 7.95 | 40,685 | 355,013 | 49,762 |
| 3200 | 9.98 | 52,465 | 437,122 | 49,036 |
| 3300 | 10.52 | 56,944 | 464,525 | 49,556 |
| 3400 | 8.25 | 40,951 | 329,591 | 44,887 |
| 3500 | 7.12 | 22,878 | 163,955 | 26,242 |
| 3600 | 5.49 | 1,477 | 5,148 | 1,207 |
| 3700 | 2.76 | 35 | 5 | 14 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-peru-express | 65 |
| base-of-river-run-gondola | 93 |
| base-of-santiago-express | 126 |
| bear-mountain | 1 |
| independence-mountain | 0 |
| top-of-a-51 | 80 |
| top-of-bergman-express | 0 |
| top-of-outback-express | 46 |
| top-of-river-run-gondola | 42 |
| top-of-wayback | 260 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 300 | 75.9 | 2026-12-30 |
| mid heights | yes | 25 | 11.7 | 2026-12-30 |
| far heights | yes | 16 | 2.7 | 2026-12-30 |
| mask | yes | 80 | 5.3 | 2026-12-30 |
| AO | yes | 80 | 4.8 | 2026-12-30 |
| piste directions | yes | 80 | 0.2 | 2026-12-30 |
| moguls | yes | 80 | 0.4 | 2026-12-30 |
| afternoon bumps | yes | 20 | 0.0 | 2026-12-30 |
| cover | yes | 4 | 15.6 | 2026-12-30 |
| trees (crowns) | yes | 80 | 7.1 | 2026-12-30 |
| stands (stems) | yes | 78 | 10.4 | 2026-12-30 |
| far tree ring | yes | 280 | 22.4 | 2026-12-30 |
| shrubs | yes | 79 | 0.3 | 2026-12-30 |
| rocks | yes | 77 | 0.3 | 2026-12-30 |
