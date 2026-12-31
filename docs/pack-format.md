# Resort pack format v1

The pack format is the contract between this repo, which builds packs, and SnowboardAnywhere, which plays them
(EPIC-16). This spec lives with the producer (FEAT-239); the game's `docs/pack-format.md` points here. Paths are
this repo's, except those under `game/`, which are the game's. [Contract](#contract) lists the values both sides
must agree on, [formatVersion](#formatversion) the bump rule.

Published packs are releases `<slug>/v<N>` here, listed in `catalog.json`. A public mirror (FEAT-641, README >
Public mirror) holds the same packs in [drewkeriazes/releases](https://github.com/drewkeriazes/releases) as releases
`snowboardanywhere/packs/<slug>/v<N>`, and the catalog at `snowboardanywhere/catalog.json` on its `main`, each
`pack.url` pointing there and no `report`.

A pack is a static folder served over HTTP. Everything is in **local metres**: x east, y north, z up,
relative to `meta.origin` (a UTM easting/northing). The client never touches lat/lon.

```
pack/<slug>/
  meta.json
  fine/<tx>_<ty>.png        1 m heights, 512 x 512 samples per tile, resort area only
  coarse/<tx>_<ty>.png      4 m heights, 512 x 512 samples per tile, over the fine area (optional, FEAT-229)
  mid/<tx>_<ty>.png         16 m heights, 512 x 512 samples per tile, 40 km square
  far/<tx>_<ty>.png         128 m heights, 512 x 512 samples per tile, 262 km square
  mask/<tx>_<ty>.png        2 m RGBA surface classes, 512 x 512 per tile, resort area
  ao/<tx>_<ty>.png          2 m greyscale sky visibility (baked AO), same grid as mask (optional)
  dir/<tx>_<ty>.png         2 m greyscale piste direction (groomed run axis), same grid as mask (optional)
  cover/<level>.png         RGBA forest cover for the terrain at a distance, one image per level (optional)
  canopy.png                10 m greyscale canopy score over the pack bounds (optional, FEAT-331)
  winter-rock.png           10 m RGB: the rock that shows in winter round the resort, over the mid heights' 40 km (optional, FEAT-874)
  treeLines.json            the glade tree lines traced from the terrain (optional, FEAT-334)
  traffic/<tx>_<ty>.png     4 m RGB traffic map: where riders go, which way and how much, 256 x 256 per tile (optional, FEAT-379)
  afternoonBumps/<tx>_<ty>.png  4 m greyscale: where groomed runs bump up by the afternoon (optional, FEAT-843)
  trees/<tx>_<ty>.bin       tree instances per 1 km cell (the detected crowns)
  stands/<tx>_<ty>.png      stand density per 4 m cell, one RGB image per 1 km tree cell (optional, FEAT-074)
  farTrees/<tx>_<ty>.bin    the crowns on the ridges round the resort, outside the bounds (optional, BUG-081, FEAT-257)
  rocks/<tx>_<ty>.bin       rock instances per 1 km cell
  features.json             lifts, terminals, runs, buildings, boundary, roads, water, peaks, labels
  report.json, report.md    the DATA-022 scorecard from pipeline/pack_report.py (optional, not read by the game)
  attract/                  the main menu's shots, still and ghost takes (optional, FEAT-175: generated)
```

## Height tiles (Terrarium RGB)

Outside the US (FEAT-225) `fine` and `mid` come from Mapterhorn instead of 3DEP, at the zoom `resort.py plan` picked (about
0.8 m for z16 at 47 degrees); same encoding and grids.

8-bit RGB PNG, `h = (R * 256 + G + B / 256) - 32768` metres (1/256 m precision, same scheme as
Mapterhorn so the far ring can be re-encoded without loss). Pixel (0,0) is the **north-west**
corner (image row 0 = max y), so `y = tileMaxY - row * res`, `x = tileMinX + col * res`.
Tiles abut without overlap; a sampler reads the neighbour tile across an edge.

`meta.terrain.<set>` gives for each set: `res`, `tileSize` (512), `minX`, `minY` (lower-left of
tile (0,0) in local metres), `tilesX`, `tilesY`. Tile `<tx>_<ty>` covers
`x in [minX + tx*size, minX + (tx+1)*size)`, `y in [minY + ty*size, ...)` with `size = res*tileSize`.
Void samples are encoded as height -32768 (R=G=B=0) and must be treated as "no data".

`fine` is the snow surface, and on a groomed run the one of late season (FEAT-841, `pipeline/groom_ground.py`): where the mask
is groomed, ruts and small humps are smoothed out over about 4 m, filling up to 1.5 m and cutting up to 0.75 m, fading out with the
mask. Pitch, rolls, banks, bridges and halfpipes stay, and so does every cell off the groomed runs. The heights in
`features.json`, `trees/`, `stands/`, `shrubs/` and `rocks/` stand on the same surface.

`coarse` (FEAT-229, optional, `pipeline/coarse_set.py`) is a 4 m set over the fine set's area, with the fine
set's `minX`, `minY` (2 km tiles): each sample is the mean of the 4 x 4 fine samples it covers, void ones left out,
so its centre is at `minX + (i + 0.5) * 4` like any set's. The game's 4 and 8 m terrain chunks read it instead of
the 1 m tiles (only 1 and 2 m chunks and physics load `fine`); a pack without it behaves as before. Vail: 36 tiles,
14 MB, against 529 fine tiles, 143 MB. At the Vail start the 4 and 8 m chunks (about 350 m to 1.7 km out) then load
6 coarse tiles instead of 40 fine ones, and look the same. Add it to a built pack: `python pipeline/coarse_set.py packs/<slug>`.

## Mask tiles

RGBA PNG at 2 m. R = rock (0..255), G = scree/talus, B = groomed piste, A = canopy cover.
Snow is implicit: `snow = 1 - max(rock, scree)`. Alpha drives forest-floor darkening and
snow-depth reduction under trees.

B is each groomed run's corridor (its half width either side of the OSM line), off canopy, blurred over about
2 m. Beside a never-groomed run a corridor keeps only the cells nearer its own line (BUG-030), but always
the 7 m either side of its line (BUG-067, `moguls.GROOMED_CORE`), so a groomer crossing or running beside a
bump run stays smooth down its middle. A run with a lineup in `resorts/<slug>/parks.json` is a groomed run whatever the
reports say (they list parks without their grooming), and so is the ground 14 m either side of each feature, from 60 m above it
to 80 m below (BUG-304, `parks.lanes`).

R is rock the imagery saw (full weight on steep bare ground, half on grey rock on gentler slopes),
softened over about 2 m; it carries no slope-only term. The renderer adds rock on faces steeper than
about 45 degrees, on wind-scoured ridges and talus below cliffs, and thresholds the weights against
noise so rock shows as crisp patches (FEAT-020). Packs built before FEAT-020 put 0.3 to 0.6 rock on
every 30 to 40 degree slope and should be rebuilt.

## AO tiles (optional)

Greyscale PNG on the mask grid: sky visibility 0..255 from `pipeline/terrain_ao.py` (16 directions,
horizon angles up to 170 m measured above the cell's tangent plane, visibility `1 - sin(h)`).
Planar slopes and ridges are 255; gullies, couloirs, cirques and cliff feet are darker. Padding
outside the data is 255. The terrain uses it for chunks at 32 m or finer; packs without it render
with open sky everywhere.

## Piste direction tiles (optional)

Greyscale PNG on the mask grid from `pipeline/piste_dir.py` (DATA-002): the axis a groomer drives
along, so corduroy follows the run and not the raw fall line (a traversing cat track has ridges along
the track). Byte 0 = no direction; 1..255 = axis angle `(byte - 1) / 254 * 180` degrees from east
toward north, in [0, 180). The axis is undirected; the client picks the downhill sense from the
heights. Every cell takes the nearest groomed centre line's segment direction (doubled-angle field,
blurred 6 m across polyline kinks), kept where the mask is groomed or within 30 m of a groomed run.
Padding and everything else is 0. Packs built before DATA-002 lack it; add it without a rebuild with
`python pipeline/piste_dir.py packs/<slug>` (reads `features.json` and the mask tiles).
## Mogul tiles (optional, FEAT-059)

Greyscale PNG on the mask grid: mogul field strength 0..255 = 0..1 from `pipeline/mogul_turns.py` (read as
metres of amplitude before FEAT-147; the client now sizes the bumps from the slope, see below). FEAT-687: the
strength comes from the traffic map's own riders (stage 13), not from each run's `mogulScore` painted along its
corridor. Turns are laid along each rider's path every 4 to 7 m, counted per 4 m cell, blurred like the traffic
density and saturated like it (`1 - exp(-sqrt(c / c_ref))`, `c_ref` the 90th percentile of the ridden cells that
could bump), so the open snow riders use between and beside the run lines bumps too. That is times a slope window
(none below 15 degrees, full 20 to 35, none above 40), removed under canopy, on groomed corduroy, built-up ground
and rock (the canopy and buildings ramp it down over 6 m rather than cutting it), and inside each run's ridden
width times that run's term (`moguls.run_turn_term`: grooming reports times difficulty, so an ungroomed blue keeps
half a black's; none on greens, cat tracks and roads, terrain parks, and blues at a resort with no grooming
reports), which gives way to the open snow's over 9 m from 2 m past the width (BUG-065's fade). None in a lift's
queue (30 m round its bottom station, fading over 15 m). BUG-240: the riders follow run lines, so a run drawn as an
OSM area polygon (a bowl) with a term over 0 gets riders of its own (FEAT-842, `pipeline/bowl_riders.py`; the traffic
tiles don't show them). They come down from its top edge in waves that lean to each other's tracks, so a bowl has
strong lines, soft shoulders and smooth lanes. Its busiest lines read the 99th percentile of the riders' turn count (over
the cells that could bump and keep some), under the area's own term in place of the open snow's; its bumps come in
over the first 120 m and fade on a bare, wind-smoothed top. The larger of that and the riders' field is kept. On every
run, a rider makes no turns down a chute (steep ground in a strip under 24 m between rock or cliff, or along a run
named one) or a pitch too steep for bumps, nor in the runout below (fading over about 50 m), and the strength falls
with the share of turns not made. Padding outside the data is 0. The format is unchanged;
the synthetic pack keeps its hand-painted fields, which the game's golden traces ride.
The client turns the strength into bumps cut by rider lines down the fall line (`game/src/terrain/Moguls.ts`,
FEAT-147: 4 to 7 m apart along a line, about 0.55 m per unit strength at 16 degrees up to 1.38 m at 32 degrees
and steeper, each bump +-30%, at most 1.8 m; the pattern changes every 80 m) in both the physics height and
the near terrain mesh (chunks at 2 m or finer), and shades
the same field per pixel in the terrain shader on every chunk up to 16 m (BUG-062: the bump normal and a
relief colouring from the bump's own height and slope). Packs without the set have no bumps.

## Cover levels (optional, FEAT-153)

One RGBA PNG per level from `pipeline/cover.py`, each over its own rectangle (image row 0 = north):
R = forest, the share of the cell under closed canopy 0..255 = 0..1; G = canopy height of the forested
part, 0..255 = 0..`heightMax` m; B = rock / bare ground, the mask's rock weight (0.5 is where patches
start); A = 255 minus built-up (inverted so a decoder that premultiplies alpha keeps RGB). The `pack`
level is 4 m over the pack bounds: the 2 m mask's canopy, contrast-lifted as the shader lifts the
under-detected lidar canopy (0.08 to 0.45) and then box-averaged, with the pack's OSM runs burned in as
cleared strips (areas filled, lines at 0.6 of their corridor width; gladed runs keep their trees), the
mask's rock, and the mean tree height per 16 m from the tree instances. The forest is then weighted by
the pack's tree instances (BUG-069), so a sparse stand the lidar canopy reads as closed is not a dark patch
around its few trees. R, the forest seen from far off, is weighted by the share of the ground under the
detected crowns (averaged over 16 m, full weight from 0.05 up, a quarter of the 0.2 all drawn trees reach in timber;
BUG-120: before, it counted the generated stems in expectation; it does not change when the stem rule does, BUG-131). The level's optional `stands` image (greyscale, same
grid, `cover/pack-stands.png`) is the forest seen from near, where single trees show: only closed stands
keep it (the detected trees' crown share averaged over 10 m passes 0.05 to 0.14, and the stand is at least 40 m across:
smaller clumps are dropped, holes that size inside a stand filled; BUG-101: the generated stems do not count here,
the thresholds were tuned without them; a pack without lidar, FEAT-225, has no detected trees and reads its stems at a
quarter of their share, the part the detected crowns are of all drawn trees on Vail; it reads R from them the same way). The shader shows `stands` to 1.2 km and
R from 2.8 km, and (game BUG-120) `stands` as far as it draws the generated stems (2.5 km on High), R from 1.5 times that. With `"crowns": true` on the level the image is RGB and its G is where the drawn trees
stand: the share of each cell under their crowns, each tree weighted by its height over 12 m (FEAT-168; the
shader throws their shadows on the snow from it). A pack without tree instances keeps the canopy as is.

The `mid` (16 m over the mid height grid, 40 km) and `far` (100 m over the far ring's data, 200 km) levels
come from the land cover (DATA-019): ESA WorldCover 2021 classes and the ETH 2020 canopy height, read on a
4 x 4 (mid) or 3 x 3 (far) sub-grid per cell. R is the share of sub-samples that are WorldCover tree cover
(class 10) and at least 3 m tall in ETH; G the mean ETH height of those, averaged over about 3 cells; B the
bare / sparse share (class 60) times 0.6, since snow covers the gentler part; A from built-up (class 50).
The downhill pistes of every resort in view (`osm/pistes_wide.json`) are burned in as cleared sub-samples,
so Beaver Creek's and Copper's trails show. G, B and A are quantised (2.5 m, 1/8, 1/4) to keep the files
small. Without `raw/<slug>/landcover/` the build skips these two levels.

When a pack level exists, R of `mid` and `far` is calibrated to the lidar forest (BUG-081): a lookup on the
WorldCover share (blurred over 16 m) and how south-facing the cell is (from the level's own height set), fitted
per pack on the cells at least `blend` m inside the pack bounds (and the far tree ring's cells, below), then
stored in 1/32 steps. WorldCover calls a 10 m pixel tree cover from about 10% canopy; on a current Vail build
(stems counted, FEAT-074) it reads 0.75 where the lidar forest is 0.71, and 0.65 against 0.57 on south faces.
The share hands over to the pack level at its edge without a step. The build log prints the fit by aspect.

In a lidar far tree ring (`farTrees/`, below) R of `mid` and `far` comes from the lidar crowns instead of the land
cover (a ring generated without lidar, FEAT-257, keeps the land cover it was drawn from): the drawn crowns' share of each cell (the pack's and the ring's, averaged over 16 m) mapped onto the pack
level's R by the same kind of lookup, fitted where the pack's own crowns and its R overlap (so a ring crown counts
for the stems a pack stand would have), with G from the crowns' heights. It fades to the calibrated land cover
over `blend` m inside the ring's outer edge (`instances.farTreeBox`).

The terrain shader samples R per pixel from a mipmapped GPU texture past about 300 m, so a trail
narrower than a far chunk's vertex spacing still shows as a white cut; chunks coarser than 8 m take all
four channels per vertex (forest, rock, and the canopy lift past the instanced trees). Finer levels fade
in over `blend` metres inside their edges; outside every level the terrain keeps the procedural
treeline. Add it to a built pack without a rebuild: `python pipeline/cover.py <slug> <raw_dir> packs/<slug>`.

## Canopy grid (optional, FEAT-331)

`canopy.png` at the pack root (`pipeline/canopy.py`): how thick and tall the canopy over the rider is, for the game's
glade darkness (SnowboardAnywhere FEAT-330, SnowboardAnywhere#757). An 8-bit greyscale PNG, pixel value / 255 = the
canopy score 0..1, one pixel per `res` (10) m cell over the pack bounds, described by `meta.canopy`:

```
"canopy": { "res": 10, "minX": -5800.0, "minY": -5850.0, "w": 1160, "h": 1170, "file": "canopy.png" }
```

`minX`, `minY` are local metres, the frame of `cover.levels[]`; `w`, `h` are pixel counts, `ceil(bounds size / res)`.
Rows and columns run as the cover level images: row 0 is the north edge, column 0 the west edge, so pixel (col, row)
covers x `minX + col * res` .. `+ res` and y `minY + (h - 1 - row) * res` .. `+ res`; the grid's rectangle is
`[minX, minY, minX + w * res, minY + h * res]` (CoverSet's `rect`). A pixel's value is for its cell's centre; a reader
interpolates between centres. The key and the file are optional and additive (no `formatVersion` bump): a pack
without `canopy` has no canopy anywhere (score 0), and a game from before FEAT-330 ignores both.

The score, per cell, from the trees the game draws that are taller than 10 m: `v` = their crown area times their
height, summed, over the cell area (metres: the drawn crown cover times its mean height). The trees are the detected
crowns (`trees/`, at the radius the game draws them, as `cover.py`) and the stand's generated stems in expectation
(`stands/`, chance times crown area, each counted by the share of its 0.75 to 1 times stand height draw over 10 m), so a
pack without lidar (FEAT-225), whose trees are all stems, gets a grid too. `v` is blurred (Gaussian, 15 m) and mapped
linearly from 1.5 m (score 0) to 6 m (score 1), clamped. Both references are fixed physical amounts rather than the
pack's own maximum, so a score means the same forest in every pack (a per-pack maximum would stretch a resort of thin
stands to 1): 6 m is 40 % of the ground under the crowns of 15 m trees, a dense glade you can still ride between
(Vail's timber draws 0.4 to 0.75 cover at 18 to 25 m and saturates); 1.5 m is 10 % under 15 m crowns, about where
WorldCover starts calling a pixel tree cover, the scattered trees of a bowl or a run's edge, which reads as open.
On Vail 8 m instead put Steep and Deep at 0.71, and 5 m lifted the bowls' tree islands and the groomers' edges. Krummholz, young
stands and the snow ghosts at the treeline (under 10 m) make no canopy however dense they are.

Vail (2026-11-17, sampled along the OSM lines every 10 m, median and 90th percentile): Steep and Deep 0.96 / 1.00,
Riva Glade 0.49 / 1.00; Inner and Outer Mongolia Bowl 0.00 / 0.00, Sun Up Bowl 0.05 / 0.64 (its tree islands), China Bowl
to Two Elk 0.10 / 0.46; the groomers Born Free 0.00 / 0.04, Simba and Lodgepole 0.00 / 0.00, all groomed runs 0.00 / 0.50
(narrow trails through timber, Riva Ridge Lower, read their edges). 1160 x 1170 px, 0.45 MB. Add it to a built pack without a
rebuild: `python pipeline/canopy.py packs/<slug>` (`--at x,y ...` prints the score at local points).

## Winter rock (optional, FEAT-874)

`winter-rock.png` at the pack root (`pipeline/winter_rock.py`): which ground stays dark in winter on the mountains round
the resort, seen by the Sentinel-2 satellites on several clear late winter days. An RGB PNG described by `meta.winterRock`:

```
"winterRock": { "res": 10.0, "minX": -20000.0, "minY": -20000.0, "w": 4000, "h": 4000, "file": "winter-rock.png",
                "dates": ["2022-03-27", "2023-04-01", "2025-03-01", "2025-03-26"] }
```

The grid runs as `canopy.png`'s: row 0 is the north edge, `minX`, `minY` the lower-left corner in local metres.
R = the share of the cell that is rock or bare ground, 0..255 = 0..1 in 1/32 steps, already multiplied by G. G = known,
255 or 0: 0 where the terrain shaded the cell on all but one of the dates. A reader takes `R + (1 - G) * its own steepness rule`;
because R is premultiplied, that also holds between cells and at every mip. B is 0. Forest, and gentle ground below the
treeline that is green in summer, is a known 0. Ribs thinner than about 10 m do not show. The key and the file are
additive (no `formatVersion` bump): only a config with `winter_rock` gets them, and a game that does not know the key
ignores both. No game reads it yet. Vail: 1.6 MB. Add it to a built pack without a rebuild:
`python pipeline/winter_rock.py <slug> <raw_dir> packs/<slug>`.

## Tree lines (optional, FEAT-334)

`treeLines.json` at the pack root (`pipeline/tree_lines.py`): the worn lines riders cut down through the trees beside the
black and gladed runs, for the game's trenches, mogul lines, tracked snow, stems on the banks and glade trim
(SnowboardAnywhere FEAT-333, `game/src/pack/treeLines.ts`). The game loads them in place of its own plan from the runs
and fetches no tree cells for them (they are already clear of the detected trunks). On a pack with no
detected trunks (no lidar) the lines go round the lead stems of its stands instead (BUG-250, below). Described by `meta.treeLines`:

```
"treeLines": { "file": "treeLines.json", "lines": 2383, "km": 319.3,
               "checks": { "km": 319.3, "trunksInCorridor": 0, "rocksInCorridor": 0, "stalls": 169, "spacing": { "median": 10.7, "inBand": 0.4 },
                           "straightness": { "sinuosity30": 1.074, ... } } }
```

```
{ "version": 1, "step": 3.0, "lines": [ { "p": [x, y, halfWidth, strength, x, y, halfWidth, strength, ...], "v": [6.2, 6.4, ...], "open": 70.0 }, ... ] }
```

Each line is its points every `step` m in local metres, each with the corridor's half-width (m, 0.5 to about 2.2) and
strength (0..1: how worn, which sets the trench's depth and the mogul amplitude; 0 at a line's ends). `v` (FEAT-768,
optional) is the speed a rider carries at each point, m/s, one per point of `p`: never faster than the game's board
holds the line's turn there (below). Packs from before FEAT-768 leave it out, and a reader treats a `v` whose length
differs from the points as absent. It is additive: `version` stays 1, since both games drop a file of any other version
(Unity `BakedTreeLines.cs` `Parse`, TS `game/src/pack/Pack.ts`). `open` (optional) is
how many metres from the line's start the game's forest gate does not apply (an entrance leaving the cat track). `lines`
and `km` are for the log; `checks` is the build's own validation (`trunksInCorridor` and `rocksInCorridor` are 0 by construction; `stalls`
counts stretches flatter than 9 degrees for over 30 m; `spacing` is the distance from a line to its nearest neighbour,
median and share in 3 to 10 m; `speed`, FEAT-768: `overShare`, the share of the length where a point's `v` is over the
board's limit for its turn, 0 by construction, with `overShareMax` and `linesOver`, the `median` and `p90` speed, `cut`,
the share the export lowered below the speed the ride carried, and `wide`, the share of the ride turned wider than
planned because it was too fast), which the game does not read. `pack_report.py` copies `speed` into the report's
numbers as `treeLineSpeed`. FEAT-690: the build then reads the lines as the game
does and fails on a broken rule (`pipeline/tree_line_rules.py`, also `python pipeline/tree_line_rules.py packs/<slug>`
on any built pack): no detected trunk in a corridor or in a trench wall, no solid rock in a corridor (BUG-331), and a resort's own spots in
`resorts/<slug>/tree-line-rules.json` (Vail: Steep and Deep's 3 or 4 bobsled runs, its drop-ins from the cat track,
the trees14 powder spot off the lines). The key and the file are optional and additive (no
`formatVersion` bump): a pack without them gets the game's plan from the runs, and a game from before FEAT-334 ignores both.

How they are traced, per run that gets lines (gladed, or advanced, expert, freeride, extreme), on a 2 m grid over the
run's box plus 160 m: a cost field from the fine heights (smoothed over 3 m for the fall line) and the detected trunks
(closer than 1.7 m is impassable, out to 4 m costs more), where a step costs its length times its angle off the fall
line, times more on the flat (under 9 degrees) and near a run's edge, plus a cost per metre climbed; the runs are walls
(a gladed run is trees) except the exits, the run's last 80 m and any run lower than its foot. One backward Dijkstra from
the exits, then riders: seeds 28 m apart beside a tree run (45 m beside an advanced one), 12 to 130 m off it on both sides
over its upper 85 %, where riders are (FEAT-606: each candidate kept with a chance from 0.15 to 1 by how busy the run is
on its side, 0 to 18 m off its centreline, in a rough traffic map ridden with no tree lines, `traffic.Rough`, written
nowhere; a run that map never passes keeps them all), plus three entrances across a tree run's top edge. Highest first, each rider (FEAT-378) rides the
field's route out (where the cheapest way out goes 24 m ahead) in linked turns of 4 to 8 m radius (tighter where the
detected trunks are dense) and controls its speed by how far across the hill each turn finishes: 16 degrees off at a
10 degree pitch, 24 at 15, 50 at 25, 70 at 35 (no source gives these; they are the tuning, `FINISH_DEG`), held 9 m on
the gentle down to 1.5 m on the steep, so it runs nearly straight with gentle wiggles on gentle ground and cuts well
across on the steep. It plans each turn 24 m ahead through the gaps between the trunks (the usual turn, a shorter,
harder or tighter one, the same way again, a quick dodge, each costed by how close it passes a trunk); on the steep it
sometimes shoots a clear gap straight for 6 to 14 m then finishes hard, before a flat it points it, now and then (more in
tight trees, and where no turn gets through) it traverses across or slightly up the hill to the next opening, and it
never climbs more than 0.8 m. In the trees (within 12 m of a detected trunk) no lane runs straight (within 1.5 m of
its chord) past 40 m at a 10 degree pitch down to 18 m at 30 (each rider its own +-25 %; a run-up to a flat excepted):
a weave breaks it, round a trunk 4 to 16 m ahead within 4 m of the path (the biggest crown first): out round one side
and back across below it (an S), or on down that side (one turn), on the side whose swings stay nearest the fall line
(the downhill side where the lane runs across the slope; the other way from the last weave only breaks a tie; v3), or
now and then a gentler S with no trunk. A quarter of the weaves round a trunk dead ahead send a second rider round its
other side, rejoining below (a fork), but only where both ways stay within 60 degrees of the fall line and get through. The line keeps a conifer's (spruce, fir, Douglas-fir, hemlock) crown radius from its trunk, out of the tree well
(FEAT-378 v2). It joins a line already ridden when it comes within 2 m of it (never onto a point above it) (8 m on the flat, where
nobody breaks trail), so lines merge in gullies and funnel at the runouts, and a line's strength grows with the riders
on it (0.6 for one, 1 from four). FEAT-768: each rider carries a speed (`pipeline/line_speed.py`, the Unity game's
board on chop, the tracked snow of a worn line): it starts at 5 m/s, gains it on the pitch less the snow's drag (0.18 +
0.003 v m/s^2) and the air's (0.0055 v^2), never drops under 3 m/s (the game pushes on the flat below that), and
checks it (half a brake swing, 0.58 g n_z) whenever it is over 90 % of what the turn it is in, or the next one, allows.
No turn is tighter than the board holds at that speed: v^2 / (1.13 g n_z), the game's carve limit on chop
(`EdgeModel.Balance`: an edge cap of 58.5 degrees, a lean of 51.5, chop's turn 0.9), against 1.73 g for the full 60
degree edge on firm snow; a turn too tight even at 3 m/s is not ridden. Then each line is resampled every 3 m, lightly smoothed, its turns held to a 4 m
radius (the tightest the game's trench draws: past a full corridor's rim, 3.3 m), its speeds made to fit the line as
written (capped at its curvature's limit, braked into each cut at the check's 0.58 g, regaining no faster than the pitch
gives), squeezed past any trunk nearer than
its rim (half-width plus 1.1 m) and broken for a step where even 0.5 m does not pass, and left out more than 30 m from
any trunk (no forest). `checks.straightness` (a log) has the path over chord over 30 and 90 m, the drift off the chord
over 60 m (medians) and the share within 15 degrees of the fall line by pitch band; `python pipeline/tree_lines.py
packs/<slug> --straightness <run name>` reports them round one run. Vail (2026-11-24, v3): 2,236 lines, 311 km, 2.9 MB, about
120 s, 2.0 weaves per km, 15 % of the weaves' length over 60 degrees off the fall line; round Steep and Deep path over
chord 1.05 over 30 m (1.004 before FEAT-378), drift 5.2 m over 60 m (2.8), 27 % of the line within 15 degrees of the fall
line on 25 to 35 degree ground (62 %), and each line's longest straight in the trees on ground under 15 degrees 24 m
median (43 m before), 41 m p90 (84 m).
`checks.straightness` also has `straightInTrees` (each line's longest straight in the trees by pitch band, median) and
`sTurnsPerKm` and `weaveOffFall` (the share of the weaves' length over 60 degrees off the fall line); the report is
`pipeline/straightness.py`. A measure with nothing to measure is `null`: `sinuosity90` or `drift60` when no line is that
long (Aspen Snowmass, whose lines are cut short by its sparse trunks), a band nobody rode, and `straightInTrees` as a
whole when no line is in the trees.

**Rocks** (BUG-331, `pipeline/tree_line_rocks.py`). The lines go round the rocks the games make solid as they do a trunk: an
outcrop or boulder over 0.9 m, and talus of that size on ground over 38 degrees (on gentler ground it lies under the snow).
A rock counts as the disc its showing part fills, 0.5 (outcrop), 0.25 (boulder) or 0.6 (talus) of its size down the fall line
from its record, with a radius of 1.0, 0.5 or 0.6 of its size. Where the rocks stand too close to pass, there is no line. Rocks are
not forest: only trees decide where lines are kept. A pack built before this has lines over rocks, and fails the rule when
checked by hand.

**With no lidar** (BUG-250: Whistler Blackcomb, Mont Tremblant, Chamonix) a pack has no detected trunk, and every tree is a
stem the game grows from `stands/`. `pipeline/stand_stems.py` grows the same stems with the game's own hash, and the lines
take the lead ones as their trunks: the tallest in a 14 m window, about as many to the hectare as the detected trunks beside
Vail's lines. The game moves the other stems out of a line's trench (`placeStem`), as it does on a lidar pack; the corridor
keeps 0.2 m more room from a lead stem, so the game leaves those where they are. The gate and the trunk rules read the lead
stems ("no lead stem in a corridor"). An entrance keeps its `open` start there only where it leads into the trees. A pack
with no tree of either kind gets no lines.
Add them to a built pack without a rebuild: `python pipeline/tree_lines.py packs/<slug>` (`--only <run name>` for one run).

## Traffic map (optional, FEAT-379)

`traffic/<tx>_<ty>.png` (`pipeline/traffic.py`): where riders go, which way and how much, for the game's old tracks
(SnowboardAnywhere FEAT-380), so they run along a cat track instead of across it, follow the runs and feed into the tree
lines. Described by `meta.traffic`, the shape of `meta.dir` on the mask's tile grid at its own resolution:

```
"traffic": { "res": 4.0, "tileSize": 256, "minX": -5800.0, "minY": -5850.0, "tilesX": 12, "tilesY": 12 }
```

`minX`, `minY` are the mask's, and a 256 px tile at 4 m covers the same 1024 m as a mask tile's 512 px at 2 m, so tile
`<tx>_<ty>` is the mask tile of the same name. Pixel (0,0) is the tile's north-west corner, as in every tile set; tiles
past the bounds are padding. RGB, no alpha (a canvas decode premultiplies alpha, BUG-087):

- R, G: the mean travel direction as a vector, x east and y north, each byte `(v * 0.5 + 0.5) * 255`. Its length is the
  coherence: 1 = every rider goes the same way (a cat track), short = directions spread (an open bowl, riders turning),
  0 = no preferred direction. A reader interpolates the vector (angles would not interpolate safely).
- B: traffic density 0..255, 0 = nobody rides there (R = G = 128 there). `255 * (1 - exp(-sqrt(c / c_ref)))`, `c` the
  blurred rider steps per cell and `c_ref` the pack's 90th percentile of its ridden cells, so the busiest runs saturate
  and the square root lifts the quiet ones.

The key and the tiles are optional and additive (no `formatVersion` bump): a pack without `meta.traffic` gets the
game's fallback (tracks along `dir` on groomed snow, the fall line elsewhere), and a game from before FEAT-380 ignores both.

How it is made, on the 4 m grid: riders are released at every lift's top in proportion to its capacity (by lift type
where OSM has none), shared between the runs that start within 150 m (each first heads for the start it picked: the lift
exit; past the bounds, it starts where the run comes in), plus 3 at every run's top. Each 4 m step a rider steers for a point 10 m down the nearest run's line at its own
lateral lane: on a groomer a Gaussian lane of 0.42 times the ridden half-width (measured on the mask, from the line to the
edge of the corduroy, and centred on the corduroy rather than the OSM line), on a cat track one of three lanes (a
stretch whose line drops less than 0.45 of the ground's slope and under 14 %, or under 6 %, over 40 m) moved to the
inside of bends, off-piste 0.7 times the open width (to the canopy), fanning out over 120 m from the entry and narrowing
over the last 150 m to the exit. So riders merge where runs join and funnel where a run narrows. Off-piste riders also
lean to the fall line, riders in an outer lane are drawn onto a baked tree line near them, and riders off the network
follow the fall line. Within 100 m of a lift's bottom station a rider that takes it (55 %; always the lowest quarter of
the lifts and where no run goes on) is drawn in and stops there. Every step deposits the travel direction swung by the
rider's turns (45 degrees either way on a groomer, 50 off-piste, 10 on a cat track) and the tree lines in
`treeLines.json` add their own (3 riders at strength 1, downhill whichever way the file lists them); density and
direction are blurred with a 5 m Gaussian, so density falls off smoothly. Pure: the same pack gives the same map.

Vail (2026-11-24, sampled along the lines every 8 m, 10th / 50th / 90th percentile): density on the groomers 0.33 / 0.65
/ 0.85 (Ramshorn 0.73 / 0.83 / 0.90), the cat tracks (Sleepytime Road, Post Road, Timberline Catwalk, Silk Road,
Lionshead Catwalk) 0.28 / 0.61 / 0.80, Steep and Deep 0.40 / 0.44 / 0.57, the tree lines 0.23 / 0.27 / 0.42; median
coherence 0.97 on those cat tracks, 0.99 on the tree lines, 0.84 on the groomers and 0.80 on Steep and Deep. 10,040 riders
over 348 runs (108 km of groomer line, 64 km of cat track, 87 km off-piste), 2.6 MB in 144 tiles against a 291 MB pack
(0.9 %), 10 to 14 s on Drew's PC (other builds running). Add it to a built pack
without a rebuild: `python pipeline/traffic.py packs/<slug>` (`--view x0,y0,x1,y1 out.png` draws it over the hillshade).

Below, from `--view` on that Vail build: density as colour (blue, orange, red) over the hillshade, a tick from a dot the
way riders go as long as the coherence, the run lines white.

![Cat track lanes](images/feat-379-cat-track.png)

The cat track below Steep and Deep's start (x 1540 to 1900, y -4140 to -3960): riders along the track in lanes, cutting the inside of the bend.

![Busy groomer](images/feat-379-ramshorn.png)

A busy groomer, Ramshorn (x -1750 to -1250, y 800 to 1650): a broad peak across each run, merging at junctions and funnelling into the narrow stretch.

![Steep and Deep](images/feat-379-steep-and-deep.png)

Steep and Deep (x 1500 to 1950, y -4100 to -3100): the run between its tree lines, Cloud 9 on the right, the cat track along the bottom.

## Afternoon bumps (optional, FEAT-843)

`afternoonBumps/<tx>_<ty>.png` (`pipeline/afternoon_bumps.py`): where a groomed run would bump up through the day and how
strongly. Drew's pick: smooth corduroy in the morning, soft bumps on the busiest steep parts by the afternoon, reset
overnight. The pack says where; the game decides how big and when (SnowboardAnywhere_Unity#840). `moguls` holds the bumps
that are always there, and stays 0 on corduroy.

Greyscale PNG, 0..255 = strength 0..1, 512 x 512 px at 4 m from the mask's south-west corner, 0 in the padding:

```
"afternoonBumps": { "res": 4.0, "tileSize": 512, "minX": -5800.0, "minY": -5850.0, "tilesX": 6, "tilesY": 6 }
```

Strength is how busy the ground is (the traffic map's density, none at 0.45, full at 0.85) times the moguls' slope window
(none below 15 degrees, full 20 to 35) times the mask's groomed channel. It is 0:

- on greens and runs with no difficulty, other piste types, and roads, catwalks and terrain parks by name;
- on a cat track, by its line (Traffic map, above, says how), and off the runs' ridden width;
- within 7 m of a green's own line where a harder run crosses it or runs beside it, fading in over 9 m; a tagged park or
  a Nordic trail keeps its whole corridor;
- in a lift's queue (30 m round its bottom station, fading over 15 m);
- in every park and halfpipe of `features.json` `parks`, fading in over 9 m. A park laid out on an ordinary run (3 Kings)
  is known only after the build, so the content stage does this one. A park taken out of a layout gets its bumps back at the
  next build.

The key and the tiles are optional and additive (no `formatVersion` bump): a pack without them rides as today, and a game
that does not know them ignores both. A resort with nothing to bump has neither. Pure: the same pack gives the same layer.
Add it to a built pack without a rebuild: `python pipeline/afternoon_bumps.py packs/<slug>`.

Vail v18: 42 ha over 0.05 and 14 ha over 0.5, most on The Slot, Genghis Kahn and Showboat; Breckenridge v12: 23 and 6 ha,
most on Bliss, Imperial Ridge and Crystal. 62 and 38 KB. Below, Vail's back bowls (pale = groomed, run lines by
difficulty):

![Afternoon bumps on Vail's back bowls](images/feat-843-vail-back-bowls.jpg)

## Instances

`trees/<tx>_<ty>.bin`: little-endian Float32 records of 6:
`x, y, z, height, crownRadius, species`. Packs with `meta.treeSpecies` 3 (FEAT-233) use ids 0 to 9, with
`treeSpecies` 2 (DATA-020) ids 0 to 7; older packs have no `treeSpecies` and only ids 0 to 2, where 0 is any conifer.
A client that doesn't know an id draws it as species 0 (spruce), so a game from before FEAT-233 loads a `treeSpecies` 3
pack and draws its hardwoods and hemlocks as spruce (see [formatVersion](#formatversion)).

| id | species | assigned (`pipeline/species.py`) | crown radius |
|---|---|---|---|
| 0 | Engelmann spruce | spruce-fir LANDFIRE classes and the conifer share of other classes; about 60 % of spruce-fir above 3,200 m | 0.13 h |
| 1 | aspen | aspen classes (85 %, aspen-mixed 50 %), or a NAIP bright-green crown (50 %), below 3,300 m | 0.20 h |
| 2 | krummholz | lidar height 1 to 4 m above 3,450 m or in an alpine class | 0.50 h |
| 3 | subalpine fir | the rest of spruce-fir: 50 % below 3,200 m, 40 % above, more on north and east aspects and near streams | 0.10 h |
| 4 | lodgepole pine | lodgepole (and ponderosa) classes, 85 %; without LANDFIRE, the lower slopes below 3,250 m | 0.09 h |
| 5 | Douglas-fir | Douglas-fir and montane mixed conifer classes below about 3,200 m | 0.17 h |
| 6 | limber pine | the trees under 12 m in limber-bristlecone and pinyon-juniper classes (BUG-129: a taller one is spruce or fir); half the short (< 10 m) trees on exposed crests above 3,200 m | 0.35 h |
| 7 | snag | standing dead: CHM peak over 6 m with NAIP NDVI under 0.15 inside forest, never on a groomed run (BUG-292), at most 3 % of trees | 0.05 h |
| 8 | bare hardwood | FEAT-233: eastern broadleaf classes (oak, beech-maple, ruderal, floodplain and swamp forest), the class's `hardwood` share (88 % in beech-maple to 96 % in dry oak), less on cool north and east aspects and near water; the broadleaf share of eastern spruce-fir-hardwood and oak-pine classes; in the east the no-LANDFIRE and no-group fallback below the boreal line | 0.28 h |
| 9 | eastern hemlock | FEAT-233: the rest of an eastern hardwood or hemlock class (hemlock-hardwood 60 %), up to 1.5 times more on north and east aspects and near water; 12 % of the eastern fallback on flat dry ground | 0.17 h |

The spruce / fir, group and crest draws are hashes of the tree position, so a rebuild gives each tree the same species.

**Crown widths** (FEAT-298, `pipeline/widths.py`; packs with `instances.crownWidths`): field 4 is the crown radius the
game draws (m), for every record in `trees/` and `farTrees/`, and the game keeps it within 0.5 to 3 times the species'
drawn radius (`crownRadius`). Without the block, field 4 is the `CROWN_K` formula above and the game draws the species'
radius nudged 0.85 to 1.25 toward it. Spruce, subalpine fir, Douglas-fir and hemlock widen with openness: the
neighbours' crown cover within 10 m at the species radii (the detected crowns and the stems in expectation), from fully
open at 0.1 to closed at 0.5, moves the crown radius from the species' own toward `open` (0.16 x height, the lidar's
open-grown conifers; `docs/research/crown-widths.md`), then times the resort's hand multipliers and a per-tree draw of
1 - `jitter` .. 1 + `jitter` (a position hash, salt 29). Lodgepole, aspen and the other high-crown forms keep the
species radius (times the multipliers). The stems (Stands, below) are then thinned per 24 m block so the block's crown
area stays what it was at the species radii: widening redistributes the canopy instead of adding to it. A block with
no stems keeps its wider crowns. On a pack with stands, past the stems' reach the game grows each pack crown's area
by 1 + S / D of its 100 m block (S the stand image's stems' crown area there in expectation, D the detected crowns' at
their drawn radii; at most 3 times linear), scaled by the Forest setting, so the widths reach it through D. Only the
far tree ring, which has no stands, grows by one factor, `STEM_GROW / sqrt(crownArea)` linear at full Forest, so its
widening crowns (`far_trees.py`) take the pack's mean crown area (`crownArea`) instead of their own neighbours'.
`cover.py` keeps its tests (closed stands, the far forest share, the ring's fit) on the species radii they were tuned
on, and its shadow raster on the drawn widths. The build logs the drawn crown cover
against the lidar canopy share (3 m or taller) in 250 m, 600 m and 1.5 km discs round the config's
`crown_cover_spots`, with a warning over 10 %. A config turns it off with `"crown_widths": false`, and sets the
multipliers with `"crown_widths": {"k": 1.1, "species": {"fir": 1.2}}`. A pack without lidar (no detected crowns)
has no widths.

| meta `instances.crownWidths` field | |
|---|---|
| `open` | the open-grown crown radius / height a widening species moves toward (0.16) |
| `cover` | the neighbours' crown cover at which a tree is fully open, and fully closed (`[0.1, 0.5]`) |
| `jitter` | a widened tree's own draw: 1 - jitter .. 1 + jitter (0.35) |
| `widen` | the species ids that widen (`[0, 3, 5, 9]`) |
| `k` | the hand multipliers per species id, already in the widths (the game's clump impostors use them) |
| `crownArea` | the detected crowns' drawn area over their area at the species radii, pack-wide |

**Regions** (FEAT-233, `species.region_for`): a pack centred east of 100 W is in the east. There the eastern LANDFIRE
classes (told apart by the region in their name: North-Central, Northeastern, Appalachian, Laurentian, Acadian,
Eastern, Northern & Central, ...) map to the hardwood, hemlock, spruce-fir (red spruce, balsam fir) or pine
(lodgepole stands in) groups, there is no aspen (NAIP's bright leaf-on canopy is the hardwoods), and wherever nothing
names the stand (no LANDFIRE, a class with no group, the far tree ring) trees are bare hardwood with hemlock below the
boreal line and spruce and fir above it (1,650 m at 35 N to 850 m at 44 N, blended over 150 m). West of 100 W the
Colorado rules above are unchanged. The build logs the region, the LANDFIRE forest under the pack by group, the share
of it in classes the rules don't name (pack_report.py line 4 warns over 20 %), and the species per group.

Since FEAT-074 the trees are the lidar's detected crowns (local maxima of the canopy height, which leaves out stray
returns in empty air since BUG-292) and the snags; the stems
between them are the stand density below, generated by the client. A pack built without lidar (FEAT-225, Silver and
Bronze trees: the ETH 10 m canopy height on WorldCover tree cover) has no crowns, `treeCount` 0 and `treeCells` []:
every tree is a stand stem, and the stand height is 0.85 of the ETH height. Older packs also hold synthetic fill trees (a
share of the canopy cells without a crown nearby).

## Far tree ring (optional, BUG-081)

`farTrees/<tx>_<ty>.bin` (`pipeline/far_trees.py`): the crowns on the ridges round the resort, found the way the
pack's are (local maxima of a 2 m canopy height model from the same 3DEP lidar, the tallest return round each
peak) in the ring `lidar.far.pad_m` past the resort box, and only outside the pack bounds. Same record and grid
as `trees/`, but the cells run `instances.treeRing` cells past the grid on every side, so `tx`, `ty` may be
negative or reach `cellsX` / `cellsY` and over; a grid edge cell can have both files. No NAIP or LANDFIRE out
there: canopy is lidar height over 2.5 m off cliffs (45 degrees), no snags, and species from `species.py`'s
no-LANDFIRE rules for the pack's region (FEAT-233: bare hardwood and hemlock in the east). Ground heights follow the lidar ground where it has returns and the `mid` height set elsewhere.

Without lidar (Silver and Bronze, FEAT-257) the ring is generated on what the stands are built from, the ETH
10 m canopy height on WorldCover tree cover, 5 km past the resort box: 4,000 crowns per km2 of canopy (3 m or
taller, off cliffs over 45 degrees) on a jittered grid, each 0.95 of the canopy height, plus or minus 20 %, on the
`mid` heights, and species by the same rules. The lidar rings hold 3,200 (Boston Mills) to 5,000 (Breckenridge)
crowns per km2 under closed canopy, at 0.93 to 0.98 of the ETH height. Same records; `farTreeSource` says so.

| meta `instances` field | |
|---|---|
| `treeRing` | ring cells past the grid on each side |
| `farTreeCells` | the `farTrees/` cells that have a file, `"tx_ty"` |
| `farTreeCount` | crowns in all of them |
| `farTreeBox` | the ring's outer edge, `[minX, minY, maxX, maxY]` local metres |
| `farTreeSource` | `"eth"`: generated on the ETH canopy height, not lidar (FEAT-257); absent for the lidar ring. The game does not read it |

Vail (5 km ring, 2026-11-11): 1.31 M crowns in 363 cells, 31 MB, from 1,485 more lidar nodes (1.9 GB raw).
Atzmannig (Bronze, generated, 2026-11-16): 0.33 M crowns in 176 cells, 8 MB, 54 % of the ring box canopy.

## Stands (optional, FEAT-074)

`stands/<tx>_<ty>.png` (`pipeline/stands.py`): per 1 km tree cell, an RGB PNG `size` (250) wide and `2 * size`
tall, row 0 = north, one pixel per 4 m cell. RGB only, because a decoder that premultiplies alpha would zero the
colour where alpha is 0.

| rows | R | G | B |
|---|---|---|---|
| 0 .. size-1 | chance of one stem in the 4 m cell, 0..255 = 0..1 | stand height, `hStep` (0.25) m per step | species id 0..9 |
| size .. 2*size-1 | ground height high byte | low byte | width factor x 100 (FEAT-298, packs with `crownWidths`; 0 = 1) |

Ground height = `(R * 256 + G) / zScale + zBase` m, stored where a stem can stand and one cell round it (0 = none).
`zBase` is the pack's lowest ground and `zScale` 32, so a pack spans at most 2,048 m of relief.

The chance is the stems a closed stand needs (`K_CLOSE` crown area per m2 of canopy: canopy share / (pi r^2),
r = the species' crown ratio times the stand height), less the detected crowns within about 6 m: this rule, from the
canopy mask, is what a pack without lidar and the synthetic pack use. A pack with lidar (BUG-131) fills to the lidar's
own canopy share instead (`stands.lidar_share`: canopy 3 m or taller on the 2 m grid, eroded by one cell to undo the
build's gap closing; 0.181 and 0.257 within 250 m and 600 m of Vail's Back Bowls sign against 0.178 and 0.258 measured on
the raw lidar): the stems owe each cell the share round it (8 m) less the detected crowns' drawn disc area, a cell holds
one stem at most, and what a full cell cannot hold is passed to the stand's cells within about 40 m
(`stands.stem_chance_to_share`). So the drawn crown cover, detected crowns plus stems, is the lidar's canopy: on Vail
99% and 96% of it within 250 m and 600 m of the sign, where FEAT-074's mask rule over-filled sparse stands (the mask reads
them about half again too dense) and BUG-120's cut of the stems to closed stands left 58% and 68%. `meta.vegetation.canopy`
records the pack's lidar share, the drawn cover over it and its 10th / 50th / 90th percentile per 1 km cell; the build
warns outside 90 to 105%. Closed stands of narrow trees sit under their share (a cell is full at one stem). Stems stand only
on canopy, off truly open LANDFIRE classes, groomed runs, built-up ground, cliffs and lift lines. Stand height is
the tallest lidar return in the 4 m cell, LANDFIRE EVH (DATA-010) where the lidar reads under 4 m, at least 3 m.
Species come from the same rules as the trees (`species.assign_species`) at the cell centre.

The client keeps a stem where `hash(cell centre) < chance x density` (the Forest setting), jitters it within 90 %
of the cell, draws it 0.75 to 1 times the stand height with the species' own crown (FEAT-298: times the cell's width
factor and, for a widening species, the stem's own draw, a hash of its position; the chance counts that draw in
expectation, `1 + jitter^2 / 3` on the area), and reads the ground height bilinearly. So a cell gives the same stems every time, and a lower density is a subset of a higher one. The cover
(`cover.py`) counts the stems in expectation (chance x crown area) for the shadow raster.

`shrubs/<tx>_<ty>.bin` (DATA-020, optional): Float32 records of 6: `x, y, z, height, radius, kind` with
kind 0 = willow (clumps of 3 to 8 stems, 1 to 3 m, within 25 m of an OSM stream on a valley bottom or in a riparian class),
1 = juniper (0.3 to 1 m mats in spruce-fir gaps and on open south crests), 2 = sagebrush (0.5 to 1.2 m, sagebrush classes),
3 = young conifer (1 to 4 m spruce or fir at forest edges and in canopy gaps, about 15 per hectare of edge),
4 = Gambel oak (1 to 3 m, Gambel oak shrubland classes). Density follows NAIP NDVI where there is no canopy, at most 200 per hectare.
The build writes `debug/species.png` into the pack: the most common species per 10 m (left; colours in
`species.SPECIES_RGB`) next to the LANDFIRE tree group (right), for a visual check.

`rocks/<tx>_<ty>.bin`: Float32 records of 6: `x, y, z, size, yaw, type` with type 0 = outcrop,
1 = boulder, 2 = talus clump.

Cell size is `meta.instances.cellSize` (1000 m), origin `meta.instances.minX/minY`. `treeCells`, `rockCells` and `shrubCells` list the cells that have a file (`"cx_cy"`); the client only requests those. Packs built before BUG-036 lack the lists and the client requests every cell in range; add them without a rebuild with `python pipeline/packwriter.py packs/<slug>`.

`packs/index.json` (`{"packs": ["synth", "vail"], "names": {"synth": "Test mountain (synthetic)", "vail": "Vail"}}`) lists every pack folder with a `meta.json`, and each pack's `meta.json` `name` (FEAT-175). `write_meta` rewrites it after each build, and `get_pack.mjs` after each install; the menu reads it instead of probing each resort's `meta.json`, and lists every pack in it under that name, so a new resort needs no entry in the game (FEAT-243: its `game/src/resorts.ts` keeps no list of resorts).

## Main menu (optional, FEAT-175)

`attract/` holds a resort's main menu content when the game has no hand-made one: `pipeline/gen_content.py` writes
`shots.json` (a list of the game's `AttractShot`, `game/src/world/AttractShots.ts`: id, x, y in pack metres, h heading
in degrees clockwise from grid north, pitch, vertical fov, eye height over the snow, place, region, elev, the drift
dolly / pan / period and conditions; the menu uses the first) and `index.json`, the resort's entry of the game's attract
manifest: `{"shots": true, "generated": true, "stills": [<shot id>], "ghosts": [<take file>], "looks": {<shot id>:
{"code", "pack": <meta.build>}}, "shotGhosts": {<shot id>: [<take file>]}}`. The game's `tools/auto_attract.mjs` adds
the still `<shot id>.jpg` (1920 x 1080, shown only while `looks.<id>.pack` is the pack's `build`) and the ghost takes
`<shot id>-start-run[-v<n>]-<i>.json` (the game's `AttractTake`: replay samples at 20 Hz). `meta.attract`
(`{"generated": true}`) tells the game the folder is there, so a pack without it requests nothing. A game whose own
`game/public/attract/index.json` lists the resort uses that instead. An `index.json` without `generated` is hand-made
content and `gen_content.py` leaves it alone. FEAT-243: `pipeline/pack_content.py` copies a resort's hand-made menu
from `resorts/<slug>/attract/` (the same layout, only the files its `index.json` lists) over a generated one, marks the
copied `index.json` `"hand": true` and sets `meta.attract` to `{"generated": false}`. FEAT-605: Vail's ghost takes
and shot live there (52 takes and `shots.json`, about 8.4 MB of JSON, 2.5 MB zipped), copied from the TS game's
`game/public/attract/vail/` without its TS still, so a Vail pack carries the menu the Unity game reads after its
own `StreamingAssets/attract/` (`AttractEntry.find`); `publish_pack.py` refuses a pack that lacks a menu its resort
folder has (`pack_content.missing`). Optional and ignored by an older game: no format bump.

Stills per engine (FEAT-425, optional, no format bump): the shots, the ghost takes and `shotGhosts` are one set for
every game, but each game renders its own still. The TS game's stay as above, `attract/<shot>.jpg` in the top-level
`stills` and `looks`, so TS packs are unchanged. Any other game in `contract/consumers.json` (today `unity`) has its
layer under `"engines": {"unity": {"stills": [<shot id>], "looks": {<shot id>: {"code", "pack": <meta.build>, "taken", "shot"}}}}`
and its jpgs in `attract/unity/<shot>.jpg` (`pipeline/attract_engines.py`). `taken` is when it was
shot (UTC, `2026-12-28T12:00:00Z`): the Unity game shows the newer of the pack's picture and its own. `shot` is what it
shows (`x`, `y`, `h`, `pitch`, `fov`, `eye`, `conditions`): such a still is shown and kept on any build while the pack's
shot is still that one. Without `shot` it follows the TS rule, only while its `looks.<id>.pack` is the pack's `build`.
New shots drop every layer's stills. A build on Drew's PC takes a new picture; one on GitHub's runner carries the
published one over, so a pack never built on the PC has none, which the report's menu line and the publish log say. A
retake of the same shot does not change the pack's content key, so it goes out with the pack's next change (or
`--force`); a first picture does. A hand-made menu gets its Unity picture the same way (its shots and takes stay). Shot ids are the game's (`[a-z0-9][a-z0-9_-]*`); `engines.ts`, a name that is not a consumer or a
layer that is not an object is refused (the carry and the hand copy stop on it). A game that reads no `engines`
ignores it. `build_resort.py`'s attract stage renders each engine that has a still tool and names why the others
are skipped. FEAT-470: the Unity layer is shot by the Unity repo's batchmode `StillCapture`
(`pipeline/unity_attract.py`), the menu's shot only (the first, as the TS still), at 1920 x 1080 in the shot's
`clouds`, `timeOfDay`, `month`, `cloudTime` and `valleyFog` (it always draws new snow `none` and snow day `mid`, and
warns for a shot that asks for others), with `looks.<id>.code` the Unity checkout's commit (16 hex digits). It
needs the Unity checkout (`SBA_UNITY_REPO`, else `SnowboardAnywhere_Unity` beside this repo's main checkout), its
Editor version (`UNITY_EDITOR`, else Unity Hub's path), an active licence and the GPU, with the project closed in
the Editor; without them it is skipped with why. The Editor log is `<Unity checkout>/unity/Logs/attract-<slug>.log`.

## Landmarks and the start (optional, FEAT-243)

`meta.landmarks` lists a resort's hand-placed landmarks, the game's `Landmark` (`game/src/world/Landmarks.ts`):
`{"id", "kind": "gateway", "name", "x", "y" (pack metres of the arch's centre), "heading" (degrees clockwise from
north, the way riders pass through it), "span", "clearance" (m), "text", "sub": [two lines]?, "source", "start"?}`.
`pipeline/pack_content.py` copies them from `resorts/<slug>/landmarks.json` (which also keeps a `note` per landmark,
left out of the pack). Absent: the resort has none.

The pipeline resolves the default start, so the game reads only `meta.start`: a landmark with `start: true` (the rider
15 m uphill of it, facing through it; `source: "landmark"`, `landmark: <id>`, `label: "Starts at <name>"`), else
`resorts/<slug>/start.json` (`{x, y, heading in degrees, label, source, note}`; `source: "placed"`), else the start
`gen_content.py` or `build_pack.py` wrote. While a hand start covers that one it is kept in `meta.baseStart`, so a
rerun resolves from it again. BUG-319: a hand start also gets `run`, which the menu's ghost riders ride and its first
shot looks at (`gen_content.ghost_run`): the named downhill line run whose corridor holds the start, else, for a start
inside an area run (the games' ghosts ride line runs only), the nearest one through that area within 120 m of it. It
must go on 60 m or more past the start and head within 60 degrees of `heading`; when none does there is no `run`, and
so no ghosts. Both keys are optional; a game that does not read `meta.landmarks` ignores it: no
format bump.

A hand start off every run in `features.json` (the test `pack_report.py` line 10 makes) is reported by
`pack_content.py` and left where it is: it is moved in its file (BUG-132).

## features.json

```
{
  "lifts":     [{ "name", "type", "stations": [[x,y,z],...], "towers": [[x,y,zGround,height],...],
                 "cable": [[x,y,z],...], "capacity", "towersSpaced" }],  // towers: the way's OSM pylons; a chair or gondola with none gets one every 140 m between the end stations (14 m gondola, 11 m chair, the game's own fallback rule) and towersSpaced: true (BUG-102, optional, not read by the game)
  "runs":      [{ "name", "difficulty": "easy|intermediate|advanced|expert|freeride",
                 "groomed": bool, "gladed": bool, "points": [[x,y,z],...], "osmId",
                 "groomNights", "mogulScore", "altName", "pisteType" }],  // groomed: OSM or a report says so, or the run has a park lineup (BUG-304); groomNights: nights the resort's reports groomed it (absent when never); mogulScore: 0..1 from pipeline/moguls.py (absent in packs before FEAT-059); altName (FEAT-296, optional, not read by the game): the way's OSM `name` when `piste:name` differs and is the run's name; pisteType (BUG-108, optional): the way's `piste:type` when it is not `downhill` (nordic, skitour, sled, snow_park), so the pipeline's default start leaves those trails out, and the Unity game puts no trail sign on a nordic, skitour or sled one (FEAT-863; the TS game does not read it); absent means downhill
  "buildings": [{ "name", "points": [[x,y],...], "zBase", "zMax", "height", "heightDefault", "roofHeight"?, "kind", "id"?, "source"?, "estimated"? }],  // zMax: highest ground under the footprint, absent in packs before BUG-024; heightDefault: true when OSM had no height or levels and the pipeline used its 5.5 / 9 m fallback (absent in older packs, where the client guesses from those values); terminal footprints are not here (FEAT-519), see `terminals`; roofHeight, id, source, estimated: FEAT-884, optional (below)
  "patios":    [{ "id", "name", "points": [[x,y],...], "zBase", "zMax", "z"?, "source", "estimated": true }],  // FEAT-884, optional (below)
  "terminals": [{ "osmId", "end", "station", "class", "roof", "centre": [x,y], "length", "width", "yaw", "zBase", "zMax",
                 "footprint" }],  // FEAT-519, optional (below)
  "boundary":  [{ "name", "points": [[x,y],...] }],        // FEAT-313, optional (below)
  "halfpipes": [{ "osmId", "name", "points": [[x,y,z],...], "area", "width", "height" }],   // DATA-018, optional (below)
  "parks":     { "season", "parks": [...], "pipes": [...] },  // DATA-018, optional (below)
  "lights":    { "runs": [...], "poles": [...] },             // FEAT-890, optional (below)
  "trailSigns": { "version", "estimated", "signs": [...], "left": [...] },  // FEAT-898, optional (below)
  "roads":     [{ "name", "kind", "points": [[x,y,z],...], "width" }],
  "water":     [{ "name", "points": [[x,y],...], "z" }],
  "peaks":     [{ "name", "x", "y", "z" }],                 // OSM peaks, plus USGS GNIS summits OSM lacks (FEAT-235; z: the highest ground near it)
  "labels":    [{ "name", "kind", "x", "y", "z" }]          // towns: OSM places_far, else US Census places (FEAT-235); kind city (100,000 people), town (10,000) or village
}
```

`roofHeight` (FEAT-884, `pipeline/roofs.py`) is the ridge over `zMax` in metres, from the lidar: the 95th percentile of the
2 m canopy height cells in the footprint. It is there only for a building OSM gives no height or levels (a big lodge with
the `bigLodge` height included), and only where the lidar shows a roof: a footprint under 4 cells, one under 2.5 m (not built
when the lidar was flown) and one whose top stands over 4 m above its 75th percentile (a tree leans over it) have none, and
a game keeps its own guess. `height` is as it was. On Vail 1,509 of 1,865 such buildings get one, about 1.2 m from what the
lidar's single returns give, where the Unity game's guess is 3.9 m off.

`patios`, and the `buildings` that carry a `source`, are what no data source outlines (FEAT-884): `pack_content.py` merges
them from `resorts/<slug>/structures.json` (`pipeline/structures.py`, which says what the file holds). `source` says where the
shape came from and `estimated` that it is one. `zBase` and `zMax` are the lowest and highest ground under it (corners and
centre) in the pack's own heights; a patio's `z` is the measured level of a raised deck, absent when it lies on the ground.
Every one is 8 m or more from a run's and a lift's line. Optional, and ignored by a game that does not read them: no format
bump.

`terminals` (FEAT-519, `pipeline/terminals.py`; absent in older packs, where the games draw their own model per lift
type): one entry per lift end that has a terminal. `osmId` is the lift's, `end` is `bottom` or `top` by the stations'
ground height, and `station` is the index of that end in the lift's `stations` (a way drawn downhill has `bottom` at 1).
`class` is `gondola` (a gondola, cable car or mixed lift), `detachable` (`aerialway:detachable=yes`, or a high-speed
name: Express, High Speed, SuperChair), `fixed` (other chairs) or `surface`. `roof` is `#rrggbb`: dark grey-blue
`#2a2f3d` from the DATA-008 photos, unless the config's `terminalRoofs` names one with its photo. The rectangle is
`centre`, `length` along the cable, `width` across it, and `yaw` in radians from north, clockwise (0 to 2 pi), pointing from the
station along the cable. `zBase` and `zMax` are the lowest and highest ground under it (corners and centre).
`footprint` is the OSM building the end matched, with the fields it had in `buildings` (`name`, `points`, `height`,
`heightDefault`, `kind`). That building is not in `buildings` any more, so nothing is drawn twice; the rectangle is
its minimum rotated rectangle. An end matches the footprint that holds its station, or one within 15 m that the
cable's line crosses (one end only). A footprint over 1,500 m2, or one whose name is neither the lift's nor has a
station word in it (a lodge such as Eagle's Nest), never matches. A footprint that holds the stations of two lifts
goes to both ends. A chair or gondola end with no footprint gets its class's rectangle (the medians of matched
footprints: gondola 27 x 11 m, detachable 20 x 8 m, fixed 7.5 x 6 m), centred a quarter of its length from the
station toward the line, and no `footprint`. A surface lift's end has an entry only when it matched a footprint.

`boundary` (FEAT-313, `pipeline/boundary.py`; absent when no outline is found, and in older packs, where the games
derive an edge from the runs and lifts): the ski area's edge, for the out of bounds rope (the game's FEAT-305). Rings
in local metres, open (the last point links back to the first), any winding. A ring inside an odd number of the
others is a hole, out of bounds. Source: the OSM `landuse=winter_sports` closed ways (`osm/ski.json`) and
multipolygon relations (`osm/natural.json`, outer members less inner ones) that hold a lift station or a point of a
downhill run, after the private-area filter and the relocate moves (so a relocated area's outline moves with it).
They are unioned: each piece ships its outer ring and its holes as entries, named after the largest outline in it.
A members-only neighbour whose lifts the build dropped, or a Nordic centre, is left out. Not clipped to `bounds`.

## meta.json

```
{
  "version": 1, "slug": "vail", "name": "Vail",
  "formatVersion": 1,                                      // FEAT-222: the pack format (see below); absent = 0
  "build": "20261110T171500Z-3fa2c1",                      // FEAT-177: new on every write by any stage (packwriter.stamp_build)
  "pipeline": "1e2e586",                                   // FEAT-175: commit of the pipeline that wrote it, "+dirty" with local changes; optional
  "crs": "EPSG:26913", "origin": [384300, 4384250], "lonlat": [-106.35, 39.60],
  "bounds": { "minX", "minY", "maxX", "maxY" },           // resort area, local metres: the config's pack_bbox (FEAT-249,
                                                           // else utm_bbox) minus origin; need not be centred on it
  "zRange": [2300, 3700],
  "terrain": { "fine": {...}, "mid": {...}, "far": {...} },
  "mask": { "res": 2, "tileSize": 512, "minX", "minY", "tilesX", "tilesY" },
  "ao": { same fields as mask },                           // optional
  "dir": { same fields as mask },                          // optional, DATA-002
  "moguls": { same fields as mask },                       // optional, FEAT-059
  "cover": { "heightMax": 40, "blend": 500,                 // optional, FEAT-153
             "levels": [{ "name": "pack", "res": 4, "minX", "minY", "w", "h", "file": "cover/pack.png", "stands": "cover/pack-stands.png", "crowns": true },
                        { "name": "mid", "res": 16, ... }, { "name": "far", "res": 100, ... }] },
  "canopy": { "res": 10, "minX", "minY", "w", "h", "file": "canopy.png" },   // optional, FEAT-331 (Canopy grid); absent = 0
  "treeLines": { "file": "treeLines.json", "lines": 2383, "km": 319.3, "checks": { ... } },   // optional, FEAT-334 (Tree lines);
                                                          // absent = the game plans them from the runs
  "traffic": { "res": 4.0, "tileSize": 256, "minX", "minY", "tilesX", "tilesY" },   // optional, FEAT-379 (Traffic map);
                                                          // absent = the game's fallback from `dir` and the fall line
  "afternoonBumps": { "res": 4.0, "tileSize": 512, "minX", "minY", "tilesX", "tilesY" },   // optional, FEAT-843; absent = no afternoon bumps
  "instances": { "cellSize": 1000, "minX", "minY", "cellsX", "cellsY", "treeCount", "rockCount", "treeCells", "rockCells",
                 "shrubCount", "shrubCells",                // shrub fields optional, DATA-020
                 "crownWidths": { "open": 0.16, "cover": [0.1, 0.5], "jitter": 0.35, "widen": [0, 3, 5, 9],
                                  "k": [1, ...], "crownArea": 1.21 } },   // optional, FEAT-298 (Instances)
  "treeSpecies": 3,                                        // optional: 3 (FEAT-233) tree ids 0..9, 2 (DATA-020) 0..7; absent = 0..2
  "vegetation": { "region": "east", "treeSpecies": { "hardwood": 0.82, ... },   // optional (FEAT-233): what the species rules
                  "farTreeSpecies": {...}, "evtUnknown": 0.0,                    // made of the forest, a log for pack_report.py;
                  "evtGroups": { "hardwood": 0.95, ... } },                     // the client ignores it
  "stands": { "res": 4, "size": 250, "zBase", "zScale": 32, "hStep": 0.25,  // optional, FEAT-074
              "cells": ["cx_cy", ...], "stems" },          // cells with an image; stems over the pack at full density
  "start": { "x", "y", "heading", "run", "lift", "label", "source" },  // default drop-in, heading in radians from north;
                                                           // gen_content.py (FEAT-175): source "generated", the top of the
                                                           // highest lift (`lift`) on `run`, `label` the menu's line;
                                                           // "landmark" or "placed" (FEAT-243, pack_content.py; its
                                                           // `run` is optional, BUG-319)
  "baseStart": {...},                                     // optional (FEAT-243): the build's start under a hand-made one; a log
  "landmarks": [{ "id", "kind", "name", "x", "y", "heading", ... }], // optional (FEAT-243): Landmarks and the start below
  "parkTrees": { "trees": {...}, "stands": {...} },       // optional (FEAT-838): what a generated park's lines took out
                                                           // (Terrain parks); a log, the client ignores it
  "attract": { "generated": true },                       // optional (FEAT-175): the pack has attract/ (Main menu above);
                                                           // false when it is a hand-made one (FEAT-243)
  "generated": { "start": true, "shots": 5, "buildStart": {...} },  // optional (FEAT-175): gen_content.py ran on this build,
                                                           // what it found and the build's own start; a log, the client ignores it
  "treeline": 2700,                                       // optional, m (DATA-021): measured from the canopy; absent = 3,480 (Colorado);
                                                           // null = measured none (FEAT-234), see below
  "derived": { "rock.grey_sat": 0.093, "treeline": 2700, ... }, // optional (FEAT-175): values the build derived for this resort instead of
                                                           // copying Vail's (naip_calib.py thresholds, treeline); a log, the client ignores it.
                                                           // "groomed": { "hectares", "median", "p99", "over50cm", "over50cmM2",
                                                           // "largest": [{ "run", "x", "y", "m", "m2" }] }: how far the groomed
                                                           // runs' ground moved, m (FEAT-841; debug/groomed.json has every place);
                                                           // "relocated": [{ "name", "from", "to", "turnDeg", "featherM", "dzM" }] lists
                                                           // the areas moved next to the rest (FEAT-249, relocate.py), UTM metres;
                                                           // "source": "<slug>" on one cut from another place's raw data (FEAT-268)
  "tier": "bronze",                                       // optional (FEAT-225): the weakest layer's tier, gold / silver / bronze
  "grading": "north_america",                             // optional (FEAT-896): how the resort's country marks its runs (below)
  "sources": { "terrain": { "source": "Mapterhorn z16, 0.8 m", "tier": "silver" },   // optional (FEAT-225): what built each
               "trees": {...}, "surface": {...} },     // layer and its tier (pipeline/tiers.py); a log, the client ignores both
  "sun": { "azimuth": 160, "elevation": 32 },             // degrees, default lighting
  "attribution": ["..."]
}
```

`treeline` (DATA-021, FEAT-234) has three states. A number is the elevation where the canopy share by 25 m band falls
under half its peak (`pipeline/treeline.py`); the game puts its procedural treeline, its open valley floor (1,030 to
830 m under it) and the snow-ghost band (30 m under to 80 m over it) there. `null` means the build measured no
treeline: the box is forest from the bottom to the top (Boston Mills, 192 to 311 m; `treeline.forested_to_top`), so
the game draws no snow-ghost band and its procedural forest opens by slope and land cover only, not by elevation.
Absent means an older pack, or a box with no forest belt to measure; the game uses Colorado's 3,480 m. A game from
before FEAT-234 reads `null` as absent (`meta.treeline ?? 3480`), so `null` needed no format bump.

`grading` (FEAT-896, `osm_filter.grading`, from the config's `country`) says what a run's `difficulty` looks like on a sign there:

| `grading` | novice | easy | intermediate | advanced, expert | freeride, extreme |
| --- | --- | --- | --- | --- | --- |
| `north_america` (Oceania, China and Korea too) | green circle | green circle | blue square | black diamond, two for expert | orange |
| `europe` | green | blue | red | black | orange |
| `japan` | green | green | red | black | orange |

The words and colours are OpenSkiData's (`RunDifficultyConvention` in openskidata-format); the shapes are the
[OSM wiki's](https://wiki.openstreetmap.org/wiki/Key:piste:difficulty). Absent (older packs) means `north_america`. No game reads
it yet: signs at Chamonix need it (SnowboardAnywhere_Unity#993).

A run's `name` is cleaned for the signs (FEAT-896, `run_names.py`): single spaces, no text pasted in from a map site, no "(closed
...)" note. Pieces within 100 m of each other whose names differ only in spaces, case, accents or punctuation get one spelling,
since the Unity game joins a run's pieces by name; further apart they are two runs (Park City's Snow Dancer and Snowdancer).

### Terrain parks

DATA-018, `pipeline/parks.py`. Both keys are optional (absent when a resort has none, and in older packs).

`halfpipes` is what the build reads from OSM: each `man_made=piste:halfpipe` way of `osm/ski.json` (fetched since
manifest version 6), its points on the 1 m DEM, `area` when the way is closed, and its `width` and `height` tags in
metres when it has them.

`parks` is written by `pack_content.py` (the content stage, so an edit to a hand layout needs no rebuild;
a run's first lineup builds again, since its ground is groomed: BUG-304) from the resort's
hand layout `resorts/<slug>/parks.json`, the pack's own `runs` and `halfpipes`:

```
{ "season": "2025-26",                       // the layout's season (absent without a layout)
  "sources": ["..."],                        // what the layout follows (absent without a layout)
  "parks": [{ "name", "osmId", "size": "small|medium|large", "width",
              "found"?: "placed|estimated|invented",  // a generated lineup only: how sure its place is (park_find.py);
                                             // invented: the resort has no such park (park_invent.py)
              "line": [[x,y,z],...],         // what `at` counts along, from its higher end: the layout's own line, else the
                                             // park's run (a way drawn uphill is flipped; an area's long axis)
              "outline": [[x,y],...],        // the park's ground, an open ring: `line` `width` m wide, or the ring of an area
                                             // run where the layout gives no line; grown round a pipe whose layout
                                             // gives it a line, decks and 1 m past them
              "lines": [{ "name", "features": [
                { "type": "jump", "size": "small|medium|large", "at", "offset", "x", "y", "heading" },
                { "type": "rail|box", "kind": "flat|down|flat-down|down-flat-down|rainbow|kinked|up-down|up-flat-down",
                  "length", "width"?, "shape"?: "flat-bar|double|tube",
                  "at", "offset", "x", "y", "heading" } ] }] }],
  "pipes": [{ "name", "park", "line": [[x,y],...], "heading", "wall", "length", "width", "osmId"?, "at"?, "offset"? }] }
```

A park is a run: `osmId` is the run in `runs` it belongs to, and follows unless its layout gives it a `line` of its own, as
where the mapped way is not where the park is built. Two parks may name one run (Vail's Golden Peak and its Small Features),
so `osmId` is no key of `parks`; `name` is one. (OSM maps most parks as `downhill` ways named after the
park, so the run keeps its `pisteType`, its traffic and its place in the boundary.) `width` defaults to the corridor
the build clears for the run (twice `canopy_spots.RUN_HALF_WIDTH` for its difficulty). Point in `outline` answers
"am I in a park, which one". A feature's `at` is metres along `line`, `offset` metres to the rider's right facing
down it, and `x`, `y`, `heading` (degrees clockwise from north, as the landmarks) are where that lands, so a game
needs no line walk; it samples its own ground there. The jump sizes are the Unity game's three tabletops
(`JumpSize`, its `docs/dev/park.md`), whose shape the game owns; a rail's or box's `length` is metres. A rail or box
may say how wide its top is (`width`, metres, 0.05 to 3) and a rail its make (`shape`); without them a game draws its
usual rail and box, and one that does not know them, or the `up-` kinds, builds the usual size or leaves the feature
out, so neither needs a format bump. A pipe placed
in a park runs `length` m down its line from `at`; one from OSM is the way's line, and a layout entry with `osm`
claims it and gives it sizes. A layout may also write the pipe's `line` itself, for one that is not parallel to its park. `wall` is the wall height in metres. An OSM `snow_park` run no layout describes, and whose name is not a race course's, is a
park with no `size` and no `lines`; a pipe's `park` is the park its middle is in when the layout does not say.

The layout (`resorts/<slug>/parks.json`) is `{"season", "sources": [...], "note", "parks": [{"name", "osm", "size",
"line"? | "top"?, "width"?, "lines": [{"name", "features": [{"type", "size" | "kind", "length", "width"?, "shape"?, "at", "offset"}]}]}], "pipes":
[{"name", "park" and ("line" | "at", "length", "offset") | "osm", "wall", "width"}]}`. A park's `line` is `[[x, y, z], ...]`
from its top; a pipe's is the `[x, y]` of its top and of its bottom. `season` and `sources` are required: what
is in a park changes every season, so the file says which season and which lists, maps or photos it follows. A
layout that names a run the pack lacks, whose run no longer starts within 15 m of `top` (its x, y: `at` counts from
there, so an OSM redraw would slide every feature), puts a feature off its run or outside the park's width, or names an unknown
type, size or kind stops the content stage. So do two parks of one name, a `line` that is not written from the top or stands
beside a `top`, and a feature on the snow of a pipe (its decks, its banks and about 10 m past each end), which the game would
leave out. And `publish_pack.py` refuses a pack whose `parks` are not what its
layout makes.

A layout `pipeline/park_gen.py` made (FEAT-824, the `parks` stage) has the same shape plus `"generated": true`, `check` (the
Unity commit whose park check passed it), and per park `found` (`placed`, `estimated` or `invented`) and, when the
check took something out, `dropped`. Each of its jumps has the `length` the check gave it, run-in to run-out. Only `found`
reaches the pack. Every generated park
has a `line`, on a slope of its own or along its run, where it ends below the last feature (a source may name the part of a run
that is the park: `part` in `park-research.json`), and its `width` is what the build grooms; one from before that along its run
has a `top` and no `line`. A later build keeps each park that still places and passes the park check, with its
further sections, and makes only the others: one that is new, whose run moved or went, or with a feature the check fails. `--force parks`
makes them all again. A run is groomed from the first build that has its lineup, which moves the snow the jumps were fitted to: Keystone's second large
jump on I-70 landed sketchy until it was fitted again. So `build_resort.py` then builds once more and fits the parks it just laid
a second time, and never a third (`park_stage.py`). To take a park over, edit the file and remove `generated`: no tool writes
it after that. `publish_pack.py` puts a generated file in the publish PR, and never a hand-written one.

`without` lists the parks that were found and take no lineup, `[{"name", "osm", "why"}]`; absent when all do. `why` is that under
3 features fit, that the way is under 100 m or half on the ground of another park, or the park's `style` in `park-research.json`
with its source: `natural` (logs and snow shapes in the woods) or `pipe`, which get none of our jumps and rails. It never reaches
the pack, and those parks are tried again when `check` is no longer the pipeline's commit. Where no park of the resort's own takes
one, `parks` holds an invented park.

Where none of its runs takes an invented one either, `parks` is empty and `none` says why; the pack then has no
`parks`, and `publish_pack.py` prints the reason.

`lights` is written by the content stage too (`pipeline/park_lights.py`), from the `night` rows of the resort's
`park-research.json`. Absent where no source names a lit run the pack has:

```
{ "sources": ["..."],                        // who says these runs are lit
  "until"?: "HH:MM",                         // when they go off, where a source says so
  "runs": [osmId, ...],                      // the lit runs
  "poles": [{ "x", "y", "height",            // metres; `height` is above the snow, and a game samples its own ground
              "aim": [x, y],                 // the place on the snow the lamp looks at
              "found": "estimated" }] }      // no source gives the poles
```

A tree in a generated park stays, unless it blocks a line (FEAT-838, `pipeline/park_trees.py`): within 4 m of the line from
70 m above its first feature to 40 m below its last, or within 8 m of a medium or large jump, run-in to run-out; and past a rail or box along the way a rider
glides who does not steer, 6 s from 15 m above it, 4 m wide at the top and 8 m at the end. The content
stage takes those out of `trees/` and sets the stem chance to 0 in each 4 m cell of `stands/` that touches that ground, with
their counts. A hand-written layout takes out nothing: the stage prints a `WARNING` for each feature or pipe with trees in its way
(4 m beside it, 8 m for a medium or large jump, a pipe's decks), so the person who wrote it can move it. What came out is kept in `meta.json` `parkTrees`: `trees`, per cell
`[place in the file, the record's 6 numbers]`, and `stands`, per cell `[row, column, chance byte]`. The next content stage
puts it back before it cuts again, so a changed layout leaves no hole. The game ignores the key. `cover/` and `canopy.png`
keep the shade of what came out.

### Trail signs

`features.json` `trailSigns` (FEAT-898, `pipeline/sign_gen.py`, the `signs` stage) is every sign that names the runs: at the top of a
lift, before a split, and at the top of a run no other sign names. A lift-top sign also names the bowls, glades and parks drawn only as
an outline (`area` in `runs`) that a rider can ride down into from there, as `run` panels (FEAT-904); how far and how steep is in the
Unity repo's [`docs/dev/world.md`](https://github.com/drewkeriazes-personal/SnowboardAnywhere_Unity/blob/main/docs/dev/world.md) > Trail signs.

```
{ "version": 1,
  "estimated": true,                         // the places are a rule's, not a survey's
  "signs": [{ "id",                          // from the runs it names, so it holds between builds until one is renamed
              "reason": "liftTop|split|runTop",
              "x", "y",                      // its middle, between the posts
              "heading",                     // the way a rider reading it faces, whole degrees clockwise from north
              "panels": [{ "name", "kind": "run|lift",       // 1 to 7, from the top; the name is one in `runs` or `lifts`
                           "difficulty"?,    // the run's, as in `runs`: a game draws it by `meta.grading`
                           "groomed"?,       // absent when it is not
                           "leaves" }] }],   // the way that run leaves the sign, degrees clockwise from north: the arrow
  "left": [{ "id", "x", "y",                 // signs the rule wanted and found no place for, and where
             "why": "offMap|noGround|trees|rock|bank|run|lift|building|park|gate|sign|sight|lamp" }] }
```

The rule is the Unity game's own, asked when the pack is built, so there is one copy of it. It finds a place on the edge of the
run, in sight of a rider coming down, and clear of the lifts, parks, buildings, lamp poles, gateways and trial gates.
OpenStreetMap's guideposts are not used: none is within 30 m of a downhill run at Vail.

No `trailSigns` means the rule was not asked (an older pack, or the build had no .NET SDK or no network): the Unity game then works
the signs out itself. When a build can't ask, signs already in the pack stay only if they were made from the same build, features,
landmarks, hand fixes and rule; any others, and any whose making is not on record, come out. An empty `signs` means there are none here. Optional, and ignored by a game that does not read it: no format
bump. The synthetic pack has none, so its content does not depend on what the machine that built it could run.

Hand fixes are in `resorts/<slug>/signs.json`: `{"<sign id>": {"x", "y", "heading", "hide", "note"}}`, each key optional, `x` and `y` together,
`hide` takes the sign out, and `note` says why and stays in the file. `publish_pack.py` refuses a pack whose signs were made before
any of that changed. The rule's commit, why each run has no sign, and what is wrong with a fix are in the pack folder's `.signs.json`,
which is not published: it would make every pack look changed when only the commit moved.

`pack_lint.py` checks the block (`pipeline/sign_checks.py`), report line 24 the share of named downhill runs on a sign, and
`big_change.py` the number of signs against the last version.

## formatVersion

FEAT-222. `meta.json` `formatVersion` is the pack format a build wrote: `FORMAT_VERSION` in `pipeline/packwriter.py`, which must be in the range of formats each game reads (FEAT-423, [Readable formats](#readable-formats); today the TS game reads exactly `PACK_FORMAT` in its `game/src/pack/format.ts`, see [Contract](#contract)). `publish_pack.py` copies it into this repo's `catalog.json`; `get_pack.mjs` installs only a pack of the game's own format, and the resort picker shows an older one as "needs rebuild" (still loadable when it is on disk). Packs built before FEAT-222 have no field and count as 0.

**Bump rule** (FEAT-239):

1. Any change a current game can't read bumps `formatVersion`: a new required layer, a changed encoding, or a field the game now relies on. Optional layers the game already treats as absent don't need a bump.
2. It takes a PR here (`FORMAT_VERSION`, a line in the table below) and a PR in each blocking game (its reader, and its declared range widened to the new format, [Readable formats](#readable-formats)). The games' PRs land first or together: `tests/test_contract.py` fails here while this repo writes a format outside a blocking game's range on its `main` ("land the game's format PR first"; an advisory game's only warns); the number is `formatVersion` in `contract/pack-contract.json` and the game's copy of it (FEAT-421). To check the pair before either lands, point it at the game PR's checkout: `SBA_GAME_REPO=<game worktree> python -m pytest pipeline/tests/test_contract.py`, or `python pipeline/contract.py --game-repo <game worktree>`.
3. Every catalog pack on a format a game no longer reads shows "needs rebuild" in its resort picker, and `npm run get` refuses it, until it is rebuilt and republished (`publish_pack.py` refuses a pack that is not on this pipeline's format).
4. After the bump merges, `python pipeline/publish_pack.py --synth` from `main` publishes the new format's synth beside the old one; `contract.py` warns until it is in the catalog, and fails for an older format a blocking game still reads whose synth is gone ([Readable formats](#readable-formats)).

| formatVersion | Since | What |
|---|---|---|
| 0 | | Packs without the field (built before FEAT-222), whatever layers they have |
| 1 | FEAT-222, 2026-11-11 | The format at FEAT-222: `stands/` (FEAT-074), `treeSpecies` 2 (DATA-020), `cover` levels (FEAT-153), `treeline` when measured (DATA-021; `null` for a measured none since FEAT-234, read as absent by older games), `build` (FEAT-177) |

FEAT-233 (`treeSpecies` 3, ids 8 bare hardwood and 9 eastern hemlock, the optional `vegetation` log) stays on format 1:
every client since DATA-020 sends a species id past its table to 0 (`speciesFor`), so an older game loads a new pack and
draws the new ids as spruce, the conifer forest those packs showed before; western packs hold no new id at all.

Not a bump: the `coarse` height set (FEAT-229) is optional and a game before it ignores it. Nor the `canopy` grid
(FEAT-331): optional, read as score 0 when absent, ignored by a game before FEAT-330. Nor the `traffic` map (FEAT-379):
optional, the game falls back without it. Nor `afternoonBumps` (FEAT-843): optional, ignored by a game before it. Nor `terminals` (FEAT-519): optional, and both games ignore the key; the footprints it takes out of
`buildings` were the second drawing of a terminal the game already draws as its own model. Nor `boundary` (FEAT-313):
optional, and both games fall back to the outline of the runs and lifts without it. Nor `parks` and `halfpipes`
(DATA-018): optional, and a game before them ignores both.

## Contract

FEAT-239. Every value the pipeline and the game must agree on, with where each side keeps it. The layout and
encodings above are the rest of the contract; these are the numbers and shapes that are written down twice.
Lines are as of 2026-11-11 (the game at `51efba2`; the Unity column as of 2026-12-13, SnowboardAnywhere_Unity at
`674d3743`); search for the name if they have moved. FEAT-696: `tests/test_unity_twins.py` pins the tree formulas
written down in both the pipeline and the Unity game (`stands.py`, `widths.py`, `cover.py` against
`unity/Assets/Game/Trees/Generation/` and `PackMeta.cs`), against the Unity game's `main` in `format-check`.

FEAT-420: the shared numbers live once, in [`contract/pack-contract.json`](../contract/pack-contract.json) (its
schema, with what each key means and its unit, is `contract/pack-contract.schema.json` beside it). The pipeline
reads them from there (`pipeline/contract.py` `SHARED`) and holds no copy; the names in the MapPacker column below
are where it reads each key. Change a value in the JSON only, with the game's side in the same pair of PRs.
FEAT-421 (SnowboardAnywhere#895): the game vendors the JSON as `game/src/pack/contract.json` (its
`game/tools/sync_contract.mjs` copies it from this repo's `main` or a checkout) and imports it where the game column
says, so it holds no copy of its own either. `pipeline/contract.py` (and `tests/test_contract.py`, marked `game`)
compares the game's copy on its `main` with the JSON key by key; the game's CI fails when its copy differs from this
repo's `main`. A contract change lands in the game first (its check only warns on the PR that changes the copy),
then here.

| Value | MapPacker (writes) | SnowboardAnywhere (reads) | SnowboardAnywhere_Unity (reads) | Checked by |
|---|---|---|---|---|
| `formatVersion` | JSON `formatVersion`; `pipeline/packwriter.py` `FORMAT_VERSION`, written to `meta.json` (`pipeline/build_pack.py:1056`) and `catalog.json` (`pipeline/publish_pack.py:149`, `:169`) | `game/src/pack/format.ts:7` `PACK_FORMAT`; `game/tools/get_pack.mjs:67` `formatProblem`; `game/src/ui/ResortPicker.ts:32`, `:42` ("needs rebuild"); the range it reads, `game/src/pack/reads.json` (FEAT-423, not there yet) | `unity/Packages/com.snowboardanywhere.pack/Runtime/PackMeta.cs:108` `PackFormat` (the range it reads moves to `reads.json`, SnowboardAnywhere_Unity#142) | `pipeline/contract.py`: in the game's declared range (without one, equal to its `contract.json`'s) |
| Species ids 0..9 (`treeSpecies` 3) | JSON `species.names` (id = index), `species.version`; `pipeline/species.py` `SPECIES_NAMES`, `TREE_SPECIES_VERSION` | `game/src/world/trees/species.ts:46` `SPECIES` (one row per id, in order), `:77` `speciesFor` (packs without `treeSpecies`: ids 0..2; an unknown id draws as 0); `game/src/pack/types.ts:106` | `unity/Assets/Game/Trees/Generation/Species.cs` `TreeSpecies.All` (one row per id); `unity/Assets/Game/Trees/Generation/Clumps.cs:75` names from the copy's `species.names` | `pipeline/contract.py`: the game's `contract.json` must equal the JSON |
| Drawn crown radius / height per id | JSON `species.crownRatio`; `pipeline/cover.py` and `pipeline/stands.py` `CROWN_RATIO` (the crowns the game will draw, for the cover and the stem chance) | `game/src/world/trees/species.ts:47`-`58` `SPECIES[].radius` | `unity/Assets/Game/Trees/Generation/Species.cs:139` `CrownRadius`, `unity/Assets/Game/Trees/Generation/Stands.cs:227`, `:248`, `unity/Assets/Game/Trees/Kit/TreeShapes.cs:448` (`SpeciesRule.CrownRatio`) | `pipeline/contract.py`: the game's `contract.json` must equal the JSON |
| Record crown radius / height per id | `pipeline/species.py:29` `CROWN_K` (field 4 of `trees/*.bin`, the table under Instances) | `game/src/world/trees/species.ts:92` `crownRadius`: the drawn radius nudged by record / natural, clamped to 0.85..1.25 | `unity/Assets/Game/Trees/Generation/Species.cs:140` `CrownRadius` (0.85..1.25) | not checked: it need not equal `SPECIES[].radius` |
| Crown widths (FEAT-298): field 4 as the drawn radius, its clamp | JSON `species.drawnClamp`; `pipeline/build_pack.py` stage 8, `pipeline/far_trees.py`; `pipeline/cover.py` `DRAWN_CLAMP` | `game/src/world/trees/species.ts` `crownRadius(..., drawn)` | `unity/Assets/Game/Trees/Generation/Species.cs:140` `CrownRadius(..., drawn)` (`SpeciesRule.DrawnMin`, `DrawnMax`) | `pipeline/contract.py`: the game's `contract.json` must equal the JSON |
| Stand image width byte (FEAT-298) | JSON `widthStep`; `pipeline/widths.py` `WIDTH_STEP`, `encode_factor`; `pipeline/stands.py` `encode`, `width_factor` | `game/src/world/trees/widths.ts` `WIDTH_STEP`; `game/src/world/trees/stands.ts` `generateStems` | `unity/Assets/Game/Trees/Generation/Stands.cs:227`, `:248` (`CrownWidths.WidthStep`, from the copy's `widthStep`) | `pipeline/contract.py`: the game's `contract.json` must equal the JSON |
| `instances.crownWidths` | `pipeline/widths.py` `meta_block` | `game/src/world/trees/widths.ts` `CrownWidthsMeta`, `crownWidthsOf`; the stems' draw is the game's own (`widthDraw`, `jitter` from the block) | `unity/Assets/Game/Trees/Generation/Stands.cs` `CrownWidths.Of` | not checked across repos |
| Default treeline (`treeline` absent; `null` is none, FEAT-234) | JSON `defaultTreeline`; `pipeline/species.py` `COLORADO_TREELINE` (what the species bands were tuned for) | `game/src/pack/treeline.ts:4` `DEFAULT_TREELINE`; `game/src/pack/types.ts:111` | `unity/Packages/com.snowboardanywhere.pack/Runtime/PackContract.cs:46` `TreelineOf`; `unity/Assets/Game/Trees/TreeRenderer.cs:336` | `pipeline/contract.py`: the game's `contract.json` must equal the JSON |
| Time trial course rule (FEAT-232) | JSON `course`; `pipeline/pack_report.py` `course_thresholds` (the report's course count) | `game/src/sim/Courses.ts` `MIN_LENGTH`, `MIN_DROP`, `MIN_DROP_FLOOR`, `courseThresholds` | `unity/Packages/com.snowboardanywhere.sim/Runtime/Gameplay/Courses.cs:41` `courseThresholds` (`CourseRule`) | `pipeline/contract.py`: the game's `contract.json` must equal the JSON |
| Towers on a lift with no OSM pylons (BUG-102) | JSON `liftTowers`; `pipeline/lift_towers.py` `spaced_towers` (`towersSpaced` lifts) | `game/src/world/Lifts.ts` (its fallback for a lift with `towers: []`, and the gondola kind) | `unity/Assets/Game/Lifts/LiftRuntime.cs:57` `KindOf`, `:119` `Build`; `unity/Assets/Game/UI/Map/DropZones.cs:44` (`LiftTowerRule`) | `pipeline/contract.py`: the game's `contract.json` must equal the JSON |
| Big lodge height (BUG-024) | JSON `bigLodge`; `pipeline/build_pack.py` buildings | `game/src/world/Buildings.ts` `BIG_LODGE` (packs without `zMax` only) | `unity/Assets/Game/Buildings/BuildingMesh.cs:131` (`BigLodgeRule`) | `pipeline/contract.py`: the game's `contract.json` must equal the JSON |
| Tree shadow height (FEAT-168) | JSON `shadowH`; `pipeline/cover.py` `SHADOW_H` (the shade raster's weight) | `game/src/terrain/TerrainMaterial.ts` `TREE_SHADOW_H` | `PackContract.ShadowHeight`, no reader yet (the Unity terrain has no tree-shadow march) | `pipeline/contract.py`: the game's `contract.json` must equal the JSON |
| `packs/index.json` `{"packs", "names"}` | `pipeline/packwriter.py:100` `index_packs` | `game/tools/get_pack.mjs:59` `writePackIndex` (rewrites it after an install); `game/src/resorts.ts:14` `PackIndex` | not read: the Unity game lists the pack folders on disk (`unity/Assets/Game/Packs/PackInstall.cs:48` `Scan`, `PackLibrary.cs:65` `Find`); the index is there because a web page can't list a folder, so it goes when the TS game is frozen (T-04) | `tests/test_publish_pack.py` round trip through `get_pack.mjs` (needs the game checkout and node) |
| `meta.landmarks` (the `Landmark` shape) and `meta.start` `source` / `label` (FEAT-243) | `pipeline/pack_content.py` `read_landmarks`, `resolve_start` (from `resorts/<slug>/landmarks.json`, `start.json`) | `game/src/world/Landmarks.ts` `Landmark`, `game/src/pack/types.ts` `PackMeta.landmarks`, `start.label` (from SnowboardAnywhere's FEAT-243 PR) | `unity/Assets/Game/Props/Landmarks.cs:65` `Landmarks.Parse`, `unity/Assets/Game/People/PeoplePlan.cs:58`; `start` `x`, `y`, `heading` at `unity/Packages/com.snowboardanywhere.pack/Runtime/PackMeta.cs:131`, `label` and `source` not read yet (FEAT-678, SnowboardAnywhere_Unity#431) | `tests/test_pack_content.py` (the writer's side only) |
| `features.json` `patios`, and a building's `roofHeight`, `source`, `estimated` (FEAT-884, optional) | `pipeline/structures.py` `merge`, `pipeline/roofs.py` `add` | not read (ignored) | not read yet (SnowboardAnywhere_Unity#969) | `tests/test_structures.py`, `tests/test_roofs.py` (the writer's side; its `game` test holds that both readers ignore a key they do not know) |
| `catalog.json` | `pipeline/publish_pack.py:141` `catalog_entry`, `:156` `update_catalog` | `game/tools/get_pack.mjs:19` `CATALOG_URL`, `:75` `getPack`; `game/src/ui/ResortPicker.ts:42` | `unity/Assets/Game/Packs/Catalog.cs:49` `Parse`, `:108` `Read`; `unity/Assets/Game/Packs/ResortRows.cs:43` `Rows` (the resort picker) | `tests/test_publish_pack.py` round trip; `pipeline/check_catalog.py` (FEAT-265, `catalog.yml`) every entry's keys, types and published release |
| `meta.canopy` and `canopy.png` (FEAT-331): the key's fields, 8-bit greyscale value / 255 = score, row 0 = north, absent = 0 | `pipeline/canopy.py` `build_canopy` (`RES`, `FILE`), `grid` | the game's FEAT-330 canopy reader (SnowboardAnywhere#757) | `unity/Packages/com.snowboardanywhere.pack/Runtime/CanopyGrid.cs:27` `CanopyGrid`, `PackMeta.cs:144`, `PackReader.cs:71` `CanopyAt` | `tests/test_canopy.py` (the writer's side only) |
| `meta.afternoonBumps` and `afternoonBumps/` (FEAT-843, optional): the key's fields, greyscale value / 255 = strength, absent = 0 | `pipeline/afternoon_bumps.py` `build`, `clear_parks` | not read (ignored) | not read yet (SnowboardAnywhere_Unity#840) | `tests/test_afternoon_bumps.py` (the writer's side only) |
| `meta.traffic` and `traffic/` (FEAT-379): the key's fields, RGB with R, G the direction `(v * 0.5 + 0.5) * 255` and B the density, 0 = none | `pipeline/traffic.py` `build_traffic` (`RES`, `TILE`), `encode` | the game's FEAT-380 traffic reader (SnowboardAnywhere#860, `MaskSet`) | `unity/Packages/com.snowboardanywhere.pack/Runtime/PackMeta.cs:142`, `PackReader.cs:36`, `MaskSet.cs` (RGB); `unity/Assets/Game/Terrain/TerrainTracks.cs:78` | `tests/test_traffic.py` (the writer's side); `pack-conformance` reads the synthetic pack's traffic bytes with the C# reader (`conformance/golden.py` `MASK_SETS`) |
| `terrain.coarse` (FEAT-229) | `pipeline/coarse_set.py`, `pipeline/build_pack.py` stage 7 | `game/src/pack/Pack.ts` `coarse`, `skipFine`; `game/src/terrain/Terrain.ts` `update` | `unity/Packages/com.snowboardanywhere.pack/Runtime/PackMeta.cs:139`, `PackReader.cs:31`, `:92` `SkipFine`; `unity/Assets/Game/Terrain/ChunkMesh.cs:137` | `pack-conformance` reads its heights with the C# reader (`conformance/golden.py` `HEIGHT_SETS`) |
| Terrarium heights | `pipeline/packwriter.py:17` `encode_terrarium` | `game/src/pack/HeightSet.ts:88` | `unity/Packages/com.snowboardanywhere.pack/Runtime/HeightSet.cs:36` `Decode` | `pack-conformance`: the C# reader's heights within 1/256 m of the pipeline's in every height set |

`python pipeline/contract.py` prints the checked lines against each game's `main` (`--game-repo <dir>` for a TS
checkout, `--checkout <name>=<dir>` for any consumer). Add a new value both sides hold to the JSON and its schema, a
line here, and a check where the game's copy can be read.

### Consumers

FEAT-422. [`contract/consumers.json`](../contract/consumers.json) lists every game that reads packs, and
`pipeline/contract.py` checks each one's copy of the JSON in turn (`CONSUMERS`). A **blocking** consumer's mismatch,
or a missing copy, fails the check (exit 1; exit 2 when its `main` can't be read). An **advisory** consumer's
mismatch, missing copy or unreachable `main` prints `WARN` (in GitHub Actions also a `::warning` annotation, so it
shows on the run) and passes: a missing copy says "no copy yet". The file holds no pack values, so it is not a
build input (`build_resort.py` `NOT_BUILD`, `refresh_packs.py` `BUILD_PATHS`, `synth_key.sh`).

| Field | Meaning |
|---|---|
| `name` | short id, used in the output and by `--checkout <name>=<dir>` |
| `repo` | the game's GitHub repo; its copy is read from `main` there |
| `contract` | where that repo keeps its copy of `pack-contract.json` |
| `reads` | FEAT-423: where that repo declares the pack formats it reads, beside its copy ([Readable formats](#readable-formats)) |
| `checkoutEnv` | the variable that points the check at a local checkout instead (`SBA_GAME_REPO`, `SBA_UNITY_REPO`) |
| `sync` | the command, run in that repo, that refreshes its copy (named in a mismatch), or `null` |
| `blocking` | `true`: a mismatch fails; `false`: it warns |

| Consumer | Repo | Copy | Level |
|---|---|---|---|
| `ts` | drewkeriazes-personal/SnowboardAnywhere | `game/src/pack/contract.json` (FEAT-421) | blocking |
| `unity` | drewkeriazes-personal/SnowboardAnywhere_Unity | `unity/Assets/StreamingAssets/pack/contract.json` (SnowboardAnywhere_Unity#104: shipped with the player and read by `PackContract`; its `tools/sync_contract.mjs`) | blocking (FEAT-470, M-9 of the Unity port plan: a format bump needs both games) |

### Readable formats

FEAT-423 (M-3 of the Unity port plan). Each game declares the pack formats it reads in its own repo, in the file its
entry's `reads` names, beside its copy of the JSON (the TS game's `game/src/pack/reads.json`, Unity's
`unity/Assets/StreamingAssets/pack/reads.json`):

```json
{ "reads": [1, 1] }
```

`[lo, hi]`, both ends included, whole numbers, `1 <= lo <= hi`. The game's reader accepts a pack whose `meta.json`
`formatVersion` is in the range and refuses the rest, and its own code reads the range from that file (no second
copy). The file is the game's, not a copy of anything here: `sync_contract.mjs` never touches it. A game without the
file reads exactly its copy's `formatVersion` (the rule before FEAT-423; both games today). The declaration lives in
the game, not in `consumers.json`, so the range MapPacker checks is the one on the game's `main`: the game's PR that
reads a new format lands first, and only then can this repo write it.

`pipeline/contract.py` checks, per consumer:

- `FORMAT_VERSION` (the JSON's `formatVersion`) in the game's range. Outside a blocking game's range fails, outside an
  advisory one's warns. Inside it, the copy's own `formatVersion` may lag (it syncs from `main` after the bump lands).
  So MapPacker bumps only when every blocking game reads the new format: both games since FEAT-470 (Unity started advisory). A malformed `reads`
  file fails a blocking game and warns for an advisory one.
- A synth for every format in use: each format up to `FORMAT_VERSION` that some game reads (by the ranges above)
  needs a `synth` entry at that `formatVersion` in `catalog.json`'s `test` list (the pack the game's CI runs on; one
  per format, `publish_pack.py --synth`). A gap fails when a blocking game reads the format and warns otherwise, and
  warns for `FORMAT_VERSION` itself, whose synth only `main` can build (step 4 of the bump rule). `--releases` also
  asks GitHub (`gh`) that each such entry's release `synth/v<N>` is published with `synth.zip` in it. A synth for a
  format no game reads any more may stay; nothing needs it.

To check a game's PR that changes its range before it lands, point the check at its checkout (`--checkout`).
