"""FEAT-768: the speed a rider carries along a tree line (line_speed.py, tree_lines.py). The stored speeds fit the
written line's curvature for the game's board, the tracer gains speed on the pitch, checks it before a tight turn and
turns no tighter than the board holds, a turn too tight for any speed is not ridden, and the report reads a pack's
speeds (or says None for a pack from before them)."""
import json, math, os, sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import line_speed  # noqa: E402
import tree_lines  # noqa: E402
from test_tree_lines import ground, lines_of, make_pack, planner_on, run_down  # noqa: E402

# the game's board on chop, worked here from the angles rather than line_speed.GRIP: tan(min(68, 58.5 * 0.88)) * 0.9
GRIP_G = 9.81 * math.tan(math.radians(min(68.0, (72.0 - 27.0 * 0.5) * 0.88))) * 0.9


class Flat:
    """a Heights stand-in: level ground at 0, or void (`nan`) west of x = `void_west`"""
    def __init__(self, void_west=None):
        self.void_west = void_west

    def window(self, x0, y1, w, h, res):
        z = np.zeros((h, w), np.float32)
        if self.void_west is not None:
            z[:, (x0 + (np.arange(w) + 0.5) * res) < self.void_west] = np.nan
        return z


def turn_angles(p):
    v = np.diff(p, axis=0)
    return np.abs(np.arctan2(v[:-1, 0] * v[1:, 1] - v[:-1, 1] * v[1:, 0], (v[:-1] * v[1:]).sum(1)))


def test_stored_speeds_fit_the_curvature(tmp_path):
    """every point's speed is no faster than the board holds for the written line's turn there, on the test's own
    ground (its slope by finite differences), and every line stores one speed a point"""
    d, _ = make_pack(str(tmp_path / "p"), [run_down()])
    tree_lines.main([d])
    raw = json.load(open(os.path.join(d, "treeLines.json")))["lines"]
    worst = 0.0
    for ln, p in zip(raw, lines_of(d)):
        v = np.asarray(ln["v"])
        assert len(v) == len(p) and np.all(np.isfinite(v)) and v.min() >= line_speed.V_MIN - 1e-9
        a = turn_angles(p[:, :2])
        R = 0.5 * (np.hypot(*np.diff(p[:-1, :2], axis=0).T) + np.hypot(*np.diff(p[1:, :2], axis=0).T)) / np.maximum(a, 1e-9)
        x, y = p[1:-1, 0], p[1:-1, 1]
        gx = (ground(x + 0.5, y) - ground(x - 0.5, y)); gy = (ground(x, y + 0.5) - ground(x, y - 0.5))
        lim = np.sqrt(R * GRIP_G / np.sqrt(1 + gx ** 2 + gy ** 2))
        worst = max(worst, float(np.max(v[1:-1] / lim)))
    # the pipeline reads the pitch off the smoothed ground (a touch gentler than the test's exact slope in the gully)
    assert worst <= 1.03
    meta = json.load(open(os.path.join(d, "meta.json")))
    sp = meta["treeLines"]["checks"]["speed"]
    assert sp["overShare"] == 0 and sp["linesOver"] == 0 and line_speed.V_MIN <= sp["median"] <= sp["p90"] < 15


def open_slope(tmp_path):
    """the test slope with trunks only in a far corner (with none there is no plan, BUG-250): a rider rides anywhere off the run"""
    return planner_on(make_pack(str(tmp_path / "p"), [run_down()], trunks_in=lambda x, y: (x > 370) & (y > 570))[0])


def test_speed_gains_on_the_pitch(tmp_path):
    """straight down the 27 degree slope (a turn too wide to check for): faster at the bottom, by gravity less the
    snow's and the air's drag"""
    pl = open_slope(tmp_path)
    x, y = -160.0, 300.0
    pts, _, vs, _, _, _, _, _ = pl.sim(x, y, -math.pi / 2, [(0.0, 1e4, 30.0)], 30.0, clear_min=-1, v=4.0)
    drop = ground(x, y) - ground(*pts[-1])
    assert len(vs) == len(pts) and drop > 10
    top = math.sqrt(16 + 2 * 9.81 * drop)   # no drag at all
    assert top * 0.85 < vs[-1] < top


def test_a_fast_turn_is_wider(tmp_path):
    """the board's limit: at 12 m/s a 4 m turn rides at v^2 / (g n_z grip), at 5 m/s it rides at 4 m"""
    pl = open_slope(tmp_path)
    x, y, hd = -160.0, 300.0, -math.pi / 2
    i = pl.probe(x, y)[0]
    nz = 1 / math.sqrt(1 + pl.rf["pitch"][i] ** 2)
    for v0, r in ((5.0, 4.0), (12.0, 144 / (GRIP_G * nz))):
        _, hds, _, _, _, _, _, _ = pl.sim(x, y, hd, [(1.2, 4.0, 2.0)], 6.0, clear_min=-1, v=v0)
        assert math.isclose(abs(hds[0] - hd), tree_lines.DS / r, rel_tol=1e-6)


def test_the_rider_checks_before_a_tight_turn(tmp_path):
    """fast on a hold whose next turn is tight, the rider brakes to MARGIN of what that turn allows"""
    pl = open_slope(tmp_path)
    x, y = -160.0, 300.0
    i = pl.probe(x, y)[0]
    fit = math.sqrt(4.0 * GRIP_G / math.sqrt(1 + pl.rf["pitch"][i] ** 2))
    segs = [(math.radians(80), 1e4, 25.0), (-1.2, 4.0, 2.0)]   # across the hill, then a tight turn
    pts, _, vs, _, _, _, _, _ = pl.sim(x, y, 0.0, segs, 25.0, clear_min=-1, v=13.0)
    assert vs[-1] < line_speed.MARGIN * fit + 0.5 < 13.0
    # with no tight turn after it, the same hold keeps its speed up
    _, _, vs2, _, _, _, _, _ = pl.sim(x, y, 0.0, segs[:1], 25.0, clear_min=-1, v=13.0)
    assert vs2[-1] > vs[-1] + 2


def test_a_turn_too_tight_for_any_speed_is_not_ridden(tmp_path):
    pl = open_slope(tmp_path)
    pts, _, _, first, _, _, ok, _ = pl.sim(-160.0, 300.0, -math.pi / 2, [(1.0, 0.3, 2.0)], 10.0, clear_min=-1)
    assert not ok and not pts and first is None


def circle(r, n, step=3.0):
    t = np.arange(n) * step / r
    return np.column_stack([r * np.cos(t), r * np.sin(t)])


def line(p, v=None):
    out = {"p": np.column_stack([p, np.ones(len(p)), np.ones(len(p))]).ravel().tolist()}
    if v is not None:
        out["v"] = list(v)
    return out


def test_speed_report():
    fit = math.sqrt(10.0 * GRIP_G)
    ok = line(circle(10.0, 12), [fit * 0.95] * 12)
    fast = line(circle(10.0, 12), [fit * 0.95] * 6 + [fit * 1.1] * 6)
    r = line_speed.report([ok], Flat())
    assert r["overShare"] == 0 and r["linesOver"] == 0 and r["median"] == round(fit * 0.95, 1)
    r = line_speed.report([ok, fast], Flat())
    assert r["linesOver"] == 1 and 0.2 < r["overShare"] < 0.3 and 0.4 < r["overShareMax"] < 0.6


def test_speed_report_without_speeds():
    """a pack from before FEAT-768 (no `v`), or a `v` that doesn't match the points: not measured"""
    assert line_speed.report([line(circle(10.0, 12))], Flat()) is None
    assert line_speed.report([line(circle(10.0, 12), [5.0] * 3)], Flat()) is None


def test_profile_fits_brakes_into_a_turn_and_stays_finite_on_void_ground():
    """a straight then a 5 m turn: capped at the turn, braked into it, regaining no faster than the pitch; void ground
    under half the line still gives finite speeds"""
    straight = np.column_stack([np.zeros(10), np.arange(10) * 3.0 - 30])
    p = np.vstack([straight, circle(5.0, 6)[1:] + [-5.0, 0.0]])
    for hts in (Flat(), Flat(void_west=-2.0)):
        z, nz = line_speed.ground(hts, p)
        assert np.all(np.isfinite(z)) and np.all(np.isfinite(nz))
        v = line_speed.profile(p, z, nz, np.full(len(p), 20.0))
        assert np.all(np.isfinite(v)) and np.all(v <= line_speed.limit(p, nz) + 1e-9)
        # braked into the turn: no faster than the brake allows from the turn's speed
        assert v[0] > v[10] + 2   # faster up the straight
        s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        for i in range(10):
            assert v[i] <= math.sqrt(v[10] ** 2 + 2 * line_speed.brake(1.0) * (s[10] - s[i])) + 0.1
