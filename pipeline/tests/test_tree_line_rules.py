"""FEAT-690: the tree line rules (tree_line_rules.py) on hand-made lines, each one shown to bite, the stage 12 gate, and
the rules on a real Vail pack when one is on this machine."""
import json, os, sys
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import paths  # noqa: E402
import tree_line_rules as tlr  # noqa: E402
import tree_lines  # noqa: E402

AT = (1827.0, -3506.0)
TOP, TOWARD = (1611.0, -3997.0), (1635.0, -3922.0)


def line(a, b, hw=1.7, st=1.0, n=60):
    t = np.linspace(0, 1, n)[:, None]
    p = np.asarray(a) + (np.asarray(b) - np.asarray(a)) * t
    return {"p": np.column_stack([p, np.full(n, hw), np.full(n, st)]).ravel().tolist()}


def steep(xs):
    """straight lines down the slope (north to south) at x = AT + each offset"""
    return [line((AT[0] + x, AT[1] + 140), (AT[0] + x, AT[1] - 140)) for x in xs]


def drops(offsets):
    u = np.subtract(TOWARD, TOP) / np.hypot(*np.subtract(TOWARD, TOP))
    n = np.array([-u[1], u[0]])
    return [line(np.add(TOP, n * a), np.add(TOP, n * a + u * 60)) for a in offsets]


@pytest.mark.parametrize("xs,ok", [((-40, -10, 25), True), ((-40, -10, 25, 50), True), ((-40, 25), False),
                                   ((-50, -30, -10, 25, 50), False)])
def test_beside_wants_3_or_4_runs(xs, ok):
    assert tlr.beside(tlr.Segments(steep(xs)), AT, [3, 4])[0] is ok


def test_a_shallow_line_is_no_bobsled_run():
    # strength 0.4: dug 0.4 m at most, under the 0.5 m a bobsled run needs
    ln = steep((-40, -10, 25))
    ln[2] = line((AT[0] + 25, AT[1] + 140), (AT[0] + 25, AT[1] - 140), st=0.4)
    assert not tlr.beside(tlr.Segments(ln), AT, [3, 4])[0]


@pytest.mark.parametrize("offsets,ok", [((-8, 8), True), ((8,), False)])
def test_drop_in_wants_2_lines(offsets, ok):
    assert tlr.drop_in(tlr.Segments(drops(offsets)), TOP, TOWARD, 2)[0] is ok


@pytest.mark.parametrize("x,ok", [(0, False), (3.0, False), (5.5, False), (6.5, True)])
def test_the_powder_spot_is_out_of_reach(x, ok):
    """hw 1: worn out to 1.9 m, dug to the rim (2.1 m), a berm to 3.3 m, a pile's widest berm to 6 m"""
    sg = tlr.Segments([line((AT[0] + x, AT[1] + 50), (AT[0] + x, AT[1] - 50), hw=1.0)])
    assert tlr.powder(sg, AT)[0] is ok


def test_a_faint_segment_does_nothing():
    # strength 0.02 and under: `finish` drops the segment (treeLines.ts:482)
    sg = tlr.Segments([line((0, 50), (0, -50), st=0.02)])
    assert len(sg.s) == 0 and tlr.powder(sg, (0, 0))[0]


def pack(tmp_path, trunks):
    d = tmp_path / "p"
    (d / "trees").mkdir(parents=True)
    t = np.zeros((len(trunks), 6), "<f4")
    t[:, :2] = trunks
    t.tofile(d / "trees" / "0_0.bin")
    return str(d), {"slug": "t", "instances": {"treeCells": ["0_0"]}}


@pytest.mark.parametrize("hw,st,x,corridor,wall", [
    (1.7, 1.0, 1.0, 1, 1),     # in the corridor
    (1.7, 1.0, 2.0, 0, 1),     # past the half-width, in the dug wall
    (1.7, 1.0, 3.0, 0, 0),     # past the rim
    (1.7, 0.14, 1.0, 0, 1),    # a corridor under strength 0.15 is no corridor, its trench still a trench
    (0.5, 1.0, 1.1, 0, 1),     # squeezed (hw 0.5), in its wall
    (0.5, 1.0, 1.32, 0, 0),    # dug 0.09 m: 0.58 (min(1, (hw + 0.2) / 1.2)) of the 0.16 m a full-depth line would dig here
])
def test_trunk_rules(tmp_path, hw, st, x, corridor, wall):
    d, meta = pack(tmp_path, [(x, 0.0), (500.0, 500.0)])
    assert tlr.trunks(tlr.Segments([line((0, 50), (0, -50), hw=hw, st=st)]), d, meta) == (corridor, wall, 2, "detected trunk")


def test_the_gate_raises_on_a_broken_rule(tmp_path):
    d, meta = pack(tmp_path, [(1.0, 0.0)])
    logged = []
    with pytest.raises(RuntimeError, match="no detected trunk in a corridor"):
        tlr.enforce(d, meta, [line((0, 50), (0, -50))], logged.append)
    assert any("BROKEN" in s for s in logged)
    tlr.enforce(d, meta, [line((10, 50), (10, -50))], logged.append)


def test_no_trees_is_not_measured(tmp_path):
    """BUG-249: with no detected trunk and no stand the trunk rules say so instead of passing 0 of 0 (and with no rock
    the rock rule, BUG-331)"""
    d = tmp_path / "p"
    d.mkdir()
    meta = {"slug": "t", "instances": {"treeCells": []}}
    res = tlr.check(str(d), meta, [line((0, 50), (0, -50))])
    assert [ok for _, ok, _ in res] == [None] * 3 and ["no trees" in x for _, _, x in res] == [True, True, False]
    logged = []
    tlr.enforce(str(d), meta, [line((0, 50), (0, -50))], logged.append)
    assert len(logged) == 3 and all("not measured" in s and "BROKEN" not in s for s in logged)


def test_stage_12_runs_the_rules(monkeypatch, tmp_path):
    """build_tree_lines enforces them on the lines it writes, except on a partial plan (--only)"""
    seen = []
    monkeypatch.setattr(tlr, "enforce", lambda pack_dir, meta, lines, log: seen.append(len(lines)))
    from test_tree_lines import make_pack, run_down
    d, _ = make_pack(str(tmp_path / "p"), [run_down()])
    meta = json.load(open(os.path.join(d, "meta.json")))
    e = tree_lines.build_tree_lines(d, meta, log=lambda s: None)
    assert seen == [e["lines"]]
    tree_lines.build_tree_lines(d, meta, only="Glade", log=lambda s: None)
    assert len(seen) == 1


def test_vail_has_its_rules():
    r = tlr.resort_rules("vail")
    assert sorted(x["rule"] for x in r["rules"]) == ["beside", "dropIn", "powder"]


def test_rules_hold_on_a_real_vail_pack():
    for root in (paths.PACKS, os.path.join(paths.main_checkout(), "packs"), os.path.join(paths.game_repo(), "packs")):
        d = os.path.join(root, "vail")
        if os.path.isfile(os.path.join(d, tree_lines.FILE)):
            break
    else:
        pytest.skip("no Vail pack with tree lines on this machine")
    meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
    lines = json.load(open(os.path.join(d, tree_lines.FILE)))["lines"]
    res = tlr.check(d, meta, lines, tlr.resort_rules("vail"))
    if "rocksInCorridor" not in meta["treeLines"]["checks"]:   # traced before the lines went round the rocks (BUG-331)
        res = [r for r in res if "rock" not in r[0]]
    assert len(res) >= 5 and all(ok for _, ok, _ in res), res
