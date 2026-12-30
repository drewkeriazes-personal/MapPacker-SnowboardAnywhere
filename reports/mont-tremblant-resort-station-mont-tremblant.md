# Pack report: Mont Tremblant Resort, Station Mont Tremblant (`mont-tremblant-resort-station-mont-tremblant`)

Build `20261230T114609Z-5ba491`, pipeline `51cc26d`, format 1. Report 2026-12-30T11:46:54Z by `pipeline/pack_report.py`.

**Tier: bronze** (the weakest layer's)

| Layer | Source | Tier |
|---|---|---|
| terrain | Mapterhorn z15, 1.7 m | silver |
| trees | stands from ETH canopy height + WorldCover | silver |
| surface | WorldCover 10 m | bronze |

Canopy height: Lang et al. 2023, ETH Global Sentinel-2 10m Canopy Height 2020 (CC BY 4.0)

**Playable**: every MVP line passes.

| # | Item | | Detail |
|---|---|---|---|
| F | Pack format current | ✅ | formatVersion 1 |
| 1 | Resort config | ⚠️ | EPSG:32618 (18N); no start_run |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ⚠️ | outside the US, where LANDFIRE has no data: species from elevation and aspect only |
| 5 | Heights fine, mid, far | ✅ | 206 to 933 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ✅ | rock 0.0% (reference 1.1%), canopy 92% |
| 7 | Trees and shrubs with species | ⚠️ | 0.00 M crowns + 1.09 M stems = 17.5 k per km2 (45% of the reference) (no lidar: every tree is a stand stem, from the ETH canopy height) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.93 M crowns in 286 cells generated on the ETH canopy height and WorldCover tree cover, not lidar |
| 9 | features.json | ⚠️ | 15 runs without a difficulty; 13 lifts, 18 terminals, 1 boundary, 206 runs, 708 buildings, 1210 roads, 31 water, 226 peaks, 0 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on La Garette, top of Duncan Express |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 91 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 5 lines |
| 14 | Validated | ⚠️ | canopy 56% on run centre lines (trail cuts missing?); 2 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ❌ | 0% of runs with a grooming record, 0 reports in raw; 45% of the green and blue run length groomed |
| 16 | Place names | ❌ | no GNIS file in raw/names; 226 peaks, 0 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/mont-tremblant-resort-station-mont-tremblant/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/mont-tremblant-resort-station-mont-tremblant/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ❌ | no treeline: forested to the top of the box (measured); rock and canopy thresholds are Vail's |
| 21 | Published figures | ➖ | no English Wikipedia article with an Infobox ski area for Mont Tremblant Resort, Station Mont Tremblant |
| 22 | Terrain parks | ✅ | 9 placed, 0 estimated (a guess), 0 not placed |
| 23 | Groomed ground | ✅ | 135.7 ha smoothed, median 4 cm, 99% under 26 cm; 4 places (24 m2) moved over 50 cm, the largest by run: L'Algonquin +0.56 m at -618, -2536; Laurentienne +0.54 m at -90, -1732; Tapecul +0.53 m at -294, -2264 |
| 24 | Trail signs | ✅ | 79 stand, 4 have no place (2 park, 2 trees); 106 of 115 named downhill runs are on one (92%); the rest: 5 noPlace, 4 area; rule c880a468 |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 62.4 |  |
| Trees (crowns + stems) per km2 | 17,514 | 39,201 |
| Rock share | 0.0% | 1.1% |
| Canopy share | 92% | 66% |
| Canopy on run centre lines | 55.6% | 3.7% |
| Groomed share | 1.9% |  |
| Runs with a grooming record | 0% |  |
| Runs groomed in OSM | 30% |  |
| Green and blue run length groomed | 45% |  |
| Groomed mask on groomed run centre lines | 100% |  |
| Far ring crowns | 931,117 |  |
| Mean mogulScore by difficulty | advanced 0.33, easy 0.0, expert 0.49, intermediate 0.23, none 0.0, novice 0.0 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** unnamed (advanced, 9 deg; nothing explains it, and it is joined by Lowell Thomas (intermediate); [way 1331510980](https://www.openstreetmap.org/way/1331510980)), Boomerang (advanced, 12 deg; nothing explains it, and it is joined by La Garette (intermediate); [way 1137653917](https://www.openstreetmap.org/way/1137653917))

**Named downhill runs on no trail sign:** Adrénaline, Andy Moe, Archipel Bas, Le P'tit Parc, Mitik, Progression, Promenade, Roy Scott, and 1 more

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| Adrénaline Park | park | placed | [31786842](https://www.openstreetmap.org/way/31786842), [31786843](https://www.openstreetmap.org/way/31786843) | a source names its runs |
| Progression Park | park | placed | [1252083947](https://www.openstreetmap.org/way/1252083947) | a source names its runs |
| Mitik Park | park | placed | [31250646](https://www.openstreetmap.org/way/31250646) | a source names its runs |
| Le P'tit Parc | park | placed | [1253099521](https://www.openstreetmap.org/way/1253099521) | a source names its runs |
| Adrénaline | park | placed | [1278031536](https://www.openstreetmap.org/way/1278031536) | tagged piste:type=snow_park |
| Progression | park | placed | [1278031537](https://www.openstreetmap.org/way/1278031537) | tagged piste:type=snow_park |
| Mitik | park | placed | [1278031538](https://www.openstreetmap.org/way/1278031538) | tagged piste:type=snow_park |
| unnamed | park | placed | [1428886872](https://www.openstreetmap.org/way/1428886872) | tagged piste:type=snow_park |
| Le P'tit Parc | park | placed | [1472777398](https://www.openstreetmap.org/way/1472777398) | tagged piste:type=snow_park |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 200 | 9.18 | 0 | 98,607 | 10,742 |
| 300 | 13.8 | 0 | 200,474 | 14,525 |
| 400 | 10.66 | 0 | 148,950 | 13,971 |
| 500 | 9.13 | 0 | 130,021 | 14,233 |
| 600 | 9.6 | 0 | 157,405 | 16,400 |
| 700 | 7.01 | 0 | 206,313 | 29,426 |
| 800 | 2.8 | 0 | 143,703 | 51,292 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-duncan-express | 9 |
| base-of-soleil-express | 55 |
| base-of-t-l-cabine-express | 13 |
| pic-johannsen | 552 |
| pic-pangman | 594 |
| top-of-duncan-express | 158 |
| top-of-edge | 390 |
| top-of-expo-express | 97 |
| top-of-flying-mile-express | 100 |
| top-of-rescue-practice-area | 65 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 256 | 64.2 | 2026-12-30 |
| mid heights | yes | 25 | 10.9 | 2026-12-30 |
| far heights | yes | 16 | 2.1 | 2026-12-30 |
| mask | yes | 64 | 0.6 | 2026-12-30 |
| AO | yes | 64 | 4.1 | 2026-12-30 |
| piste directions | yes | 64 | 0.2 | 2026-12-30 |
| moguls | yes | 64 | 0.1 | 2026-12-30 |
| afternoon bumps | yes | 16 | 0.0 | 2026-12-30 |
| cover | yes | 4 | 7.3 | 2026-12-30 |
| trees (crowns) | no | 0 | 0.0 |  |
| stands (stems) | yes | 72 | 7.0 | 2026-12-30 |
| far tree ring | yes | 286 | 22.3 | 2026-12-30 |
| shrubs | yes | 14 | 0.0 | 2026-12-30 |
| rocks | yes | 9 | 0.0 | 2026-12-30 |
