# Pack report: Deer Valley (`deer-valley`)

Build `20261231T205852Z-4afc4c`, pipeline `fcd2629`, format 1. Report 2026-12-31T21:00:09Z by `pipeline/pack_report.py`.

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
| 6 | Surface: mask, AO, directions, moguls, rocks | ✅ | rock 0.7% (reference 1.1%), canopy 45% |
| 7 | Trees and shrubs with species | ⚠️ | 0.24 M crowns + 1.29 M stems = 16.9 k per km2 (43% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.52 M crowns in 190 cells |
| 9 | features.json | ⚠️ | 57 runs without a difficulty; 35 lifts, 68 terminals, 1 boundary, 388 runs, 2940 buildings, 2322 roads, 29 water, 685 peaks, 147 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Orion, top of Empire Express |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 175 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | canopy 15% on run centre lines (trail cuts missing?); 2 advanced+ runs never over 15 deg that nothing explains; groomed mask on only 77% of the groomed runs' centre lines (they ride as ungroomed snow); 21 crowns per km within 5 m of lift lines; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ❌ | 0% of runs with a grooming record, 0 reports in raw; 2% of the green and blue run length groomed (few groomers: a grooming source missing or its names not matched to OSM) |
| 16 | Place names | ✅ | GNIS UT, WY; 685 peaks, 147 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/deer-valley/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/deer-valley/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 2900 m measured; canopy.grow_ndvi 0.08; canopy.leaf_ndvi 0.3; canopy.veg_ndvi 0.2; rock.bare_ndvi 0.2; rock.dark 72.0; rock.grey_sat 0.0921; rock.ndvi 0.0504; treeline 2900 |
| 21 | Published figures | ➖ | no English Wikipedia article with an Infobox ski area for Deer Valley Resort |
| 22 | Terrain parks | ✅ | the resort has none (skiresort.com, Deer Valley snow park test (undated, read 2026-12-29): 'Deer Valley does not offer a snow park. Additionally, snowboarding is prohibited!'); generated lineup: Snowboard Anywhere Park |
| 23 | Groomed ground | ✅ | 12.6 ha smoothed, median 4 cm, 99% under 28 cm; 11 places (52 m2) moved over 50 cm, the largest by run: Redemption +0.90 m at -370, -1208 |
| 24 | Trail signs | ✅ | 196 stand, 3 have no place (2 lift, 1 trees); 229 of 232 named downhill runs are on one (98%); the rest: 2 noPlace, 1 far; rule 996b1de9 |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 91.0 |  |
| Trees (crowns + stems) per km2 | 16,885 | 39,201 |
| Rock share | 0.7% | 1.1% |
| Canopy share | 45% | 66% |
| Canopy on run centre lines | 15.4% | 3.7% |
| Groomed share | 0.1% |  |
| Crowns per km within 5 m of lift lines | 21.4 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 0% |  |
| Runs groomed in OSM | 0% |  |
| Green and blue run length groomed | 2% |  |
| Groomed mask on groomed run centre lines | 77% |  |
| Far ring crowns | 517,277 |  |
| Mean mogulScore by difficulty | advanced 0.43, easy 0.0, expert 0.56, freeride 0.15, intermediate 0.19, none 0.0 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** Pick Axe (freeride, 11 deg; nothing explains it; [way 10158573](https://www.openstreetmap.org/way/10158573)), Anchor Trees (advanced, 15 deg; nothing explains it, and it is joined by Orion (intermediate); [way 1225236382](https://www.openstreetmap.org/way/1225236382))

**Lifts with the most crowns on the line:** East Village Gondola II (83), Sultan Express (57), Keetley Express (55), Vulcan Express (51), Galena Express (50)

**Named downhill runs on no trail sign:** Bahrke's Bumpin' BLVD, Catch All, Corner Stone

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 1700 | 2.06 | 3,575 | 17,482 | 10,207 |
| 1800 | 6.05 | 5,339 | 12,362 | 2,923 |
| 1900 | 8.04 | 16,882 | 25,398 | 5,261 |
| 2000 | 6.02 | 18,802 | 40,720 | 9,880 |
| 2100 | 7.97 | 21,621 | 81,936 | 12,988 |
| 2200 | 10.19 | 30,971 | 116,992 | 14,515 |
| 2300 | 8.98 | 35,148 | 130,853 | 18,486 |
| 2400 | 9.42 | 29,269 | 189,573 | 23,229 |
| 2500 | 10.36 | 29,022 | 242,635 | 26,214 |
| 2600 | 10.87 | 28,698 | 264,213 | 26,951 |
| 2700 | 8.1 | 17,663 | 133,099 | 18,604 |
| 2800 | 2.37 | 6,289 | 34,542 | 17,220 |
| 2900 | 0.44 | 747 | 2,231 | 6,769 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-carpenter-express | 66 |
| base-of-east-village-gondola | 3 |
| base-of-quincy-express | 92 |
| flagstaff-mountain | 18 |
| jupiter-peak | 7 |
| top-of-east-village-gondola | 0 |
| top-of-empire-express | 12 |
| top-of-revelator-express | 56 |
| top-of-silver-strike-express | 139 |
| top-of-wasatch-express | 15 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 360 | 96.8 | 2026-12-31 |
| mid heights | yes | 25 | 11.4 | 2026-12-31 |
| far heights | yes | 16 | 2.3 | 2026-12-31 |
| mask | yes | 90 | 11.3 | 2026-12-31 |
| AO | yes | 90 | 6.1 | 2026-12-31 |
| piste directions | yes | 90 | 0.0 | 2026-12-31 |
| moguls | yes | 90 | 0.6 | 2026-12-31 |
| afternoon bumps | yes | 25 | 0.0 | 2026-12-31 |
| cover | yes | 4 | 14.9 | 2026-12-31 |
| trees (crowns) | yes | 100 | 5.9 | 2026-12-31 |
| stands (stems) | yes | 100 | 10.8 | 2026-12-31 |
| far tree ring | yes | 190 | 12.4 | 2026-12-31 |
| shrubs | yes | 100 | 0.6 | 2026-12-31 |
| rocks | yes | 100 | 0.4 | 2026-12-31 |
