# Pack report: Heavenly Mountain (`heavenly`)

Build `20261230T193403Z-a20621`, pipeline `6be9e41`, format 1. Report 2026-12-30T19:35:00Z by `pipeline/pack_report.py`.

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
| 1 | Resort config | ⚠️ | EPSG:26911 (11N); no start_run |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ⚠️ | EVT, EVC and EVH; 41.2% of the forest in EVT classes the species rules don't name (west rules): over 20%, map them in species.classify_evt |
| 5 | Heights fine, mid, far | ✅ | 1790 to 3066 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ✅ | rock 2.2% (reference 1.1%), canopy 54% |
| 7 | Trees and shrubs with species | ⚠️ | 0.20 M crowns + 1.08 M stems = 19.5 k per km2 (50% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.48 M crowns in 154 cells |
| 9 | features.json | ⚠️ | 9 runs without a difficulty; 24 lifts, 42 terminals, 1 boundary, 173 runs, 2057 buildings, 1844 roads, 20 water, 918 peaks, 183 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Skyline Trail, top of Sky Express |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 99 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | 1 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ✅ | 35% of runs with a grooming record, 37 reports in raw; 96% of the green and blue run length groomed |
| 16 | Place names | ✅ | GNIS CA, NV; 918 peaks, 183 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/heavenly/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/heavenly/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 2800 m measured; canopy.grow_ndvi 0.08; canopy.leaf_ndvi 0.3; canopy.veg_ndvi 0.2; rock.bare_ndvi 0.2; rock.dark 90.0; rock.grey_sat 0.05; rock.ndvi 0.0769; treeline 2800 |
| 21 | Published figures | ⚠️ | skiable area off (Wikipedia: Heavenly Mountain Resort; table below) |
| 22 | Terrain parks | ✅ | 2 placed, 0 estimated (a guess), 0 not placed; generated lineup: Groove Park 1, Lakeview Park |
| 23 | Groomed ground | ✅ | 244.2 ha smoothed, median 6 cm, 99% under 37 cm; 638 places (2943 m2) moved over 50 cm, the largest by run: World Cup +1.29 m at -2070, -588; Sky Canyon +1.13 m at -2, -2166; unnamed +1.03 m at -2418, -484; Groove Park +1.01 m at -1528, -1502; Milky Way Bowl +1.00 m at 1208, -1936; Round-a-Bout +0.97 m at -2148, -1878; Skyline Trail +0.93 m at 808, -2472; Maggie's Canyon +0.92 m at -574, -1228; Swing Trail +0.92 m at -796, -1492; Maggie's +0.88 m at -1288, -1604 |
| 24 | Trail signs | ✅ | 104 stand, 3 have no place (2 trees, 1 park); 126 of 129 named downhill runs are on one (97%); the rest: 3 noPlace; rule 588abb4c |

Built on cached copies (this run could not refresh them, so the pack has their last good fetch):

- `osm/ski.json` from 2026-12-29, the OpenStreetMap change check failed
- `osm/built.json` from 2026-12-15, the OpenStreetMap change check failed
- `osm/natural.json` from 2026-11-25, the OpenStreetMap change check failed
- `osm/peaks_far.json` from 2026-12-20, the OpenStreetMap change check failed
- `osm/pistes_wide.json` from 2026-12-20, the OpenStreetMap change check failed

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 65.5 |  |
| Trees (crowns + stems) per km2 | 19,546 | 39,201 |
| Rock share | 2.2% | 1.1% |
| Canopy share | 54% | 66% |
| Canopy on run centre lines | 2.9% | 3.7% |
| Groomed share | 3.1% |  |
| Crowns per km within 5 m of lift lines | 13.0 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 35% |  |
| Runs groomed in OSM | 57% |  |
| Green and blue run length groomed | 96% |  |
| Groomed mask on groomed run centre lines | 97% |  |
| Far ring crowns | 482,967 |  |
| Mean mogulScore by difficulty | advanced 0.39, easy 0.0, expert 0.1, intermediate 0.14, none 0.0 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** Mott Canyon Trail (advanced, 12 deg; nothing explains it; [way 313466631](https://www.openstreetmap.org/way/313466631))

**Lifts with the most crowns on the line:** Heavenly Gondola (68), Mott Canyon (37), Gunbarrel Express (32), Galaxy (26), Stagecoach Express (25)

**Named downhill runs on no trail sign:** Fall Line, Ski Park, Southern Comfort

## Published figures (gathered 2026-11-13 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Summit | 3,068 m (10,066 ft) | Wikipedia: Heavenly Mountain Resort | 3,036 m (9,961 ft) | ✅ | highest of the lift stations, -32 m |
| Base | 1,907 m (6,257 ft) | Wikipedia: Heavenly Mountain Resort | 1,916 m (6,286 ft) | ✅ | lowest of the lift stations, +9 m |
| Vertical | 1,162 m (3,812 ft) | Wikipedia: Heavenly Mountain Resort | 1,120 m (3,675 ft) | ✅ | -42 m (-4%) |
| Lifts | 25 | Wikipedia: Heavenly Mountain Resort | 24 | ✅ | every lift (20 chairs and gondolas) |
| Runs | 97 | Wikipedia: Heavenly Mountain Resort | 129 | ✅ | 129 run names over 173 segments, 38 unnamed; 133% of the published count |
| Skiable area | 19.4 km2 (4,799 acres) | Wikipedia: Heavenly Mountain Resort | 7.4 km2 (1,826 acres) | ⚠️ | run lines widened 50 m each side, plus the area runs, 0.38 times the published: the resort counts more ground than its runs cover (glades, bowls and trees mapped as lines, or not at all); with the lifts all there, likely no part missing |

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| Groove Park | park | placed | [313466571](https://www.openstreetmap.org/way/313466571), [313466572](https://www.openstreetmap.org/way/313466572) | the same name |
| Lakeview Park | park | placed | [313466676](https://www.openstreetmap.org/way/313466676) | a source names its runs |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 1800 | 2.23 | 1,292 | 7,569 | 3,972 |
| 1900 | 12.98 | 35,874 | 179,002 | 16,559 |
| 2000 | 7.55 | 23,890 | 112,099 | 18,011 |
| 2100 | 6.89 | 20,835 | 154,316 | 25,415 |
| 2200 | 6.52 | 18,534 | 146,073 | 25,244 |
| 2300 | 5.08 | 16,191 | 105,594 | 23,961 |
| 2400 | 5.49 | 17,830 | 104,087 | 22,225 |
| 2500 | 4.99 | 17,697 | 95,693 | 22,725 |
| 2600 | 5.4 | 16,975 | 90,728 | 19,937 |
| 2700 | 4.12 | 14,381 | 57,579 | 17,462 |
| 2800 | 2.61 | 8,821 | 22,807 | 12,104 |
| 2900 | 1.39 | 4,260 | 6,922 | 8,071 |
| 3000 | 0.27 | 658 | 919 | 5,868 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-gunbarrel-express | 41 |
| base-of-powderbowl-express | 33 |
| base-of-sky-express | 39 |
| ledge | 280 |
| monument-peak | 46 |
| top-of-canyon-express | 25 |
| top-of-comet-express | 50 |
| top-of-dipper-express | 38 |
| top-of-olympic-express | 15 |
| top-of-sky-express | 41 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 272 | 70.9 | 2026-12-30 |
| mid heights | yes | 25 | 8.8 | 2026-12-30 |
| far heights | yes | 16 | 2.6 | 2026-12-30 |
| mask | yes | 72 | 11.3 | 2026-12-30 |
| AO | yes | 72 | 4.6 | 2026-12-30 |
| piste directions | yes | 72 | 0.3 | 2026-12-30 |
| moguls | yes | 72 | 0.4 | 2026-12-30 |
| afternoon bumps | yes | 20 | 0.0 | 2026-12-30 |
| cover | yes | 4 | 15.1 | 2026-12-30 |
| trees (crowns) | yes | 70 | 4.7 | 2026-12-30 |
| stands (stems) | yes | 70 | 10.2 | 2026-12-30 |
| far tree ring | yes | 154 | 11.6 | 2026-12-30 |
| shrubs | yes | 72 | 0.2 | 2026-12-30 |
| rocks | yes | 68 | 0.8 | 2026-12-30 |
