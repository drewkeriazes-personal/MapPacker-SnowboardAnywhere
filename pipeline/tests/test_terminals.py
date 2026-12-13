"""FEAT-519: lift ends matched to their OSM building footprints; the rest sized by lift class."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import terminals as tm  # noqa: E402
from canopy_spots import cleared_ground  # noqa: E402


def ground(x, y):
    return 2000.0 + 0.1 * y


def box(cx, cy, along, across, name=None, height=5.5):
    """a footprint centred on (cx, cy), `along` m north-south (the test lifts run north) and `across` m east-west"""
    hx, hy = across / 2, along / 2
    return {"name": name, "points": [[cx - hx, cy - hy], [cx + hx, cy - hy], [cx + hx, cy + hy], [cx - hx, cy + hy]],
            "zBase": 0.0, "zMax": 0.0, "height": height, "heightDefault": True, "kind": "yes"}


def lift(osm_id, a, b, name="Test Express Lift"):
    return {"name": name, "type": "chair_lift", "osmId": osm_id,
            "stations": [[a[0], a[1], ground(*a)], [b[0], b[1], ground(*b)]]}


def run(lifts, buildings, classes=None, roofs=None):
    lines = {l["osmId"]: [s[:2] for s in l["stations"]] for l in lifts}
    classes = classes or {l["osmId"]: "detachable" for l in lifts}
    return tm.match(lifts, lines, classes, buildings, ground, roofs)


def by_end(terms):
    return {(t["osmId"], t["end"]): t for t in terms}


def test_a_footprint_round_the_station_becomes_the_terminal_and_leaves_buildings():
    """Vail's Wildwood Express: the bottom station inside a 21 x 7 m footprint, long side along the cable"""
    terms, kept = run([lift(1, (0, 0), (0, 1000))], [box(0, 8, 21, 7), box(300, 300, 10, 10)])
    assert [b["points"][0] for b in kept] == [[295, 295]]
    t = by_end(terms)[(1, "bottom")]
    assert t["station"] == 0 and t["class"] == "detachable" and t["roof"] == tm.ROOF
    assert t["centre"] == [0, 8] and t["length"] == pytest.approx(21) and t["width"] == pytest.approx(7)
    assert t["yaw"] == pytest.approx(0, abs=1e-6)                          # pointing north, up the cable
    assert t["zBase"] == pytest.approx(ground(0, -2.5)) and t["zMax"] == pytest.approx(ground(0, 18.5))
    assert t["footprint"]["points"] == box(0, 8, 21, 7)["points"] and t["footprint"]["height"] == 5.5
    top = by_end(terms)[(1, "top")]
    assert "footprint" not in top and top["yaw"] == pytest.approx(math.pi, abs=1e-5)   # no footprint: the class rectangle, facing down
    assert (top["length"], top["width"]) == tm.SIZE["detachable"]
    assert top["centre"] == [0, pytest.approx(1000 - tm.CENTRE_SHARE * 20)]


def test_a_near_footprint_matches_only_on_the_cable_line():
    """Shedhorn's bottom 5.8 m short of its footprint matches; Cascade Village's operator hut 6 m off the line does not"""
    terms, kept = run([lift(1, (0, 0), (0, 1000))], [box(0, -15, 20, 7), box(6, 1000, 8, 3.5)])
    assert by_end(terms)[(1, "bottom")]["footprint"]["points"] == box(0, -15, 20, 7)["points"]
    assert "footprint" not in by_end(terms)[(1, "top")] and len(kept) == 1
    terms, kept = run([lift(1, (0, 0), (0, 1000))], [box(0, -30, 20, 7)])     # 20 m away: too far
    assert "footprint" not in by_end(terms)[(1, "bottom")] and len(kept) == 1


def test_a_lodge_round_the_station_stays_a_building():
    """Eagle's Nest (2,982 m2, named) holds the Eagle Bahn top station; a big unnamed hall is no terminal either"""
    for b in (box(0, 1000, 55, 55, name="Eagle's Nest"), box(0, 1000, 50, 40), box(0, 1000, 20, 8, name="Base Camp")):
        terms, kept = run([lift(1, (0, 0), (0, 1000))], [b])
        assert kept == [b] and "footprint" not in by_end(terms)[(1, "top")]


def test_a_footprint_named_for_its_lift_or_a_station_word_matches():
    """Breckenridge names terminals after the lift ("Independence SuperChair") or the stop ("Peak 8 Gondola Stop")"""
    for name in ("Test Express Lift", "Peak 8 Gondola Stop"):
        terms, kept = run([lift(1, (0, 0), (0, 1000))], [box(0, 8, 21, 7, name=name)])
        assert kept == [] and by_end(terms)[(1, "bottom")]["footprint"]["name"] == name


def test_a_reversed_way_names_its_ends_by_height():
    terms, _ = run([lift(1, (0, 1000), (0, 0))], [box(0, 8, 21, 7)])
    t = by_end(terms)[(1, "bottom")]
    assert t["station"] == 1 and "footprint" in t and by_end(terms)[(1, "top")]["station"] == 0


def test_the_end_segment_sets_the_direction_and_a_lift_with_no_length_gets_none():
    """BreckConnect Gondola leaves its bottom station east before an angle station turns it north"""
    l = lift(1, (0, 0), (500, 1000))
    terms, _ = tm.match([l], {1: [(0, 0), (500, 1000)]}, {1: "gondola"}, [box(0, 0, 8, 30)], ground)
    assert by_end(terms)[(1, "bottom")]["yaw"] == pytest.approx(math.atan2(0, 1), abs=1e-5)   # the axis nearer the cable, pointing up it
    terms, _ = run([lift(1, (0, 0), (0, 1000))], [box(0, 0, 20, 7), box(0, 1000, 20, 7)])
    assert [by_end(terms)[(1, e)]["yaw"] for e in ("bottom", "top")] == [pytest.approx(0, abs=1e-5), pytest.approx(math.pi, abs=1e-5)]
    terms, _ = tm.match([l], {1: [(0, 0), (500, 0), (500, 1000)]}, {1: "gondola"}, [], ground)
    assert by_end(terms)[(1, "bottom")]["yaw"] == pytest.approx(math.pi / 2, abs=1e-5)
    terms, _ = tm.match([l], {1: [(0, 0), (0, 0), (500, 1000)]}, {1: "gondola"}, [], ground)   # a repeated node
    assert by_end(terms)[(1, "bottom")]["yaw"] == pytest.approx(math.atan2(500, 1000), abs=1e-5)
    assert tm.match([lift(2, (5, 5), (5, 5))], {2: [(5, 5)]}, {2: "fixed"}, [], ground) == ([], [])


def test_a_near_footprint_goes_to_one_end_and_a_shared_station_to_both():
    near = box(0, -13, 20, 7)
    terms, kept = run([lift(1, (0, 0), (0, 1000)), lift(2, (0, -27), (0, -1000))], [near])
    got = [k for k, t in by_end(terms).items() if "footprint" in t]
    assert got == [(1, "bottom")] and kept == []                         # 3 m from lift 1, 4 m from lift 2
    shared = box(0, 0, 30, 10)
    terms, kept = run([lift(1, (0, 5), (0, 1000)), lift(2, (0, -5), (0, -1000))], [shared])
    assert sorted(k for k, t in by_end(terms).items() if "footprint" in t) == [(1, "bottom"), (2, "top")]
    assert kept == []


def test_nested_footprints_give_the_smaller():
    terms, kept = run([lift(1, (0, 0), (0, 1000))], [box(0, 0, 40, 30), box(0, 5, 20, 7)])
    assert by_end(terms)[(1, "bottom")]["length"] == pytest.approx(20) and len(kept) == 1


def test_an_invalid_footprint_is_mended_whole():
    """a self-crossing ring has a signed area of 0: mended, a 60 m lodge drawn that way is still too big to be a terminal"""
    def bow(r):
        return {"name": None, "points": [[-r, -r], [r, r], [r, -r], [-r, r]], "height": 5.5}
    terms, kept = run([lift(1, (-3, 0.5), (-3, 1000))], [bow(5), {"name": None, "points": [[0, 0], [1, 1]]}])
    assert "footprint" in by_end(terms)[(1, "bottom")] and len(kept) == 1    # the station is in the left lobe
    terms, kept = run([lift(1, (-20, 0.5), (-20, 1000))], [bow(30)])
    assert "footprint" not in by_end(terms)[(1, "bottom")] and len(kept) == 1


def test_surface_lifts_get_an_entry_only_on_a_footprint():
    l = dict(lift(1, (0, 0), (0, 200)), type="magic_carpet")
    terms, _ = run([l], [box(0, 0, 8, 4)], classes={1: "surface"})
    assert [t["end"] for t in terms] == ["bottom"] and terms[0]["class"] == "surface"


@pytest.mark.parametrize("aw,tags,name,cls", [
    ("gondola", {}, "Gondola One", "gondola"), ("cable_car", {}, "Lone Peak Tram", "gondola"),
    ("chair_lift", {"aerialway:detachable": "yes"}, "Riva Bahn", "detachable"),
    ("chair_lift", {}, "Northwoods Express Lift", "detachable"), ("chair_lift", {}, "Ramcharger 8 - High Speed", "detachable"),
    ("chair_lift", {}, "Imperial SuperChair", "detachable"), ("chair_lift", {"aerialway:detachable": "no"}, "X Express", "fixed"),
    ("chair_lift", {}, "Gopher Hill Lift", "fixed"), ("chair_lift", {}, None, "fixed"),
    ("platter", {}, "Mongolia", "surface"), ("magic_carpet", {}, None, "surface"),
])
def test_lift_class(aw, tags, name, cls):
    assert tm.lift_class(aw, tags, name) == cls


def test_roof_overrides_need_a_photo_and_a_colour():
    lifts = [lift(7, (0, 0), (0, 1000), name="Pride Express Lift")]
    got = tm.roof_overrides([{"lift": "Pride Express Lift", "end": "top", "roof": "#B03030", "photo": "real-west.png"},
                             {"lift": "7", "roof": "#101010", "photo": "x.png"}], lifts)
    assert got == {(7, "top"): "#b03030", (7, None): "#101010"}
    terms, _ = run(lifts, [], roofs=got)
    assert by_end(terms)[(7, "top")]["roof"] == "#b03030" and by_end(terms)[(7, "bottom")]["roof"] == "#101010"
    for bad in ({"lift": "Pride Express Lift", "roof": "#b03030"}, {"lift": "Pride Express Lift", "roof": "red", "photo": "p"},
                {"lift": "Pride Express Lift", "roof": "#b03030", "photo": "p", "end": "middle"}):
        with pytest.raises(ValueError):
            tm.roof_overrides([bad], lifts)
    said = []
    assert tm.roof_overrides([{"lift": "Gone", "roof": "#000000", "photo": "p"}], lifts, said.append) == {}
    assert "no lift 'Gone'" in said[0]


def test_a_terminal_footprint_is_still_cleared_ground():
    """canopy_spots (BUG-028) measures forest off buildings; a footprint moved to `terminals` still counts"""
    terms, kept = run([lift(1, (200, 195), (200, 1000))], [box(200, 200, 20, 20)])
    cleared = cleared_ground({"buildings": kept, "terminals": terms})
    assert cleared.contains(tm.Point(200, 200))
