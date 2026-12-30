"""FEAT-824: a generated park lineup (park_gen.py), its check (park_check.py) and the `parks` stage. The check here is a
stand-in with made-up jumps, so these run without .NET; the real one is run by hand and by the build."""
import json
import math
import os
import subprocess
import sys
import types
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest
import shapely

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build_resort as B  # noqa: E402
import park_check  # noqa: E402
import unity_tool  # noqa: E402
import park_gen as G  # noqa: E402
import park_ground as PG  # noqa: E402
import park_invent  # noqa: E402
import parks  # noqa: E402

LENGTH = {"small": 20.4, "medium": 30, "large": 40}
MARK = {"small": 15, "medium": 30, "large": 52}
TOP, STEEP_TO, FOOT = 0, 300, 500         # the run: north, 10 deg to 300 m, then 4 deg


def height(x, y):
    return 1000 - math.tan(math.radians(10)) * np.minimum(y, STEEP_TO) - math.tan(math.radians(4)) * np.maximum(0, y - STEEP_TO)


def ground(mogul=lambda x, y: 0 * x, height=height, line=((0, 0, 1000), (0, FOOT, 940)), wide=(-40, 40), blocked=None):
    line = parks.Line(line)
    return PG.Ground(line, height, mogul, [wide] * math.ceil(line.length / PG.STEP_M), blocked)


def answer(size, at, slow=False, mark=True, ok=True, length=None):
    return {"ok": ok, "built": True, **({} if ok else {"reason": "doesNotLand"}),
            "jump": {"length": length or LENGTH[size], **({"speedMark": MARK[size]} if mark else {}),
                     "sign": {"speed": 10}, "pointed": {"speed": 9.5 if slow else 11}}}


def asker(say=lambda size, at, offset: {}, whole=lambda f: {}):
    """a check whose answer for a size at a spot takes `say`'s changes, and for a feature of the list `whole`'s"""
    def ask(lines):
        return [{"name": ln["name"], "features": [
            {**answer(f["size"], f["at"], **whole(f)), "sizes": {
                s: answer(s, f["at"], **say(s, f["at"], f["offset"])) for s in parks.SIZES}} if f["type"] == "jump"
            else {"ok": True, **whole(f)} for f in ln["features"]]} for ln in lines]
    return ask


def line_of(ground, ask, level=G.MAIN, offset=0):
    return G.Walk(ground, ask, level, [(0, FOOT, offset)]).down()


def quiet(ground, ask, level=None):
    return G.lineup(ground, ask, level, log=lambda s: None)


def jumps(features):
    return [(f["size"], f["at"]) for f in features if f["type"] == "jump"]


def test_a_wide_park_gets_a_big_line_and_a_small_one_side_by_side_and_never_a_third():
    lines, dropped = quiet(ground(), asker())
    assert not dropped and {ln["name"].split()[0] for ln in lines} == {"Main", "Small"}
    main, side = ([f for ln in lines if ln["name"].split()[0] == name for f in ln["features"]] for name in ("Main", "Small"))
    assert [{f["offset"] for f in fs} for fs in (main, side)] == [{8}, {-8}]
    assert jumps(main)[0][0] == "large" and {s for s, _ in jumps(side)} == {"small"}
    for features, gap in ((main, 20), (side, 30)):
        ends = [f["at"] + (LENGTH[f["size"]] if f["type"] == "jump" else f["length"]) for f in features]
        assert all(b["at"] - end >= gap for end, b in zip(ends, features[1:])) and ends[-1] <= FOOT - G.WAY_OUT_M


def test_a_park_on_a_very_long_run_ends_where_the_longest_hand_one_does():
    far = ground(height=lambda x, y: 1000 - 0.17 * y, line=((0, 0, 1000), (0, 3000, 490)))
    lines, _ = quiet(far, asker())
    last = max(f["at"] for ln in lines for f in ln["features"])
    assert G.LONGEST_M - 300 < last < G.LONGEST_M


def test_a_long_run_steps_down_a_size_each_section():
    long = ground(height=lambda x, y: 1000 - 0.17 * y, line=((0, 0, 1000), (0, 1500, 745)))
    features = G.Walk(long, asker(), G.MAIN, [(0, 1500, 0)]).down()
    sizes = [s for s, _ in jumps(features)]
    assert sizes == sorted(sizes, key=parks.SIZES.index, reverse=True) and set(sizes) == set(parks.SIZES)
    assert max(sizes.count(s) for s in ("large", "medium")) <= G.MAIN.section.count("J") and features[-1]["at"] > 1350


def test_nothing_stands_on_the_way_out():
    short = ground(line=((0, 0, 1000), (0, 200, 965)))      # it runs out of hill before it runs out of rails
    for level in (G.MAIN, G.SIDE):
        last = line_of(short, asker(), level)[-1]
        assert last["at"] + (LENGTH[last["size"]] if "size" in last else last["length"]) <= 200 - G.WAY_OUT_M


def test_a_narrow_park_gets_one_line_and_a_mellow_one_no_jumps():
    lines, _ = quiet(ground(wide=(-14, 14)), asker())
    assert [ln["name"] for ln in lines] == ["Main"] and lines[0]["features"][0]["offset"] == 0
    assert not jumps(line_of(ground(height=lambda x, y: -0.08 * y), asker()))


def test_a_short_easy_park_gets_a_third_line_and_mostly_rails_and_boxes():
    short = ground(line=((0, 0, 1000), (0, 250, 956)))
    lines, _ = quiet(short, asker(), "easy")
    fs = [f for ln in lines for f in ln["features"]]
    assert [ln["name"] for ln in lines] == ["Main", "Rails", "Boxes"] and {s for s, _ in jumps(fs)} == {"small"}
    assert len(jumps(fs)) <= len(fs) / 2 and not any(jumps(ln["features"]) for ln in lines[1:])


def test_after_a_section_the_snow_is_open_and_the_next_starts_from_a_stand():
    long = ground(height=lambda x, y: 1000 - 0.17 * y, line=((0, 0, 1000), (0, 1500, 745)))
    lines, _ = quiet(long, asker())
    main = [ln["features"] for ln in lines if ln["name"].split()[0] == "Main"]
    assert len(main) > 1
    for above, below in zip(main, main[1:]):
        assert below[0]["at"] - above[-1]["at"] - above[-1]["length"] > G.JOIN_M


def test_two_runs_of_a_park_get_their_rails_in_another_order():
    kinds = [[f["kind"] for f in G.Walk(ground(), asker(), G.RAILS, [(0, FOOT, 0)], seed).down()] for seed in (0, 1)]
    assert kinds[0] != kinds[1] and kinds[0][1:3] == kinds[1][:2]


def test_a_line_moves_across_no_faster_than_a_rider_can_follow():
    fs = G.Walk(ground(), asker(), G.RAILS, [(0, 200, 0), (200, FOOT, 30)]).down()
    i = next(i for i, f in enumerate(fs) if f["offset"] == 30)
    assert fs[i]["at"] - fs[i - 1]["at"] - fs[i - 1]["length"] >= 30 * G.SIDEWAYS


def test_the_build_grooms_the_cut_and_no_wider_where_it_narrows():
    line = parks.Line(((0, 0, 1000), (0, 200, 965)))
    strips = PG.groomed(line, lambda x, y: np.where(np.abs(x) > np.where((y >= 80) & (y < 120), 10, 25), 1, 0))
    at = lambda x, y: any(abs(s[0][0] - x) < 1 and s[0][1] <= y <= s[-1][1] for s in strips)  # noqa: E731
    assert at(24, 40) and at(24, 160) and at(8, 100) and not at(24, 100) and not at(28, 40)


@pytest.mark.parametrize("name, difficulty, length, facts, want", [
    ("A Park", "intermediate", 900, [], None), ("A Park", "easy", 900, [], "easy"), ("A Park", None, 250, [], "easy"),
    ("A Park", None, 900, [], "unknown"), ("Beginner Park", "advanced", 900, [], "easy"),
    ("Expert Zone", "easy", 900, [], "advanced"), ("A Park", "easy", 900, [{"level": "intermediate"}], "intermediate")])
def test_a_parks_level_and_what_is_not_known_is_not_any_size(name, difficulty, length, facts, want):
    run = {"difficulty": difficulty, "points": [[0, 0, 1000], [0, length, 900]]}
    assert G.level_of(name, run, {"parks": {name: facts}}) == want
    assert "large" not in {s for ln in G.levels("unknown") for row in ln.sizes for s in row}


@pytest.mark.parametrize("bands, most, want", [
    ([(-40, 40)] * 20, 3, [(0, 200, 3)]),
    ([(-40, 40)] * 20, 2, [(0, 200, 2)]),
    ([(-20, 20)] * 20, 3, [(0, 200, 2)]),
    ([(-40, 40)] * 10 + [(0, 0)] * 3 + [(-12, 12)] * 10, 2, [(0, 100, 2), (130, 230, 1)]),
    ([(-40, 40)] * 5, 2, []),
])
def test_the_run_is_cut_where_the_trees_close_in(bands, most, want):
    got = PG.stretches(bands, most)
    assert [(s.start, s.end, len(s.offsets)) for s in got] == want
    for s in got:
        for left, right in bands[s.start // 10:s.end // 10]:
            assert all(left + PG.EDGE_M <= o <= right - PG.EDGE_M for o in s.offsets)


def test_a_feature_keeps_off_a_tower_and_the_line_goes_on_below_it():
    tower = shapely.Point(0, 200).buffer(PG.TOWER_M)
    features = line_of(ground(blocked=tower), asker())
    for f in features:
        end = f["at"] + (LENGTH[f["size"]] if f["type"] == "jump" else f["length"])
        assert end + PG.RUN_OUT_M < 194 or f["at"] > 206
    assert features[-1]["at"] > 206


def test_what_is_in_the_way():
    feats = {"lifts": [{"towers": [[0, 0, 9]], "stations": []}], "buildings": [{"points": [[50, 0], [60, 0], [60, 9], [50, 0]]}],
             "roads": [{"points": [[100, -50], [100, 50]], "width": 6, "kind": "service"},
                       {"points": [[7, -50], [7, 50]], "width": 3, "kind": "track"}],    # under the snow
             "runs": [{"osmId": 1, "points": [[0, 0, 0], [0, 9, 0]]}, {"osmId": 2, "points": [[150, -50, 0], [150, 50, 0]]}]}
    way = PG.in_the_way(feats, feats["runs"][0], [{"line": [[200, -50], [200, 50]], "width": 20}])
    hit = lambda x: way.contains(shapely.Point(x, 1))  # noqa: E731
    assert [hit(x) for x in (5, 7, 45, 94, 92, 143, 141, 185, 183)] == [True, False, True, True, False, True, False, True, False]


def test_past_the_reach_of_a_riders_speed_a_new_line_starts():
    fs = [{"at": 0, "length": 20}, {"at": 140, "length": 20}, {"at": 281, "length": 5}]
    assert [(ln["name"], len(ln["features"])) for ln in G.split("Main", fs)] == [("Main", 2), ("Main 2", 1)]


def test_the_first_jump_has_its_speed_mark_on_the_run():
    assert jumps(line_of(ground(), asker()))[0] == ("large", 60)                         # 52 m, to the next 10
    assert not jumps(line_of(ground(), asker(lambda s, at, o: {"mark": False})))[:1]       # no mark: no first jump


def test_a_jump_below_a_rail_starts_from_a_stand_again():
    """the check works a jump's speed out without the rail above it"""
    def dip(x, y):                                       # steep, a mellow bench, steep again
        return 1000 - 0.18 * y + 0.14 * min(max(y - 60, 0), 90)
    features = line_of(ground(height=dip), asker(), G.SIDE)
    first = next(i for i, f in enumerate(features) if f["type"] != "jump")
    after = next(i for i, f in enumerate(features) if i > first and f["type"] == "jump")
    above = features[after - 1]
    assert features[after]["at"] - (above["at"] + above["length"]) >= MARK["small"]


def gaps(line):
    """metres from each jump's end to the next jump of the line"""
    js = [f for f in line["features"] if f["type"] == "jump"]
    return [b["at"] - a["at"] - a["length"] for a, b in zip(js, js[1:])]


def test_no_jump_stands_past_the_reach_of_the_last_with_only_rails_between():
    """the game would build it for a rider from a stand, and he comes at speed"""
    steps = lambda x, y: 1000 - 0.18 * y + 0.14 * min(max(y - 60, 0), 110)          # noqa: E731  a bench too mellow for a jump
    for part in G.split("", line_of(ground(height=steps), asker(), G.SIDE)):
        assert all(gap <= 120 for gap in gaps(part))


def test_a_jump_the_whole_list_leaves_too_far_below_the_last_goes_too(monkeypatch):
    """in a line of three jumps the middle one fails: what is below it is over 120 m from the first"""
    three = [{"type": "jump", "size": "small", "at": at, "length": 20, "offset": 0} for at in (30, 110, 190)]
    monkeypatch.setattr(G.Walk, "down", lambda self: [dict(f) for f in three])
    lines, dropped = quiet(ground(wide=(-10, 10)), asker(whole=lambda f: {"ok": f["at"] != 110}))
    assert [f["at"] for ln in lines for f in ln["features"]] == [30] and "too far below" in dropped[-1]


@pytest.mark.parametrize("side, stands", [(0.1, True), (0.17, True), (0.19, False), (-0.19, False)])
def test_no_jump_where_the_hill_falls_more_to_a_side_than_down_the_line(side, stands):
    slant = lambda x, y: 1000 - 0.18 * y - side * x                                 # noqa: E731
    assert ground(height=slant).aside(60, 0) == pytest.approx(abs(side) / 0.18)
    features = line_of(ground(height=slant), asker())
    assert bool(jumps(features)) == stands and features


def test_a_flat_top_on_a_side_slope_stops_only_a_rider_from_a_stand():
    bench = lambda x, y: 1000 - 0.18 * y + 0.18 * min(max(y - 20, 0), 15) - 0.1 * x      # noqa: E731  flat from 20 to 35 m
    g = ground(height=bench)
    assert g.aside(60, 0) < G.MAX_ASIDE < g.aside(60, 0, stand=True)
    assert jumps(line_of(ground(), asker()))[0] == ("large", 60) != jumps(line_of(g, asker()))[0]


def test_a_line_too_fast_for_a_jump_of_a_hand_layouts_length_gets_a_rail():
    features = line_of(ground(), asker(lambda size, at, offset: {"length": 57} if at > 100 else {}), G.SIDE)
    assert [f["at"] for f in features if f["type"] == "jump"] == [20] and len(features) > 3


@pytest.mark.parametrize("say", [{"ok": False}, {"slow": True}])
def test_a_size_that_does_not_land_or_is_slower_than_its_sign_moves_then_steps_down(say):
    moved = asker(lambda s, at, o: say if s == "large" and 100 < at < 135 else {})
    assert jumps(line_of(ground(), moved))[:2] == [("large", 60), ("large", 140)]
    never = asker(lambda s, at, o: say if s == "large" else {})
    assert {s for s, _ in jumps(line_of(ground(), never))} == {"medium"}
    assert not jumps(line_of(ground(), asker(lambda s, at, o: say)))


@pytest.mark.parametrize("level, sizes", [("easy", {"small"}), ("intermediate", {"medium", "small"}), ("advanced", set(parks.SIZES)), (None, set(parks.SIZES))])
def test_no_jump_is_bigger_than_the_parks_level(level, sizes):
    long = ground(height=lambda x, y: 1000 - 0.17 * y, line=((0, 0, 1000), (0, 1500, 745)))
    lines, _ = quiet(long, asker(), level)
    assert {s for ln in lines for s, _ in jumps(ln["features"])} == sizes
    if level == "easy":
        assert max(f["length"] for ln in lines for f in ln["features"] if f["type"] != "jump") == 7.3


def test_a_feature_that_stands_alone_is_left_out_unless_it_is_all_there_is():
    line = lambda *at: {"name": "Main", "features": [{"at": a} for a in at]}  # noqa: E731
    assert G.whole([line(30), line(), line(200, 260)]) == [line(200, 260)]
    assert G.whole([line(30), line()]) == [line(30)]


def test_moguls_everywhere_leave_nothing():
    assert quiet(ground(mogul=lambda x, y: 0 * x + 0.5), asker()) == ([], [])


def test_nothing_on_moguls_or_across_a_bend():
    bumps = ground(mogul=lambda x, y: np.where(y < 200, 0.5, 0))
    assert min(f["at"] for f in line_of(bumps, asker())) >= 200
    bent = ground(line=((0, 0, 1000), (0, 150, 975), (150, 300, 940)))
    for f in line_of(bent, asker()):
        end = f["at"] + (LENGTH[f["size"]] if f["type"] == "jump" else f["length"])
        assert not f["at"] < 145 < 155 < end


def test_a_rail_moves_to_even_ground_or_is_left_out():
    hump = ground(height=lambda x, y: -0.08 * y + (2 if 12 <= y <= 14 else 0))
    def walk(ground):
        w = G.Walk(ground, asker(), G.MAIN, [])
        w.offset, w.end = 0, FOOT
        return w
    assert walk(hump).jib(6, G.jib("rail", "flat", 6))["at"] == 12
    rough = ground(height=lambda x, y: -0.08 * y + math.sin(2 * math.pi * y / 16))
    assert walk(rough).jib(8, G.jib("rail", "flat", 6)) is None


def test_even_is_what_the_game_makes_of_the_snow_under_a_rail():
    """it lays one on snow smoothed over 3 m, down the line to 4 m past its length: that is what its own 0.2 m is measured on"""
    assert ground(height=lambda x, y: -0.08 * y + 0.5 * (round(y) % 4 == 1)).uneven(50, 0, 6) == 0      # a cat's length and less is gone
    wave = ground(height=lambda x, y: math.cos(2 * math.pi * (y - 50) / 20))
    assert wave.uneven(50, 0, 16) == pytest.approx(2 * math.exp(-2 * (math.pi * 3 / 20) ** 2), abs=0.02)
    kink = lambda at: ground(height=lambda x, y: -0.1 * y - 0.5 * max(0, y - at)).uneven(50, 0, 10)      # noqa: E731
    assert kink(62) > 0.5 and kink(80) == 0                                                             # below its end, and far below
    assert ground(height=lambda x, y: math.nan).uneven(50, 0, 6) == math.inf


def test_what_the_whole_list_fails_is_taken_out_with_why_and_asked_again():
    said = []
    ask = asker(whole=lambda f: {"ok": False} if f["at"] == 60 else {"ok": False, "reason": "hill"} if f.get("kind") == "down" else {})
    lines, dropped = G.lineup(ground(wide=(-14, 14)), ask, log=said.append)
    assert dropped[0] == "Main, large jump at 60 m: doesNotLand" and "down rail" in dropped[1] and dropped[1].endswith("hill")
    assert "left out " + dropped[0] in said
    assert all(f["at"] != 60 and f.get("kind") != "down" for f in lines[0]["features"])


def test_the_season_is_the_trail_lists():
    assert [G.season({"source": f"x.com terrain status, {d}"}) for d in ("2026-04-01", "2026-12-10", "1999-12-01")] == \
        ["2025-26", "2026-27", "1999-00"]


# ------------------------------------------------------------------------------------------------ the stage

@pytest.fixture
def resort(tmp_path, monkeypatch):
    res, pack, raw = tmp_path / "resorts", tmp_path / "packs" / "demo", tmp_path / "raw" / "demo"
    (res / "demo").mkdir(parents=True), pack.mkdir(parents=True)
    write = lambda p, v: p.write_text(json.dumps(v), encoding="utf-8")  # noqa: E731
    write(res / "demo" / "demo.json", {"slug": "demo", "name": "Demo"})
    write(res / "demo" / "demo-published.json", {"slug": "demo", "trails": {
        "source": "demo.com terrain status, 2026-04-01",
        "list": [{"name": "Demo Kings", "area": None, "difficulty": "terrain park"}]}})
    write(pack / "meta.json", {"slug": "demo", "build": "20261229T020421Z-5dc952"})
    write(pack / "features.json", {"lifts": [], "runs": [
        {"name": "Demo Kings", "difficulty": "intermediate", "osmId": 1, "area": False, "points": [[0, 0, 1000], [0, FOOT, 940]]}]})
    monkeypatch.setattr(park_invent, "invent", lambda *a: ([], "no run here takes one"))
    monkeypatch.setattr(park_check, "tool", lambda: None)
    monkeypatch.setattr(G.Ground, "of", classmethod(lambda cls, pack_dir, meta, line, blocked=None: ground(blocked=blocked)))
    monkeypatch.setattr(G.park_slope.Field, "of", classmethod(      # one even open hill: the mapped line is as good as any
        lambda cls, pack_dir, meta, feats, run, line, blocked=None: cls(line, height, lambda x, y: 0 * x, blocked)))
    r = B.Resort("demo", str(raw), str(pack), str(res), str(tmp_path / "manifests"))
    r.file = res / "demo" / "parks.json"
    r.asked, r.whole = [], lambda f: {}

    def check(pack_dir, block):
        r.asked.append(block)
        return {"parks": [{"name": p["name"], "lines": [
            {**said, "features": [{"type": f["type"], "at": f["at"], **a} for f, a in zip(ln["features"], said["features"])]}
            for ln, said in zip(p["lines"], asker(whole=r.whole)(p["lines"]))]} for p in block["parks"]]}
    r.check = check
    monkeypatch.setattr(park_check, "ask", lambda *a: r.check(*a))
    monkeypatch.setattr(park_check, "ride", lambda pack_dir, block: [[[None] * len(ln["features"]) for ln in p["lines"]]
                                                                     for p in block["parks"]])
    return r


def stage(r, *force):
    lines = []
    B.build(r, B.Context(force=force), "parks", "parks", out=lines.append)
    return lines


def test_the_stage_writes_a_park_the_pack_takes_and_then_leaves_it(resort):
    assert stage(resort)[0] == "[parks] run: not done yet"
    first = resort.file.read_bytes()
    got = json.loads(first)
    park = got["parks"][0]
    assert got["generated"] is True and got["season"] == "2025-26" and got["check"] == park_check.UNITY_REF
    assert "demo.com terrain status, 2026-04-01" in got["sources"] and "OpenStreetMap way 1" in got["sources"]
    assert (park["osm"], park["line"][0], park["size"], park["found"]) == (1, [0, 0, 1000], "large", "placed") and "top" not in park
    feats = json.load(open(os.path.join(resort.out, "features.json")))
    placed = parks.build(feats, got)["parks"][0]["lines"]
    assert all("x" in f for ln in placed for f in ln["features"]) and len(placed) >= 2
    assert all("x" in f for ln in resort.asked[0]["parks"][0]["lines"] for f in ln["features"])     # asked as the pack has it
    assert stage(resort) == ["[parks] skip: inputs unchanged"]
    assert all(f["length"] == LENGTH[f["size"]] for ln in park["lines"] for f in ln["features"] if f["type"] == "jump")
    assert "[parks] run: forced" in stage(resort, "parks") and resort.file.read_bytes() == first    # the same again


@pytest.mark.parametrize("level", ["novice", "easy"])
def test_an_easy_run_makes_a_small_park(resort, level):
    path = os.path.join(resort.out, "features.json")
    feats = json.load(open(path))
    feats["runs"][0]["difficulty"] = level
    json.dump(feats, open(path, "w"))
    stage(resort)
    assert json.loads(resort.file.read_text())["parks"][0]["size"] == "small"


def test_a_lineup_that_fails_on_a_later_build_is_made_again(resort):
    stage(resort)
    first = json.loads(resort.file.read_text())["parks"][0]["lines"][0]["features"][0]
    spot = lambda f: (f["type"], f["at"], f["offset"])  # noqa: E731
    resort.whole = lambda f: {"ok": False} if spot(f) == spot(first) else {}
    assert stage(resort)[0] == "[parks] run: output missing"
    assert spot(first) not in [spot(f) for ln in json.loads(resort.file.read_text())["parks"][0]["lines"] for f in ln["features"]]
    assert stage(resort) == ["[parks] skip: inputs unchanged"]


def test_a_hand_written_file_is_never_touched(resort):
    resort.file.write_text('{"season": "2025-26", "sources": ["me"], "parks": []}', encoding="utf-8")
    before = resort.file.read_bytes()
    assert stage(resort) == ["[parks] skip: already on disk (adopted)"]
    stage(resort, "parks")
    assert resort.file.read_bytes() == before and not resort.asked


def test_a_generated_park_stays_on_its_own_snow_when_its_run_is_redrawn_and_goes_when_the_run_goes(resort):
    stage(resort)
    before = resort.file.read_bytes()
    path = os.path.join(resort.out, "features.json")
    feats = json.load(open(path))
    feats["runs"][0]["points"][0] = [0, -40, 1007]
    json.dump(feats, open(path, "w"))
    assert stage(resort) == ["[parks] skip: inputs unchanged"] and resort.file.read_bytes() == before
    feats["runs"][0].update(name="Other Run", osmId=2)
    json.dump(feats, open(path, "w"))
    stage(resort)
    got = json.loads(resort.file.read_text())
    assert got["parks"] == [] and got["none"] == "no run here takes one"


def test_without_the_check_nothing_is_written_and_the_build_goes_on(resort, capsys):
    def none(*a):
        raise park_check.Unavailable("dotnet: not found")
    good, resort.check = resort.check, none
    assert "[parks] not done, the build goes on" in stage(resort)
    assert not resort.file.exists() and "no lineup written: dotnet: not found" in capsys.readouterr().out
    assert "parks" not in resort.state                                       # so the next run tries again
    resort.check = good
    stage(resort)
    before, resort.check = resort.file.read_bytes(), none
    stage(resort, "parks")
    assert resort.file.read_bytes() == before                                # a failed remake keeps the old one


def test_a_resort_nobody_read_about_takes_the_winter_it_was_built_in(resort):
    """a new resort has no trail list and no research, and a layout with no season stops the content stage"""
    os.remove(os.path.join(resort.resorts, "demo", "demo-published.json"))
    stage(resort)
    got = json.loads(resort.file.read_text())
    assert got["season"] == "2026-27" and got["sources"] and got["none"]
    assert G.places(resort.out, "demo", resort.resorts) is None


def test_a_resort_with_no_trail_list_takes_its_park_and_season_from_what_was_read(resort):
    """17 of 22 resorts have no list (FEAT-890): a layout without a season stops the content stage"""
    os.remove(os.path.join(resort.resorts, "demo", "demo-published.json"))
    with open(os.path.join(resort.resorts, "demo", "park-research.json"), "w") as f:
        json.dump({"season": "2026-27", "parks": {"Demo Kings": [{"run": 1, "name": "Demo Kings", "source": "a guide"}]}}, f)
    stage(resort)
    got = json.loads(resort.file.read_text())
    assert got["season"] == "2026-27" and got["sources"] == ["a guide", "OpenStreetMap way 1"]
    block = parks.build(json.load(open(os.path.join(resort.out, "features.json"))), got)
    assert block["parks"][0]["found"] == "placed" and block["sources"] == got["sources"]


def test_a_halfpipe_gets_no_jumps_and_rails(resort):
    os.remove(os.path.join(resort.resorts, "demo", "demo-published.json"))
    with open(os.path.join(resort.resorts, "demo", "park-research.json"), "w") as f:
        json.dump({"season": "2026-27", "parks": {"Demo Superpipe": [{"run": 1, "name": "Demo Kings", "source": "a guide"}]}}, f)
    stage(resort)
    got = json.loads(resort.file.read_text())
    assert got["parks"] == [] and "without" not in got and not resort.asked


def invents(resort, monkeypatch, got):
    """a resort whose one run is no park"""
    with open(os.path.join(resort.resorts, "demo", "park-research.json"), "w") as f:
        json.dump({"season": "2026-27", "notParks": [{"run": 1, "why": "a trail"}]}, f)
    monkeypatch.setattr(park_invent, "invent", lambda *a: got)


def test_a_resort_with_no_park_gets_one_that_says_it_is_invented(resort, monkeypatch):
    park = {"name": "Our Park", "osm": 1, "size": "small", "found": "invented", "lines": [{"name": "Main", "features": [
        {"type": "jump", "size": "small", "at": 100, "offset": 0}]}]}
    invents(resort, monkeypatch, ([park], None))
    stage(resort)
    got = json.loads(resort.file.read_text(encoding="utf-8"))
    assert got["parks"] == [park] and "invented" in got["note"] and got["sources"]
    block = parks.build(json.load(open(os.path.join(resort.out, "features.json"))), got)
    assert block["parks"][0]["found"] == "invented"


def test_a_resort_no_park_fits_says_why_and_is_asked_again_only_when_the_game_changes(resort, monkeypatch):
    invents(resort, monkeypatch, ([], "every run is a cliff"))
    stage(resort)
    got = json.loads(resort.file.read_text(encoding="utf-8"))
    assert got["none"] == "every run is a cliff" and got["parks"] == []
    assert G.places(resort.out, "demo", resort.resorts) is None
    assert G.done(resort.out, "demo", resort.resorts)
    monkeypatch.setattr(park_check, "UNITY_REF", "a later commit")
    assert not G.done(resort.out, "demo", resort.resorts)


def test_the_generator_is_not_build_code():
    """a change to it must not build every pack again"""
    assert {"pipeline/park_gen.py", "pipeline/park_stage.py", "pipeline/park_check.py", "pipeline/park_trees.py"} <= set(B.NOT_BUILD)


# ------------------------------------------------------------------------------------------------ the check's command

@pytest.fixture
def ran(monkeypatch, tmp_path):
    out = types.SimpleNamespace(cmds=[], results={}, dll=None)

    def run(cmd, **kw):
        out.cmds.append(cmd)
        got = out.results.get("dll" if cmd[1].endswith(".dll") else cmd[0], (0, "", ""))
        if isinstance(got, Exception):
            raise got
        return subprocess.CompletedProcess(cmd, *got)
    monkeypatch.setattr(unity_tool.subprocess, "run", run)
    monkeypatch.setenv("SBA_RAW_ROOT", str(tmp_path))
    return out


def test_the_check_is_fetched_at_the_pinned_commit_and_built_once(ran, tmp_path):
    dll = park_check.tool()
    assert park_check.UNITY_REF in ran.cmds[2] and ran.cmds[-1][:2] == ["dotnet", "build"]
    os.makedirs(os.path.dirname(dll))
    open(dll, "w").close()
    n = len(ran.cmds)
    assert park_check.tool() == dll and len(ran.cmds) == n


@pytest.mark.parametrize("results, said", [
    ({"git": (128, "", "could not resolve host")}, "could not resolve host"),
    ({"dotnet": FileNotFoundError("dotnet")}, "dotnet"),
    ({"dotnet": (1, "error CS1002", "")}, "CS1002"),
    ({"dll": (2, "", "could not check: format 9")}, "format 9"),
    ({"dll": (134, "", "Unhandled exception")}, "Unhandled"),
    ({"dll": (0, "not json", "")}, "not JSON"),
    ({"dll": subprocess.TimeoutExpired("dotnet", 300)}, "timed out")])
def test_a_check_that_cannot_answer_says_why(ran, results, said):
    ran.results = results
    with pytest.raises(park_check.Unavailable, match=said):
        park_check.ask("pack", {"parks": []})


def test_a_list_that_is_not_ok_is_an_answer(ran):
    ran.results = {"dll": (1, '{"ok": false, "parks": []}', "")}
    assert park_check.ask("pack", {"parks": []}) == {"ok": False, "parks": []}


ANSWERS = """
import json, os, sys
print("loading", file=sys.stderr)
for line in sys.stdin:
    q = json.loads(line)
    if q.get("garble"):
        sys.stdout.buffer.write(b'{"name": "Adr\\x82naline"}\\n' if q["garble"] == "code page" else b"Loaded\\n")
        sys.stdout.buffer.flush()
        continue
    if q.get("die"):
        sys.exit("the pack is gone")
    print(json.dumps({"error": q["bad"]} if "bad" in q else {"pid": os.getpid(), "q": q}), flush=True)
"""


@pytest.fixture
def holds(monkeypatch):
    """a stand-in for the check's --questions command: it answers with its process and the question"""
    popen, started = subprocess.Popen, []
    monkeypatch.setattr(park_check, "tool", lambda: "check.dll")

    def start(cmd, **kw):
        assert cmd == ["dotnet", "check.dll", "pack", "--questions"]
        started.append(popen([sys.executable, "-c", ANSWERS], **kw))
        return started[-1]
    monkeypatch.setattr(park_check.subprocess, "Popen", start)
    return started


def test_questions_in_a_row_are_answered_by_one_check_that_is_closed_after(holds):
    with park_check.loaded("pack"):
        got = [park_check.ask("pack", {"n": n}) for n in range(5)]
    assert [g["q"]["n"] for g in got] == list(range(5)) and len({g["pid"] for g in got}) == 1
    assert len(holds) == 1 and holds[0].returncode == 0 and not park_check._loaded


def test_questions_side_by_side_each_get_their_own_answer_from_a_few_checks(holds, monkeypatch):
    monkeypatch.setattr(park_check, "AT_ONCE", 3)
    with park_check.loaded("pack"), ThreadPoolExecutor(8) as ex:
        got = list(ex.map(lambda n: park_check.ask("pack", {"n": n})["q"]["n"], range(40)))
    assert got == list(range(40)) and 1 <= len(holds) <= 3


def test_the_checks_stay_open_until_the_last_of_two_parks_is_done(holds):
    first, second = park_check.loaded("pack"), park_check.loaded("pack")
    first.__enter__(), second.__enter__()
    pid = park_check.ask("pack", {"n": 1})["pid"]
    first.__exit__(None, None, None)
    assert park_check.ask("pack", {"n": 2})["pid"] == pid and holds[0].poll() is None
    second.__exit__(None, None, None)
    assert holds[0].returncode == 0 and not park_check._loaded


def test_a_question_with_no_answer_says_why_and_the_next_is_answered(holds):
    with park_check.loaded("pack"):
        with pytest.raises(park_check.Unavailable, match="off the line"):
            park_check.ask("pack", {"bad": "a place off the line"})
        with pytest.raises(park_check.Unavailable, match="the pack is gone"):
            park_check.ask("pack", {"die": True})
        assert park_check.ask("pack", {"n": 1})["q"] == {"n": 1}


@pytest.mark.parametrize("how", ["code page", "not JSON"])
def test_an_answer_nobody_can_read_is_not_a_check_that_stopped(holds, how):
    """Tremblant: Windows' code page for an accent"""
    with park_check.loaded("pack"):
        with pytest.raises(park_check.Unavailable, match="an unreadable answer"):
            park_check.ask("pack", {"garble": how})
        assert park_check.ask("pack", {"n": 1})["q"] == {"n": 1}


def test_our_part_of_the_check_answers_in_utf_8_whichever_way_it_is_asked():
    with open(os.path.join(park_check.RIDE, "Program.cs"), encoding="utf-8") as f:
        main = f.read().split("static int Main")[1]
    assert "Console.SetOut(" in main.split("Command.Run")[0] and "new UTF8Encoding(false)" in main.split("Command.Run")[0]


def test_what_is_wrong_with_a_park_is_what_fails_alone_and_what_fails_in_its_line(monkeypatch):
    fs = [{"type": "jump", "at": 10, "ok": True}, {"type": "jump", "at": 60, "ok": False, "reason": "doesNotLand"}, {"type": "jump", "at": 99, "ok": True}]
    monkeypatch.setattr(park_check, "ask", lambda *a: {"parks": [{"name": "Kings", "lines": [{"name": "Main", "features": fs}]}]})
    monkeypatch.setattr(park_check, "ride", lambda *a: [[[None, None, "the line brings 11"]]])
    assert park_check.wrong("pack", {}) == (3, [("Kings", "Kings, Main, jump at 60 m: doesNotLand"),
                                                ("Kings", "Kings, Main, jump at 99 m: the line brings 11")])


@pytest.mark.parametrize("pointed, carved, says", [
    ((10, 10.7, "Clean"), (10, 10.5, "Clean"), None),
    ((10, 11, "Clean"), (10, 10.5, "Clean"), "built for 10.0 m/s, and the line brings 11.0"),
    ((10, 10, "Sketchy"), (10, 10, "Clean"), "no clean landing pointed in a whole line"),
    ((10, 10, "Clean"), None, "no clean landing with setup carves in a whole line")])
def test_a_whole_ride_says_what_is_wrong_at_a_jump(monkeypatch, pointed, carved, says):
    row = lambda r: r and dict(zip(("Built", "Lip", "Quality"), r))  # noqa: E731
    answer = {"parks": [{"lines": [{"pointed": [None, row(pointed)], "carved": [None, row(carved)]}]}]}
    asked = []
    monkeypatch.setitem(park_check._loaded, "pack", types.SimpleNamespace(ask=lambda block: asked.append(block) or answer))
    assert park_check.ride("pack", {"parks": []}) == [[[None, says]]] and asked == [{"parks": [], "ride": True}]


def test_our_part_of_the_check_is_built_again_when_it_changes(ran, tmp_path, monkeypatch):
    ours = tmp_path / "park_ride"
    ours.mkdir()
    for name in ("Program.cs", "ParkLaneRide.csproj"):
        (ours / name).write_text("one")
    monkeypatch.setattr(park_check, "RIDE", str(ours))
    first = park_check.tool()
    (ours / "Program.cs").write_text("two")
    assert park_check.tool() != first
