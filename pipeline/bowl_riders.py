"""FEAT-842: riders for the bowls, for the mogul field only (mogul_turns.py).

OSM draws a bowl as an area polygon and the traffic map's riders follow run lines (traffic.run_samples skips areas), so
nobody rides a bowl there. This walks riders down each bowl, by the traffic map's own rules (its fall line, step,
inertia and flat rule), apart from the map: traffic/, the trees and the stands never see them.

  1. A face is the connected union of the areas that keep bumps, so two bowls that share an edge are ridden as one.
  2. Riders start along the face's top edge (cells whose uphill neighbour is outside it), more of them near a lift's
     top or the end of a run line, and stop where they leave the face or it goes flat.
  3. Each rider holds a slowly changing angle off the fall line (DRIFT, DRIFT_L), so a face that opens from a narrow
     top is ridden to its sides.
  4. They come in WAVES, and each wave leans toward the tracks of the ones before it (the active walker model: Helbing,
     Keltsch and Molnar, "Modelling the evolution of human trail systems", Nature 388, 1997; Bahr's riders "tend to
     turn on" the bumps already there). The first wave sees the traffic riders' tracks, so the lines meet the runs.
     Out come strong lines where people funnel and quiet lanes between them.
Pure: each face has its own generator from SEED, so a bowl added elsewhere changes nothing here.
"""
import copy
import math

import numpy as np
from scipy import ndimage

import traffic as T
from pack_geom import smooth as smoothstep

SEED = 842
WAVES = 8
RIDERS_PER_CELL = 0.6         # riders a wave per top edge cell (a sample: the count is scaled in mogul_turns.py) ...
RIDERS_MIN = 60               # ... and at least this many
ENTRY, ENTRY_L = 1.5, 60.0    # extra riders at a lift top or run end, falling off over this many metres
# taste calls, set on Breckenridge's bowls: how far riders spread, and how hard the tracks pull them together
DRIFT, DRIFT_L = 0.35, 150.0  # rad: sigma of a rider's angle off the fall line, and the metres it takes to change
HEAD_NOISE = 0.12             # rad per step
TRAIL = 0.6                   # the tracks' pull against the fall line
TRAIL_BLUR = 9.0              # m: how far off a rider sees a track
TRAIL_FULL = 0.15             # rise per cell of the root of the (0..1) track density at which the pull is full
MAX_STEPS = 600               # 2.4 km of riding; a rider circling in a pit ends here
PAD = 12                      # cells round a face: 48 m, past the reach of every blur
# wind-smoothed tops (taste call): bumps lose WIND of their height where the ground stands TOP_LO to TOP_HI m over its
# TOP_BLUR surroundings and no tree is within TREE_LO to TREE_HI m
WIND, TOP_BLUR, TOP_LO, TOP_HI, TREE_LO, TREE_HI = 0.8, 60.0, 1.0, 7.0, 100.0, 200.0


def window(g, face):
    """the grid cut to a face plus PAD, and its slices on the whole grid"""
    r, c = np.nonzero(face)
    r0, r1 = max(r.min() - PAD, 0), min(r.max() + PAD + 1, g.H)
    c0, c1 = max(c.min() - PAD, 0), min(c.max() + PAD + 1, g.W)
    w = copy.copy(g)
    w.x0, w.yT, w.H, w.W = g.x0 + c0 * T.RES, g.yT - r0 * T.RES, r1 - r0, c1 - c0
    return w, (slice(r0, r1), slice(c0, c1))


def entries(F):
    """(x, y) of the lift tops and both ends of every run line"""
    pts = [t[:2] for t in F.tops]
    pts += [r["points"][i][:2] for r in F.runs if not r.get("area") and not r.get("pisteType") and r["points"] for i in (0, -1)]
    return np.asarray(pts, np.float64).reshape(-1, 2)


def ride_face(F, face, tracks, entry):
    """the paths of a face's riders, in traffic.simulate's rows (rider, x, y, heading x, y); None with no top edge.
    `face`: bool on the traffic grid; `tracks`: the traffic riders' steps per cell; `entry`: entries(F)"""
    w, at = window(F.g, face)
    face = face[at]
    fx, fy = (F.fall[i].reshape(F.g.H, F.g.W)[at] for i in (0, 1))
    ride = face & (np.hypot(fx, fy) > T.FLAT_FALL)
    ux, uy = T.unit(fx, fy)
    r, c = np.nonzero(ride)
    up = (np.clip(np.rint(r + 1.5 * uy[r, c]).astype(int), 0, w.H - 1), np.clip(np.rint(c - 1.5 * ux[r, c]).astype(int), 0, w.W - 1))
    top = ~face[up]
    if not top.any():
        return None
    sx, sy = w.x0 + (c[top] + 0.5) * T.RES, w.yT - (r[top] + 0.5) * T.RES
    p = np.ones(len(sx))
    if len(entry):
        d = np.hypot(sx[:, None] - entry[:, 0], sy[:, None] - entry[:, 1]).min(1)
        p += ENTRY * np.exp(-d / ENTRY_L)
    rng = np.random.default_rng(SEED)
    n = max(int(len(sx) * RIDERS_PER_CELL), RIDERS_MIN)
    seen = tracks[at].astype(np.float64)
    fade = T.STEP / DRIFT_L
    out = []
    for wave in range(WAVES):
        track = ndimage.gaussian_filter(seen, TRAIL_BLUR / T.RES)
        gr, gc = np.gradient(np.sqrt(track / max(np.percentile(track[face], 95), 1e-6)))
        steep = np.hypot(gr, gc)
        pull = TRAIL * np.minimum(steep / TRAIL_FULL, 1) / np.maximum(steep, 1e-9)
        px, py = gc * pull, -gr * pull
        i = rng.choice(len(sx), n, p=p / p.sum())
        x, y = sx[i] + rng.normal(0, T.JITTER, n), sy[i] + rng.normal(0, T.JITTER, n)
        rider = np.arange(n) + wave * n
        off = rng.normal(0, DRIFT, n)
        hx = hy = np.zeros(n)
        for step in range(MAX_STEPS):
            rr, cc = w.cell(x, y)
            go = w.inside(rr, cc)
            go[go] = ride[rr[go], cc[go]]
            x, y, hx, hy, rider, off, rr, cc = (v[go] for v in (x, y, hx, hy, rider, off, rr, cc))
            if not len(x):
                break
            cs, sn = np.cos(off), np.sin(off)
            gx, gy = ux[rr, cc], uy[rr, cc]
            dx, dy = T.unit(gx * cs - gy * sn + px[rr, cc], gx * sn + gy * cs + py[rr, cc])
            keep = T.INERTIA if step else 0.0
            hx, hy = T.unit(keep * hx + (1 - keep) * dx, keep * hy + (1 - keep) * dy)
            turn = rng.normal(0, HEAD_NOISE, len(x))
            cs, sn = np.cos(turn), np.sin(turn)
            hx, hy = hx * cs - hy * sn, hx * sn + hy * cs
            out.append(np.stack([rider, x, y, hx, hy], 1))
            np.add.at(seen, (rr, cc), 1.0)
            x, y = x + hx * T.STEP, y + hy * T.STEP
            off = off * (1 - fade) + math.sqrt(2 * fade) * rng.normal(0, DRIFT, len(x))
    paths = np.concatenate(out)
    return paths[np.argsort(paths[:, 0], kind="stable")]


def wind_tops(F, canopy):
    """per traffic cell, the share of a bowl's bumps the wind leaves: 1 - WIND on a bare top, 1 below it and by trees.
    `canopy`: the tree cover 0..1 on the traffic grid, None for no wind"""
    g = F.g
    if canopy is None:
        return np.ones((g.H, g.W), np.float32)
    z = F.z.reshape(g.H, g.W)
    over = z - ndimage.gaussian_filter(z, TOP_BLUR / T.RES, mode="nearest")
    tree = canopy >= 0.5
    bare = smoothstep(TREE_LO, TREE_HI, ndimage.distance_transform_edt(~tree) * T.RES) if tree.any() else 1.0
    return (1 - WIND * smoothstep(TOP_LO, TOP_HI, over) * bare).astype(np.float32)
