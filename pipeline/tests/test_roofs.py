"""FEAT-884: roof heights from the canopy height grid."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import roofs  # noqa: E402

GROUND = 100.0


def grid(roof):
    """a 40 x 40 m patch of 2 m cells, its canopy heights `roof(x, y)` at the cell centres; corner (0, 40)"""
    c = (np.arange(20) + 0.5) * 2
    x, y = np.meshgrid(c, 40 - c)
    return np.vectorize(roof)(x, y).astype(np.float32), np.full((20, 20), GROUND, np.float32)


def measured(roof, points=((10, 10), (30, 10), (30, 26), (10, 26)), z_max=GROUND):
    b = {"points": [list(p) for p in points], "zMax": z_max}
    said = roofs.add([b], *grid(roof), 0.0, 40.0, 2.0)
    assert said.startswith("1 of 1" if "roofHeight" in b else "0 of 1")
    return b.get("roofHeight")


def gable(x, y):
    """a cell holds its highest return: the ridge is on the edge of the two rows beside y = 18"""
    return 8 - (abs(y - 18) - 1) * 0.5 if 10 < x < 30 and 10 < y < 26 else 0


def test_a_gable_reads_its_ridge_over_the_highest_ground():
    assert measured(gable) == pytest.approx(8)
    assert measured(gable, z_max=GROUND + 1) == pytest.approx(7)


def test_a_tree_over_the_roof_leaves_it_unmeasured():
    assert measured(lambda x, y: 14 if x > 26 and y > 18 else gable(x, y)) is None


def test_no_roof_when_the_lidar_was_flown():
    assert measured(lambda x, y: 0.3) is None


def test_too_small_for_the_grid():
    assert measured(gable, points=((10, 16), (13, 16), (13, 19.5), (10, 19.5))) is None


def test_off_the_grid_is_not_measured_and_does_not_wrap_round():
    assert measured(lambda x, y: 9, points=((-30, 10), (-10, 10), (-10, 26), (-30, 26))) is None
    assert measured(lambda x, y: 9, points=((60, 10), (90, 10), (90, 26), (60, 26))) is None
