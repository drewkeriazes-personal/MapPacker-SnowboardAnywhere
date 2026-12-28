"""FEAT-884: roof heights from the lidar, for the building footprints OSM gives no height or levels.

`roofHeight` is the ridge over the highest ground under the footprint (`zMax`), metres. It is the ROOF_PCT percentile of the
2 m canopy height cells in the footprint, so no second pass over the returns. On Vail (1,872 footprints) it is 1.0 m from
what the single returns give, where the game's guess by class and size is 4.1 m off. A footprint it can't tell keeps no
`roofHeight`, and the game its guess: see `roof_height`.
"""
import numpy as np
import shapely

ROOF_PCT = 95
MIN_CELLS = 4       # fewer 2 m cells than this is a shed the grid can't see
MIN_ROOF_M = 2.5    # lower: nothing stood there when the lidar was flown
MAX_STEP_M = 4.0    # the top further than this over the 75th percentile is a tree leaning over the roof


def roof_height(tops, z_max):
    """the ridge over z_max from the surface heights of a footprint's cells, or None when they don't show a roof"""
    if len(tops) < MIN_CELLS:
        return None
    body, ridge = np.percentile(tops, [75, ROOF_PCT])
    if not ridge - z_max >= MIN_ROOF_M or ridge - body > MAX_STEP_M:
        return None
    return round(float(ridge - z_max), 1)


def add(buildings, chm, dem2, min_x, max_y, res):
    """set `roofHeight` on each building that shows a roof; -> a log line. chm, dem2: canopy height and ground on the res
    grid whose north-west corner is (min_x, max_y), local metres"""
    for b in buildings:
        shape = shapely.Polygon(b["points"])
        x0, y0, x1, y1 = shape.bounds
        c = np.arange(max(0, int((x0 - min_x) // res)), min(chm.shape[1], int((x1 - min_x) // res) + 1))
        r = np.arange(max(0, int((max_y - y1) // res)), min(chm.shape[0], int((max_y - y0) // res) + 1))
        c, r = (a.ravel() for a in np.meshgrid(c, r))
        k = shapely.contains_xy(shape, min_x + (c + 0.5) * res, max_y - (r + 0.5) * res)
        h = roof_height(chm[r[k], c[k]] + dem2[r[k], c[k]], b["zMax"])
        if h is not None:
            b["roofHeight"] = h
    return f"{sum('roofHeight' in b for b in buildings)} of {len(buildings)} buildings with no height in OSM"
