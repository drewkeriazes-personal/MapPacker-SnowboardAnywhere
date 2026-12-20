# Pack report: Ohio Hills (custom mashup) (`ohio-hills`)

Build `20261220T190452Z-6b9fac`, pipeline `204faa9`, format 1. Report 2026-12-20T19:05:06Z by `pipeline/pack_report.py`.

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
| 1 | Resort config | ✅ | EPSG:26917 (17N) |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ✅ | EVT, EVC and EVH; 0.0% of the forest in EVT classes the species rules don't name (east rules) |
| 5 | Heights fine, mid, far | ✅ | 194 to 309 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ✅ | rock 0.0% (reference 1.1%), canopy 67% |
| 7 | Trees and shrubs with species | ⚠️ | 0.01 M crowns + 0.04 M stems = 10.2 k per km2 (26% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.54 M crowns in 238 cells |
| 9 | features.json | ⚠️ | 6 runs without a difficulty; 27 lifts, 32 terminals, 1 boundary, 34 runs, 91 buildings, 591 roads, 43 water, 68 peaks, 445 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Outer Limits, top of Ram Quad |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 18 runs of 216 m and 43 m drop or more |
| 13 | Attribution for every data set | ✅ | 13 lines |
| 14 | Validated | ⚠️ | 5 advanced+ runs never over 15 deg; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ❌ | 0% of runs with a grooming record, 0 reports in raw; 10% of the green and blue run length groomed (few groomers: a grooming source missing or its names not matched to OSM) |
| 16 | Place names | ✅ | GNIS MI, OH, PA, WV; 68 peaks, 445 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them) |
| 18 | Landmark | ❌ | none (optional: resorts/ohio-hills/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/ohio-hills/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | no treeline: forested to the top of the box (measured); canopy.grow_ndvi 0.25; canopy.leaf_ndvi 0.5288; canopy.veg_ndvi 0.45; rock.bare_ndvi 0.45; rock.dark 63.6667; rock.grey_sat 0.1124; rock.ndvi 0.25; Brandywine relocated (turned -25 deg, height shift +3.0 m); Mad River Mountain relocated (turned -90 deg, height shift -135.6 m) |
| 21 | Published figures | ➖ | a mashup: Mad River Mountain is pasted in from another resort's data, so no one resort's figures fit |

Built on cached copies (this run could not refresh them, so the pack has their last good fetch):

- `osm/ski.json` from 2026-12-13, the OpenStreetMap change check failed
- `osm/built.json` from 2026-12-13, the OpenStreetMap change check failed
- `osm/natural.json` from 2026-12-13, the OpenStreetMap change check failed
- `osm/peaks_far.json` from 2026-12-13, the OpenStreetMap change check failed

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 5.3 |  |
| Trees (crowns + stems) per km2 | 10,220 | 39,201 |
| Rock share | 0.0% | 1.1% |
| Canopy share | 67% | 66% |
| Canopy on run centre lines | 3.2% | 3.7% |
| Groomed share | 0.4% |  |
| Crowns per km within 5 m of lift lines | 15.2 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 0% |  |
| Runs groomed in OSM | 12% |  |
| Green and blue run length groomed | 10% |  |
| Groomed mask on groomed run centre lines | 88% |  |
| Far ring crowns | 538,212 |  |
| Mean mogulScore by difficulty | advanced 0.42, easy 0.0, intermediate 0.06, none 0.0, novice 0.0 | |

**Advanced or harder runs never over 15 deg:** Sidewinder Glades (advanced, 11 deg), North Bowl (advanced, 12 deg), Champagne (advanced, 14 deg), Sugarbush (advanced, 14 deg), Croyle (advanced, 14 deg)

**Lifts with the most crowns on the line:** Lift 1 (21), Lift 2 (9), Lift 5 (8), Ram Quad (7), Fourstar Express (7)

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 100 | 0.53 | 871 | 2,931 | 7,127 |
| 200 | 4.76 | 11,787 | 38,736 | 10,603 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-fourstar-express | 67 |
| base-of-lift-2 | 30 |
| base-of-lift-5 | 4 |
| top-of-flight-deck-double | 73 |
| top-of-fourstar-express | 34 |
| top-of-lift-2 | 84 |
| top-of-lift-4 | 57 |
| top-of-lift-6 | 52 |
| top-of-momentum-triple | 109 |
| top-of-sundowner-triple | 70 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 24 | 5.2 | 2026-12-20 |
| mid heights | yes | 25 | 9.7 | 2026-12-20 |
| far heights | yes | 16 | 1.3 | 2026-12-20 |
| mask | yes | 6 | 0.4 | 2026-12-20 |
| AO | yes | 6 | 0.4 | 2026-12-20 |
| piste directions | yes | 6 | 0.0 | 2026-12-20 |
| moguls | yes | 6 | 0.0 | 2026-12-20 |
| cover | yes | 4 | 8.9 | 2026-12-20 |
| trees (crowns) | yes | 6 | 0.3 | 2026-12-20 |
| stands (stems) | yes | 6 | 0.7 | 2026-12-20 |
| far tree ring | yes | 238 | 12.9 | 2026-12-20 |
| shrubs | yes | 5 | 0.0 | 2026-12-20 |
| rocks | yes | 5 | 0.0 | 2026-12-20 |
