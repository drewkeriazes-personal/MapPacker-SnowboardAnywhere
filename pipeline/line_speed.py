"""The speed a rider carries along a glade tree line (FEAT-768), worked from the Unity game's board on the snow a worn
line rides: what it gains on the pitch, what the snow and the air take, what a check scrubs before a turn, and the
tightest turn the board's edge holds at a speed. tree_lines.py rides with it and stores each exported point's speed (`v`
in treeLines.json); `report` checks a pack's lines against it.

The game's numbers, SnowboardAnywhere_Unity unity/Packages/com.snowboardanywhere.sim/Runtime/ (tests/test_unity_twins.py
pins them):
  G, PSI_MAX, PSI_POWDER, PHI_MAX, ANGULATION, AERO
                 Rider/Tuning.cs `G`, the board's `Feel` (PsiMax, PsiPowder, Angulation, Aero) and `PhiMax`
  DRAG0, DRAG1, TURN
                 SnowConditions.cs `K`, the chop row: a worn line is tracked snow (docs/pack-format.md > Tree lines)
  CHOP_POWDER    Rider/Ride.cs: the edge cap counts chop as half powder (`powder = snow.powder + 0.5 * snow.chop`)
  BRAKE_CUT      Rider/Brake.cs: the snow cut brakes up to g n_z tan(cut), cut 15 degrees up to at least 45 with the swing
The lateral grip is EdgeModel.Balance's: g n_z tan(min(PhiMax, psi (1 - Angulation))) times the snow's turn, psi the
edge cap (EdgeModel.EdgeCap: PsiMax toward PsiPowder with the powder share). On chop that is 1.13 g n_z; the full edge's
tan 60 degrees (1.73 g) is the ceiling, on firm snow."""
import math
import numpy as np

G = 9.81
PSI_MAX, PSI_POWDER, PHI_MAX, ANGULATION = math.radians(72.0), math.radians(45.0), math.radians(68.0), 0.12
AERO = 0.0055
DRAG0, DRAG1, TURN = 0.18, 0.003, 0.9
CHOP_POWDER = 0.5
PSI = PSI_MAX - (PSI_MAX - PSI_POWDER) * CHOP_POWDER
GRIP = math.tan(min(PHI_MAX, PSI * (1 - ANGULATION))) * TURN   # g per unit n_z
# a check before a tight turn: the board swung half across, the snow cut at 30 degrees, 0.58 g n_z (a taste call)
BRAKE_CUT = math.radians(15.0 + (45.0 - 15.0) * 0.5)
MARGIN = 0.9         # a rider checks to this share of the fastest a turn ahead allows: room to spare (a taste call)
V_START = 5.0        # m/s at a seed: a rider leaving the run into the trees (a taste call)
V_MIN = 3.0          # m/s: never slower (the game pushes on the flat under 3 m/s, Ride.cs `Glide`)
SMOOTH_M = 6.0       # m: the ground's smoothing for the pitch (tree_lines.TURN_SMOOTH)
GRID = 2.0           # m: the ground's grid for `ground`


def grip(nz):
    """the lateral acceleration the board's edge holds, m/s^2, on ground whose normal has z `nz`"""
    return G * GRIP * nz


def brake(nz):
    """m/s^2 a check before a tight turn scrubs, on ground whose normal has z `nz`"""
    return G * nz * math.tan(BRAKE_CUT)


def glide(v, drop, ds, check=0.0):
    """the speed after ds m that drop `drop` m (negative: a climb), on the line's snow and through the air, scrubbing
    `check` m/s^2 more; never under V_MIN"""
    drag = DRAG0 + DRAG1 * v + AERO * v * v + check
    return math.sqrt(max(V_MIN * V_MIN, v * v + 2 * (G * drop - drag * ds)))


def ground(hts, p):
    """the smoothed ground under the points p (n, 2): heights and the normal's z (1 and the mean where it is void)"""
    from scipy import ndimage
    x0, y1 = p[:, 0].min() - 3 * SMOOTH_M, p[:, 1].max() + 3 * SMOOTH_M
    w = int(math.ceil((p[:, 0].max() + 3 * SMOOTH_M - x0) / GRID))
    h = int(math.ceil((y1 - p[:, 1].min() + 3 * SMOOTH_M) / GRID))
    z = hts.window(x0, y1, w, h, GRID).astype(np.float64)
    if not np.isfinite(z).any():
        return np.zeros(len(p)), np.ones(len(p))
    zs = ndimage.gaussian_filter(np.where(np.isfinite(z), z, np.nanmean(z)), SMOOTH_M / GRID, mode="nearest")
    gr, gc = np.gradient(zs, GRID)
    c = np.clip(((p[:, 0] - x0) / GRID).astype(int), 0, w - 1); r = np.clip(((y1 - p[:, 1]) / GRID).astype(int), 0, h - 1)
    return zs[r, c], 1.0 / np.sqrt(1.0 + gr[r, c] ** 2 + gc[r, c] ** 2)


def radii(p):
    """each point's turn radius from its neighbours (inf at the ends and on a straight), m"""
    d = np.diff(p, axis=0)
    L = np.hypot(*d.T)
    R = np.full(len(p), np.inf)
    if len(p) > 2:
        a = np.abs(np.arctan2(d[:-1, 0] * d[1:, 1] - d[:-1, 1] * d[1:, 0], (d[:-1] * d[1:]).sum(1)))
        R[1:-1] = np.where(a > 1e-9, 0.5 * (L[:-1] + L[1:]) / np.maximum(a, 1e-9), np.inf)
    return R


def limit(p, nz):
    """the fastest each point is ridden for the line's curvature there, m/s"""
    return np.sqrt(radii(p) * grip(nz))


def profile(p, z, nz, v):
    """the speeds to store at the points p: the carried speeds `v`, no faster than the curvature allows, braked into
    each cut at `brake` at most and gaining after it no faster than the pitch gives; floored to 0.1 m/s"""
    v = np.minimum(np.asarray(v, np.float64), limit(p, nz))
    ds = np.hypot(*np.diff(p, axis=0).T)
    for i in range(len(p) - 2, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * brake(nz[i]) * ds[i]))
    for i in range(len(p) - 1):
        v[i + 1] = min(v[i + 1], glide(v[i], z[i] - z[i + 1], ds[i]))
    return np.floor(np.maximum(v, 0) * 10 + 1e-9) / 10


def report(lines, hts):
    """FEAT-768: the stored speeds against the board. `overShare`: the share of the lines' length where a point's
    speed is over the limit for the curvature there (0 is the rule), `overShareMax` the worst line's, `linesOver` how
    many lines have any; `median` and `p90` speed over the points (m/s). None when no line stores speeds (a pack from
    before FEAT-768)."""
    over = total = 0.0
    worst, n_over, vs = 0.0, 0, []
    for ln in lines:
        p = np.asarray(ln["p"], np.float64).reshape(-1, 4)[:, :2]
        v = ln.get("v")
        if v is None or len(v) != len(p) or len(p) < 2:
            continue
        v = np.asarray(v, np.float64)
        _, nz = ground(hts, p)
        bad = v > limit(p, nz) + 1e-9
        ds = np.hypot(*np.diff(p, axis=0).T)
        w = np.concatenate([[0.0], ds]) / 2 + np.concatenate([ds, [0.0]]) / 2   # each point's share of the length
        o, L = float(w[bad].sum()), float(w.sum())
        over += o; total += L
        worst = max(worst, o / max(L, 1e-9)); n_over += bool(bad.any())
        vs.append(v)
    if not vs:
        return None
    v = np.concatenate(vs)
    return {"overShare": round(over / max(total, 1e-9), 4), "overShareMax": round(worst, 4), "linesOver": n_over,
            "median": round(float(np.median(v)), 1), "p90": round(float(np.percentile(v, 90)), 1)}
