"""FEAT-059: where moguls form.

Moguls come from skier and rider traffic on ungroomed snow, so a run gets a score from how often the
resort grooms it (the nightly reports), its difficulty, the slope along it, its aspect and how close it
is to a lift top. Cat tracks, roads, terrain parks, glades and anything flatter than about 12 degrees never score.
The score goes in features.json (`mogulScore`); the pack's field comes from the traffic riders' turns
(mogul_turns.py, FEAT-687), times the per-cell slope window and each run's run_turn_term, and the client
turns that amplitude into bumps.

Research in GitHub issue #92: bumps about 5.7 m apart, fields on north-facing and never-groomed
steeps, groomed blues flat. OSM `piste:grooming=mogul` is a definite yes.
"""
from __future__ import annotations

import math
import re

import numpy as np

NO_MOGUL_NAME = re.compile(r"road|catwalk|cat track|traverse|cutoff|access|skiway", re.I)
# a park's jumps and rails are shaped and kept smooth ("Golden Peak Terrain Park"; Vail's Gorky and Snag Park are runs)
TERRAIN_PARK = re.compile(r"terrain ?park|snow ?park|fun ?park|half ?pipe|superpipe", re.I)

DIFFICULTY_TERM = {"expert": 1.0, "advanced": 0.9, "freeride": 0.8, "extreme": 0.6}


def _smoothstep(e0: float, e1: float, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def slope_window(slope_deg):
    """0..1 weight for bump formation by slope: none below 15 deg (no forced turns), full 20 to 35,
    none above 40 (chutes and rock). Works on arrays and scalars."""
    s = np.asarray(slope_deg, dtype=np.float32)
    w = _smoothstep(15.0, 20.0, s) * (1.0 - _smoothstep(35.0, 40.0, s))
    return float(w) if np.ndim(slope_deg) == 0 else w.astype(np.float32)


def groom_term(groom_frac: float | None) -> float:
    """The grooming reports' share of a run's bumps: never groomed in the reports is a bump run; a few nights a season
    (Blue Ox, 3 of 42) knocks the field back; a regular groomer has none. None (no reports) is 0.7."""
    if groom_frac is None:
        return 0.7
    if groom_frac <= 0:
        return 1.0
    return 0.6 if groom_frac <= 0.1 else 0.3 if groom_frac <= 0.3 else 0.0


# FEAT-687: a blue's share against a black's where riders turn (an ungroomed blue is bumped, a black more)
TURN_DIFFICULTY = {"intermediate": 0.5, **DIFFICULTY_TERM}


def run_turn_term(run: dict, groom_frac: float | None, mogul_tag: bool) -> float:
    """How much of the turn field a run keeps inside its ridden width, 0..1 (mogul_turns.py; off every run the open
    snow keeps all of it). The grooming term times a difficulty term: greens, unknown difficulties, cat tracks and
    roads by name, terrain parks and other piste types keep none. A resort with no grooming reports (Atzmannig) has
    no record of which blues are left ungroomed, so its blues keep none: most resorts groom their blues, and
    without that every intermediate would read as a bump run. OSM `piste:grooming=mogul` keeps all."""
    if mogul_tag:
        return 1.0
    diff = run.get("difficulty")
    if run.get("pisteType") or diff not in TURN_DIFFICULTY:
        return 0.0
    name = run.get("name") or ""
    if NO_MOGUL_NAME.search(name) or TERRAIN_PARK.search(name):
        return 0.0
    if diff == "intermediate" and (groom_frac is None or groom_frac > 0.1):
        return 0.0   # a blue groomed more than now and then is a groomer (run_mogul_score's rule)
    return groom_term(groom_frac) * TURN_DIFFICULTY[diff]


def run_mogul_score(run: dict, slope_hi: float, aspect_mean: float | None, groom_frac: float | None,
                    mogul_tag: bool, near_lift_top: bool) -> float:
    """How likely this run carries a mogul field, 0..1.

    slope_hi: the 75th percentile slope (deg) along the centre line (a run's steep pitch, not its
    run-out: Highline averages 15 deg end to end). The per-cell slope window then places the bumps on
    the pitch itself. aspect_mean: downhill direction in degrees
    clockwise from north, None when flat. groom_frac: nights groomed / nights reported, None when the
    resort has no grooming reports. mogul_tag: OSM piste:grooming=mogul. near_lift_top: the run starts
    within 150 m of a lift station (short laps, heavy traffic)."""
    if mogul_tag:
        return 1.0
    if run.get("pisteType") == "snow_park":      # FEAT-822: a park whatever its name (Aspen's Cabin)
        return 0.0
    if run.get("gladed") or run.get("difficulty") in ("novice", "easy", None):
        return 0.0
    name = run.get("name") or ""
    if NO_MOGUL_NAME.search(name) or TERRAIN_PARK.search(name):
        return 0.0
    if slope_hi < 12.0:
        return 0.0
    g = groom_term(groom_frac)
    diff = run.get("difficulty")
    if diff == "intermediate":
        d = 0.5 if (groom_frac is None or groom_frac <= 0.1) else 0.0   # a blue left ungroomed (Whistle Pig)
    else:
        d = DIFFICULTY_TERM.get(diff, 0.0)
    s = float(_smoothstep(12.0, 18.0, slope_hi) * (1.0 - _smoothstep(38.0, 45.0, slope_hi)))
    if aspect_mean is None:
        a = 0.85
    else:
        off_north = abs((aspect_mean + 180.0) % 360.0 - 180.0)
        a = 1.0 if off_north <= 60.0 else (0.7 if off_north >= 120.0 else 0.85)
    t = 1.0 if near_lift_top else 0.8
    return float(min(1.0, max(0.0, g * d * s * a * t)))


# BUG-065: a field comes in over FIELD_FADE metres (a smoothstep) from FIELD_SPILL past a run's half width, so riding
# into it is gradual (Milt's Face went from flat snow to 0.6 m bumps in about 2 m), and the trees and buildings that
# cut it ramp it down over MASK_SOFT metres instead of stopping it dead. FEAT-687: the run's own term (run_turn_term)
# gives way to the open snow's over the same fade (mogul_turns.py).
FIELD_FADE = 9.0
FIELD_SPILL = 2.0
MASK_SOFT = 6.0
GROOMED_CORE = 7.0   # BUG-067: metres either side of a groomed run's centre line that stay groomed (two or three cat passes)


def groomed_keep(d_groomed: np.ndarray, d_never: np.ndarray, res: float, core: float = GROOMED_CORE) -> np.ndarray:
    """Which cells of the groomed corridors stay groomed (BUG-030, BUG-067), from each cell's distance in cells to the
    nearest groomed and never-groomed centre line: the cells nearer a groomed line than a never-groomed one, and
    always the groomed run's own core strip, `core` metres either side of its line. Without the core a groomer that
    runs beside or across a bump run (The Slot past Milt's Face and Campbell's at Vail) lost its own centre line to
    the bump run's field: the cat grooms through, so the bumps stop at the strip's edge."""
    return (d_groomed <= d_never) | (d_groomed * res <= core)


def soften_mask(keep: np.ndarray, res: float, soft: float = MASK_SOFT) -> np.ndarray:
    """0..1 float mask from a boolean one: 0 where `keep` is False, rising (smoothstep) to 1 about `soft` metres in
    from its edge. A box filter `2 * soft` wide reads 0.5 on a straight edge and 1 `soft` metres in."""
    from scipy import ndimage
    k = keep.astype(np.float32)
    n = max(3, int(round(2 * soft / res)) | 1)
    near = ndimage.uniform_filter(k, size=n, mode="nearest")
    return (k * _smoothstep(0.5, 1.0, near)).astype(np.float32)


def paint_field(target: np.ndarray, pts, half_width: float, value: float, res: float, x0: float, y1: float,
                edge: float = 3.0, smooth: bool = False) -> None:
    """Paint `value` along a polyline corridor into a raster (row 0 = north, x0 west edge, y1 north edge),
    fading to 0 over the outer `edge` metres (linearly, or a smoothstep with `smooth`), keeping the max with
    what is already there."""
    H, W = target.shape
    hw = max(1, int(math.ceil(half_width / res)))
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        length = math.hypot(bx - ax, by - ay)
        steps = max(1, int(length / (res * 0.7)))
        for s in range(steps + 1):
            t = s / steps
            x = ax + (bx - ax) * t
            y = ay + (by - ay) * t
            c = (x - x0) / res
            r = (y1 - y) / res
            ci, ri = int(c), int(r)
            r0, r1 = max(0, ri - hw), min(H, ri + hw + 1)
            c0, c1 = max(0, ci - hw), min(W, ci + hw + 1)
            if r1 <= r0 or c1 <= c0:
                continue
            rr, cc = np.ogrid[r0:r1, c0:c1]
            dist = np.hypot((rr + 0.5 - r) * res, (cc + 0.5 - c) * res)
            w = np.clip((half_width - dist) / max(edge, 1e-6), 0.0, 1.0)
            if smooth:
                w = w * w * (3 - 2 * w)
            w = w * value
            target[r0:r1, c0:c1] = np.maximum(target[r0:r1, c0:c1], w.astype(target.dtype))
