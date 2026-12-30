"""DATA-018: the terrain parks of a pack, from the resort's hand layout and OpenStreetMap.

A park is a run: OSM maps most parks as a `downhill` way named after the park (Vail's `Golden Peak Terrain Park`,
Breckenridge's `Freeway Terrain Park & Pipe`), some as `piste:type=snow_park`, and a halfpipe as
`man_made=piste:halfpipe`. What is in a park changes every season and OSM does not say, so the lineup is hand
written in `resorts/<slug>/parks.json` against the resort's own park list, and `pack_content.py` turns it into
`features.json` `parks` (docs/pack-format.md > Terrain parks has both shapes).

The layout places each feature by `at`, metres along the park's run from its higher end, and `offset`, metres to the
rider's right facing down it, so it survives small OSM edits; the pack also gets each feature's `x`, `y` and
`heading` (degrees clockwise from north), so a game never walks the line itself. A park that does not follow its run has a
`line` of its own to count along, and then the run only says which park it is.
"""
import math
import re

import numpy as np
from shapely import get_parts, union_all
from shapely.geometry import LineString, Point, Polygon

from canopy_spots import run_half_width
from pack_geom import along

SIZES = ("small", "medium", "large")      # a park's and a jump's: the Unity game's JumpSize (Small, Medium, Large)
JIB_KINDS = ("flat", "down", "flat-down", "down-flat-down", "rainbow", "kinked", "up-down", "up-flat-down")
RAIL_SHAPES = ("flat-bar", "double", "tube")    # a rail's make; without one it is the plain round rail
JIB_WIDTH = (0.05, 3)                     # metres across the top a game takes; without a width it is the type's usual
FEATURE_TYPES = ("jump", "rail", "box")
TOP_MOVED = 15                            # metres a run's top may move before the layout's distances are off
# m: the ground a cat grooms round each feature of a lineup. The game's widest lane is about 13 m a side, its lead at most 60 m
# and its longest jump 64 m with 15 m of lane past it (SnowboardAnywhere_Unity JumpShape.cs, docs/dev/park.md)
LANE_SIDE, LANE_UP, LANE_DOWN = 14, 60, 80
# m: the longest jump of each size a layout may have, from the hand layouts (44, 59 and 65 m)
LONGEST_JUMP_M = {"small": 45, "medium": 60, "large": 66}
HALF_WIDTH_M = {"small": 3.5, "medium": 5.5, "large": 7.5}      # half a jump's landing (Unity JumpSpec.cs)
JIB_HALF_M = 3.2                          # and half a rail's or box's groomed lane (Unity docs/dev/park.md)
# a pipe's snow (Unity PipeSnow.cs): the deck past each lip, the grade of its banks, and how much of an end's bank is not rounded off
PIPE_DECK_M, PIPE_BANK, PIPE_END = 8, 0.9, 0.75
OUTLINE_ROOM_M = 1                        # past a pipe's deck, inside its park's outline
# a race course OSM tags snow_park (Chamonix's Stade Géant and Piste de vitesse), by its name: not a terrain park
RACE_NAME = re.compile(r"\b(slalom|nastar|race|stade|vitesse|g[ée]ant)\b|\b(ski|snow|board|boarder) ?cross\b", re.I)
HALFPIPE = "piste:halfpipe"               # OSM man_made=piste:halfpipe: a way down the pipe, or its area


def _metres(tag):
    """an OSM length tag in metres ("19", "19 m"), or None"""
    try:
        v = float(str(tag).split()[0].rstrip("m"))
    except (ValueError, IndexError):
        return None
    return v if v > 0 else None


def osm_halfpipes(elements, way_points, ground):
    """the man_made=piste:halfpipe ways of an Overpass document as {osmId, name, points: [[x, y, z]...], area}, with
    the way's `width` and `height` tags in metres when it has them (build_pack.py writes them as `halfpipes`)"""
    out = []
    for el in elements:
        t = el.get("tags", {})
        if el.get("type") != "way" or t.get("man_made") != HALFPIPE:
            continue
        pts = way_points(el)
        if len(pts) < 2:
            continue
        rec = {"osmId": el["id"], "name": t.get("name"), "points": [[x, y, ground(x, y)] for x, y in pts],
               "area": len(pts) > 3 and pts[0] == pts[-1]}
        for k in ("width", "height"):
            if _metres(t.get(k)):
                rec[k] = _metres(t[k])
        out.append(rec)
    return out


class Line:
    """a park's centre line, from its higher end, walked by distance"""

    def __init__(self, pts):
        self.p = np.asarray(pts, np.float64)
        self.s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(self.p[:, :2], axis=0).T))])
        self.length = float(self.s[-1])

    def point(self, d, offset=0.0):
        """(x, y, heading in radians clockwise from north) `d` m along the line and `offset` m to its right"""
        x, y, tx, ty = along(self.p, self.s, d)
        return float(x + offset * ty), float(y - offset * tx), math.atan2(tx, ty)


def centre_line(points, area):
    """a run's or a halfpipe's points as a line from its higher end: a way whose first point is lower than its last
    reversed (traffic.py's rule, whatever the way does between), an area's long axis (of its minimum rotated
    rectangle), each end as high as the ring's nearest point"""
    if not area:
        return [list(p) for p in (points[::-1] if points[0][2] < points[-1][2] else points)]
    rect = list(Polygon([(p[0], p[1]) for p in points]).minimum_rotated_rectangle.exterior.coords)[:4]
    sides = [(rect[i], rect[(i + 1) % 4]) for i in range(4)]
    i = 0 if math.dist(*sides[0]) < math.dist(*sides[1]) else 1        # the short sides are i and i + 2
    ends = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in (sides[i], sides[i + 2])]
    line = [[x, y, min(points, key=lambda p: math.hypot(p[0] - x, p[1] - y))[2]] for x, y in ends]
    return line if line[0][2] >= line[1][2] else line[::-1]


def outline(run, line, width):
    """the park's ground as one open ring of [x, y]: an area run's own ring, else its line `width` m wide"""
    if run.get("area"):
        ring = [[p[0], p[1]] for p in run["points"]]
        return ring[:-1] if ring[0] == ring[-1] else ring
    poly = LineString([(p[0], p[1]) for p in line]).buffer(width / 2, cap_style="flat")
    return [[round(x, 2), round(y, 2)] for x, y in list(poly.exterior.coords)[:-1]]


def _without(ring, others):
    """a ring less the others: its largest piece, or as it was where nothing is shared"""
    taken = union_all([Polygon(o).buffer(0) for o in others])
    if not taken.intersects(Polygon(ring)):
        return ring
    left = max(get_parts(Polygon(ring).difference(taken)), key=lambda g: g.area)
    return [[round(x, 2), round(y, 2)] for x, y in list(left.exterior.coords)[:-1]]


def with_pipe(ring, pipe):
    """a park's ring grown by the pipe's snow from deck to deck, and OUTLINE_ROOM_M past it"""
    (ax, ay), (bx, by) = pipe["line"]
    more = OUTLINE_ROOM_M / math.dist((ax, ay), (bx, by))
    dx, dy = (bx - ax) * more, (by - ay) * more
    ground = LineString([(ax - dx, ay - dy), (bx + dx, by + dy)]).buffer(
        pipe["width"] / 2 + PIPE_DECK_M + OUTLINE_ROOM_M, cap_style="flat")
    both = Polygon(ring).union(ground)
    return [[round(x, 2), round(y, 2)] for x, y in list(both.exterior.coords)[:-1]] if both.geom_type == "Polygon" else ring


def _fail(where, what):
    raise SystemExit(f"{where}: {what}")


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def own_line(p, run, where):
    """the line a layout's park counts along, from its higher end: its own `line`, else its run's"""
    if "line" not in p:
        return centre_line(run["points"], run.get("area"))
    if "top" in p:
        _fail(where, "`top` guards a park that follows its run, and this one has a `line` of its own: take one out")
    pts = p["line"]
    if not isinstance(pts, list) or len(pts) < 2 or not all(
            isinstance(q, list) and len(q) == 3 and all(map(_number, q)) for q in pts):
        _fail(where, f"line {pts!r} is not two or more [x, y, z]")
    if any(a[:2] == b[:2] for a, b in zip(pts, pts[1:])):
        _fail(where, "its line has the same point twice in a row")
    if pts[0][2] <= pts[-1][2]:
        _fail(where, f"its line starts at {pts[0][2]:g} m and ends at {pts[-1][2]:g} m: write it from the top")
    return pts


def _place(line, at, offset, half, where):
    if not _number(at) or not 0 <= at <= line.length:
        _fail(where, f"at {at!r} is not on its run (0 to {line.length:.0f} m)")
    if not _number(offset) or abs(offset) > half:
        _fail(where, f"offset {offset!r} is outside the park ({half:g} m either side)")
    return line.point(at, offset)


def _feature(f, line, half, where):
    kind = f.get("type")
    if kind not in FEATURE_TYPES:
        _fail(where, f"type {kind!r} is not one of {', '.join(FEATURE_TYPES)}")
    out = {"type": kind}
    if kind == "jump":
        if f.get("size") not in SIZES:
            _fail(where, f"jump size {f.get('size')!r} is not one of {', '.join(SIZES)}")
        out["size"] = f["size"]
    else:
        if f.get("kind") not in JIB_KINDS:
            _fail(where, f"{kind} kind {f.get('kind')!r} is not one of {', '.join(JIB_KINDS)}")
        if not _number(f.get("length")) or f["length"] <= 0:
            _fail(where, f"{kind} length {f.get('length')!r} is not metres")
        out.update(kind=f["kind"], length=f["length"])
        if "width" in f:
            if not _number(f["width"]) or not JIB_WIDTH[0] <= f["width"] <= JIB_WIDTH[1]:
                _fail(where, f"{kind} width {f['width']!r} is not {JIB_WIDTH[0]:g} to {JIB_WIDTH[1]:g} m")
            out["width"] = f["width"]
        if "shape" in f:
            if kind != "rail" or f["shape"] not in RAIL_SHAPES:
                _fail(where, f"{kind} shape {f['shape']!r} is not one of a rail's {', '.join(RAIL_SHAPES)}")
            out["shape"] = f["shape"]
    offset = f.get("offset", 0)
    x, y, h = _place(line, f.get("at"), offset, half, where)
    out.update(at=f["at"], offset=offset, x=round(x, 2), y=round(y, 2), heading=round(math.degrees(h) % 360, 1))
    return out


def _rounded(pts):
    return [[round(v, 2) for v in q] for q in pts]


def _park(p, runs, where):
    run = runs.get(p.get("osm"))
    if run is None:
        _fail(where, f"its run, OSM way {p.get('osm')}, is not in the pack's runs (an OSM edit? fix `osm`)")
    if p.get("size") not in SIZES:
        _fail(where, f"size {p.get('size')!r} is not one of {', '.join(SIZES)}")
    pts = own_line(p, run, where)
    if "top" in p and math.dist(p["top"], pts[0][:2]) > TOP_MOVED:
        _fail(where, f"its run now starts at {pts[0][0]:.0f}, {pts[0][1]:.0f}, not {p['top']} (an OSM edit? measure "
                     "every `at` again and fix `top`)")
    width = p.get("width") or 2 * run_half_width(run)    # default: the corridor build_pack.py clears of trees
    if not _number(width) or width <= 0:
        _fail(where, f"width {width!r} is not metres")
    line = Line(pts)
    lines = [{"name": ln.get("name"),
              "features": [_feature(f, line, width / 2, f"{where}, line {ln.get('name')!r}, feature {i + 1}")
                           for i, f in enumerate(ln.get("features") or [])]}
             for ln in p.get("lines") or []]
    park = {"name": p.get("name") or run.get("name"), "osmId": run["osmId"], "size": p["size"], "width": width,
            "line": _rounded(pts), "outline": outline({} if "line" in p else run, pts, width), "lines": lines}
    if p.get("found"):
        park["found"] = p["found"]
    return park, line


def _osm_park(run):
    """an OSM snow park no layout describes: its place and name, no lineup"""
    pts = centre_line(run["points"], run.get("area"))
    width = 2 * run_half_width(run)
    return {"name": run.get("name"), "osmId": run["osmId"], "width": width, "line": _rounded(pts),
            "outline": outline(run, pts, width), "lines": []}


def _osm_pipe(hp):
    pts = centre_line(hp["points"], hp["area"])
    out = {"name": hp.get("name"), "osmId": hp["osmId"], "line": [[round(q[0], 2), round(q[1], 2)] for q in pts]}
    if hp.get("width"):
        out["width"] = hp["width"]
    if hp.get("height"):
        out["wall"] = hp["height"]
    return out


def _layout_pipe(p, halfpipes, lines, where):
    if ("line" in p or "osm" not in p) and p.get("park") not in lines:
        _fail(where, f"park {p.get('park')!r} is not a park of the layout")
    if "line" in p:
        ends = p["line"]
        if {"at", "offset", "length", "osm"} & p.keys():
            _fail(where, "a pipe's `line` says where it is and how long: take out its `at`, `offset`, `length` and `osm`")
        if not isinstance(ends, list) or len(ends) != 2 or ends[0] == ends[1] or not all(
                isinstance(q, list) and len(q) == 2 and all(map(_number, q)) for q in ends):
            _fail(where, f"line {ends!r} is not the [x, y] of its top and of its bottom")
        pipe = {"name": p.get("name"), "line": ends, "length": round(math.dist(*ends), 1)}
    elif "osm" in p:
        hp = halfpipes.get(p["osm"])
        if hp is None:
            _fail(where, f"OSM halfpipe {p['osm']} is not in the pack's halfpipes")
        pipe = _osm_pipe(hp)
        pipe["name"] = p.get("name") or pipe["name"]
    else:
        line, half = lines[p["park"]]
        if not _number(p.get("length")) or p["length"] <= 0:
            _fail(where, "a pipe placed in a park needs its `length` in metres")
        off = p.get("offset", 0)
        ax, ay, _ = _place(line, p.get("at"), off, half, where)
        bx, by, _ = _place(line, p["at"] + p["length"], off, half, where + " (its bottom)")
        pipe = {"name": p.get("name"), "at": p["at"], "offset": off,
                "line": [[round(ax, 2), round(ay, 2)], [round(bx, 2), round(by, 2)]]}
    if p.get("park"):
        pipe["park"] = p["park"]
    for k in ("wall", "length", "width"):
        if k in p:
            if not _number(p[k]) or p[k] <= 0:
                _fail(where, f"{k} {p[k]!r} is not metres")
            pipe[k] = p[k]
    return pipe


def build(features, layout, where="parks.json", not_parks=()):
    """the pack's `parks` block from its features (runs, halfpipes) and the resort's layout (None: no layout), or None
    when there is no park at all. `not_parks`: ways OSM tags a snow park or a halfpipe and a source says are none (park-research.json). Raises SystemExit naming the layout's bad entry."""
    runs = {r.get("osmId"): r for r in features.get("runs") or [] if len(r.get("points") or []) >= 2}
    halfpipes = {h["osmId"]: h for h in features.get("halfpipes") or []}
    if layout is not None:
        for k in ("season", "sources"):
            if not layout.get(k):
                _fail(where, f"no `{k}`: say which season the layout is and what it is drawn from")
    layout = layout or {}
    parks, lines = [], {}
    for i, p in enumerate(layout.get("parks") or []):
        park, line = _park(p, runs, f"{where}: park {p.get('name') or i + 1}")
        if park["name"] in lines:
            _fail(where, f"two parks are called {park['name']!r}")
        if "line" in p and park["lines"]:           # a corner of its strip on a park above it in the list is that park's
            park["outline"] = _without(park["outline"], [q["outline"] for q in parks])
        parks.append(park)
        lines[park["name"]] = (line, park["width"] / 2)
    claimed = {p["osmId"] for p in parks}
    parks += [_osm_park(r) for r in runs.values() if r.get("pisteType") == "snow_park" and r["osmId"] not in claimed
              and r["osmId"] not in not_parks and not RACE_NAME.search(r.get("name") or "")]
    pipes = [_layout_pipe(p, halfpipes, lines, f"{where}: pipe {p.get('name') or i + 1}")
             for i, p in enumerate(layout.get("pipes") or [])]
    for p, pipe in zip(layout.get("pipes") or [], pipes):
        if "line" in p and pipe.get("width"):       # turned out of the park's lanes, so the park's width does not hold it
            park = next(q for q in parks if q["name"] == p["park"])
            park["outline"] = with_pipe(park["outline"], pipe)
    used = {p.get("osmId") for p in pipes}
    pipes += [_osm_pipe(hp) for hp in halfpipes.values() if hp["osmId"] not in used and hp["osmId"] not in not_parks]
    for pipe in pipes:
        pipe["heading"] = round(math.degrees(math.atan2(pipe["line"][-1][0] - pipe["line"][0][0],
                                                        pipe["line"][-1][1] - pipe["line"][0][1])) % 360, 1)
        if "park" not in pipe:
            mid = Point(*pipe["line"][len(pipe["line"]) // 2])
            pipe["park"] = next((p["name"] for p in parks if Polygon(p["outline"]).contains(mid)), None)
    if not parks and not pipes:
        return None
    out = {"parks": parks, "pipes": pipes}
    for k in ("season", "sources"):
        if layout.get(k):
            out[k] = layout[k]
    return out


def way_of(f):
    """a built feature's way down the snow, from its uphill end; a jump as long as one of its size may be"""
    x, y, h, d = f["x"], f["y"], math.radians(f["heading"]), f.get("length") or LONGEST_JUMP_M[f["size"]]
    return LineString([(x, y), (x + d * math.sin(h), y + d * math.cos(h))])


def pipe_snow(pipe):
    """a built pipe's snow with its decks and banks, as a shape, the banks taken as on an even hill"""
    (ax, ay), (bx, by) = pipe["line"][0], pipe["line"][-1]
    end = pipe["wall"] / PIPE_BANK / PIPE_END / math.dist((ax, ay), (bx, by))
    dx, dy = (bx - ax) * end, (by - ay) * end
    return LineString([(ax - dx, ay - dy), (bx + dx, by + dy)]).buffer(
        pipe["width"] / 2 + PIPE_DECK_M + pipe["wall"] / PIPE_BANK, cap_style="flat")


def on_pipes(block):
    """the features of a `parks` block that stand on a pipe's snow, as text: the game leaves those out. The pipe's banks are
    taken as on an even hill, so the game's own check (park_check.py) has the last word"""
    out = []
    for pipe in (p for p in block["pipes"] if p.get("width") and p.get("wall")):
        snow = pipe_snow(pipe)
        for p in block["parks"]:
            for ln in p["lines"]:
                out += [f"{p['name']}, {ln['name']}, the {f['type']} at {f['at']} m is on the snow of {pipe['name'] or 'a pipe'}"
                        for f in ln["features"]
                        if way_of(f).buffer(HALF_WIDTH_M.get(f.get("size"), JIB_HALF_M), cap_style="flat").intersects(snow)]
    return out


def laid_out(layout):
    """BUG-304: the OSM ids of the runs a layout puts a lineup on. A park with a lineup is groomed: the resorts' reports list
    parks but not their grooming (Vail's was open on 16 of 32 nights and groomed on none)"""
    return sorted({p["osm"] for p in (layout or {}).get("parks") or [] if p.get("lines") and "osm" in p})


def build_key(layout):
    """what of a layout the build's ground depends on, for build_resort.py's fingerprint: the runs it is on and the lines of its
    own, with the width a generated one is groomed to, not where its features stand; None without a lineup. An edit to a lineup
    needs no rebuild: the game smooths its own lanes, and a generated park is groomed by its cut (park_ground.groomed_parks), so
    a lineup never changes the ground it was fitted to. Nor do the heights along a generated line, which each fit reads off the snow:
    Chamonix's moved by 4 to 10 cm in its second fit, and its next build would have run for that alone."""
    own = [[[q[:2] for q in p["line"]], p["width"]] if layout.get("generated") else p["line"]
           for p in (layout or {}).get("parks") or [] if p.get("lines") and "line" in p]
    return laid_out(layout) + own or None


def lanes(features, layout):
    """BUG-304: the groomed ground round each feature of the lineups, as lines of (x, y) down the run at the feature's offset,
    LANE_SIDE m either side of each (`along` keeps them on the run); raises SystemExit as `build` does"""
    out = []
    for park in (build(features, layout) or {}).get("parks", []) if laid_out(layout) else []:
        line = Line(park["line"])
        for f in (f for ln in park["lines"] for f in ln["features"]):
            out.append([line.point(f["at"] + d, f["offset"])[:2] for d in range(-LANE_UP, LANE_DOWN + 1, 5)])
    return out
