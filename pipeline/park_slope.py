"""FEAT-890: the open slope a terrain park goes on: the best straight line down the snow round its mapped run.

The mapped run only says where to look. OSM draws it by hand or from a GPS track, so it bends through trees at Golden Peak
and zigzags down one straight slope at Keystone's Park Lane. `choose` scores straight lines at every heading by how many
lanes the snow beside them holds, at a park's pitch and down the fall line, and the mapped line the same way: on a narrow cut
the run is the open slope, and it stays. Arrays in, a line out: the same ground gives the same line.
"""
import math
from dataclasses import dataclass, replace

import numpy as np
import shapely
from scipy import ndimage

import parks
from pack_geom import Heights
from pack_report import sample
from park_ground import CANOPY, EDGE_M, LINES_APART_M, MAX_BEND_M, in_the_way
from piste_dir import read_mask_channel

CELL_M = 4
ROUND_M = 200                             # the grid goes this far past the run
FAR_M = 80                                # and a park this far from it (a guess: Golden Peak's hand line strays 60)
MIN_M = 250                               # as long as Eldorado, the shortest park laid out by hand
MIN_BELOW_M = 150                         # a further section of a park already laid: two Mediums, the room between them and the way out
PITCH_DEG = (5, 17)                       # the game builds no jump under 5; Golden Peak's steepest line is on 17
RAIL_DEG = 4                              # and no rail or box under this, where a rider would stop (the hand layouts' mellowest is 6)
MAX_ASIDE = 1                             # no jump where the hill falls more to a side than down the line (Ground.aside)
TURN_DEG = 3                              # from one heading tried to the next
MOST = 4                                  # lanes tried side by side
STATION_COST = 0.5                        # what a stretch costs for each lane, of the 1 a perfect one gives: the park ends where
                                          # under half its lanes are good (a guess; 0.4 to 0.6 choose the same lines)
SHUT_M = 12                               # no line goes on over this much with no clear lane
BEND_OVER_M = 20                          # about a small jump: a run that bends more than MAX_BEND_M over it holds no feature
BEATS = 1.25                              # a line of its own must be this much better than the mapped one (a guess, between 1.02 at
                                          # 3 Kings, whose mapped line rides well, and 1.49 at Golden Peak)
KEEP = 0.95                               # a line laid before stays unless the best is better than this: grooming moves the ground
                                          # a little, and a new line would groom it, and so on
TREES_M = 4                               # the way through keeps this from the forest (park_trees.LANE_CLEAR_M)
STEP_M = 10                               # and is looked at this often
RUN_IN_M = 70                             # where the park check starts a rider from a stand above a Large (Unity docs/dev/park.md)
SIDEWAYS = 4                              # metres down for each one across that a rider or a line moves (taste call)


@dataclass(frozen=True)
class Slope:
    line: list                            # [[x, y, z], ...], top first
    score: float
    own: bool                             # a line of its own, not the mapped run's
    lanes: int = 0                        # and what won: this many side by side
    good: float = 0                       # their mean worth, 0 to 1


class Field:
    """the ground round a run on a grid, row 0 north: what a park may stand on, and how it falls"""

    def __init__(self, line, height, canopy, blocked=None, walls=None, ends=False):
        """`ends`: `line` is the part of a run a park is on, so nothing past either end is it; `height`,
        `canopy`: at arrays of x and y, NaN where nothing is known; `blocked`: ground no feature may touch;
        `walls`: other runs and roads, past which the snow is not this run's"""
        self.line = line
        lo, hi = line.p[:, :2].min(0) - ROUND_M, line.p[:, :2].max(0) + ROUND_M
        self.x0, self.y1 = lo[0], hi[1]
        x, y = np.arange(lo[0], hi[0], CELL_M) + CELL_M / 2, hi[1] - np.arange(0, hi[1] - lo[1], CELL_M) - CELL_M / 2
        self.x, self.y = np.meshgrid(x, y)
        z = np.asarray(height(self.x, self.y), np.float64)
        known = np.isfinite(z)
        z = np.where(known, z, np.nanmean(z) if known.any() else 0)
        near = ndimage.uniform_filter(z, 3, mode="nearest")
        gy, gx = np.gradient(near, CELL_M)
        self.gx, self.gy = (ndimage.uniform_filter(g, 9, mode="nearest") for g in (gx, -gy))
        self.z = ndimage.uniform_filter(z, 5, mode="nearest")
        wood = canopy(self.x.ravel(), self.y.ravel()).reshape(z.shape) > CANOPY
        self.trees = ndimage.distance_transform_edt(np.pad(~wood, 1, constant_values=True))[1:-1, 1:-1] * CELL_M
        self.known = ~ndimage.binary_dilation(~known, iterations=5)
        self.middle = shapely.LineString(line.p[:, :2])
        # nothing above the top of the run, where a rider comes in
        top = self.at(self.z, *line.p[:1, :2].T)[0]
        self.clear = ((self.trees >= EDGE_M) & self.known & (self.z <= top) & self._seen(wood | self._on(walls))
                      & ~ndimage.binary_dilation(self._on(blocked)))
        if ends:
            down = shapely.line_locate_point(self.middle, shapely.points(self.x.ravel(), self.y.ravel())).reshape(z.shape)
            self.clear &= (down > 0) & (down < self.middle.length)

    @classmethod
    def of(cls, pack_dir, meta, feats, run, line, blocked=None):
        heights, canopy = Heights(pack_dir, meta), read_mask_channel(pack_dir, meta, 3)

        def height(x, y):
            return heights.window(x[0, 0] - CELL_M / 2, y[0, 0] + CELL_M / 2, x.shape[1], x.shape[0], CELL_M)
        return cls(line, height, lambda x, y: sample(canopy, meta["mask"], x, y), blocked,
                   in_the_way({**feats, "lifts": [], "buildings": []}, run), "part" in run)

    def _on(self, shape):
        if shape is None or shape.is_empty:
            return np.zeros(self.x.shape, bool)
        shapely.prepare(shape)
        return shapely.contains_xy(shape, self.x.ravel(), self.y.ravel()).reshape(self.x.shape)

    def at(self, grid, x, y, outside=0):
        return ndimage.map_coordinates(np.asarray(grid, np.float64), [(self.y1 - y) / CELL_M - 0.5, (x - self.x0) / CELL_M - 0.5],
                                       order=1, cval=outside)

    def _seen(self, wall):
        """the cells within FAR_M with nothing of `wall` straight across to the run"""
        far = shapely.distance(shapely.points(self.x.ravel(), self.y.ravel()), self.middle).reshape(self.x.shape)
        r, c = np.nonzero(far <= FAR_M)
        p = np.column_stack([self.x[r, c], self.y[r, c]])
        foot = shapely.get_coordinates(shapely.line_interpolate_point(
            self.middle, shapely.line_locate_point(self.middle, shapely.points(p))))
        wall, hit = wall & (far > CELL_M), np.zeros(len(p), bool)      # the run's own middle hides nothing
        for k in np.linspace(0, 1, FAR_M // CELL_M + 1):
            q = foot + (p - foot) * k
            hit |= self.at(wall, q[:, 0], q[:, 1]) > 0.5
        out = np.zeros(far.shape, bool)
        out[r[~hit], c[~hit]] = True
        return out

    def worth(self, clear, x, y, ux, uy, least=PITCH_DEG[0]):
        """(what a lane is worth at each place going the way (ux, uy), 0 to 1, and nothing where it is mellower than `least`; where
        it is clear)"""
        ok = self.at(clear, x, y) > 0.5
        gx, gy = self.at(self.gx, x, y), self.at(self.gy, x, y)
        fall, side = -(gx * ux + gy * uy), np.abs(gx * uy - gy * ux)
        pitch = np.degrees(np.arctan(fall))
        good = ok & (pitch >= least) & (pitch <= PITCH_DEG[1])
        return np.where(good, np.clip(1 - side / np.maximum(fall, 1e-3) / MAX_ASIDE, 0, 1), 0), ok

    def down_run(self, offsets):
        """`worth` down the mapped line, a row each CELL_M and a column each offset; nothing where it bends"""
        d = np.arange(0, self.line.length, CELL_M)
        p, end = (np.array([self.line.point(v) for v in d + more]) for more in (0, BEND_OVER_M))
        ux, uy = np.sin(p[:, 2]), np.cos(p[:, 2])
        bent = np.hypot(end[:, 0] - p[:, 0] - BEND_OVER_M * ux, end[:, 1] - p[:, 1] - BEND_OVER_M * uy) > MAX_BEND_M
        ux, uy = ux[:, None], uy[:, None]
        q, ok = self.worth(self.clear, p[:, :1] + offsets * uy, p[:, 1:2] - offsets * ux, ux, uy)
        return np.where(bent[:, None] & (d[:, None] + BEND_OVER_M <= self.line.length), 0, q), ok

    def way(self, line, to=None):
        """None when a rider gets from the top of `line` to `to` metres down it clear of the forest and never uphill, moving
        across no faster than SIDEWAYS; else (how far he gets, why no further)"""
        across = np.arange(-FAR_M, FAR_M + 0.1, STEP_M / SIDEWAYS)
        reached = above = None
        for d in np.arange(0, line.length if to is None else min(to, line.length), STEP_M):
            p = np.array([line.point(d, o)[:2] for o in across])
            clear = (self.at(self.trees, p[:, 0], p[:, 1]) >= TREES_M) & (self.at(self.known, p[:, 0], p[:, 1]) > 0.5)
            z = self.at(self.z, p[:, 0], p[:, 1])
            if reached is None:
                here = clear
            else:
                here = np.zeros_like(clear)
                for move in (-1, 0, 1):
                    a, b = np.arange(max(0, -move), len(across) - max(0, move)), np.arange(max(0, move), len(across) + min(0, move))
                    here[b] |= reached[a] & clear[b] & (z[b] <= above[a])
            if not here.any():
                return float(d), f"{'forest' if not clear.any() else 'uphill or forest'} across the way through at {d:.0f} m"
            reached, above = here, z
        return None

    def open_above(self, line, blocked):
        """how many metres straight up from the top of `line` are open snow on the way down, to RUN_IN_M"""
        x, y, h = line.point(0)
        d = np.arange(0, RUN_IN_M + 1, STEP_M)
        x, y = x - d * math.sin(h), y - d * math.cos(h)
        z = self.at(self.z, x, y)
        fine = ((self.at(self.trees, x, y) >= EDGE_M) & (self.at(self.known, x, y) > 0.5) & (np.diff(z, prepend=z[0] - 1) > 0)
                & ~shapely.contains_xy(blocked, x, y))
        return int(d[max(0, (len(d) if fine.all() else int(np.argmin(fine))) - 1)])

    def below(self, x, y):
        """the cells a rider reaches from the places x, y going down only, EDGE_M from the forest"""
        free, got, todo = (self.trees >= EDGE_M) & self.known, np.zeros(self.z.shape, bool), []
        for r, c in zip(((self.y1 - y) // CELL_M).astype(int), ((x - self.x0) // CELL_M).astype(int)):
            if 0 <= r < free.shape[0] and 0 <= c < free.shape[1] and free[r, c] and not got[r, c]:
                got[r, c] = True
                todo.append((r, c))
        while todo:
            r, c = todo.pop()
            for k in range(max(0, r - 1), min(free.shape[0], r + 2)):
                for m in range(max(0, c - 1), min(free.shape[1], c + 2)):
                    if free[k, m] and not got[k, m] and self.z[k, m] < self.z[r, c]:
                        got[k, m] = True
                        todo.append((k, m))
        return got


def _longest(worth, open_, least):
    """for each column (its best sum over `least` rows or more with no SHUT_M stretch shut, the first row, the row after)"""
    shut = ndimage.binary_opening(~open_, np.ones((round(SHUT_M / CELL_M), 1)))
    out = []
    for j in range(worth.shape[1]):
        best, edges = (0.0, 0, 0), np.flatnonzero(np.diff(np.concatenate([[1], shut[:, j].astype(int), [1]])))
        for a, b in zip(edges[::2], edges[1::2]):
            if b - a < least:
                continue
            total = np.concatenate([[0], np.cumsum(worth[a:b, j])])
            low = np.minimum.accumulate(total)
            start = np.maximum.accumulate(np.where(total == low, np.arange(len(total)), 0))
            gain = total[least:] - low[:len(total) - least]
            k = int(np.argmax(gain))
            if gain[k] > best[0]:
                best = float(gain[k]), int(a + start[k]), int(a + k + least)
        out.append(best)
    return out


def _windows(q, ok, least):
    """[(score, lanes, column of the first lane, first row, row after, mean worth)] of the best stretches of lanes side by side"""
    out, apart = [], LINES_APART_M // CELL_M
    for n in range(1, MOST + 1):
        wide = (n - 1) * apart
        if q.shape[1] <= wide:
            break
        lanes = [slice(i * apart, q.shape[1] - wide + i * apart) for i in range(n)]
        total, open_ = sum(q[:, s] for s in lanes), sum(ok[:, s].astype(int) for s in lanes) > 0
        for j, (score, a, b) in enumerate(_longest((total - STATION_COST * n) * CELL_M, open_, least)):
            if score > 0:
                out.append((score, n, j, a, b, float(total[a:b, j].mean() / n)))
    return out


def straight(field, clear=None, least=MIN_M):
    """the best straight line at each heading, `least` metres or longer, the best first"""
    clear = field.clear if clear is None else clear
    if not clear.any():
        return []
    fall = np.degrees(np.arctan2(-field.gx[clear], -field.gy[clear]))
    cx, cy, out = field.x[clear], field.y[clear], []
    for turn in range(0, 360, TURN_DEG):
        if np.mean(np.abs((fall - turn + 180) % 360 - 180) < 30) < 0.03:      # hardly any of the ground falls this way
            continue
        ux, uy = math.sin(math.radians(turn)), math.cos(math.radians(turn))
        s, t = cx * ux + cy * uy, cx * uy - cy * ux
        s, t = np.arange(s.min(), s.max() + CELL_M, CELL_M), np.arange(t.min(), t.max() + CELL_M, CELL_M)
        down, across = np.meshgrid(s, t, indexing="ij")
        found = _windows(*field.worth(clear, down * ux + across * uy, down * uy - across * ux, ux, uy), math.ceil(least / CELL_M) + 1)
        if not found:
            continue
        score, n, j, a, b, good = max(found, key=lambda w: w[0])
        mid = t[j] + (n - 1) * LINES_APART_M / 2
        ends = np.array([[v * ux + mid * uy, v * uy - mid * ux] for v in (s[a], s[b - 1])])
        z = field.at(field.z, ends[:, 0], ends[:, 1])
        if z[0] > z[1]:
            out.append(Slope([[round(float(v), 1) for v in (*e, h)] for e, h in zip(ends, z)], score, True, n, good))
    return sorted(out, key=lambda w: -w.score)


def _down(field, line, d, lanes, clear=None, least=PITCH_DEG[0]):
    """`worth` at `d` metres down a straight line, a column each of `lanes` side by side"""
    x, y, h = line.point(0)
    ux, uy, o = math.sin(h), math.cos(h), (np.arange(lanes) - (lanes - 1) / 2) * LINES_APART_M
    x, y = x + d[:, None] * ux + o * uy, y + d[:, None] * uy - o * ux
    return field.worth(field.clear if clear is None else clear, x, y, ux, uy, least)


def score_of(field, line):
    """what a straight line laid before is worth on this ground: its best stretch"""
    line, best = parks.Line(line), 0
    d = np.arange(0, line.length + CELL_M / 2, CELL_M)
    for n in range(1, MOST + 1):
        q, ok = _down(field, line, d, n)
        total = (q.sum(1) - STATION_COST * n)[:, None] * CELL_M
        best = max(best, _longest(total, ok.any(1)[:, None], min(math.ceil(MIN_M / CELL_M) + 1, len(d)))[0][0])
    return best


def longer(field, slope, clear=None):
    """a slope of its own, carried on down while half its lanes still hold a rail: clear, no steeper than a park, no mellower than
    RAIL_DEG and falling no more to a side than down. Jumps need the slope that was scored; rails go on below them"""
    line = parks.Line(slope.line)
    d = np.arange(line.length + CELL_M, line.length + MIN_M, CELL_M)
    fine = (_down(field, line, d, slope.lanes, clear, RAIL_DEG)[0] > 0).sum(1) * 2 >= slope.lanes
    more = int(np.argmin(fine)) if not fine.all() else len(fine)
    if not more:
        return slope
    x, y, h = line.point(0)
    x, y = (float(v + d[more - 1] * w) for v, w in ((x, math.sin(h)), (y, math.cos(h))))
    z = float(field.at(field.z, np.array([x]), np.array([y]))[0])
    return replace(slope, line=[slope.line[0], [round(v, 1) for v in (x, y, z)]]) if z < slope.line[-1][2] else slope


def mapped(field):
    """the mapped line, with the score of its best stretch"""
    line = field.line
    least = min(MIN_M, line.length - 2 * CELL_M) // CELL_M
    q, ok = field.down_run(np.arange(-FAR_M, FAR_M + 1, CELL_M))
    best = max(_windows(q, ok, int(least) + 1), key=lambda w: w[0], default=(0, 0, 0, 0, 0, 0))
    return Slope(line.p.tolist(), best[0], False, best[1], best[5])


def choose(field, keep=None):
    """-> [Slope, ...], the one a park goes on first and the next to try if nothing fits there. `keep`: a line laid before"""
    run = mapped(field)
    if field.line.length < MIN_M:
        return [run]
    own = [longer(field, s) for s in straight(field)[:3]]
    if keep and own:
        old = Slope(keep, score_of(field, keep), True)
        if old.score >= KEEP * own[0].score:
            own.insert(0, old)
    own = [s for s in own if s.score >= BEATS * run.score * (KEEP if s.line == keep else 1)]
    return own + [run]


def lower(field, slope, last, to):
    """the best open slope for a further section, or None: below `to` metres down `slope`, and where a rider gets from `last` metres
    down it, the last feature's end, without forest or a climb"""
    line = parks.Line(slope.line)
    ends = np.array([line.point(last, o)[:2] for o in range(-LINES_APART_M, LINES_APART_M + 1, CELL_M)])
    z = field.at(field.z, *np.array(line.point(to)[:2])[:, None])
    clear = field.clear & field.below(ends[:, 0], ends[:, 1]) & (field.z < z[0])
    found = straight(field, clear, MIN_BELOW_M)
    return longer(field, found[0], clear) if found else None
