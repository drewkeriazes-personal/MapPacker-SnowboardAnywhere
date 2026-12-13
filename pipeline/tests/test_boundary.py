"""FEAT-313: the ski area outline in features.json `boundary`, from synthetic OSM docs."""
import os
import sys

from pyproj import Transformer
from shapely.geometry import Polygon

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import boundary as bd  # noqa: E402
import relocate  # noqa: E402


def to_local(lon, lat):
    """1 degree = 1 km: the docs below are in kilometres"""
    return lon * 1000.0, lat * 1000.0


def geom(*pts):
    return [{"lon": x, "lat": y} for x, y in pts]


def square(x0, y0, x1, y1):
    return geom((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))


def area(el_id, ring, name=None, kind="way"):
    tags = {"landuse": "winter_sports", **({"name": name} if name else {})}
    return {"type": kind, "id": el_id, "tags": tags, "geometry": ring}


def lift(x, y):
    return {"name": "A", "stations": [[x, y, 0.0], [x + 10, y + 10, 0.0]]}


def doc(*els):
    return {"elements": list(els)}


def areas(out):
    return sorted(round(Polygon(r["points"]).area) for r in out)


def test_the_area_that_holds_the_lifts_ships_open_and_named():
    out = bd.rings(doc(area(1, square(0, 0, 1, 1), "Mountain"), area(2, square(5, 5, 6, 6), "Club")), doc(),
                   to_local, [lift(100, 100)], [])
    assert [r["name"] for r in out] == ["Mountain"] and areas(out) == [1_000_000]
    assert len(out[0]["points"]) == 4                       # the closing point left out


def test_no_outline_or_no_lifts_gives_none():
    assert bd.rings(doc(), doc(), to_local, [lift(100, 100)], []) == []
    assert bd.rings(doc(area(1, square(0, 0, 1, 1))), doc(), to_local, [lift(3000, 3000)], []) == []


def test_only_downhill_runs_count():
    nordic = {"points": [[500, 500, 0]], "pisteType": "nordic"}
    downhill = {"points": [[500, 500, 0]]}
    assert bd.rings(doc(area(1, square(0, 0, 1, 1))), doc(), to_local, [], [nordic]) == []
    assert len(bd.rings(doc(area(1, square(0, 0, 1, 1))), doc(), to_local, [], [downhill])) == 1


def test_overlapping_and_nested_outlines_give_one_edge():
    out = bd.rings(doc(area(1, square(0, 0, 2, 2), "Big"), area(2, square(0.5, 0.5, 1, 1), "Park"),
                       area(3, square(1.5, 0, 3, 1), "Side")), doc(), to_local, [lift(100, 100), lift(2900, 500)], [])
    assert [r["name"] for r in out] == ["Big"] and areas(out) == [5_000_000]


def test_a_multipolygon_relation_ships_its_hole():
    outer = [{"type": "way", "role": "outer", "geometry": g} for g in
             (geom((0, 0), (2, 0), (2, 2)), geom((2, 2), (0, 2), (0, 0)))]     # the outer ring in two ways
    inner = {"type": "way", "role": "inner", "geometry": square(0.5, 0.5, 1, 1)}
    rel = {"type": "relation", "id": 9, "tags": {"landuse": "winter_sports", "name": "Rel"}, "members": outer + [inner]}
    out = bd.rings(doc(), doc(rel), to_local, [lift(100, 1500)], [])
    assert [r["name"] for r in out] == ["Rel", "Rel"] and areas(out) == [250_000, 4_000_000]


def test_a_relocated_area_moves_with_its_lifts():
    """FEAT-249: the outline goes through REL.osm with the lifts, so it ships where the lifts were pasted"""
    utm = Transformer.from_crs("EPSG:4326", "EPSG:32617", always_xy=True)
    ll = Transformer.from_crs("EPSG:32617", "EPSG:4326", always_xy=True)
    rel = relocate.Relocation({"relocate": [{"name": "far", "from": [447000, 4567000, 449000, 4569000],
                                             "to": [443000, 4563000]}]})

    corners = [ll.transform(*p) for p in ((447500, 4567500), (448500, 4567500), (448500, 4568500), (447500, 4568500))]
    moved, _ = rel.osm(doc(area(1, geom(*corners, corners[0]))), utm, ll, whole=True)
    out = bd.rings(moved, doc(), utm.transform, [{"stations": [[443000.0, 4563000.0, 0.0]]}], [])
    c = Polygon(out[0]["points"]).centroid
    assert abs(c.x - 443000) < 1 and abs(c.y - 4563000) < 1
