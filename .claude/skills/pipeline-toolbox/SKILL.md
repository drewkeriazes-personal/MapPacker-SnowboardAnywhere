---
name: pipeline-toolbox
description: The proper names of proven techniques for building resort packs (lidar and rasters, terrain tiles, tree placement, OSM and routing, moguls and terrain parks, compression, determinism), each with what this pipeline does today, whether it fits, and a source. Read when a MapPacker card adds or changes a pipeline stage in one of these areas, so the plan names a known pattern instead of inventing one.
---

# Pipeline toolbox

When a card touches one of these areas, name the technique in `Decisions:`, cite the row, and say which mountain-mindset question it serves.

**Fit:** *use* (build on it, or keep it) or *measure* (try it against a number first). Every row's code and source were opened on Dec 22; line numbers drift, so grep the name. A technique that is not here has not been judged, which is not a no: add its row, with a source you opened, in the PR that uses it. Paths are under `pipeline/`. Rendering techniques are in the Unity repo's `gamedev-toolbox`.

## Lidar and rasters

| Term | What | Today | Fit | Source |
| --- | --- | --- | --- | --- |
| Octree point tiles (EPT) | A point cloud in nodes, each level doubling the resolution and adding to the one above | nodes picked by box and depth: `max_depth_resort` on the ski area, `max_depth_outside` elsewhere (`ept_select.py:57`) | use: depth is the dial between download size and crown detail | [Entwine Point Tile](https://entwine.io/en/latest/entwine-point-tile.html) |
| Windowed reads of a tiled GeoTIFF (COG) | Read only the tiles a box touches | `read_window` for land cover (`cover.py:475`); the DEM and NAIP chunks are read whole (`build_pack.py:97`) | use for any source much larger than the resort; the chunks are already cut to it | [cogeo.org](https://www.cogeo.org/) |
| Memory-mapped arrays | An array on disk, read in small pieces | not used; the 1 m mosaic is one array in memory (`build_pack.py:120`) | measure: only if a resort runs out of memory, since most steps read the whole grid | [numpy.memmap](https://numpy.org/doc/stable/reference/generated/numpy.memmap.html) |
| Nearest-cell fill (distance transform with indices) | Each void takes its nearest valid cell | DEM voids (`build_pack.py:146`) | use for small voids; a large one becomes flat steps, so read the logged void share | [scipy distance_transform_edt](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.distance_transform_edt.html) |

## Terrain tiles

| Term | What | Today | Fit | Source |
| --- | --- | --- | --- | --- |
| Terrarium encoding | Height in RGB: 16 bits of metres, 8 bits of fraction | every height set (`packwriter.py:19`), 1/256 m steps | use: both games read it, so another encoding is a format bump | [Tilezen formats](https://github.com/tilezen/joerd/blob/master/docs/formats.md) |
| Precomputed resolution levels (the mipmap idea) | Lower-resolution copies made ahead for distant views | `coarse`, 4 m means of the 1 m set (`coarse_set.py:27`), beside separate 16 m and 128 m rings | use: average, never subsample, and leave voids out of the mean | [Mipmap](https://en.wikipedia.org/wiki/Mipmap) |
| Feature preserving smoothing (a bilateral filter tilted to the local plane) | Each cell takes a plane fitted to its neighbours, weighed by distance and by how far they lie off its own plane, so noise goes and breaks stay | the ground of groomed runs (`groom_ground.py`); a plain fit tilted the cat roads into their banks | use where a surface must ride smooth and keep its banks | [Esri: how it works](https://doc.esri.com/en/arcgis-pro/3.7/tool-reference/spatial-analyst/how-feature-preserving-smoothing-works.html), after Lindsay et al. 2019 |
| Horizon angles, baked | The highest terrain angle per compass direction, worked out ahead | 16 directions out to 170 m, kept only as mean sky visibility in `ao/` (`terrain_ao.py:17`) | use; storing the angles themselves would allow mountain shadows, but is a new layer both games must read | [Horizon mapping](https://en.wikipedia.org/wiki/Horizon_mapping) |

## Trees

| Term | What | Today | Fit | Source |
| --- | --- | --- | --- | --- |
| Tree detection by local maximum on a canopy height model | A cell that is the tallest in its window is a treetop; a small window finds more trees, a large one misses small ones | 3 x 3 window on a lightly smoothed 2 m model (`build_pack.py:1208`); stems between crowns come from a density per 4 m cell (`stands.py`) | use; change the window or the smoothing only with crown counts before and after | [lidRbook: tree detection](https://r-lidar.github.io/lidRbook/itd.html) |
| Poisson disk sampling | Random points, none closer than a set distance | tree line seeds, by rejecting a candidate too near a kept one (`tree_lines.py:316`) | use for anything scattered that must not clump; compare every pair only for small counts | [Supersampling: Poisson disk](https://en.wikipedia.org/wiki/Supersampling) |

## Runs, routes and parks

| Term | What | Today | Fit | Source |
| --- | --- | --- | --- | --- |
| Multi-source shortest path on a cost field | One Dijkstra from all the exits gives every cell its cheapest way out | tree lines, once per run on a 2 m grid (`tree_lines.py:312`) | use for any "best way down" question; put the rule in the cost, not in special cases | [scipy dijkstra, `min_only`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.csgraph.dijkstra.html) |
| Moguls from skier turns | Bumps grow where riders turn, about 5.7 m apart, wider where they go faster | turns laid along simulated riders' paths, then counted (`mogul_turns.py`); on groomed runs the traffic density itself, times pitch (`afternoon_bumps.py`) | use: bumps follow traffic and pitch, never a hand-painted patch | [Physics Today: ski moguls](https://physicstoday.aip.org/quick-study/the-surprising-motion-of-ski-moguls) |
| Active walker model | Walkers lean toward the tracks earlier ones left, so a few strong lines form with quiet ground between | a bowl's own riders, in waves (`bowl_riders.py`) | use where many people pick their own way and no line is mapped; the pull and the spread are taste, so look at a picture | [Helbing: human trail systems](https://arxiv.org/abs/cond-mat/9805158) |
| Morphological opening | What is left of an open area once a disc of a set width has been slid over all of it; the rest is too narrow | chutes: steep strips under 24 m between rock or cliff (`mogul_turns.straight_ground`) | use for any "narrower than" question; walls of scattered trees make every gap narrow | [Opening (morphology)](https://en.wikipedia.org/wiki/Opening_(morphology)) |
| Park layout as data | Features placed by distance down the run and offset across it | `resorts/<slug>/parks.json`, checked and placed by `parks.py`; the game owns the jump shapes | use: `at` and `offset` survive small OSM edits | `docs/pack-format.md` > Terrain parks |
| Generate and test | Propose a candidate, let a test function that owns the rules accept or reject it, propose again | a generated park: `park_gen.py` proposes a spot and size, the game's own park check builds and rides it (`park_check.py`) | use when another program owns the numbers: ask it, never copy them. Ask about the whole result again at the end | [PCG survey](https://arxiv.org/html/2410.15644) |
| Record linkage | Pair two lists by weighted evidence into match, possible match and no match | the trail list's parks to OSM runs: placed, estimated or not placed (`park_find.py`) | use for any "which run is this" question where names alone fail; a possible match is never shown as a fact | [Record linkage](https://en.wikipedia.org/wiki/Record_linkage) |

## Output and repeatability

| Term | What | Today | Fit | Source |
| --- | --- | --- | --- | --- |
| Lossless PNG at top compression | Pillow's `optimize` makes the file as small as it can, at level 9 | every tile (`packwriter.py:49,68`) | use: the RGB bytes are data, so a lossy format would corrupt heights and masks | [Pillow: PNG](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html) |
| Reproducible archive | Fixed timestamps and sorted names, so the same files give the same hash | `zip_pack` (`publish_pack.py:82`); `content_key` (`:98`) also leaves out the build stamps, so an unchanged pack is not republished | use: a new stamp or a time in a pack file must stay out of `content_key` | [reproducible-builds.org](https://reproducible-builds.org/docs/archives/) |
| Seeded generator per stage | A fixed seed gives the same stream on the same numpy build | `default_rng` with a fixed seed or the run's OSM id (`traffic.py:451`, `tree_lines.py:319`) | use, never unseeded. numpy may change a stream in a feature release, so a numpy upgrade can change packs | [numpy compatibility policy](https://numpy.org/doc/stable/reference/random/compatibility.html) |
