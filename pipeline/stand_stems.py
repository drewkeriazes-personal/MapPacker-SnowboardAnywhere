"""BUG-250: the stems the game draws from a pack's stands (stands.py), one by one: a port of the Unity game's
Stands.Generate (Trees/Generation/Stands.cs; the TS game's generateStems, game/src/world/trees/stands.ts, gives the same
stems), at full Forest density with no tree line to stand clear of. Every draw is a hash of its 4 m cell's centre, so they
are the same trees in every session. On a pack with no lidar they are the only trees, and stage 12 (tree_lines.py) traces
its lines round the lead ones (`lead`), as many to the hectare as the detected trunks it was tuned on; the games move the
rest out of a line's trench, as they do the stems of a lidar pack. tests/test_stand_stems.py holds this to stems the TS
game's own code gave."""
import math
import os

import numpy as np
from PIL import Image
from scipy import ndimage

import stands

S_KEEP, S_JX, S_JY, S_H, S_SINGLE, S_CN, S_CX, S_CY, S_WIDTH = 41, 42, 43, 44, 54, 51, 52, 53, 29
JITTER = 0.9
# the clumps (FEAT-337): 0 to 2 centres per CLUMP_CELL m, reaching CLUMP_ALONG m down the fall line and CLUMP_ACROSS m across
# it (one sigma, 3 at most); the stems of an open stand gather at them, a closing stand's are pulled toward them
CLUMP_CELL, CLUMP_ALONG, CLUMP_ACROSS, CLUMP_SINGLE, CLUMP_REACH2 = 20.0, 7.0, 2.0, 0.2, 9.0
CLUMP_OPEN, CLUMP_CLOSED, CLUMP_PULL, CLUMP_PULL_MAX = 0.3, 0.85, 0.5, 1.6
# the lead stems: the tallest in a 14 m window (LEAD_WIN cells of LEAD_RES m), a median of 42 per ha beside the lines of
# Whistler Blackcomb and Mont Tremblant against 28 for the detected trunks beside Vail's.
# At 10 m Whistler's lines break at a trunk 619 times in 262 km, at 14 m 172
LEAD_RES, LEAD_WIN = 2.0, 7


def game_hash01(x, y, salt):
    """the games' hash01 (Species.cs): a 32-bit hash of a position to 0.1 m (species.hash01 is the pipeline's own)"""
    def u32(v):
        return (np.floor(np.asarray(v, np.float64) * 10 + 0.5).astype(np.int64) & 0xFFFFFFFF).astype(np.uint32)
    with np.errstate(over="ignore"):
        h = u32(x) * np.uint32(0x27D4EB2D) ^ u32(y) * np.uint32(0x165667B1) ^ np.uint32((salt + 1) * 0x9E3779B9 & 0xFFFFFFFF)
        h = (h ^ (h >> np.uint32(15))) * np.uint32(0x85EBCA6B)
        h = (h ^ (h >> np.uint32(13))) * np.uint32(0xC2B2AE35)
    return (h ^ (h >> np.uint32(16))) / 4294967296.0


class Stand:
    """one stand image (2 * size x size x 3, uint8) with its south-west corner at (x0, y0)"""

    def __init__(self, img, st, x0, y0):
        self.n, self.res, self.x0, self.top = st["size"], st["res"], x0, y0 + st["size"] * st["res"]
        self.z_base = st["zBase"]
        chance, self.height, self.species, z = stands.decode(img, self.z_base)
        self.chance = chance.astype(np.float64)
        self.z = np.where(z > self.z_base, z, np.nan)   # the base itself: no ground stored (`stands.encode`)
        self.width = stands.width_factor(img)

    def ground(self, x, y):
        """bilinear between the 4 m samples; the nearest one, then any of the four, where one is missing; else NaN"""
        n = self.n
        fj, fi = (x - self.x0) / self.res - 0.5, (self.top - y) / self.res - 0.5
        j, i = np.clip(np.floor(fj).astype(int), 0, n - 2), np.clip(np.floor(fi).astype(int), 0, n - 2)
        tx, ty = fj - j, fi - i
        a, b, c, d = self.z[i, j], self.z[i, j + 1], self.z[i + 1, j], self.z[i + 1, j + 1]
        out = (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty
        own = self.z[np.clip(np.floor(fi + 0.5).astype(int), 0, n - 1), np.clip(np.floor(fj + 0.5).astype(int), 0, n - 1)]
        for v in (own, a, b, c, d):
            out = np.where(np.isnan(out), v, out)
        return out

    def clumps(self):
        """the clump centres and the way each stretches: x, y, unit fall line (east where there is no ground to read)"""
        margin, side = 3 * CLUMP_ALONG, self.n * self.res
        cells = lambda lo: np.arange(math.floor((lo - margin) / CLUMP_CELL), math.floor((lo + side + margin) / CLUMP_CELL) + 1)
        oy, ox = (v.ravel() * CLUMP_CELL for v in np.meshgrid(cells(self.top - side), cells(self.x0), indexing="ij"))
        k = np.floor(game_hash01(ox, oy, S_CN) * 3).astype(int)
        q = np.concatenate([np.arange(v) for v in k])
        ox, oy = np.repeat(ox, k), np.repeat(oy, k)
        x, y = ox + game_hash01(ox + q, oy, S_CX) * CLUMP_CELL, oy + game_hash01(ox, oy + q, S_CY) * CLUMP_CELL
        gx, gy = self.ground(x + 6, y) - self.ground(x - 6, y), self.ground(x, y + 6) - self.ground(x, y - 6)
        g = np.hypot(gx, gy)
        ok = g > 1e-3
        g = np.where(ok, g, 1)
        return x, y, np.where(ok, gx / g, 1.0), np.where(ok, gy / g, 0.0)


def generate(sd, widths=None):
    """a stand's stems as pack tree records (n, 6): x, y, z, height, crown radius as drawn, species. `widths`: the pack's
    `instances.crownWidths` or None (each tree at its species' own radius)"""
    n = sd.n
    row, col = np.nonzero(sd.chance > 0)
    p = sd.chance[row, col]
    cx, cy = sd.x0 + (col + 0.5) * sd.res, sd.top - (row + 0.5) * sd.res
    x = cx + (game_hash01(cx, cy, S_JX) - 0.5) * sd.res * JITTER
    y = cy + (game_hash01(cx, cy, S_JY) - 0.5) * sd.res * JITTER
    # every pair of a cell and a clump centre near enough to reach it
    kx, ky, ux, uy = sd.clumps()
    at = np.full((n, n), -1); at[row, col] = np.arange(len(row))
    r = math.ceil(3 * CLUMP_ALONG / sd.res) + 1
    di, dj = (v.ravel() for v in np.mgrid[-r:r + 1, -r:r + 1])
    i = np.floor((sd.top - ky) / sd.res).astype(int)[:, None] + di
    j = np.floor((kx - sd.x0) / sd.res).astype(int)[:, None] + dj
    inside = (i >= 0) & (i < n) & (j >= 0) & (j < n)
    k = np.nonzero(inside)[0]
    s = at[i[inside], j[inside]]
    k, s = k[s >= 0], s[s >= 0]

    def reach2(px, py):
        dx, dy = px[s] - kx[k], py[s] - ky[k]
        return ((dx * ux[k] + dy * uy[k]) / CLUMP_ALONG) ** 2 + ((dy * ux[k] - dx * uy[k]) / CLUMP_ACROSS) ** 2

    e = reach2(cx, cy)
    near = e < CLUMP_REACH2
    field = np.bincount(s[near], np.exp(-0.5 * e[near]), len(p)) * CLUMP_CELL ** 2 / (2 * math.pi * CLUMP_ALONG * CLUMP_ACROSS)
    openness = np.clip((CLUMP_CLOSED - p) / (CLUMP_CLOSED - CLUMP_OPEN), 0, 1)
    keep = game_hash01(cx, cy, S_KEEP) < p * (1 + openness * (CLUMP_SINGLE + (1 - CLUMP_SINGLE) * field - 1))
    # toward the nearest clump, as far as the stand is closed, but never onto a cell with no stand (a run)
    e = reach2(x, y)
    order = np.lexsort((k, e, s))
    order = order[e[order] < CLUMP_REACH2]
    s1, first = np.unique(s[order], return_index=True)
    k1 = k[order][first]
    dx, dy = kx[k1] - x[s1], ky[k1] - y[s1]
    d = np.hypot(dx, dy)
    m = np.minimum(CLUMP_PULL_MAX, d * CLUMP_PULL) * (1 - openness[s1]) / np.maximum(d, 1e-3)
    nx, ny = x[s1] + dx * m, y[s1] + dy * m
    j, i = np.floor((nx - sd.x0) / sd.res).astype(int), np.floor((sd.top - ny) / sd.res).astype(int)
    ok = (j >= 0) & (j < n) & (i >= 0) & (i < n) & (d > 1e-3) & (game_hash01(cx[s1], cy[s1], S_SINGLE) >= CLUMP_SINGLE)
    ok &= sd.chance[np.clip(i, 0, n - 1), np.clip(j, 0, n - 1)] > 0
    x[s1[ok]], y[s1[ok]] = nx[ok], ny[ok]

    x, y, cx, cy, row, col = (v[keep] for v in (x, y, cx, cy, row, col))
    h = sd.height[row, col] * (0.75 + 0.25 * game_hash01(cx, cy, S_H))
    sp = sd.species[row, col]
    crown = stands.CROWN_RATIO[sp] * h
    if widths:
        own = 1 - widths["jitter"] + 2 * widths["jitter"] * game_hash01(x, y, S_WIDTH)
        crown = crown * sd.width[row, col] * np.where(np.isin(sp, widths["widen"]), own, 1.0)
    z = sd.ground(x, y)
    return np.stack([x, y, np.where(np.isnan(z), sd.z_base, z), h, crown, sp], 1)


def lead(stems):
    """the stems a lidar's crown detection would have found: each the tallest in LEAD_WIN x LEAD_WIN cells round it"""
    if not len(stems):
        return stems
    c, r = (np.floor(stems[:, k] / LEAD_RES).astype(int) for k in (0, 1))
    c, r = c - c.min(), r - r.min()
    h = stems[:, 3].astype(np.float32)   # the grid spans the pack: half the memory of float64
    top = np.zeros((r.max() + 1, c.max() + 1), np.float32)
    np.maximum.at(top, (r, c), h)
    return stems[h >= ndimage.maximum_filter(top, LEAD_WIN)[r, c]]


def lead_stems(pack_dir, meta):
    """the lead stems of a pack's stands, (n, 6), picked over all its images at once so the window reaches across their seams; a
    listed image that is missing raises"""
    st, inst = meta.get("stands"), meta.get("instances") or {}
    out = [np.zeros((0, 6))]
    for nm in (st or {}).get("cells", []):
        cx, cy = (int(v) for v in nm.split("_"))
        img = np.asarray(Image.open(os.path.join(pack_dir, "stands", f"{nm}.png")).convert("RGB"))
        out.append(generate(Stand(img, st, inst["minX"] + cx * inst["cellSize"], inst["minY"] + cy * inst["cellSize"]),
                            inst.get("crownWidths")))
    return lead(np.concatenate(out))
