#!/usr/bin/env python3
"""FEAT-690: the rules a pack's baked tree lines must hold, read as the game reads them (SnowboardAnywhere
game/src/pack/treeLines.ts), ported from the TS game's game/tools/treelinecheck.mjs (TS 46b55af), which no game can
hold: they are about what the pipeline bakes.

python pipeline/tree_line_rules.py packs/<slug>     (exit code 1 when a rule breaks)

Every pack: no detected trunk (trees/*.bin; with no lidar no lead stem of its stands, stand_stems.py) stands in a corridor (within the half-width of a segment of strength
CORRIDOR_STR or more) or in a trench wall (the snow dug over WALL_DIG), and no solid rock's disc reaches into a
corridor (BUG-331, tree_line_rocks.py). A resort's own spots, in
resorts/<slug>/tree-line-rules.json (`paths.tree_line_rules_path`), add:
  "beside": BESIDE_N_LO..BESIDE_N_HI bobsled runs (dug over BESIDE_DIG) within BESIDE_HALF m of a run: the median over
            transects across it (east to west) every BESIDE_STEP m along it (north to south), BESIDE_SPAN m either way
  "dropIn": at least `lines` dug lines (over DROP_DIG) cross DROP_BELOW m below a run's top, DROP_HALF m either side,
            heading `toward` a point down it
  "powder": a spot off the lines: worn 0, trench 0 (no segment's rim, berm and biggest side-hit pile reach it)
The trench and the wear are the game's (`trenchRaw`, `rawAt`) with no canopy gate (the TS check's; it is 1, so an open
entrance segment counts like the rest) and no side-hit piles: a pile is a berm, which adds nothing where the snow is dug
over PILE_FADE, and only raises it shallower than that, so the dig alone is exact for the 0.5 and 0.3 m rules and the
strictest reading of the trunk-wall rule. The powder spot takes the widest berm a pile can make (PILE_CAP high) instead
of the game's piles, so it is stricter than the game there too.
"""
import json, math, os, sys
import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
from pack_geom import Heights, smooth  # noqa: E402
from tree_line_rocks import SPAN, discs, rock_records  # noqa: E402
from tree_lines import FILE, TRENCH_WALL, standing_trees  # noqa: E402

# game/src/pack/treeLines.ts (TS 46b55af): TRENCH_DEPTH :91, EDGE :82, BERM_W and PILE_W (the berm's reach) :95, :109,
# PILE_CAP :108, the corridor's strength :784, a segment kept by `finish` :482
TRENCH_DEPTH, EDGE, BERM_W, PILE_W, PILE_CAP, CORRIDOR_STR, FAINT = 1.0, 0.9, 1.2, 4.5, 0.6, 0.15, 0.02
WALL_DIG = 0.1
BESIDE_SPAN, BESIDE_STEP, BESIDE_HALF, BESIDE_DIG, BESIDE_N_LO, BESIDE_N_HI = 120, 10, 60, 0.5, 3, 4
DROP_BELOW, DROP_HALF, DROP_DIG = (20, 28, 36), 30, 0.3
STEP = 0.25   # m between points on a transect


class Segments:
    """the baked lines as the game's segments: ax, ay, bx, by, half-width, strength (each line's point i to i + 1, with
    point i's width and strength, the faint ones left out, as `takeBaked` and `finish`)"""

    def __init__(self, lines):
        s = []
        for ln in lines:
            p = np.asarray(ln["p"], np.float64).reshape(-1, 4)
            if len(p) >= 2:
                s.append(np.column_stack([p[:-1, :2], p[1:, :2], p[:-1, 2:4]])[p[:-1, 3] > FAINT])
        self.s = np.concatenate(s) if s else np.zeros((0, 6))
        self.mid = 0.5 * (self.s[:, :2] + self.s[:, 2:4])
        self.half = 0.5 * np.hypot(*(self.s[:, 2:4] - self.s[:, :2]).T)
        self.kd = cKDTree(self.mid) if len(self.s) else None

    def pairs(self, pts, reach):
        """(point, segment, distance) for every segment whose centreline comes within its half-width plus `reach` (m, one or one a point) of a point"""
        pts = np.asarray(pts, np.float64).reshape(-1, 2)
        if self.kd is None or not len(pts):
            return np.zeros(0, int), np.zeros(0, int), np.zeros(0)
        r = float(self.half.max() + self.s[:, 4].max() + np.max(reach))
        hits = cKDTree(pts).query_ball_tree(self.kd, r)
        pi = np.repeat(np.arange(len(pts)), [len(h) for h in hits])
        si = np.fromiter((j for h in hits for j in h), int, len(pi))
        a, b, p = self.s[si, :2], self.s[si, 2:4], pts[pi]
        d = b - a
        l2 = (d * d).sum(1)
        t = np.clip(np.where(l2 > 0, ((p - a) * d).sum(1) / np.where(l2 > 0, l2, 1), 0), 0, 1)
        dist = np.hypot(*(a + d * t[:, None] - p).T)
        keep = dist < self.s[si, 4] + np.broadcast_to(reach, len(pts))[pi]
        return pi[keep], si[keep], dist[keep]

    def dig(self, pts):
        """how deep the snow is dug at each point, m (positive; the game's trench is its negative)"""
        pi, si, d = self.pairs(pts, TRENCH_WALL)
        hw, st = self.s[si, 4], self.s[si, 5]
        rim = hw + TRENCH_WALL
        v = TRENCH_DEPTH * st * np.minimum(1, (hw + 0.2) / 1.2) * (1 - smooth(0.3 * rim, rim, d))
        out = np.zeros(len(np.asarray(pts).reshape(-1, 2)))
        np.maximum.at(out, pi, v)
        return out

    def worn(self, pts):
        """0..1 how worn the snow is at each point"""
        pi, si, d = self.pairs(pts, EDGE)
        hw = self.s[si, 4]
        out = np.zeros(len(np.asarray(pts).reshape(-1, 2)))
        np.maximum.at(out, pi, self.s[si, 5] * (1 - smooth(hw * 0.5, hw + EDGE, d)))
        return out

    def reaches(self, pts):
        """true where a segment's trench or its widest berm reaches the point (the game's trench may not be 0 there)"""
        pi, _, _ = self.pairs(pts, TRENCH_WALL + BERM_W + PILE_W * PILE_CAP)
        out = np.zeros(len(np.asarray(pts).reshape(-1, 2)), bool)
        out[pi] = True
        return out

    def in_corridor(self, pts, r=0):
        """true where a corridor comes within `r` m of the point"""
        pi, si, _ = self.pairs(pts, r)
        out = np.zeros(len(np.asarray(pts).reshape(-1, 2)), bool)
        out[pi[self.s[si, 5] >= CORRIDOR_STR]] = True
        return out


def crossings(on):
    """how many runs of True along each row"""
    return on[:, 0].astype(int) + (on[:, 1:] & ~on[:, :-1]).sum(1)


def beside(sg, at, lines):
    ys = np.arange(-BESIDE_SPAN, BESIDE_SPAN + 1, BESIDE_STEP)
    xs = np.arange(-BESIDE_HALF, BESIDE_HALF + STEP / 2, STEP)
    X, Y = np.meshgrid(at[0] + xs, at[1] + ys)
    n = np.sort(crossings(sg.dig(np.column_stack([X.ravel(), Y.ravel()])).reshape(X.shape) > BESIDE_DIG))
    med = int(n[len(n) >> 1])
    lo, hi = lines
    return lo <= med <= hi, f"median {med} runs dug over {BESIDE_DIG} m within {BESIDE_HALF} m (transects {' '.join(map(str, n))})"


def drop_in(sg, top, toward, lines):
    u = np.subtract(toward, top) / math.dist(toward, top)
    a = np.arange(-DROP_HALF, DROP_HALF + STEP / 2, STEP)
    rows = [np.column_stack([top[0] + u[0] * s - u[1] * a, top[1] + u[1] * s + u[0] * a]) for s in DROP_BELOW]
    n = int(crossings(sg.dig(np.concatenate(rows)).reshape(len(rows), -1) > DROP_DIG).max())
    return n >= lines, f"{n} lines dug over {DROP_DIG} m cross {DROP_BELOW[0]} to {DROP_BELOW[-1]} m below the top"


def powder(sg, at):
    w, reached = float(sg.worn([at])[0]), bool(sg.reaches([at])[0])
    return w == 0 and not reached, f"worn {w:.2f}, {'in' if reached else 'out of'} a trench's reach"


def trunks(sg, pack_dir, meta):
    """(in a corridor, in a trench wall, total, what they are) over the trees the lines go round (`tree_lines.standing_trees`)"""
    tr, stems = standing_trees(pack_dir, meta)
    xy = tr[:, :2]
    # only the trunks near a line: the pairs step is per point, and a pack has a million of them
    near = cKDTree(xy).query_ball_point(sg.mid, sg.half + sg.s[:, 4] + TRENCH_WALL) if len(xy) and len(sg.s) else []
    idx = np.unique(np.fromiter((j for h in near for j in h), int)) if len(near) else np.zeros(0, int)
    pts = xy[idx]
    return int(sg.in_corridor(pts).sum()), int((sg.dig(pts) > WALL_DIG).sum()), len(xy), "lead stem" if stems else "detected trunk"


def rocks(sg, pack_dir, meta):
    """(reaching into a corridor, total) over the pack's rocks of a solid size"""
    r = rock_records(pack_dir, meta)
    if not len(r) or not len(sg.s):
        return 0, len(r)
    near = r[sg.kd.query(r[:, :2])[0] < sg.half.max() + sg.s[:, 4].max() + SPAN * r[:, 3]]
    d = discs(near, Heights(pack_dir, meta)) if len(near) else np.zeros((0, 3))
    return int(sg.in_corridor(d[:, :2], d[:, 2]).sum()), len(r)


def check(pack_dir, meta, lines, rules=None):
    """[(rule, ok, detail)] for the pack's baked `lines`; `rules` the resort's spots (tree-line-rules.json); ok None
    when the rule could not be measured"""
    sg = Segments(lines)
    inside, wall, total, kind = trunks(sg, pack_dir, meta)
    names = [f"no {kind} in a {where}" for where in ("corridor", "trench wall")]
    if total:
        out = [(names[0], inside == 0, f"{inside} of {total}"),
               (names[1], wall == 0, f"{wall} of {total} where the snow is dug over {WALL_DIG} m")]
    else:
        out = [(name, None, "the pack has no trees") for name in names]
    hit, total = rocks(sg, pack_dir, meta)
    out.append(("no rock in a corridor", hit == 0 if total else None, f"{hit} of {total}" if total else "the pack has no rocks"))
    for r in (rules or {}).get("rules", []):
        if r["rule"] == "beside":
            ok, d = beside(sg, r["at"], r["lines"])
            out.append((f"{r['name']} has {r['lines'][0]} to {r['lines'][1]} bobsled runs beside it", ok, d))
        elif r["rule"] == "dropIn":
            ok, d = drop_in(sg, r["top"], r["toward"], r["lines"])
            out.append((f"{r['lines']} or more lines drop in at the top of {r['name']}", ok, d))
        elif r["rule"] == "powder":
            ok, d = powder(sg, r["at"])
            out.append((f"the {r['name']} spot is off the lines", ok, d))
        else:
            raise ValueError(f"unknown tree line rule {r['rule']!r}")
    return out


def resort_rules(slug):
    p = paths.tree_line_rules_path(slug)
    return json.load(open(p, encoding="utf-8")) if slug and os.path.exists(p) else None


def enforce(pack_dir, meta, lines, log=print):
    """log every rule and raise when one breaks (stage 12, `tree_lines.build_tree_lines`)"""
    res = check(pack_dir, meta, lines, resort_rules(meta.get("slug")))
    for name, ok, detail in res:
        log(f"  tree line rule {'not measured' if ok is None else 'ok' if ok else 'BROKEN'}: {name}: {detail}")
    broken = [name for name, ok, _ in res if ok is False]
    if broken:
        raise RuntimeError(f"tree line rules broken: {'; '.join(broken)} (FEAT-690, tree_line_rules.py)")


def main(argv):
    if not argv:
        sys.exit(__doc__)
    pack_dir = argv[0]
    meta = json.load(open(os.path.join(pack_dir, "meta.json"), encoding="utf-8"))
    try:
        enforce(pack_dir, meta, json.load(open(os.path.join(pack_dir, FILE)))["lines"])
    except RuntimeError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main(sys.argv[1:])
