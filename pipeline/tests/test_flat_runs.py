"""FEAT-275: which flat advanced runs are explained, and which are left to check."""
import json
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build_resort  # noqa: E402
import flat_runs as F  # noqa: E402
import pack_report as pr  # noqa: E402
from test_pack_report import line, make_pack  # noqa: E402

FLAT, STEEP = 8.0, 28.0       # degrees


def run(name, pitch=FLAT, length=300.0, top=(0.0, 0.0, 3000.0), difficulty="advanced", east=False, **more):
    """a straight run down from `top`, south or east, with a node every 50 m"""
    s = np.arange(0, length + 1, 50.0)
    x, y, z = top
    pts = [[x + d * east, y - d * (not east), z - d * math.tan(math.radians(pitch))] for d in s]
    return {"name": name, "difficulty": difficulty, "points": pts, "area": False, "osmId": 1, **more}


def foot(r):
    return tuple(r["points"][-1])


def verdict(runs, **kw):
    """(explained, why) of the first run"""
    flat, _ = F.judge(runs, **kw)
    found = [f for f in flat if f.way == 7]
    assert len(found) == 1
    return found[0].explained, found[0].why


def listed(**levels):
    return [{"name": n.replace("_", " "), "difficulty": d} for n, d in levels.items()]


def test_flat_and_unexplained_is_listed_with_its_way():
    flat, problems = F.judge([run("A", osmId=7), run("Steep", STEEP, top=(900, 0, 3000)),
                                run("Blue", top=(900, 0, 3000), difficulty="intermediate")])
    assert [str(f) for f in flat] == ["A (advanced, 8 deg; nothing explains it; [way 7](https://www.openstreetmap.org/way/7))"]
    assert flat[0].explained is None and problems == []


@pytest.mark.parametrize("more", [{"pisteType": "nordic"}, {"pisteType": "skitour"}, {"pisteType": "sled"}, {"area": True},
                                  {"length": 150.0}])
def test_not_judged(more):
    assert F.judge([run("A", **more)])[0] == []


def test_points_without_heights_are_not_judged():
    r = run("A")
    r["points"] = [p[:2] for p in r["points"]]
    assert F.judge([r])[0] == []


@pytest.mark.parametrize("name, entries, want", [
    ("A", listed(A="advanced"), True),
    ("A", listed(A="extreme"), True),
    ("A", listed(A="intermediate"), False),
    ("A", listed(Upper_A="easy", Lower_A="advanced"), True),
    ("A", listed(A="intermediate", Lower_A="advanced"), False),          # the exact name first
    ("Sundown Catwalk", listed(Sun_Down_Catwalk="advanced"), True),
    ("A Road", listed(A="advanced"), None),                             # not its rating to borrow
    ("A Catwalk", listed(A="advanced"), None),
    ("Bold", listed(Bald="advanced"), None),
    ("A", listed(A="terrain park"), None),
    ("A", listed(A=None), None),
])
def test_the_resorts_list(name, entries, want):
    assert verdict([run(name, osmId=7)], entries=entries)[0] is want


def test_an_alt_name_is_on_the_list():
    assert verdict([run("A", osmId=7, altName="B Road")], entries=listed(B_Road="advanced"))[0] is True


def test_hand_ratings_win_and_bad_ones_are_named():
    ok = {"A": {"level": "intermediate", "source": "map"}}
    assert verdict([run("A", osmId=7)], entries=listed(A="advanced"), facts=ok) == (False, "the resort's trail map rates it intermediate")
    bad = {"A": {"level": "advanced"}, "Gone": {"level": "advanced", "source": "map"}}
    flat, problems = F.judge([run("A")], facts=bad)
    assert flat[0].explained is None
    assert problems == ["run_ratings, A: no source (not counted)", "run_ratings, Gone: the pack has no such run (not counted)"]
    assert "level double blue is not one of" in F.judge([run("A")], facts={"A": {"level": "double blue", "source": "map"}})[1][0]


def test_a_piece_of_a_steep_run():
    a = run("A", osmId=7)
    steep = run("A", STEEP, top=foot(a))
    assert verdict([a, steep]) == (True, "a piece of a run that reaches 28 deg")
    assert verdict([a, run("A", STEEP, top=(500, 0, 3000))])[0] is None                       # apart
    assert verdict([a, run("A", STEEP, top=foot(a), difficulty="intermediate")])[0] is None   # the steep part is a blue
    assert verdict([a, run("B", STEEP, top=foot(a))])[0] is None                              # another run
    middle = run("A", length=100, top=foot(a))
    assert verdict([a, middle, run("A", STEEP, top=foot(middle))])[0] is True                 # through a short piece


def test_a_traverse_needs_steep_ground():
    a = [run("A", osmId=7)]
    slope = lambda deg: lambda x, y: np.full(np.shape(x), math.tan(math.radians(deg)))   # noqa: E731
    assert verdict(a, slope_at=slope(30)) == (True, "a traverse across 30 deg ground")
    assert verdict(a, slope_at=slope(FLAT))[0] is None
    assert verdict([run("A", 5, osmId=7)], slope_at=slope(14))[0] is None      # across, on gentle ground
    assert verdict([run("A", 14, osmId=7)], slope_at=slope(20))[0] is None     # down it, not across
    half = lambda x, y: np.where(np.asarray(y) > -150, math.tan(math.radians(30)), math.tan(math.radians(16)))   # noqa: E731
    assert verdict(a, slope_at=half)[0] is None                                # across for half of it
    hole = lambda x, y: np.where(np.asarray(y) > -20, np.nan, 1.0)             # noqa: E731
    assert verdict(a, slope_at=hole)[0] is None                                # unknown is not a pass


def test_the_foot_of_a_steep_run():
    black = run("Black", STEEP)
    tail = run(None, osmId=7, top=foot(black))
    assert verdict([tail, black]) == (True, "the foot of Black")
    assert verdict([{**tail, "name": "Tail"}, black])[0] is None                              # a named run has its own rating
    assert verdict([run(None, length=350, osmId=7, top=foot(black)), black])[0] is None       # longer than the run it came off
    assert verdict([run(None, osmId=7, east=True), black])[0] is None                         # side by side from a lift top
    gentle = run("Late", top=(0, 0, 3000))                                                    # steep only below the junction
    gentle["points"] += run("Late", STEEP, top=foot(gentle))["points"][1:]
    assert verdict([run(None, length=200, osmId=7, top=tuple(gentle["points"][3]), east=True), gentle])[0] is None
    mid = tuple(tail["points"][3])
    blue = run("Blue", top=mid, east=True, difficulty="intermediate")
    assert verdict([tail, black, blue]) == (None, "nothing explains it, and it is joined by Blue (intermediate)")
    assert verdict([tail, black, {**blue, "name": None, "difficulty": None}]) == (None, "nothing explains it")
    assert verdict([tail, black, run("Out", top=foot(tail), difficulty="easy")])[0] is True   # its way out


def test_drawn_uphill_reads_the_same():
    black = run("Black", STEEP)
    tail = run(None, osmId=7, top=foot(black))
    for r in (black, tail):
        r["points"].reverse()
    assert verdict([tail, black]) == (True, "the foot of Black")


def test_the_report(tmp_path):
    """line 14 counts what is left, and report.md and report.json have both lists; no record and no config needed"""
    pack = make_pack(tmp_path / "packs")
    feats = json.loads((pack / "features.json").read_text(encoding="utf-8"))
    south = lambda x: [[x, y, 2500 + 0.3 * y] for y in (200.0, 0.0, -200.0)]                            # noqa: E731
    east = lambda y: [[x, y, 2500 + 0.3 * y - 0.05 * x] for x in (-200.0, 0.0, 200.0)]                  # noqa: E731
    mellow = [[x, z[1], 2500 - 0.2 * z[1] * -1] for x, z in ((0.0, (0, 200.0)), (0.0, (0, -200.0)))]
    feats["runs"] += [{"name": n, "difficulty": "advanced", "area": False, "osmId": i, "points": p} for i, (n, p) in
                      enumerate((("Fall Line", south(50.0)), ("Across", east(50.0)), ("Odd", mellow)), 11)]
    (pack / "features.json").write_text(json.dumps(feats), encoding="utf-8")
    rep = pr.build_report(str(pack), repo=str(tmp_path))
    out = json.loads(json.dumps(rep.to_json()))["outliers"]
    assert [s.split(" (")[0] for s in out["hardButFlat"]] == ["Odd"]
    assert [s.split(" (")[0] for s in out["hardButFlatExplained"]] == ["Across"]
    detail = line(rep, "14")["detail"]
    assert "1 advanced+ runs never over 15 deg that nothing explains" in detail and "rates easier" not in detail
    md = rep.to_markdown()
    assert "fix in OpenStreetMap:** Odd (advanced, 11 deg" in md and "for a reason:** Across (advanced, 3 deg; a traverse across 17" in md


def test_line_14_tells_the_two_kinds_apart():
    flat = [F.FlatRun("A", 1, "advanced", 9.0, "", e) for e in (True, False, None, None)]
    assert F.notes(flat, ["p"]) == ["1 advanced+ runs never over 15 deg that the resort rates easier",
                                    "2 advanced+ runs never over 15 deg that nothing explains", "p"]
    assert F.notes(flat[:1], []) == []


def test_it_makes_no_pack_stale():
    assert "pipeline/flat_runs.py" in build_resort.NOT_BUILD
