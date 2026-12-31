# Pack report: Jackson Hole Mountain (`jackson-hole-mountain`)

Build `20261231T210242Z-8027e0`, pipeline `fcd2629`, format 1. Report 2026-12-31T21:03:39Z by `pipeline/pack_report.py`.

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
| 1 | Resort config | ⚠️ | EPSG:26912 (12N); no start_run |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ✅ | EVT, EVC and EVH; 0.0% of the forest in EVT classes the species rules don't name (west rules) |
| 5 | Heights fine, mid, far | ✅ | 1908 to 3270 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ⚠️ | rock 10.2% (reference 1.1%), canopy 33% : more rock than the reference by over 3x, check the thresholds |
| 7 | Trees and shrubs with species | ⚠️ | 0.08 M crowns + 0.31 M stems = 10.5 k per km2 (27% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.22 M crowns in 121 cells |
| 9 | features.json | ✅ | 17 lifts, 28 terminals, 1 boundary, 262 runs, 621 buildings, 1051 roads, 26 water, 613 peaks, 53 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on East Ridge Traverse, top of Aerial Tram |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 114 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | 2 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ❌ | 0% of runs with a grooming record, 0 reports in raw; 17% of the green and blue run length groomed (few groomers: a grooming source missing or its names not matched to OSM) |
| 16 | Place names | ✅ | GNIS ID, MT, WY; 613 peaks, 53 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/jackson-hole-mountain/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/jackson-hole-mountain/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 2525 m measured; canopy.grow_ndvi 0.1205; canopy.leaf_ndvi 0.3889; canopy.veg_ndvi 0.3; rock.bare_ndvi 0.3; rock.dark 65.3333; rock.grey_sat 0.1375; rock.ndvi 0.18; treeline 2525 |
| 21 | Published figures | ➖ | no English Wikipedia article with an Infobox ski area for Jackson Hole Mountain Resort |
| 22 | Terrain parks | ⚠️ | 4 placed, 0 estimated (a guess), 3 not placed; generated lineup: Bronco Park, Antelope Flats 1, Antelope Flats 2 |
| 23 | Groomed ground | ✅ | 44.6 ha smoothed, median 6 cm, 99% under 30 cm; 44 places (188 m2) moved over 50 cm, the largest by run: Perimeter Loop +0.98 m at 1904, -1958; Bronco +0.89 m at 1644, 238; Antelope Flats +0.75 m at 1428, 48; Beaver Tooth +0.72 m at 1410, -62; Inner Loop +0.70 m at 1724, -2138 |
| 24 | Trail signs | ✅ | 113 stand, 3 have no place (3 offMap); 140 of 143 named downhill runs are on one (97%); the rest: 3 noPlace; rule 996b1de9 |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 37.0 |  |
| Trees (crowns + stems) per km2 | 10,456 | 39,201 |
| Rock share | 10.2% | 1.1% |
| Canopy share | 33% | 66% |
| Canopy on run centre lines | 5.1% | 3.7% |
| Groomed share | 1.1% |  |
| Crowns per km within 5 m of lift lines | 13.4 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 0% |  |
| Runs groomed in OSM | 19% |  |
| Green and blue run length groomed | 17% |  |
| Groomed mask on groomed run centre lines | 100% |  |
| Far ring crowns | 217,540 |  |
| Mean mogulScore by difficulty | advanced 0.37, easy 0.0, expert 0.41, extreme 0.21, freeride 0.26, intermediate 0.12 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** unnamed (advanced, 10 deg; nothing explains it; [way 1287838110](https://www.openstreetmap.org/way/1287838110)), Cirque (advanced, 14 deg; nothing explains it; [way 1287532807](https://www.openstreetmap.org/way/1287532807))

**Advanced or harder runs never over 15 deg, for a reason:** Expert Chutes (expert, 11 deg; a piece of a run that reaches 39 deg; [way 1289771247](https://www.openstreetmap.org/way/1289771247)), unnamed (freeride, 12 deg; a traverse across 25 deg ground; [way 1305149292](https://www.openstreetmap.org/way/1305149292)), Secret Slope (advanced, 13 deg; a traverse across 30 deg ground; [way 445002229](https://www.openstreetmap.org/way/445002229))

**Lifts with the most crowns on the line:** Bridger Gondola (84), Teton Lift (31), Apres Vous High Speed Quad (25), Aerial Tram (16), Sweetwater Gondola Upper (15)

**Named downhill runs on no trail sign:** Four Shadows, No Shadows, Pucker Face

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| Bronco Park | park | placed | [1489631905](https://www.openstreetmap.org/way/1489631905) | a source names its runs |
| Antelope Flats | park | placed | [1293308175](https://www.openstreetmap.org/way/1293308175), [318672235](https://www.openstreetmap.org/way/318672235) | the same name |
| Campground Stash | park | placed | [1301013621](https://www.openstreetmap.org/way/1301013621) | a source names its runs |
| Stashley Ridge | park | placed | [129586594](https://www.openstreetmap.org/way/129586594), [129586592](https://www.openstreetmap.org/way/129586592) | the same name |
| Eagle's Rest | park | not placed | [edit](https://www.openstreetmap.org/edit#map=16/43.59187/-110.83423) | 2 runs fit it equally well (not on the list as another trail; a park's length and pitch; starts at the park's lift) |
| Little Stash | park | not placed | [edit](https://www.openstreetmap.org/edit#map=16/43.59640/-110.82722) | 9 runs fit it equally well (not on the list as another trail; a park's length and pitch; the park's level) |
| Deer Flat Stash | park | not placed | [edit](https://www.openstreetmap.org/edit#map=16/43.60891/-110.83125) | 3 runs fit it equally well (not on the list as another trail; a park's length and pitch; starts at the park's lift; the park's level) |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 1900 | 8.97 | 12,573 | 105,008 | 13,108 |
| 2000 | 2.54 | 8,281 | 67,348 | 29,820 |
| 2100 | 1.88 | 5,185 | 26,528 | 16,883 |
| 2200 | 2.2 | 5,424 | 21,659 | 12,290 |
| 2300 | 2.85 | 7,523 | 26,833 | 12,061 |
| 2400 | 3.31 | 9,578 | 22,747 | 9,755 |
| 2500 | 3.09 | 7,913 | 19,558 | 8,893 |
| 2600 | 2.73 | 6,467 | 10,371 | 6,176 |
| 2700 | 2.47 | 4,189 | 5,565 | 3,941 |
| 2800 | 3.06 | 4,804 | 4,656 | 3,091 |
| 2900 | 2.39 | 2,189 | 1,142 | 1,391 |
| 3000 | 1.16 | 846 | 925 | 1,520 |
| 3100 | 0.33 | 45 | 24 | 209 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| apres-vous-mountain | 2 |
| apres-vous-peak | 68 |
| base-of-aerial-tram | 15 |
| base-of-moose-creek-quad | 254 |
| base-of-thunder-quad-chair | 16 |
| top-of-aerial-tram | 0 |
| top-of-bridger-gondola | 6 |
| top-of-sublette-quad-chair | 0 |
| top-of-teton-lift | 14 |
| top-of-thunder-quad-chair | 7 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 156 | 40.5 | 2026-12-31 |
| mid heights | yes | 25 | 11.1 | 2026-12-31 |
| far heights | yes | 16 | 2.5 | 2026-12-31 |
| mask | yes | 42 | 6.2 | 2026-12-31 |
| AO | yes | 42 | 3.0 | 2026-12-31 |
| piste directions | yes | 42 | 0.1 | 2026-12-31 |
| moguls | yes | 42 | 0.5 | 2026-12-31 |
| afternoon bumps | yes | 12 | 0.0 | 2026-12-31 |
| cover | yes | 4 | 9.9 | 2026-12-31 |
| trees (crowns) | yes | 42 | 1.8 | 2026-12-31 |
| stands (stems) | yes | 41 | 3.6 | 2026-12-31 |
| far tree ring | yes | 121 | 5.2 | 2026-12-31 |
| shrubs | yes | 42 | 0.5 | 2026-12-31 |
| rocks | yes | 39 | 1.6 | 2026-12-31 |
