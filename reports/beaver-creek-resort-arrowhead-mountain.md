# Pack report: Beaver Creek Resort (Arrowhead Mountain) (`beaver-creek-resort-arrowhead-mountain`)

Build `20261231T204515Z-af7f19`, pipeline `fcd2629`, format 1. Report 2026-12-31T20:46:29Z by `pipeline/pack_report.py`.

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
| 1 | Resort config | ⚠️ | EPSG:26913 (13N); no start_run |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ✅ | EVT, EVC and EVH; 0.0% of the forest in EVT classes the species rules don't name (west rules) |
| 5 | Heights fine, mid, far | ✅ | 2211 to 3617 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ✅ | rock 1.9% (reference 1.1%), canopy 60% |
| 7 | Trees and shrubs with species | ✅ | 0.25 M crowns + 2.11 M stems = 30.3 k per km2 (77% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.99 M crowns in 288 cells |
| 9 | features.json | ✅ | 25 lifts, 36 terminals, 1 boundary, 313 runs, 2557 buildings, 1726 roads, 54 water, 1251 peaks, 100 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Red Buffalo, top of Cinch Express Lift |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 125 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | 1 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ✅ | 51% of runs with a grooming record, 33 reports in raw; 78% of the green and blue run length groomed |
| 16 | Place names | ✅ | GNIS CO; 1251 peaks, 100 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/beaver-creek-resort-arrowhead-mountain/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/beaver-creek-resort-arrowhead-mountain/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 3525 m measured; canopy.grow_ndvi 0.1224; canopy.leaf_ndvi 0.3296; canopy.veg_ndvi 0.2407; rock.bare_ndvi 0.2407; rock.dark 72.3333; rock.grey_sat 0.189; rock.ndvi 0.1503; treeline 3525 |
| 21 | Published figures | ✅ | 1 figures match (beavercreek.com terrain status, 2026-04-18; table below) |
| 22 | Terrain parks | ⚠️ | 0 placed, 2 estimated (a guess), 1 not placed; generated lineup: Park 101, Zoom Room |
| 23 | Groomed ground | ✅ | 427.1 ha smoothed, median 5 cm, 99% under 35 cm; 790 places (4323 m2) moved over 50 cm, the largest by run: Roughlock +1.26 m at -1212, 2480; Intertwine +1.11 m at -540, 838; Everkrisp +1.06 m at -1652, 2384; Settlers Way +1.06 m at 420, 770; Charter Skiway +1.04 m at 1010, 1048; Dally +1.01 m at 1020, 104; Beaver Creek Mountain Expressway +1.00 m at -276, -1428; Tall Timber +0.98 m at -1388, 3082; Cinch +0.88 m at 1848, -268; Bear Paw +0.87 m at -1290, 2062 |
| 24 | Trail signs | ✅ | 160 stand; 163 of 163 named downhill runs are on one (100%); rule 996b1de9 |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 77.6 |  |
| Trees (crowns + stems) per km2 | 30,344 | 39,201 |
| Rock share | 1.9% | 1.1% |
| Canopy share | 60% | 66% |
| Canopy on run centre lines | 3.7% | 3.7% |
| Groomed share | 4.5% |  |
| Crowns per km within 5 m of lift lines | 9.2 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 51% |  |
| Runs groomed in OSM | 56% |  |
| Green and blue run length groomed | 78% |  |
| Groomed mask on groomed run centre lines | 97% |  |
| Far ring crowns | 992,964 |  |
| Mean mogulScore by difficulty | advanced 0.5, easy 0.0, expert 0.45, intermediate 0.1, none 0.0 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** Upper Stone Creek (expert, 11 deg; nothing explains it, and it is joined by Red Buffalo (easy); [way 1125557056](https://www.openstreetmap.org/way/1125557056))

**Advanced or harder runs never over 15 deg, for a reason:** West Fall Road (advanced, 7 deg; a traverse across 17 deg ground; [way 17043362](https://www.openstreetmap.org/way/17043362)), Ripsaw (advanced, 12 deg; the resort's trail list rates it advanced; [way 1559823258](https://www.openstreetmap.org/way/1559823258))

**Lifts with the most crowns on the line:** Lower Beaver Creek Mountain Express Lift (47), Rose Bowl Express Lift (38), Centennial Express Lift (31), Upper Beaver Creek Mountain Express Lift (30), Arrow Bahn Express Lift (24)

## Published figures (gathered 2026-11-14 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Runs | 181 | beavercreek.com terrain status, 2026-04-18 | 163 | ✅ | 163 run names over 313 segments, 52 unnamed; of the 181 trails on beavercreek.com terrain status, 2026-04-18, 154 have an OSM run and 27 have none (the OSM to-do below: not mapped in OSM, or named differently); 27 OSM names are not on the list |

**OSM to-do: published trails with no OSM run** (27 of 181 on beavercreek.com terrain status, 2026-04-18). Map each one in OpenStreetMap (or fix its name there) and the next build has it; the link opens the editor where the trail's area's other runs are.

| Trail | Area | Difficulty | Where |
|---|---|---|---|
| Anderson's Alley | Resort Skiways | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.61613/-106.53588) |
| BC Expressway - Lower | Larkspur | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.58465/-106.53660) |
| BC Expressway - Upper | Larkspur | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.58465/-106.53660) |
| Beginner Area Ch. #2 | Beaver Creek Lower | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.59128/-106.51228) |
| Big Bark/Little Bark | Beaver Creek Lower | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.59128/-106.51228) |
| Borders | Resort Skiways | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.61613/-106.53588) |
| Camp Robber RD | Grouse Mountain | advanced | [edit](https://www.openstreetmap.org/edit#map=16/39.57652/-106.52492) |
| Creekside | Resort Skiways | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.61613/-106.53588) |
| Gallagher Glade | Arrowhead | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.62205/-106.55600) |
| Golden Eagle Connector | Beaver Creek Lower | advanced | [edit](https://www.openstreetmap.org/edit#map=16/39.59128/-106.51228) |
| Larkspur - Lower | Larkspur | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.58465/-106.53660) |
| Larkspur - Upper | Larkspur | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.58465/-106.53660) |
| Latigo Flats | Beaver Creek Lower | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.59128/-106.51228) |
| Lumber Yard | Beaver Creek Lower | terrain park | [edit](https://www.openstreetmap.org/edit#map=16/39.59128/-106.51228) |
| Park 101 | Beaver Creek Upper | terrain park | [edit](https://www.openstreetmap.org/edit#map=16/39.58387/-106.50626) |
| Pines/Chateau | Resort Skiways | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.61613/-106.53588) |
| Primrose- BG to AH | Larkspur | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.58465/-106.53660) |
| Primrose- Straw. Park to BG | Strawberry Park | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.60119/-106.53081) |
| Primrose-Larkspur to Straw | Strawberry Park | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.60119/-106.53081) |
| Rhubarb | Resort Skiways | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.61613/-106.53588) |
| Ridgepoint | Resort Skiways | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.61613/-106.53588) |
| Ripperoo's Retreat | Rose Bowl | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.58468/-106.50026) |
| Saddleridge Skiway | Resort Skiways | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.61613/-106.53588) |
| Stone Creek Chutes | Rose Bowl | extreme | [edit](https://www.openstreetmap.org/edit#map=16/39.58468/-106.50026) |
| Toyota Race Center | Beaver Creek Lower | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/39.59128/-106.51228) |
| Wampum | Resort Skiways | easy | [edit](https://www.openstreetmap.org/edit#map=16/39.61613/-106.53588) |
| Zoom Room | Beaver Creek Upper | terrain park | [edit](https://www.openstreetmap.org/edit#map=16/39.58387/-106.50626) |

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| Lumber Yard | park | not placed | [edit](https://www.openstreetmap.org/edit#map=16/39.58675/-106.50537) | 5 runs fit it equally well (in the listed area; not on the list as another trail; a park's length and pitch) |
| Park 101 | park | **estimated, a guess** | [328691358](https://www.openstreetmap.org/way/328691358) | in the listed area; a park's length and pitch; starts at the park's lift; the park's level; the run a trail map draws it on |
| Zoom Room | park | **estimated, a guess** | [779439402](https://www.openstreetmap.org/way/779439402) | in the listed area; a park's length and pitch; starts at the park's lift; the run a trail map draws it on |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 2200 | 6.73 | 8,380 | 49,291 | 8,567 |
| 2300 | 7.29 | 11,116 | 90,280 | 13,911 |
| 2400 | 7.83 | 19,228 | 162,243 | 23,178 |
| 2500 | 8.81 | 23,795 | 203,697 | 25,823 |
| 2600 | 7.78 | 24,609 | 235,983 | 33,508 |
| 2700 | 6.51 | 22,036 | 200,534 | 34,211 |
| 2800 | 6.23 | 21,653 | 204,676 | 36,327 |
| 2900 | 5.92 | 19,189 | 191,174 | 35,512 |
| 3000 | 5.25 | 19,571 | 184,753 | 38,902 |
| 3100 | 4.42 | 20,722 | 174,533 | 44,147 |
| 3200 | 4.2 | 22,988 | 183,360 | 49,086 |
| 3300 | 3.85 | 20,810 | 157,725 | 46,392 |
| 3400 | 1.91 | 9,424 | 59,034 | 35,840 |
| 3500 | 0.8 | 2,310 | 11,598 | 17,397 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| arrowhead-mountain | 228 |
| bachelor-gulch-mountain | 200 |
| base-of-birds-of-prey-express-lift | 183 |
| base-of-centennial-express-lift | 13 |
| base-of-mccoy-park-express-lift | 36 |
| top-of-birds-of-prey-express-lift | 333 |
| top-of-cinch-express-lift | 131 |
| top-of-grouse-mountain-express-lift | 193 |
| top-of-larkspur-express-lift | 283 |
| top-of-rose-bowl-express-lift | 55 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 304 | 82.5 | 2026-12-31 |
| mid heights | yes | 25 | 11.9 | 2026-12-31 |
| far heights | yes | 16 | 2.8 | 2026-12-31 |
| mask | yes | 80 | 8.3 | 2026-12-31 |
| AO | yes | 80 | 5.4 | 2026-12-31 |
| piste directions | yes | 80 | 0.4 | 2026-12-31 |
| moguls | yes | 80 | 0.5 | 2026-12-31 |
| afternoon bumps | yes | 20 | 0.0 | 2026-12-31 |
| cover | yes | 4 | 16.5 | 2026-12-31 |
| trees (crowns) | yes | 80 | 5.9 | 2026-12-31 |
| stands (stems) | yes | 80 | 11.4 | 2026-12-31 |
| far tree ring | yes | 288 | 23.8 | 2026-12-31 |
| shrubs | yes | 80 | 0.3 | 2026-12-31 |
| rocks | yes | 80 | 0.7 | 2026-12-31 |
