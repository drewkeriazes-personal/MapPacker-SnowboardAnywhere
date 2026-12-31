# Pack report: Keystone (`keystone`)

Build `20261231T100115Z-08a6c4`, pipeline `c60421d`, format 1. Report 2026-12-31T10:02:17Z by `pipeline/pack_report.py`.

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
| 9 | features.json | ✅ | 20 lifts, 27 terminals, 1 boundary, 212 runs, 535 buildings, 653 roads, 38 water, 1326 peaks, 202 labels (1 lifts with towers spaced by the pipeline, no OSM pylons) |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Ten Mile, top of Bergman Express |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 128 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | 7 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ✅ | 36% of runs with a grooming record, 24 reports in raw; 87% of the green and blue run length groomed |
| 16 | Place names | ✅ | GNIS CO; 1326 peaks, 202 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/keystone/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/keystone/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 3575 m measured; canopy.grow_ndvi 0.1067; canopy.leaf_ndvi 0.3659; canopy.veg_ndvi 0.2582; rock.bare_ndvi 0.2582; rock.dark 60.0; rock.grey_sat 0.2; rock.ndvi 0.1315; treeline 3575 |
| 21 | Published figures | ✅ | 6 figures match (Wikipedia: Keystone Resort; table below) |
| 22 | Terrain parks | ⚠️ | 1 placed, 1 estimated (a guess), 0 not placed; generated lineup: A51 I-70, A51 I-70 - Lower, A51 Park Lane, A51 Park Lane - Lower, A51 Main Street, Freda's Incubator |
| 23 | Groomed ground | ✅ | 254.4 ha smoothed, median 4 cm, 99% under 32 cm; 330 places (1727 m2) moved over 50 cm, the largest by run: unnamed +1.50 m at -2116, 2356; Richter +1.33 m at -2120, 2742; Jaybird +0.87 m at -1250, 3090; Park Lane +0.85 m at -2022, 2056; Schoolmarm +0.84 m at -1230, 3340; I-70 Cross Course +0.84 m at -2114, 2344; Last Chance +0.82 m at -1228, 2840; Ina's Way +0.79 m at -1026, 3466; Jacques St. James +0.78 m at -554, 2798; Scout +0.78 m at -924, 504 |
| 24 | Trail signs | ✅ | 132 stand, 2 have no place (1 lift, 1 trees); 156 of 158 named downhill runs are on one (98%); the rest: 2 noPlace; rule 588abb4c |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 71.5 |  |
| Trees (crowns + stems) per km2 | 38,005 | 39,201 |
| Rock share | 0.9% | 1.1% |
| Canopy share | 67% | 66% |
| Canopy on run centre lines | 5.7% | 3.7% |
| Groomed share | 3.0% |  |
| Crowns per km within 5 m of lift lines | 7.2 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 36% |  |
| Runs groomed in OSM | 48% |  |
| Green and blue run length groomed | 87% |  |
| Groomed mask on groomed run centre lines | 98% |  |
| Far ring crowns | 934,844 |  |
| Mean mogulScore by difficulty | advanced 0.57, easy 0.0, extreme 0.21, intermediate 0.29, novice 0.0 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** unnamed (advanced, 4 deg; nothing explains it, and it is joined by Elk Run (intermediate); [way 1563006850](https://www.openstreetmap.org/way/1563006850)), Coyote Caper (advanced, 6 deg; nothing explains it; [way 1598856537](https://www.openstreetmap.org/way/1598856537)), To Diamond Back (advanced, 7 deg; nothing explains it, and it is joined by Mozart (intermediate); [way 1583728784](https://www.openstreetmap.org/way/1583728784)), Coyote Caper (advanced, 11 deg; nothing explains it; [way 185576798](https://www.openstreetmap.org/way/185576798)), Coyote Caper (advanced, 13 deg; nothing explains it; [way 1494452629](https://www.openstreetmap.org/way/1494452629)), Park Lane (advanced, 15 deg; nothing explains it; [way 889064120](https://www.openstreetmap.org/way/889064120)), Erickson line (advanced, 15 deg; nothing explains it, and it is joined by Flying Dutchman (intermediate); [way 1598340353](https://www.openstreetmap.org/way/1598340353))

**Advanced or harder runs never over 15 deg, for a reason:** sampler (advanced, 7 deg; a traverse across 20 deg ground; [way 1383601248](https://www.openstreetmap.org/way/1383601248)), to lower go devil (advanced, 11 deg; a traverse across 18 deg ground; [way 1538446015](https://www.openstreetmap.org/way/1538446015)), Richter (advanced, 11 deg; a piece of a run that reaches 20 deg; [way 1343207539](https://www.openstreetmap.org/way/1343207539))

**Lifts with the most crowns on the line:** River Run Gondola (35), Outpost Gondola (30), Summit Express (25), Wayback (16), Santiago Express (10)

**Named downhill runs on no trail sign:** Jackwhacker, Mouse Trap

## Published figures (gathered 2026-11-13 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Summit | 3,782 m (12,408 ft) | Wikipedia: Keystone Resort | 3,742 m (12,277 ft) | ✅ | highest of the lift stations, -40 m |
| Base | 2,829 m (9,281 ft) | Wikipedia: Keystone Resort | 2,829 m (9,281 ft) | ✅ | lowest of the lift stations, +0 m |
| Vertical | 953 m (3,127 ft) | Wikipedia: Keystone Resort | 913 m (2,995 ft) | ✅ | -40 m (-4%) |
| Lifts | 21 | Wikipedia: Keystone Resort | 20 | ✅ | every lift (13 chairs and gondolas) |
| Runs | 135 | Wikipedia: Keystone Resort | 158 | ✅ | 158 run names over 212 segments, 36 unnamed; 117% of the published count |
| Skiable area | 12.7 km2 (3,148 acres) | Wikipedia: Keystone Resort | 10.3 km2 (2,555 acres) | ✅ | run lines widened 50 m each side, plus the area runs, 0.81 times the published |

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| A51 | park | placed | [889064121](https://www.openstreetmap.org/way/889064121), [889064120](https://www.openstreetmap.org/way/889064120), [889064119](https://www.openstreetmap.org/way/889064119) | a source names its runs |
| Freda's Incubator | park | **estimated, a guess** | [185329710](https://www.openstreetmap.org/way/185329710) | not on the list as another trail; a park's length and pitch; the park's level; the run a trail map draws it on |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 2800 | 5.04 | 13,109 | 93,919 | 21,227 |
| 2900 | 6.29 | 28,718 | 246,735 | 43,799 |
| 3000 | 7.95 | 37,737 | 327,089 | 45,897 |
| 3100 | 7.95 | 40,684 | 355,152 | 49,779 |
| 3200 | 9.98 | 52,465 | 437,431 | 49,066 |
| 3300 | 10.52 | 56,944 | 464,679 | 49,570 |
| 3400 | 8.25 | 40,951 | 329,654 | 44,895 |
| 3500 | 7.12 | 22,879 | 164,127 | 26,266 |
| 3600 | 5.49 | 1,479 | 5,102 | 1,199 |
| 3700 | 2.76 | 35 | 2 | 13 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-peru-express | 64 |
| base-of-river-run-gondola | 94 |
| base-of-santiago-express | 126 |
| bear-mountain | 1 |
| independence-mountain | 0 |
| top-of-a-51 | 79 |
| top-of-bergman-express | 0 |
| top-of-outback-express | 45 |
| top-of-river-run-gondola | 38 |
| top-of-wayback | 262 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 300 | 75.9 | 2026-12-31 |
| mid heights | yes | 25 | 11.7 | 2026-12-31 |
| far heights | yes | 16 | 2.7 | 2026-12-31 |
| mask | yes | 80 | 5.4 | 2026-12-31 |
| AO | yes | 80 | 4.8 | 2026-12-31 |
| piste directions | yes | 80 | 0.2 | 2026-12-31 |
| moguls | yes | 80 | 0.4 | 2026-12-31 |
| afternoon bumps | yes | 20 | 0.0 | 2026-12-31 |
| cover | yes | 4 | 15.6 | 2026-12-31 |
| trees (crowns) | yes | 80 | 7.1 | 2026-12-31 |
| stands (stems) | yes | 78 | 10.4 | 2026-12-31 |
| far tree ring | yes | 280 | 22.4 | 2026-12-31 |
| shrubs | yes | 79 | 0.3 | 2026-12-31 |
| rocks | yes | 77 | 0.3 | 2026-12-31 |
