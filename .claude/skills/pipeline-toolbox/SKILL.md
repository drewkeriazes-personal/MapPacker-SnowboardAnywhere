---
name: pipeline-toolbox
description: The proper names of proven techniques for building resort packs (finding and fetching data, catching bad data, missing data, testing across resorts, lidar and rasters, terrain tiles, tree placement, OSM and routing, moguls and terrain parks, compression, determinism), each with what this pipeline does today, whether it fits, and a source. Read when a MapPacker card adds or changes a pipeline stage in one of these areas, so the plan names a known pattern instead of inventing one.
---

# Pipeline toolbox

**Purpose:** turn messy real-world data into a mountain that is true and fun to ride.

**Notices first:** the layer that looks fine in the totals and wrong on one mountain.

**Always asks:** where did this number come from, when was it measured, and what would a local say is wrong?

When a card touches one of these areas, name the technique in `Decisions:`, cite the row, and say which mountain-mindset question it serves.

**Fit:** *use* (build on it, or keep it), *measure* (try it against a number first) or *skip* (judged, not needed now). Every row's code and source were opened on Dec 22, except sources marked (summary only): those were read as search results on Dec 24, so open the page before you lean on it, then drop the mark; line numbers drift, so grep the name. A technique that is not here has not been judged, which is not a no: add its row, with a source you opened, in the PR that uses it. Paths are under `pipeline/` unless they start with `tools/` or `.github/`. Rendering techniques are in the Unity repo's `gamedev-toolbox`.

## Lidar and rasters

| Term | What | Today | Fit | Source |
| --- | --- | --- | --- | --- |
| Octree point tiles (EPT) | A point cloud in nodes, each level doubling the resolution and adding to the one above | nodes picked by box and depth: `max_depth_resort` on the ski area, `max_depth_outside` elsewhere (`ept_select.py:57`) | use: depth is the dial between download size and crown detail | [Entwine Point Tile](https://entwine.io/en/latest/entwine-point-tile.html) |
| Windowed reads of a tiled GeoTIFF (COG) | Read only the tiles a box touches | `read_window` for land cover (`cover.py:475`); the DEM and NAIP chunks are read whole (`build_pack.py:97`) | use for any source much larger than the resort; the chunks are already cut to it | [cogeo.org](https://www.cogeo.org/) |
| Memory-mapped arrays | An array on disk, read in small pieces | not used; the 1 m mosaic is one array in memory (`build_pack.py:120`) | measure: only if a resort runs out of memory, since most steps read the whole grid | [numpy.memmap](https://numpy.org/doc/stable/reference/generated/numpy.memmap.html) |
| Nearest-cell fill (distance transform with indices) | Each void takes its nearest valid cell | DEM voids (`build_pack.py:146`) | use for small voids; a large one becomes flat steps, so read the logged void share | [scipy distance_transform_edt](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.distance_transform_edt.html) |
| Snow index (NDSI) with a multi-date median | Snow is bright in green and dark in short-wave infrared, rock is not; the median over dates drops one storm or thaw | the rock that shows in winter round the resort (`winter_rock.py`), Vail only | use for far ground; blind in terrain shade, so keep an "unknown" and a fallback | [Gascoin et al. 2020](https://doi.org/10.3390/rs12182904) (summary only) |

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
| Tree detection by local maximum on a canopy height model | A cell that is the tallest in its window is a treetop; a small window finds more trees, a large one misses small ones | 3 x 3 window on a lightly smoothed 2 m model (`build_pack.py:1208`); stems between crowns come from a density per 4 m cell (`stands.py`). With no lidar, the tallest generated stem in 14 m stands in for a detected crown (`stand_stems.py`) | use; change the window or the smoothing only with crown counts before and after | [lidRbook: tree detection](https://r-lidar.github.io/lidRbook/itd.html) |
| Poisson disk sampling | Random points, none closer than a set distance | tree line seeds, by rejecting a candidate too near a kept one (`tree_lines.py:316`) | use for anything scattered that must not clump; compare every pair only for small counts | [Supersampling: Poisson disk](https://en.wikipedia.org/wiki/Supersampling) |

## Runs, routes and parks

| Term | What | Today | Fit | Source |
| --- | --- | --- | --- | --- |
| Multi-source shortest path on a cost field | One Dijkstra from all the exits gives every cell its cheapest way out | tree lines, once per run on a 2 m grid (`tree_lines.py:312`) | use for any "best way down" question; put the rule in the cost, not in special cases | [scipy dijkstra, `min_only`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.csgraph.dijkstra.html) |
| Configuration space obstacle | Grow each obstacle by its own radius, then plan for a point | tree lines round rocks: a disc per solid rock, the distance to its edge read as a trunk's (`tree_line_rocks.py`) | use when an obstacle is wider than a trunk; every search must reach out to the largest radius | [Motion planning: configuration space](https://en.wikipedia.org/wiki/Motion_planning#Configuration_space) |
| Moguls from skier turns | Bumps grow where riders turn, about 5.7 m apart, wider where they go faster | turns laid along simulated riders' paths, then counted (`mogul_turns.py`); on groomed runs the traffic density itself, times pitch (`afternoon_bumps.py`) | use: bumps follow traffic and pitch, never a hand-painted patch | [Physics Today: ski moguls](https://physicstoday.aip.org/quick-study/the-surprising-motion-of-ski-moguls) |
| Active walker model | Walkers lean toward the tracks earlier ones left, so a few strong lines form with quiet ground between | a bowl's own riders, in waves (`bowl_riders.py`) | use where many people pick their own way and no line is mapped; the pull and the spread are taste, so look at a picture | [Helbing: human trail systems](https://arxiv.org/abs/cond-mat/9805158) |
| Morphological opening | What is left of an open area once a disc of a set width has been slid over all of it; the rest is too narrow | chutes: steep strips under 24 m between rock or cliff (`mogul_turns.straight_ground`) | use for any "narrower than" question; walls of scattered trees make every gap narrow | [Opening (morphology)](https://en.wikipedia.org/wiki/Opening_(morphology)) |
| Park layout as data | Features placed by distance down the run and offset across it | `resorts/<slug>/parks.json`, checked and placed by `parks.py`; the game owns the jump shapes | use: `at` and `offset` survive small OSM edits | `docs/pack-format.md` > Terrain parks |
| Generate and test | Propose a candidate, let a test function that owns the rules accept or reject it, propose again | a generated park: `park_gen.py` proposes a spot and size, the game's own park check builds and rides it (`park_check.py`). Trail signs: the game's rule picks and stands every one (`sign_gen.py`) | use when another program owns the numbers: ask it, never copy them (`unity_tool.py` fetches and builds it at a pinned commit). Ask about the whole result again at the end | [PCG survey](https://arxiv.org/html/2410.15644) |
| Record linkage | Pair two lists by weighted evidence into match, possible match and no match | the trail list's parks to OSM runs: placed, estimated or not placed (`park_find.py`); one run spelled two ways, by its letters and by distance (`run_names.py`) | use for any "which run is this" question where names alone fail; a possible match is never shown as a fact | [Record linkage](https://en.wikipedia.org/wiki/Record_linkage) |
| Sign places from run lines | A sign stands far enough before the choice to be read and acted on (decision distance), where a rider coming down can see it (sight line) | tops of lifts, splits and run tops, found from the runs and stood by the Unity game's rule (`sign_gen.py`), marked `estimated`. A bowl drawn as an outline has no line, so that rule rides downhill from each lift's top to find the way in | use, and keep the rule in one place. It places what the runs imply, not what stands there: report the share of runs it names (line 24) | the Unity repo's `docs/dev/world.md` > Trail signs |
| OSM guideposts as ski signs | Take real sign positions from `information=guidepost` | not used. Measured Dec 29 on `built.json`: Vail has 15 information nodes, 0 within 30 m of a downhill run; Chamonix 309, 38 near one, 1 with a ski or piste tag, and those nearest the runs are mostly hiking posts | skip: look again if a resort's own mappers add ski signs | [OSM: guidepost](https://wiki.openstreetmap.org/wiki/Tag:information=guidepost) |

## Output and repeatability

| Term | What | Today | Fit | Source |
| --- | --- | --- | --- | --- |
| Lossless PNG at top compression | Pillow's `optimize` makes the file as small as it can, at level 9 | every tile (`packwriter.py:49,68`) | use: the RGB bytes are data, so a lossy format would corrupt heights and masks | [Pillow: PNG](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html) |
| Reproducible archive | Fixed timestamps and sorted names, so the same files give the same hash | `zip_pack` (`publish_pack.py:82`); `content_key` (`:98`) also leaves out the build stamps, so an unchanged pack is not republished | use: a new stamp or a time in a pack file must stay out of `content_key` | [reproducible-builds.org](https://reproducible-builds.org/docs/archives/) |
| Seeded generator per stage | A fixed seed gives the same stream on the same numpy build | `default_rng` with a fixed seed or the run's OSM id (`traffic.py:451`, `tree_lines.py:319`) | use, never unseeded. numpy may change a stream in a feature release, so a numpy upgrade can change packs | [numpy compatibility policy](https://numpy.org/doc/stable/reference/random/compatibility.html) |

## Finding and fetching data

| Term | What | Today | Fit | Source |
| --- | --- | --- | --- | --- |
| Data provenance | Keep where each input came from, when, and under what terms | Credits with licences (`resort.py:662`), checked by the report (`pack_report.py:767`). Request key and fetch time per file (`fetch_index.py:52`). Source and tier per layer (`build_pack.py:1529`). The credits give the photo year; report line 6 gives the flight dates when they are out of season (BUG-312) | use; a year alone hides the season | [W3C PROV primer](https://www.w3.org/TR/prov-primer/) (summary only) |
| Fitness for use | Pick a source by whether it suits the job, not only by age | Lidar: cover, then year, then density (`resort.py:525`), with leaf-on or leaf-off noted (`:577`). Photos: the newest flown May to October per tile, else the newest (`resort.pick_naip`, `naip_dates.py`, BUG-312) | use. Snow in the Nov 2021 photos hid two thirds of Snowbird's lidar crowns; Park City still has 3 of 9 from that flight | [ISO 19157](https://www.iso.org/standard/32575.html) (summary only) |
| Capped backoff with jitter | Wait longer after each failure, up to a limit, with some randomness | One rule file for probe, fetch and gh (`retry.json`, `retry.py:34`, `fetch.ps1:218`). A 4xx is not retried, bar listed exceptions | use, covered: never write a second retry loop | [Amazon Builders' Library](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter) (summary only) |
| Synthetic probe | Make the real request, small, before the big job | One row per route (`tools/ci/probe_hosts.py:167`) plus the resort's own photo items (`:229`). Bodies are checked, not just the status | use; a new source gets a probe of the exact route the build calls | [CloudWatch canaries](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch_Synthetics_Canaries.html) (summary only) |
| Input-keyed cache with stale-if-error | Reuse a file while its request is the same; if a refresh fails, use the last good copy and say so | Key per request (`fetch_index.py:52`), cached parts checked by hash (`tools/ci/raw_cache.py:26`), old copy put back (`build_resort.py:311`) and named in the report (`pack_report.py:995`) | use, covered: a changed request must never reuse an old copy | [RFC 5861](https://www.rfc-editor.org/rfc/rfc5861.html) (summary only) |
| Lazy-loaded cache (cache-aside) | Ask the cache first; on a miss ask the source, then put the answer in the cache | The ETH canopy tiles: the mirror release, then libdrive, then Build pack uploads what the mirror lacked, checked against libdrive's size and SHA1 (`tools/ci/eth_mirror.py` `upload`) | use for whole files that never change, from a host that goes down; data that changes needs an expiry | [AWS ElastiCache](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Strategies.html#Strategies.LazyLoading) |
| Circuit breaker | Stop calling a failing service for a while | None inside a run. The nearest: a mirror that fails 3 runs in a row moves to the back (`tools/ci/build_failures.py:46`) | skip: tries are already capped and the job ends. Look again if one dead host wastes long builds | [Azure pattern](https://learn.microsoft.com/azure/architecture/patterns/circuit-breaker) (summary only) |

## Catching bad data

| Term | What | Today | Fit | Source |
| --- | --- | --- | --- | --- |
| Isolated point filter | Drop a lidar return with too few neighbours | Points the supplier marked as noise go (`build_pack.py` `add_laz`), then any return with 20 m of empty air under it and nothing near it (`stray_returns.py`, BUG-292), in the pack and the far ring. The highest return left wins each cell; the cap at 60 m stays | use, covered: it works up from the ground, so tall forests and tight groups of strays both come out right. Count trees before and after a change so real lone trees stay | [lidR noise filter](https://search.r-project.org/CRAN/refmans/lidR/html/noise_ivf.html) |
| Median absolute deviation (MAD) | Score a value by its distance from the median, so one wild value can't hide itself | Not used | measure: a tall tree against the trees round it. Resorts really do differ, so never fail one just for being unusual | [NIST handbook](https://itl.nist.gov/div898/handbook/eda/section3/eda35h.htm) (summary only) |
| Plausibility limits, warn and fail | A soft limit asks for a look, a hard limit stops the pack | Groomed snow has both (`pack_report.py:76`). Trees have both: under 2,000 per km2 fails (`TREES_PER_KM2_FAIL`, BUG-312), and a truly treeless resort is let through by its config's `treeless` | use: a map with almost no trees is a fail (Drew, Dec 24). 2,000 is a starting guess: Snowbird v10 had 401, the next lowest pack 4,844. Trail signs have both too, on the share of runs named (`sign_checks.py`) | [dbt severity](https://docs.getdbt.com/reference/resource-configs/severity) (summary only) |
| Cross-check of independent sources | Two sources that share no input should roughly agree | Drawn crowns against lidar, log only (`build_pack.py:1407`). Lidar ground against drawn ground, log only and far ring only (`far_trees.py:223`). The main build gathers lidar ground, then deletes it unused (`build_pack.py:326`, `:353`) | use; check pack canopy against WorldCover and ETH, already fetched. A gap is a question, since forests get logged | [WorldCover validation](https://pure.iiasa.ac.at/18981/1/WorldCover_PVR_V2.0.pdf) (summary only) |
| Drift check against the last version | Compare the new numbers with the last release | Moves over 15% stop a publish until accepted (`big_change.py:19`, `:24`), trail signs lost included; a layer's first version is no move | use, covered. It can't see a pack that was always wrong, or one bad bowl | [TensorFlow Data Validation](https://www.tensorflow.org/tfx/guide/tfdv) (summary only) |
| Published benchmark | Compare with what the resort says about itself | Summit, base, vertical, lifts, runs and area (`published.py:544`), report line 21, warns only (`pack_report.py:849`). Its trail list's ratings settle a flat advanced run (`flat_runs.py`) | use, covered: keep it a warning, these are marketing numbers. It can't see trees or snow | `published.py` module notes |

## Missing data

| Term | What | Today | Fit | Source |
| --- | --- | --- | --- | --- |
| Graceful degradation | Lose a source, keep a rideable mountain, say what got worse | Gold, Silver and Bronze per layer (`tiers.py:58`). No lidar: heights from the ETH canopy model (`build_pack.py:365`), no single crowns (`:1228`) | use; every later stage must also know the layer is missing, as the tree lines do (BUG-250: `standing_trees` in `tree_lines.py`) | [AWS REL05-BP01](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel_mitigate_interaction_failure_graceful_degradation.html) (summary only) |
| Imputation flag | Mark each filled-in value as filled | Done for lift towers (`build_pack.py:902`) and parks (`park_find.py:325`). Not for terrain: holes are filled (`build_pack.py:150`) before the report counts them (`pack_report.py:421`), so all 20 reports say 0.00% | use; save the hole share from before the fill | [Survey imputation flag](https://www.understandingsociety.ac.uk/?p=193137) (summary only) |
| Three-valued result | Keep yes, no and unknown apart | Treeline does: measured none is written, not found is left out (`build_pack.py:1541`). Tree lines on a pack with no tree at all: no line, not lines everywhere (BUG-250). Trail signs: some, an empty list (none here), or no block (not asked, so the game works them out) | use: "not measured" is never a pass | [PostgreSQL logic](https://www.postgresql.org/docs/18/functions-logical.html) (summary only) |
| Source map per cell | Record which source filled each cell | One source and tier for a whole layer (`tiers.py:69`). An unreadable lidar file is logged and skipped (`build_pack.py:310`); a missing photo is skipped with no log line (`:392`) | measure: start with one covered share per source in the report. A full map waits for #61 | [USGS seamless 1 m DEM](https://data.usgs.gov/datacatalog/data/USGS:4f34caac-f28f-4ea0-8d82-eafb2b8f9a5d) (summary only) |

## Working at every resort

| Term | What | Today | Fit | Source |
| --- | --- | --- | --- | --- |
| Stratified test set | Pick test cases from each kind that behaves differently | No named set. The refresh can pick every pack, Vail only or Breckenridge only (`tools/ci/refresh_packs.py:18`) | use the five below, and keep one out of the tuning | [scikit-learn split](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedShuffleSplit.html) (summary only) |
| Site-relative thresholds with stable anchors | Set a cut-off from this resort's own data, on ground known to be the same thing | Photo thresholds (`naip_calib.py:64`), treeline (`treeline.py:34`), species height bands (`build_pack.py:1318`), mogul strength (`mogul_turns.py:260`) | use, not fixed numbers. Report when values hit their limits: all 7 do at Snowbird. That alone is not proof, as 6 do at Heavenly, which has 54% canopy | [Invariant feature matching](https://developers.google.com/earth-engine/tutorials/community/pseudo-invariant-feature-matching) (summary only) |
| Sliced metrics | Measure each part, not only the average | Moguls by difficulty (`pack_report.py:519`), trees by height band and compare spot. No number per named bowl | use; moguls, trees and slope per named area, before and after | [TensorFlow Model Analysis](https://blog.tensorflow.org/2018/03/introducing-tensorflow-model-analysis.html) (summary only) |
| Metamorphic test | When the right answer is unknown, test how it should change | A few by hand: an area with no term changes nothing (`tests/test_mogul_turns.py:197`) | use: the same bowl drawn as a line or an area should bump alike. Skip the Hypothesis library until hand cases miss bugs | [Segura survey](https://eprints.whiterose.ac.uk/id/eprint/110335) (summary only) |
| Snapshot test | Compare output with a saved good copy | The synthetic mountain has a byte check for one stage (`.github/workflows/checks.yml:238`) | use on the synthetic mountain; skip for real packs, whose data changes. The drift check covers those | [pytest-regressions](https://pytest-regressions.readthedocs.io/en/latest/api.html) (summary only) |

**Test set:** run the changed stage on these, not five full builds. Always give Imperial Bowl (Breckenridge) its own number; Drew adds more named places as he goes.

- **Vail:** the baseline, bowls mostly drawn as lines.
- **Breckenridge:** bowls drawn as areas, lots of alpine ground.
- **Snowbird:** steep, open and rocky; built from November photos up to v10 (BUG-312). Keep this one out of the tuning.
- **Mount Bohemia:** low, eastern forest, no treeline.
- **Whistler Blackcomb:** no lidar and no NAIP.

## Learned the hard way

Status is from GitHub on Dec 24.

| Card | What happened | Lesson |
| --- | --- | --- |
| #188, closed | The photo route died, and the probe passed because another route on that host worked | Probe the exact route and the exact items |
| #89, closed | A USGS query service broke while its host stayed up | Prefer a plain file download to a query service |
| #198, closed | Rebuilds failed on hosts they never call | Require only what this run needs |
| #478, closed | Stray returns became 49 to 60 m trees, one in a terrain park | A cap hides a bad value, it doesn't remove it |
| #83 and #161, closed | Main groomers rode as ungroomed snow | Check a layer against the runs it serves |
| #57, closed | Lifts had no towers because OSM had none | Fill the gap in the stage, and mark it |
| #55, open | Big Sky has 3 times Vail's rock share; a later comment says most is real alpine rock | Compare like ground with like |
| #391, closed | Tree lines crashed on three resorts when a measure was missing | "Not measured" is a normal answer |
| #398 | With no lidar, tree lines skipped the forest and trunk checks: a third of Whistler's were on open snow | A missing input must not switch a safety check off |
| #399, open | Aspen keeps 1.6 of 276 km of tree lines; cause not known | Report how much a filter throws away |
| #374, closed | A mogul change tuned on Vail took Imperial Bowl from 0.80 to 0.03 | Test other kinds of resort, and measure the bowl by name |
| #114, closed | Vail drew 30 to 40% less canopy than the lidar | Tie a look change to a measured target |
| #31, open | Breckenridge lacked trees; a later check found them back, and a look in game is left | Recheck on the newest pack first |
| #572 | Trail signs were switched on resort by resort in the game, so 19 of 21 had none. Tuned on open Colorado runs, the rule stood 31 of 94 at Mount Bohemia | Run a rule on every pack before calling it general |
| #508, closed | "Too big for the free runner" was never measured. Vail v20 now builds there | Measure a limit before writing it down |

Left out on purpose: **data contracts**, already covered by `contract/pack-contract.json` and `contract.py`, and **a data quality platform**, since the report and `big_change.py` do that job.
