# Pack report: Heavenly Mountain (`heavenly`)

Build `20261221T172342Z-080e96`, pipeline `82e6b55`, format 1. Report 2026-12-21T17:24:09Z by `pipeline/pack_report.py`.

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
| 7 | Trees and shrubs with species | ⚠️ | 0.20 M crowns + 1.03 M stems = 18.8 k per km2 (48% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.50 M crowns in 174 cells |
| 9 | features.json | ⚠️ | 9 runs without a difficulty; 24 lifts, 42 terminals, 1 boundary, 173 runs, 2057 buildings, 1844 roads, 20 water, 918 peaks, 183 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Skyline Trail, top of Sky Express |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 99 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | 1 advanced+ runs never over 15 deg; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ✅ | 35% of runs with a grooming record, 37 reports in raw; 96% of the green and blue run length groomed |
| 16 | Place names | ✅ | GNIS CA, NV; 918 peaks, 183 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them) |
| 18 | Landmark | ❌ | none (optional: resorts/heavenly/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/heavenly/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 2800 m measured; canopy.grow_ndvi 0.08; canopy.leaf_ndvi 0.3; canopy.veg_ndvi 0.2; rock.bare_ndvi 0.2; rock.dark 90.0; rock.grey_sat 0.05; rock.ndvi 0.0763; treeline 2800 |
| 21 | Published figures | ⚠️ | skiable area off (Wikipedia: Heavenly Mountain Resort; table below) |

Built on cached copies (this run could not refresh them, so the pack has their last good fetch):

- `osm/ski.json` from 2026-11-25, the OpenStreetMap change check failed
- `osm/built.json` from 2026-12-15, the OpenStreetMap change check failed
- `osm/natural.json` from 2026-11-25, the OpenStreetMap change check failed
- `osm/peaks_far.json` from 2026-12-20, the OpenStreetMap change check failed
- `osm/pistes_wide.json` from 2026-12-20, the OpenStreetMap change check failed

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 65.5 |  |
| Trees (crowns + stems) per km2 | 18,824 | 39,201 |
| Rock share | 2.2% | 1.1% |
| Canopy share | 54% | 66% |
| Canopy on run centre lines | 2.9% | 3.7% |
| Groomed share | 3.1% |  |
| Crowns per km within 5 m of lift lines | 13.1 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 35% |  |
| Runs groomed in OSM | 57% |  |
| Green and blue run length groomed | 96% |  |
| Groomed mask on groomed run centre lines | 97% |  |
| Far ring crowns | 499,456 |  |
| Mean mogulScore by difficulty | advanced 0.39, easy 0.0, expert 0.1, intermediate 0.14, none 0.0 | |

**Advanced or harder runs never over 15 deg:** Mott Canyon Trail (advanced, 12 deg)

**Lifts with the most crowns on the line:** Heavenly Gondola (69), Mott Canyon (38), Gunbarrel Express (31), Stagecoach Express (25), North Bowl Express (23)

## Published figures (gathered 2026-11-13 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Summit | 3,068 m (10,066 ft) | Wikipedia: Heavenly Mountain Resort | 3,036 m (9,961 ft) | ✅ | highest of the lift stations, -32 m |
| Base | 1,907 m (6,257 ft) | Wikipedia: Heavenly Mountain Resort | 1,916 m (6,286 ft) | ✅ | lowest of the lift stations, +9 m |
| Vertical | 1,162 m (3,812 ft) | Wikipedia: Heavenly Mountain Resort | 1,120 m (3,675 ft) | ✅ | -42 m (-4%) |
| Lifts | 25 | Wikipedia: Heavenly Mountain Resort | 24 | ✅ | every lift (20 chairs and gondolas) |
| Runs | 97 | Wikipedia: Heavenly Mountain Resort | 129 | ✅ | 129 run names over 173 segments, 38 unnamed; 133% of the published count |
| Skiable area | 19.4 km2 (4,799 acres) | Wikipedia: Heavenly Mountain Resort | 7.4 km2 (1,826 acres) | ⚠️ | run lines widened 50 m each side, plus the area runs, 0.38 times the published: the resort counts more ground than its runs cover (glades, bowls and trees mapped as lines, or not at all); with the lifts all there, likely no part missing |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 1800 | 2.23 | 1,722 | 7,226 | 4,011 |
| 1900 | 12.98 | 37,338 | 161,888 | 15,353 |
| 2000 | 7.55 | 24,375 | 104,641 | 17,087 |
| 2100 | 6.89 | 21,743 | 144,606 | 24,138 |
| 2200 | 6.52 | 18,911 | 141,689 | 24,630 |
| 2300 | 5.08 | 16,470 | 102,645 | 23,435 |
| 2400 | 5.49 | 18,163 | 99,991 | 21,538 |
| 2500 | 4.99 | 17,922 | 92,213 | 22,074 |
| 2600 | 5.4 | 17,464 | 88,574 | 19,629 |
| 2700 | 4.12 | 14,444 | 57,007 | 17,338 |
| 2800 | 2.61 | 8,831 | 22,670 | 12,055 |
| 2900 | 1.39 | 4,268 | 6,911 | 8,071 |
| 3000 | 0.27 | 663 | 948 | 5,994 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-gunbarrel-express | 44 |
| base-of-powderbowl-express | 30 |
| base-of-sky-express | 40 |
| ledge | 279 |
| monument-peak | 45 |
| top-of-canyon-express | 27 |
| top-of-comet-express | 50 |
| top-of-dipper-express | 37 |
| top-of-olympic-express | 15 |
| top-of-sky-express | 42 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 272 | 70.8 | 2026-12-21 |
| mid heights | yes | 25 | 8.8 | 2026-12-21 |
| far heights | yes | 16 | 2.6 | 2026-12-21 |
| mask | yes | 72 | 11.3 | 2026-12-21 |
| AO | yes | 72 | 4.6 | 2026-12-21 |
| piste directions | yes | 72 | 0.3 | 2026-12-21 |
| moguls | yes | 72 | 0.4 | 2026-12-21 |
| cover | yes | 4 | 15.0 | 2026-12-21 |
| trees (crowns) | yes | 70 | 4.9 | 2026-12-21 |
| stands (stems) | yes | 70 | 10.2 | 2026-12-21 |
| far tree ring | yes | 174 | 12.0 | 2026-12-21 |
| shrubs | yes | 72 | 0.2 | 2026-12-21 |
| rocks | yes | 69 | 0.8 | 2026-12-21 |
