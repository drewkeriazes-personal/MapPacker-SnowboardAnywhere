"""The build's own checks on a pack's traced tree lines (tree_lines.py, FEAT-334): trunks inside a corridor, stall
stretches, the spacing between neighbouring lines. Kept in meta `treeLines.checks`; the game does not read them."""
import math
import numpy as np

from tree_lines import RES, SPACING_BAND, STALL_M, STALL_TAN, STEP, seg_dist


def validate(lines, planner):
    """trunks inside a corridor (0 is the rule), stall stretches, spacing between neighbouring lines"""
    from scipy.spatial import cKDTree
    inside, stalls, km = 0, 0, 0.0
    pts, owner = [], []
    for li, ln in enumerate(lines):
        p = np.asarray(ln["p"], np.float64).reshape(-1, 4)
        seg = np.hypot(*np.diff(p[:, :2], axis=0).T); km += seg.sum() / 1000
        if planner.kd is not None:
            for i in range(len(p) - 1):
                if p[i, 3] < 0.15:
                    continue
                for t in planner.kd.query_ball_point(0.5 * (p[i, :2] + p[i + 1, :2]), p[i, 2] + STEP):
                    if seg_dist(planner.trunks[t], p[i, :2], p[i + 1, :2]) < p[i, 2]:
                        inside += 1
        # stall: the ground along the line flatter than STALL_TAN for over STALL_M m
        x0, x1 = p[:, 0].min() - 4, p[:, 0].max() + 4
        y0, y1 = p[:, 1].min() - 4, p[:, 1].max() + 4
        w, h = int(math.ceil((x1 - x0) / RES)), int(math.ceil((y1 - y0) / RES))
        z = planner.hts.window(x0, y1, w, h, RES)
        c = np.clip(((p[:, 0] - x0) / RES).astype(int), 0, w - 1); r = np.clip(((y1 - p[:, 1]) / RES).astype(int), 0, h - 1)
        zz = z[r, c]
        run = 0.0
        for i in range(len(p) - 1):
            flat = np.isfinite(zz[i]) and np.isfinite(zz[i + 1]) and (zz[i] - zz[i + 1]) < STALL_TAN * seg[i]
            run = run + seg[i] if flat else 0.0
            if flat and run > STALL_M and run - seg[i] <= STALL_M:
                stalls += 1
        strong = p[:, 3] >= 0.3
        pts.append(p[strong, :2]); owner.append(np.full(int(strong.sum()), li))
    spacing = None
    if pts and sum(len(a) for a in pts) > 10:
        P = np.concatenate(pts); O = np.concatenate(owner)
        kd = cKDTree(P)
        d, j = kd.query(P, k=min(12, len(P)))
        near = np.full(len(P), np.inf)
        for col in range(1, d.shape[1]):
            have = j[:, col] < len(P)
            other = have & (O[np.minimum(j[:, col], len(P) - 1)] != O)
            near = np.where(np.isinf(near) & other & np.isfinite(d[:, col]), d[:, col], near)
        f = np.isfinite(near) & (near < 40)
        if f.any():
            lo, hi = SPACING_BAND
            spacing = {"median": round(float(np.median(near[f])), 1), "inBand": round(float(np.mean((near[f] >= lo) & (near[f] <= hi))), 3)}
    return {"km": round(km, 1), "trunksInCorridor": inside, "stalls": stalls, "spacing": spacing}
