"""FEAT-841: the ground of a groomed run as it lies late in the season, on a full base: ruts, water bars and stumps are
filled and small humps shaved, while pitch, rolls and banks stay.

A bilateral filter tilted to the local plane (the family of feature preserving DEM smoothing, Lindsay et al. 2019,
doi:10.3390/rs11161926): each groomed 1 m cell gets a plane fitted to its groomed neighbours, each weighed by its
distance and by how far it lies off the plane the cell is on already. The far side of a bank or a road cut lies far off
that plane, so it has almost no say; a plain fit tilts a cat road into its banks, which the mask's corridor holds too.
"""
import json
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy import ndimage

from pack_geom import smooth as smoothstep

SIGMA = 4.0                # m, the fit's Gaussian width: 6 m takes out little more bump and lowers the rolls (the PR's table)
REACH = 2.0                # and how far it reaches, in sigmas
OFF_PLANE = 0.5            # m off the cell's own plane where a neighbour counts a quarter
BELOW = 0.5                # a neighbour below the plane counts half, so the snow rides on the high points: fill over cut
GUIDE = 1.5                # m, the width of the first fit, which gives each cell its own plane
PASSES = 2                 # fits after it; more change nothing
FILL_MAX, CUT_MAX = 1.5, 0.75      # m: a settled base (60 inches), and what a cat takes off a hump
STEEP = 0.7, 1.0           # rise over run (35 and 45 degrees): a bank or a wall, left alone from the second on
MASK_EDGE = 0.1, 0.55      # groomed share where the change starts and where it is whole
TILE = 1024
BIG = 0.5                  # m: a move over this is listed


def _offsets(sigma):
    """the cells the fit reads round each cell; every other one, like a chessboard, for a wide fit (half the time)"""
    r = int(REACH * sigma)
    return [(a, b) for a in range(-r, r + 1) for b in range(-r, r + 1)
            if a * a + b * b <= (REACH * sigma) ** 2 and (sigma <= 2 or (a + b) % 2 == 0)]


def _fit(z, w, cells, width, plane, sigma, off_plane=None):
    """least squares planes round `cells` (flat indices into z, w), from each cell's plane so far: (height over the cell,
    slope by row, slope by column)"""
    up, p, q = plane
    z0 = z[cells]
    s = np.zeros((9, len(cells)), np.float32)
    for a, b in _offsets(sigma):
        j = cells + a * width + b
        u = z[j] - z0
        k = w[j] * np.float32(np.exp(-0.5 * (a * a + b * b) / sigma ** 2))
        if off_plane:
            r = (u - up - p * a - q * b) / np.float32(off_plane)
            k *= np.where(r < 0, np.float32(BELOW), np.float32(1)) / (1 + r * r) ** 2
        for i, v in enumerate((1, a, b, a * a, b * b, a * b)):
            if v:
                s[i] += k * v
        k *= u
        s[6] += k
        s[7] += k * a
        s[8] += k * b
    n, sr, sc, rr, cc, rc, t0, tr, tc = s.astype(np.float64)
    # a little weight on the slope the cell has already: a strip one cell wide has no slope of its own across it
    e = 0.01 * sigma ** 2 * n + 1e-9
    m = np.stack([n + 1e-9, sr, sc, sr, rr + e, rc, sc, rc, cc + e], 1).reshape(-1, 3, 3)
    x = np.linalg.solve(m, np.stack([t0, tr + e * p, tc + e * q], 1)[..., None])[..., 0]
    return x.T.astype(np.float32)


def _weights(groomed2, r0, c0, h, w):
    """the 1 m weights (0..1) of an h x w window from the 2 m groomed share, bilinear between the 2 m cell centres"""
    rows = np.clip((np.arange(r0, r0 + h) + 0.5) / 2 - 0.5, 0, groomed2.shape[0] - 1)
    cols = np.clip((np.arange(c0, c0 + w) + 0.5) / 2 - 0.5, 0, groomed2.shape[1] - 1)
    share = ndimage.map_coordinates(groomed2, np.meshgrid(rows, cols, indexing="ij"), order=1)
    return smoothstep(*MASK_EDGE, share).astype(np.float32)


def smooth(dem, groomed2, tile=TILE):
    """how far each 1 m cell of `dem` (row 0 = north, NaN = void) moves, m, from the 2 m groomed share (0..1); 0 off the
    groomed runs. Every cell is worked out from the raw heights and its real neighbours, so tiles leave no seam."""
    H, W = dem.shape
    pad = int(REACH * SIGMA) + 1
    dz = np.zeros((H, W), np.float32)

    def one(at):
        r, c = at
        r0, c0, r1, c1 = max(0, r - pad), max(0, c - pad), min(H, r + tile + pad), min(W, c + tile + pad)
        z = np.pad(dem[r0:r1, c0:c1], pad, constant_values=np.nan)      # so a fit at the grid's edge stays inside
        w = np.pad(_weights(groomed2, r0, c0, r1 - r0, c1 - c0), pad)
        w[~np.isfinite(z)] = 0
        mine = np.zeros(z.shape, bool)
        mine[pad + r - r0:pad + r - r0 + tile, pad + c - c0:pad + c - c0 + tile] = True
        cells = np.flatnonzero(mine & (w > 0))
        if not len(cells):
            return
        z = np.nan_to_num(z - np.float32(np.floor(np.nanmin(z)))).ravel()
        share, width = w.ravel(), w.shape[1]
        plane = _fit(z, share, cells, width, np.zeros((3, len(cells)), np.float32), GUIDE)
        keep = share[cells] * (1 - smoothstep(*STEEP, np.hypot(plane[1], plane[2])))
        for _ in range(PASSES):
            plane = _fit(z, share, cells, width, plane, SIGMA, OFF_PLANE)
        rows, cols = np.divmod(cells, width)
        dz[rows - pad + r0, cols - pad + c0] = np.clip(plane[0], -CUT_MAX, FILL_MAX) * keep

    with ThreadPoolExecutor(os.cpu_count()) as ex:
        list(ex.map(one, [(r, c) for r in range(0, H, tile) for c in range(0, W, tile)
                          if (groomed2[max(0, r // 2 - 1):(r + tile) // 2 + 1, max(0, c // 2 - 1):(c + tile) // 2 + 1] > MASK_EDGE[0]).any()]))
    return dz


def settle(dz, min_x, max_y, lines=(), lifts=(), buildings=(), terminals=()):
    """set the features on the new snow: the z of each line's points, the lifts' stations and towers, and the lowest and
    highest ground under each building and terminal. (min_x, max_y): the grid's north-west corner, local metres."""
    def at(x, y):
        r, c = int(max_y - y), int(x - min_x)
        return float(dz[r, c]) if 0 <= r < dz.shape[0] and 0 <= c < dz.shape[1] else 0.0

    for points in [r["points"] for r in lines] + [s for l in lifts for s in (l["stations"], l["towers"])]:
        for p in points:
            p[2] += at(p[0], p[1])
    for b, under in [(b, b["points"]) for b in buildings] + \
                    [(t, [t["centre"]] + t.get("footprint", {}).get("points", [])) for t in terminals]:
        moves = [at(x, y) for x, y in under]
        b["zBase"] += min(moves)
        b["zMax"] += max(moves)


def places(dz, runs, min_x, max_y):
    """every place that moved over BIG, the largest first: the nearest run, where (local metres), how far, how many m2"""
    from scipy.spatial import cKDTree
    from pack_report import resample
    big = np.abs(dz) > BIG
    lab, _ = ndimage.label(ndimage.binary_dilation(big, iterations=4))
    lines = [r for r in runs if len(r["points"]) > 1]
    if not lines or not big.any():
        return []
    pts = [resample([p[:2] for p in r["points"]], 5.0) for r in lines]
    tree, owner = cKDTree(np.concatenate(pts)), np.repeat(np.arange(len(pts)), [len(p) for p in pts])
    out = []
    for i, s in enumerate(ndimage.find_objects(lab), 1):
        d = np.where(lab[s] == i, dz[s], 0)
        r, c = np.unravel_index(np.abs(d).argmax(), d.shape)
        x, y = min_x + s[1].start + c + 0.5, max_y - (s[0].start + r + 0.5)
        run = lines[owner[tree.query((x, y))[1]]]
        out.append({"run": run.get("name"), "x": round(float(x)), "y": round(float(y)), "m": round(float(d[r, c]), 2),
                    "m2": int((np.abs(d) > BIG).sum())})
    return sorted(out, key=lambda p: -abs(p["m"]))


def write_log(out, dz, moved):
    """`moved` (places) to debug/groomed.json; -> its summary"""
    os.makedirs(os.path.join(out, "debug"), exist_ok=True)
    with open(os.path.join(out, "debug", "groomed.json"), "w", encoding="utf-8") as f:
        json.dump(moved, f, indent=0)
    return summary(dz, moved)


def summary(dz, moved):
    """meta.json `derived.groomed`: what moved, and the largest move of each of the ten most moved runs"""
    d = np.abs(dz[dz != 0])
    first = {}
    for p in moved:
        first.setdefault(p["run"], p)
    med, p99 = np.percentile(d, (50, 99)) if len(d) else (0, 0)
    return {"hectares": round(len(d) / 1e4, 1), "median": round(float(med), 3), "p99": round(float(p99), 3),
            "over50cm": len(moved), "over50cmM2": sum(p["m2"] for p in moved),
            "largest": list(first.values())[:10]}


def report(g):
    """the report's line on `derived.groomed` (None in a pack from before FEAT-841)"""
    if not g:
        return "raw ground: this pack is from before FEAT-841"
    big = "; ".join(f"{p['run'] or 'unnamed'} {p['m']:+.2f} m at {p['x']}, {p['y']}" for p in g["largest"])
    return (f"{g['hectares']:g} ha smoothed, median {g['median'] * 100:.0f} cm, 99% under {g['p99'] * 100:.0f} cm; "
            f"{g['over50cm']} places ({g['over50cmM2']} m2) moved over 50 cm" + (f", the largest by run: {big}" if big else ""))
