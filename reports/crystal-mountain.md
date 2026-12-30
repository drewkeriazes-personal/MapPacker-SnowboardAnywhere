# Pack report: Crystal Mountain (`crystal-mountain`)

Build `20261230T192803Z-a57701`, pipeline `273df5a`, format 1. Report 2026-12-30T19:28:48Z by `pipeline/pack_report.py`.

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
| 1 | Resort config | ⚠️ | EPSG:26910 (10N); no start_run |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ⚠️ | EVT, EVC and EVH; 33.9% of the forest in EVT classes the species rules don't name (west rules): over 20%, map them in species.classify_evt |
| 5 | Heights fine, mid, far | ✅ | 979 to 2135 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ⚠️ | rock 6.9% (reference 1.1%), canopy 13% : more rock than the reference by over 3x, check the thresholds |
| 7 | Trees and shrubs with species | ⚠️ | 0.03 M crowns + 0.16 M stems = 4.8 k per km2 (12% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.47 M crowns in 131 cells |
| 9 | features.json | ✅ | 11 lifts, 20 terminals, 1 boundary, 156 runs, 94 buildings, 192 roads, 16 water, 1097 peaks, 226 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Chairline Left, top of Chair 6 |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 63 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | 1 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ❌ | 0% of runs with a grooming record, 0 reports in raw; 12% of the green and blue run length groomed (few groomers: a grooming source missing or its names not matched to OSM) |
| 16 | Place names | ✅ | GNIS OR, WA; 1097 peaks, 226 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/crystal-mountain/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/crystal-mountain/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 1850 m measured; canopy.grow_ndvi 0.15; canopy.leaf_ndvi 0.3575; canopy.veg_ndvi 0.3; rock.bare_ndvi 0.3; rock.dark 70.6667; rock.grey_sat 0.0811; rock.ndvi 0.1879; treeline 1850 |
| 21 | Published figures | ✅ | 6 figures match (Wikipedia: Crystal Mountain (Washington); table below) |
| 22 | Terrain parks | ⚠️ | 2 placed, 1 estimated (a guess), 0 not placed; generated lineup: Arwine's Park, Sudden Drop Park, Disco Park, Disco Park - Lower |
| 23 | Groomed ground | ✅ | 18 ha smoothed, median 3 cm, 99% under 26 cm; 22 places (118 m2) moved over 50 cm, the largest by run: Sudden Drop +0.95 m at 634, -350; Green Valley +0.69 m at -202, 602; Jeremy's Road +0.67 m at -952, 1002; Discovery Meadow -0.65 m at 1026, -188 |
| 24 | Trail signs | ✅ | 124 stand, 1 have no place (1 park); 137 of 139 named downhill runs are on one (98%); the rest: 1 climb, 1 noPlace; rule 588abb4c |

Built on cached copies (this run could not refresh them, so the pack has their last good fetch):

- `osm/ski.json` from 2026-12-29, the OpenStreetMap change check failed
- `osm/built.json` from 2026-12-29, the OpenStreetMap change check failed
- `osm/natural.json` from 2026-12-12, the OpenStreetMap change check failed
- `osm/peaks_far.json` from 2026-12-12, the OpenStreetMap change check failed
- `osm/pistes_wide.json` from 2026-12-12, the OpenStreetMap change check failed

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 40.0 |  |
| Trees (crowns + stems) per km2 | 4,841 | 39,201 |
| Rock share | 6.9% | 1.1% |
| Canopy share | 13% | 66% |
| Canopy on run centre lines | 0.9% | 3.7% |
| Groomed share | 0.4% |  |
| Crowns per km within 5 m of lift lines | 0.0 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 0% |  |
| Runs groomed in OSM | 5% |  |
| Green and blue run length groomed | 12% |  |
| Groomed mask on groomed run centre lines | 100% |  |
| Far ring crowns | 471,967 |  |
| Mean mogulScore by difficulty | advanced 0.42, easy 0.0, expert 0.44, extreme 0.29, freeride 0.45, intermediate 0.24, none 0.0 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** Upper Boondoggle. (advanced, 15 deg; nothing explains it; [way 1357545511](https://www.openstreetmap.org/way/1357545511))

**Advanced or harder runs never over 15 deg, for a reason:** 13-F (advanced, 11 deg; a traverse across 23 deg ground; [way 388926563](https://www.openstreetmap.org/way/388926563))

**Named downhill runs on no trail sign:** Lower Arwine's, Silver Basin

## Published figures (gathered 2026-11-13 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Summit | 2,131 m (6,991 ft) | Wikipedia: Crystal Mountain (Washington) | 2,125 m (6,972 ft) | ✅ | highest of the lift stations, -6 m |
| Base | 1,341 m (4,400 ft) | Wikipedia: Crystal Mountain (Washington) | 1,338 m (4,390 ft) | ✅ | lowest of the lift stations, -3 m |
| Vertical | 790 m (2,592 ft) | Wikipedia: Crystal Mountain (Washington) | 787 m (2,582 ft) | ✅ | -3 m (-0%) |
| Lifts | 11 | Wikipedia: Crystal Mountain (Washington) | 11 | ✅ | every lift (10 chairs and gondolas) |
| Runs | 80 | Wikipedia: Crystal Mountain (Washington) | 143 | ✅ | 143 run names over 156 segments, 8 unnamed; 179% of the published count |
| Skiable area | 10.5 km2 (2,600 acres) | Wikipedia: Crystal Mountain (Washington) | 8.7 km2 (2,160 acres) | ✅ | run lines widened 50 m each side, plus the area runs, 0.83 times the published |

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| Arwine's Park | park | placed | [127126797](https://www.openstreetmap.org/way/127126797) | a source names its runs |
| Sudden Drop Park | park | placed | [1171734302](https://www.openstreetmap.org/way/1171734302) | a source names its runs |
| Disco Park | park | **estimated, a guess** | [127128466](https://www.openstreetmap.org/way/127128466) | not on the list as another trail; a park's length and pitch; the run a trail map draws it on |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 1100 | 0.66 | 0 | 0 | 0 |
| 1200 | 1.88 | 0 | 0 | 0 |
| 1300 | 2.99 | 876 | 5,915 | 2,272 |
| 1400 | 3.98 | 3,284 | 21,433 | 6,205 |
| 1500 | 4.75 | 4,494 | 21,340 | 5,438 |
| 1600 | 6.36 | 7,004 | 43,369 | 7,921 |
| 1700 | 6.95 | 7,453 | 46,846 | 7,817 |
| 1800 | 6.47 | 5,001 | 19,796 | 3,832 |
| 1900 | 4.31 | 1,791 | 4,020 | 1,348 |
| 2000 | 1.36 | 232 | 609 | 616 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-mt-rainier-gondola | 0 |
| base-of-northway | 0 |
| base-of-quicksilver | 0 |
| grubstake-peak | 0 |
| silver-king | 0 |
| top-of-chair-6 | 0 |
| top-of-chinook-express | 0 |
| top-of-forest-queen-express | 0 |
| top-of-northway | 0 |
| top-of-rainier-express | 0 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 165 | 45.7 | 2026-12-30 |
| mid heights | yes | 25 | 12.2 | 2026-12-30 |
| far heights | yes | 16 | 2.6 | 2026-12-30 |
| mask | yes | 48 | 3.0 | 2026-12-30 |
| AO | yes | 48 | 2.7 | 2026-12-30 |
| piste directions | yes | 48 | 0.0 | 2026-12-30 |
| moguls | yes | 48 | 0.5 | 2026-12-30 |
| afternoon bumps | yes | 12 | 0.0 | 2026-12-30 |
| cover | yes | 4 | 8.7 | 2026-12-30 |
| trees (crowns) | yes | 20 | 0.7 | 2026-12-30 |
| stands (stems) | yes | 20 | 1.4 | 2026-12-30 |
| far tree ring | yes | 131 | 11.3 | 2026-12-30 |
| shrubs | yes | 46 | 0.2 | 2026-12-30 |
| rocks | yes | 48 | 1.0 | 2026-12-30 |
