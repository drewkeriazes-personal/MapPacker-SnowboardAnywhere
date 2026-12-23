# Moguls from simulated rider turns (FEAT-684)

Research and prototype card (#309). The question: can the moguls grow out of the same rider simulation that draws the
traffic map (FEAT-379), where riders turn and what each turn does to the snow, instead of a per-run `mogulScore`
painted along each corridor? Measured on Vail v10 (pack build `20261125T165832Z-503a2e`, pipeline `fe446d9`) with this
repo's `main` (908bdf4) on 2026-12-11. The prototype is on the branch `issue-309-mogul-traffic-proto`, under
`research/feat-684/` (not for merging).

**Short answer: build level a now. Take the mogul strength from a turn field laid along the traffic map's own riders,
times the slope window and the open-snow masks, in place of `mogulScore` painted along the run lines. Skip level b.
Keep level c (a real erosion sim) as a later option: it works, but costs hours of bake and a game change.**

- Level a fills the open snow riders use between and beside the run lines (FEAT-150) by itself: Vail's mogul fields go
  from 106 ha to 343 ha, 98 ha of it between runs, where `main` has 0.4 ha. It costs about 20 s of build on Vail,
  reuses the traffic riders exactly, and changes only `moguls/` and the stage order (no format change, no game change).
  It also makes FEAT-607's term moot: on Vail FEAT-607 moves the field area by 0.4 ha.
- Level b has nothing to bake. The turn phase down the fall line is noise (a random walk, as Bahr et al. predict),
  the riders' line direction is 25 degrees off the fall line at the median while level c's bumps organise along it,
  and the turn length needs a speed the traffic sim does not have.
- Level c grows a staggered field of discrete bumps that creeps uphill, from nothing but Bahr's turn rule. On Vail it
  would take about 6 h (the 106 ha of `main`'s fields) to 20 h (level a's 343 ha) of single-threaded Python, about
  2 to 7 MB of pack (8-bit, 1 cm steps), and a game change to read a height texture instead of synthesising bumps.

## Sources

- D. B. Bahr, W. T. Pfeffer, R. C. Browning, "The surprising motion of ski moguls", Physics Today 62(11), 2009
  ([link](https://physicstoday.aip.org/quick-study/the-surprising-motion-of-ski-moguls), read in full). Skiers
  "turn and scrape the snow on the downhill side of the moguls they encounter. In so doing, they push snow down the
  mountain and pile it onto the uphill side of the following mogul." Each turn moves "about 1 cm or so for
  hard-packed snow"; with random turn phases the bumps grow as the square root of the skier count, about 100 skiers to
  a 0.1 m proto-mogul; "once the proto-moguls have formed, skiers tend to turn on the downhill side", which orders
  them into "the classic checkerboard pattern". Spacing "approximately 5.7 m" (Riflesight Notch, Winter Park), with
  l proportional to the turn radius and to v^2/g, so longer at the bottom of a field. Migration "roughly 0.08 m/day",
  "about 10 m uphill over the course of a season". It gives no simulation method or per-pass numbers.
- H. Fukaya, M. Shinya, M. Shiraishi, "A Computational Mogul Model for Graphics Application", IIEEJ technical
  report 10.06, 2011 ([J-STAGE](https://www.jstage.jst.go.jp/article/wiieej/10.06/0/10.06_5/_article/-char/en)). Only
  the abstract was readable: the PDF returned HTTP 502 twice. The abstract describes a simplified, procedural
  simulation of skiers following similar traces that grind, transport and slip snow down the slope. No numbers from it
  are used here.

## The turn field

`traffic.simulate` walks about 10,000 riders in 4 m steps, and its `TURN_DEG` / `TURN_L` swing each step's deposited
direction over an 18 m half period: a spread, not turns. The prototype (`research/feat-684/turns.py`) runs the same
loop with the same seed and rng draws, and keeps each rider's path. Proof that they are the traffic map's riders: the
paths' steps, accumulated and encoded with `traffic.accumulate` and `traffic.encode`, give the pack's `traffic/`
density byte for byte (`check_paths.py`: B channel equal in 100% of cells).

Along each path it lays one turn per bump: an apex every `lam` m, alternating edge, 0.2 `lam` off the path. `lam` is a
speed proxy (the path's own drop per metre, relaxed over 30 m so speed carries out of a pitch) times a per-rider
lognormal (sigma 0.15: ski length, ability), scaled so a 25 degree pitch gives Bahr's 5.7 m and clamped to the game's
4 to 7 m (`Moguls.cs` `MOGUL_TURN_MIN` / `MAX`). On Vail: 10,040 riders, 5.51 M path steps, 5.39 M turns; 8 s field,
4 s riders, 5 s turns, 2 s grid. Two runs give the same apexes (sha256 of the array `8c2ad12095832c58` both times).

Per 4 m cell, blurred with the traffic map's 5 m kernel: turn count, mean `lam`, the mean line direction and its
coherence, and the turn phase down the fall line with its coherence.

## Q1. What it looks like on the four runs

Each picture: `main`'s `moguls/` strength, FEAT-607's, level a's (magenta over the hillshade, run lines white), then
level a's turn length (blue 4 m to yellow 7 m) with the line direction ticks (length is coherence).

![Steep and Deep](../images/feat-684-plan-steep-and-deep.jpg)
![Milt's Face](../images/feat-684-plan-milts-face.jpg)
![Prima](../images/feat-684-plan-prima.jpg)
![Inner Mongolia Bowl](../images/feat-684-plan-inner-mongolia.jpg)

| area (box in the views) | main ha / mean | FEAT-607 ha / mean | level a ha / mean | level a between runs | turns per 100 m2 | `lam` p10 / p50 / p90 |
|---|---|---|---|---|---|---|
| Steep and Deep | 1.7 / 0.44 | 1.7 / 0.51 | 6.2 / 0.31 | 2.0 ha | 13.5 | 4.0 / 4.7 / 6.6 m |
| Milt's Face | 3.1 / 0.41 | 3.1 / 0.44 | 13.5 / 0.26 | 3.9 ha | 8.8 | 4.0 / 4.6 / 5.9 m |
| Prima (four runs) | 5.3 / 0.49 | 5.3 / 0.50 | 8.5 / 0.21 | 0.7 ha | 15.9 | 4.0 / 4.2 / 5.7 m |
| Inner Mongolia Bowl | 5.0 / 0.37 | 4.9 / 0.33 | 19.3 / 0.24 | 5.4 ha | 6.3 | 4.0 / 4.1 / 4.9 m |

A field is a cell over 0.05 (`build_pack.py`'s own log line). "Between runs" is past every run's ridden half-width
plus 2 m (`traffic.py`'s `hw`). What shows:

- Milt's Face and Inner Mongolia fill the face between the lines, where `main` leaves smooth lanes (FEAT-150).
- Steep and Deep: level a's strongest bumps sit east of the run line, where the traffic sends its riders, and the
  run's own upper line is weaker than in `main`. That is the traffic model's off-piste fan (FEAT-389 Q4 saw the same:
  riders fanned over a wide open width read as a low density), not the turn rule.
- Prima: level a follows Brown's Face and Prima Middle but is weaker on them (mean 0.21 against 0.49), since
  `mogulScore` gives the expert runs 1.0 and the turn field has no difficulty term.
- `lam` sits on its 4 m floor for most cells: the path's drop is the rider's, and a rider crossing the slope drops
  less than the fall line. The proxy is not calibrated (see Q3 b).

## Q2. Strength from traffic

Level a's strength: the turn count saturated the way `traffic.encode` saturates density
(`1 - exp(-sqrt(c / c_ref))`, `c_ref` the 90th percentile over the cells that could bump), times
`moguls.slope_window`, the open snow (no corduroy, canopy softened like `soften_mask`, no rock or scree) and the
grooming reports' term of the nearest run (`run_mogul_score`'s `g`). Over Vail:

| | fields | mean | over 0.3 | between runs |
|---|---|---|---|---|
| main (`mogulScore` painted) | 106.0 ha | 0.40 | 65.9 ha | 0.4 ha |
| FEAT-607 (density term for the lift-top flag) | 106.4 ha | 0.40 | 65.9 ha | 0.4 ha |
| level a (turn field) | 342.7 ha | 0.28 | 124.3 ha | 98.5 ha |

Level a and `main` overlap on a quarter of their joint area (IoU 0.25; correlation 0.22 over it). Of level a's extra
area, 153 ha is inside a run's ridden width but outside `main`'s narrow painted corridor (125 ha advanced, 21 ha
intermediate), and 99 ha is between runs (70 ha advanced, 26 ha intermediate). `main` has 16 ha level a does not,
mostly advanced corridors where few simulated riders go.

Does it beat `mogulScore`? In kind, yes: it puts bumps where the riders are, fills bowls without a per-run rule, and
gets ungroomed blues (FEAT-149) for free. FEAT-607 changes too little to matter beside it (the same field to 0.4 ha),
so level a supersedes it. Two things to tune before it ships, both a look in the game: the overall amount (3.2 times
`main`'s area at a lower mean), and the off-piste fan that thins Steep and Deep's line (FEAT-389 Q4 already names it).

## Q3. Shape from the sim

### a. Strength only

Above. Build cost on Vail: the riders already run in stage 13; reusing them costs the turn layout and grid, about
7 s, or about 20 s run on its own. Pack: `moguls/` is the same format; Vail's set goes from 0.39 MB to 0.95 MB (more
area). Needs the traffic riders before the mogul paint: the FEAT-389 / FEAT-606 rough pass at stage 7b, which reads
only files on disk by then (`docs/research/build-order.md` Q2). The mogul paint would move with it.

The game stills (Unity, this PC's GPU, `tools/unity_spots.mjs vail --packs <dir> --compare <dir>`, February at 13:00, clear, eye camera at
1.7 m looking down the fall line from 30 m above each area's strongest level a cell; `main` above, level a below; the
variant pack is v10 with only `moguls/` replaced by level a's strength, upsampled to 2 m):

![Milt's Face in the game](../images/feat-684-unity-milts-face.jpg)
![Steep and Deep in the game](../images/feat-684-unity-steep-and-deep.jpg)
![Prima in the game](../images/feat-684-unity-prima.jpg)
![Inner Mongolia Bowl in the game](../images/feat-684-unity-inner-mongolia.jpg)

Milt's Face and Steep and Deep gain bumps across the foreground where `main` is smooth; Prima and Inner Mongolia
change little at this spot.

### b. Strength plus per-cell parameters

Nothing worth baking yet:

- **Row phase.** Over the 3,132 field cells with 20 turns or more, the phase coherence's median is 0.19, against 0.17
  for random phases (`sqrt(pi / 4n)`). No signal: riders start their turns at random, and order comes only from the
  feedback Bahr describes (riders turning on bumps already there). Only a sim with that feedback (level c) has a
  phase to bake.
- **Line direction.** In the fields, the riders' mean direction is 22 (main's fields) to 25 (level a's) degrees off
  the 30 m fall line the game's bumps follow (`MOGUL_FALL_D`) at the median, over 20 degrees in more than half the
  cells. But level c's bumps organise with their wave vector 7 to 20 degrees off the fall line, not along the
  riders' mean direction. Turning the game's lines to the traffic direction has no support.
- **Coherence (zipper against staggered).** 0.83 to 0.99 everywhere: riders on one run go one way. It does not tell
  a zipper line from a staggered field.
- **Wavelength.** Needs a speed; the traffic sim has none (constant 4 m steps), and the proxy above sits on the 4 m
  floor. A real speed means a physics rider per path, a much bigger card than this one.

### c. Erosion and deposition on a fine heightfield

`research/feat-684/levelc.py`: a 0.5 m bump height over a 400 x 250 m box on Milt's Face (400,000 cells, 3.9 ha of
field), flat at the start. Each pass is one rider: a traffic path through the box (292 of them, drawn with
replacement, so busy lines are ridden more), offset sideways by N(0, 3 m), a turn every `lam` (5 m median, sigma 0.15,
4 to 7 m). Bahr's rule: each turn scrapes 1 cm (a 0.75 m Gaussian) times level a's strength and drops it half a `lam`
down the fall line, on the next bump's uphill side; each apex moves within +-30% of `lam` along and across the path to
where the bumps fall away downhill fastest (plus noise, so a flat field turns at random). Every 200 passes the snow
settles (a light blur) and faces steeper than 0.7 relax.

![level c after 3,000, 10,000 and 20,000 passes](../images/feat-684-levelc.jpg)
![level c after 20,000 passes, 150 x 100 m](../images/feat-684-levelc-zoom.jpg)

| passes | time | bump RMS | p99 height |
|---|---|---|---|
| 1,000 | 12 s | 0.007 m | 0.02 m |
| 3,000 | 45 s | 0.013 m | 0.05 m |
| 10,000 | 163 s | 0.033 m | 0.12 m |
| 20,000 | 279 s | 0.056 m | 0.21 m |

What came out: a staggered field of discrete bumps (the zoom), spaced 3.5 m down the fall line with the wave vector
7 to 20 degrees off it, drifting 2.25 m uphill between 10,000 and 20,000 passes (cross-correlation 0.67). Height grows
about linearly once the feedback takes hold (about 1 cm per 1,000 passes), so 0.6 m bumps need about 60,000 passes.
Without the sideways offset and search (the first run), riders cut ruts along their 292 fixed paths instead
([picture](../images/feat-684-levelc-ruts.jpg)): the field needs riders that pick their line from the bumps, as Bahr
says. The 3.5 m spacing is short of Bahr's 5.7 m; the deposit distance and footprint set it and are untuned.

Bahr's 0.08 m a day against 2.25 m per 10,000 passes puts this field at about 350 riders a day, and his 10 m a season
at about 44,000 passes, the same order as the passes the height needs. A model number, not a measurement, but the
two agree.

Cost on Vail:

- **Bake.** 14 ms a pass over a 10 ha box, 60,000 passes: about 14 minutes a box. Vail's fields are 106 ha (`main`)
  to 343 ha (level a); at the prototype's 3.9 ha of field per box that is about 27 to 87 boxes, 6 to 20 h of
  single-threaded Python. Boxes are independent, so 8 cores make it about 1 to 3 h; a compiled inner loop (numba) would
  cut it further.
- **Pack bytes.** The bump height as an 8-bit PNG (1 cm steps) costs about 10 kB a hectare for the
  20,000-pass field, and 19 kB with its heights scaled to 0.6 m at the 99th percentile (16-bit mm: 51 kB): 2.0 MB for 106 ha or 6.6 MB for 343 ha, 0.7% to 2.2% of Vail's 294 MB zip (16-bit: 5 to
  17 MB).
- **Game.** A 0.5 m R8 texture is 256 kB per 256 m tile, streamed with the terrain like `fine/`; all of Vail's fields
  at once would be 4 to 14 MB. One bilinear fetch per sample is cheaper than `Moguls.mogulEval` (four pattern regions,
  two or three line evaluations and hashes each), in the physics and the shader. But the game must change: a new
  optional pack set, `PackBumps` and the terrain shader reading it in place of `Sim.Moguls`, the creep and the season
  applied to a baked field (below), and the absorb and ghost lines checked against it.

## Q4. Rider lines

The game's bumps line up down the local fall line (`Moguls.cs`, `MOGUL_FALL_D` 30 m), and the absorb (FEAT-483,
`Sim.BumpAbsorb`) works on any bump field, so level a changes nothing for a rider. The simulated riders' lines are 22 to
25 degrees off that fall line at the median, so a rider following a traffic line crosses the game's bump lines rather
than riding their troughs. Level c's bumps organise near the fall line whatever the riders' mean direction, so a baked
level c field would keep the game's alignment, and a rider who picks the troughs rides them by construction (that is
how the field formed). Ghost lines (the TS game's `tools/ghost_lines.mjs`, a steering bot over the physics) would ride a level c
field like any terrain; nothing in them reads the mogul pattern.

## Q5. Determinism and the day

- Pure: level a reuses `traffic.SEED`'s stream and its own seed (684); two runs give the same apexes. Level c is
  seeded too (684); the same pack gives the same field.
- The day: the game creeps the bumps uphill `MOGUL_CREEP_M_PER_DAY` (0.08 m, Bahr's own figure) by shifting its
  pattern's down-fall-line coordinate (`creepM` in `Moguls.mogulHeight`). Level a keeps that as it is. A baked level c
  field can take the same creep by sampling it shifted uphill along the fall line (the sim itself moves bumps uphill as
  a pattern, so a shift is a fair stand-in for a season's days), and the moguls-season rebuilds can scale its height as
  they scale the strength now.

## Constraints kept

Nothing under `pipeline/` changes in this PR (docs and images only), so `trees/`, `stands/`, `cover/`, `canopy`,
`farTrees/` and `traffic/` cannot change. Level a needs no format change: `moguls/` keeps its meaning (strength 0..1).
Level c would add an optional set, with packs without it read as today.

## Recommendation and follow-ups

Level a. Proposed cards, filed once Drew picks:

1. **MapPacker: mogul strength from the turn field** (supersedes FEAT-607, closes FEAT-150's bowl gap on its own).
   Lay turns along the traffic riders and paint `moguls/` from them, after FEAT-606's rough pass at stage 7b. Done when
   synth and Vail build, trees and traffic unchanged, and Drew has judged stills and a ride on the four areas. Tune the
   amount (Vail 343 ha against 106 ha) and the off-piste fan at Steep and Deep there.
2. **SnowboardAnywhere_Unity, under EPIC-21: check the game on level a's packs** (no code expected; stills and a ride
   on the refreshed packs, like FEAT-518).
3. Later, only if Drew wants real bump geometry: **level c** as a MapPacker card (a compiled, per-box sim; an optional
   height set) and a linked Unity card (read the set in `PackBumps` and the shader, creep by shift).

Level b gets no card: nothing in it carries signal today.

## Built: FEAT-687 (level a in the pipeline)

`pipeline/mogul_turns.py`, stage 14 of the pack build, on the riders stage 13 already walks (`traffic.simulate`
records their paths without drawing from the rng). Measured on a Vail build from this repo's `main` (61ee98e) against
the same build with the change, both on 2026-12-12; only `moguls/` and `meta.json`'s build stamp differ.

What changed from the prototype above:

- Turn count blurred over 8 m, not the traffic map's 5 m: at 5 m a bowl's quiet side showed each of its few
  simulated riders as a rut of bumps (the riders are a sample of a season's traffic, not its lines). It adds area
  in the faint fringe: 332 ha to 398 ha over 0.05, 98 ha to 110 ha over 0.3.
- Each run's term (`moguls.run_turn_term`, grooming term times difficulty, blue 0.5 of a black) holds inside the
  run's ridden width and gives way to the open snow's over 9 m past it, so a groomer's shoulders bump while its
  corduroy stays smooth. Greens, cat tracks (the traffic map's own track call and road names), terrain parks,
  other piste types and a lift's queue (30 m round its bottom station) keep none. No grooming reports: blues keep
  none (FEAT-149's Atzmannig comment).

| Vail | main | FEAT-687 |
|---|---|---|
| fields (over 0.05) | 100.1 ha, mean 0.43 | 397.9 ha, mean 0.24 |
| over 0.3 | 66.5 ha | 110.5 ha |
| between runs | 0.4 ha | 164.4 ha |
| groomed steep blue and black shoulders (4 to 20 m off the corduroy) | 2.0 ha | 32.6 ha |
| cat tracks / greens / lift queues | 6.1 / 0.0 / 0.2 ha | 0.2 / 0.0 / 0.0 ha |
| ungroomed blue / black / double black, mean over cells at 20 degrees or more | 0.07 / 0.14 / 0.18 | 0.16 / 0.22 / 0.13 |

Share of each area's open, ungroomed snow at 20 degrees or more that is a field: Sun Down Bowl 0.14 to 0.67, Milt's
Face 0.14 to 0.74, Inner Mongolia 0.11 to 0.46, Steep and Deep 0.12 to 0.62, Prima 0.33 to 0.61.

![Steep and Deep, main left](../images/feat-687-steep-and-deep.jpg)
![Milt's Face, main left](../images/feat-687-milts-face.jpg)
![Prima, main left](../images/feat-687-prima.jpg)
![Inner Mongolia Bowl, main left](../images/feat-687-inner-mongolia.jpg)
![Sun Down Bowl, main left](../images/feat-687-sun-down-bowl.jpg)

Quiet runs are weaker than `main` painted them: The Divide 0.32 to 0.09 and Lover's Leap 0.24 to 0.10 along their
lines (few simulated riders against `c_ref`, the 90th percentile), and double blacks as a group sit under the
blues. Steep and Deep's own OSM line runs through trees at 10 degrees, so neither field has bumps on it. Lowering
`mogul_turns.REF_PCT` lifts every field, not only these: 75 gives The Divide 0.13 and 431 ha, 60 gives 0.17 and
453 ha. Left at 90 (what the FEAT-684 pack Drew rode used) until the game stills.

## BUG-240: bowls drawn as area polygons

FEAT-687 lays turns only along the traffic riders, and those riders follow run lines: `traffic.run_samples` skips
OSM area runs. So a bowl drawn as a polygon got almost no turns. I rebuilt `moguls/` from the published packs
themselves (traffic riders plus `build_moguls`, the ground taken from the pack's mask and fine heights). That matches
the published tiles to a mean absolute 0.0004 to 0.0015. On Breckenridge v8 it split Imperial Bowl's 0.03 into a
saturated turn count of 0.06, a kept term of 0.96 and ground of 0.80: the count was missing. `traffic/` inside the
polygon reads 0.03, in v6 and in v8 alike.

The fix seeds each area run that has a term over 0. It gets the 99th percentile of the riders' own count over the cells
that could bump and keep some (Breckenridge 2.8 `c_ref`, Big Sky 2.0, Snowbird 2.2, Vail 2.9), blurred over
`TURN_KERNEL`, under the area's own term. The larger of that and the riders' field is kept, so no cell falls. Every
cell more than 48 m from an area is byte for byte as before on all five packs (Breckenridge, Big Sky, Snowbird, Vail,
Mount Bohemia; Bohemia has no area run with a term).

| Breckenridge area run (term) | v6, Nov 25 (`mogulScore` painted) | v8 (FEAT-687) | BUG-240 |
|---|---|---|---|
| Imperial Bowl (1.0) | 0.80 | 0.03 | 0.63 |
| George's Thumb (1.0) | 0.96 | 0.03 | 0.76 |
| Horseshoe Bowl (1.0) | 0.68 | 0.34 | 0.62 |
| Whale's Tail (1.0) | 0.68 | 0.00 | 0.69 |
| The Dunes (1.0) | 0.54 | 0.02 | 0.55 |
| Beyond Bowl (1.0) | 0.53 | 0.13 | 0.51 |
| Pat's Wonderland (1.0) | 0.57 | 0.05 | 0.39 |
| Peak 7 Bowl (1.0) | 0.39 | 0.05 | 0.47 |
| Contest Bowl / Cucumber Bowl (1.0) | 0.56 / 0.47 | 0.20 / 0.17 | 0.58 / 0.57 |
| Ore Bucket (0.9) / Needles Eye (1.0) | 0.09 / 0.01 | 0.00 / 0.00 | 0.08 / 0.01 |

Ore Bucket, Needles Eye, Xanadu and Art's Bowl stay low, as they were in v6: they are mostly under trees, on
corduroy or too steep or flat (ground 0.01 to 0.16). Breckenridge fields go from 194 ha to 320 ha, Big Sky from 254 ha
to 316 ha (Liberty Bowl 0.03 to 0.43) and Snowbird from 276 ha to 427 ha (its area runs from about 0.00 to 0.18 to 0.42).
Vail goes from 410 ha to 414 ha (Kangaroo Cornice 0.00 to 0.34).

## FEAT-842: riders in the bowls, and chutes that run out

BUG-240's seed was one even count over the whole polygon, so a bowl was as bumpy everywhere as the resort's busiest
line (Drew, from the top of Imperial: "literally moguls the whole way down"). Each bowl now gets riders of its own
(`pipeline/bowl_riders.py`), in waves that lean to the tracks before them (the active walker model, Helbing, Keltsch and
Molnar, [Nature 388, 1997](https://arxiv.org/abs/cond-mat/9805158)); their busiest lines keep BUG-240's level. And on
every run a rider makes no turns down a chute or a pitch too steep for bumps, nor in the runout below it.

Measured by remaking `moguls/` from the published Breckenridge v12 and Vail v18 packs, both sides the same way, with
the tree and rock grids read from the mask tiles:

| Breckenridge area run | mean, before | mean, after | bumps cover, before | after | p10 / p50 / p90 on open 20 to 35 degree snow, before | after | smooth lanes (under 0.15) after |
|---|---|---|---|---|---|---|---|
| Imperial Bowl | 0.63 | 0.30 | 86% | 72% | 0.77 / 0.81 / 0.81 | 0.01 / 0.36 / 0.69 | 28% |
| George's Thumb | 0.76 | 0.34 | 97% | 81% | 0.80 / 0.81 / 0.81 | 0.02 / 0.40 / 0.68 | 29% |
| Horseshoe Bowl | 0.62 | 0.40 | 84% | 81% | 0.73 / 0.81 / 0.81 | 0.19 / 0.56 / 0.79 | 8% |
| Whale's Tail | 0.69 | 0.45 | 91% | 84% | 0.81 / 0.81 / 0.81 | 0.08 / 0.55 / 0.82 | 15% |
| The Dunes | 0.55 | 0.16 | 72% | 49% | 0.80 / 0.81 / 0.81 | 0.00 / 0.18 / 0.58 | 45% |
| Beyond Bowl | 0.51 | 0.30 | 83% | 75% | 0.66 / 0.81 / 0.81 | 0.03 / 0.45 / 0.75 | 22% |
| Pat's Wonderland | 0.39 | 0.14 | 58% | 38% | 0.73 / 0.81 / 0.81 | 0.00 / 0.19 / 0.66 | 45% |
| Peak 7 Bowl | 0.47 | 0.15 | 68% | 47% | 0.77 / 0.81 / 0.81 | 0.01 / 0.19 / 0.65 | 44% |
| Contest Bowl | 0.58 | 0.26 | 83% | 75% | 0.71 / 0.81 / 0.81 | 0.11 / 0.32 / 0.68 | 16% |
| Cucumber Bowl | 0.57 | 0.30 | 82% | 72% | 0.73 / 0.81 / 0.81 | 0.08 / 0.47 / 0.74 | 16% |
| Ore Bucket | 0.08 | 0.04 | 18% | 13% | 0.59 / 0.72 / 0.73 | 0.00 / 0.22 / 0.64 | 37% |
| Needles Eye | 0.01 | 0.00 | 1% | 1% | 0.67 / 0.81 / 0.81 | 0.02 / 0.17 / 0.37 | 43% |

Imperial by height, top to bottom, mean on its open snow: 0.77, 0.77, 0.79, 0.78, 0.78 before; 0.20, 0.38, 0.39, 0.38,
0.34 after. More than 56 m from every area, 0.12% of Breckenridge's cells and 0.18% of Vail's changed, all downward
(0.4 ha and 0.6 ha by more than 0.1): the chutes and runouts. Every other cell there is byte for byte as before.
Breckenridge's fields go from 319 ha to 265 ha (205 ha to 116 ha over 0.3), Vail's from 419 ha to 417 ha.

![Imperial Bowl, before left](../images/feat-842-imperial-bowl.jpg)
![Whale's Tail, before left](../images/feat-842-whales-tail.jpg)
![Prima, before left](../images/feat-842-prima.jpg)
![Milt's Face, before left](../images/feat-842-milts-face.jpg)
![Peak 7 Bowl's Y chutes, before left](../images/feat-842-y-chute.jpg)

Not found in any source, so taste calls: how long a runout is (`RUNOUT`, 50 m), how far riders spread (`DRIFT`), how
hard tracks pull (`TRAIL`), and how much the wind takes off a bare top (`WIND`).
