# Pack report: Steamboat (`steamboat`)

Build `20261230T194813Z-ae882b`, pipeline `f6e369d`, format 1. Report 2026-12-30T19:49:32Z by `pipeline/pack_report.py`.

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
| 1 | Resort config | ⚠️ | EPSG:26913 (13N); no start_run |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ✅ | EVT, EVC and EVH; 0.0% of the forest in EVT classes the species rules don't name (west rules) |
| 5 | Heights fine, mid, far | ✅ | 2058 to 3223 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ✅ | rock 0.8% (reference 1.1%), canopy 35% |
| 7 | Trees and shrubs with species | ⚠️ | 0.12 M crowns + 0.92 M stems = 16.5 k per km2 (42% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.50 M crowns in 143 cells |
| 9 | features.json | ✅ | 24 lifts, 38 terminals, 1 boundary, 213 runs, 2687 buildings, 1569 roads, 46 water, 835 peaks, 54 labels (1 lifts with towers spaced by the pipeline, no OSM pylons) |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Over Easy, top of Morningside Lift |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 127 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | 7 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ❌ | 0% of runs with a grooming record, 0 reports in raw; 2% of the green and blue run length groomed (few groomers: a grooming source missing or its names not matched to OSM) |
| 16 | Place names | ✅ | GNIS CO, WY; 835 peaks, 54 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/steamboat/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/steamboat/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | no treeline: forested to the top of the box (measured); canopy.grow_ndvi 0.1024; canopy.leaf_ndvi 0.3; canopy.veg_ndvi 0.2; rock.bare_ndvi 0.2; rock.dark 68.3333; rock.grey_sat 0.2621; rock.ndvi 0.1185 |
| 21 | Published figures | ➖ | no English Wikipedia article with an Infobox ski area for Steamboat Ski Resort |
| 22 | Terrain parks | ✅ | 4 placed, 0 estimated (a guess), 0 not placed; generated lineup: Mavericks Terrain Park, Rabbit Ears Terrain Park, Lil' Rodeo |
| 23 | Groomed ground | ✅ | 9.9 ha smoothed, median 5 cm, 99% under 37 cm; 28 places (102 m2) moved over 50 cm, the largest by run: Rabbit Ears Terrain Park +1.01 m at -1376, 520; Maverick's Terrain Park +0.79 m at -1482, 562; Calf Roper +0.74 m at 1524, -52; Lil' Rodeo Park +0.55 m at -2764, 310; Bear Claw +0.52 m at -1402, 534 |
| 24 | Trail signs | ✅ | 132 stand; 187 of 190 named downhill runs are on one (98%); the rest: 3 far; rule 588abb4c |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 63.2 |  |
| Trees (crowns + stems) per km2 | 16,509 | 39,201 |
| Rock share | 0.8% | 1.1% |
| Canopy share | 35% | 66% |
| Canopy on run centre lines | 5.5% | 3.7% |
| Groomed share | 0.1% |  |
| Crowns per km within 5 m of lift lines | 3.9 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 0% |  |
| Runs groomed in OSM | 2% |  |
| Green and blue run length groomed | 2% |  |
| Groomed mask on groomed run centre lines | 100% |  |
| Far ring crowns | 495,977 |  |
| Mean mogulScore by difficulty | advanced 0.39, easy 0.0, expert 0.58, intermediate 0.2, none 0.0 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** To Pony (advanced, 6 deg; nothing explains it; [way 1213474443](https://www.openstreetmap.org/way/1213474443)), Storm Peak Catwalk (advanced, 9 deg; nothing explains it, and it is joined by High Line (intermediate); [way 387939509](https://www.openstreetmap.org/way/387939509)), unnamed (advanced, 9 deg; nothing explains it; [way 1450075209](https://www.openstreetmap.org/way/1450075209)), First Chance (advanced, 12 deg; nothing explains it; [way 902039592](https://www.openstreetmap.org/way/902039592)), Corridor (advanced, 13 deg; nothing explains it, and it is joined by Over Easy (intermediate); [way 862397839](https://www.openstreetmap.org/way/862397839)), Chuckwagon (advanced, 13 deg; nothing explains it, and it is joined by Longhorn (intermediate) and Wapiti (intermediate); [way 902039599](https://www.openstreetmap.org/way/902039599)), Cheesy Grits (advanced, 14 deg; nothing explains it, and it is joined by Buddy's Run Upper (intermediate) and Traverse (intermediate); [way 862397844](https://www.openstreetmap.org/way/862397844))

**Lifts with the most crowns on the line:** Wild Blue Gondola II (40), Mahogany Ridge Express (36), Bar UE (9), Sunshine Express (4), Burgess Creek (4)

**Named downhill runs on no trail sign:** Bird's Beak, Boulder Field, Nostrils

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| Mavericks Terrain Park | park | placed | [1571126932](https://www.openstreetmap.org/way/1571126932) | a source names its runs |
| Mavericks Halfpipe | pipe | placed | [697652160](https://www.openstreetmap.org/way/697652160) | a source names its runs |
| Rabbit Ears Terrain Park | park | placed | [697652161](https://www.openstreetmap.org/way/697652161) | a source names its runs |
| Lil' Rodeo | park | placed | [144866024](https://www.openstreetmap.org/way/144866024) | a source names its runs |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 2000 | 5.63 | 0 | 0 | 0 |
| 2100 | 9.24 | 0 | 0 | 0 |
| 2200 | 6.41 | 2,510 | 23,970 | 4,133 |
| 2300 | 5.05 | 5,425 | 42,005 | 9,384 |
| 2400 | 4.39 | 8,601 | 65,319 | 16,852 |
| 2500 | 3.94 | 10,577 | 96,142 | 27,094 |
| 2600 | 3.81 | 12,154 | 110,444 | 32,187 |
| 2700 | 4.18 | 14,211 | 119,325 | 31,972 |
| 2800 | 8.05 | 27,406 | 198,230 | 28,041 |
| 2900 | 6.16 | 20,274 | 131,136 | 24,587 |
| 3000 | 4.54 | 15,183 | 99,977 | 25,391 |
| 3100 | 1.74 | 5,920 | 33,629 | 22,746 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-steamboat-gondola | 0 |
| base-of-storm-peak-express | 191 |
| base-of-thunderhead-express | 0 |
| mount-werner | 177 |
| top-of-four-points | 28 |
| top-of-mahogany-ridge-express | 222 |
| top-of-morningside-lift | 61 |
| top-of-pony-express | 30 |
| top-of-storm-peak-express | 90 |
| top-of-sundown-express | 54 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 256 | 66.0 | 2026-12-30 |
| mid heights | yes | 25 | 11.1 | 2026-12-30 |
| far heights | yes | 16 | 2.6 | 2026-12-30 |
| mask | yes | 64 | 6.0 | 2026-12-30 |
| AO | yes | 64 | 4.5 | 2026-12-30 |
| piste directions | yes | 64 | 0.0 | 2026-12-30 |
| moguls | yes | 64 | 0.6 | 2026-12-30 |
| afternoon bumps | yes | 16 | 0.0 | 2026-12-30 |
| cover | yes | 4 | 12.2 | 2026-12-30 |
| trees (crowns) | yes | 42 | 2.9 | 2026-12-30 |
| stands (stems) | yes | 42 | 6.6 | 2026-12-30 |
| far tree ring | yes | 143 | 11.9 | 2026-12-30 |
| shrubs | yes | 64 | 0.3 | 2026-12-30 |
| rocks | yes | 64 | 0.3 | 2026-12-30 |
