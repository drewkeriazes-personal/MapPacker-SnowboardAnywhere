"""FEAT-890: where a resort with no park gets one (park_invent.py). The game's check is not asked here."""
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import park_invent as I  # noqa: E402

META = {"mask": {"res": 2, "tileSize": 512, "minX": -100, "minY": -100, "tilesX": 1, "tilesY": 1}}
OPEN = lambda x, y: 0 * x  # noqa: E731


def run(way, x=0, pitch=10, length=600, **over):
    return {"osmId": way, "name": f"Run {way}", "difficulty": "intermediate", "groomed": True, "area": False, "gladed": False,
            "points": [[x, 0, 2000], [x, length, 2000 - length * math.tan(math.radians(pitch))]], **over}


def lift(x):
    return {"stations": [[x, 900, 1500], [x, -20, 2000]], "towers": []}


def order(*runs, lifts=(), canopy=OPEN, **more):
    return [p.run["osmId"] for p in I.places({"runs": list(runs), "lifts": list(lifts)}, canopy, **more)]


@pytest.mark.parametrize("bad", [
    {"pitch": 2}, {"pitch": 25}, {"length": 200}, {"difficulty": "advanced"}, {"difficulty": None}, {"area": True}, {"gladed": True},
    {"pisteType": "nordic"}, {"pisteType": "snow_park"}, {"name": "Village Catwalk"}, {"name": "NASTAR"}])
def test_a_run_that_makes_no_park(bad):
    assert order(run(1)) == [1] and order(run(1, **bad)) == []


def test_a_run_in_the_trees_or_one_a_source_says_is_no_park():
    assert order(run(1), canopy=lambda x, y: 0 * x + 1) == []
    assert order(run(1), run(2, 300), not_parks={1}) == [2]


def test_no_park_is_invented_on_a_natural_park_or_a_halfpipe(lay):
    lay[1].update({1: ["jump"], 2: ["jump"]})
    lay[2].update({1: 300, 2: 200})
    feats = {"runs": [run(1), run(2, 300)], "lifts": []}
    assert I.invent("", feats, META, {}, lambda s: None, (), {1})[0][0]["osm"] == 2


def test_the_run_with_the_most_good_ground_wins_and_a_lift_to_lap_comes_first():
    assert order(run(1, length=400), run(2, 300)) == [2, 1]
    assert order(run(1, length=400), run(2, 600), lifts=[lift(0)]) == [1, 2]


def test_the_way_everyone_rides_down_comes_after_a_quiet_run():
    assert order(run(1), run(2, 300), traffic=lambda x, y: np.where(x < 150, 0.9, 0.1)) == [2, 1]


def test_a_resort_with_no_groomed_tag_still_gets_a_park_and_the_tag_breaks_a_tie():
    assert order(run(1, groomed=False)) == [1]
    assert order(run(1, groomed=False), run(2, 300)) == [2, 1]


@pytest.fixture
def lay(monkeypatch):
    """park_gen.lay with an answer by run: the types of its features, or none"""
    asked, says, slopes = [], {}, {}

    def fake(pack_dir, feats, meta, park, r, level, blocked, pipes=(), log=print, keep=None):
        asked.append((r["osmId"], level))
        fs = [{"type": t} for t in says.get(r["osmId"], ())]
        return ([({**park, "osm": r["osmId"], "lines": [{"name": "Main", "features": fs}]}, None)], None) if fs else ([], "nothing fits")
    monkeypatch.setattr(I.park_gen, "lay", fake)
    monkeypatch.setattr(I, "slope_score", lambda pack_dir, feats, meta, run: slopes.get(run["osmId"], 0))
    monkeypatch.setattr(I, "read_mask_channel", lambda *a: np.zeros((512, 512), np.float32))
    return asked, says, slopes


def invent(*runs, **research):
    return I.invent("", {"runs": list(runs), "lifts": []}, META, research, log=lambda s: None)


def test_a_park_with_a_jump_beats_one_with_more_rails_and_is_labelled_invented(lay):
    lay[1].update({1: ["rail"] * 5, 2: ["jump", "box"]})
    (park,), why = invent(run(1), run(2, 300, difficulty="easy"))
    assert why is None and (park["osm"], park["found"], park["name"]) == (2, "invented", I.NAME)
    assert sorted(lay[0]) == [(1, "intermediate"), (2, "easy")]


def test_rails_alone_are_still_a_park(lay):
    lay[1][1] = ["rail", "box"]
    assert invent(run(1))[0][0]["osm"] == 1


def test_the_run_with_the_best_open_slope_that_takes_a_jump_wins_however_few_features_it_holds(lay):
    lay[1].update({1: ["jump"] * 9, 2: ["jump"] * 9, 3: ["jump"] * 9, 4: ["rail"], 5: ["jump"]})
    lay[2].update({4: 300, 5: 200})
    assert invent(*(run(i, 300 * i) for i in range(1, 6)))[0][0]["osm"] == 5
    assert [way for way, _ in lay[0]] == [4, 5]


def test_no_park_comes_with_the_reason(lay):
    assert invent(run(1, pitch=30)) == ([], "no easy or intermediate run of 250 m is open and steady enough for a park")
    assert invent(*(run(i, 200 * i) for i in range(1, 5)))[1].startswith("no jump, rail or box fits on Run 1, ")
    assert len(lay[0]) == I.TRIES


def test_a_run_a_person_chose_wins_and_one_ruled_out_is_never_tried(lay):
    lay[1].update({1: ["jump"], 2: ["jump"], 3: ["jump"]})
    lay[2].update({1: 300, 2: 200, 3: 100})
    runs = [run(i, 300 * i) for i in (1, 2, 3)]
    out = [{"run": 1, "why": "forest in the photo"}]
    assert invent(*runs, notParks=out)[0][0]["osm"] == 2
    assert invent(*runs, notParks=out, inventOn={"run": 3, "why": "by eye"})[0][0]["osm"] == 3
    assert "inventOn, way 9" in invent(*runs, inventOn={"run": 9, "why": "gone"})[1]
