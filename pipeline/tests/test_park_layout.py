"""FEAT-890: how the generator lays a park on its open slope: its lanes, the park below it, the ground the build grooms, its
lights, and what happens to the old lineup when there is no new one. The game's check is a stand-in (test_park_gen.py)."""
import json
import math
import os
import sys

import numpy as np
import pytest
import shapely

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build_resort as B  # noqa: E402
import park_check  # noqa: E402
import park_gen as G  # noqa: E402
import park_ground as PG  # noqa: E402
import park_lights as L  # noqa: E402
import park_slope as S  # noqa: E402
import parks  # noqa: E402
import paths  # noqa: E402
from test_park_gen import asker, ground, resort, stage  # noqa: E402, F401
from test_park_slope import ZIGZAG, field, plane, steps  # noqa: E402

LONG = 400
OPEN = lambda x, y: 0 * x  # noqa: E731


def lanes(*band, n=1, **more):
    return [len(s.offsets) for s in PG.own_stretches([band] * n, **more)]


# ------------------------------------------------------------------------------------------------ lanes across the slope

def test_the_width_sets_how_many_lanes_and_past_two_they_need_room_to_ride_by_and_length():
    assert [lanes(-half, half, n=19) for half in (9, 10, 18, 44, 45, 52, 53)] == [[], [1], [2], [2], [3], [3], [4]]
    assert lanes(-60, 60, n=18) == [2]                       # too short for a section of rails in a third
    assert lanes(-60, 60, n=40, most=2) == [2]


def test_the_small_lines_go_on_the_side_of_the_lift():
    assert PG.own_stretches([(-60, 60)] * 30, small=1)[0].offsets == (-24, -8, 8, 24)
    assert PG.own_stretches([(-60, 60)] * 30)[0].offsets == (24, 8, -8, -24)
    line = parks.Line([[0, 0, 1000], [0, 400, 930]])
    lift = lambda x: {"lifts": [{"stations": [[x, 0, 1000], [x, 400, 930]], "towers": []}]}  # noqa: E731
    assert [G.small_side(lift(x), line) for x in (60, -60, 300)] == [1, -1, -1] and G.small_side({}, line) == -1


def test_a_lane_a_pipe_fills_is_no_lane():
    pipe = shapely.box(15, 0, 35, 300)
    g = ground(wide=(-60, 60), blocked=pipe, line=((0, 0, 1000), (0, LONG, 940)))
    assert G.open_lanes(g, [PG.Stretch(0, LONG, (24, 8, -8))])[0].offsets == (8, -8)
    assert G.open_lanes(g, [PG.Stretch(0, LONG, (24,))]) == []


def own(g, ask=None, level=None, offsets=(8, -8, -24)):
    lines, _ = G.lineup(g, ask or asker(), level, log=lambda s: None, pieces=[PG.Stretch(0, LONG, offsets)])
    return {ln["name"]: ln["features"] for ln in lines}


def test_three_lanes_hold_a_big_a_medium_and_a_small_line_side_by_side():
    got = own(ground(height=plane(), line=((0, 0, 2000), (0, LONG, 1930))))
    assert list(got) == ["Main", "Medium", "Small"] and len({fs[0]["offset"] for fs in got.values()}) == 3
    sizes = {name: {f["size"] for f in fs if "size" in f} for name, fs in got.items()}
    assert "large" in sizes["Main"] and "large" not in sizes["Medium"] and sizes["Small"] == {"small"}


def test_the_main_line_takes_the_lane_that_gives_it_the_most_jumps():
    side = asker(lambda size, at, offset: {"ok": offset == -24 or size == "small"})
    got = own(ground(height=plane(), line=((0, 0, 2000), (0, LONG, 1930))), side)
    assert {f["offset"] for f in got["Main"]} == {-24} and any(f.get("size") == "large" for f in got["Main"])


def test_the_main_line_has_two_of_the_biggest_jumps_then_smaller_ones_where_that_is_more_jumping():
    """here the line brings him too fast for anything after a third Large"""
    def ride(lines):
        rows = []
        for ln in lines:
            big = [f.get("size") == "large" for f in ln["features"]]
            rows.append(["too fast" if "size" in f and sum(big[:i]) >= 3 else None for i, f in enumerate(ln["features"])])
        return rows
    pieces, g = [PG.Stretch(0, LONG, (0,))], ground(height=plane(), line=((0, 0, 2000), (0, LONG, 1930)))
    lines, dropped = G.lineup(g, asker(), log=lambda s: None, pieces=pieces, ride=ride)
    sizes = [f["size"] for f in lines[0]["features"] if "size" in f]
    assert not dropped and sizes[:4] == ["large", "large", "medium", "medium"]


def test_a_jump_the_line_brings_him_too_fast_for_gets_more_room_and_is_taken_out_when_none_is_enough():
    def ride(room):
        def rows(lines):
            return [[("too fast" if f.get("size") and any("size" in a and f["at"] - a["at"] - 20 < room for a in ln["features"][:i]) else None)
                     for i, f in enumerate(ln["features"])] for ln in lines]
        return rows
    g = ground(height=plane(), line=((0, 0, 2000), (0, LONG, 1930)))
    near, far = (G.Walk(g, asker(), G.SIDE, [(0, LONG, 0)], ride=ride(room)).down() for room in (0, 75))
    jumps = lambda fs: [f["at"] for f in fs if "size" in f]  # noqa: E731
    assert len(jumps(near)) > 1 and all(b - a - 20 >= 75 for a, b in zip(jumps(far), jumps(far)[1:]))
    assert any("size" in a and "size" in b for a, b in zip(far, far[1:]))      # the next jump, only further down
    lines, dropped = G.lineup(g, asker(), log=lambda s: None, ride=lambda lines: [
        ["too fast" if "size" in f and len(ln["features"]) > 3 else None for f in ln["features"]] for ln in lines])
    assert dropped and all("too fast" in d for d in dropped)


def test_a_section_with_open_snow_above_it_has_its_first_jump_at_the_top():
    g = ground(height=plane(), line=((0, 0, 2000), (0, LONG, 1930)))
    first = lambda: G.Walk(g, asker(), G.MAIN, [(0, LONG, 0)]).down()[0]["at"]  # noqa: E731
    from_a_stand = first()
    g.above = 60
    assert first() == 0 < from_a_stand


def test_an_easy_park_starts_each_line_below_the_last():
    got = own(ground(height=plane(), line=((0, 0, 2000), (0, 260, 1954))), level="easy", offsets=(16, 0, -16))
    tops = {name: fs[0]["at"] for name, fs in got.items()}
    assert tops["Boxes"] >= tops["Rails"] + G.STAGGER_M > G.STAGGER_M


def test_no_rest_is_left_at_the_foot_of_a_slope_of_its_own_with_no_room_for_a_section_below_it():
    fs = own(ground(height=plane(), line=((0, 0, 2000), (0, LONG, 1930))))["Small"]
    ends = [f["at"] + (f["length"] if "length" in f else 20.4) for f in fs]
    assert ends[-1] > 300 and max(b["at"] - a for a, b in zip(ends, fs[1:])) < G.REST_M


# ------------------------------------------------------------------------------------------------ the whole park

def lay(monkeypatch, f, points, level=None, **more):
    """park_gen.lay on a made-up field"""
    run = {"osmId": 1, "points": [[x, y, float(f.at(f.z, np.array([x * 1.0]), np.array([y * 1.0]))[0])] for x, y in points]}
    height = lambda x, y: float(f.at(f.z, np.array([x]), np.array([y]))[0])  # noqa: E731
    monkeypatch.setattr(S.Field, "of", classmethod(lambda cls, *a: f))
    monkeypatch.setattr(G.Ground, "of", classmethod(lambda cls, pack, meta, line, blocked=None, across=PG.ACROSS: PG.Ground(
        line, height, OPEN, PG.bands(line, lambda x, y: f.at(f.trees, x, y) < 1, across), blocked)))

    def check(pack_dir, block):
        return {"parks": [{"name": p["name"], "lines": asker()(p["lines"])} for p in block["parks"]]}
    monkeypatch.setattr(park_check, "ask", check)
    monkeypatch.setattr(park_check, "ride", lambda pack_dir, block: [[[None] * len(ln["features"]) for ln in p["lines"]]
                                                                     for p in block["parks"]])
    monkeypatch.setattr(park_check, "tool", lambda: None)
    return G.lay("", {"runs": [run], "lifts": []}, {}, {"name": "P", "found": "placed"}, run, level, shapely.Polygon(), log=lambda s: None, **more)


def test_a_park_on_its_own_line_says_so_and_its_lanes_set_its_width(monkeypatch):
    made, why = lay(monkeypatch, field(ZIGZAG), ZIGZAG)
    park = made[0][0]
    far = max(abs(f["offset"]) for ln in park["lines"] for f in ln["features"])
    assert why is None and "line" in park and "top" not in park and park["width"] >= 2 * (far + PG.EDGE_M)
    assert len({f["offset"] for ln in park["lines"] for f in ln["features"]}) == S.MOST


def test_a_park_goes_on_in_a_section_on_each_open_slope_below_at_its_own_level_a_size_smaller(monkeypatch):
    points = [[0, 0], [50, 150], [-50, 300], [50, 450], [-50, 600], [0, 1700]]
    bench = field(points, height=steps((400, 10), (800, 2), (1000, 10), (1400, 2), (1600, 10), (1900, 2)))
    made, _ = lay(monkeypatch, bench, points)
    names = [p["name"] for p, _ in made]
    assert names[:3] == ["P", "P" + G.LOWER, "P" + G.LOWER + " 2"]
    assert [p["size"] for p, _ in made][:3] == ["large", "medium", "small"]
    for (a, _), (b, _) in zip(made, made[1:]):
        foot = parks.Line(a["line"]).point(G._last(a) + G.WAY_OUT_M)[1]
        assert b["line"][0][1] >= foot - 1
    assert {p["size"] for p, _ in lay(monkeypatch, bench, points, "easy")[0]} == {"small"}


@pytest.mark.parametrize("at, laid", [(200, True), (60, False)])
def test_a_park_ends_above_where_nobody_rides_through_and_is_none_with_no_room_above_it(monkeypatch, at, laid):
    """Transitions at Park City: two good sections, then forest"""
    belt = field(trees=lambda x, y: np.abs(y - at) < 12)
    monkeypatch.setattr(S, "choose", lambda f, keep=None: [S.mapped(f)])
    made, why = lay(monkeypatch, belt, [[0, 0], [0, 600]])
    assert bool(made) == laid
    if laid:
        park = made[0][0]
        assert G._last(park) + G.WAY_OUT_M <= at - 12 + G.STEP_M and parks.Line(park["line"]).length <= at + G.CUT_M
    else:
        assert "across the way through at" in why


@pytest.mark.parametrize("points", [[[0, 0], [0, 1500]], [[0, 0], [60, 200], [-60, 400], [60, 600], [-60, 800], [0, 1500]]])
def test_an_easy_park_is_600_m_at_most_with_its_further_sections(monkeypatch, points):
    """Roundabout at Copper goes on for 2,939 m"""
    f = field(points)
    easy, hard = ([p for p, _ in lay(monkeypatch, f, points, level)[0]] for level in ("easy", None))
    foot = lambda made: max(parks.Line(p["line"]).point(G._last(p))[1] for p in made)  # noqa: E731
    assert foot(easy) - easy[0]["line"][0][1] <= G.EASY_M + 5 < foot(hard)
    assert all(parks.Line(p["line"]).length <= G.EASY_M + G.CUT_M for p in easy)


def test_a_park_along_its_run_ends_with_its_features_and_a_lineup_moves_its_end_in_steps(monkeypatch):
    belt = field([[0, 0], [0, 900]], height=steps((300, 10), (1200, 1)))        # too mellow for anything below 300 m
    monkeypatch.setattr(S, "choose", lambda f, keep=None: [S.mapped(f)])
    park = lay(monkeypatch, belt, [[0, 0], [0, 900]])[0][0][0]
    end = parks.Line(park["line"]).length
    assert G._last(park) + G.WAY_OUT_M <= end < G._last(park) + G.WAY_OUT_M + G.CUT_M < 500 and end % G.CUT_M == 0
    assert park["width"] / 2 >= max(abs(f["offset"]) for ln in park["lines"] for f in ln["features"]) + PG.EDGE_M


@pytest.mark.parametrize("fits, why", [(2, "only 2 features fit"), (1, "only 1 feature fits"), (3, None)])
def test_fewer_than_three_features_is_no_park(monkeypatch, fits, why):
    fs = [{"type": "box", "kind": "flat", "length": 6, "at": 30 * i, "offset": 0} for i in range(fits)]
    monkeypatch.setattr(G, "lineup", lambda *a: ([{"name": "Main", "features": fs}], []))
    made, said = lay(monkeypatch, field(), [[0, 0], [0, 600]])
    assert bool(made) == (why is None) and (why is None or why in said)


def test_the_next_line_is_tried_when_nothing_fits_the_first(monkeypatch):
    f, first = field(ZIGZAG), []
    monkeypatch.setattr(S.Field, "way", lambda self, line, to=None: first.append(line) or ((0.0, "a climb") if len(first) == 1 else None))
    made, _ = lay(monkeypatch, f, ZIGZAG)
    assert len(first) >= 2 and made and made[0][0].get("line") != first[0].p.tolist()


def test_the_next_park_keeps_as_far_off_a_feature_as_a_lane_does():
    g = ground(line=((0, 0, 1000), (0, LONG, 940)))
    beside = ground(line=((0, 0, 1000), (0, LONG, 940)), blocked=g.keep_off([{"at": 100, "offset": 0, "length": 10}]))
    assert not beside.fits(100, PG.LINES_APART_M - 1, 10) and beside.fits(100, PG.LINES_APART_M + 1, 10)


# ------------------------------------------------------------------------------------------------ the snow the build grooms

def on_strips(strips, x, y):
    return any(shapely.LineString(s).distance(shapely.Point(x, y)) <= 1.5 for s in strips)


def test_every_park_of_a_run_is_groomed_and_one_on_its_own_line_out_to_its_width():
    run = {"osmId": 1, "points": [[0, 0, 1000], [0, 900, 850]]}
    fs = [{"name": "Main", "features": [{"at": 50, "offset": 0}]}]
    parks_ = [{"osm": 1, "line": [[200 * i, 0, 1000], [200 * i, 300, 950]], "width": w, "lines": fs} for i, w in ((1, 90), (2, 40))]
    strips = PG.groomed_parks({"generated": True, "parks": parks_}, [run], OPEN)
    assert on_strips(strips, 200 + 44, 100) and on_strips(strips, 400 + 20, 100)
    assert not on_strips(strips, 200 + 48, 100) and not on_strips(strips, 400 + 24, 100) and not on_strips(strips, 0, 100)
    assert PG.groomed_parks({"parks": parks_}, [run], OPEN) == [] and PG.groomed_parks(None, [run], OPEN) == []
    along = {"osm": 1, "width": 60, "lines": fs}
    assert len(PG.groomed_parks({"generated": True, "parks": [along, along]}, [run], OPEN)) == len(PG.groomed(
        parks.Line(run["points"]), OPEN))
    both = PG.groomed_parks({"generated": True, "parks": [along, parks_[0]]}, [run], OPEN)
    assert on_strips(both, 0, 600) and on_strips(both, 200 + 44, 100)


def layouts():
    return [(slug, p) for slug in sorted(os.listdir(paths.RESORTS)) for layout in [paths_layout(slug)] if layout
            for p in layout.get("parks", []) if p.get("lines")]


def paths_layout(slug):
    path = paths.parks_path(slug)
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None


def test_no_lane_along_a_run_goes_past_what_is_groomed():
    g = ground(height=plane(), line=((0, 0, 2000), (0, LONG, 1930)), wide=(10, 40))
    lines, _ = G.lineup(g, asker(), log=lambda s: None)
    assert lines and all(abs(f["offset"]) + PG.EDGE_M <= PG.GROOM_M for ln in lines for f in ln["features"])


def test_every_feature_of_the_real_layouts_stands_on_groomed_snow():
    """a hand layout's ground is groomed LANE_SIDE to each side of every feature, a generated park's out to its width, or GROOM_M"""
    seen = set()
    for slug, p in layouts():
        generated = paths_layout(slug).get("generated")
        for f in (f for ln in p["lines"] for f in ln["features"]):
            half = parks.HALF_WIDTH_M.get(f.get("size"), parks.JIB_HALF_M)
            if not generated:
                assert half <= parks.LANE_SIDE
            else:
                assert abs(f["offset"]) + half <= (p["width"] / 2 if "line" in p else PG.GROOM_M), (slug, p["name"], f)
        seen.add((slug, bool(generated)))
    assert {True, False} <= {g for _, g in seen}


def test_the_ground_is_built_again_when_a_generated_parks_width_changes():
    p = {"osm": 1, "line": [[0, 0, 9], [0, 9, 8]], "width": 60, "lines": [{"features": [1]}]}
    key = lambda generated, **over: parks.build_key({"generated": generated, "parks": [{**p, **over}]})  # noqa: E731
    assert key(True) != key(True, width=80) and key(False) == key(False, width=80)
    assert key(True) == key(True, line=[[0, 0, 9.1], [0, 9, 8]]) != key(True, line=[[0, 0, 9], [1, 9, 8]])      # a second fit's heights


# ------------------------------------------------------------------------------------------------ lights

def test_a_park_on_its_own_line_has_poles_at_its_own_edges_and_the_run_none_inside_it(monkeypatch):
    monkeypatch.setattr(L, "read_mask_channel", lambda *a: np.zeros((512, 512), np.float32))
    meta = {"mask": {"res": 2, "tileSize": 512, "minX": -300, "minY": -100, "tilesX": 1, "tilesY": 1}}
    line = [[0, 100, 1000], [0, 400, 950]]
    park = {"osmId": 1, "line": line, "width": 100, "lines": [{"features": [{"at": 100, "offset": 0}]}],
            "outline": [[-50, 100], [50, 100], [50, 400], [-50, 400]]}
    feats = {"runs": [{"osmId": 1, "points": [[0, 0, 1010], [30, 250, 980], [0, 600, 920]]}], "lifts": [],
             "parks": {"pipes": [], "parks": [park]}}
    got = L.lights("", meta, feats, {"night": [{"source": "s", "runs": [1]}]})["poles"]
    inside = [p for p in got if abs(p["x"]) < 50 and 110 < p["y"] < 390]
    assert not inside and {round(abs(p["x"])) for p in got if 110 < p["y"] < 390} == {50 + L.EDGE_OUT_M}
    assert any(p["y"] > 420 for p in got)                          # the run below it is still lit


def test_no_pole_of_a_park_stands_inside_the_one_beside_it(monkeypatch):
    monkeypatch.setattr(L, "read_mask_channel", lambda *a: np.zeros((512, 512), np.float32))
    meta = {"mask": {"res": 2, "tileSize": 512, "minX": -300, "minY": -100, "tilesX": 1, "tilesY": 1}}
    side_by_side = [{"osmId": way, "line": [[x, 100, 1000], [x, 400, 950]], "width": 60, "lines": [{"features": [{"at": 100, "offset": 0}]}],
                     "outline": [[x - 30, 100], [x + 30, 100], [x + 30, 400], [x - 30, 400]]} for way, x in ((1, 0), (2, 61))]
    feats = {"runs": [{"osmId": way, "points": [[x, 0, 1010], [x + 20, 250, 980], [x, 600, 920]]} for way, x in ((1, 0), (2, 61))],
             "lifts": [], "parks": {"pipes": [], "parks": side_by_side}}
    got = L.lights("", meta, feats, {"night": [{"source": "s", "runs": [1, 2]}]})["poles"]
    assert got and not [p for p in got if 100 < p["y"] < 400 and (abs(p["x"]) < 30 or abs(p["x"] - 61) < 30)]


# ------------------------------------------------------------------------------------------------ when there is no new park

def test_a_park_that_gets_no_new_lineup_keeps_the_old_one_and_the_stage_fails_with_its_name_and_why(resort, monkeypatch):
    stage(resort)
    before = json.loads(resort.file.read_text(encoding="utf-8"))["parks"]
    monkeypatch.setattr(G, "lay", lambda *a, **k: ([], "its own line: uphill or forest across the way through at 120 m"))
    with pytest.raises(B.Failed, match="NO NEW PARK, the old lineup stays: Demo Kings: .*at 120 m"):
        stage(resort, "parks")
    assert json.loads(resort.file.read_text(encoding="utf-8"))["parks"] == before
    resort.file.unlink()
    stage(resort)                                                           # with no old lineup the file only says why
    assert [w["name"] for w in json.loads(resort.file.read_text(encoding="utf-8"))["without"]] == ["Demo Kings"]


def test_of_two_lines_with_as_much_jumping_the_one_with_more_larges_is_first():
    fs = lambda *sizes: [{"type": "jump", "size": s} for s in sizes]  # noqa: E731
    assert G.jumped(fs("medium", "medium", "large", "large")) > G.jumped(fs("small", "large", "medium", "medium", "medium"))
    assert G.jumped(fs("large", "large")) > G.jumped(fs("large", "medium"))


def test_the_next_park_is_laid_off_all_the_ground_the_last_one_grooms(resort, monkeypatch):
    asked = []
    line = parks.Line([[500, 100, 1000], [500, 400, 950]])

    def fake(pack_dir, feats, meta, park, run, level, blocked, **more):
        asked.append(blocked)
        fs = [{"type": "box", "kind": "flat", "length": 6, "at": 50, "offset": 0}]
        return [({**park, "osm": run["osmId"], "size": "small", "width": 60, "line": line.p.tolist(),
                  "lines": [{"name": "Main", "features": fs}]}, PG.Ground(line, lambda x, y: 0.0, None))], None
    monkeypatch.setattr(G, "lay", fake)
    path = os.path.join(resort.out, "features.json")
    with open(path) as f:
        feats = json.load(f)
    feats["runs"].append({**feats["runs"][0], "name": "Other", "osmId": 2, "points": [[900, 0, 1000], [900, 500, 940]]})
    with open(path, "w") as f:
        json.dump(feats, f)
    monkeypatch.setattr(G, "pieces_of", lambda found, feats, research: list(zip(("one", "two"), feats["runs"])))
    stage(resort)
    beside = [shapely.Point(500 + d, 300) for d in (39, 41)]          # half its width and the room a lane keeps to its edge
    assert not asked[0].intersects(beside[0]) and [asked[1].intersects(p) for p in beside] == [True, False]
