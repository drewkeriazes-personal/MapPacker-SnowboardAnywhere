"""FEAT-890: the runs a resort lights for night riding and where their light poles stand, for features.json `lights`.

A run is lit only where a source names it (`night` rows with `runs` in resorts/<slug>/park-research.json): a resort that
says "night skiing" and no run gets no lights. No source gives the poles, so each is `estimated`: at the edge of the cut
(park_ground.bands), one every POLE_STEP_M down the run, or down a park's own line where it leaves the run, left and right in
turn, off the park lines, lift towers, buildings,
roads and other runs. A pole with no clear place near its spot is left out. Each lamp looks down the run and across it, so
the snow is lit from behind the rider. Nothing is random: the same pack and research give the same poles.
"""
import math

import numpy as np
import shapely

import parks
from pack_report import sample
from park_ground import GROOM_M, OWN_ACROSS, STEP_M, bands, in_the_way
from piste_dir import read_mask_channel

HEIGHT_M = 10                             # above the snow (taste call); the Sustainable Slope Lighting Handbook, p. 9: at least 7.6
POLE_STEP_M = 35                          # down the run from one pole to the next, on the other side (a guess: no source)
EDGE_OUT_M = 2                            # a pole stands this far past what is groomed
OUT_M = GROOM_M + EDGE_OUT_M              # the furthest a pole stands from the middle: past the groomed cut
IN_M = 8                                  # and as near to it where the cut is narrow: the run's own riders pass here
LINE_M = 9                                # from the middle of a park line and its landings
SHARED_M = 20                             # a pole this near one of a run beside it does for both
AIM_DOWN_M = 12                           # how far below itself a lamp looks, at the middle of the cut
MOVE_M = (0, 2, -2, 4, -4, 6, -6, 8, -8, 10, -10, 12, -12)      # along the run to a clear place, the nearest first
MORE_OUT_M = (0, 2, 4)                    # then out, into the edge of the trees


def park_lines(feats):
    """the snow of every park line, from its first feature's run-in to its last one's run-out, as one shape"""
    out = []
    for park in (feats.get("parks") or {}).get("parks", []):
        line = parks.Line(park["line"])
        for fs in (ln["features"] for ln in park["lines"] if ln["features"]):
            fs = sorted(fs, key=lambda f: f["at"])
            spots = [(fs[0]["at"] - parks.LANE_UP, fs[0]["offset"]), *((f["at"], f["offset"]) for f in fs),
                     (fs[-1]["at"] + parks.LANE_DOWN, fs[-1]["offset"])]
            d = np.arange(max(0, spots[0][0]), min(line.length, spots[-1][0]) + 1, 5)
            offsets = np.interp(d, *zip(*spots))
            out.append(shapely.LineString([line.point(*s)[:2] for s in zip(d, offsets)]).buffer(LINE_M))
    return shapely.union_all(out)


def own_lines(feats, run):
    """[(its line, how far out a pole stands, its ground)] of each park on a lit run that has a line of its own"""
    mapped = [[round(v, 2) for v in q] for q in parks.centre_line(run["points"], run.get("area"))]
    return [(parks.Line(p["line"]), max(OUT_M, p["width"] / 2 + EDGE_OUT_M), shapely.Polygon(p["outline"]))
            for p in (feats.get("parks") or {}).get("parks", []) if p["osmId"] == run["osmId"] and p["lines"] and p["line"] != mapped]


def poles(line, cut, blocked, taken=(), edge_m=OUT_M, dark=None):
    """the poles of one lit run, or of a park on it; `cut`: its park_ground.bands, `taken`: the [x, y] of poles that stand
    already, `edge_m`: the furthest one stands from the middle, `dark`: ground whose own poles light it"""
    out, taken = [], list(taken)
    for i, at in enumerate(np.arange(POLE_STEP_M / 2, line.length, POLE_STEP_M)):
        left, right = cut[min(int(at // STEP_M), len(cut) - 1)]
        if dark is not None and dark.contains(shapely.Point(line.point(at)[:2])):
            continue
        own = 1 if i % 2 else -1          # the other side where nothing on its own is clear, or the run is dark there
        for side, out_m, move in ((s, o, m) for s in (own, -own) for o in MORE_OUT_M for m in MOVE_M):
            edge = max(IN_M, min(edge_m, right if side > 0 else -left))
            d = at + move
            if not 0 <= d <= line.length:
                continue
            x, y, _ = line.point(d, side * (edge + out_m))
            if blocked.intersects(shapely.Point(x, y)):
                continue
            if all(math.dist((x, y), p) >= SHARED_M for p in taken):
                aim = line.point(min(d + AIM_DOWN_M, line.length), (max(left, -edge_m) + min(right, edge_m)) / 2)
                out.append({"x": round(x, 2), "y": round(y, 2), "height": HEIGHT_M, "aim": [round(v, 2) for v in aim[:2]],
                            "found": "estimated"})
                taken.append((x, y))
            break                         # its clear place, or another pole does for it
    return out


def lights(pack_dir, meta, feats, research):
    """the `lights` block of features.json, or None where no source names a lit run this pack has"""
    rows = [n for n in research.get("night") or [] if n.get("open") is not False and n.get("runs")]
    by_id = {r["osmId"]: r for r in feats["runs"] if len(r["points"]) > 1} if rows else {}
    rows = [n for n in rows if any(w in by_id for w in n["runs"])]
    if not rows:
        return None
    lit = sorted({w for n in rows for w in n["runs"] if w in by_id})
    # no pole stands inside a park, the one beside its own too
    lines = shapely.union_all([park_lines(feats), *(g for run in by_id.values() for *_, g in own_lines(feats, run))])
    canopy = read_mask_channel(pack_dir, meta, 3)
    pipes, out = (feats.get("parks") or {}).get("pipes", []), []
    for way in lit:
        run = by_id[way]
        line = parks.Line(parks.centre_line(run["points"], run.get("area")))
        forest = lambda x, y: sample(canopy, meta["mask"], x, y)  # noqa: E731
        blocked, own = in_the_way(feats, run, pipes).union(lines), own_lines(feats, run)
        shapely.prepare(blocked)
        for park, out_m, _ in own:
            out += poles(park, bands(park, forest, OWN_ACROSS), blocked, [(p["x"], p["y"]) for p in out], out_m)
        out += poles(line, bands(line, forest), blocked, [(p["x"], p["y"]) for p in out], dark=shapely.union_all([g for *_, g in own]))
    until = next((n["until"] for n in rows if n.get("until")), None)
    return {"sources": list(dict.fromkeys(n["source"] for n in rows)), **({"until": until} if until else {}),
            "runs": lit, "poles": out}
