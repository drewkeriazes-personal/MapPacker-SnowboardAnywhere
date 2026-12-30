# Pack report: Copper Mountain (`copper-mountain`)

Build `20261230T192831Z-a23e12`, pipeline `273df5a`, format 1. Report 2026-12-30T19:29:21Z by `pipeline/pack_report.py`.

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
| 5 | Heights fine, mid, far | ✅ | 2948 to 4026 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ✅ | rock 1.2% (reference 1.1%), canopy 56% |
| 7 | Trees and shrubs with species | ✅ | 0.18 M crowns + 1.51 M stems = 31.2 k per km2 (80% of the reference) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.66 M crowns in 257 cells |
| 9 | features.json | ✅ | 23 lifts, 32 terminals, 1 boundary, 156 runs, 217 buildings, 320 roads, 34 water, 1331 peaks, 154 labels |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Ram's Run, top of Three Bears |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 115 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 9 lines |
| 14 | Validated | ⚠️ | 1 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ❌ | 0% of runs with a grooming record, 0 reports in raw; 11% of the green and blue run length groomed (few groomers: a grooming source missing or its names not matched to OSM) |
| 16 | Place names | ✅ | GNIS CO; 1331 peaks, 154 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/copper-mountain/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/copper-mountain/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ✅ | treeline 3550 m measured; canopy.grow_ndvi 0.155; canopy.leaf_ndvi 0.4074; canopy.veg_ndvi 0.3; rock.bare_ndvi 0.3; rock.dark 53.6667; rock.grey_sat 0.2; rock.ndvi 0.1939; treeline 3550 |
| 21 | Published figures | ✅ | 6 figures match (Wikipedia: Copper Mountain (Colorado); table below) |
| 22 | Terrain parks | ⚠️ | 7 placed, 1 estimated (a guess), 1 not placed; generated lineup: Central Park, Central Park - Lower, Koko's Progression Park, Green Acres Progression Park, Peace Park |
| 23 | Groomed ground | ✅ | 38.6 ha smoothed, median 4 cm, 99% under 28 cm; 28 places (155 m2) moved over 50 cm, the largest by run: Roundabout +1.08 m at -254, 2728; Bouncer +0.95 m at 672, 2430; Ptarmigan +0.69 m at 634, 956; Treble Cliff +0.57 m at 1328, 1998; Black Bear Glade +0.52 m at 1350, 1684; Central Park +0.51 m at -46, 2036 |
| 24 | Trail signs | ✅ | 113 stand, 2 have no place (2 lift); 144 of 146 named downhill runs are on one (98%); the rest: 1 flat, 1 noPlace; rule 588abb4c |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 54.4 |  |
| Trees (crowns + stems) per km2 | 31,201 | 39,201 |
| Rock share | 1.2% | 1.1% |
| Canopy share | 56% | 66% |
| Canopy on run centre lines | 4.8% | 3.7% |
| Groomed share | 0.6% |  |
| Crowns per km within 5 m of lift lines | 6.2 |  |
| Stems per km within 5 m of lift lines | 0.0 |  |
| Runs with a grooming record | 0% |  |
| Runs groomed in OSM | 5% |  |
| Green and blue run length groomed | 11% |  |
| Groomed mask on groomed run centre lines | 99% |  |
| Far ring crowns | 661,787 |  |
| Mean mogulScore by difficulty | advanced 0.49, easy 0.0, expert 0.54, intermediate 0.26, none 0.0 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** Boardwalk (advanced, 14 deg; nothing explains it; [way 87104962](https://www.openstreetmap.org/way/87104962))

**Lifts with the most crowns on the line:** Timberline Express (30), Excelerator (16), Super Bee (15), Woodward Express (14), Kokomo Express (11)

**Named downhill runs on no trail sign:** Bouncer, West Ridge Traverse

## Published figures (gathered 2026-11-13 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Summit | 3,753 m (12,313 ft) | Wikipedia: Copper Mountain (Colorado) | 3,755 m (12,320 ft) | ✅ | highest of the lift stations, +2 m |
| Base | 2,960 m (9,711 ft) | Wikipedia: Copper Mountain (Colorado) | 2,959 m (9,708 ft) | ✅ | lowest of the lift stations, -1 m |
| Vertical | 793 m (2,602 ft) | Wikipedia: Copper Mountain (Colorado) | 797 m (2,615 ft) | ✅ | +4 m (+1%) |
| Lifts | 23 | Wikipedia: Copper Mountain (Colorado) | 23 | ✅ | every lift (16 chairs and gondolas) |
| Runs | 140 | Wikipedia: Copper Mountain (Colorado) | 147 | ✅ | 147 run names over 156 segments, 1 unnamed; 105% of the published count |
| Skiable area | 10.0 km2 (2,466 acres) | Wikipedia: Copper Mountain (Colorado) | 10.1 km2 (2,498 acres) | ✅ | run lines widened 50 m each side, plus the area runs, 1.01 times the published |

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| Central Park | park | placed | [146991651](https://www.openstreetmap.org/way/146991651) | a source names its runs |
| Red's Backyard | park | placed | [146991648](https://www.openstreetmap.org/way/146991648) | a source names its runs |
| Superpipe | pipe | placed | [1360139275](https://www.openstreetmap.org/way/1360139275) | a source names its runs |
| Pipe Dream | park | placed | [146991644](https://www.openstreetmap.org/way/146991644) | a source names its runs |
| Koko's Progression Park | park | placed | [146991649](https://www.openstreetmap.org/way/146991649) | a source names its runs |
| Miner's Ridge Progression Park | park | not placed |  | Koko's Progression Park has the better claim to way 146991649 |
| Green Acres Progression Park | park | placed | [87103620](https://www.openstreetmap.org/way/87103620) | a source names its runs |
| Main Vein Superpipe | pipe | placed | [87104254](https://www.openstreetmap.org/way/87104254) | mapped as a halfpipe |
| Peace Park | park | **estimated, a guess** | [146991645](https://www.openstreetmap.org/way/146991645) | not on the list as another trail; a park's length and pitch; the run a trail map draws it on |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 2900 | 2.59 | 3,517 | 24,739 | 10,918 |
| 3000 | 5.55 | 18,928 | 178,874 | 35,667 |
| 3100 | 9.46 | 38,771 | 351,154 | 41,237 |
| 3200 | 8.42 | 39,067 | 332,840 | 44,184 |
| 3300 | 6.92 | 34,004 | 282,059 | 45,683 |
| 3400 | 6.79 | 29,450 | 229,709 | 38,165 |
| 3500 | 6.43 | 17,202 | 109,194 | 19,647 |
| 3600 | 4.86 | 2,170 | 5,577 | 1,594 |
| 3700 | 2.45 | 61 | 1 | 25 |
| 3800 | 0.68 | 0 | 0 | 0 |
| 3900 | 0.25 | 6 | 0 | 24 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-american-flyer | 11 |
| base-of-pitchfork | 73 |
| base-of-woodward-express | 214 |
| copper-mountain | 0 |
| jacque-peak | 1 |
| top-of-blackjack | 2 |
| top-of-excelerator | 3 |
| top-of-mountain-chief | 0 |
| top-of-storm-king | 0 |
| top-of-three-bears | 0 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 224 | 56.7 | 2026-12-30 |
| mid heights | yes | 25 | 11.6 | 2026-12-30 |
| far heights | yes | 16 | 2.8 | 2026-12-30 |
| mask | yes | 56 | 3.8 | 2026-12-30 |
| AO | yes | 56 | 3.9 | 2026-12-30 |
| piste directions | yes | 56 | 0.0 | 2026-12-30 |
| moguls | yes | 56 | 0.5 | 2026-12-30 |
| afternoon bumps | yes | 16 | 0.0 | 2026-12-30 |
| cover | yes | 4 | 13.0 | 2026-12-30 |
| trees (crowns) | yes | 56 | 4.4 | 2026-12-30 |
| stands (stems) | yes | 55 | 7.0 | 2026-12-30 |
| far tree ring | yes | 257 | 15.9 | 2026-12-30 |
| shrubs | yes | 56 | 0.5 | 2026-12-30 |
| rocks | yes | 55 | 0.3 | 2026-12-30 |
