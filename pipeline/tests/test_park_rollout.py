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
import paths  # noqa: E402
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


def edit(r, change):
    path = os.path.join(r.out, "features.json")
    with open(path) as f:
        feats = json.load(f)
    change({run["osmId"]: run for run in feats["runs"]})
    with open(path, "w") as f:
        json.dump(feats, f)


def ways(monkeypatch, *found):
    monkeypatch.setattr(park_find, "find", lambda *a: ([park_find.Found(**{"kind": "park", "outcome": "placed", **f}) for f in found], []))


def why(r):
    return {w["name"]: w["why"] for w in r.read().get("without", [])}


@pytest.mark.parametrize("style, says", [("natural", "logs and snow shapes"), ("pipe", "none is made up")])
def test_a_natural_park_or_a_halfpipe_gets_none_of_our_features_and_loses_those_it_had(hill, monkeypatch, style, says):
    stage(hill)
    ways(monkeypatch, {"name": "Kings", "runs": (1,), "style": (style, "a guide says so")}, {"name": "Queens", "runs": (2,)})
    off = []
    monkeypatch.setattr(park_invent, "invent", lambda *a: off.append(a[-1]) or ([], "no run"))
    hill.laid.clear()
    assert stage(hill)[0] == "[parks] run: output missing"
    assert hill.names() == ["Queens"] and says in why(hill)["Kings"] and "a guide says so" in why(hill)["Kings"]
    assert [p["name"] for p in hill.read()["parks"]] == ["Queens"] and G.done(hill.out, "demo", hill.resorts)
    ways(monkeypatch, {"name": "Kings", "runs": (1,), "style": (style, "a guide says so")})
    os.remove(paths.parks_path("demo", hill.resorts))                           # no earlier lineup to fall back on
    stage(hill, "parks")
    assert off == [{1}]                                                         # and nothing is invented on it


def test_a_park_is_laid_on_the_part_of_its_run_a_source_names(hill, monkeypatch):
    ways(monkeypatch, {"name": "Kings", "runs": (1,), "parts": ((1, 100, 350),)})
    got = []
    monkeypatch.setattr(G, "lay", lambda pack_dir, feats, meta, park, run, level, blocked, **more: got.append(run) or ([(entry(park, run), None)], None))
    stage(hill)
    assert [q[:2] for q in got[0]["points"]] == [[300, 100], [300, 350]] and hill.read()["parks"][0]["line"][0][:2] == [300, 100]


def test_a_mapped_scrap_is_no_park(hill, monkeypatch):
    edit(hill, lambda runs: runs[2].update(points=[[600, 0, 1000], [600, 79, 990]]))
    ways(monkeypatch, {"name": "Kings", "runs": (1, 2)})
    stage(hill)
    assert hill.names() == ["Kings Run 1"] and why(hill) == {"Kings Run 2": "79 m long, too short for a park"}


def test_an_outline_round_a_parks_own_trails_is_not_laid_too_and_a_second_run_beside_the_first_is(hill, monkeypatch):
    """Tremblant's areas; and Groove Park 1 and 2 at Heavenly, which share 0.29 of the ground"""
    ring = [[270, 0, 1000], [330, 0, 1000], [330, 500, 940], [270, 500, 940], [270, 0, 1000]]
    edit(hill, lambda runs: (runs[3].update(area=True, points=ring), runs[2].update(points=[[327, 0, 1000], [327, 500, 940]])))
    ways(monkeypatch, {"name": "Kings", "runs": (1, 2, 3)})
    stage(hill)
    assert hill.names() == ["Kings Run 1", "Kings Run 2"] and why(hill) == {"Kings Run 3": "the same ground as the rest of the park"}


def test_a_way_on_a_park_already_laid_is_not_laid_again(hill, monkeypatch):
    edit(hill, lambda runs: runs[2].update(points=[[310, 0, 1000], [310, 300, 960]]))
    ways(monkeypatch, {"name": "Kings", "runs": (1,)}, {"name": "Queens", "runs": (2,)})
    stage(hill)
    assert hill.names() == ["Kings"] and why(hill) == {"Queens": "the same ground as a park already laid"}


def test_a_park_that_fails_only_in_its_whole_line_is_made_again(hill, monkeypatch):
    stage(hill)
    hill.write(moved(hill.read(), "Kings", 70))
    monkeypatch.setattr(park_check, "ride", lambda pack_dir, block: [
        [["too fast" if f["at"] == 70 else None for f in ln["features"]] for ln in p["lines"]] for p in block["parks"]])
    assert stage(hill)[0] == "[parks] run: output missing" and hill.names() == ["Kings", "Kings"]


def test_a_refit_makes_only_the_parks_it_is_told_and_keeps_one_that_stands_when_no_new_one_fits(hill):
    hill.parks = {"Kings": (1, "placed"), "Queens": (2, "placed"), "Alley": (3, "placed")}
    stage(hill)
    hill.write(moved(moved(moved(hill.read(), "Kings", 70), "Queens", 70), "Alley", 80))
    hill.fails.update(Queens="too narrow", Alley="too narrow")
    hill.whole = lambda f: {"ok": f["at"] != 80}
    hill.laid.clear()
    assert G.make(hill.out, "demo", hill.resorts, log=lambda s: None, again=["Queens", "Alley"])
    at = {p["name"]: p["lines"][0]["features"][0]["at"] for p in hill.read()["parks"]}
    assert hill.names() == ["Queens", "Alley"] and at == {"Kings": 70, "Queens": 70} and why(hill) == {"Alley": "too narrow"}


def test_a_refit_of_an_invented_park_stays_on_its_run(hill, monkeypatch):
    hill.parks, asked = {}, []
    with open(os.path.join(hill.out, "features.json")) as f:
        run = json.load(f)["runs"][3]
    monkeypatch.setattr(park_invent, "invent", lambda *a: asked.append(a[3].get("inventOn")) or ([entry(OURS, run)], None))
    stage(hill)
    assert G.make(hill.out, "demo", hill.resorts, log=lambda s: None, again=[park_invent.NAME])
    assert asked[0] is None and asked[1]["run"] == 4
    monkeypatch.setattr(park_invent, "invent", lambda *a: ([], "nothing fits"))
    G.make(hill.out, "demo", hill.resorts, log=lambda s: None, again=[park_invent.NAME])
    assert [p["name"] for p in hill.read()["parks"]] == [park_invent.NAME] and "none" not in hill.read()


# ------------------------------------------------------------------------------------------------ the one refit (park_stage.py)

@pytest.fixture
def grooms(hill, monkeypatch):
    """a build that stamps the pack anew each time its inputs change, the parks' ground among them; `hill.built` counts them"""
    hill.built = []

    def key(r):
        with open(r.file) if r.file.exists() else open(os.devnull) as f:
            return json.dumps(parks.build_key(json.loads(f.read() or "{}")))

    def run(r, ctx):
        hill.built.append(key(r))
        with open(os.path.join(r.out, "meta.json"), "w") as f:
            json.dump({"slug": "demo", "build": f"20261229T02042{len(hill.built)}Z-5dc952"}, f)
    monkeypatch.setitem(B.STAGE_FN, "build", (key, lambda r: bool(hill.built), run))
    monkeypatch.setitem(B.ADOPT, "build", lambda r: False)
    monkeypatch.setitem(B.STAGE_FN, "published", (lambda r: "same", lambda r: True, lambda r, ctx: None))
    monkeypatch.setattr(B, "built_before_move", lambda *a: False)
    hill.go = lambda first="build", *force: B.build(hill, B.Context(force=force), first, "parks", out=lambda s: None)
    return hill


def test_a_first_lineup_is_fitted_once_more_on_the_ground_it_groomed_and_no_more(grooms):
    grooms.go()
    assert len(grooms.built) == 2 and grooms.names() == ["Kings", "Kings"]
    grooms.go()
    assert len(grooms.built) == 2 and grooms.names() == ["Kings", "Kings"]
    grooms.parks["Queens"] = (2, "placed")
    grooms.laid.clear()
    grooms.go()
    assert len(grooms.built) == 3 and grooms.names() == ["Queens", "Queens"]    # never the park that was there


def test_a_refit_that_moves_the_ground_again_is_the_last(grooms, monkeypatch):
    lay = G.lay

    def wider(*a, **k):
        made, why = lay(*a, **k)
        return [({**p, "width": 40 + 2 * len(grooms.laid)}, g) for p, g in made], why
    monkeypatch.setattr(G, "lay", wider)
    grooms.go()
    assert len(grooms.built) == 2 and grooms.names() == ["Kings", "Kings"]
    grooms.go()
    assert len(grooms.built) == 3 and grooms.names() == ["Kings", "Kings"]


def test_a_run_that_starts_after_the_build_leaves_the_refit_to_the_next(grooms):
    grooms.go()
    grooms.parks["Queens"] = (2, "placed")
    grooms.laid.clear()
    grooms.go("parks")
    assert len(grooms.built) == 2 and grooms.names() == ["Queens"]
    grooms.go("parks")
    assert grooms.names() == ["Queens"]
    grooms.go()
    assert len(grooms.built) == 3 and grooms.names() == ["Queens", "Queens"]


def test_a_forced_stage_makes_every_park_again_once_and_refits_only_what_moved(grooms):
    grooms.go()
    grooms.laid.clear()
    grooms.go("build", "parks")
    assert len(grooms.built) == 2 and grooms.names() == ["Kings"]


def test_a_check_that_cannot_run_leaves_the_refit_for_later(grooms):
    grooms.go()
    grooms.parks["Queens"] = (2, "placed")
    grooms.go("parks")
    good, grooms.laid[:] = grooms.check, []

    def none(*a):
        raise park_check.Unavailable("dotnet: not found")
    grooms.check = none
    grooms.go()
    grooms.check = good
    grooms.go()
    assert grooms.names() == ["Queens"]


def test_a_pack_with_no_runs_file_has_nothing_to_make(hill):
    os.remove(os.path.join(hill.out, "features.json"))
    assert stage(hill) == ["[parks] skip: already on disk (adopted)"]
    stage(hill, "parks")
    assert not hill.file.exists() and not hill.laid
