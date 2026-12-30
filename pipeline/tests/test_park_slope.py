"""FEAT-890: the open slope a terrain park goes on (park_slope.py), on made-up hills: north is down, 10 degrees, all open snow
unless a test says so."""
import math
import os
import sys

import numpy as np
import pytest
import shapely

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import park_slope as S  # noqa: E402
import parks  # noqa: E402

LONG = 600
deg = lambda a: math.tan(math.radians(a))  # noqa: E731
STRAIGHT = [[0, 0], [0, LONG]]
ZIGZAG = [[0, 0], [50, 120], [-50, 240], [50, 360], [-50, 480], [0, LONG]]


def plane(pitch=10, side=0):
    """a hill that falls `pitch` degrees to the north and `side` to the east"""
    return lambda x, y: 2000 - deg(pitch) * y - deg(side) * x


def steps(*pieces):
    """a hill of [(metres north it goes on to, its pitch)]"""
    def z(x, y):
        out, last = 2000 + 0 * y, 0
        for to, pitch in pieces:
            out, last = out - deg(pitch) * np.clip(y - last, 0, to - last), to
        return out
    return z


def field(points=STRAIGHT, height=plane(), trees=lambda x, y: 0 * x > 1, **more):
    z = lambda x, y: float(height(np.array([x * 1.0]), np.array([y * 1.0]))[0])  # noqa: E731
    line = parks.Line([[x, y, z(x, y) if math.isfinite(z(x, y)) else 0] for x, y in points])
    return S.Field(line, height, lambda x, y: trees(x, y).astype(float), **more)


def best(f, keep=None):
    return S.choose(f, keep)[0]


def heading(slope):
    (a, b, _), (c, d, _) = slope.line[0], slope.line[-1]
    return math.degrees(math.atan2(c - a, d - b))


def test_a_run_drawn_in_bends_down_one_open_slope_gets_a_straight_line_down_the_hill():
    got = best(field(ZIGZAG))
    assert got.own and abs(heading(got)) <= S.TURN_DEG and got.lanes == S.MOST
    assert parks.Line(got.line).length >= S.MIN_M and got.line[0][2] > got.line[-1][2]


def test_a_straight_run_keeps_its_own_line():
    assert not best(field()).own


def test_a_narrow_cut_through_the_trees_is_the_slope():
    cut = shapely.LineString(ZIGZAG).buffer(18)
    got = best(field(ZIGZAG, trees=lambda x, y: ~shapely.contains_xy(cut, x, y)))
    assert not got.own


def test_no_line_starts_above_the_top_of_the_run_where_a_rider_comes_in():
    assert max(s.line[0][2] for s in S.straight(field(ZIGZAG))) <= 2000


def test_the_line_goes_beside_what_stands_in_the_middle():
    f = field(blocked=shapely.box(-10, 0, 10, LONG))
    got = S.straight(f)[0]
    x, y, h = parks.Line(got.line).point(0)
    lanes = x + (np.arange(got.lanes) - (got.lanes - 1) / 2) * S.LINES_APART_M
    assert abs(heading(got)) < 1 and (lanes.min() > 10 or lanes.max() < -10)
    island = field(trees=lambda x, y: (np.abs(x) < 15) & (np.abs(y - 300) < 20))
    assert not island.clear[(np.abs(island.x) < 22) & (np.abs(island.y - 300) < 26)].any()


@pytest.mark.parametrize("what", ["trees", "walls"])
def test_snow_on_the_other_side_of_trees_or_another_run_is_not_this_runs(what):
    strip = shapely.box(28, -300, 40, 900)
    wall = {"trees": lambda x, y: shapely.contains_xy(strip, x, y)} if what == "trees" else {"walls": strip}
    f, plain = field(**wall), field()
    beyond = (f.x > 60) & (f.x < 75) & (f.y > 50) & (f.y < 500)
    assert plain.clear[beyond].all() and not f.clear[beyond].any() and f.clear[(np.abs(f.x) < 10) & beyond.any(1)[:, None]].all()


def test_no_line_goes_further_than_far_m_from_the_run():
    f = field()
    assert not f.clear[np.abs(f.x) > S.FAR_M + S.CELL_M].any()


@pytest.mark.parametrize("height, any_", [
    (plane(), True), (plane(3), False), (plane(25), False),
    (plane(8, side=-11), True)])          # it runs across a side slope, so the line turns down the hill
def test_the_pitch_and_the_way_the_hill_falls_choose_the_line(height, any_):
    got = S.straight(field(height=height))
    assert bool(got) == any_
    if height(np.array([1.0]), np.array([0.0]))[0] != 2000 and any_:
        assert abs(heading(got[0])) > 25


def test_a_side_slope_is_worth_less_the_more_it_falls_aside():
    def worth(side):
        f = field(height=plane(8, side))
        return float(f.worth(f.clear, np.array([0.0]), np.array([300.0]), 0, 1)[0][0])
    assert worth(0) == pytest.approx(1) and worth(0) > worth(4) > 0 and worth(9) == 0


def test_a_short_bench_does_not_end_the_slope_and_a_long_one_does():
    short, long = (best(field(ZIGZAG, height=steps((280, 10), (280 + flat, 0), (900, 10)))) for flat in (20, 220))
    assert short.own and short.line[0][1] < 200 and short.line[-1][1] > 400
    assert not long.own or long.line[-1][1] < 320 or long.line[0][1] > 450


def test_where_the_heights_are_missing_nothing_goes():
    gone = field(height=lambda x, y: np.where(y > 200, np.nan, plane()(x, y)))
    assert not gone.clear[gone.y > 200].any() and not S.straight(gone)
    assert not field(height=lambda x, y: np.nan * x).clear.any()


def test_no_open_slope_leaves_the_mapped_line_with_nothing_on_it():
    got = S.choose(field(trees=lambda x, y: 0 * x < 1))
    assert len(got) == 1 and not got[0].own and got[0].score == 0


def test_a_run_shorter_than_a_park_keeps_its_line():
    assert not best(field([[0, 0], [60, 100], [0, 200]])).own


def test_a_line_laid_before_stays_while_it_is_nearly_as_good(monkeypatch):
    f = field(ZIGZAG)
    first = best(f)
    old = [[first.line[0][0] + 4, *first.line[0][1:]], [first.line[-1][0] + 4, *first.line[-1][1:]]]
    for share, stays in ((0.96, True), (0.94, False)):
        monkeypatch.setattr(S, "score_of", lambda *a: share * first.score)
        assert (best(f, old).line == old) == stays


def test_a_line_laid_before_is_scored_as_the_search_scored_it():
    f = field(ZIGZAG)
    found = S.straight(f)[0]
    assert S.score_of(f, found.line) == pytest.approx(found.score, rel=0.03)


def test_rails_go_on_below_the_jumps_where_it_is_mellower_and_not_where_a_rider_stops():
    ends = {}
    for pitch in (4.6, 2):
        f = field(ZIGZAG, height=steps((330, 10), (900, pitch)))
        s = S.straight(f)[0]
        ends[pitch] = S.longer(f, s).line[-1][1] - s.line[-1][1]
    assert ends[4.6] > 100 and ends[2] < 40


# ------------------------------------------------------------------------------------------------ the way through, and below

DOWN = parks.Line([[0, 0, 2000], [0, LONG, 2000 - deg(10) * LONG]])


def test_a_way_through_is_clear_round_an_island_and_shut_by_a_belt_of_trees():
    assert field().way(DOWN) is None
    assert field(trees=lambda x, y: (np.abs(x) < 40) & (np.abs(y - 300) < 10)).way(DOWN) is None
    belt = field(trees=lambda x, y: np.abs(y - 300) < 10)
    far, why = belt.way(DOWN)
    assert 270 <= far <= 300 and why == f"forest across the way through at {far:.0f} m"
    assert belt.way(DOWN, to=250) is None                     # nothing below the last feature's way out counts


def test_nothing_past_the_ends_of_a_part_of_a_run_is_its_park():
    whole, part = (field([[0, 200], [0, 500]], ends=ends).clear for ends in (False, True))
    y = field([[0, 200], [0, 500]]).y
    assert whole[y > 510].any() and not part[(y > 502) | (y < 198)].any() and part[(y > 250) & (y < 450)].any()


def test_a_way_through_never_climbs():
    assert "uphill" in field(height=steps((300, 10), (340, -5), (900, 10))).way(DOWN)[1]
    knoll = lambda x, y: plane()(x, y) + 12 * np.exp(-((x / 20) ** 2 + ((y - 300) / 20) ** 2))  # noqa: E731
    assert field(height=knoll).way(DOWN) is None              # a rider goes round it


def test_a_way_through_moves_across_no_faster_than_a_rider_can():
    gates = field(trees=lambda x, y: ((np.abs(y - 200) < 8) & (x > -40)) | ((np.abs(y - 260) < 8) & (x < 40)))
    assert gates.way(DOWN) and field(trees=lambda x, y: (np.abs(y - 200) < 8) & (x > -40)).way(DOWN) is None


TWO = steps((290, 10), (330, 4), (1200, 10))
FAR = [[0, 0], [0, 900]]


def upper(f):
    z = f.at(f.z, np.zeros(2), np.array([4.0, 280.0]))
    return S.Slope([[0, 4, float(z[0])], [0, 280, float(z[1])]], 1, True, 3)


def test_an_open_slope_below_is_found_and_not_past_trees_or_a_climb():
    f = field(FAR, TWO)
    low = S.lower(f, upper(f), 251, 276)
    assert low and low.line[0][1] > 270 and low.line[0][2] < upper(f).line[-1][2] + 1
    shut = field(FAR, TWO, trees=lambda x, y: np.abs(y - 320) < 10)
    assert S.lower(shut, upper(shut), 251, 276) is None
    climb = field(FAR, steps((290, 10), (330, -4), (1200, 10)))
    assert S.lower(climb, upper(climb), 251, 276) is None


def test_a_further_section_may_be_shorter_than_a_park_but_not_than_a_section():
    """the snow ends `more` metres below the first slope's foot"""
    def low(more):
        f = field([[0, 0], [0, 280 + more]], plane(), trees=lambda x, y: y > 290 + more)
        return S.lower(f, upper(f), 251, 276)
    got = low(180)
    assert got and 150 <= parks.Line(got.line).length < S.MIN_M
    assert low(100) is None


def test_the_way_on_starts_at_the_last_feature_and_not_among_the_trees_below_it():
    """a wood on the way out with snow round it, as below Keystone's Park Lane"""
    f = field(FAR, plane(), trees=lambda x, y: (np.abs(x) < 18) & (np.abs(y - 285) < 12))
    assert not f.below(np.array([0.0]), np.array([276.0])).any()
    assert S.lower(f, upper(f), 240, 276)


def test_the_snow_above_a_section_is_its_run_in_up_to_the_trees_or_the_park_above():
    f, line = field(FAR, plane()), parks.Line([[0, 200, 1965], [0, 500, 1912]])
    assert f.open_above(line, shapely.Polygon()) == S.RUN_IN_M
    assert f.open_above(line, shapely.box(-5, 100, 5, 155)) == 40
    assert field(FAR, plane(), trees=lambda x, y: np.abs(y - 150) < 6).open_above(line, shapely.Polygon()) == 30
