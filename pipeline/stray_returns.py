"""BUG-292: lidar returns that hang in empty air (a bird, a plane, a snow gun's plume, a lift cable, noise) are not
the top of a tree. One used to win its cell of the canopy height model and stand as a bare trunk 49 to 60 m tall.

An isolated point filter, worked from the ground up: a return within GAP_M of the ground is kept, and so is one within
GAP_M above a kept return in a cell about REACH_M away, repeated until nothing changes. What is never reached is stray, a
tight group of strays too. A real tree of any height is kept by its own lower branches or the trees beside it.

GAP_M and REACH_M are from Vail's lidar (40.9 M returns, 0.3 per m2): of its returns 45 to 60 m up, the highest other
return within 10 m was at most 8 m lower or at least 24 m lower, never between. At 15 m the filter takes returns that
may be real trees. A single return over GAP_M up with only low ground round it is dropped: it can't be told from a
stray.

`build_pack.py` and `far_trees.py` hold back the returns over GAP_M while they read the lidar nodes, since a return's
neighbours are spread over many nodes, and put back the ones that are not stray before any crown is found."""
import numpy as np
from scipy import ndimage

GAP_M = 20.0     # m of empty air under a return that make it stray
REACH_M = 10.0   # m: how far away a kept return can be and still hold up another
RES = 4.0        # m: the cells it works on (the far ring's ground grid)

_N = int(REACH_M // RES) + 1
_Y, _X = np.mgrid[-_N:_N + 1, -_N:_N + 1]
_DISC = np.hypot(_X, _Y) * RES <= REACH_M + RES / 2


def block_max(a):
    """the 2 m grid `a` as the highest value per RES cell; an odd last row or column gets a cell of its own"""
    a = np.pad(a, [(0, n % 2) for n in a.shape], mode="edge")
    return a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2).max(axis=(1, 3))


def strays(low, row, col, h):
    """which of the held back returns are stray (bool per return). `row`, `col` are their RES cells and `h` their
    heights above the ground (m); `low` (RES grid) is the highest return per cell that was not held back, as height
    above the ground, anything under 0 or NaN where there is none"""
    top = np.fmax(low, 0).astype(np.float32)
    stray = np.ones(len(h), bool)
    left = np.arange(len(h))
    while len(left):
        reach = ndimage.maximum_filter(top, footprint=_DISC, mode="nearest")
        held = h[left] <= reach[row[left], col[left]] + GAP_M
        if not held.any():
            break
        kept, left = left[held], left[~held]
        stray[kept] = False
        np.maximum.at(top, (row[kept], col[kept]), h[kept])
    return stray
