"""FEAT-684 level c: an erosion and deposition sim of the bumps on one field (not for merging).

python research/feat-684/levelc.py <pack> <turns.npz> <strength.npz> <out dir> [passes]

On a RES m grid over BOX, a bump height b (m, over the pack's own ground) starts flat. Each pass is one rider: a path
from the traffic map's riders that crosses the box (drawn with replacement, so busy lines are ridden more), with a turn
every lam m (one turn per bump), apexes A_K * lam either side of the path. Bahr et al. 2009: a turn scrapes the downhill
side of a bump and piles the snow on the uphill side of the next one, about A_SCRAPE (1 cm) a turn; once there are
bumps, riders turn on their downhill side, which orders the field. So each apex is placed, within +-30% of the planned
spot along the path, where b falls away downhill fastest (plus noise, so a flat field gets random turns); it scrapes
A_SCRAPE (a Gaussian SIG_SCRAPE m footprint) times the level a strength, and the same volume lands DEP_K * lam down the
fall line. Every SETTLE passes the snow settles (a light blur) and faces steeper than REPOSE relax.
"""
import json, math, os, sys, time
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "pipeline"))
import turns as U   # noqa: E402
T = U.T
from pack_geom import Heights   # noqa: E402

BOX = (-700.0, 100.0, -300.0, 350.0)   # Milt's Face and the face beside it, x0, y0, x1, y1
RES = 0.5
A_SCRAPE = 0.01      # m a turn (Bahr: "about 1 cm or so for hard-packed snow")
SIG_SCRAPE = 0.75    # m: a turn's skid footprint
DEP_K = 0.5          # the scraped snow lands this many lam down the fall line (the next bump's uphill side)
A_K = 0.2            # apex off the path, times lam
SEARCH = 0.3         # +-, times lam: how far a rider moves a turn to the downhill side of a bump
FEEDBACK = 40.0      # the downhill-face preference against the noise (per unit of b's slope)
SETTLE, SETTLE_SIG = 200, 0.35   # passes between settles, and the blur (cells)
REPOSE = 0.7         # the steepest a bump's own face holds (tan, over the ground's slope)
LAM_MED, LAM_SIG = 5.0, 0.15
LATERAL = float(os.environ.get("LATERAL", 3.0))   # m: sigma of a pass's sideways offset from its traffic path (0: the path itself)
SIDE = float(os.environ.get("SIDE", 0.3))   # +-, times lam: how far sideways a rider moves a turn toward a bump's downhill face


def kernel(sig):
    r = int(math.ceil(3 * sig / RES))
    a = (np.arange(-r, r + 1) * RES)
    k = np.exp(-(a[:, None] ** 2 + a[None, :] ** 2) / (2 * sig * sig))
    return r, k / k.max()


def main(pack, npz, snpz, outdir, passes=6000):
    passes = int(passes)
    os.makedirs(outdir, exist_ok=True)
    meta = json.load(open(os.path.join(pack, "meta.json"), encoding="utf-8"))
    feats = json.load(open(os.path.join(pack, "features.json"), encoding="utf-8"))
    F = T.Field(pack, meta, feats); g = F.g
    x0, y0, x1, y1 = BOX
    W, H = int((x1 - x0) / RES), int((y1 - y0) / RES)
    base = Heights(pack, meta).window(x0, y1, W, H, RES).astype(np.float64)
    # the level a strength, nearest 4 m cell
    st = np.load(snpz)["turns"]
    xs = x0 + (np.arange(W) + 0.5) * RES; ys = y1 - (np.arange(H) + 0.5) * RES
    XX, YY = np.meshgrid(xs, ys)
    rr, cc = g.cell(XX, YY)
    strength = st[rr, cc].astype(np.float64)
    # the fall line over 30 m (as the game measures it), per cell
    from scipy import ndimage
    zs = ndimage.gaussian_filter(base, 8 / RES, mode="nearest")
    gr, gc = np.gradient(zs, RES)
    fx, fy = -gc, gr   # downhill (row 0 = north: d/dy = -d/drow)
    fl = np.maximum(np.hypot(fx, fy), 1e-6); fx, fy = fx / fl, fy / fl
    # the riders who cross the box
    t0 = time.time()
    P, _ = U.simulate_paths(F)
    inb = (P[:, 1] >= x0) & (P[:, 1] < x1) & (P[:, 2] >= y0) & (P[:, 2] < y1)
    P = P[inb]
    rid = P[:, 0].astype(np.int64)
    starts = np.r_[0, np.nonzero(np.diff(rid))[0] + 1]; ends = np.r_[starts[1:], len(rid)]
    paths = [(P[a:b, 1], P[a:b, 2]) for a, b in zip(starts, ends) if b - a >= 4]
    t_paths = time.time() - t0
    rng = np.random.default_rng(684)
    b = np.zeros((H, W))
    rs, ks = kernel(SIG_SCRAPE)
    snaps, log = {}, []
    t1 = time.time()
    for n in range(1, passes + 1):
        px, py = paths[rng.integers(len(paths))]
        s = np.r_[0.0, np.cumsum(np.hypot(np.diff(px), np.diff(py)))]
        q = np.arange(0, s[-1], RES)
        cx, cy = np.interp(q, s, px), np.interp(q, s, py)
        tx, ty = np.gradient(cx), np.gradient(cy); tl = np.maximum(np.hypot(tx, ty), 1e-9); tx, ty = tx / tl, ty / tl
        lam = float(np.clip(LAM_MED * math.exp(rng.normal(0, LAM_SIG)), 4, 7))
        off = rng.normal(0, LATERAL)
        cx, cy = cx - ty * off, cy + tx * off
        gbr, gbc = np.gradient(b, RES)
        # b's slope down the fall line at each cell: negative on a bump's downhill face
        dU = gbc * fx - gbr * fy
        nxt = rng.uniform(0, lam)
        edge = 1.0 if rng.uniform() < 0.5 else -1.0
        while nxt < q[-1]:
            lo, hi = max(0.0, nxt - SEARCH * lam), min(q[-1], nxt + SEARCH * lam)
            i0, i1 = int(lo / RES), int(hi / RES) + 1
            i = np.arange(i0, min(i1, len(q)))
            sides = np.arange(-SIDE * lam, SIDE * lam + 1e-6, 1.0) if SIDE > 0 else np.zeros(1)
            i = np.repeat(i, len(sides)); e = edge * A_K * lam + np.tile(sides, len(i) // len(sides))
            ax = cx[i] - ty[i] * e; ay = cy[i] + tx[i] * e
            c = ((ax - x0) / RES).astype(int); r = ((y1 - ay) / RES).astype(int)
            ok = (c >= rs) & (c < W - rs) & (r >= rs) & (r < H - rs)
            if ok.any():
                i, ax, ay, c, r = i[ok], ax[ok], ay[ok], c[ok], r[ok]
                score = -FEEDBACK * dU[r, c] + rng.normal(0, 1, len(i))
                j = int(np.argmax(score))
                rc, cc_ = r[j], c[j]
                a = A_SCRAPE * strength[rc, cc_]
                if a > 0:
                    b[rc - rs:rc + rs + 1, cc_ - rs:cc_ + rs + 1] -= a * ks
                    d = DEP_K * lam
                    dr = int(round(rc - fy[rc, cc_] * d / RES)); dc = int(round(cc_ + fx[rc, cc_] * d / RES))
                    if rs <= dr < H - rs and rs <= dc < W - rs:
                        b[dr - rs:dr + rs + 1, dc - rs:dc + rs + 1] += a * ks
                nxt = i[j] * RES + lam
            else:
                nxt += lam
            edge = -edge
        if n % SETTLE == 0:
            b = ndimage.gaussian_filter(b, SETTLE_SIG)
            for _ in range(3):   # relax faces steeper than REPOSE
                gbr, gbc = np.gradient(b, RES)
                over = np.hypot(gbr, gbc) > REPOSE
                if not over.any():
                    break
                b = np.where(over, ndimage.uniform_filter(b, 3), b)
        if n in (100, 300, 1000, 3000, 6000, 10000, 20000) or n == passes:
            snaps[n] = b.copy()
            fld = strength > 0.3
            log.append(dict(passes=n, s=round(time.time() - t1, 1), rms=round(float(b[fld].std()), 3),
                            p99_abs=round(float(np.percentile(np.abs(b[fld] - b[fld].mean()), 99)), 3)))
            print(log[-1], flush=True)
    t_sim = time.time() - t1
    np.savez_compressed(os.path.join(outdir, "levelc.npz"), base=base, strength=strength, fx=fx, fy=fy,
                        **{f"b{k}": v.astype(np.float32) for k, v in snaps.items()})
    json.dump(dict(box=BOX, res=RES, cells=W * H, paths=len(paths), t_paths=round(t_paths, 1), t_sim=round(t_sim, 1),
                   ms_per_pass=round(1000 * t_sim / passes, 2), log=log), open(os.path.join(outdir, "levelc.json"), "w"), indent=1)
    print("paths", len(paths), "sim %.1f s, %.2f ms a pass" % (t_sim, 1000 * t_sim / passes))


if __name__ == "__main__":
    main(*sys.argv[1:])
