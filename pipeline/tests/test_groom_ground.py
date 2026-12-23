"""FEAT-841: a groomed run's ground rides smooth and keeps its pitch, rolls and banks (groom_ground.py)."""
import numpy as np
import pytest

import groom_ground as gg
import pack_report as pr

N = 160                     # m, a square hill; the groomed strip runs north to south down its middle
ROW, COL = np.mgrid[0:N, 0:N].astype(np.float64)
ON = np.s_[30:130, 70:90]   # well inside the strip


def strip(lo=60, hi=100):
    g = np.zeros((N // 2, N // 2), np.float32)
    g[:, lo // 2:hi // 2] = 1
    return g


def hill(extra=0.0, pitch=0.3):
    return (3000 - pitch * ROW + extra).astype(np.float32)


def bend(z):
    """the second difference over 3 m, both ways, rms"""
    return np.sqrt(np.mean((z[:-6] - 2 * z[3:-3] + z[6:]) ** 2)), np.sqrt(np.mean((z[:, :-6] - 2 * z[:, 3:-3] + z[:, 6:]) ** 2))


def test_ruts_and_bumps_go_along_and_across():
    z = hill(0.15 * np.sin(2 * np.pi * ROW / 5) + 0.1 * np.sin(2 * np.pi * COL / 5))
    after = z + gg.smooth(z, strip())
    for a, b in zip(bend(z[ON]), bend(after[ON])):
        assert b < 0.15 * a


def test_pitch_and_a_roll_stay():
    assert np.abs(gg.smooth(hill(), strip())[ON]).max() < 0.01
    roll = np.cos(2 * np.pi * ROW / 50)
    moved = gg.smooth(hill(roll), strip())[ON]
    assert 0.02 < np.abs(moved).max() < 0.15        # of 1 m


def test_snow_fills_more_than_it_cuts():
    d = gg.smooth(hill(0.2 * np.sin(2 * np.pi * ROW / 6)), strip())[ON]
    assert d.mean() > 0.01 and d.max() > -d.min()


def test_a_cat_road_keeps_its_level_bench_between_its_banks():
    """a 10 m bench cut into a 30 degree side slope, both banks inside the groomed corridor"""
    side = np.where(COL < 75, (75 - COL) * 0.6, np.where(COL > 85, (85 - COL) * 0.6, 0))
    z = hill(side, pitch=0.1)
    after = z + gg.smooth(z, strip())
    tilt = np.abs(after[30:130, 82] - after[30:130, 78]) / 4
    assert tilt.max() < 0.03
    assert np.abs((after - z)[30:130, 65]).max() < 0.05        # the bank's own height


def test_a_wall_keeps_its_face():
    z = hill(np.where(ROW < 80, 6.0, 0.0), pitch=0.1)
    d = gg.smooth(z, strip())
    assert np.abs(d[79:81, 70:90]).max() < 0.01 and np.abs(d[ON]).max() < 0.3


def test_off_the_strip_nothing_moves_and_the_edge_has_no_step():
    rng = np.random.default_rng(1)
    z = hill(rng.normal(0, 0.1, (N, N)))
    share = np.clip((22 - np.abs(np.arange(N // 2) * 2 + 1 - 80)) / 8, 0, 1)      # fades over 8 m, as the mask's blur does
    g = np.tile(share, (N // 2, 1)).astype(np.float32)
    d = gg.smooth(z, g)
    off = np.interp(np.arange(N) + 0.5, np.arange(N // 2) * 2 + 1, g[0]) <= gg.MASK_EDGE[0]
    assert off.any() and not d[:, off].any() and d[:, ~off].any()
    edge = np.flatnonzero(~off)[[0, -1]]
    assert np.abs(d[:, edge]).mean() < 0.15 * np.abs(d[:, 75:85]).mean()


def test_tiles_leave_no_seam():
    z = hill(np.random.default_rng(2).normal(0, 0.1, (N, N)))
    assert np.abs(gg.smooth(z, strip()) - gg.smooth(z, strip(), tile=50)).max() < 1e-4


def test_a_void_stays_a_void_and_spreads_nowhere():
    z = hill(np.random.default_rng(3).normal(0, 0.1, (N, N)))
    z[70:80, 75:85] = np.nan
    d = gg.smooth(z, strip())
    assert np.isfinite(d).all() and not d[70:80, 75:85].any() and np.abs(d).max() < 0.5


def test_a_strip_too_thin_for_a_plane():
    z = hill(np.random.default_rng(4).normal(0, 0.1, (N, N)))
    g = np.zeros((N // 2, N // 2), np.float32)
    g[:, 40] = 1
    g[10, 10] = 1
    g[0, 0] = 1                                                # and the grid's corner
    alone = z[20, 20]
    z[14:28, 14:28] = np.nan                                   # one cell left of that groomed spot
    z[20, 20] = alone
    d = gg.smooth(z, g)
    assert np.isfinite(d).all() and d.any() and np.abs(d).max() < 0.5


def test_no_move_is_deeper_than_the_base():
    broad = np.exp(-((ROW - 80) ** 2 + (COL - 80) ** 2) / (2 * 3.0 ** 2))
    old = gg.STEEP
    try:
        gg.STEEP = 90.0, 99.0                                  # let the pit's walls move, to reach the limits
        assert gg.smooth(hill(-8 * broad), strip()).max() == gg.FILL_MAX
        assert gg.smooth(hill(8 * broad), strip()).min() == -gg.CUT_MAX
    finally:
        gg.STEEP = old


def test_no_groomed_run():
    d = gg.smooth(hill(), np.zeros((N // 2, N // 2), np.float32))
    assert not d.any()
    log = gg.summary(d, gg.places(d, [], 0, N))
    assert log["hectares"] == 0 and "0 places" in gg.report(log)


def test_features_stand_on_the_new_snow():
    dz = np.zeros((20, 20), np.float32)
    dz[4, 5], dz[4, 6] = 0.4, -0.2                             # x 5 to 7, y 15 to 16
    run = {"points": [[5.5, 15.5, 100.0], [12.5, 15.5, 100.0], [-3.0, 99.0, 100.0]]}
    lift = {"stations": [[5.5, 15.5, 100.0]], "towers": [[6.5, 15.5, 100.0, 11.0]]}
    hut = {"points": [[5.5, 15.5], [6.5, 15.5]], "zBase": 100.0, "zMax": 101.0}
    end = {"centre": [5.5, 15.5], "zBase": 100.0, "zMax": 101.0}
    gg.settle(dz, 0, 20, [run], [lift], [hut], [end])
    assert [p[2] for p in run["points"]] == pytest.approx([100.4, 100, 100])
    assert lift == {"stations": [[5.5, 15.5, pytest.approx(100.4)]], "towers": [[6.5, 15.5, pytest.approx(99.8), 11.0]]}
    assert (hut["zBase"], hut["zMax"]) == pytest.approx((99.8, 101.4))
    assert (end["zBase"], end["zMax"]) == pytest.approx((100.4, 101.4))


def test_the_big_moves_are_listed_by_run_and_place():
    dz = np.zeros((100, 100), np.float32)
    dz[10:12, 20:23], dz[80, 80], dz[50, 50] = 0.8, -0.6, 0.3
    runs = [{"name": "North", "points": [[0, 90, 1], [99, 90, 1]]}, {"name": "South", "points": [[0, 20, 1], [99, 20, 1]]}]
    got = gg.places(dz, runs, 0, 100)
    assert [(p["run"], p["m"], p["m2"]) for p in got] == [("North", 0.8, 6), ("South", -0.6, 1)]
    assert abs(got[0]["x"] - 21) <= 1.5 and abs(got[0]["y"] - 89) <= 1.5
    log = gg.summary(dz, got)
    assert log["over50cm"] == 2 and "North +0.80 m" in gg.report(log)


def test_a_pack_from_before_has_a_line_too():
    assert "before" in gg.report(None)
    assert pr.groom_ground is gg
