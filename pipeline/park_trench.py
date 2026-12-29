"""FEAT-825: a halfpipe's dirt in the 1 m heights: a trench between two rims that runs straight down the hill.

`trenches(pack_dir, meta, features)` -> {osmId: Trench} for every run with one within `REACH` m of its line. Each run is
read as a swath profile (heights along the line by offset from it), the hill's own cross slope taken out. A trench is
where both rims stand over the floor and over the hill outside them for `LENGTH` m on end (morphological opening).
A road cut into a side hill has the same trench but runs across the slope, a couloir is far steeper than a pipe, and a
gully mostly has no rims.

Only a hit says something. Most parks are built of snow alone and leave no dirt: over 15 resorts this finds Freeway's
pipe, no other park, and one false alarm, an unnamed way at Chamonix (the numbers are on #486).

    python pipeline/park_trench.py <pack_dir>      the runs with the highest rims, below MIN_HEIGHT too
"""
import json
import os
import sys
from dataclasses import dataclass

import numpy as np
from scipy import ndimage

from pack_geom import Heights
from parks import Line, centre_line

MIN_HEIGHT = 2.0           # m; a guess from one known pipe: Freeway 3.97, the next best run at 14 US and Canadian resorts 1.76
LENGTH = 60                # m it holds for: the dirt is shorter than the 150 m of snow built on it
GAP = 16                   # m of it that may be missing: a road crosses Freeway's
HALF = range(11, 19)       # m from the middle to a rim's crest; the snow pipe between them is about 20 m wide
SHOULDER = 12              # m from a crest out to the hill beside it
REACH = 30                 # m from the run's line to the trench's middle: a line is drawn by hand
GRADE = 0.10, 0.45         # rise over run down the trench: a competition pipe has 0.32 (18 degrees), a couloir 0.7 and up
MAX_CROSS = 0.5            # the hill's cross slope as a share of that: over it the trench runs across the hill
STEP = 4                   # m between the profiles compared
SIDE = REACH + HALF[-1] + SHOULDER
MISSING = -9.0


@dataclass(frozen=True)
class Trench:
    height: float          # m, the lower rim over the floor, or twice its height over the hill outside if that is less
    at: int                # m down the run to the middle of its best stretch
    offset: int            # m to the right of the run's line
    width: int             # m, crest to crest


def swath(heights, line):
    """(heights by metre down the line and by offset from -SIDE to SIDE, which metres have every height)"""
    x, y, heading = np.array([line.point(d) for d in range(int(line.length) + 1)]).T
    heading = ndimage.gaussian_filter1d(np.unwrap(heading), 8, mode="nearest")       # so a corner does not fold over
    off = np.arange(-SIDE, SIDE + 1)
    x, y = x[:, None] + np.cos(heading)[:, None] * off, y[:, None] - np.sin(heading)[:, None] * off
    x0, y1 = np.floor(x.min()) - 2, np.ceil(y.max()) + 2
    z = heights.window(x0, y1, int(x.max() - x0) + 4, int(y1 - y.min()) + 4, 1.0)
    void = np.isnan(z)
    if void.all():
        return np.zeros(x.shape), np.zeros(len(x), bool)
    if void.any():
        z = z[tuple(ndimage.distance_transform_edt(void, return_distances=False, return_indices=True))]
    at = [y1 - y - 0.5, x - x0 - 0.5]
    known = ndimage.map_coordinates(void.astype(np.float32), at, order=1, mode="nearest") == 0
    return ndimage.map_coordinates(z, at, order=1, mode="nearest"), known.all(axis=1)


def _held(height):
    """the height each trench keeps for LENGTH m, its middle free to move 1 m a step, gaps up to GAP bridged"""
    h = ndimage.maximum_filter1d(height, 3, axis=1)
    n = GAP // STEP + 1
    h = ndimage.minimum_filter1d(ndimage.maximum_filter1d(h, n, axis=0), n, axis=0)
    return ndimage.minimum_filter1d(h, LENGTH // STEP + 1, axis=0, mode="constant", cval=MISSING)


def measure(z, known):
    """the best Trench of a swath, whatever its height, or None"""
    known = ndimage.minimum_filter1d(known.astype(np.uint8), 2 * STEP + 1)[::STEP].astype(bool)
    z = ndimage.uniform_filter1d(z, 5, axis=0)[::STEP]
    if len(z) <= LENGTH // STEP:
        return None
    ground, crest = ndimage.uniform_filter1d(z, 5, axis=1), ndimage.maximum_filter1d(z, 5, axis=1)
    mid = slice(SIDE - REACH, SIDE + REACH + 1)
    floor = ndimage.uniform_filter1d(z, 7, axis=1)[:, mid]

    def beside(a, off):
        return a[:, mid.start + off:mid.stop + off]

    best = None
    for half in HALF:
        out = half + SHOULDER
        left, right = beside(ground, -out), beside(ground, out)
        hill, cross = (left + right) / 2, (right - left) / (2 * out)
        rims = np.minimum(beside(crest, -half) + cross * half, beside(crest, half) - cross * half)
        grade = -np.gradient(ndimage.uniform_filter1d(hill, 7, axis=0), STEP, axis=0)
        height = np.minimum(rims - floor, 2 * (rims - hill))
        height[(grade < GRADE[0]) | (grade > GRADE[1]) | (np.abs(cross) > MAX_CROSS * grade) | ~known[:, None]] = MISSING
        held = _held(height)
        i, j = np.unravel_index(held.argmax(), held.shape)
        if held[i, j] > (best.height if best else 0):
            best = Trench(round(float(held[i, j]), 2), int(i) * STEP, int(j) - REACH, 2 * half)
    return best


def measured(pack_dir, meta, features):
    """[(Trench, run)] of every run that has any, the highest first; none on a pack without the 1 m set"""
    if not meta.get("terrain", {}).get("fine"):
        return []
    heights, out = Heights(pack_dir, meta), []
    for run in features.get("runs") or []:
        if len(run["points"]) < 2:
            continue
        line = Line(centre_line(run["points"], run.get("area")))
        found = measure(*swath(heights, line)) if line.length > LENGTH else None
        if found:
            out.append((found, run))
    return sorted(out, key=lambda t: -t[0].height)


def trenches(pack_dir, meta, features):
    """{osmId: Trench}: the runs with a halfpipe's dirt on them; two runs side by side can both have the same one"""
    return {run["osmId"]: t for t, run in measured(pack_dir, meta, features) if t.height >= MIN_HEIGHT}


def main(pack_dir):
    meta, features = (json.load(open(os.path.join(pack_dir, f), encoding="utf-8")) for f in ("meta.json", "features.json"))
    rows = measured(pack_dir, meta, features)
    print(f"{sum(t.height >= MIN_HEIGHT for t, _ in rows)} of {len(features['runs'])} runs have a trench of {MIN_HEIGHT:g} m or more")
    for t, run in rows[:10]:
        print(f"{t.height:5.2f} m  {run.get('name') or 'unnamed'}, way {run['osmId']}: {t.at} m down, {t.offset} m right, {t.width} m wide")


if __name__ == "__main__":
    main(sys.argv[1])
