"""FEAT-687: the mogul strength from the traffic riders' turns (FEAT-684 level a, docs/research/mogul-traffic.md).

Bumps grow where riders turn on ungroomed snow: each turn scrapes the downhill side of a bump and piles the snow on
the next one's uphill side (Bahr, Pfeffer and Browning, "The surprising motion of ski moguls", Physics Today 2009).
So the strength comes from the traffic map's own riders (traffic.simulate, recorded), not from a score painted along
each run line, and fills the open snow riders use between and beside the lines:

  1. Turns. Along each rider's path a turn every `lam` m, apexes alternating APEX_OFF lam either side of the path.
     `lam` is a speed proxy, the path's own drop per metre relaxed over V_RELAX m (speed carries out of a pitch), times
     a per-rider lognormal (SKILL_SIG: ski length, ability), scaled so a 25 degree pitch gives Bahr's 5.7 m, and
     clamped to the game's 4 to 7 m bump spacing.
  2. Count. Turns per traffic cell, blurred over TURN_KERNEL, upsampled to the mask grid.
  3. Strength. Saturated like the traffic density: 1 - exp(-sqrt(c / c_ref)), c_ref the REF_PCT percentile over the
     ridden cells that could bump. Times the caller's ground (the slope window and the open snow), and inside each
     run's ridden width that run's term (moguls.run_turn_term), fading to all of it over FIELD_FADE past the width.
     None on cat tracks and in a lift's queue (LIFT_MAZE m round its bottom station).
  4. Area runs (BUG-240). The riders follow run lines (traffic.run_samples skips OSM area polygons), so a bowl drawn
     as an area gets almost none of their turns. Each area run with a term over 0 is seeded with the AREA_PCT
     percentile of the riders' count, blurred like it, and the larger of that field and the riders' is kept. Its own
     term holds over the polygon in place of the open snow's, and the lines' terms still hold inside their widths.
Pure: the riders are seeded (traffic.SEED) and so are the turns (SEED).
"""
import math
import time

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.signal import lfilter

import traffic as T
from moguls import FIELD_FADE, FIELD_SPILL
from pack_geom import smooth as smoothstep

SEED = 684
LAM_MIN, LAM_MAX = 4.0, 7.0   # m: the game's bump spacing (Sim.Moguls MOGUL_TURN_MIN / MAX)
LAM_REF = 5.7                 # m: Bahr's spacing (Riflesight Notch, Winter Park) ...
TAN_REF = math.tan(math.radians(25.0))   # ... taken at a 25 degree pitch
V_RELAX = 30.0                # m of path over which the speed proxy relaxes to the local pitch
SKILL_SIG = 0.15              # per-rider lognormal sigma of the turn length
APEX_OFF = 0.2                # an apex sits this share of lam off the path, alternating edge
# m: sigma of the turn count's blur. The sim's 10,000 riders sample a season of traffic, and at the traffic map's 5 m
# a bowl's quiet side shows each of its few riders as a rut of bumps; 8 m (about 1.5 bump spacings) merges them
# into a field and keeps the run shapes (Vail: 332 ha to 398 ha over 0.05, nearly all of it under 0.1)
TURN_KERNEL = 8.0
REF_PCT = 90.0                # c_ref: this percentile of the ridden cells that could bump reads 0.63
COULD_BUMP = 0.5              # ground (slope window times open snow) over which a cell could bump, for c_ref
LIFT_MAZE = 30.0              # m round a lift's bottom station kept smooth (the queue), fading over LIFT_MAZE_FADE
LIFT_MAZE_FADE = 15.0
FIELD = 0.05                  # strength over which a cell is in a mogul field (the log line)
# an area run's seeded turn count: this percentile of the riders' count over the cells that could bump and keep some.
# An ungroomed bowl is worked like the resort's busiest bump lines (Breckenridge 2.8 c_ref, Big Sky 2.0: 0.81 and 0.76)
AREA_PCT = 99.0


def lay_turns(F, paths, seed=SEED):
    """turn apexes (x, y) along every recorded rider path (traffic.simulate's `paths`, sorted by rider)"""
    g = F.g
    rng = np.random.default_rng(seed)
    rid = paths[:, 0].astype(np.int64)
    starts = np.r_[0, np.nonzero(np.diff(rid))[0] + 1]
    ends = np.r_[starts[1:], len(rid)]
    skill = np.exp(rng.normal(0, SKILL_SIG, rid.max() + 1))
    phase0 = rng.uniform(0, 1, rid.max() + 1)
    a_v = T.STEP / V_RELAX
    out_x, out_y = [], []
    for a, b in zip(starts, ends):
        if b - a < 2:
            continue
        p = paths[a:b]
        x, y, hx, hy = p[:, 1], p[:, 2], p[:, 3], p[:, 4]
        rr, cc = g.cell(x, y)
        z = F.z[np.clip(rr, 0, g.H - 1) * g.W + np.clip(cc, 0, g.W - 1)]
        s = np.r_[0.0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
        drop = np.r_[np.maximum(z[:-1] - z[1:], 0) / T.STEP, 0.0]   # the rider's own drop, not the fall line's
        v2, _ = lfilter([a_v], [1, a_v - 1], drop, zi=[(1 - a_v) * drop[0]])
        lam = np.clip(LAM_REF * v2 / TAN_REF * skill[rid[a]], LAM_MIN, LAM_MAX)
        turns = np.r_[0.0, np.cumsum(np.diff(s) / lam[:-1])] + phase0[rid[a]]   # d(turns)/ds = 1 / lam
        kk = np.arange(math.ceil(turns[0]), math.floor(turns[-1]) + 1)
        if not len(kk):
            continue
        si = np.interp(kk, turns, s)
        ix = np.minimum(np.searchsorted(s, si, side="right") - 1, len(s) - 1)
        off = np.where(kk % 2 == 0, APEX_OFF, -APEX_OFF) * lam[ix]
        out_x.append(np.interp(si, s, x) - hy[ix] * off)
        out_y.append(np.interp(si, s, y) + hx[ix] * off)
    if not out_x:
        return np.zeros(0), np.zeros(0)
    return np.concatenate(out_x), np.concatenate(out_y)


def turn_count(g, ax, ay):
    """turns per traffic cell, blurred over TURN_KERNEL"""
    rr, cc = g.cell(ax, ay)
    ok = g.inside(rr, cc)
    c = np.bincount(rr[ok] * g.W + cc[ok], None, g.H * g.W).reshape(g.H, g.W).astype(np.float32)
    return ndimage.gaussian_filter(c, TURN_KERNEL / T.RES)


def run_term_grid(F, terms, open_term=1.0):
    """per traffic cell, the share of the turn field kept: the nearest run's term inside its ridden width (none on a
    cat track), fading to the open snow's (`open_term`, a number or a grid) over FIELD_FADE past FIELD_SPILL beyond
    the width"""
    g, S = F.g, F.S
    open_term = np.broadcast_to(np.asarray(open_term, np.float64), (g.H, g.W)).ravel()
    if S is None:
        return open_term.reshape(g.H, g.W).astype(np.float32)
    k = F.near
    t = np.where(S["kind"][k] == 1, 0.0, np.asarray(terms, np.float64)[S["run"][k]])
    edge = S["hw"][k] + FIELD_SPILL
    w = smoothstep(edge, edge + FIELD_FADE, F.near_d)
    return (t + (open_term - t) * w).reshape(g.H, g.W).astype(np.float32)


def area_term_grid(F, terms):
    """per traffic cell, the largest term of the area runs over it (OSM polygons: a bowl), 0 off them and under an area
    with a term of 0. Areas of another piste type or with no ring (under 4 points) are left out"""
    g = F.g
    out = np.zeros((g.H, g.W), np.float32)
    for r, t in zip(F.runs, terms):
        if not r.get("area") or r.get("pisteType") or len(r["points"]) < 4:
            continue
        img = Image.new("L", (g.W, g.H), 0)
        ImageDraw.Draw(img).polygon([((p[0] - g.x0) / T.RES, (g.yT - p[1]) / T.RES) for p in r["points"]], fill=1)
        np.maximum(out, np.asarray(img, np.float32) * t, out=out)
    return out


def lift_maze_grid(g, lifts):
    """0 in a lift's queue round its lowest station, rising to 1 over LIFT_MAZE_FADE"""
    near = np.zeros((g.H, g.W), bool)
    for lift in lifts:
        st = lift.get("stations") or []
        if len(st) < 2:
            continue
        x, y = min(st, key=lambda s: s[2])[:2]
        rr, cc = g.cell(np.array([x]), np.array([y]))
        if g.inside(rr, cc)[0]:
            near[rr[0], cc[0]] = True
    if not near.any():
        return np.ones((g.H, g.W), np.float32)
    d = ndimage.distance_transform_edt(~near) * T.RES
    return smoothstep(LIFT_MAZE, LIFT_MAZE + LIFT_MAZE_FADE, d).astype(np.float32)


def to_mask_grid(a, g, shape, res):
    """a traffic-grid field on the mask grid (`shape` cells of `res` m from the same south-west corner), linear"""
    k = int(round(T.RES / res))
    up = ndimage.zoom(a, k, order=1, grid_mode=True, mode="nearest")
    return up[up.shape[0] - shape[0]:, :shape[1]]


def build_moguls(F, paths, ground, terms, lifts, res, log=print):
    """the mogul strength 0..1 on the mask grid. F, paths: build_traffic's field and recorded paths (None: no riders,
    no bumps); ground: the slope window times the open snow on the mask grid; terms: moguls.run_turn_term per run"""
    t0 = time.time()
    if F is None or paths is None or not len(paths):
        log("  moguls: no riders, none")
        return np.zeros(ground.shape, np.float32)
    ax, ay = lay_turns(F, paths)
    t1 = time.time()
    maze = lift_maze_grid(F.g, lifts)
    keep = to_mask_grid(run_term_grid(F, terms) * maze, F.g, ground.shape, res)
    count = to_mask_grid(turn_count(F.g, ax, ay), F.g, ground.shape, res)
    could = (ground > COULD_BUMP) & (count > T.RIDDEN_C)
    ref = max(float(np.percentile(count[could], REF_PCT)) if could.any() else 1.0, 1e-6)
    saturate = lambda c: 1 - np.exp(-np.sqrt(np.maximum(c, 0) / ref))
    mog = saturate(count) * ground * keep
    area = area_term_grid(F, terms)
    seeded = could & (keep > 0)
    if area.any() and seeded.any():
        seed = float(np.percentile(count[seeded], AREA_PCT))
        inside = to_mask_grid(ndimage.gaussian_filter((area > 0).astype(np.float32), TURN_KERNEL / T.RES), F.g, ground.shape, res)
        area_keep = to_mask_grid(run_term_grid(F, terms, np.where(area > 0, area, 1.0)) * maze, F.g, ground.shape, res)
        mog = np.maximum(mog, saturate(seed * inside) * ground * area_keep)
        log(f"  moguls: {int((area > 0).sum() * T.RES * T.RES / 1e4)} ha of area runs seeded at {seed / ref:.2f} turn ref")
    mog = np.clip(mog, 0, 1).astype(np.float32)
    f = mog > FIELD
    log(f"  moguls: {len(ax)} turns from {len(np.unique(paths[:, 0]))} riders, turn ref {ref:.2f}; fields "
        f"{f.sum() * res * res / 1e4:.1f} ha, mean {mog[f].mean() if f.any() else 0:.2f}; "
        f"{t1 - t0:.1f} s turns, {time.time() - t1:.1f} s grid")
    return mog
