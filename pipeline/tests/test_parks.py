"""DATA-018: terrain parks from a resort's layout, its pack's runs and the OSM halfpipes (parks.py, pack_content.py)."""
import json
import math
import os
import sys

import numpy as np
import pytest
from shapely import union_all
from shapely.geometry import LineString, Point, Polygon, box

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pack_content as P  # noqa: E402
import park_gen  # noqa: E402
import park_ground as G  # noqa: E402
import park_trees  # noqa: E402
import parks  # noqa: E402

# a straight blue run 300 m long, drawn top (z 100) to bottom, heading due north; a bent one; a snow park area
RUN = {"name": "Demo Terrain Park", "difficulty": "intermediate", "osmId": 1, "area": False,
       "points": [[0, 0, 100], [0, 100, 80], [0, 300, 40]]}
SNOW_PARK = {"name": "Kids Park", "difficulty": "easy", "osmId": 2, "area": True, "pisteType": "snow_park",
             "points": [[500, 0, 60], [520, 0, 60], [520, 100, 30], [500, 100, 30], [500, 0, 60]]}
HALFPIPE = {"osmId": 9, "name": "Demo Pipe", "points": [[0, 150, 70], [0, 50, 90]], "area": False, "width": 18.0}
LAYOUT = {"season": "2025-26", "sources": ["a list"],
          "parks": [{"name": "Demo Park", "osm": 1, "size": "medium", "lines": [{"name": "jumps", "features": [
              {"type": "jump", "size": "large", "at": 50, "offset": 0},
              {"type": "rail", "kind": "down", "length": 8, "at": 200, "offset": -10}]}]}]}


def feats(*runs, halfpipes=None):
    f = {"runs": [json.loads(json.dumps(r)) for r in runs]}
    if halfpipes:
        f["halfpipes"] = halfpipes
    return f


def layout(**park):
    out = json.loads(json.dumps(LAYOUT))
    out["parks"][0].update(park)
    return out


def feature(**f):
    out = layout()
    out["parks"][0]["lines"][0]["features"] = [f]
    return out


def test_a_layout_places_each_feature_down_its_run_and_to_the_right():
    b = parks.build(feats(RUN), LAYOUT)
    p = b["parks"][0]
    assert b["season"] == "2025-26" and p["name"] == "Demo Park" and p["osmId"] == 1 and p["size"] == "medium"
    assert p["width"] == 36                                     # the blue's cleared corridor, canopy_spots
    jump, rail = p["lines"][0]["features"]
    assert jump == {"type": "jump", "size": "large", "at": 50, "offset": 0, "x": 0, "y": 50, "heading": 0}
    assert (rail["x"], rail["y"], rail["kind"], rail["length"]) == (-10, 200, "down", 8)   # left of a run going north
    ring = Polygon(p["outline"])
    assert ring.contains(Point(17, 150)) and not ring.contains(Point(19, 150))   # "am I in the park": 18 m each side


def test_a_box_can_be_wide_and_a_rail_of_a_make():
    def one(**f):
        return parks.build(feats(RUN), feature(at=10, **f))["parks"][0]["lines"][0]["features"][0]
    box = one(type="box", kind="flat", length=7.3, width=1.2)
    assert box["width"] == 1.2 and "shape" not in box
    rail = one(type="rail", kind="up-down", length=9, shape="tube")
    assert (rail["kind"], rail["shape"]) == ("up-down", "tube") and "width" not in rail


def test_a_run_drawn_uphill_counts_from_its_top():
    up = dict(RUN, points=RUN["points"][::-1])
    jump = parks.build(feats(up), LAYOUT)["parks"][0]["lines"][0]["features"][0]
    assert (jump["x"], jump["y"], jump["heading"]) == (0, 50, 0)


def test_a_run_that_climbs_first_counts_along_its_arc_from_the_higher_end():
    bumpy = dict(RUN, points=[[0, 0, 100], [0, 40, 110], [40, 40, 90], [40, 300, 40]])
    jump = parks.build(feats(bumpy), feature(type="jump", size="small", at=60, offset=0))
    f = jump["parks"][0]["lines"][0]["features"][0]
    assert (f["x"], f["y"], f["heading"]) == (20, 40, 90)       # 40 m north, then 20 m east along the traverse


def test_an_area_park_is_its_ring_and_its_long_axis_from_the_top():
    lay = {"season": "s", "sources": ["x"], "parks": [{"osm": 2, "size": "small", "lines": [
        {"name": "boxes", "features": [{"type": "box", "kind": "flat", "length": 6, "at": 10}]}]}]}
    p = parks.build(feats(SNOW_PARK), lay)["parks"][0]
    assert p["name"] == "Kids Park" and p["outline"] == [q[:2] for q in SNOW_PARK["points"][:-1]]
    assert [q[:2] for q in p["line"]] == [[510, 0], [510, 100]]
    f = p["lines"][0]["features"][0]
    assert (f["x"], f["y"]) == (510, 10)


def test_an_osm_snow_park_no_layout_describes_is_a_park_with_no_lineup():
    b = parks.build(feats(RUN, SNOW_PARK), None)
    assert [p["name"] for p in b["parks"]] == ["Kids Park"]
    assert b["parks"][0]["lines"] == [] and "size" not in b["parks"][0] and "season" not in b
    assert parks.build(feats(RUN), None) is None                # a downhill run is not a park by itself


@pytest.mark.parametrize("bad, said", [
    (layout(osm=77), "OSM way 77, is not in the pack's runs"),
    (layout(size="huge"), "size 'huge'"),
    (feature(type="jump", size="small", at=301, offset=0), "at 301 is not on its run"),
    (feature(type="jump", size="small", at=-1, offset=0), "at -1 is not on its run"),
    (feature(type="jump", size="small", at=10, offset=19), "offset 19 is outside the park"),
    (feature(type="kicker", at=10), "type 'kicker'"),
    (feature(type="jump", size="xl", at=10), "jump size 'xl'"),
    (feature(type="rail", kind="wavy", length=8, at=10), "rail kind 'wavy'"),
    (feature(type="box", kind="flat", at=10), "box length None"),
    (feature(type="box", kind="flat", length=6, width=0, at=10), "box width 0 is not 0.05 to 3 m"),
    (feature(type="box", kind="flat", length=6, width="wide", at=10), "box width 'wide'"),
    (feature(type="rail", kind="flat", length=6, shape="square", at=10), "rail shape 'square'"),
    (feature(type="box", kind="flat", length=6, shape="tube", at=10), "box shape 'tube'"),
    ({"sources": ["x"], "parks": []}, "no `season`"),
    ({"season": "s", "parks": []}, "no `sources`"),
])
def test_a_bad_layout_stops_with_what_is_wrong(bad, said):
    with pytest.raises(SystemExit, match=None) as e:
        parks.build(feats(RUN), bad, "resorts/demo/parks.json")
    assert said in str(e.value) and str(e.value).startswith("resorts/demo/parks.json")


def test_a_pipe_placed_in_a_park_runs_down_its_line():
    lay = dict(LAYOUT, pipes=[{"name": "Superpipe", "park": "Demo Park", "at": 100, "length": 150, "offset": 5,
                               "wall": 6.7, "width": 19}])
    pipe = parks.build(feats(RUN), lay)["pipes"][0]
    assert pipe["line"] == [[5, 100], [5, 250]] and pipe["heading"] == 0
    assert (pipe["park"], pipe["wall"], pipe["length"], pipe["width"]) == ("Demo Park", 6.7, 150, 19)
    lay["pipes"][0]["length"] = 250
    with pytest.raises(SystemExit, match="at 350 is not on its run"):
        parks.build(feats(RUN), lay)
    lay["pipes"][0].update(length=150, park="Nowhere")
    with pytest.raises(SystemExit, match="park 'Nowhere' is not a park of the layout"):
        parks.build(feats(RUN), lay)


def test_an_osm_halfpipe_is_a_pipe_and_a_layout_can_claim_it():
    b = parks.build(feats(RUN, halfpipes=[HALFPIPE]), LAYOUT)
    pipe = b["pipes"][0]
    assert pipe["line"] == [[0, 50], [0, 150]] and pipe["heading"] == 0       # drawn uphill, flipped
    assert (pipe["name"], pipe["osmId"], pipe["width"], pipe["park"]) == ("Demo Pipe", 9, 18.0, "Demo Park")
    assert "wall" not in pipe
    claimed = dict(LAYOUT, pipes=[{"osm": 9, "name": "Superpipe", "wall": 6.7}])
    pipes = parks.build(feats(RUN, halfpipes=[HALFPIPE]), claimed)["pipes"]
    assert len(pipes) == 1 and (pipes[0]["name"], pipes[0]["wall"], pipes[0]["width"]) == ("Superpipe", 6.7, 18.0)
    with pytest.raises(SystemExit, match="OSM halfpipe 9 is not in the pack's halfpipes"):
        parks.build(feats(RUN), claimed)


def test_osm_halfpipes_reads_the_ways_and_their_sizes():
    doc = [{"type": "way", "id": 9, "tags": {"man_made": "piste:halfpipe", "width": "19 m", "height": "6.7"},
            "geometry": [{"lon": 0, "lat": 0}, {"lon": 1, "lat": 1}]},
           {"type": "way", "id": 3, "tags": {"piste:type": "downhill"}, "geometry": [{"lon": 0, "lat": 0}] * 2},
           {"type": "way", "id": 4, "tags": {"man_made": "piste:halfpipe", "width": "wide"},
            "geometry": [{"lon": 0, "lat": 0}, {"lon": 2, "lat": 0}]}]
    pts = parks.osm_halfpipes(doc, lambda el: [(g["lon"] * 10.0, g["lat"] * 10.0) for g in el["geometry"]],
                              lambda x, y: 5.0)
    assert pts[0] == {"osmId": 9, "name": None, "points": [[0, 0, 5.0], [10, 10, 5.0]], "area": False,
                      "width": 19.0, "height": 6.7}
    assert [p["osmId"] for p in pts] == [9, 4] and "width" not in pts[1]


# ------------------------------------------------------------------------------------------------ pack_content

@pytest.fixture
def env(tmp_path):
    resorts, pack = tmp_path / "resorts", tmp_path / "packs" / "demo"
    (resorts / "demo").mkdir(parents=True)
    pack.mkdir(parents=True)
    (pack / "meta.json").write_text(json.dumps({"slug": "demo", "formatVersion": 1, "build": "b1"}))
    (pack / "features.json").write_text(json.dumps(feats(RUN)))
    return str(resorts), str(pack)


def _features(pack):
    with open(os.path.join(pack, "features.json"), encoding="utf-8") as f:
        return json.load(f)


def test_pack_content_writes_the_parks_and_takes_them_out_with_the_layout(env):
    resorts, pack = env
    lay = os.path.join(resorts, "demo", "parks.json")
    with open(lay, "w", encoding="utf-8") as f:
        json.dump(LAYOUT, f)
    out = P.apply(pack, resorts=resorts, log=lambda s: None)
    assert (out["parks"], out["pipes"]) == (1, 0)
    first = open(os.path.join(pack, "features.json"), encoding="utf-8").read()
    assert _features(pack)["parks"]["parks"][0]["name"] == "Demo Park" and _features(pack)["runs"]
    P.apply(pack, resorts=resorts, log=lambda s: None)
    assert open(os.path.join(pack, "features.json"), encoding="utf-8").read() == first     # a rerun changes nothing
    os.remove(lay)
    P.apply(pack, resorts=resorts, log=lambda s: None)
    assert "parks" not in _features(pack)


def test_publish_refuses_a_pack_without_its_resorts_parks(env):
    resorts, pack = env
    with open(os.path.join(resorts, "demo", "parks.json"), "w", encoding="utf-8") as f:
        json.dump(LAYOUT, f)
    meta = {"slug": "demo"}
    assert P.missing(meta, resorts=resorts) is None                      # meta alone cannot tell
    assert "parks are not what resorts/demo/parks.json makes" in P.missing(meta, resorts=resorts, pack_dir=pack)
    P.apply(pack, resorts=resorts, log=lambda s: None)
    assert P.missing(meta, resorts=resorts, pack_dir=pack) is None


with open(os.path.join(os.path.dirname(__file__), "park_runs.json"), encoding="utf-8") as _f:
    PARK_RUNS = json.load(_f)                                   # the parks' runs as in Vail v18 and Breckenridge v12
JUMP_LENGTH = {"small": 21, "medium": 40, "large": 60}          # the Unity game's longest, run-in to run-out end


PARKS_ON = {"vail": [("Golden Peak Terrain Park", 191547027), ("Golden Peak Terrain Park - Small Features", 191547027)],
            "breckenridge": [("Freeway Terrain Park", 127129007), ("Eldorado Terrain Park", 129586765)]}


def _end(f):
    return f["at"] + (JUMP_LENGTH[f["size"]] if f["type"] == "jump" else f["length"])


@pytest.mark.parametrize("slug", sorted(PARK_RUNS))
def test_the_real_layouts_build_on_their_packs_runs(slug):
    block = parks.build(feats(*PARK_RUNS[slug]), P.read_parks(slug), slug)
    assert [(p["name"], p["osmId"]) for p in block["parks"]] == PARKS_ON[slug]
    assert {o for _, o in PARKS_ON[slug]} == {r["osmId"] for r in PARK_RUNS[slug]}
    assert parks.on_pipes(block) == []
    for p in block["parks"]:
        length = parks.Line(p["line"]).length
        assert p["lines"] and all(_end(f) <= length for ln in p["lines"] for f in ln["features"])


@pytest.mark.parametrize("slug", sorted(PARK_RUNS))
def test_a_rail_or_box_leaves_room_to_ride_away_and_set_up_for_the_next(slug):
    """its end, 12 m of run-out and landing, then 1 s at 8 m/s to what is next in its way (within a groomed lane's
    6.4 m of its line); and no two side by side closer than that"""
    for p in parks.build(feats(*PARK_RUNS[slug]), P.read_parks(slug))["parks"]:
        features = [f for ln in p["lines"] for f in ln["features"]]
        for a in features:
            for b in features:
                if a is b or a["type"] == "jump" or b["at"] < a["at"] or abs(a["offset"] - b["offset"]) >= 6.4:
                    continue
                assert b["at"] - _end(a) >= 20, (a, b)


def test_breckenridges_features_stand_clear_of_each_other_and_of_the_superpipe():
    block = parks.build(feats(*PARK_RUNS["breckenridge"]), P.read_parks("breckenridge"))
    pipe, = block["pipes"]
    for p in block["parks"]:
        features = [f for ln in p["lines"] for f in ln["features"]]
        assert all(_end(a) < b["at"] for ln in p["lines"] for a, b in zip(ln["features"], ln["features"][1:]))
        if p["name"] == pipe["park"]:
            # the banks past the pipe's ends reach about 18 m
            assert min(f["at"] for f in features) > pipe["at"] + pipe["length"] + 18


def test_a_run_whose_top_moved_stops_the_build():
    assert parks.build(feats(RUN), layout(top=[0, 14]))
    with pytest.raises(SystemExit, match=r"now starts at 0, 0, not \[0, 16\]"):
        parks.build(feats(RUN), layout(top=[0, 16]))


def test_a_run_with_a_lineup_counts_as_groomed_and_no_other():
    """BUG-304: Vail's reports list its park and never call it groomed"""
    two = layout()
    two["parks"].append({"name": "Kids Park", "osm": 2, "size": "small", "lines": []})
    assert parks.laid_out(two) == [1]
    assert parks.laid_out(None) == parks.laid_out({"parks": []}) == []


def test_a_lane_is_groomed_round_each_feature_on_its_side_and_stays_on_the_run():
    for run in (RUN, {**RUN, "points": RUN["points"][::-1]}):          # as mapped, and drawn uphill
        jump, rail = parks.lanes(feats(run), LAYOUT)
        assert jump[0] == pytest.approx((0, 0)) and jump[-1] == pytest.approx((0, 130))       # 60 m up is off the top
        assert rail[0] == pytest.approx((-10, 140)) and rail[-1] == pytest.approx((-10, 280))
        assert max(b[1] - a[1] for a, b in zip(rail, rail[1:])) <= 5
    low, = parks.lanes(feats(RUN), feature(type="jump", size="small", at=290, offset=4))
    assert low[-1] == pytest.approx((4, 300))
    assert parks.lanes(feats(RUN), None) == parks.lanes(feats(SNOW_PARK), None) == []


def test_lanes_of_a_layout_that_no_longer_fits_say_so():
    for bad, runs in ((layout(top=[0, 16]), [RUN]), (LAYOUT, [SNOW_PARK])):
        with pytest.raises(SystemExit):
            parks.lanes(feats(*runs), bad)


def test_the_build_depends_on_which_runs_are_parks_and_on_a_generated_lineup():
    moved = layout()
    moved["parks"][0]["lines"][0]["features"][0]["at"] = 70
    assert parks.build_key(None) is None and parks.build_key({"parks": []}) is None
    assert parks.build_key(LAYOUT) == parks.build_key(moved) == [1]
    assert parks.build_key({**LAYOUT, "generated": True}) == parks.build_key({**moved, "generated": True}) == [1]      # FEAT-890


def test_a_way_a_source_says_is_no_park_is_not_one():
    assert parks.build(feats(RUN, SNOW_PARK), None, not_parks={2}) is None


def test_a_race_course_osm_tags_a_snow_park_is_not_a_park():
    course = {**RUN, "name": "Stade Géant", "pisteType": "snow_park"}
    assert parks.build(feats(course), None) is None
    assert parks.build(feats({**course, "name": "Snowpark"}), None)["parks"][0]["name"] == "Snowpark"


# ------------------------------------------------------------------------------------------------ a line of its own

OWN = [[50, 20, 95], [50, 220, 55]]                             # 50 m to the right of the run, 200 m long


def test_a_park_with_a_line_of_its_own_is_placed_along_it_and_not_along_its_run():
    for run, osm in ((RUN, 1), (SNOW_PARK, 2)):                 # an area run's ring is no outline of it either
        p = parks.build(feats(run), layout(line=OWN, osm=osm, width=30))["parks"][0]
        jump, rail = p["lines"][0]["features"]
        assert (jump["x"], jump["y"], rail["x"], rail["y"]) == (50, 70, 40, 220) and p["osmId"] == osm
        assert p["line"] == OWN and Polygon(p["outline"]).equals(box(35, 20, 65, 220))
    with pytest.raises(SystemExit, match=r"at 200 is not on its run \(0 to 180 m\)"):
        parks.build(feats(RUN), layout(line=[OWN[0], [50, 200, 55]]))


@pytest.mark.parametrize("line, why", [
    (OWN[:1], "is not two or more"), ([[50, 20], [50, 220]], "is not two or more"),
    ([OWN[0], [50, 220, float("nan")]], "is not two or more"),
    ([OWN[0], [50, "220", 55]], "is not two or more"), ("OWN", "is not two or more"), (None, "is not two or more"),
    ([OWN[0], OWN[0], OWN[1]], "the same point twice"), (OWN[::-1], "write it from the top")])
def test_a_bad_line_stops_with_what_is_wrong(line, why):
    with pytest.raises(SystemExit, match=f"park Demo Park: .*{why}"):
        parks.build(feats(RUN), layout(line=line))


def test_a_line_and_the_top_of_a_run_do_not_go_together():
    with pytest.raises(SystemExit, match="take one out"):
        parks.build(feats(RUN), layout(line=OWN, top=[0, 0]))


def two_parks(name="Kids", **park):
    out = layout()
    out["parks"].append({**out["parks"][0], "name": name, "line": OWN, **park})
    return out


def test_two_parks_on_one_run_are_two_parks_and_one_groomed_run():
    b = parks.build(feats({**RUN, "pisteType": "snow_park"}), two_parks())
    assert [(p["name"], p["osmId"]) for p in b["parks"]] == [("Demo Park", 1), ("Kids", 1)]
    assert [p["lines"][0]["features"][0]["x"] for p in b["parks"]] == [0, 50]
    assert parks.laid_out(two_parks()) == [1]
    with pytest.raises(SystemExit, match="two parks are called 'Demo Park'"):
        parks.build(feats(RUN), two_parks("Demo Park"))


def test_the_ground_of_a_line_of_its_own_is_groomed_and_builds_the_pack_again():
    jump, _ = parks.lanes(feats(RUN), layout(line=OWN))
    assert jump[0] == pytest.approx((50, 20)) and jump[-1] == pytest.approx((50, 150))
    moved = [[60, *OWN[0][1:]], OWN[1]]
    assert parks.build_key(LAYOUT) == [1]                       # as before, so no other resort builds again
    assert parks.build_key(layout(line=OWN)) == [1, OWN] != parks.build_key(layout(line=moved))
    assert parks.build_key(layout(line=OWN, lines=[])) is None


def with_pipe(jump=50, across=0, **pipe):
    out = feature(type="jump", size="small", at=jump, offset=across)
    out["pipes"] = [{"name": "Superpipe", "park": "Demo Park", "wall": 6.7, "width": 19, **pipe}]
    return out


def test_a_pipe_can_have_a_line_of_its_own():
    pipe, = parks.build(feats(RUN), with_pipe(line=[[40, 100], [100, 180]]))["pipes"]
    assert (pipe["line"], pipe["length"], pipe["heading"], pipe["park"]) == ([[40, 100], [100, 180]], 100, 36.9, "Demo Park")
    for bad, why in (*((dict([k]), "take out its") for k in dict(at=5, offset=5, length=5, osm=9).items()),
                     (dict(park="Nowhere"), "is not a park of the layout"),
                     *((dict(line=q), "its top and of its bottom") for q in ([[0, 0]], [[0, 0], [0, 0]], [[0, 0], [0, None]]))):
        lay = with_pipe(line=[[40, 100], [100, 180]])
        lay["pipes"][0].update(bad)
        with pytest.raises(SystemExit, match=f"pipe Superpipe: .*{why}"):
            parks.build(feats(RUN), lay)


@pytest.mark.parametrize("at, offset, on", [
    (50, 0, True), (40, 0, False),                              # 45 m long; the pipe's end starts 10 m above its top at 100
    (50, -15, True), (150, -15, True), (150, 10, True),         # its deck and its bank: 25 m from its middle, 3.5 m of jump
    (40, -30, False), (212, 0, False), (205, 0, True)])         # beside it; past its foot, which ends 10 m below 200
def test_a_feature_on_a_pipes_snow_stops_the_content_stage(env, at, offset, on):
    resorts, pack = env
    lay = with_pipe(at, offset, at=100, length=100)
    lay["parks"][0]["width"] = 70
    with open(os.path.join(resorts, "demo", "parks.json"), "w", encoding="utf-8") as f:
        json.dump(lay, f)
    if on:
        with pytest.raises(SystemExit, match=f"Demo Park, jumps, the jump at {at} m is on the snow of Superpipe"):
            P.apply(pack, resorts=resorts, log=lambda s: None)
    else:
        assert P.apply(pack, resorts=resorts, log=lambda s: None)["parks"] == 1


with open(os.path.join(os.path.dirname(__file__), "golden_peak_ground.json"), encoding="utf-8") as _f:
    GOLDEN_PEAK = json.load(_f)                                 # what stood round it in the pack it was laid out on


def _blocked(lay):
    """what of Golden Peak stands in the trees, or on a tower, another run or the pipe"""
    block = parks.build(feats(*PARK_RUNS["vail"]), lay)
    size = GOLDEN_PEAK["cell"]
    trees = union_all([box(x, y - size, x + size, y) for x, y in GOLDEN_PEAK["cells"]] + [Point(c) for c in GOLDEN_PEAK["crowns"]])
    ways = G.in_the_way(GOLDEN_PEAK, {"osmId": 191547027})
    out = parks.on_pipes(block)
    big = ("medium", "large")
    placed = [(f, park_trees.JUMP_CLEAR_M if f.get("size") in big else park_trees.LANE_CLEAR_M, parks.way_of(f))
              for p in block["parks"] for ln in p["lines"] for f in ln["features"]]
    placed += [(p, p["width"] / 2 + parks.PIPE_DECK_M, LineString(p["line"])) for p in block["pipes"]]
    for what, half, way in placed:
        if way.buffer(half).intersects(trees) or way.intersects(ways):
            out.append(what)
    return out


def test_golden_peak_stands_clear_of_the_trees_the_lift_the_other_runs_and_the_pipe():
    lay = P.read_parks("vail")
    assert _blocked(lay) == []
    big, small = lay["parks"][0]["lines"][0]["features"], lay["parks"][0]["lines"][3]["features"]
    for f, moved in ((big[0], dict(offset=-39)),                # into the tree island
                     (small[0], dict(at=137)),                  # onto Ruder's Run
                     (big[1], dict(offset=5)),                  # onto the pipe
                     (small[0], dict(at=341))):     # round a lift tower's foot
        was = dict(f)
        f.update(moved)
        assert _blocked(lay), moved
        f.clear()
        f.update(was)
    lay["parks"][0].pop("line")                                 # along the mapped run, as it was, it goes into the aspens
    assert _blocked(lay)


def _pipe_ground(pipe, past=0):
    return LineString(pipe["line"]).buffer(pipe["width"] / 2 + parks.PIPE_DECK_M + past, cap_style="flat")


def test_a_pipe_with_a_line_of_its_own_is_inside_its_parks_outline_and_no_other():
    lay = two_parks("Kids", width=30)
    lay["pipes"] = [{"name": "Superpipe", "park": "Demo Park", "wall": 6.7, "width": 19, "line": [[10, 100], [30, 200]]}]
    block = parks.build(feats(RUN), lay)
    demo, kids = (Polygon(p["outline"]) for p in block["parks"])
    assert demo.is_valid and demo.contains(_pipe_ground(block["pipes"][0], 0.9))
    assert demo.contains(Point(-17, 5)) and not demo.contains(Point(30, 20))             # still the park's own, and no more
    assert kids.equals(box(35, 20, 65, 220))
    lay["pipes"][0].update(line=[[200, 100], [200, 200]])       # away from its park there is no one ring round both
    assert Polygon(parks.build(feats(RUN), lay)["parks"][0]["outline"]).equals(
        Polygon(parks.build(feats(RUN), two_parks())["parks"][0]["outline"]))


def test_golden_peaks_outline_holds_its_pipe_and_not_the_race_run_or_the_aspens_past_it():
    lay = P.read_parks("vail")
    block = parks.build(feats(*PARK_RUNS["vail"]), lay)
    pipe, = block["pipes"]
    main, small = (Polygon(p["outline"]) for p in block["parks"])
    assert main.contains(_pipe_ground(pipe))
    by_name = {r["name"]: LineString(r["points"]) for r in GOLDEN_PEAK["runs"] if r["name"]}
    for name in ("Slalom Alley", "Golden Peak Race", "Ruder's Run"):
        assert not main.intersects(by_name[name]) and not small.intersects(by_name[name]), name
    size = GOLDEN_PEAK["cell"]
    grown = _pipe_ground(pipe, parks.OUTLINE_ROOM_M)
    assert not any(box(x, y - size, x + size, y).intersects(grown) for x, y in GOLDEN_PEAK["cells"])


def _uneven(lay):
    """Golden Peak's rails and boxes on ground further off straight than the generator allows"""
    out = []
    for p in parks.build(feats(*PARK_RUNS["vail"]), lay)["parks"]:
        line, lanes = parks.Line(p["line"]), GOLDEN_PEAK["heights"][p["name"]]
        for f in (f for ln in p["lines"] for f in ln["features"] if f["type"] != "jump"):
            start, heights = lanes[str(f["offset"])]            # KeyError: a lane moved, so record its ground from the pack
            top = line.point(start, f["offset"])
            down = lambda x, y: np.interp((x - top[0]) * math.sin(top[2]) + (y - top[1]) * math.cos(top[2]), range(len(heights)), heights)  # noqa: E731
            ground = G.Ground(line, down, None)
            if ground.uneven(f["at"], f["offset"], f["length"]) > park_gen.MAX_UNEVEN_M:
                out.append(f["at"])
    return out


def test_golden_peaks_rails_and_boxes_stand_on_ground_as_even_as_a_generated_parks():
    lay = P.read_parks("vail")
    assert _uneven(lay) == []


def test_a_mapped_halfpipe_a_source_says_is_gone_is_not_in_the_pack():
    """Blackcomb's old one"""
    pipe = {"osmId": 9, "name": "Old Pipe", "points": [[0, 0, 9], [0, 9, 0]], "area": False}
    got = lambda *no: parks.build({**feats(RUN), "halfpipes": [pipe]}, None, not_parks=no)  # noqa: E731
    assert [p["osmId"] for p in got()["pipes"]] == [9] and not (got(9) or {}).get("pipes")


def test_two_parks_beside_each_other_share_no_ground():
    def two(apart):
        line = lambda x: [[x, 0, 100], [x, 300, 60]]  # noqa: E731
        fs = [{"name": "Main", "features": [{"type": "box", "kind": "flat", "length": 6, "at": 50}]}]
        return parks.build(feats(RUN), {"season": "a", "sources": ["b"], "parks": [
            {"name": str(x), "osm": RUN["osmId"], "size": "small", "width": 40, "line": line(x), "lines": fs} for x in (0, apart)]})["parks"]
    a, b = (Polygon(p["outline"]) for p in two(30))
    assert a.area == 12000 and b.area == pytest.approx(9000) and a.intersection(b).area == 0
    assert [len(p["outline"]) for p in two(60)] == [4, 4] and Polygon(two(60)[1]["outline"]).area == 12000
