"""The rocks the glade tree lines go round (BUG-331, tree_lines.py): the ones the games make solid, each as the disc its
showing part fills. A rock is sunk in the snow and tilted halfway to the slope, so its uphill side is buried and its
downhill side stands: the disc's centre lies OFF of the rock's size down the fall line from its record, its radius REACH
of the size. Measured against the collider the games fit (Unity RockShape.Fit, all four shapes) near the lines of Vail
and Chamonix: the disc holds it on 99 % of the outcrops and boulders. Talus lies under the snow (no collider) on any
ground flatter than SHOWS_DEG."""
import math

import numpy as np
from scipy.spatial import cKDTree

import cover
from pack_geom import seg_dist

SOLID_OVER = 0.9   # m: a smaller rock is scenery the rider goes through (Unity RockPlacer.SolidOver, TS Rocks.ts)
# by type: 0 outcrop, 1 boulder, 2 talus
OFF, REACH = np.array([0.5, 0.25, 0.6]), np.array([1.0, 0.5, 0.6])
SHOWS_DEG = np.array([0.0, 0.0, 38.0])
SPAN = 2.0         # times its size: no disc reaches further than this from its record (OFF + REACH at most)


def rock_records(pack_dir, meta):
    """the pack's rocks big enough to be solid, (n, 6): x, y, z, size, yaw, type"""
    r = np.concatenate([np.zeros((0, 6)), *cover.tree_records(pack_dir, meta, "rocks")])
    return r[r[:, 3] > SOLID_OVER]


def near_runs(rocks, runs, pad):
    """the rocks whose disc may reach the box of one of the `runs`, grown by `pad` m"""
    near, m = np.zeros(len(rocks), bool), (pad + SPAN * rocks[:, 3])[:, None]
    for r in runs:
        p = np.asarray(r["points"], np.float64)[:, :2]
        near |= ((rocks[:, :2] >= p.min(0) - m) & (rocks[:, :2] <= p.max(0) + m)).all(1)
    return rocks[near]


def discs(rocks, hts):
    """the discs of the rocks that show, (n, 3): centre x, y and radius, m; `hts` a pack_geom.Heights. Where it has no
    ground the slope counts as flat"""
    x, y, size, kind = rocks[:, 0], rocks[:, 1], rocks[:, 3], rocks[:, 5].astype(int)
    d = hts.m["res"]
    down = np.column_stack([hts.at(x - d, y) - hts.at(x + d, y), hts.at(x, y - d) - hts.at(x, y + d)]) / (2 * d)
    down = np.where(np.isfinite(down).all(1)[:, None], down, 0.0)
    g = np.hypot(*down.T)
    at = rocks[:, :2] + down / np.maximum(g, 1e-9)[:, None] * (OFF[kind] * size)[:, None]
    return np.column_stack([at, REACH[kind] * size])[g >= np.tan(np.radians(SHOWS_DEG))[kind]]


def edge_dist(discs, x0, y1, w, h, res, far):
    """the distance from each cell centre of a w x h grid (row 0 = north, its north-west corner at x0, y1) to the nearest
    disc's edge, m, negative inside one; exact out to `far` m, inf or an overestimate past it"""
    out = np.full(h * w, np.inf)
    c, r = np.floor((discs[:, 0] - x0) / res).astype(int), np.floor((y1 - discs[:, 1]) / res).astype(int)
    reach = np.ceil((discs[:, 2] + far) / res).astype(int)
    for k in np.unique(reach):   # the discs of about one size together
        of = reach == k
        dr, dc = (v.ravel() for v in np.mgrid[-k:k + 1, -k:k + 1])
        cc, rr = c[of, None] + dc, r[of, None] + dr
        i, j = np.nonzero((cc >= 0) & (cc < w) & (rr >= 0) & (rr < h))
        cc, rr, o = cc[i, j], rr[i, j], discs[of][i]
        d = np.hypot(x0 + (cc + 0.5) * res - o[:, 0], y1 - (rr + 0.5) * res - o[:, 1]) - o[:, 2]
        np.minimum.at(out, rr * w + cc, d)
    return out.reshape(h, w)


class Obstacles:
    """things a corridor keeps clear of: centres (n, 2) and radii (a trunk's is 0: its centre is what counts)"""

    def __init__(self, xy, r):
        self.xy, self.r = xy, r
        self.kd = cKDTree(xy) if len(xy) else None

    def gaps(self, a, b, reach):
        """the distance from the segment a b to the edge of each one nearer than `reach` m"""
        if self.kd is None:
            return
        for t in self.kd.query_ball_point(0.5 * (a + b), 0.5 * math.dist(a, b) + reach + self.r.max()):
            d = seg_dist(self.xy[t], a, b) - self.r[t]
            if d < reach:
                yield d
