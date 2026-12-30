"""FEAT-890: every park found gets a lineup, one that still stands stays, and one that takes none says why. The game's check and the
laying of a park are stand-ins (test_park_gen.py, test_park_layout.py)."""
import json
import os
import sys

import pytest
import shapely

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build_resort as B  # noqa: E402
import park_check  # noqa: E402
import park_find  # noqa: E402
import park_gen as G  # noqa: E402
import park_invent  # noqa: E402
import parks  # noqa: E402
from test_park_gen import resort, stage  # noqa: E402, F401

OURS = {"name": park_invent.NAME, "found": "invented"}


def entry(park, run, at=50):
    x, y, z = run["points"][0]
    return {**park, "osm": run["osmId"], "line": [[x, y, z], [x, y + 300, z - 40]], "size": "small", "width": 40, "lines": [
        {"name": "Main", "features": [{"type": "box", "kind": "flat", "length": 6, "at": at, "offset": 0}]}]}


@pytest.fixture
def hill(resort, monkeypatch):  # noqa: F811
    """a resort whose parks are `hill.parks`, {name: (way, outcome)}, each on a run of its own; `hill.laid` the ones laid, with the
    ground they kept off, and `hill.fails` why one can't be"""
    resort.parks, resort.laid, resort.fails = {"Kings": (1, "placed")}, [], {}
    runs = [{"name": f"Run {i}", "difficulty": "intermediate", "osmId": i, "area": False,
             "points": [[300 * i, 0, 1000], [300 * i, 500, 940]]} for i in range(1, 5)]
    with open(os.path.join(resort.out, "features.json"), "w") as f:
        json.dump({"lifts": [], "runs": runs}, f)
    monkeypatch.setattr(park_find, "find", lambda *a: ([park_find.Found(name, "park", outcome, (way,), sources=(f"way {way}",))
                                                        for name, (way, outcome) in resort.parks.items()], []))

    def lay(pack_dir, feats, meta, park, run, level, blocked, **more):
        resort.laid.append((park["name"], blocked))
        why = resort.fails.get(park["name"])
        return ([], why) if why else ([(entry(park, run), None)], None)
    monkeypatch.setattr(G, "lay", lay)
    resort.names = lambda: [name for name, _ in resort.laid]
    resort.read = lambda: json.loads(resort.file.read_text(encoding="utf-8"))
    resort.write = lambda got: resort.file.write_text(json.dumps(got), encoding="utf-8")
    return resort


def moved(got, name, at):
    """the file with a feature of the park `name` somewhere the generator would not put it"""
    next(p for p in got["parks"] if p["name"] == name)["lines"][0]["features"][0]["at"] = at
    return got


def test_every_park_found_gets_a_lineup_the_placed_ones_first(hill):
    hill.parks = {"Guess": (1, "estimated"), "Kings": (2, "placed"), "Queens": (3, "placed")}
    stage(hill)
    assert hill.names() == ["Kings", "Queens", "Guess"] == [p["name"] for p in hill.read()["parks"]]
    assert hill.read()["sources"][1:] == ["way 2", "way 3", "way 1"] and "without" not in hill.read()
    assert stage(hill) == ["[parks] skip: inputs unchanged"]


def test_no_two_entries_have_one_name_and_a_park_with_none_gets_one(hill, monkeypatch):
    """Whistler's Chipmunk Park is three ways called Chipmunk, and Tremblant has a park with no name"""
    found = [park_find.Found("Chipmunk Park", "park", "placed", (1, 2)), park_find.Found(None, "park", "placed", (3,)),
             park_find.Found("Chipmunk Park Chipmunk 2", "park", "placed", (4,))]
    monkeypatch.setattr(park_find, "find", lambda *a: (found, []))
    path = os.path.join(hill.out, "features.json")
    feats = json.load(open(path))
    for run in feats["runs"][:2]:
        run["name"] = "Chipmunk"
    feats["runs"][2]["name"] = None
    json.dump(feats, open(path, "w"))
    stage(hill)
    names = [p["name"] for p in hill.read()["parks"]]
    assert names == ["Chipmunk Park Chipmunk", "Chipmunk Park Chipmunk 2", "Terrain Park", "Chipmunk Park Chipmunk 2 2"]
    assert G.places(hill.out, "demo", hill.resorts) is None and G.done(hill.out, "demo", hill.resorts)


def test_a_missing_park_is_laid_beside_one_that_stays_as_it_is_and_off_its_ground(hill):
    stage(hill)
    hill.write(moved(hill.read(), "Kings", 70))
    kings = hill.read()["parks"][0]
    hill.parks = {"Queens": (2, "placed"), **hill.parks}
    hill.laid.clear()
    assert stage(hill)[0] == "[parks] run: output missing"
    assert hill.names() == ["Queens"] and hill.read()["parks"][0] == kings      # first, so the ground's key only grows
    beside = [shapely.Point(300 + d, 150) for d in (29, 31)]                    # half its width and the room to its edge
    assert [hill.laid[0][1].intersects(p) for p in beside] == [True, False]
    before = hill.file.read_bytes()
    assert G.make(hill.out, "demo", hill.resorts, log=lambda s: None) and hill.file.read_bytes() == before


@pytest.mark.parametrize("force", ["parks", "all"])
def test_a_forced_stage_makes_every_park_again(hill, force):
    stage(hill)
    hill.write(moved(hill.read(), "Kings", 70))
    B.build(hill, B.Context(force=[force]), "parks", "parks", out=lambda s: None)
    assert hill.names() == ["Kings", "Kings"] and hill.read()["parks"][0]["lines"][0]["features"][0]["at"] == 50


@pytest.mark.parametrize("fails, laid", [(None, ["Queens"]), (70, ["Kings", "Queens"])])
def test_a_park_and_its_further_sections_stand_or_go_together(hill, fails, laid):
    stage(hill)
    got = hill.read()
    lower = moved({"parks": [{**json.loads(json.dumps(got["parks"][0])), "name": "Kings" + G.LOWER}]}, "Kings" + G.LOWER, 70)
    hill.write({**got, "parks": got["parks"] + lower["parks"]})
    hill.whole = lambda f: {"ok": f["at"] != fails}
    hill.parks["Queens"] = (2, "placed")
    hill.laid.clear()
    stage(hill)
    assert hill.names() == laid
    assert [p["name"] for p in hill.read()["parks"]] == (["Kings", "Queens"] if fails else ["Kings", "Kings" + G.LOWER, "Queens"])


def test_only_the_park_that_no_longer_stands_is_made_again(hill):
    hill.parks["Queens"] = (2, "placed")
    stage(hill)
    hill.write(moved(moved(hill.read(), "Kings", 70), "Queens", 80))
    hill.whole = lambda f: {"ok": f["at"] != 80}                                # the check fails it
    hill.laid.clear()
    stage(hill)
    assert hill.names() == ["Queens"]
    hill.write(moved(hill.read(), "Queens", 9999))                              # off its line: it does not place
    hill.laid.clear()
    stage(hill)
    assert hill.names() == ["Queens"] and hill.read()["parks"][0]["lines"][0]["features"][0]["at"] == 70


def test_a_park_that_moved_to_another_run_is_made_again_there(hill):
    stage(hill)
    hill.parks = {"Kings": (3, "placed")}
    stage(hill)
    assert hill.names() == ["Kings", "Kings"] and [p["osm"] for p in hill.read()["parks"]] == [3]


def test_a_guess_that_is_placed_later_says_so_and_keeps_its_lineup(hill):
    hill.parks = {"Kings": (1, "estimated")}
    stage(hill)
    hill.parks = {"Kings": (1, "placed")}
    stage(hill)
    assert hill.names() == ["Kings"] and hill.read()["parks"][0]["found"] == "placed"


def test_a_park_that_takes_no_lineup_says_why_and_is_asked_again_only_when_the_game_changes(hill, monkeypatch):
    hill.parks["Alley"], hill.fails["Alley"] = (2, "placed"), "no jump, rail or box fits"
    assert "[parks] not done, the build goes on" not in stage(hill)
    got = hill.read()
    assert got["without"] == [{"name": "Alley", "osm": 2, "why": "no jump, rail or box fits"}]
    assert [p["name"] for p in got["parks"]] == ["Kings"] and "way 2" not in got["sources"]
    assert "without" not in parks.build(json.load(open(os.path.join(hill.out, "features.json"))), got)
    assert stage(hill) == ["[parks] skip: inputs unchanged"]
    hill.laid.clear()
    hill.fails.clear()
    monkeypatch.setattr(park_check, "UNITY_REF", "a later commit")
    stage(hill)
    assert hill.names() == ["Alley"] and "without" not in hill.read() and hill.read()["check"] == "a later commit"


def test_one_recorded_on_another_run_is_asked_again(hill):
    hill.fails["Kings"] = "too narrow"
    stage(hill)
    hill.parks, hill.fails = {"Kings": (3, "placed")}, {}
    hill.laid.clear()
    stage(hill)
    assert hill.names() == ["Kings"] and [p["osm"] for p in hill.read()["parks"]] == [3]


def test_where_no_park_found_takes_a_feature_one_is_invented_and_stays(hill, monkeypatch):
    calls = []
    run = json.load(open(os.path.join(hill.out, "features.json")))["runs"][3]
    monkeypatch.setattr(park_invent, "invent", lambda *a: calls.append(1) or ([entry(OURS, run)], None))
    hill.fails["Kings"] = "too narrow"
    stage(hill)
    got = hill.read()
    assert [p["name"] for p in got["parks"]] == [park_invent.NAME] and got["without"][0]["name"] == "Kings"
    assert "None of the resort's own parks takes a lineup" in got["note"] and "has no such park" not in got["note"]
    assert stage(hill) == ["[parks] skip: inputs unchanged"]
    hill.parks["Alley"], hill.fails["Alley"] = (2, "placed"), "too narrow"
    stage(hill)
    assert len(calls) == 1 and hill.read()["parks"] == got["parks"] and len(hill.read()["without"]) == 2
    hill.fails.clear()
    hill.parks["Bowl"] = (3, "placed")
    stage(hill)                                                                 # one of its own takes one now
    assert park_invent.NAME not in [p["name"] for p in hill.read()["parks"]] and "invented" not in hill.read()["note"]


def test_a_pack_with_no_runs_file_has_nothing_to_make(hill):
    os.remove(os.path.join(hill.out, "features.json"))
    assert stage(hill) == ["[parks] skip: already on disk (adopted)"]
    stage(hill, "parks")
    assert not hill.file.exists() and not hill.laid
