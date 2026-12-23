"""FEAT-425: menu stills per engine. The TS game's stay at attract/'s root (TS packs unchanged); another engine's
are attract/<engine>/<shot>.jpg, listed in index.json engines.<engine>. Shots and ghost takes are shared."""
import json
import os
import shutil
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "ci"))
import attract_engines as A  # noqa: E402
import build_pack_ci as ci  # noqa: E402
import build_resort as B  # noqa: E402
import gen_content as gc  # noqa: E402
import pack_content as P  # noqa: E402
import release_zip as rz  # noqa: E402
from test_build_resort import Fake, go, resort  # noqa: E402,F401  (the resort fixture)
from test_carry_attract import QUIET, Release, index_of, rendered, zip_of  # noqa: E402
from test_pack_report import make_pack  # noqa: E402


def add_unity(pack, shot, build):
    """a Unity still of `shot` beside the TS one, as a Unity renderer would leave it"""
    d = pack / "attract" / "unity"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{shot}.jpg").write_bytes(b"\xff\xd8 a unity still")
    idx = index_of(pack)
    idx["engines"] = {"unity": {"stills": [shot], "looks": {shot: {"code": "u1", "pack": build}}}}
    (pack / "attract" / "index.json").write_text(json.dumps(idx, indent=2), encoding="utf-8")
    return idx


@pytest.fixture
def menu(tmp_path):
    """the demo pack with its generated menu rendered by both engines for this build"""
    pack = make_pack(tmp_path / "packs")
    _, shots = gc.generate(str(pack), **QUIET)
    build = json.load(open(pack / "meta.json"))["build"]
    rendered(pack, shots, build=build)
    add_unity(pack, shots[0]["id"], build)
    return pack, shots, build


def test_still_names_cover_every_layer(menu):
    pack, shots, _ = menu
    s = shots[0]["id"]
    assert [n for _, _, n in A.stills(index_of(pack))] == [s, f"unity/{s}"]
    assert A.still_path("att", f"unity/{s}") == os.path.join("att", "unity", f"{s}.jpg")


@pytest.mark.parametrize("index", [
    {"engines": {"ts": {"stills": ["a"]}}},              # ts is the root layer
    {"engines": {"godot": {"stills": ["a"]}}},           # not a game in contract/consumers.json
    {"engines": {"unity": ["a"]}},                       # a layer is an object
    {"engines": ["unity"]},
    {"engines": {"unity": {"stills": ["../meta"]}}},     # a path, not a shot id
    {"stills": ["../../meta"]},
    {"ghosts": ["../../meta.json"]},
])
def test_a_bad_layer_or_still_name_is_refused(index):
    with pytest.raises(ValueError):
        rz.attract_files(index)
    with pytest.raises(SystemExit):
        P.attract_files(index)


def test_new_shots_drop_every_engines_stills(menu):
    pack, shots, _ = menu
    gc.write_attract(str(pack), [dict(shots[0], id="elsewhere")], **QUIET)
    assert not (pack / "attract" / "unity").exists()
    assert not (pack / "attract" / f"{shots[0]['id']}.jpg").exists()
    assert "engines" not in index_of(pack)                    # a fresh index is the TS-only one it always was


def test_same_shots_keep_the_engine_layer_and_drop_a_missing_still(menu):
    pack, shots, _ = menu
    s = shots[0]["id"]
    gc.generate(str(pack), **QUIET)                                    # the same cameras
    assert index_of(pack)["engines"]["unity"]["stills"] == [s]
    (pack / "attract" / "unity" / f"{s}.jpg").unlink()
    gc.generate(str(pack), **QUIET)
    idx = index_of(pack)
    assert idx["engines"]["unity"] == {"stills": [], "looks": {}}
    assert idx["stills"] == [s] and (pack / "attract" / f"{s}.jpg").exists()     # the TS still is not touched


def test_only_the_stale_engines_still_goes_with_the_same_shot_id(menu):
    pack, shots, build = menu
    s = shots[0]["id"]
    idx = index_of(pack)
    idx["engines"]["unity"]["looks"][s]["pack"] = "another-build"
    (pack / "attract" / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    assert gc.stale_stills(str(pack)) == [f"unity/{s}"]
    assert "still dropped" in ci.settle_stills(str(pack), {"content": "0000000000000000"})
    idx = index_of(pack)
    assert idx["engines"]["unity"] == {"stills": [], "looks": {}}
    assert not (pack / "attract" / "unity" / f"{s}.jpg").exists()
    assert idx["stills"] == [s] and idx["looks"][s]["pack"] == build and (pack / "attract" / f"{s}.jpg").exists()


def test_carry_brings_the_engine_layer(menu, tmp_path, monkeypatch):
    pack, shots, _ = menu
    s = shots[0]["id"]
    srv = Release(zip_of(pack))
    monkeypatch.setattr(rz.urllib.request, "urlopen", srv)
    fresh = tmp_path / "fresh"
    got = rz.carry_attract("https://x/demo.zip", len(srv.data), str(fresh), **QUIET)
    assert got["carried"] and got["stills"] == [s, f"unity/{s}"]
    assert (fresh / "attract" / "unity" / f"{s}.jpg").read_bytes() == b"\xff\xd8 a unity still"
    assert index_of(fresh) == index_of(pack)


def test_carry_refuses_a_listed_engine_still_the_zip_lacks(menu, tmp_path, monkeypatch):
    pack, shots, _ = menu
    shutil.rmtree(pack / "attract" / "unity")
    srv = Release(zip_of(pack))
    monkeypatch.setattr(rz.urllib.request, "urlopen", srv)
    with pytest.raises(OSError, match=f"unity/{shots[0]['id']}.jpg"):
        rz.carry_attract("https://x/demo.zip", len(srv.data), str(tmp_path / "fresh"), **QUIET)
    assert not (tmp_path / "fresh" / "attract").exists()


def hand_menu(resorts):
    d = os.path.join(resorts, "demo", "attract")
    os.makedirs(os.path.join(d, "unity"))
    for f, b in (("a.jpg", b"ts"), ("unity/a.jpg", b"unity"), ("take-1.json", b"[]"), ("shots.json", b"[]")):
        open(os.path.join(d, *f.split("/")), "wb").write(b)
    json.dump({"shots": True, "stills": ["a"], "ghosts": ["take-1.json"], "looks": {"a": {"pack": "b1"}},
               "engines": {"unity": {"stills": ["a"], "looks": {"a": {"pack": "b1"}}}}},
              open(os.path.join(d, "index.json"), "w"))
    return d


def test_a_hand_menu_copies_its_engine_layer(tmp_path):
    resorts, pack = str(tmp_path / "resorts"), tmp_path / "packs" / "demo"
    d = hand_menu(resorts)
    pack.mkdir(parents=True)
    json.dump({"slug": "demo", "build": "b1"}, open(pack / "meta.json", "w"))
    assert P.apply(str(pack), resorts=resorts, log=lambda s: None)["attract"] == 4
    assert (pack / "attract" / "unity" / "a.jpg").read_bytes() == b"unity"
    assert (pack / "attract" / "a.jpg").read_bytes() == b"ts"
    os.remove(os.path.join(d, "unity", "a.jpg"))
    with pytest.raises(SystemExit, match="unity/a.jpg"):
        P.apply(str(pack), resorts=resorts, log=lambda s: None)


def with_game(monkeypatch, tmp_path):
    game = tmp_path / "game"
    monkeypatch.setattr(B, "game_tool", lambda rel: str(game / rel))
    monkeypatch.setattr(B.paths, "game_repo", lambda *a, **k: str(game))


def test_the_stage_renders_ts_and_says_why_unity_is_skipped(resort, monkeypatch, tmp_path, capsys):  # noqa: F811
    with_game(monkeypatch, tmp_path)
    f = Fake(resort)
    go(resort, f)
    assert f.calls[-7:-2] == ["build_pack.py", "published.py", "gen_content.py", "vite", "auto_attract.mjs"]
    out = capsys.readouterr().out
    assert "  ts: " in out
    assert "  unity: skipped: no unity/Assets/Game/Editor/StillCapture.cs in a Unity checkout at " in out


def test_an_engine_that_gains_a_tool_gets_its_stills(resort, monkeypatch, tmp_path):  # noqa: F811
    with_game(monkeypatch, tmp_path)
    go(resort, Fake(resort))
    assert B.attract_present(resort)                   # TS rendered: done while TS is the only engine with a tool
    renders = []
    stub = (lambda: ("unity-tool", None), lambda r, ctx, tool: renders.append(tool))
    monkeypatch.setitem(B.ATTRACT_TOOLS, "unity", stub)
    assert not B.attract_present(resort)               # the Unity layer has no still yet: the stage runs again
    idx = B.attract_index(resort)
    idx["engines"] = {"unity": {"stills": ["a"], "looks": {}}}
    json.dump(idx, open(os.path.join(resort.out, "attract", "index.json"), "w"))
    assert B.attract_present(resort)
