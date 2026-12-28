"""BUG-292: a lidar return in empty air makes no tree (stray_returns.py), in the pack and in the far tree ring."""
import json, os, sys
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import far_trees as ft          # noqa: E402
import stray_returns as sr      # noqa: E402

N = 40      # cells of the 2 m grid


def chm(returns, n=N):
    """the canopy height model of (row, col, height) returns on flat ground, held back and put back as build_pack.py
    does, and which of the held back ones were stray"""
    r, c, h = (np.array(v) for v in zip(*returns))
    h = h.astype(np.float32)
    top = np.full((n, n), -1e9, np.float32)
    up = h > sr.GAP_M
    np.maximum.at(top, (r[~up], c[~up]), h[~up])
    stray = sr.strays(sr.block_max(top), r[up] // 2, c[up] // 2, h[up])
    np.maximum.at(top, (r[up][~stray], c[up][~stray]), h[up][~stray])
    return np.where(top < 0, 0, top), stray.tolist()


def heights(returns):
    """the crowns' heights found in the returns, as stage 8 finds them"""
    m, _ = chm(returns)
    return sorted(ft.detect(m, np.ones_like(m, bool), np.zeros_like(m))[2].tolist())


SNOW = [(r, c, 0.0) for r in range(0, N, 3) for c in range(0, N, 3)]
FOREST = [(r, c, 20.0 + (r * 7 + c * 5) % 6) for r in range(N) for c in range(N)]


def test_a_lone_return_over_open_snow_is_no_tree():
    assert heights(SNOW + [(20, 20, 49.0)]) == []


def test_only_the_stray_goes_from_a_forest():
    assert heights(FOREST + [(20, 20, 60.0)]) == heights(FOREST)     # the tree under it keeps its own height


def test_a_tight_group_of_strays_goes():
    m, stray = chm(FOREST + [(20, 20, 161.0), (20, 21, 158.0), (21, 20, 158.0), (21, 21, 155.0)])
    assert stray[-4:] == [True] * 4 and not any(stray[:-4]) and m.max() == 25


def test_a_real_big_tree_alone_is_kept_whole():
    assert heights(SNOW + [(20, 20, 60.0), (20, 21, 44.0), (21, 20, 27.0), (19, 20, 12.0)]) == [60.0]


def test_a_small_lone_tree_of_one_return_is_kept():
    assert heights(SNOW + [(20, 20, 12.0)]) == [12.0]                # BUG-023: the Back Bowls' lone trees


def test_a_tall_tree_of_one_return_needs_something_under_it():
    tree = (20, 20, 30.0)
    assert chm(SNOW + [tree, (20, 23, 12.0)])[1] == [False]          # a glade's edge: a 12 m tree 6 m away
    assert chm(SNOW + [tree, (20, 23, 8.0)])[1] == [True]
    assert chm(SNOW + [tree, (20, 32, 12.0)])[1] == [True]           # 24 m away holds nothing up


def test_no_tall_returns_the_edge_and_an_odd_grid():
    assert chm(SNOW)[1] == []
    assert chm(SNOW + [(0, 0, 49.0), (N - 1, N - 1, 49.0)])[1] == [True, True]
    assert sr.block_max(np.arange(15.0).reshape(3, 5)).tolist() == [[6, 8, 9], [11, 13, 14]]
    empty = np.full((4, 4), np.nan, np.float32)                      # no other return anywhere: over the ground alone
    assert sr.strays(empty, np.array([1, 2]), np.array([1, 2]), np.array([19.0, 49.0], np.float32)).tolist() == [False, True]


def test_the_order_of_the_returns_does_not_matter():
    tall = [(20, 20, 60.0), (20, 21, 44.0), (21, 20, 27.0), (19, 20, 12.0), (5, 5, 49.0), (30, 8, 90.0)]
    assert np.array_equal(chm(SNOW + tall)[0], chm(SNOW + tall[::-1])[0])


def test_the_far_ring_drops_a_stray_and_keeps_the_trees(tmp_path, capsys):
    """lidar_ring from its .laz nodes: the stray makes no crown, a 30 m tree with branches does"""
    laspy = pytest.importorskip("laspy")
    from pyproj import Transformer
    from packwriter import write_height_set
    ox, oy, z = 384300.0, 4384250.0, 3000.0
    raw, pack = tmp_path / "raw", tmp_path / "pack"
    (raw / "ept").mkdir(parents=True); (raw / "ept_far").mkdir(); pack.mkdir()
    # local metres; the pack is the middle 200 m square, everything below stands in the ring east of it
    gx, gy = (v.ravel() for v in np.meshgrid(np.arange(-290, 290, 4.0), np.arange(-290, 290, 4.0)))
    pts = [(x, y, 0.0, 2) for x, y in zip(gx, gy)]
    pts += [(201.0, 101.0, 49.0, 1)]                                                         # the stray
    pts += [(201.0, -99.0, 30.0, 1), (203.0, -99.0, 17.0, 1), (201.0, -101.0, 8.0, 1)]       # the tree
    x, y, h, cls = (np.array(v) for v in zip(*pts))
    mx, my = Transformer.from_crs("EPSG:26913", "EPSG:3857", always_xy=True).transform(x + ox, y + oy)
    head = laspy.LasHeader(point_format=6, version="1.4"); head.scales = [0.01] * 3; head.offsets = [mx[0], my[0], z]
    las = laspy.LasData(head)
    las.x, las.y, las.z, las.classification = mx, my, h + z, cls.astype(np.uint8)
    las.write(str(raw / "ept_far" / "0-0-0-0.laz"))
    (raw / "ept" / "ept.json").write_text(json.dumps({"bounds": [mx.min() - 9, my.min() - 9, 0, mx.max() + 9, my.max() + 9, 9e3]}))
    meta = {"instances": {"cellSize": 1000.0, "minX": -100.0, "minY": -100.0, "cellsX": 1, "cellsY": 1},
            "bounds": {"minX": -100, "minY": -100, "maxX": 100, "maxY": 100}, "zRange": [z, z],
            "terrain": {"mid": write_height_set(str(pack), "mid", np.full((64, 64), z, np.float32), 16.0, -512, -512)}}
    (pack / "meta.json").write_text(json.dumps(meta))
    cfg = {"crs": "EPSG:26913", "origin": [ox, oy], "utm_bbox": [ox - 100, oy - 100, ox + 100, oy + 100],
           "lidar": {"far": {"pad_m": 200}}}
    assert ft.lidar_ring(str(raw), str(pack), cfg) == 0
    t = np.concatenate([np.fromfile(f, "<f4").reshape(-1, 6) for f in (pack / "farTrees").glob("*.bin")])
    assert "stray returns dropped: 1 of 2 over 20 m" in capsys.readouterr().out
    assert len(t) == 1 and abs(t[0, 3] - 30) < 0.2 and np.hypot(t[0, 0] - 201, t[0, 1] + 99) < 4
