"""Towers for a chair or gondola whose OSM way has no aerialway=pylon nodes (BUG-102).

Some OSM lifts are drawn station to station with no pylons (Big Sky's Explorer Gondola Lower and Upper and One and
Only, Breckenridge's FIVE SuperChair). The pack then carried `towers: []` and only the game's fallback stood towers
on them. The pipeline now spaces them itself, on the DEM, with the same rule as that fallback (game
`src/world/Lifts.ts`; contract/pack-contract.json `liftTowers`: evenly on the straight line between the end
stations, one per `spacing` m, at the gondola or the chair height), so the pack says where they stand and the look
does not change. The lift gets `towersSpaced: true`.
"""
import math

from contract import SHARED

RULE = SHARED["liftTowers"]            # the game's fallback rule (contract/pack-contract.json, FEAT-420)
GONDOLA = tuple(RULE["gondolaTypes"])  # the game's 'gondola' kind
AERIAL = ("chair_lift",) + GONDOLA     # lifts that hang on towers; surface lifts are the game's
SPACING = RULE["spacing"]              # m between spaced towers


def spaced_towers(a, b, aw, ground):
    """Towers [x, y, zGround, height] evenly along a..b (the end stations, x y in pack metres) for lift type aw.
    ground(x, y) is the DEM height. Empty for a surface lift or a line shorter than two spacings."""
    if aw not in AERIAL:
        return []
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = max(1, math.floor(math.hypot(dx, dy) / SPACING))
    h = RULE["gondolaHeight"] if aw in GONDOLA else RULE["chairHeight"]
    out = []
    for i in range(1, n):
        x, y = a[0] + dx * i / n, a[1] + dy * i / n
        out.append([x, y, float(ground(x, y)), h])
    return out
