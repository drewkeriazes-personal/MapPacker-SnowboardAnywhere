"""The ski area boundary for the out of bounds rope (FEAT-313).

`rings` reads the resort's `landuse=winter_sports` outlines: the closed ways in osm/ski.json and the multipolygon
relations in osm/natural.json (outer members less inner ones), both after the build's private-area filter and its
relocate moves, so a relocated area's outline moves with its runs. An outline counts when a lift station or a point
of a downhill run lies in it: a members-only neighbour whose lifts the build dropped (Big Sky's Yellowstone Club) and
a Nordic centre stay out. The outlines are unioned, so a terrain park drawn inside the area or two overlapping areas
give one edge, and each piece of the union ships its outer ring and its holes as entries of their own (the games read
a ring inside an odd number of the others as a hole). Shape: docs/pack-format.md > features.json.
"""
import shapely
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import polygonize, unary_union


def _outline(el, to_local):
    """(name, polygon or None) of a winter_sports way or relation, in local metres"""
    def line(geom):
        return [to_local(p["lon"], p["lat"]) for p in geom or [] if p]
    if el.get("type") == "way":
        pts = line(el.get("geometry"))
        poly = Polygon(pts) if len(pts) >= 4 and pts[0] == pts[-1] else None
    else:
        def part(role):
            lines = [line(m.get("geometry")) for m in el.get("members", [])
                     if m.get("type") == "way" and m.get("role", "") == role]
            return unary_union(list(polygonize([l for l in lines if len(l) >= 2])))
        poly = part("outer").difference(part("inner"))
    return el.get("tags", {}).get("name"), (shapely.make_valid(poly) if poly is not None and not poly.is_empty else None)


def rings(ski, natural, to_local, lifts, runs):
    """features.json `boundary`: [{"name", "points": [[x, y], ...]}] (open rings), [] when no outline holds the
    resort's lifts or downhill runs"""
    pts = [s[:2] for l in lifts for s in l["stations"]]
    pts += [p[:2] for r in runs if r.get("pisteType", "downhill") == "downhill" for p in r["points"]]
    if not pts:
        return []
    ours = MultiPoint(pts)
    found = [_outline(el, to_local) for doc, kind in ((ski, "way"), (natural, "relation"))
             for el in doc.get("elements", [])
             if el.get("type") == kind and el.get("tags", {}).get("landuse") == "winter_sports"]
    found = [(n, p) for n, p in found if p is not None and p.intersects(ours)]
    if not found:
        return []
    union = unary_union([p for _, p in found])
    out = []
    for piece in getattr(union, "geoms", [union]):
        if not isinstance(piece, Polygon):
            continue          # make_valid's stray lines and points
        # the name of the largest outline in this piece
        name = max((p.intersection(piece).area, n or "") for n, p in found)[1] or None
        for ring in [piece.exterior, *piece.interiors]:
            out.append({"name": name, "points": [[round(x, 1), round(y, 1)] for x, y in ring.coords[:-1]]})
    return out
