# Pack report: Mount Bohemia (`mount-bohemia`)

Build `20261221T172329Z-3c6291`, pipeline `82e6b55`, format 1. Report 2026-12-21T17:23:33Z by `pipeline/pack_report.py`.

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
| 1 | Resort config | ⚠️ | EPSG:26916 (16N); no start_run |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ✅ | EVT, EVC and EVH; 0.0% of the forest in EVT classes the species rules don't name (east rules) |
| 5 | Heights fine, mid, far | ✅ | 183 to 446 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ✅ | rock 0.0% (reference 1.1%), canopy 76% |
| 7 | Trees and shrubs with species | ⚠️ | 0.04 M crowns + 0.17 M stems = 18.1 k per km2 (46% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.60 M crowns in 161 cells |
| 9 | features.json | ✅ | 2 lifts, 4 terminals, 2 boundary, 159 runs, 265 buildings, 224 roads, 4 water, 53 peaks, 41 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Ghost Trail, top of Mountain Dew Hoist |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 26 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | canopy 25% on run centre lines (trail cuts missing?); 27 advanced+ runs never over 15 deg; 3 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ❌ | 0% of runs with a grooming record, 0 reports in raw; 0% of the green and blue run length groomed (few groomers: a grooming source missing or its names not matched to OSM) |
| 16 | Place names | ✅ | GNIS MI, WI; 53 peaks, 41 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 1 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them) |
| 18 | Landmark | ❌ | none (optional: resorts/mount-bohemia/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/mount-bohemia/compare, 3 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | no treeline: forested to the top of the box (measured); canopy.grow_ndvi 0.2422; canopy.leaf_ndvi 0.45; canopy.veg_ndvi 0.3571; rock.bare_ndvi 0.3571; rock.dark 63.0; rock.grey_sat 0.0938; rock.ndvi 0.25 |
| 21 | Published figures | ✅ | 4 figures match (Wikipedia: Mount Bohemia; table below) |

Built on cached copies (this run could not refresh them, so the pack has their last good fetch):

- `osm/ski.json` from 2026-11-22, the OpenStreetMap change check failed
- `osm/built.json` from 2026-11-22, the OpenStreetMap change check failed
- `osm/natural.json` from 2026-12-13, the OpenStreetMap change check failed
- `osm/peaks_far.json` from 2026-11-22, the OpenStreetMap change check failed
- `osm/pistes_wide.json` from 2026-11-22, the OpenStreetMap change check failed

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 11.7 |  |
| Trees (crowns + stems) per km2 | 18,089 | 39,201 |
| Rock share | 0.0% | 1.1% |
| Canopy share | 76% | 66% |
| Canopy on run centre lines | 25.3% | 3.7% |
| Groomed share | 0.0% |  |
| Crowns per km within 5 m of lift lines | 4.7 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 0% |  |
| Runs groomed in OSM | 0% |  |
| Green and blue run length groomed | 0% |  |
| Far ring crowns | 600,199 |  |
| Mean mogulScore by difficulty | advanced 0.9, expert 0.02, freeride 0.02, intermediate 0.57 | |

**Advanced or harder runs never over 15 deg:** unnamed (advanced, 3 deg), Medicine Man (expert, 6 deg), unnamed (expert, 7 deg), Celestrial Earth (expert, 7 deg), Big Bad Wolf (expert, 8 deg), unnamed (advanced, 8 deg), Plank (advanced, 8 deg), Monkey King (expert, 9 deg), and 19 more

**Lifts with the most crowns on the line:** Honey Pot Hoist (6), Mountain Dew Hoist (1)

## Published figures (gathered 2026-11-14 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Vertical | 245 m (804 ft) | Wikipedia: Mount Bohemia | 246 m (807 ft) | ✅ | +1 m (+0%) |
| Lifts | 1 | Wikipedia: Mount Bohemia | 2 | ✅ | every lift (2 chairs and gondolas) |
| Runs | 95 | Wikipedia: Mount Bohemia | 133 | ✅ | 133 run names over 159 segments, 18 unnamed; 140% of the published count |
| Skiable area | 2.2 km2 (551 acres) | Wikipedia: Mount Bohemia | 1.8 km2 (452 acres) | ✅ | run lines widened 50 m each side, plus the area runs, 0.82 times the published |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 100 | 3.67 | 8,717 | 60,987 | 19,007 |
| 200 | 3.02 | 12,958 | 49,132 | 20,590 |
| 300 | 4.87 | 21,798 | 55,194 | 15,817 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-honey-pot-hoist | 222 |
| base-of-mountain-dew-hoist | 207 |
| top-of-mountain-dew-hoist | 106 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 48 | 9.7 | 2026-12-21 |
| mid heights | yes | 25 | 4.1 | 2026-12-21 |
| far heights | yes | 16 | 0.5 | 2026-12-21 |
| mask | yes | 12 | 0.7 | 2026-12-21 |
| AO | yes | 12 | 0.8 | 2026-12-21 |
| piste directions | yes | 12 | 0.0 | 2026-12-21 |
| moguls | yes | 12 | 0.0 | 2026-12-21 |
| cover | yes | 4 | 2.4 | 2026-12-21 |
| trees (crowns) | yes | 12 | 1.1 | 2026-12-21 |
| stands (stems) | yes | 12 | 1.8 | 2026-12-21 |
| far tree ring | yes | 161 | 14.4 | 2026-12-21 |
| shrubs | yes | 10 | 0.0 | 2026-12-21 |
| rocks | yes | 9 | 0.0 | 2026-12-21 |
