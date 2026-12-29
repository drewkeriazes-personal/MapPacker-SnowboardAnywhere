"""BUG-331: the glade tree lines go round the rocks the games make solid (tree_line_rocks.py), on test_tree_lines.py's
slope: a rock counts as the disc its showing part fills, in the ride, the export, the checks and the rule."""
import json, os, sys
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import tree_line_rocks as tlk  # noqa: E402
import tree_line_rules as tlr  # noqa: E402
import tree_lines  # noqa: E402
from pack_geom import Heights  # noqa: E402
from test_tree_line_rules import line  # noqa: E402
from test_tree_lines import lines_of, make_pack, run_down  # noqa: E402

OUTCROP, BOULDER, TALUS = 0, 1, 2
RULE = "no rock in a corridor"


def add_rocks(d, recs):
    """recs: (x, y, size, type)"""
    os.makedirs(os.path.join(d, "rocks"), exist_ok=True)
    t = np.zeros((len(recs), 6), "<f4")
    t[:, [0, 1, 3, 5]] = recs
    t.tofile(os.path.join(d, "rocks", "0_0.bin"))


def meta_of(d):
    return json.load(open(os.path.join(d, "meta.json")))


def build(d):
    return tree_lines.build_tree_lines(d, meta_of(d), log=lambda s: None)


def baked(d):
    return json.load(open(os.path.join(d, "treeLines.json")))["lines"]


def rock_rule(d, lines):
    return next(r for r in tlr.check(d, meta_of(d), lines) if r[0] == RULE)


def on_the_lines(d, every):
    """points in the middle of the worn stretches, one in `every`"""
    p = np.concatenate([q[q[:, 3] > 0.3] for q in lines_of(d)])
    return p[np.abs(p[:, 1]) < 400][::every, :2]


def test_lines_go_round_the_rocks(tmp_path):
    d, _ = make_pack(str(tmp_path / "p"), [run_down()])
    build(d)
    old = baked(d)
    add_rocks(d, [(x, y, 2.0, i % 2) for i, (x, y) in enumerate(on_the_lines(d, 60))])
    assert rock_rule(d, old)[1] is False
    e = build(d)
    assert e["lines"] > 5 and e["checks"]["rocksInCorridor"] == 0 and e["checks"]["trunksInCorridor"] == 0
    assert rock_rule(d, baked(d))[1] is True
    # from the file, not the rule's own search
    discs = tlk.discs(tlk.rock_records(d, meta_of(d)), Heights(d, meta_of(d)))
    for p in lines_of(d):
        for a, b in zip(p, p[1:]):
            if a[3] >= tlr.CORRIDOR_STR:
                for x, y, r in discs[np.hypot(discs[:, 0] - a[0], discs[:, 1] - a[1]) < 12]:
                    assert tree_lines.seg_dist(np.array([x, y]), a[:2], b[:2]) - r >= a[2]


def test_rocks_the_rider_never_hits_change_nothing(tmp_path):
    """a rock of 0.9 m or less, and talus on ground too gentle for it to show"""
    d, _ = make_pack(str(tmp_path / "p"), [run_down()])
    build(d)
    old = baked(d)
    add_rocks(d, [(x, y, *((0.9, OUTCROP) if i % 2 else (4.0, TALUS))) for i, (x, y) in enumerate(on_the_lines(d, 30))])
    e = build(d)
    assert baked(d) == old and e["checks"]["rocksInCorridor"] == 0


def test_export_breaks_a_line_at_a_big_rocks_edge(tmp_path):
    """a line that ends up on a rock after the ride (smoothing): the outcrop's record is 4.5 m off it, past any trunk's
    reach, its edge over it"""
    d, _ = make_pack(str(tmp_path / "p"), [run_down()], trunks_in=lambda x, y: np.abs(x - 50) > 6)

    def exported():
        pl = tree_lines.Planner(d, meta_of(d), json.load(open(os.path.join(d, "features.json"))), log=lambda *a: None)
        xy = [(50.0, float(y)) for y in range(300, 100, -1)]
        pl.lines = [{"xy": xy, "v": [5.0] * len(xy), "riders": np.ones(len(xy)), "join": None, "open": 0.0, "run": 0, "exit": True}]
        return pl.export()[0]

    bare = exported()
    add_rocks(d, [(54.5, 200.0, 5.0, OUTCROP)])
    assert rock_rule(d, bare)[1] is False
    broken = exported()
    assert broken and rock_rule(d, broken)[1] is True


@pytest.mark.parametrize("rock,ok", [
    ((5.5, 0.0, 5.0, OUTCROP), False),    # its record 3.8 m outside the corridor, its edge inside
    ((9.0, 0.0, 5.0, OUTCROP), True),     # its edge about 3 m from the centreline
    ((1.0, 0.0, 0.9, OUTCROP), True),     # scenery
    ((1.0, 0.0, 1.0, BOULDER), False),
    ((1.0, 0.0, 5.0, TALUS), True),       # under the snow at 27 degrees
])
def test_the_rule_reads_a_rocks_edge(tmp_path, rock, ok):
    d, _ = make_pack(str(tmp_path / "p"), [run_down()])
    add_rocks(d, [rock, (300.0, 300.0, 2.0, OUTCROP)])
    assert rock_rule(d, [line((0, 50), (0, -50))])[1] is ok


def test_a_pack_with_no_rocks_is_not_measured(tmp_path):
    d, _ = make_pack(str(tmp_path / "p"), [run_down()])
    assert rock_rule(d, [line((0, 50), (0, -50))])[1:] == (None, "the pack has no rocks")


def test_rocks_are_no_forest(tmp_path):
    """a pack with rocks and no tree still gets no lines"""
    d, _ = make_pack(str(tmp_path / "p"), [run_down()], trunks_in=lambda x, y: np.zeros(len(x), bool))
    add_rocks(d, [(x, y, 2.0, OUTCROP) for x in range(0, 200, 20) for y in range(-200, 200, 20)])
    assert build(d) is None


def test_a_disc_lies_down_the_fall_line(tmp_path):
    d, _ = make_pack(str(tmp_path / "p"), [run_down()], ground=lambda x, y: 2000 + 1.0 * y + 0 * x)   # 45 degrees, to the south
    rocks = np.array([[300, 100, 0, 4, 0, OUTCROP], [300, 0, 0, 4, 0, BOULDER], [300, -100, 0, 5, 0, TALUS],
                      [5000, 5000, 0, 4, 0, OUTCROP]], float)   # the last has no ground under it: it stays on its record
    got = tlk.discs(rocks, Heights(d, meta_of(d)))
    assert got == pytest.approx(np.array([[300, 98, 4], [300, -1, 2], [300, -103, 3], [5000, 5000, 4]]), abs=0.05)


def test_edge_dist_is_the_nearest_edge():
    rng = np.random.default_rng(1)
    discs = np.column_stack([rng.uniform(-10, 90, 40), rng.uniform(-10, 70, 40), rng.uniform(0.5, 9, 40)])
    got = tlk.edge_dist(discs, 0.0, 60.0, 40, 30, 2.0, 6.0)
    X, Y = np.meshgrid((np.arange(40) + 0.5) * 2, 60 - (np.arange(30) + 0.5) * 2)
    want = np.min([np.hypot(X - x, Y - y) - r for x, y, r in discs], axis=0)
    near = want < 6
    assert near.any() and got[near] == pytest.approx(want[near]) and np.all(got[~near] >= 6)
    assert np.all(np.isinf(tlk.edge_dist(discs[:0], 0.0, 60.0, 40, 30, 2.0, 6.0)))
