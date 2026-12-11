"""FEAT-684 prototype: a turn field from the traffic map's riders (not for merging).

python research/feat-684/turns.py <pack> <out.npz>

Runs traffic.simulate's riders unchanged (same seed, same rng stream, so the same paths as the traffic map) but keeps
each rider's path, then lays turns along it: one turn per bump, a turn every `lam` m of path, apexes alternating edge,
`lam` from a speed proxy (l ~ v^2/g, Bahr et al. 2009) clamped to the game's 4 to 7 m. Accumulates on the traffic grid:
turn count, mean turn length, line direction and its coherence, and the turn phase down the fall line and its coherence.
"""
import hashlib, json, math, os, sys, time
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pipeline"))
import traffic as T   # noqa: E402

LAM_MIN, LAM_MAX = 4.0, 7.0   # m: the game's MOGUL_TURN_MIN / MAX (Moguls.cs:14)
LAM_REF, TAN_REF = 5.7, math.tan(math.radians(25))   # Bahr's 5.7 m at a 25 degree pitch
V_RELAX = 30.0                # m: the speed proxy relaxes to the local slope's over this much path
SKILL_SIG = 0.15              # per-rider spread of turn length (ski length, ability)
RIDE_SAMPLE = 0.5             # m: the path is walked at this step to place apexes


def simulate_paths(F):
    """traffic.simulate with rider ids: returns per step (rider, x, y, hx, hy, on, kind) before the step is taken.
    Mirrors traffic.py:445-559 line for line (only the recording is added; the rng draws are the same)."""
    g = F.g
    rng = np.random.default_rng(T.SEED)
    st = T.release(F, rng)
    S = F.S
    N = len(st)
    rid = np.arange(N)
    x, y = st[:, 0].copy(), st[:, 1].copy()
    gx, gy = st[:, 2].copy(), st[:, 3].copy()
    going = np.isfinite(gx)
    hx, hy = np.zeros(N), np.full(N, -1.0)
    ux, uy = T.unit(gx - x, gy - y); hx[going], hy[going] = ux[going], uy[going]
    lane = rng.normal(0, 1, N)
    phase = rng.uniform(0, 2 * math.pi, N)
    nl = len(F.bottoms)
    board = rng.uniform(size=(N, max(nl, 1))) < T.BOARD
    if nl:
        board[:, :nl] |= F.last[None, :]
    zmin = np.full(N, np.inf)
    stall = np.zeros(N, np.int32)
    a_lane = T.STEP / T.LANE_L
    bend_k = np.array([T.BEND[0], T.BEND[1], T.BEND[2]])
    rec = []
    for step in range(T.MAX_STEPS):
        if not len(x):
            break
        rr, cc = g.cell(x, y)
        inb = g.inside(rr, cc)
        if not inb.all():
            keep = inb
            x, y, gx, gy, going, hx, hy, lane, phase, board, zmin, stall, rr, cc, rid = (
                v[keep] for v in (x, y, gx, gy, going, hx, hy, lane, phase, board, zmin, stall, rr, cc, rid))
            if not len(x):
                break
        fi = rr * g.W + cc
        z = F.z[fi]
        zmin = np.minimum(zmin, z)
        k = F.near[fi]; d = F.near_d[fi]
        kind = S["kind"][k]
        tx, ty = S["tx"][k], S["ty"][k]
        past = S["end"][k] & ((x - S["x"][k]) * tx + (y - S["y"][k]) * ty > 0)
        on = (d < S["reach"][k]) & ~past
        nx, ny = -ty, tx
        hw, sp = S["hw"][k], S["spread"][k]
        lane_t = np.where(kind == 1, T.LANE_TRACK * np.clip(np.rint(lane), -1, 1) * hw + T.LANE_TRACK_JIT * hw * lane, sp * lane)
        bend = S["bend"][k]
        lane_t = lane_t + S["mid"][k] + np.sign(bend) * np.minimum(1.0, np.abs(bend) * T.BEND_R) * bend_k[kind] * hw
        px = S["x"][k] + nx * lane_t + tx * T.LOOK - x
        py = S["y"][k] + ny * lane_t + ty * T.LOOK - y
        dx, dy = T.unit(px, py)
        fx, fy = F.fall[0, fi], F.fall[1, fi]
        off = (kind == 2) & on
        dx = np.where(off, dx + T.FALL_W * fx, dx); dy = np.where(off, dy + T.FALL_W * fy, dy)
        fl = np.hypot(fx, fy)
        dx = np.where(on, dx, np.where(fl > T.FLAT_FALL, fx, hx)); dy = np.where(on, dy, np.where(fl > T.FLAT_FALL, fy, hy))
        if F.pull is not None:
            pw = F.pull[2, fi]
            use = (pw > 0) & (~on | ((kind == 2) & (np.abs(lane) > 1.0)))
            dx = np.where(use, dx * (1 - pw) + F.pull[0, fi], dx); dy = np.where(use, dy * (1 - pw) + F.pull[1, fi], dy)
        if going.any():
            ex, ey = gx - x, gy - y
            arrived = going & (np.hypot(ex, ey) < T.ARRIVE)
            going = going & ~arrived
            ux, uy = T.unit(ex, ey)
            dx = np.where(going, ux, dx); dy = np.where(going, uy, dy)
        stop = np.zeros(len(x), bool)
        if F.sink is not None and step >= T.MIN_RIDE:
            sid, sd = F.sink[0][fi], F.sink[1][fi]
            take = (sid >= 0) & (board[np.arange(len(x)), np.maximum(sid, 0)] | ~on) & ~going
            if take.any():
                board[np.nonzero(take)[0], sid[take]] = True
                bx = np.array([b[0] for b in F.bottoms])[np.maximum(sid, 0)]
                by = np.array([b[1] for b in F.bottoms])[np.maximum(sid, 0)]
                ux, uy = T.unit(bx - x, by - y)
                w = np.where(take, 1 - sd / T.SINK_R, 0.0)
                dx, dy = dx * (1 - w) + ux * w, dy * (1 - w) + uy * w
                stop |= take & (sd < T.SINK_STOP)
        dx, dy = T.unit(dx, dy)
        nh = rng.normal(0, T.HEAD_NOISE, len(x))
        hx, hy = T.unit(T.INERTIA * hx + (1 - T.INERTIA) * dx, T.INERTIA * hy + (1 - T.INERTIA) * dy)
        c, s = np.cos(nh), np.sin(nh)
        hx, hy = hx * c - hy * s, hx * s + hy * c
        live = ~stop
        rec.append(np.stack([rid[live], x[live], y[live], hx[live], hy[live], on[live], np.where(on, kind, 3)[live]], 1))
        phase = phase + math.pi * T.STEP / T.TURN_L
        x = x + hx * T.STEP; y = y + hy * T.STEP
        lane = lane * (1 - a_lane) + math.sqrt(2 * a_lane) * rng.normal(0, 1, len(x))
        stop |= z > zmin + T.UPHILL
        stall = np.where(~on & (fl < T.FLAT_FALL), stall + 1, 0)
        stop |= stall > T.STALL_STEPS
        if stop.any():
            keep = ~stop
            x, y, gx, gy, going, hx, hy, lane, phase, board, zmin, stall, rid = (
                v[keep] for v in (x, y, gx, gy, going, hx, hy, lane, phase, board, zmin, stall, rid))
    a = np.concatenate(rec)
    return a[np.lexsort((np.arange(len(a)), a[:, 0]))], N   # by rider, steps in order (stable)


def lay_turns(F, P, seed=684):
    """turn apexes along every rider's path: (x, y, edge, lam, travel x, y, u down the fall line, kind)"""
    g = F.g
    rng = np.random.default_rng(seed)
    rid = P[:, 0].astype(np.int64)
    starts = np.r_[0, np.nonzero(np.diff(rid))[0] + 1]
    ends = np.r_[starts[1:], len(rid)]
    skill = np.exp(rng.normal(0, SKILL_SIG, rid.max() + 1))
    phase0 = rng.uniform(0, 1, rid.max() + 1)
    # the fall line's own slope (tan) and unit direction at each step's cell
    fi = None
    out = []
    zs = F.z
    for a, b in zip(starts, ends):
        if b - a < 2:
            continue
        p = P[a:b]
        x, y = p[:, 1], p[:, 2]
        rr, cc = g.cell(x, y)
        f = rr * g.W + cc
        z = zs[f]
        # path slope over each 4 m step (the rider's own drop, not the fall line's)
        s = np.r_[0.0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
        tan_path = np.r_[np.maximum(z[:-1] - z[1:], 0) / T.STEP, 0.0]
        # v^2 proxy: relaxes to the local pitch over V_RELAX m (speed carries out of a steep pitch into the next)
        a_v = T.STEP / V_RELAX
        v2 = np.empty(len(x)); v = tan_path[0]
        for i, t in enumerate(tan_path):
            v = v + a_v * (t - v); v2[i] = v
        lam = np.clip(LAM_REF * v2 / TAN_REF * skill[rid[a]], LAM_MIN, LAM_MAX)
        # turn count along the path: d(turns)/ds = 1 / lam
        turns = np.r_[0.0, np.cumsum(np.diff(s) / lam[:-1])] + phase0[rid[a]]
        k0, k1 = math.ceil(turns[0]), math.floor(turns[-1])
        if k1 < k0:
            continue
        kk = np.arange(k0, k1 + 1)
        si = np.interp(kk, turns, s)
        ix = np.minimum(np.searchsorted(s, si, side="right") - 1, len(s) - 1)
        ax, ay = np.interp(si, s, x), np.interp(si, s, y)
        tx, ty = p[ix, 3], p[ix, 4]
        edge = np.where(kk % 2 == 0, 1.0, -1.0)
        lk = lam[ix]
        ax, ay = ax - ty * edge * 0.2 * lk, ay + tx * edge * 0.2 * lk   # the apex sits 0.2 lam off the path
        out.append(np.stack([ax, ay, edge, lk, tx, ty, p[ix, 6], np.full(len(kk), rid[a])], 1))
    return np.concatenate(out)


def accumulate(F, A):
    """per cell, blurred like traffic.accumulate: turn count, mean lam, line direction (x, y) and its coherence, and
    the phase down the fall line (a regular field repeats every lam down the fall line) with its coherence"""
    from scipy import ndimage
    g = F.g
    rr, cc = g.cell(A[:, 0], A[:, 1])
    ok = g.inside(rr, cc)
    A, f = A[ok], (rr * g.W + cc)[ok]
    n = g.H * g.W
    fx, fy = F.fall[0, f], F.fall[1, f]
    fl = np.maximum(np.hypot(fx, fy), 1e-6)
    u = A[:, 0] * fx / fl + A[:, 1] * fy / fl
    ph = 2 * math.pi * u / A[:, 3]
    sig = T.KERNEL / T.RES
    blur = lambda w: ndimage.gaussian_filter(np.bincount(f, w, n).reshape(g.H, g.W).astype(np.float32), sig)
    C = blur(np.ones(len(f)))
    L = blur(A[:, 3]); DX = blur(A[:, 4]); DY = blur(A[:, 5]); PC = blur(np.cos(ph)); PS = blur(np.sin(ph))
    # unblurred raw count per cell, for the phase's random-walk check
    raw = np.bincount(f, None, n).reshape(g.H, g.W)
    Cs = np.maximum(C, 1e-9)
    return dict(count=C, raw=raw, lam=L / Cs, dirx=DX / Cs, diry=DY / Cs, coh=np.hypot(DX, DY) / Cs,
                phase=np.arctan2(PS, PC), phase_r=np.hypot(PC, PS) / Cs)


def main(pack, out):
    t0 = time.time()
    meta = json.load(open(os.path.join(pack, "meta.json"), encoding="utf-8"))
    feats = json.load(open(os.path.join(pack, "features.json"), encoding="utf-8"))
    F = T.Field(pack, meta, feats)
    t1 = time.time()
    P, N = simulate_paths(F)
    t2 = time.time()
    A = lay_turns(F, P)
    t3 = time.time()
    R = accumulate(F, A)
    t4 = time.time()
    np.savez_compressed(out, apex=A.astype(np.float32), **R)
    h = hashlib.sha256(np.ascontiguousarray(A.astype(np.float32)).tobytes()).hexdigest()[:16]
    print(f"riders {N}, path steps {len(P)}, turns {len(A)}; field {t1 - t0:.1f} s, riders {t2 - t1:.1f} s, "
          f"turns {t3 - t2:.1f} s, grid {t4 - t3:.1f} s; apex hash {h}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
