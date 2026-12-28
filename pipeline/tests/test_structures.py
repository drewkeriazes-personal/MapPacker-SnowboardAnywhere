"""FEAT-884: resorts/<slug>/structures.json into the pack: the buildings and patios no data source outlines."""
import json
import os
import re
import sys

import numpy as np
import pytest
import shapely

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build_resort as B  # noqa: E402
import pack_content as P  # noqa: E402
import packwriter  # noqa: E402
import structures as S  # noqa: E402

HUT = {"id": "grill", "name": "The Grill", "kind": "kiosk", "points": [[40, 40], [44, 40], [44, 43], [40, 43]], "height": 3.2,
       "roofHeight": 3.9, "source": "lidar", "note": "for people"}
PATIO = {"id": "deck", "name": "The Deck", "points": [[44, 38], [54, 38], [54, 46], [44, 46]], "z": 105.5, "source": "lidar"}
LODGE = {"name": "Lodge", "points": [[10, 40], [30, 40], [30, 60], [10, 60]], "zBase": 101.0, "zMax": 103.0, "height": 5.5,
         "heightDefault": True, "kind": "yes"}


def quiet(_):
    pass


@pytest.fixture
def env(tmp_path):
    """a pack on a slope (1 m up per 10 m east) with a lodge, a run and a lift well clear of the hut"""
    resorts, pack = tmp_path / "resorts", str(tmp_path / "packs" / "demo")
    (resorts / "demo").mkdir(parents=True)
    os.makedirs(pack)
    dem = np.tile(100 + (np.arange(100) + 0.5) / 10, (100, 1)).astype(np.float32)
    meta = {"slug": "demo", "formatVersion": 1, "build": "b1",
            "terrain": {"fine": packwriter.write_height_set(pack, "fine", dem, 1.0, 0.0, 0.0)}}
    packwriter.write_meta(pack, meta, stamp=False)
    packwriter.write_features(pack, {"runs": [{"name": "Wow", "osmId": 1, "points": [[0, 10, 100], [90, 10, 109]]}], "buildings": [LODGE],
                                     "lifts": [{"name": "Four", "stations": [[70, 90, 107], [70, 60, 107]]}], "terminals": []})
    return str(resorts), pack


def write(resorts, **doc):
    with open(os.path.join(resorts, "demo", "structures.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f)


def apply(env):
    resorts, pack = env
    P.apply(pack, resorts=resorts, log=quiet)
    return features(pack)


def features(pack):
    with open(os.path.join(pack, "features.json"), encoding="utf-8") as f:
        return json.load(f)


def raw(pack):
    with open(os.path.join(pack, "features.json"), "rb") as f:
        return f.read()


def test_the_hut_and_the_patio_stand_on_the_packs_own_ground(env):
    write(env[0], buildings=[HUT], patios=[PATIO])
    f = apply(env)
    assert f["buildings"][0] == LODGE
    hut, patio = f["buildings"][1], f["patios"][0]
    assert (hut["zBase"], hut["zMax"]) == (pytest.approx(104.0, abs=0.1), pytest.approx(104.4, abs=0.1))
    assert hut["estimated"] and patio["estimated"] and not hut["heightDefault"] and "note" not in hut
    assert (hut["roofHeight"], patio["z"], patio["source"]) == (3.9, 105.5, "lidar")


def test_a_resort_without_the_file_keeps_its_features_byte_for_byte(env):
    before = raw(env[1])
    apply(env)
    assert raw(env[1]) == before


def test_twice_is_the_same_and_dropping_the_file_takes_them_out(env):
    before = features(env[1])
    write(env[0], buildings=[HUT], patios=[PATIO])
    apply(env)
    once = raw(env[1])
    apply(env)
    assert raw(env[1]) == once
    os.remove(os.path.join(env[0], "demo", "structures.json"))
    assert apply(env) == before


@pytest.mark.parametrize("doc, says", [
    ({"patio": [PATIO]}, "patio is not one of"),
    ({"buildings": [{k: v for k, v in HUT.items() if k != "source"}]}, "grill in buildings has no source"),
    ({"buildings": [{k: v for k, v in HUT.items() if k != "height"}]}, "grill in buildings has no height"),
    ({"patios": [{**PATIO, "points": [[1, 1], [2, 2]]}]}, "deck are not an outline"),
    ({"patios": [{**PATIO, "points": [[500, 40], [510, 40], [510, 50]]}]}, "deck is off the pack's ground"),
    ({"patios": [{**PATIO, "points": [[44, 15], [54, 15], [54, 20]]}]}, "5.0 m from the run Wow"),
    ({"patios": [{**PATIO, "points": [[44, 50], [66, 50], [66, 58]]}]}, "from the lift Four"),
])
def test_a_bad_file_stops_and_says_which(env, doc, says):
    write(env[0], **doc)
    with pytest.raises(SystemExit, match=re.escape(says)):
        apply(env)


def test_an_area_runs_outline_is_not_a_line_to_keep_clear_of(env):
    f = features(env[1])
    f["runs"][0].update(area=True, points=[[0, 0, 100], [90, 0, 109], [90, 39, 109], [0, 39, 100]])
    packwriter.write_features(env[1], f)
    write(env[0], patios=[PATIO])
    assert len(apply(env)["patios"]) == 1


@pytest.mark.parametrize("where", ["buildings", "terminals"])
def test_a_hut_osm_outlines_by_now_is_left_out(env, where):
    f = features(env[1])
    mapped = {**LODGE, "points": [[41, 41], [45, 41], [45, 44]]}
    f[where].append(mapped if where == "buildings" else {"footprint": mapped})
    packwriter.write_features(env[1], f)
    write(env[0], buildings=[HUT])
    said = []
    P.apply(env[1], resorts=env[0], log=said.append)
    assert "grill" not in json.dumps(features(env[1]))
    assert any("grill is left out" in s for s in said)


def test_publish_refuses_a_pack_without_its_resorts_structures(env):
    resorts, pack = env
    write(resorts, patios=[PATIO])
    with open(os.path.join(pack, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    assert "structures.json" in P.missing(meta, resorts=resorts, pack_dir=pack)
    apply(env)
    assert P.missing(meta, resorts=resorts, pack_dir=pack) is None


def test_a_pack_without_features_is_left_alone(env):
    os.remove(os.path.join(env[1], "features.json"))
    write(env[0], patios=[PATIO])
    P.apply(env[1], resorts=env[0], log=quiet)
    assert not os.path.exists(os.path.join(env[1], "features.json"))


def test_vails_patio_leaves_the_way_off_mountaintop_express_clear():
    """the games set a rider down at (-806.75, 562.69) and push them off due west (LiftRide.unloadSpot, worked out on Vail
    v21 with the hut and the patio there)"""
    doc = S.read("vail")
    ride_off = shapely.LineString([(-806.75, 562.69), (-816.69, 563.80)])
    for s in doc["buildings"] + doc["patios"]:
        assert ride_off.distance(shapely.Polygon(s["points"])) > 2, s["id"]


def test_the_file_and_the_code_run_the_content_stage_again_and_no_build(env, monkeypatch):
    with open(os.path.join(env[0], "demo", "demo.json"), "w", encoding="utf-8") as f:
        json.dump({"slug": "demo"}, f)
    r = B.Resort("demo", env[0], env[1], env[0], env[0])
    before, real = B.content_inputs(r), B.file_sha
    write(env[0], patios=[PATIO])
    with_file = B.content_inputs(r)
    monkeypatch.setattr(B, "file_sha", lambda p: "other" if p.endswith("structures.py") else real(p))
    assert len({before, with_file, B.content_inputs(r)}) == 3
    assert "pipeline/structures.py" in B.NOT_BUILD


@pytest.mark.game
def test_a_current_game_reads_a_pack_with_keys_it_does_not_know(unity_file, game_file):
    with open(unity_file("unity", "Packages", "com.snowboardanywhere.pack", "Runtime", "PackJson.cs"), encoding="utf-8") as f:
        assert "MissingMemberHandling" not in f.read()      # Newtonsoft ignores an unknown key unless told not to
    with open(game_file("game", "src", "pack", "Pack.ts"), encoding="utf-8") as f:
        assert re.search(r"features\.json`\)\)\.json\(\)", f.read())      # parsed whole, no schema
