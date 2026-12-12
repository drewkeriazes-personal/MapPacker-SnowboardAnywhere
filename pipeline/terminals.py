"""Lift terminals from their OSM building footprints (FEAT-519).

Most real lift terminals are in OSM as unnamed building footprints round the station node, and the games drew each
one twice: their generic shed for the lift, and the footprint as a plain box. `match` pairs each lift end with the
footprint that holds its station (or lies within NEAR_M of it, on the cable's line), takes those footprints out of
`buildings`, and writes one `terminals` entry per end: the footprint's minimum rotated rectangle, the ground under
it, a size class and a roof colour. A chair or gondola end with no footprint gets the rectangle of its class
instead; a surface lift keeps the games' own small models unless a footprint matched. Shape: docs/pack-format.md >
features.json.
"""
import math
import re

import shapely
from shapely.geometry import LineString, Point, Polygon

from lift_towers import AERIAL, GONDOLA

NEAR_M = 15.0          # a footprint this close to the station, crossed by the cable's line, is its terminal
LINE_M = 40.0          # half length of the cable's line through the station, for that test
# m2: the largest real match in Vail, Big Sky, Breckenridge and Park City is 816 (Eagle Bahn bottom); the lodges
# that hold a station (Eagle's Nest, 2,982) are bigger. A false match would delete a lodge, a missed one only
# leaves the double draw, so the limits lean toward missing.
MAX_AREA = 1500.0
# words that make a named footprint a terminal ("Peak 8 Gondola Stop"); other named ones are lodges and restaurants
STATION_WORDS = ("gondola", "lift", "chair", "station", "terminal", "tram", "bahn")
# names of detachable (high-speed) chairs: Vail's "Express", Big Sky's "High Speed", Breckenridge's "SuperChair"
DETACHABLE_WORDS = ("express", "high speed", "superchair")
# (length along the cable, width across) m by class for an end with no footprint: the medians of the matched
# footprints in the four packs above (gondola 8 of them, detachable 50, fixed 21)
SIZE = {"gondola": (27.0, 11.0), "detachable": (20.0, 8.0), "fixed": (7.5, 6.0)}
# the station sits a median 0.75 of a matched footprint's length from its line-side end (78 matches), so a class
# rectangle's centre is this share of its length from the station toward the line
CENTRE_SHARE = 0.25
# dark grey-blue: the mean of the roof medians in two DATA-008 photos (docs/compare/vail/ in the TS repo):
# mid-vail-wildwood/real-east.png, Mountain Top Express bottom, #383c47; eagles-nest-deck/real-west.png, Pride
# Express top, #1c2233
ROOF = "#2a2f3d"
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def lift_class(aw, tags, name):
    """gondola, detachable, fixed or surface, from the aerialway type, the way's OSM tags and the lift's name"""
    if aw in GONDOLA:
        return "gondola"
    if aw not in AERIAL:
        return "surface"
    detach = tags.get("aerialway:detachable")
    if detach in ("yes", "no"):
        return "detachable" if detach == "yes" else "fixed"
    return "detachable" if any(w in (name or "").lower() for w in DETACHABLE_WORDS) else "fixed"


def _unit(a, b):
    n = math.hypot(b[0] - a[0], b[1] - a[1])
    return ((b[0] - a[0]) / n, (b[1] - a[1]) / n) if n > 1e-6 else None


def ends(stations, line):
    """[(end, station index, station [x, y, z], cable direction)] for a lift: the direction the way's end segment
    leaves the station (station to station when that segment has no length); `bottom` is the lower station, ties
    keep the node order. Empty when the stations coincide."""
    a, b = stations[0], stations[-1]
    whole = _unit(a, b)
    if whole is None:
        return []
    d0 = (_unit(line[0], line[1]) if len(line) > 1 else None) or whole
    d1 = (_unit(line[-1], line[-2]) if len(line) > 1 else None) or (-whole[0], -whole[1])
    first, last = ("top", "bottom") if a[2] > b[2] else ("bottom", "top")
    return [(first, 0, a, d0), (last, 1, b, d1)]


def heading(v):
    """radians from north, clockwise, in [0, 2 pi)"""
    return math.atan2(v[0], v[1]) % (2 * math.pi)


def _terminal_name(name, lift_name):
    """a footprint's name allows it to be a terminal: none, the lift's own, or one with a station word"""
    name = (name or "").lower()
    return not name or bool(lift_name) and lift_name.lower() in name or any(w in name for w in STATION_WORDS)


def rectangle(poly, u):
    """(centre, length along u, width across, yaw) of poly's minimum rotated rectangle; yaw is the `heading` of
    the rectangle axis nearer u, pointing with it"""
    rect = poly.minimum_rotated_rectangle
    c = list(rect.exterior.coords)
    e1, e2 = (c[1][0] - c[0][0], c[1][1] - c[0][1]), (c[2][0] - c[1][0], c[2][1] - c[1][1])
    l1, l2 = math.hypot(*e1), math.hypot(*e2)
    if abs(e1[0] * u[0] + e1[1] * u[1]) * l2 >= abs(e2[0] * u[0] + e2[1] * u[1]) * l1:
        along, length, width = e1, l1, l2
    else:
        along, length, width = e2, l2, l1
    if along[0] * u[0] + along[1] * u[1] < 0:
        along = (-along[0], -along[1])
    return (rect.centroid.x, rect.centroid.y), length, width, heading(along)


def class_rectangle(station, u, size):
    """(centre, length, width, yaw, corners) of a class rectangle at a station with no footprint"""
    length, width = size
    cx, cy = station[0] + u[0] * CENTRE_SHARE * length, station[1] + u[1] * CENTRE_SHARE * length
    hl, hw = length / 2, width / 2
    corners = [(cx + u[0] * sl * hl - u[1] * sw * hw, cy + u[1] * sl * hl + u[0] * sw * hw)
               for sl, sw in ((1, 1), (1, -1), (-1, -1), (-1, 1))]
    return (cx, cy), length, width, heading(u), corners


def roof_overrides(entries, lifts, log=print):
    """{(lift osmId, end or None): colour} from the config's `terminalRoofs`, [{lift, end?, roof, photo}]: `lift` is
    a lift's name or OSM id, `photo` the picture that shows the colour. Raises ValueError on an entry with no photo,
    a bad colour or a bad end; logs and skips a lift the pack does not have (OSM renames lifts)."""
    out = {}
    for e in entries or []:
        if not e.get("photo"):
            raise ValueError(f"terminalRoofs {e.get('lift')!r}: name the photo that shows the roof (photo)")
        if not _HEX.match(str(e.get("roof", ""))):
            raise ValueError(f"terminalRoofs {e.get('lift')!r}: roof {e.get('roof')!r} is not #rrggbb")
        if e.get("end") not in (None, "bottom", "top"):
            raise ValueError(f"terminalRoofs {e.get('lift')!r}: end {e.get('end')!r} is not bottom or top")
        ids = [l["osmId"] for l in lifts if e["lift"] in (l.get("name"), l.get("osmId"), str(l.get("osmId")))]
        if not ids:
            log(f"  terminalRoofs: no lift {e['lift']!r} in the pack, skipped")
        for i in ids:
            out[(i, e.get("end"))] = e["roof"].lower()
    return out


def match(lifts, lines, classes, buildings, ground, roofs=None):
    """(terminals, the buildings left) for the lifts, their way points by osmId (`lines`), their class by osmId
    and the pack's building footprints. ground(x, y) is the DEM height; `roofs` is roof_overrides' map."""
    roofs = roofs or {}
    polys = []
    for b in buildings:
        p = Polygon(b["points"]) if len(b["points"]) >= 3 else Polygon()
        polys.append(p if p.is_valid else shapely.make_valid(p))   # a self-crossing ring keeps both lobes and its area
    found = []      # (distance, area, end key, building index)
    ends_of = {}
    for lift in lifts:
        for end, si, s, u in ends(lift["stations"], lines.get(lift["osmId"], [])):
            key = (lift["osmId"], end)
            ends_of[key] = (lift, si, s, u)
            pt = Point(s[0], s[1])
            cable = LineString([(s[0] - u[0] * LINE_M, s[1] - u[1] * LINE_M), (s[0] + u[0] * LINE_M, s[1] + u[1] * LINE_M)])
            for i, poly in enumerate(polys):
                if poly.is_empty or poly.area > MAX_AREA or not _terminal_name(buildings[i].get("name"), lift.get("name")):
                    continue
                d = poly.distance(pt)
                if d == 0 or (d <= NEAR_M and poly.intersects(cable)):
                    found.append((d, poly.area, key, i))
    taken, by_end = set(), {}
    for d, _, key, i in sorted(found, key=lambda f: (f[0], f[1])):
        if key in by_end or (i in taken and d > 0):
            continue    # an end takes one footprint; one that does not hold the station goes to one end only
        by_end[key] = i
        taken.add(i)
    terminals = []
    for key, (lift, si, s, u) in ends_of.items():
        cls = classes.get(lift["osmId"], "surface")
        i = by_end.get(key)
        t = {"osmId": lift["osmId"], "end": key[1], "station": si, "class": cls,
             "roof": roofs.get(key) or roofs.get((lift["osmId"], None)) or ROOF}
        if i is not None:
            b, poly = buildings[i], polys[i]
            centre, length, width, yaw = rectangle(poly, u)
            under = [tuple(p) for p in b["points"]]
        elif cls in SIZE:
            centre, length, width, yaw, under = class_rectangle(s, u, SIZE[cls])
        else:
            continue    # a surface lift with no footprint: the games' own small model
        zs = [ground(x, y) for x, y in under]
        t.update({"centre": [round(centre[0], 2), round(centre[1], 2)], "length": round(length, 2),
                  "width": round(width, 2), "yaw": round(yaw, 5), "zBase": float(min(zs)),
                  "zMax": float(max(zs + [ground(*centre)]))})
        if i is not None:
            t["footprint"] = {k: b.get(k) for k in ("name", "points", "height", "heightDefault", "kind")}
        terminals.append(t)
    return terminals, [b for i, b in enumerate(buildings) if i not in taken]
