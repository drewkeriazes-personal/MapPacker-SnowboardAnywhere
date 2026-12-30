# Pack report: Chamonix Mont-Blanc (`chamonix-mont-blanc`)

Build `20261230T111241Z-207866`, pipeline `79389bd`, format 1. Report 2026-12-30T11:14:13Z by `pipeline/pack_report.py`.

**Tier: bronze** (the weakest layer's)

| Layer | Source | Tier |
|---|---|---|
| terrain | Mapterhorn z16, 0.8 m | silver |
| trees | stands from ETH canopy height + WorldCover | silver |
| surface | WorldCover 10 m | bronze |

Canopy height: Lang et al. 2023, ETH Global Sentinel-2 10m Canopy Height 2020 (CC BY 4.0)

**Playable**: every MVP line passes.

| # | Item | | Detail |
|---|---|---|---|
| F | Pack format current | ✅ | formatVersion 1 |
| 1 | Resort config | ⚠️ | EPSG:32632 (32N); no start_run |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ⚠️ | outside the US, where LANDFIRE has no data: species from elevation and aspect only |
| 5 | Heights fine, mid, far | ✅ | 984 to 4807 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ⚠️ | rock 24.1% (reference 1.1%), canopy 21% : more rock than the reference by over 3x, check the thresholds |
| 7 | Trees and shrubs with species | ⚠️ | 0.00 M crowns + 2.33 M stems = 10.1 k per km2 (26% of the reference) (no lidar: every tree is a stand stem, from the ETH canopy height) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.34 M crowns in 256 cells generated on the ETH canopy height and WorldCover tree cover, not lidar |
| 9 | features.json | ✅ | 39 lifts, 50 terminals, 4 boundary, 281 runs, 11009 buildings, 4899 roads, 114 water, 6549 peaks, 0 labels (2 lifts with towers spaced by the pipeline, no OSM pylons) |
| 10 | Default start on a run, on snow, clear of trees | ✅ | Starts at the top of the Vallée Blanche (placed, resorts/chamonix-mont-blanc/start.json), on Vallée Blanche classique |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 63 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 5 lines |
| 14 | Validated | ⚠️ | 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ❌ | 0% of runs with a grooming record, 0 reports in raw; 70% of the green and blue run length groomed |
| 16 | Place names | ❌ | no GNIS file in raw/names; 6549 peaks, 0 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/chamonix-mont-blanc/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/chamonix-mont-blanc/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ❌ | treeline 1800 m measured; treeline 1800; rock and canopy thresholds are Vail's |
| 21 | Published figures | ➖ | no English Wikipedia article with an Infobox ski area for Aiguille du Midi (Chamonix), Brévent/Flégère (Chamonix), Les Grands Montets, Les Planards (Chamonix), Les Chosalets (Chamonix) |
| 22 | Terrain parks | ⚠️ | 1 placed, 0 estimated (a guess), 1 not placed; 1 to fix |
| 23 | Groomed ground | ✅ | 229.8 ha smoothed, median 6 cm, 99% under 40 cm; 878 places (4816 m2) moved over 50 cm, the largest by run: Point de vue (sometimes groomed) +1.43 m at 4960, 4250; Point de vue +1.25 m at 4782, 3816; Liaison Plan Joran +1.13 m at 3144, 5942; Marmottons +1.10 m at 3230, 5420; Nants +1.03 m at -2462, 2920; Blanchots +1.02 m at -3462, 3416; Trappe +0.98 m at -654, 5750; Pierre à Ric +0.93 m at 2318, 7296; Évettes +0.92 m at -884, 5276; Chamois +0.90 m at 3256, 3988 |
| 24 | Trail signs | ✅ | 74 stand, 4 have no place (2 sight, 1 building, 1 gate); 79 of 84 named downhill runs are on one (94%); the rest: 3 area, 2 noPlace; rule c880a468 |

Built on cached copies (this run could not refresh them, so the pack has their last good fetch):

- `osm/peaks_far.json` from 2026-12-29, the fetch failed

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 231.7 |  |
| Trees (crowns + stems) per km2 | 10,055 | 39,201 |
| Rock share | 24.1% | 1.1% |
| Canopy share | 21% | 66% |
| Canopy on run centre lines | 7.7% | 3.7% |
| Groomed share | 0.9% |  |
| Runs with a grooming record | 0% |  |
| Runs groomed in OSM | 53% |  |
| Green and blue run length groomed | 70% |  |
| Groomed mask on groomed run centre lines | 100% |  |
| Far ring crowns | 344,810 |  |
| Mean mogulScore by difficulty | advanced 0.43, easy 0.0, expert 0.56, extreme 0.34, freeride 0.41, intermediate 0.09, none 0.0, novice 0.0 | |

**Advanced or harder runs never over 15 deg, for a reason:** Les Praz (advanced, 14 deg; a piece of a run that reaches 25 deg; [way 434880923](https://www.openstreetmap.org/way/434880923)), Retour Stade (freeride, 14 deg; a piece of a run that reaches 32 deg; [way 243803148](https://www.openstreetmap.org/way/243803148)), Chamois (advanced, 14 deg; a piece of a run that reaches 30 deg; [way 231687462](https://www.openstreetmap.org/way/231687462)), Les Praz (advanced, 15 deg; a piece of a run that reaches 25 deg; [way 434880930](https://www.openstreetmap.org/way/434880930))

**Named downhill runs on no trail sign:** Grand Envers du Plan, Liaison Plan Joran, Snowpark, Stade Slalom filmé chronométré, Vioz

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| Snowpark | park | placed | [217812984](https://www.openstreetmap.org/way/217812984) | tagged piste:type=snow_park |
| Grands Montets Snowpark | park | not placed | [edit](https://www.openstreetmap.org/edit#map=16/45.96517/6.94204) | 3 runs fit it equally well (not on the list as another trail; a park's length and pitch; starts at the park's lift; the park's level) |

- park-research.json, Grands Montets Snowpark: the evidence moved: way 217812984 now starts at 3300, 5775, not [3267.3639835661743, 5789.504008807242] (not counted)

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 900 | 0.31 | 0 | 11,874 | 38,861 |
| 1000 | 10.61 | 0 | 218,064 | 20,560 |
| 1100 | 5.46 | 0 | 211,146 | 38,678 |
| 1200 | 6.31 | 0 | 228,235 | 36,187 |
| 1300 | 5.25 | 0 | 223,842 | 42,676 |
| 1400 | 5.52 | 0 | 232,498 | 42,103 |
| 1500 | 6.03 | 0 | 232,035 | 38,499 |
| 1600 | 6.8 | 0 | 234,203 | 34,418 |
| 1700 | 8.1 | 0 | 210,785 | 26,024 |
| 1800 | 9.37 | 0 | 192,543 | 20,556 |
| 1900 | 9.82 | 0 | 162,092 | 16,503 |
| 2000 | 11.51 | 0 | 105,449 | 9,164 |
| 2100 | 12.43 | 0 | 40,598 | 3,267 |
| 2200 | 11.49 | 0 | 13,253 | 1,153 |
| 2300 | 12.28 | 0 | 5,770 | 470 |
| 2400 | 10.91 | 0 | 4,320 | 396 |
| 2500 | 10.29 | 0 | 1,276 | 124 |
| 2600 | 9.03 | 0 | 675 | 75 |
| 2700 | 8.17 | 0 | 696 | 85 |
| 2800 | 7.04 | 0 | 60 | 9 |
| 2900 | 7.11 | 0 | 24 | 3 |
| 3000 | 6.84 | 0 | 165 | 24 |
| 3100 | 6.87 | 0 | 0 | 0 |
| 3200 | 7.15 | 0 | 0 | 0 |
| 3300 | 7.62 | 0 | 0 | 0 |
| 3400 | 6.06 | 0 | 0 | 0 |
| 3500 | 5.38 | 0 | 0 | 0 |
| 3600 | 3.53 | 0 | 0 | 0 |
| 3700 | 2.77 | 0 | 0 | 0 |
| 3800 | 2.53 | 0 | 0 | 0 |
| 3900 | 2.33 | 0 | 0 | 0 |
| 4000 | 2.09 | 0 | 0 | 0 |
| 4100 | 1.5 | 0 | 0 | 0 |
| 4200 | 1.33 | 0 | 0 | 0 |
| 4300 | 0.63 | 0 | 0 | 0 |
| 4400 | 0.49 | 0 | 0 | 0 |
| 4500 | 0.33 | 0 | 0 | 0 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-bochard | 12 |
| base-of-plan-joran | 52 |
| base-of-ts-planards | 74 |
| mont-blanc-monte-bianco | 0 |
| rocher-de-la-tournette | 0 |
| top-of-bochard | 0 |
| top-of-br-vent | 0 |
| top-of-floria | 0 |
| top-of-la-herse | 0 |
| top-of-panoramic-mont-blanc | 0 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 900 | 326.9 | 2026-12-30 |
| mid heights | yes | 25 | 12.7 | 2026-12-30 |
| far heights | yes | 16 | 2.9 | 2026-12-30 |
| mask | yes | 234 | 15.4 | 2026-12-30 |
| AO | yes | 234 | 24.6 | 2026-12-30 |
| piste directions | yes | 234 | 0.4 | 2026-12-30 |
| moguls | yes | 234 | 0.8 | 2026-12-30 |
| afternoon bumps | yes | 63 | 0.1 | 2026-12-30 |
| cover | yes | 4 | 13.6 | 2026-12-30 |
| trees (crowns) | no | 0 | 0.0 |  |
| stands (stems) | yes | 128 | 8.9 | 2026-12-30 |
| far tree ring | yes | 256 | 8.3 | 2026-12-30 |
| shrubs | yes | 127 | 0.6 | 2026-12-30 |
| rocks | yes | 239 | 20.6 | 2026-12-30 |
