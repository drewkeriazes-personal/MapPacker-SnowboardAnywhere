"""FEAT-884: the buildings and patios of a resort no data source outlines, from resorts/<slug>/structures.json.

    {"buildings": [{"id", "name", "kind", "points", "height", "roofHeight"?, "source", "note"?}],
     "patios":    [{"id", "name", "points", "z"?, "source", "note"?}]}

pack_content.py merges them into the pack's features.json: a building joins `buildings`, a patio the optional `patios`.
`points` is an open ring in pack metres and `z` the measured level of a raised deck. The ground under each comes from the
pack's own heights, so a rebuild can't leave one floating. `source` says where the shape came from and stays in the pack
with `estimated: true` (`note` does not); it is also how a rerun knows what it put there. A building OSM outlines by now is
left out. One too near a run's or a lift's line stops the step: a rider would meet it.
"""
import json
import os

import numpy as np
import shapely

import paths
from pack_geom import Heights

CLEAR_M = 8     # from the middle of a run, a lift's line and its stations: half of the narrowest run is 10
NEEDS = {"buildings": ("id", "name", "kind", "points", "height", "source"), "patios": ("id", "name", "points", "source")}


def read(slug, resorts=None):
    """resorts/<slug>/structures.json, checked; {} without the file"""
    path = paths.structures_path(slug, resorts)
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    if set(doc) - set(NEEDS):
        raise SystemExit(f"{path}: {', '.join(sorted(set(doc) - set(NEEDS)))} is not one of {', '.join(NEEDS)}")
    for kind, needs in NEEDS.items():
        for s in doc.get(kind, []):
            lacks = [k for k in needs if not s.get(k)]
            if lacks:
                raise SystemExit(f"{path}: {s.get('id', '?')} in {kind} has no {', '.join(lacks)}")
            if len(s["points"]) < 3 or not shapely.Polygon(s["points"]).is_valid:
                raise SystemExit(f"{path}: the points of {s['id']} are not an outline")
    return doc


def _entry(s, heights):
    """a structure as the pack holds it, on the pack's own ground (corners and centre, as build_pack.py's buildings)"""
    shape = shapely.Polygon(s["points"])
    zs = [float(heights.window(x - 0.5, y + 0.5, 1, 1, 1.0)[0, 0]) for x, y in s["points"] + [[shape.centroid.x, shape.centroid.y]]]
    if not np.isfinite(zs).all():
        raise SystemExit(f"{s['id']} is off the pack's ground")
    return {**{k: v for k, v in s.items() if k != "note"}, "zBase": min(zs), "zMax": max(zs), "estimated": True}


def _check_clear(s, feats):
    shape = shapely.Polygon(s["points"])
    lines = [("run", r) for r in feats.get("runs", []) if not r.get("area")] + [("lift", l) for l in feats.get("lifts", [])]
    for what, line in lines:
        pts = [p[:2] for p in line["points" if what == "run" else "stations"]]
        if len(pts) > 1 and (d := shape.distance(shapely.LineString(pts))) < CLEAR_M:
            raise SystemExit(f"{s['id']} is {d:.1f} m from the {what} {line.get('name') or line.get('osmId')}: keep {CLEAR_M} m clear")


def merge(pack_dir, meta, feats, doc, log=print):
    """`feats` with the structures of `doc` in place of the ones an earlier run put there"""
    mapped = [b for b in feats.get("buildings", []) if "source" not in b]
    outlines = [shapely.Polygon(b["points"]).buffer(0) for b in
                mapped + [t["footprint"] for t in feats.get("terminals", []) if t.get("footprint")] if len(b["points"]) > 2]
    heights = Heights(pack_dir, meta) if doc else None
    huts = []
    for s in doc.get("buildings", []):
        if any(shapely.Polygon(s["points"]).intersects(o) for o in outlines):
            log(f"  {s['id']} is left out: OSM has a building there now")
            continue
        huts.append({**_entry(s, heights), "heightDefault": False})
    patios = [_entry(s, heights) for s in doc.get("patios", [])]
    for s in huts + patios:
        _check_clear(s, feats)
    out = {k: v for k, v in feats.items() if k != "patios"}
    if huts or len(mapped) != len(feats.get("buildings", [])):
        out["buildings"] = mapped + huts
    if patios:
        out["patios"] = patios
    return out
