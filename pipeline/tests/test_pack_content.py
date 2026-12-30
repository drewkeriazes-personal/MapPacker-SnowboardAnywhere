"""FEAT-243: pack_content.py copies a resort's hand content into its pack and resolves the start."""
import json
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pack_content as P  # noqa: E402
from canopy_spots import run_half_width  # noqa: E402

GATEWAY = {"id": "back-bowls-gateway", "kind": "gateway", "name": "The Legendary Back Bowls", "x": -718.0, "y": 495.9,
           "heading": 162, "span": 7.1, "clearance": 3.55, "text": "THE LEGENDARY BACK BOWLS", "source": "photo",
           "start": True, "note": "a code comment"}
RUN_START = {"x": 10.0, "y": 20.0, "heading": 1.0, "run": "Riva Ridge"}


def _load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _dump(p, v):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(v, f)


@pytest.fixture
def env(tmp_path):
    resorts, pack = tmp_path / "resorts", tmp_path / "packs" / "demo"
    (resorts / "demo").mkdir(parents=True)
    _dump(str(pack / "meta.json"), {"slug": "demo", "formatVersion": 1, "build": "b1", "start": dict(RUN_START)})
    return str(resorts), str(pack)


def meta(pack):
    return _load(os.path.join(pack, "meta.json"))


def test_landmark_start_beats_placed_and_run(env):
    resorts, pack = env
    _dump(os.path.join(resorts, "demo", "landmarks.json"), [GATEWAY])
    _dump(os.path.join(resorts, "demo", "start.json"), {"x": 1, "y": 2, "heading": 140, "label": "placed"})
    out = P.apply(pack, resorts=resorts, log=lambda s: None)
    m = meta(pack)
    h = math.radians(162)
    assert out["start"] == "landmark" and out["landmarks"] == 1
    assert m["start"]["x"] == pytest.approx(-718.0 - math.sin(h) * 15, abs=0.01)
    assert m["start"]["y"] == pytest.approx(495.9 - math.cos(h) * 15, abs=0.01)
    assert m["start"]["heading"] == pytest.approx(h)
    assert m["start"]["label"] == "Starts at The Legendary Back Bowls" and m["start"]["source"] == "landmark"
    assert "run" not in m["start"]
    assert m["baseStart"] == RUN_START
    assert m["landmarks"][0]["id"] == "back-bowls-gateway" and "note" not in m["landmarks"][0]
    assert m["build"] == "b1" and m["formatVersion"] == 1       # no new stamp, no format change


def test_placed_start_in_degrees(env):
    resorts, pack = env
    _dump(os.path.join(resorts, "demo", "start.json"),
          {"x": -1688, "y": -244, "heading": 140, "label": "Starts at the top of Imperial Bowl", "note": "n"})
    assert P.apply(pack, resorts=resorts, log=lambda s: None)["start"] == "placed"
    s = meta(pack)["start"]
    assert (s["x"], s["y"]) == (-1688, -244) and s["heading"] == pytest.approx(math.radians(140))
    assert s["label"] == "Starts at the top of Imperial Bowl" and s["source"] == "placed"
    assert "landmarks" not in meta(pack)


def test_run_start_kept_without_content(env):
    resorts, pack = env
    assert P.apply(pack, resorts=resorts, log=lambda s: None) == {"slug": "demo", "landmarks": 0, "start": "build", "attract": 0,
                                                                  "parks": 0, "pipes": 0}
    m = meta(pack)
    assert m["start"] == RUN_START and "baseStart" not in m and "landmarks" not in m and "attract" not in m


def test_dropping_the_landmark_gives_the_build_start_back(env):
    resorts, pack = env
    lp = os.path.join(resorts, "demo", "landmarks.json")
    _dump(lp, [GATEWAY])
    P.apply(pack, resorts=resorts, log=lambda s: None)
    P.apply(pack, resorts=resorts, log=lambda s: None)          # twice: still resolved from the build's start
    assert meta(pack)["baseStart"] == RUN_START
    os.remove(lp)
    P.apply(pack, resorts=resorts, log=lambda s: None)
    m = meta(pack)
    assert m["start"] == RUN_START and "baseStart" not in m and "landmarks" not in m


def test_twice_is_the_same(env):
    resorts, pack = env
    _dump(os.path.join(resorts, "demo", "landmarks.json"), [GATEWAY])
    P.apply(pack, resorts=resorts, log=lambda s: None)
    once = open(os.path.join(pack, "meta.json")).read()
    P.apply(pack, resorts=resorts, log=lambda s: None)
    assert open(os.path.join(pack, "meta.json")).read() == once


def _hand_menu(resorts, extra=()):
    d = os.path.join(resorts, "demo", "attract")
    for f in ("take-1.json", "shots.json", "extra.json") + tuple(extra):
        _dump(os.path.join(d, f), [])
    with open(os.path.join(d, "a.jpg"), "wb") as f:
        f.write(b"\xff\xd8")
    _dump(os.path.join(d, "index.json"), {"shots": True, "stills": ["a"], "ghosts": ["take-1.json"],
                                          "looks": {"a": {"code": "c", "pack": "b1"}}})
    return d


def test_copies_only_listed_files_and_clears_a_generated_menu(env):
    resorts, pack = env
    _hand_menu(resorts)
    _dump(os.path.join(pack, "attract", "index.json"), {"shots": True, "generated": True})
    _dump(os.path.join(pack, "attract", "old.json"), [])
    assert P.apply(pack, resorts=resorts, log=lambda s: None)["attract"] == 3
    assert sorted(os.listdir(os.path.join(pack, "attract"))) == ["a.jpg", "index.json", "shots.json", "take-1.json"]
    idx = _load(os.path.join(pack, "attract", "index.json"))
    assert idx["hand"] is True and "generated" not in idx and idx["looks"]["a"]["pack"] == "b1"
    assert meta(pack)["attract"] == {"generated": False}


def test_missing_listed_file_stops(env):
    resorts, pack = env
    d = _hand_menu(resorts)
    os.remove(os.path.join(d, "take-1.json"))
    with pytest.raises(SystemExit, match="take-1.json"):
        P.apply(pack, resorts=resorts, log=lambda s: None)


def test_a_hand_menu_taken_out_of_the_resort_leaves_the_pack(env):
    resorts, pack = env
    d = _hand_menu(resorts)
    P.apply(pack, resorts=resorts, log=lambda s: None)
    for f in os.listdir(d):
        os.remove(os.path.join(d, f))
    P.apply(pack, resorts=resorts, log=lambda s: None)
    assert not os.path.exists(os.path.join(pack, "attract")) and "attract" not in meta(pack)


def test_a_generated_menu_stays_without_a_hand_one(env):
    resorts, pack = env
    _dump(os.path.join(pack, "attract", "index.json"), {"shots": True, "generated": True})
    m = meta(pack)
    m["attract"] = {"generated": True}
    _dump(os.path.join(pack, "meta.json"), m)
    P.apply(pack, resorts=resorts, log=lambda s: None)
    assert _load(os.path.join(pack, "attract", "index.json"))["generated"] is True
    assert meta(pack)["attract"] == {"generated": True}


def test_the_real_vail_and_breckenridge_content_applies(tmp_path):
    for slug in ("vail", "breckenridge"):
        pack = tmp_path / "packs" / slug
        _dump(str(pack / "meta.json"), {"slug": slug, "build": "b", "start": dict(RUN_START)})
        out = P.apply(str(pack), log=lambda s: None)
        assert out["start"] == {"vail": "landmark", "breckenridge": "placed"}[slug]


# BUG-132: a hand start off every run is called out when the content goes in, not first at the report's line 10
RIDGE = {"name": "Ridge", "difficulty": "expert", "points": [[0, 0, 100], [100, 0, 90]]}


def _features(pack, runs):
    _dump(os.path.join(pack, "features.json"), {"runs": runs, "lifts": []})


def test_a_hand_start_off_every_run_is_called_out(env):
    resorts, pack = env
    _features(pack, [RIDGE])
    _dump(os.path.join(resorts, "demo", "start.json"), {"x": 50, "y": 40, "heading": 90})
    said = []
    out = P.apply(pack, resorts=resorts, log=said.append)
    half = run_half_width(RIDGE)
    assert out["startOffRun"] == pytest.approx(40 - half, abs=0.1)
    assert any("off the nearest run (Ridge)" in s and "start.json" in s for s in said)
    assert meta(pack)["start"]["x"] == 50      # reported, not moved: where a hand start goes is a person's call


def test_a_hand_start_on_a_run_says_nothing(env):
    resorts, pack = env
    _features(pack, [RIDGE])
    _dump(os.path.join(resorts, "demo", "start.json"), {"x": 50, "y": 2, "heading": 90})
    said = []
    out = P.apply(pack, resorts=resorts, log=said.append)
    assert "startOffRun" not in out and not any("off the nearest run" in s for s in said)


def test_a_build_start_is_not_checked_here(env):
    resorts, pack = env
    _features(pack, [RIDGE])                     # RUN_START is far off it: gen_content.py and line 10 own that one
    assert "startOffRun" not in P.apply(pack, resorts=resorts, log=lambda s: None)



def test_missing_names_a_pack_without_the_resorts_landmarks(env):
    """BUG-156: a hand rebuild that skipped this step lost Vail's gateway and its start; publish_pack.py refuses it"""
    resorts, pack = env
    _dump(os.path.join(resorts, "demo", "landmarks.json"), [GATEWAY])
    why = P.missing(meta(pack), resorts=resorts)
    assert why and "meta.landmarks (0)" in why and "landmarks.json (1)" in why
    P.apply(pack, resorts=resorts, log=lambda s: None)
    assert P.missing(meta(pack), resorts=resorts) is None


def test_missing_names_a_pack_that_lost_the_landmark_start(env):
    resorts, pack = env
    _dump(os.path.join(resorts, "demo", "landmarks.json"), [GATEWAY])
    m = meta(pack)
    m["landmarks"] = P.read_landmarks("demo", resorts)          # the landmarks, but the generated start
    m["start"]["source"] = "generated"
    assert P.missing(m, resorts=resorts) == "demo's start is generated, resorts/demo/ places one (landmark)"


def test_missing_names_landmarks_the_resort_no_longer_has(env):
    resorts, pack = env
    m = meta(pack)
    assert P.missing(m, resorts=resorts) is None                 # no hand content either side
    m["landmarks"] = [GATEWAY]
    assert "has 1 landmarks, resorts/demo/ has none" in P.missing(m, resorts=resorts)


def test_missing_names_a_placed_start_the_pack_does_not_use(env):
    resorts, pack = env
    _dump(os.path.join(resorts, "demo", "start.json"), {"x": 1, "y": 2, "heading": 90})
    assert "(placed)" in P.missing(meta(pack), resorts=resorts)
    P.apply(pack, resorts=resorts, log=lambda s: None)
    assert P.missing(meta(pack), resorts=resorts) is None


def test_missing_names_a_pack_without_the_resorts_menu(env):
    """FEAT-605: Vail's takes live in resorts/vail/attract/; a pack published without them would lose the menu"""
    resorts, pack = env
    _hand_menu(resorts)
    assert "does not carry resorts/demo/attract/" in P.missing(meta(pack), resorts=resorts)
    P.apply(pack, resorts=resorts, log=lambda s: None)
    assert P.missing(meta(pack), resorts=resorts) is None


def test_line_17_reads_the_resorts_menu_first(env, tmp_path):
    from types import SimpleNamespace
    from pack_report import FAIL, PASS, Report
    resorts, pack = env
    _hand_menu(resorts)
    r = SimpleNamespace(pack=pack, slug="demo", resorts=resorts, meta=meta(pack), has_game=True, game=str(tmp_path))
    assert Report.check_menu(r) == (FAIL, "resorts/demo/attract/ is not in the pack (pipeline/pack_content.py)")
    P.apply(pack, resorts=resorts, log=lambda s: None)
    assert Report.check_menu(r) == (PASS, "hand-made, resorts/demo/attract/: 1 ghost takes in the pack, "
                                            "no Unity picture (a build on Drew's PC takes it)")


# BUG-319: a hand start names the run the menu's ghosts ride (`meta.start.run`)
def _run(name, pts, **kw):
    return {"name": name, "difficulty": "expert", "points": [[x, y, 200 - x / 10] for x, y in pts], **kw}


EAST = {"x": 50, "y": 2, "heading": 90}
AREA = [[-20, -60], [400, -60], [400, 60], [-20, 60]]


def _placed_run(env, runs, start=EAST):
    resorts, pack = env
    _features(pack, runs)
    _dump(os.path.join(resorts, "demo", "start.json"), start)
    P.apply(pack, resorts=resorts, log=lambda s: None)
    return meta(pack)["start"].get("run")


def test_a_placed_start_names_its_run_and_a_rerun_follows_it(env):
    runs = [_run("Ridge", [(0, 0), (300, 0)])]
    assert _placed_run(env, runs) == "Ridge"
    assert _placed_run(env, runs, {**EAST, "y": 80}) is None         # moved off every run: the old name goes
    os.remove(os.path.join(env[0], "demo", "start.json"))
    P.apply(env[1], resorts=env[0], log=lambda s: None)
    assert meta(env[1])["start"] == RUN_START


def test_a_landmark_start_names_its_run(env):
    resorts, pack = env
    _features(pack, [_run("Ridge", [(0, 0), (300, 0)])])
    _dump(os.path.join(resorts, "demo", "landmarks.json"), [{**GATEWAY, "x": 60, "y": 0, "heading": 90}])
    P.apply(pack, resorts=resorts, log=lambda s: None)
    assert meta(pack)["start"]["run"] == "Ridge"


@pytest.mark.parametrize("runs, want", [
    # an area run: the nearest line through it, not a nearer one outside it (both games' ghosts skip areas)
    ([_run("Bowl", AREA, area=True), _run("Far", [(0, -50), (300, -50)]), _run("In", [(0, 40), (300, 40)])], "In"),
    ([_run("Bowl", [[-20, -60], [400, -60], [400, 20], [-20, 20]], area=True), _run("Far", [(0, -50), (300, -50)]),
      _run("Outside", [(0, 30), (300, 30)])], "Far"),
    # in the area, but over RUN_NEAR_TOP_M away
    ([_run("Bowl", [[-20, -300], [400, -300], [400, 60], [-20, 60]], area=True), _run("Far", [(0, -200), (300, -200)])], None),
    # nearer, but nordic, or with no name
    ([_run("Loop", [(0, 2), (300, 2)], pisteType="nordic"), _run(None, [(0, 2), (300, 2)]), _run("Ridge", [(0, 0), (300, 0)])],
     "Ridge"),
    # one that ends at the start
    ([_run("Upper", [(-200, 2), (55, 2)]), _run("Ridge", [(0, 0), (300, 0)])], "Ridge"),
    # the games ride the way of that name nearest the start, so a longer way of it does not save it
    ([_run("Split", [(-200, 2), (55, 2)]), _run("Split", [(0, 0), (300, 0)])], None),
    # across the way the start faces
    ([_run("Catwalk", [(50, 0), (51, 300)]), _run("Ridge", [(0, -2), (300, -2)])], "Ridge"),
    ([_run("Catwalk", [(50, 0), (51, 300)])], None),
    # two fit: the one the start is deepest inside
    ([_run("Edge", [(0, -4), (300, -4)]), _run("Ridge", [(0, 1), (300, 1)])], "Ridge"),
])
def test_the_run_a_hand_start_names(env, runs, want):
    assert _placed_run(env, runs) == want


def test_lights_go_in_with_or_without_a_park_and_come_out_when_no_source_says_so(env, monkeypatch):
    resorts, pack = env
    features = os.path.join(pack, "features.json")
    _dump(features, {"runs": [], "lifts": []})
    lit = {"sources": ["a page"], "runs": [1], "poles": []}
    monkeypatch.setattr(P.park_lights, "lights", lambda *a: lit)
    P.apply_parks(pack, "demo", resorts, meta(pack), log=lambda s: None)
    assert _load(features)["lights"] == lit and "parks" not in _load(features)
    assert P.missing(meta(pack), "demo", resorts, pack) is None
    monkeypatch.setattr(P.park_lights, "lights", lambda *a: None)
    assert "lights are not what" in P.missing(meta(pack), "demo", resorts, pack)
    P.apply_parks(pack, "demo", resorts, meta(pack), log=lambda s: None)
    assert "lights" not in _load(features)
