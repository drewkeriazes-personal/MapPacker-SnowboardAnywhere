"""FEAT-838: the trees in the way of a generated park's lines leave the pack, through pack_content.py's content step."""
import copy
import json
import os
import shutil
import sys

import numpy as np
import pytest
import shapely
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build_resort as B  # noqa: E402
import pack_content as P  # noqa: E402
import park_trees  # noqa: E402
import stands  # noqa: E402

# a run 400 m due south from (101, 900): a line on its middle with a 40 m Large from y 800, and a box from y 700 to 690
LAYOUT = {"generated": True, "season": "2025-26", "sources": ["a test"], "parks": [
    {"name": "Demo Park", "osm": 1, "size": "large", "lines": [{"name": "Main", "features": [
        {"type": "jump", "size": "large", "at": 100, "offset": 0, "length": 40},
        {"type": "box", "kind": "flat", "length": 10, "at": 200, "offset": 0}]}]}]}
BLOCKING = [(104, 850), (98.5, 750), (102, 702), (108, 790), (102, 660)]             # run-in, gap, box, 7 m off the landing, run-out
STAYING = [(104, 890), (106, 850), (106, 740), (110, 790), (109, 700), (102, 640), (102, 600), (300, 300)]
MIXED = [*BLOCKING[:2], *STAYING[:3], *BLOCKING[2:], *STAYING[3:]]        # a file holds them in any order
CELL = 1000


def put(path, v):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(v, f)


def files(pack):
    return {os.path.relpath(os.path.join(d, n), pack): open(os.path.join(d, n), "rb").read()
            for d, _, ns in os.walk(pack) for n in ns}


@pytest.fixture
def env(tmp_path):
    resorts, pack = str(tmp_path / "resorts"), str(tmp_path / "packs" / "demo")
    put(f"{pack}/features.json", {"lifts": [], "runs": [{"name": "Demo Park", "difficulty": "intermediate", "osmId": 1,
                                                         "area": False, "points": [[101, 900, 1100], [101, 500, 1000]]}]})
    trees = np.array([(x, y, 1000.1, 12.3, 2, 0) for x, y in MIXED], "<f4")
    os.makedirs(f"{pack}/trees")
    trees.tofile(f"{pack}/trees/0_0.bin")
    trees[-1:].tofile(f"{pack}/trees/1_0.bin")
    p = np.full((250, 250), 0.6, np.float32)
    meta = {"slug": "demo", "formatVersion": 1, "build": "b1",
            "terrain": {"coarse": {"res": 1, "tileSize": 512, "minX": 0, "minY": 0, "tilesX": 1, "tilesY": 1}},      # no tile: height unknown
            "instances": {"cellSize": CELL, "minX": 0, "minY": 0, "cellsX": 2, "cellsY": 1, "treeCount": len(trees) + 1}}
    meta["stands"] = stands.write(pack, p, p * 20, np.full_like(p, 3), p + 1000, CELL, 0, 0, 1, 1, 990.0)
    put(f"{pack}/meta.json", meta)
    put(f"{resorts}/demo/parks.json", LAYOUT)
    return resorts, pack


def apply(env):
    P.apply(env[1], resorts=env[0], log=lambda s: None)
    with open(os.path.join(env[1], "meta.json"), encoding="utf-8") as f:
        return json.load(f)


def standing(pack, cell="0_0"):
    return [tuple(v) for v in np.fromfile(f"{pack}/trees/{cell}.bin", "<f4").reshape(-1, 6)[:, :2].tolist()]


def test_only_the_trees_in_a_lines_way_come_out(env):
    meta = apply(env)
    assert standing(env[1]) == [tuple(map(float, t)) for t in STAYING]
    assert meta["instances"]["treeCount"] == len(STAYING) + 1 and meta["instances"]["treeCells"] == ["0_0", "1_0"]
    assert meta["build"] == "b1"


def test_no_stem_can_grow_where_a_stand_cell_touches_a_line(env):
    def image():
        return np.array(Image.open(os.path.join(env[1], "stands", "0_0.png"))).astype(int)
    before, stems = image(), json.load(open(os.path.join(env[1], "meta.json")))["stands"]["stems"]
    meta, after = apply(env), image()
    row = lambda y: int((CELL - y) // 4)  # noqa: E731
    gone = lambda y: np.flatnonzero(after[row(y), :, 0] == 0).tolist()  # noqa: E731
    assert gone(750) == [24, 25, 26] and gone(780) == [23, 24, 25, 26, 27]        # touched, their middles in or out
    assert gone(660) == [24, 25, 26] and gone(640) == gone(910) == []              # below the run-out, above the run
    changed = before != after
    assert not changed[250:].any() and not changed[..., 1:].any()                 # height, species and ground stay
    assert stems - meta["stands"]["stems"] == round((before[..., 0] - after[..., 0]).sum() / 255) > 0


def test_a_cell_with_no_tree_left_has_no_file(env):
    np.array([(102, 750, 1000, 12, 2, 0)], "<f4").tofile(f"{env[1]}/trees/0_0.bin")
    meta = apply(env)
    assert not os.path.exists(f"{env[1]}/trees/0_0.bin") and meta["instances"]["treeCells"] == ["1_0"]


def test_a_second_run_changes_nothing(env):
    apply(env)
    before = files(env[1])
    apply(env)
    assert files(env[1]) == before


@pytest.mark.parametrize("then", ["a person's", "none", "moved"])
def test_a_changed_layout_gives_the_pack_a_clean_build_would(env, tmp_path, then):
    clean = str(tmp_path / "clean" / "demo")
    shutil.copytree(env[1], clean)
    np.array([(102, 750, 1000.1, 12.3, 2, 0)], "<f4").tofile(f"{env[1]}/trees/1_0.bin")     # a cell that empties
    shutil.copy(f"{env[1]}/trees/1_0.bin", f"{clean}/trees/1_0.bin")
    untouched = {k: v for k, v in files(clean).items() if k.startswith(("trees", "stands"))}
    assert "parkTrees" in apply(env) and not os.path.exists(f"{env[1]}/trees/1_0.bin")
    path, layout = f"{env[0]}/demo/parks.json", copy.deepcopy(LAYOUT)
    if then == "none":
        os.remove(path)
    else:
        if then == "moved":
            layout["parks"][0]["lines"][0]["features"].pop(0)
            layout["parks"][0]["lines"][0]["features"][0].update(at=250, offset=8)
        else:
            del layout["generated"]
        put(path, layout)
    apply(env)
    P.apply(clean, resorts=env[0], log=lambda s: None)
    assert files(env[1]) == files(clean)
    kept = {k: v for k, v in files(env[1]).items() if k.startswith(("trees", "stands"))}
    assert (kept == untouched) is (then != "moved")


def test_a_pack_with_no_crowns_or_no_stands_is_fine(env):
    pack = env[1]
    for n in ("0_0", "1_0"):
        os.remove(f"{pack}/trees/{n}.bin")
    assert apply(env)["stands"]["stems"] > 0
    meta = json.load(open(f"{pack}/meta.json"))
    del meta["stands"], meta["parkTrees"]
    put(f"{pack}/meta.json", meta)
    apply(env)


def test_publish_refuses_a_pack_with_a_tree_left_in_a_line(env):
    pack, meta = env[1], apply(env)
    assert P.missing(meta, resorts=env[0], pack_dir=pack) is None
    np.array([(102, 750, 1000, 12, 2, 0)], "<f4").tofile(f"{pack}/trees/0_0.bin")
    before = files(pack)
    assert "trees in the lines of its generated park" in P.missing(meta, resorts=env[0], pack_dir=pack)
    assert files(pack) == before                                                   # it only looks


def test_a_jump_with_no_length_says_how_to_get_one(env):
    old = copy.deepcopy(LAYOUT)
    del old["parks"][0]["lines"][0]["features"][0]["length"]
    put(f"{env[0]}/demo/parks.json", old)
    before = files(env[1])
    with pytest.raises(SystemExit, match="jump at 100 m has no length.*--force parks"):
        apply(env)
    assert {k: v for k, v in files(env[1]).items() if k != "features.json"} == {k: v for k, v in before.items() if k != "features.json"}


def test_a_change_to_the_cut_runs_the_content_stage_again(env, monkeypatch):
    put(f"{env[0]}/demo/demo.json", {"slug": "demo"})
    r = B.Resort("demo", env[0], env[1], env[0], env[0])
    before, real = B.content_inputs(r), B.file_sha
    monkeypatch.setattr(B, "file_sha", lambda p: "other" if p.endswith("park_trees.py") else real(p))
    assert B.content_inputs(r) != before


def test_a_tree_in_a_persons_line_is_named_and_stays(env):
    lay = copy.deepcopy(LAYOUT)
    del lay["generated"]
    del lay["parks"][0]["lines"][0]["features"][0]["length"]
    lay["pipes"] = [{"name": "Pipe", "park": "Demo Park", "line": [[300, 330], [300, 290]], "wall": 6.7, "width": 19}]
    path, before, said = f"{env[0]}/demo/parks.json", files(env[1]), []
    put(path, lay)
    P.apply(env[1], resorts=env[0], log=said.append)
    named = [s.split("in the way of ")[1] for s in said if "WARNING" in s]
    assert named == ["Demo Park, Main, the jump at 100 m", "Demo Park, Main, the box at 200 m", "Pipe"]
    assert {k: v for k, v in files(env[1]).items() if k.startswith(("trees", "stands"))} == {
        k: v for k, v in before.items() if k.startswith(("trees", "stands"))}


def test_a_generated_park_with_a_line_of_its_own_is_cut_along_it():
    lay = copy.deepcopy(LAYOUT)
    lay["parks"][0]["line"] = [[501, 900, 1100], [501, 500, 1000]]
    ground = park_trees.lanes({"runs": [{"osmId": 1, "points": [[101, 900, 1100], [101, 500, 1000]]}]}, lay, lambda x, y: y / 10)
    assert ground.contains(shapely.Point(501, 780)) and not ground.intersects(shapely.Point(101, 780))


def test_the_way_a_rider_glides_past_a_rail_on_a_side_slope_is_clear_and_he_is_not_looked_for_on_an_even_one():
    """10 degrees down the line and 8 to the rider's left (east, going south), as below the last box of Keystone's Freda's"""
    lay = copy.deepcopy(LAYOUT)
    del lay["parks"][0]["lines"][0]["features"][0]
    run = {"runs": [{"osmId": 1, "points": [[101, 900, 1100], [101, 500, 1000]]}]}
    even, aside = (park_trees.lanes(run, lay, lambda x, y: 0.176 * y - fall * x) for fall in (0, 0.14))
    path = park_trees.glide(lambda x, y: 0.176 * y - 0.14 * x, 101, 700, np.pi)
    x, y = path[-1]
    assert path[0] == pytest.approx((101, 715)) and 15 < x - 101 < 40 and 630 < y < 660
    assert aside.contains(shapely.Point(x, y)) and not even.intersects(shapely.Point(x, y))
    assert aside.contains(shapely.Point(101, 655)) and even.contains(shapely.Point(101, 655))      # and straight on, still
