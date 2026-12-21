# Pack report: Deer Valley (`deer-valley`)

Build `20261221T152332Z-d06a40`, pipeline `29a9596`, format 1. Report 2026-12-21T15:23:54Z by `pipeline/pack_report.py`.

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
| 4 | Raw: LANDFIRE | ✅ | EVT, EVC and EVH; 14.1% of the forest in EVT classes the species rules don't name (west rules) |
| 5 | Heights fine, mid, far | ✅ | 1756 to 3047 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ✅ | rock 0.7% (reference 1.1%), canopy 46% |
| 7 | Trees and shrubs with species | ⚠️ | 0.28 M crowns + 1.15 M stems = 15.7 k per km2 (40% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.63 M crowns in 190 cells |
| 9 | features.json | ⚠️ | 57 runs without a difficulty; 34 lifts, 66 terminals, 1 boundary, 388 runs, 2940 buildings, 2321 roads, 29 water, 685 peaks, 147 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Orion, top of Empire Express |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 175 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | canopy 16% on run centre lines (trail cuts missing?); 2 advanced+ runs never over 15 deg; 24 crowns per km within 5 m of lift lines; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ❌ | 0% of runs with a grooming record, 0 reports in raw; 0% of the green and blue run length groomed (few groomers: a grooming source missing or its names not matched to OSM) |
| 16 | Place names | ✅ | GNIS UT, WY; 685 peaks, 147 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them) |
| 18 | Landmark | ❌ | none (optional: resorts/deer-valley/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/deer-valley/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 2900 m measured; canopy.grow_ndvi 0.08; canopy.leaf_ndvi 0.3; canopy.veg_ndvi 0.2; rock.bare_ndvi 0.2; rock.dark 72.3333; rock.grey_sat 0.0909; rock.ndvi 0.05; treeline 2900 |
| 21 | Published figures | ➖ | no English Wikipedia article with an Infobox ski area for Deer Valley Resort |

Built on cached copies (this run could not refresh them, so the pack has their last good fetch):

- `osm/ski.json` from 2026-12-20, the OpenStreetMap change check failed
- `osm/built.json` from 2026-12-20, the OpenStreetMap change check failed
- `osm/natural.json` from 2026-11-22, the OpenStreetMap change check failed
- `osm/peaks_far.json` from 2026-12-20, the OpenStreetMap change check failed
- `osm/pistes_wide.json` from 2026-11-25, the OpenStreetMap change check failed

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 91.0 |  |
| Trees (crowns + stems) per km2 | 15,676 | 39,201 |
| Rock share | 0.7% | 1.1% |
| Canopy share | 46% | 66% |
| Canopy on run centre lines | 15.5% | 3.7% |
| Groomed share | 0.0% |  |
| Crowns per km within 5 m of lift lines | 24.3 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 0% |  |
| Runs groomed in OSM | 0% |  |
| Green and blue run length groomed | 0% |  |
| Far ring crowns | 630,497 |  |
| Mean mogulScore by difficulty | advanced 0.43, easy 0.0, expert 0.56, freeride 0.15, intermediate 0.19, none 0.0 | |

**Advanced or harder runs never over 15 deg:** Pick Axe (freeride, 11 deg), Anchor Trees (advanced, 15 deg)

**Lifts with the most crowns on the line:** East Village Gondola II (90), Keetley Express (63), Vulcan Express (57), Sultan Express (57), East Village Gondola I (51)

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 1700 | 2.06 | 5,157 | 10,861 | 7,765 |
| 1800 | 6.05 | 7,807 | 8,342 | 2,667 |
| 1900 | 8.04 | 22,429 | 12,061 | 4,292 |
| 2000 | 6.02 | 24,569 | 22,724 | 7,850 |
| 2100 | 7.97 | 24,958 | 61,167 | 10,801 |
| 2200 | 10.19 | 37,932 | 81,481 | 11,714 |
| 2300 | 8.98 | 39,015 | 105,889 | 16,137 |
| 2400 | 9.42 | 31,420 | 174,148 | 21,820 |
| 2500 | 10.36 | 29,382 | 240,065 | 26,001 |
| 2600 | 10.87 | 29,016 | 263,328 | 26,899 |
| 2700 | 8.1 | 17,871 | 132,640 | 18,574 |
| 2800 | 2.37 | 6,300 | 34,475 | 17,196 |
| 2900 | 0.44 | 747 | 2,268 | 6,853 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-carpenter-express | 44 |
| base-of-east-village-gondola | 4 |
| base-of-quincy-express | 89 |
| flagstaff-mountain | 18 |
| jupiter-peak | 7 |
| top-of-east-village-gondola | 0 |
| top-of-empire-express | 10 |
| top-of-revelator-express | 57 |
| top-of-silver-strike-express | 140 |
| top-of-wasatch-express | 13 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 360 | 96.8 | 2026-12-21 |
| mid heights | yes | 25 | 11.4 | 2026-12-21 |
| far heights | yes | 16 | 2.3 | 2026-12-21 |
| mask | yes | 90 | 11.4 | 2026-12-21 |
| AO | yes | 90 | 6.1 | 2026-12-21 |
| piste directions | yes | 90 | 0.0 | 2026-12-21 |
| moguls | yes | 90 | 0.7 | 2026-12-21 |
| cover | yes | 4 | 14.4 | 2026-12-21 |
| trees (crowns) | yes | 100 | 6.6 | 2026-12-21 |
| stands (stems) | yes | 100 | 11.1 | 2026-12-21 |
| far tree ring | yes | 190 | 15.1 | 2026-12-21 |
| shrubs | yes | 100 | 0.6 | 2026-12-21 |
| rocks | yes | 100 | 0.4 | 2026-12-21 |
