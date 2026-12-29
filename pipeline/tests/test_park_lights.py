"""FEAT-890: the lit runs and light poles of features.json `lights` (park_lights.py), on a straight run down to the north."""
import math
import os
import sys

import numpy as np
import pytest
import shapely

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import park_lights as L  # noqa: E402
import parks  # noqa: E402

LENGTH = 350
META = {"mask": {"res": 2, "tileSize": 256, "minX": -200, "minY": -100, "tilesX": 1, "tilesY": 1}}
CLEAR = shapely.Polygon()


def run(way=1, x=0):
    return {"osmId": way, "name": f"Run {way}", "points": [[x, 0, 1000], [x, LENGTH, 940]]}


def poles(half=20, blocked=CLEAR, taken=()):
    line = parks.Line(run()["points"])
    return L.poles(line, [(-half, half)] * 35, blocked, taken)


def night(**row):
    return {"night": [{"source": "the resort's page, read 2026-12-29", **row}]}


@pytest.fixture(autouse=True)
def no_trees(monkeypatch):
    monkeypatch.setattr(L, "read_mask_channel", lambda *a: np.zeros((256, 256), np.float32))


def lights(feats, research):
    return L.lights("", META, feats, research)


def test_poles_stand_at_both_edges_in_turn_and_look_down_the_run():
    got = poles()
    assert [p["x"] for p in got] == [-20, 20] * 5
    assert {round(b["y"] - a["y"], 2) for a, b in zip(got, got[1:])} == {L.POLE_STEP_M}
    assert all(p["height"] >= 7.6 and p["found"] == "estimated" for p in got)
    assert all(p["aim"][0] == 0 and p["y"] < p["aim"][1] <= LENGTH for p in got)


def test_a_pole_never_stands_on_a_narrow_runs_riding_line():
    assert {abs(p["x"]) for p in poles(half=2)} == {L.IN_M}


def test_a_pole_moves_off_what_is_in_its_way_and_stands_on_the_other_side_or_nowhere_with_no_clear_place():
    tower = shapely.Point(-20, 17.5).buffer(6)
    moved = poles(blocked=tower)
    assert len(moved) == 10 and not tower.intersects(shapely.Point(moved[0]["x"], moved[0]["y"]))
    assert [p["x"] for p in poles(blocked=shapely.box(-40, 0, 0, 40))[:2]] == [20, 20]
    assert len(poles(blocked=shapely.box(-40, 0, 40, 40))) == 9


def test_a_pole_of_a_run_beside_it_does_for_both():
    assert len(poles(taken=[(-20, 20)])) == 9


def test_only_a_run_a_source_names_is_lit():
    feats = {"runs": [run(1), run(2, 100)], "lifts": []}
    assert lights(feats, {}) is None
    assert lights(feats, night(open=True, until="19:00")) is None          # night skiing, but where?
    assert lights(feats, night(runs=[99])) is None                         # not in this pack
    assert lights(feats, night(open=False, runs=[1])) is None
    got = lights(feats, night(until="19:00", runs=[1, 99]))
    assert got["runs"] == [1] and got["until"] == "19:00" and got["sources"] == ["the resort's page, read 2026-12-29"]
    assert got["poles"] and got == lights(feats, night(until="19:00", runs=[1, 99]))


def test_no_pole_stands_on_a_park_line_or_another_run():
    feats = {"runs": [run(1), run(2, 34)], "lifts": [], "parks": {"pipes": [], "parks": [
        {"osmId": 1, "line": [[0, 0, 1000], [0, LENGTH, 940]], "lines": [{"features": [{"at": 100, "offset": -30}]}, {"features": []}]}]}}
    got = lights(feats, night(runs=[1]))["poles"]
    line = shapely.LineString([(-30, 100 - parks.LANE_UP), (-30, 100 + parks.LANE_DOWN)])
    assert got and all(line.distance(shapely.Point(p["x"], p["y"])) > L.LINE_M - 0.1 for p in got)
    assert all(math.fabs(p["x"] - 34) > 7.9 for p in got)
