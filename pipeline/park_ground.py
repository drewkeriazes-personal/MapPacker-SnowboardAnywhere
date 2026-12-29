"""FEAT-890: the ground a terrain park has: its pitch and evenness, how wide the cut through the trees is, and what stands in it.

Measured from the pack and never looked up by difficulty, which gives every intermediate run 36 m (canopy_spots.py). The
forest's edge sets how many lines fit side by side, stretch by stretch (`stretches`); a tower, a building, a road, another
run or a pipe only keeps a feature off itself (`fits`), so one tower never empties a park.
"""
import json
import math
import os
from dataclasses import dataclass

import numpy as np
import shapely

from pack_geom import Heights
from pack_report import sample
from piste_dir import read_mask_channel

PITCH_OVER_M = 40
ASIDE_M = 4                               # the side slope is taken this far to each side of the line
MAX_MOGUL = 0.05                          # mogul strength (0..1) under a feature
MAX_BEND_M = 1.5                          # a feature is straight: how far the run may bend away from its end
CANOPY = 0.5                              # the mask's canopy share where the forest starts
ACROSS = np.arange(-40, 41, 2)            # m to the right of the line where the forest is looked for
STEP_M = 10                               # and how often down it
LINES_APART_M = 16
EDGE_M = 10                               # from a line's middle to the forest: half a Large's landing, and room beside it
MIN_STRETCH_M = 60
GROOM_M = 30                              # groomed this far either side of the middle at most: both lines and room to ride past
TOWER_M, BUILDING_M, ROAD_M = 6, 6, 4     # what a feature and its run-out keep from each (taste calls)
# under the snow in winter, as the game has it (RoadNetwork.cs SUMMER): a hiking path or a dirt road down a run is no road
SUMMER = {"path", "footway", "cycleway", "steps", "bridleway", "track"}
RUN_M = 8                                 # from another run's middle: its riders pass the feature, not cross it
PIPE_M = 6                                # from a pipe's edge
RUN_OUT_M = 10                            # the way out of a feature that is kept clear too


@dataclass(frozen=True)
class Stretch:
    """a piece of the run with room for `len(offsets)` lines, each at its metres to the right of the run's middle"""
    start: int
    end: int
    offsets: tuple


def _band(open_):
    """(left, right) of the open ground round the line's middle, or the nearest there is within a line's width; (0, 0): none"""
    mid = len(ACROSS) // 2
    near = [i for i in range(len(ACROSS)) if open_[i] and abs(ACROSS[i]) <= LINES_APART_M]
    if not near:
        return 0, 0
    a = b = min(near, key=lambda i: (abs(i - mid), i))
    while a > 0 and open_[a - 1]:
        a -= 1
    while b < len(ACROSS) - 1 and open_[b + 1]:
        b += 1
    return int(ACROSS[a]), int(ACROSS[b])


def bands(line, canopy):
    """`_band` every STEP_M down `line`; `canopy(x, y)`: the forest's share at arrays of places"""
    out = []
    for d in range(0, math.ceil(line.length), STEP_M):
        p = np.array([line.point(d, o)[:2] for o in ACROSS])
        out.append(_band(canopy(p[:, 0], p[:, 1]) <= CANOPY))
    return out


def groomed(line, canopy):
    """the ground of a generated park the build grooms: strips down the run as lines of (x, y), 2 m apart from edge to edge of
    the cut. From the run and the forest alone, never the lineup: moving a feature must not move the ground it was fitted to"""
    got, out = bands(line, canopy), []
    for o in ACROSS[np.abs(ACROSS) <= GROOM_M]:
        strip = []
        for i, (left, right) in enumerate([*got, (0, 0)]):
            if left < right and left <= o <= right:
                strip += [line.point(min(i * STEP_M + d, line.length), o)[:2] for d in (0, STEP_M)]
            elif strip:
                out.append(strip)
                strip = []
    return out


def _offsets(lines, left, right):
    """the main line, the small one and the rails across a band: the main one in the middle of three, on the right of two"""
    mid, half = round((left + right) / 2), LINES_APART_M // 2
    return tuple(mid + o for o in {1: (0,), 2: (half, -half), 3: (0, -LINES_APART_M, LINES_APART_M)}[lines])


def stretches(bands, most=2, step=STEP_M):
    """the run cut where the trees close in or open up: from the top, each piece the one that holds the most line, so a
    narrow place ends a stretch and not the park. `bands`: (left, right) every `step` m; `most`: lines side by side"""
    out, i = [], 0
    while i < len(bands):
        best = None
        for n in range(most, 0, -1):
            left, right, j = -math.inf, math.inf, i
            while j < len(bands):
                a, b = max(left, bands[j][0]), min(right, bands[j][1])
                if b - a < (n - 1) * LINES_APART_M + 2 * EDGE_M:
                    break
                left, right, j = a, b, j + 1
            if (j - i) * step >= MIN_STRETCH_M and (best is None or n * (j - i) > best[0]):
                best = n * (j - i), j, _offsets(n, left, right)
        if best:
            out.append(Stretch(i * step, best[1] * step, best[2]))
        i = best[1] if best else i + 1
    return out


def in_the_way(feats, run, pipes=()):
    """the ground no feature may touch, as one shape: lift towers and stations, buildings, roads, other runs' middles, pipes"""
    line = lambda pts: shapely.LineString([p[:2] for p in pts])  # noqa: E731
    out = [shapely.Point(p[:2]).buffer(TOWER_M) for l in feats.get("lifts") or [] for p in [*l["towers"], *l["stations"]]]
    out += [shapely.Polygon([p[:2] for p in b["points"]]).buffer(BUILDING_M) for b in feats.get("buildings") or [] if len(b["points"]) > 3]
    out += [line(r["points"]).buffer((r.get("width") or 0) / 2 + ROAD_M) for r in feats.get("roads") or []
            if len(r["points"]) > 1 and r.get("kind") not in SUMMER]
    out += [line(r["points"]).buffer(RUN_M) for r in feats["runs"]
            if r["osmId"] != run["osmId"] and not r.get("area") and len(r["points"]) > 1]
    out += [line(p["line"]).buffer(p["width"] / 2 + PIPE_M) for p in pipes if p.get("width") and len(p["line"]) > 1]
    return shapely.union_all(out)


class Ground:
    """what is under and beside a park's run, by metres down it and metres to its right"""

    def __init__(self, line, height, mogul, bands=None, blocked=None):
        self.line, self.height, self.mogul = line, height, mogul
        self.bands = bands or [(int(ACROSS[0]), int(ACROSS[-1]))] * math.ceil(line.length / STEP_M)
        self.blocked = blocked or shapely.Polygon()
        shapely.prepare(self.blocked)

    @classmethod
    def of(cls, pack_dir, meta, line, blocked=None):
        heights, moguls = Heights(pack_dir, meta), None
        if meta.get("moguls"):
            moguls = read_mask_channel(pack_dir, meta, 0, "moguls")
        canopy = read_mask_channel(pack_dir, meta, 3)
        return cls(line, lambda x, y: float(heights.window(x - 0.5, y + 0.5, 1, 1, 1)[0, 0]),
                   lambda x, y: 0 if moguls is None else sample(moguls, meta["moguls"], x, y),
                   bands(line, lambda x, y: sample(canopy, meta["mask"], x, y)), blocked)

    def ahead(self, at, offset, length):
        """[x, y] every metre straight on from a feature's uphill end"""
        x, y, h = self.line.point(at, offset)
        d = np.arange(0, math.ceil(length) + 1)
        return np.column_stack([x + math.sin(h) * d, y + math.cos(h) * d])

    def pitch(self, at, offset):
        p = self.ahead(at, offset, PITCH_OVER_M)
        return math.degrees(math.atan2(self.height(*p[0]) - self.height(*p[-1]), PITCH_OVER_M))

    def aside(self, at, offset, stand=False):
        """how much the hill above a jump falls to a side for each metre it falls down the line, over the PITCH_OVER_M a rider
        comes in on: past 1 he edges against it all the way and arrives slower than the park check has it. From a `stand`, the
        worse half: with no speed he does not get over a flat top"""
        x, y, h = self.line.point(at, offset)
        ux, uy = math.sin(h), math.cos(h)

        def over(near, far):
            way = [(x - ux * d, y - uy * d) for d in range(near, far + 1, 5)]
            side = np.mean([self.height(a - uy * ASIDE_M, b + ux * ASIDE_M) - self.height(a + uy * ASIDE_M, b - ux * ASIDE_M)
                            for a, b in way]) / (2 * ASIDE_M)
            fall = (self.height(*way[-1]) - self.height(*way[0])) / (far - near)
            return abs(side) / fall if fall > 0 else math.inf
        half = PITCH_OVER_M // 2
        return max(over(0, half), over(half, PITCH_OVER_M)) if stand else over(0, PITCH_OVER_M)

    def uneven(self, at, offset, length):
        """how far the ground strays from the straight line from one end of a feature to the other, to the centimetre"""
        z = np.array([self.height(*p) for p in self.ahead(at, offset, length)])
        return round(float(np.abs(z - np.linspace(z[0], z[-1], len(z))).max()), 2)

    def fits(self, at, offset, length):
        """a feature here lies along the run, with no moguls under it and nothing in its way or its run-out's"""
        p = self.ahead(at, offset, length)
        end = self.line.point(at + length, offset)[:2]
        return (math.dist(p[-1], end) <= MAX_BEND_M and np.max(self.mogul(p[:, 0], p[:, 1])) <= MAX_MOGUL
                and not self.blocked.intersects(shapely.LineString(self.ahead(at, offset, length + RUN_OUT_M))))

    def keep_off(self, features):
        """the ground of a park already laid out, for the next one beside it"""
        return shapely.union_all([shapely.LineString(self.ahead(f["at"], f["offset"], f["length"])).buffer(EDGE_M) for f in features])


def read(pack_dir, name):
    with open(os.path.join(pack_dir, name), encoding="utf-8") as f:
        return json.load(f)
