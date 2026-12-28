# Pack report: Whistler Blackcomb (`whistler-blackcomb`)

Build `20261228T214946Z-56ea88`, pipeline `1486bf1`, format 1. Report 2026-12-28T21:50:12Z by `pipeline/pack_report.py`.

**Tier: bronze** (the weakest layer's)

| Layer | Source | Tier |
|---|---|---|
| terrain | Mapterhorn z15, 1.5 m | silver |
| trees | stands from ETH canopy height + WorldCover | silver |
| surface | WorldCover 10 m | bronze |

Canopy height: Lang et al. 2023, ETH Global Sentinel-2 10m Canopy Height 2020 (CC BY 4.0)

**Playable**: every MVP line passes.

| # | Item | | Detail |
|---|---|---|---|
| F | Pack format current | ✅ | formatVersion 1 |
| 1 | Resort config | ⚠️ | EPSG:32610 (10N); no start_run |
| 2 | Raw: DEMs, lidar, NAIP, Mapterhorn, OSM | ✅ | all present |
| 3 | Raw: land cover and pistes_wide | ✅ | all present |
| 4 | Raw: LANDFIRE | ⚠️ | outside the US, where LANDFIRE has no data: species from elevation and aspect only |
| 5 | Heights fine, mid, far | ✅ | 630 to 2431 m, void 0.00% inside the bounds |
| 6 | Surface: mask, AO, directions, moguls, rocks | ⚠️ | rock 6.6% (reference 1.1%), canopy 67% : more rock than the reference by over 3x, check the thresholds |
| 7 | Trees and shrubs with species | ✅ | 0.00 M crowns + 4.00 M stems = 29.7 k per km2 (76% of the reference) (no lidar: every tree is a stand stem, from the ETH canopy height) |
| 8 | Far terrain: cover levels pack, mid, far | ✅ | three levels |
| 8b | Far tree ring (crowns round the resort) | ✅ | 0.81 M crowns in 321 cells generated on the ETH canopy height and WorldCover tree cover, not lidar |
| 9 | features.json | ⚠️ | 87 runs without a difficulty; 35 lifts, 50 terminals, 1 boundary, 912 runs, 3111 buildings, 3029 roads, 77 water, 1106 peaks, 0 labels (1 lifts with towers spaced by the pipeline, no OSM pylons) |
| 10 | Default start on a run, on snow, clear of trees | ✅ | generated (gen_content.py) on Showcase, top of Showcase Quad |
| 11 | In the resort picker | ✅ | in packs/index.json, in the catalog |
| 12 | Time trial courses | ✅ | 309 runs of 300 m and 60 m drop or more |
| 13 | Attribution for every data set | ✅ | 5 lines |
| 14 | Validated | ⚠️ | 3 advanced+ runs never over 15 deg that nothing explains; 10 compare spots measured; ride from the start and views from the top not checked here (shoot.mjs) |
| | **Polish (not gated)** | | |
| 15 | Grooming history | ✅ | 20% of runs with a grooming record, 46 reports in raw; 86% of the green and blue run length groomed |
| 16 | Place names | ❌ | no GNIS file in raw/names; 1106 peaks, 0 town labels |
| 17 | Main menu shot and ghosts | ⚠️ | generated (gen_content.py): 5 shots, no still of this build, 0 ghost takes (the game's tools/auto_attract.mjs makes them), no Unity picture (a build on Drew's PC takes it) |
| 18 | Landmark | ❌ | none (optional: resorts/whistler-blackcomb/landmarks.json) |
| 19 | Compare spots against photos | ⚠️ | 0 spots with a Street View or photo in resorts/whistler-blackcomb/compare, 10 proposed waiting for a Street View link or photo (propose_spots.py) |
| 20 | Values derived for the resort, not copied from Vail | ❌ | treeline 1800 m measured; treeline 1800; rock and canopy thresholds are Vail's |
| 21 | Published figures | ✅ | 1 figures match (whistlerblackcomb.com terrain status, 2026-04-02; table below) |
| 22 | Terrain parks | ⚠️ | 6 placed, 0 estimated (a guess), 5 not placed |
| 23 | Groomed ground | ✅ | 755.1 ha smoothed, median 2 cm, 99% under 13 cm; 0 places (0 m2) moved over 50 cm |

## Numbers (reference: vail `20261111T145558Z-c2847e`)

| Measure | This pack | Reference |
|---|---:|---:|
| Area, km2 | 134.5 |  |
| Trees (crowns + stems) per km2 | 29,713 | 39,201 |
| Rock share | 6.6% | 1.1% |
| Canopy share | 67% | 66% |
| Canopy on run centre lines | 9.0% | 3.7% |
| Groomed share | 5.0% |  |
| Runs with a grooming record | 20% |  |
| Runs groomed in OSM | 42% |  |
| Green and blue run length groomed | 86% |  |
| Groomed mask on groomed run centre lines | 100% |  |
| Far ring crowns | 809,152 |  |
| Mean mogulScore by difficulty | advanced 0.53, easy 0.0, expert 0.63, freeride 0.36, intermediate 0.17, none 0.0, novice 0.0 | |

**Advanced or harder runs never over 15 deg, to check on the trail map and fix in OpenStreetMap:** Flute Bowls Access (advanced, 12 deg; nothing explains it, and it is joined by Jeff's Ode To Joy (intermediate); [way 1173784971](https://www.openstreetmap.org/way/1173784971)), Peak to Creek - Lower Access (advanced, 14 deg; nothing explains it, and it is joined by Lower Kadenwood Trail (intermediate) and Upper Kadenwood Trail (intermediate); [way 48270132](https://www.openstreetmap.org/way/48270132)), Cutover to Lower Chainsaw Ridge (advanced, 15 deg; nothing explains it, and it is joined by Southside Green (easy); [way 1166014980](https://www.openstreetmap.org/way/1166014980))

**Advanced or harder runs never over 15 deg, for a reason:** Sapphire Traverse (expert, 8 deg; a traverse across 26 deg ground; [way 1354986264](https://www.openstreetmap.org/way/1354986264)), Hooker Hump (advanced, 14 deg; a piece of a run that reaches 30 deg; [way 1167979549](https://www.openstreetmap.org/way/1167979549)), Spearhead Traverse (advanced, 14 deg; a traverse across 28 deg ground; [way 1587021124](https://www.openstreetmap.org/way/1587021124)), Ryan's (advanced, 14 deg; a piece of a run that reaches 22 deg; [way 1313757401](https://www.openstreetmap.org/way/1313757401))

## Published figures (gathered 2026-11-14 by published.py)

| Figure | Published | Source | This pack | | Note |
|---|---:|---|---:|---|---|
| Runs | 303 | whistlerblackcomb.com terrain status, 2026-04-02 | 572 | ✅ | 572 run names over 912 segments, 118 unnamed; of the 303 trails on whistlerblackcomb.com terrain status, 2026-04-02, 265 have an OSM run and 38 have none (the OSM to-do below: not mapped in OSM, or named differently); 351 OSM names are not on the list |

**OSM to-do: published trails with no OSM run** (38 of 303 on whistlerblackcomb.com terrain status, 2026-04-02). Map each one in OpenStreetMap (or fix its name there) and the next build has it; the link opens the editor where the trail's area's other runs are.

| Trail | Area | Difficulty | Where |
|---|---|---|---|
| Adult Learning | Learning Areas | easy | [edit](https://www.openstreetmap.org/edit#map=16/50.09641/-122.94787) |
| Animal Adventure Trail | Excalibur / Blackcomb Gondola - Lower | easy | [edit](https://www.openstreetmap.org/edit#map=16/50.10868/-122.92631) |
| Base 2 Carpet | Learning Areas | easy | [edit](https://www.openstreetmap.org/edit#map=16/50.09641/-122.94787) |
| Bean Bowl | Big Red / Garbanzo / Village Gondola - Upper | easy | [edit](https://www.openstreetmap.org/edit#map=16/50.07960/-122.95812) |
| Blackcomb Base - Whistler Kids Only | Learning Areas | easy | [edit](https://www.openstreetmap.org/edit#map=16/50.09641/-122.94787) |
| Blackcomb Race Centre | Jersey Cream | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/50.10074/-122.90019) |
| Bobcat Park | Emerald / Garbanzo / Village Gondola - Upper | terrain park | [edit](https://www.openstreetmap.org/edit#map=16/50.07953/-122.94292) |
| CLC - Whistler Kids Only | Learning Areas | easy | [edit](https://www.openstreetmap.org/edit#map=16/50.09641/-122.94787) |
| Camel Humps | Harmony | advanced | [edit](https://www.openstreetmap.org/edit#map=16/50.06237/-122.93725) |
| Chipmunk Park | Emerald / Garbanzo / Village Gondola - Upper | terrain park | [edit](https://www.openstreetmap.org/edit#map=16/50.07953/-122.94292) |
| Choker | Excelerator / Catskinner / Blackcomb Gondola - Upper | terrain park | [edit](https://www.openstreetmap.org/edit#map=16/50.10354/-122.91448) |
| Creekside Base - Whistler Kids Only | Learning Areas | easy | [edit](https://www.openstreetmap.org/edit#map=16/50.09641/-122.94787) |
| Enchanted Forest - Adventure Trail | Emerald / Garbanzo / Village Gondola - Upper | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/50.07953/-122.94292) |
| Entrance to Blackcomb Glacier | Glacier / Showcase T-bar | advanced | [edit](https://www.openstreetmap.org/edit#map=16/50.09889/-122.88648) |
| Entrance to Grey Zone | Glacier / Showcase T-bar | advanced | [edit](https://www.openstreetmap.org/edit#map=16/50.09889/-122.88648) |
| Flute Bowl | Symphony | advanced | [edit](https://www.openstreetmap.org/edit#map=16/50.05297/-122.92900) |
| Flute Road | Symphony | advanced | [edit](https://www.openstreetmap.org/edit#map=16/50.05297/-122.92900) |
| Glissando | Symphony | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/50.05297/-122.92900) |
| Grey Line | Excelerator / Catskinner / Blackcomb Gondola - Upper | terrain park | [edit](https://www.openstreetmap.org/edit#map=16/50.10354/-122.91448) |
| Harmony Horseshoes | Harmony | expert | [edit](https://www.openstreetmap.org/edit#map=16/50.06237/-122.93725) |
| Highest Level | Excelerator / Catskinner / Blackcomb Gondola - Upper | terrain park | [edit](https://www.openstreetmap.org/edit#map=16/50.10354/-122.91448) |
| Magic Castle | Excelerator / Catskinner / Blackcomb Gondola - Upper | easy | [edit](https://www.openstreetmap.org/edit#map=16/50.10354/-122.91448) |
| Magic Castle - Blue | Excelerator / Catskinner / Blackcomb Gondola - Upper | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/50.10354/-122.91448) |
| Magic Castle - Green | Excelerator / Catskinner / Blackcomb Gondola - Upper | easy | [edit](https://www.openstreetmap.org/edit#map=16/50.10354/-122.91448) |
| Mini Pipe | Excelerator / Catskinner / Blackcomb Gondola - Upper | terrain park | [edit](https://www.openstreetmap.org/edit#map=16/50.10354/-122.91448) |
| Piccolo Face | Symphony | expert | [edit](https://www.openstreetmap.org/edit#map=16/50.05297/-122.92900) |
| Rock & Roll - Lower | Crystal Ridge | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/50.11326/-122.89751) |
| Rock & Roll -Upper | Crystal Ridge | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/50.11326/-122.89751) |
| Sea to Sky Railway | Excelerator / Catskinner / Blackcomb Gondola - Upper | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/50.10354/-122.91448) |
| Secret Bassin | Glacier / Showcase T-bar | advanced | [edit](https://www.openstreetmap.org/edit#map=16/50.09889/-122.88648) |
| Slingshot Connector | Excelerator / Catskinner / Blackcomb Gondola - Upper | intermediate | [edit](https://www.openstreetmap.org/edit#map=16/50.10354/-122.91448) |
| Snowboard Carpet | Learning Areas | easy | [edit](https://www.openstreetmap.org/edit#map=16/50.09641/-122.94787) |
| Spankys Ladder | Glacier / Showcase T-bar | expert | [edit](https://www.openstreetmap.org/edit#map=16/50.09889/-122.88648) |
| Super Carpet | Learning Areas | easy | [edit](https://www.openstreetmap.org/edit#map=16/50.09641/-122.94787) |
| Sylvain | Glacier / Showcase T-bar | expert | [edit](https://www.openstreetmap.org/edit#map=16/50.09889/-122.88648) |
| T-Bar Bowl | Peak / T-bar | advanced | [edit](https://www.openstreetmap.org/edit#map=16/50.06368/-122.96522) |
| Tree Fort | Big Red / Garbanzo / Village Gondola - Upper | easy | [edit](https://www.openstreetmap.org/edit#map=16/50.07960/-122.95812) |
| West Cirque | Peak / T-bar | expert | [edit](https://www.openstreetmap.org/edit#map=16/50.06368/-122.96522) |

## Terrain parks (park_find.py)

| Park | Kind | Outcome | OpenStreetMap | Evidence |
|---|---|---|---|---|
| Chipmunk Park | park | placed | [48269891](https://www.openstreetmap.org/way/48269891), [1175782807](https://www.openstreetmap.org/way/1175782807), [1283617112](https://www.openstreetmap.org/way/1283617112) | the same name but for the park words, in the listed area |
| Blackcomb Terrain Park Intermediate Zone | park | placed | [39993422](https://www.openstreetmap.org/way/39993422) | its name says so |
| Blackcomb Terrain Park Expert Zone | park | placed | [39993423](https://www.openstreetmap.org/way/39993423) | its name says so |
| Nintendo Terrain Park | park | placed | [45884513](https://www.openstreetmap.org/way/45884513) | its name says so |
| Blackcomb Upper Halfpipe | pipe | placed | [1168800865](https://www.openstreetmap.org/way/1168800865), [1168800864](https://www.openstreetmap.org/way/1168800864) | its name says so |
| Whistler Beginner Terrain Park | park | placed | [1171004996](https://www.openstreetmap.org/way/1171004996), [1171004995](https://www.openstreetmap.org/way/1171004995) | its name says so |
| Bobcat Park | park | not placed | [edit](https://www.openstreetmap.org/edit#map=16/50.07565/-122.94039) | best guess Bobcat, way 48269900 (a run of the park's name; in the listed area; a park's length and pitch), 1 ahead of the next |
| Choker | park | not placed | [edit](https://www.openstreetmap.org/edit#map=16/50.09565/-122.90189) | 3 runs fit it equally well (in the listed area; not on the list as another trail; a park's length and pitch; starts at the park's lift) |
| Grey Line | park | not placed | [edit](https://www.openstreetmap.org/edit#map=16/50.09565/-122.90189) | 3 runs fit it equally well (in the listed area; not on the list as another trail; a park's length and pitch; starts at the park's lift) |
| Highest Level | park | not placed | [edit](https://www.openstreetmap.org/edit#map=16/50.09565/-122.90189) | 4 runs fit it equally well (in the listed area; not on the list as another trail; a park's length and pitch; starts at the park's lift) |
| Mini Pipe | pipe | not placed | [edit](https://www.openstreetmap.org/edit#map=16/50.10204/-122.91406) | no run of that name |

## Trees by elevation band

| Band, m | Area, km2 | Crowns | Stems | Per km2 |
|---|---:|---:|---:|---:|
| 600 | 10.95 | 0 | 291,645 | 26,629 |
| 700 | 6.19 | 0 | 229,357 | 37,028 |
| 800 | 6.73 | 0 | 271,834 | 40,379 |
| 900 | 6.8 | 0 | 289,919 | 42,665 |
| 1000 | 8.08 | 0 | 338,381 | 41,879 |
| 1100 | 7.54 | 0 | 295,470 | 39,186 |
| 1200 | 7.91 | 0 | 316,273 | 40,006 |
| 1300 | 8.75 | 0 | 365,175 | 41,741 |
| 1400 | 9.11 | 0 | 361,288 | 39,672 |
| 1500 | 10.0 | 0 | 359,277 | 35,940 |
| 1600 | 10.31 | 0 | 355,355 | 34,480 |
| 1700 | 9.83 | 0 | 293,369 | 29,837 |
| 1800 | 9.56 | 0 | 152,162 | 15,920 |
| 1900 | 7.8 | 0 | 65,431 | 8,387 |
| 2000 | 5.02 | 0 | 9,120 | 1,817 |
| 2100 | 5.07 | 0 | 991 | 196 |
| 2200 | 3.34 | 0 | 856 | 256 |
| 2300 | 1.47 | 0 | 1,101 | 751 |

## Compare spots: trees per hectare within 100 m

| Spot | Trees per ha |
|---|---:|
| base-of-blackcomb-gondola-lower | 22 |
| base-of-fitzsimmons-express | 24 |
| base-of-whistler-village-gondola-upper | 90 |
| phalanx-mountain | 61 |
| the-spearhead | 0 |
| top-of-7th-heaven-express | 0 |
| top-of-glacier-express | 0 |
| top-of-harmony-6-express-chairlift | 101 |
| top-of-peak-express | 0 |
| top-of-showcase-quad | 0 |

## Layers

| Layer | In meta | Files | MB | Modified |
|---|---|---:|---:|---|
| fine heights | yes | 552 | 120.8 | 2026-12-28 |
| mid heights | yes | 25 | 12.0 | 2026-12-28 |
| far heights | yes | 16 | 2.9 | 2026-12-28 |
| mask | yes | 144 | 4.3 | 2026-12-28 |
| AO | yes | 144 | 4.9 | 2026-12-28 |
| piste directions | yes | 144 | 0.8 | 2026-12-28 |
| moguls | yes | 144 | 0.7 | 2026-12-28 |
| afternoon bumps | yes | 36 | 0.1 | 2026-12-28 |
| cover | yes | 4 | 11.2 | 2026-12-28 |
| trees (crowns) | no | 0 | 0.0 |  |
| stands (stems) | yes | 142 | 13.7 | 2026-12-28 |
| far tree ring | yes | 321 | 19.4 | 2026-12-28 |
| shrubs | yes | 115 | 0.3 | 2026-12-28 |
| rocks | yes | 115 | 5.2 | 2026-12-28 |
