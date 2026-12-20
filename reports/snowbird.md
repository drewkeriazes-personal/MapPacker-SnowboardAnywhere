# Pack report: Snowbird (`snowbird`)

Build `20261220T191601Z-c18726`, pipeline `313e518`, format 1. Report 2026-12-20T19:16:24Z by `pipeline/pack_report.py`.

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
| 1 | Resort config | ⚠️ | EPSG:26912 (12N); no start_run |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ✅ | EVT, EVC and EVH; 2.1% of the forest in EVT classes the species rules don't name (west rules) |
| 5 | Heights fine, mid, far | ✅ | 2239 to 3501 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ⚠️ | rock 15.8% (reference 1.1%), canopy 2% : more rock than the reference by over 3x, check the thresholds |
| 7 | Trees and shrubs with species | ⚠️ | 0.02 M crowns + 0.00 M stems = 0.4 k per km2 (1% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.45 M crowns in 176 cells |
| 9 | features.json | ✅ | 14 lifts, 22 terminals, 2 boundary, 264 runs, 225 buildings, 648 roads, 30 water, 669 peaks, 142 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Path To Paradise, top of Aerial Tram |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 125 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | 12 advanced+ runs never over 15 deg; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ❌ | 0% of runs with a grooming record, 0 reports in raw; 3% of the green and blue run length groomed (few groomers: a grooming source missing or its names not matched to OSM) |
| 16 | Place names | ✅ | GNIS UT, WY; 669 peaks, 142 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them) |
| 18 | Landmark | ❌ | none (optional: resorts/snowbird/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/snowbird/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ❌ | no measured treeline (client uses Colorado's 3,480 m); canopy.grow_ndvi 0.08; canopy.leaf_ndvi 0.3; canopy.veg_ndvi 0.2; rock.bare_ndvi 0.2; rock.dark 90.0; rock.grey_sat 0.05; rock.ndvi 0.05; rock and canopy thresholds are Vail's |
| 21 | Published figures | ✅ | 6 figures match (Wikipedia: Snowbird, Utah; table below) |

Built on cached copies (this run could not refresh them, so the pack has their last good fetch):

- `osm/ski.json` from 2026-12-12, the OpenStreetMap change check failed
- `osm/built.json` from 2026-12-12, the OpenStreetMap change check failed
- `osm/natural.json` from 2026-12-12, the OpenStreetMap change check failed
- `osm/peaks_far.json` from 2026-12-15, the OpenStreetMap change check failed
- `osm/pistes_wide.json` from 2026-12-12, the OpenStreetMap change check failed

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 51.8 |  |
| Trees (crowns + stems) per km2 | 401 | 39,201 |
| Rock share | 15.8% | 1.1% |
| Canopy share | 2% | 66% |
| Canopy on run centre lines | 0.2% | 3.7% |
| Groomed share | 0.1% |  |
| Crowns per km within 5 m of lift lines | 0.7 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 0% |  |
| Runs groomed in OSM | 0% |  |
| Green and blue run length groomed | 3% |  |
| Groomed mask on groomed run centre lines | 100% |  |
| Far ring crowns | 453,285 |  |
| Mean mogulScore by difficulty | advanced 0.44, easy 0.0, expert 0.44, extreme 0.27, freeride 0.0, intermediate 0.19, none 0.0, novice 0.0 | |

**Advanced or harder runs never over 15 deg:** Regulator Johnson (advanced, 5 deg), Bookends Traverse (advanced, 6 deg), Regulator Johnson (advanced, 7 deg), Bookends Bowl Return Road (advanced, 7 deg), Bookends Traverse (advanced, 8 deg), Bookends Bowl (expert, 8 deg), Regulator Johnson (advanced, 10 deg), Red Lens Line (advanced, 12 deg), and 4 more

**Lifts with the most crowns on the line:** Wilbere (6), Aerial Tram (3), Peruvian (1)

## Published figures (gathered 2026-11-14 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Summit | 3,353 m (11,001 ft) | Wikipedia: Snowbird, Utah | 3,342 m (10,965 ft) | ✅ | highest of the lift stations, -11 m |
| Base | 2,365 m (7,759 ft) | Wikipedia: Snowbird, Utah | 2,365 m (7,759 ft) | ✅ | lowest of the lift stations, +0 m |
| Vertical | 988 m (3,241 ft) | Wikipedia: Snowbird, Utah | 977 m (3,205 ft) | ✅ | -11 m (-1%) |
| Lifts | 13 | Wikipedia: Snowbird, Utah | 14 | ✅ | every lift (11 chairs and gondolas) |
| Runs | 169 | Wikipedia: Snowbird, Utah | 209 | ✅ | 209 run names over 264 segments, 20 unnamed; 124% of the published count |
| Skiable area | 10.1 km2 (2,501 acres) | Wikipedia: Snowbird, Utah | 9.6 km2 (2,375 acres) | ✅ | run lines widened 50 m each side, plus the area runs, 0.95 times the published |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 2300 | 1.11 | 69 | 1 | 63 |
| 2400 | 1.81 | 497 | 2 | 276 |
| 2500 | 2.55 | 768 | 62 | 325 |
| 2600 | 4.0 | 1,968 | 807 | 694 |
| 2700 | 5.93 | 3,333 | 711 | 682 |
| 2800 | 7.57 | 4,210 | 676 | 645 |
| 2900 | 8.51 | 4,422 | 528 | 581 |
| 3000 | 8.16 | 1,982 | 58 | 250 |
| 3100 | 6.36 | 567 | 4 | 90 |
| 3200 | 3.88 | 111 | 0 | 29 |
| 3300 | 1.36 | 5 | 0 | 4 |
| 3400 | 0.38 | 0 | 0 | 0 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-aerial-tram | 1 |
| base-of-gadzoom | 3 |
| base-of-mineral-basin | 0 |
| top-of-aerial-tram | 0 |
| top-of-baldy | 0 |
| top-of-gad-2 | 6 |
| top-of-gadzoom | 4 |
| top-of-peruvian | 5 |
| twin-peaks-east | 0 |
| twin-peaks-west | 0 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 210 | 62.7 | 2026-12-20 |
| mid heights | yes | 25 | 11.5 | 2026-12-20 |
| far heights | yes | 16 | 2.2 | 2026-12-20 |
| mask | yes | 56 | 9.0 | 2026-12-20 |
| AO | yes | 56 | 4.5 | 2026-12-20 |
| piste directions | yes | 56 | 0.0 | 2026-12-20 |
| moguls | yes | 56 | 1.1 | 2026-12-20 |
| cover | yes | 4 | 7.6 | 2026-12-20 |
| trees (crowns) | yes | 51 | 0.4 | 2026-12-20 |
| stands (stems) | yes | 37 | 1.7 | 2026-12-20 |
| far tree ring | yes | 176 | 10.9 | 2026-12-20 |
| shrubs | yes | 32 | 0.0 | 2026-12-20 |
| rocks | yes | 64 | 3.3 | 2026-12-20 |
