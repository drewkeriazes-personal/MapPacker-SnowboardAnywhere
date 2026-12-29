"""FEAT-825: park_trench.py finds a halfpipe's dirt on a made hill, and not what only looks like it."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import park_trench  # noqa: E402

META = {"terrain": {"fine": {}}}
RUN = {"osmId": 1, "points": [[0, 0, 100], [0, -400, 0]]}      # due south, so the run's right is west


def hill(down=0.3, across=0.0, shape=None, void=None):
    """a tilted plane plus `shape(d down the run, o m to its right)`, NaN where `void(d, o)`"""
    class Hill:
        def __init__(self, *_):
            pass

        def window(self, x0, y1, w, h, res):
            o, d = np.meshgrid(-(x0 + np.arange(w) + 0.5), -(y1 - np.arange(h) - 0.5))
            z = -down * d + across * o + (shape(d, o) if shape else 0)
            return np.where(void(d, o), np.nan, z) if void else z
    return Hill


def pipe(top=100, foot=250, middle=7, road=None):
    """two rims 3 m high and 30 m apart; `road` a stretch where they are flattened"""
    def shape(d, o):
        there = (d >= top) & (d < foot)
        if road:
            there &= (d < road[0]) | (d >= road[1])
        return 3 * np.exp(-((np.abs(o - middle) - 15) / 2.5) ** 2) * there
    return shape


@pytest.fixture
def find(monkeypatch):
    def go(run=RUN, **ground):
        monkeypatch.setattr(park_trench, "Heights", hill(**ground))
        return park_trench.trenches("", META, {"runs": [run]})
    return go


def test_a_pipe_is_found_where_it_is(find):
    t = find(shape=pipe())[1]
    assert t.height == pytest.approx(3, abs=0.3)
    assert 100 <= t.at <= 250 and 4 <= t.offset <= 10 and 26 <= t.width <= 34


def test_an_area_run_is_read_down_its_long_axis(find):
    ring = [[-20, 0, 100], [20, 0, 100], [20, -400, 0], [-20, -400, 0], [-20, 0, 100]]
    assert find({"osmId": 1, "area": True, "points": ring}, shape=pipe())[1].height > 2


@pytest.mark.parametrize("ground", [
    {},
    {"shape": lambda d, o: -3 * np.exp(-((o - 7) / 8) ** 2)},      # a gully has no rims
    {"shape": pipe(), "down": 0.15, "across": 0.3},                # a road cut across the hill
    {"shape": pipe(), "down": 0.05},                               # a ditch on the flat
    {"shape": pipe(), "down": 0.7},                                # a couloir
    {"shape": pipe(foot=140)},                                     # 40 m of it
    {"shape": pipe(middle=60)},                                    # beside the run, not on it
], ids=["plain", "gully", "across", "flat", "couloir", "short", "beside"])
def test_what_is_not_a_pipe(find, ground):
    assert find(**ground) == {}


def test_a_road_across_the_pipe_is_bridged(find):
    assert 1 in find(shape=pipe(130, 220, road=(170, 180)))        # neither half is LENGTH m long


def test_unmeasured_ground_is_never_a_hit(find):
    assert find(shape=pipe(), void=lambda d, o: o > 40) == {}
    assert find(void=lambda d, o: d > -1000) == {}
    assert 1 in find(shape=pipe(), void=lambda d, o: d < 60)       # a hole elsewhere on the run costs nothing


@pytest.mark.parametrize("points", [[[0, 0, 10]], [[0, 0, 10], [0, -50, 0]]])
def test_a_run_too_short_to_hold_one(find, points):
    assert find({"osmId": 1, "points": points}, shape=pipe(0, 400)) == {}


def test_a_pack_without_1_m_heights():
    assert park_trench.trenches("", {"terrain": {"coarse": {}}}, {"runs": [RUN]}) == {}
