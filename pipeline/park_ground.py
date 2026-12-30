"""FEAT-890: the ground a terrain park has: its pitch and evenness, how wide the snow between the trees is, and what stands in it.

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
from scipy import ndimage

import parks
from canopy_spots import run_half_width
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
GROOM_M = 30                              # groomed this far either side of a run's middle at most: both lines and room to ride past
# a park on a line of its own (park_slope.py): the snow is looked at this far to each side of it, and it gets a third lane where
# the lanes leave RIDE_PAST_M of open snow, so from 90 m, and a fourth from 106 m, each for as long as a section of five rails.
# FITTED TO TWO PARKS: Golden Peak, 92 m wide at the least, has 3 lanes abreast by hand, and Freeway, 68 m, has 2
OWN_ACROSS = np.arange(-80, 81, 2)
RIDE_PAST_M, SECTION_M = 38, 190
TOWER_M, BUILDING_M, ROAD_M = 6, 6, 4     # what a feature and its run-out keep from each (taste calls)
# under the snow in winter, as the game has it (RoadNetwork.cs SUMMER): a hiking path or a dirt road down a run is no road
SUMMER = {"path", "footway", "cycleway", "steps", "bridleway", "track"}
RUN_M = 8                                 # from another run's middle: its riders pass the feature, not cross it
PIPE_M = 6                                # from a pipe's edge
RUN_OUT_M = 10                            # the way out of a feature that is kept clear too
# how the game lays a rail or box (Unity at park_check.UNITY_REF): on snow smoothed over this many metres (SmoothSnow.cs:17), down the
# line from its uphill end to this far past its length (PackParks.cs JibGradeExtra, LayJib)
SMOOTH_M, GRADE_PAST_M = 3, 4


@dataclass(frozen=True)
class Stretch:
    """a piece of the run with room for `len(offsets)` lines, each at its metres to the right of the run's middle"""
    start: int
    end: int
    offsets: tuple


def _band(open_, across):
    """(left, right) of the open ground round the line's middle, or the nearest there is within a line's width; (0, 0): none"""
    mid = len(across) // 2
    near = [i for i in range(len(across)) if open_[i] and abs(across[i]) <= LINES_APART_M]
    if not near:
        return 0, 0
    a = b = min(near, key=lambda i: (abs(i - mid), i))
    while a > 0 and open_[a - 1]:
        a -= 1
    while b < len(across) - 1 and open_[b + 1]:
        b += 1
    return int(across[a]), int(across[b])


def bands(line, canopy, across=ACROSS):
    """`_band` every STEP_M down `line`; `canopy(x, y)`: the forest's share at arrays of places"""
    out = []
    for d in range(0, math.ceil(line.length), STEP_M):
        p = np.array([line.point(d, o)[:2] for o in across])
        out.append(_band(canopy(p[:, 0], p[:, 1]) <= CANOPY, across))
    return out


def groomed(line, canopy, out_m=GROOM_M):
    """the ground of a generated park the build grooms: strips down its line as lines of (x, y), 2 m apart from edge to edge of
    the cut, `out_m` to each side at most. From the line and the forest alone, never the lineup: moving a feature must not move
    the ground it was fitted to"""
    across = np.arange(-(out_m // 2) * 2, out_m + 1, 2)
    got, out = bands(line, canopy, across), []
    for o in across:
        strip = []
        for i, (left, right) in enumerate([*got, (0, 0)]):
            if left < right and left <= o <= right:
                strip += [line.point(min(i * STEP_M + d, line.length), o)[:2] for d in (0, STEP_M)]
            elif strip:
                out.append(strip)
                strip = []
    return out


def groomed_parks(layout, runs, canopy):
    """`groomed` for each park of a generated layout: one on a line of its own along that and out to its width, which its farthest
    lane sets (park_gen.lay), any other along its run, once however many parks are on it. A person's layout: none (parks.lanes)"""
    if not (layout or {}).get("generated"):
        return []
    by_id, out, done = {r["osmId"]: r for r in runs}, [], set()
    for p in layout.get("parks") or []:
        run = by_id.get(p.get("osm"))
        if run is None or not p.get("lines") or ("line" not in p and run["osmId"] in done):
            continue
        if "line" not in p:
            done.add(run["osmId"])
        out += groomed(parks.Line(parks.own_line(p, run, "parks.json")), canopy, math.ceil(p["width"] / 2) if "line" in p else GROOM_M)
    return out


def own_stretches(bands, small=-1, most=4):
    """`stretches` of a park on a line of its own: up to `most` lanes, each stretch's as near the line as the trees allow, from the
    side away from `small` (-1: the rider's left), where the smallest goes"""
    def fit(left, right, n):
        half = (n - 1) * LINES_APART_M / 2 + EDGE_M
        if right - left < 2 * half + (RIDE_PAST_M if n > 2 else 0):
            return None
        mid = round(min(max(0, left + half), right - half))
        return tuple(int(mid - small * ((n - 1) / 2 - i) * LINES_APART_M) for i in range(n))
    return stretches(bands, most, fit=fit, least=lambda n: SECTION_M if n > 2 else MIN_STRETCH_M)


def _offsets(lines, left, right):
    """the main line, the small one and the rails across a band: the main one in the middle of three, on the right of two"""
    mid, half = round((left + right) / 2), LINES_APART_M // 2
    return tuple(mid + o for o in {1: (0,), 2: (half, -half), 3: (0, -LINES_APART_M, LINES_APART_M)}[lines])


def _fit(left, right, n):
    """the offsets of `n` lines across a band, or None where it is too narrow for them"""
    return None if right - left < (n - 1) * LINES_APART_M + 2 * EDGE_M else _offsets(n, left, right)


def stretches(bands, most=2, step=STEP_M, fit=_fit, least=lambda n: MIN_STRETCH_M):
    """the run cut where the trees close in or open up: from the top, each piece the one that holds the most line, so a
    narrow place ends a stretch and not the park. `bands`: (left, right) every `step` m; `most`: lines side by side, each
    number of them for `least` m or more"""
    out, i = [], 0
    while i < len(bands):
        best = None
        for n in range(most, 0, -1):
            left, right, j = -math.inf, math.inf, i
            while j < len(bands):
                a, b = max(left, bands[j][0]), min(right, bands[j][1])
                if not fit(a, b, n):
                    break
                left, right, j = a, b, j + 1
            if (j - i) * step >= least(n) and (best is None or n * (j - i) > best[0]):
                best = n * (j - i), j, fit(left, right, n)
        if best:
            out.append(Stretch(i * step, best[1] * step, best[2]))
        i = best[1] if best else i + 1
    return out


def run_stretches(bands, most=2):
    """`stretches` of a park that follows its run: no lane past what the build grooms, however wide the cut is"""
    return stretches([(max(a, -GROOM_M), min(b, GROOM_M)) for a, b in bands], most)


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
    """what is under and beside a park's run, by metres down it and metres to its right; `above`: the metres of open snow straight
    above its top, where a rider may start for its first jump"""
    above = 0

    def __init__(self, line, height, mogul, bands=None, blocked=None, heights=None):
        """`height` at a place, `heights` the same at arrays of them"""
        self.line, self.height, self.mogul = line, height, mogul
        self.heights = heights or np.vectorize(height, otypes=[float])
        self.bands = bands or [(int(ACROSS[0]), int(ACROSS[-1]))] * math.ceil(line.length / STEP_M)
        self.blocked = blocked or shapely.Polygon()
        shapely.prepare(self.blocked)

    @classmethod
    def of(cls, pack_dir, meta, line, blocked=None, across=ACROSS):
        heights, moguls = Heights(pack_dir, meta), None
        if meta.get("moguls"):
            moguls = read_mask_channel(pack_dir, meta, 0, "moguls")
        canopy = read_mask_channel(pack_dir, meta, 3)
        return cls(line, lambda x, y: float(heights.window(x - 0.5, y + 0.5, 1, 1, 1)[0, 0]),
                   lambda x, y: 0 if moguls is None else sample(moguls, meta["moguls"], x, y),
                   bands(line, lambda x, y: sample(canopy, meta["mask"], x, y), across), blocked, heights.at)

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
        """how far the snow under a rail or box strays from the line the game stands it on, to the centimetre, every half metre as its
        own test looks (Unity ParkSmoothTests.cs:201 RailsAndBoxesStandAtTheirHeight: under 0.2 m)"""
        x, y, h = self.line.point(at, offset)
        far = length + GRADE_PAST_M
        d = np.append(np.arange(0, length + 0.01, 0.5), far)
        z = self.smooth(x + math.sin(h) * d, y + math.cos(h) * d)
        off = np.abs(z - (z[0] + (z[-1] - z[0]) * d / far)).max()
        return round(float(off), 2) if np.isfinite(off) else math.inf

    def smooth(self, x, y):
        """the snow's height at arrays of places close together, as the game grooms it: a Gaussian mean, cut off at three spreads"""
        x0, y0 = (math.floor(v.min()) - 3 * SMOOTH_M - 0.5 for v in (x, y))
        gx, gy = (v0 + np.arange(math.ceil(v.max() - v0) + 3 * SMOOTH_M + 2) for v, v0 in ((x, x0), (y, y0)))
        px, py = np.meshgrid(gx, gy)
        z = ndimage.gaussian_filter(self.heights(px.ravel(), py.ravel()).reshape(px.shape).astype(float), SMOOTH_M, truncate=3)
        return ndimage.map_coordinates(z, [y - y0, x - x0], order=1)

    def fits(self, at, offset, length):
        """a feature here lies along the run, with no moguls under it and nothing in its way or its run-out's"""
        p = self.ahead(at, offset, length)
        end = self.line.point(at + length, offset)[:2]
        return (math.dist(p[-1], end) <= MAX_BEND_M and np.max(self.mogul(p[:, 0], p[:, 1])) <= MAX_MOGUL
                and not self.blocked.intersects(shapely.LineString(self.ahead(at, offset, length + RUN_OUT_M))))

    def keep_off(self, features):
        """the ground of a park already laid out, for the next one beside it: as far off as one lane is from the next"""
        return shapely.union_all([shapely.LineString(self.ahead(f["at"], f["offset"], f["length"])).buffer(LINES_APART_M) for f in features])


def piece(line, a, b):
    """the points of `line` from `a` to `b` metres down it, as a layout's `line` has them"""
    at = [a, *(s for s in line.s if a + 0.5 < s < b - 0.5), b]
    return [[round(float(np.interp(v, line.s, line.p[:, k])), 2) for k in range(3)] for v in at]


def corridor(run):
    """the ground of a mapped run, as one shape"""
    if run.get("area"):
        return shapely.Polygon([p[:2] for p in run["points"]]).buffer(0)
    return shapely.LineString([p[:2] for p in run["points"]]).buffer(run_half_width(run), cap_style="flat")


def share(ground, taken):
    """how much of `ground` lies on `taken`, 0 to 1"""
    return ground.intersection(taken).area / ground.area if ground.area else 0


def read(pack_dir, name):
    with open(os.path.join(pack_dir, name), encoding="utf-8") as f:
        return json.load(f)
