"""FEAT-684: mogul strength three ways on a pack, numbers and plan views (not for merging).

python research/feat-684/analyze.py <pack> <turns.npz> <out dir>

  main  : the pack's own moguls/ tiles (run score painted along the corridor), averaged to 4 m
  f607  : main with each run's lift-top term swapped for FEAT-607's density term (build-order.md Q4), cell by cell
          through the nearest scoring run (an approximation of repainting)
  turns : turn density, saturated like traffic.encode, times moguls.slope_window, the open snow (no corduroy, canopy,
          rock or scree) and the grooming reports' term of the nearest run
"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "pipeline"))
import traffic as T   # noqa: E402
from moguls import slope_window, soften_mask   # noqa: E402

BOXES = {"steep-and-deep": (1450, -4100, 2050, -3050), "milts-face": (-850, -50, -150, 500),
         "prima": (-950, 1350, -200, 2850), "inner-mongolia": (2800, -1200, 3600, 0)}
RUNS = {"steep-and-deep": ["Steep And Deep"], "milts-face": ["Milt's Face"],
        "prima": ["Prima - Middle", "Prima - Lower", "Prima Cornice", "Prima - Brown's Face"],
        "inner-mongolia": ["Inner Mongolia Bowl"]}
FIELD = 0.05   # strength over which a cell is a mogul field (build_pack.py's own log line)


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def read_set(pack, meta, kind, g, k, channels):
    m = meta[kind]; n = m["tileSize"]
    Hp, Wp = m["tilesY"] * n, m["tilesX"] * n
    a = np.zeros((Hp, Wp, len(channels)), np.float32)
    for ty in range(m["tilesY"]):
        for tx in range(m["tilesX"]):
            p = os.path.join(pack, kind, f"{tx}_{ty}.png")
            if os.path.isfile(p):
                im = np.asarray(Image.open(p).convert("RGBA" if len(channels) > 1 else "L"))
                r0 = (m["tilesY"] - 1 - ty) * n
                a[r0:r0 + n, tx * n:(tx + 1) * n] = (im[..., channels] if im.ndim == 3 else im[..., None]) / 255.0
    a = a[Hp - g.H * k:, :g.W * k]
    return a.reshape(g.H, k, g.W, k, -1).mean((1, 3))


def groom_term(frac):
    """moguls.run_mogul_score's grooming term"""
    if frac is None:
        return 0.7
    return 1.0 if frac <= 0 else 0.6 if frac <= 0.1 else 0.3 if frac <= 0.3 else 0.0


def main(pack, npz, outdir):
    os.makedirs(outdir, exist_ok=True)
    meta = json.load(open(os.path.join(pack, "meta.json"), encoding="utf-8"))
    feats = json.load(open(os.path.join(pack, "features.json"), encoding="utf-8"))
    runs = feats["runs"]
    F = T.Field(pack, meta, feats)
    g = F.g
    R = np.load(npz)
    k = int(round(T.RES / meta["mask"]["res"]))
    mask = read_set(pack, meta, "mask", g, k, [0, 1, 2, 3])
    rock, scree, groomed, canopy = (mask[..., i] for i in range(4))
    main_m = read_set(pack, meta, "moguls", g, k, [0])[..., 0]
    z = F.z.reshape(g.H, g.W).astype(np.float64)
    gr, gc = np.gradient(z, T.RES)
    slope_deg = np.degrees(np.arctan(np.hypot(gr, gc)))
    win = slope_window(slope_deg)
    nights = max([r.get("groomNights") or 0 for r in runs]) or None
    S = F.S
    near_run = S["run"][F.near].reshape(g.H, g.W)
    near_on = (F.near_d < S["reach"][F.near]).reshape(g.H, g.W)
    gt = np.array([groom_term(None if nights is None else (r.get("groomNights") or 0) / nights) for r in runs])
    groom_rep = np.where(near_on, gt[near_run], 1.0)
    open_ = soften_mask(canopy <= 0.35, T.RES) * (1 - np.clip(groomed, 0, 1)) * (1 - np.clip(np.maximum(rock, scree), 0, 1))

    # turns: saturate like traffic.encode (c_ref the 90th percentile of the cells that could bump)
    C = R["count"]
    cand = (win > 0.5) & (open_ > 0.5) & (C > T.RIDDEN_C)
    cref = float(np.percentile(C[cand], 90))
    sat = 1 - np.exp(-np.sqrt(np.maximum(C, 0) / cref))
    turns = np.clip(sat * win * open_ * groom_rep, 0, 1)

    # FEAT-607: the lift-top term swapped for the density term, per run, through the nearest scoring run line
    rgb, _ = T.read_traffic(pack, meta)
    den = rgb[..., 2].astype(np.float32) / 255
    lift_tops = [(s[0], s[1]) for l in feats["lifts"] for s in l["stations"]]
    ratio = np.ones(len(runs))
    for i, r in enumerate(runs):
        p = np.asarray([q[:2] for q in r["points"]])
        if len(p) < 2 or not r.get("mogulScore"):
            continue
        rr, cc = g.cell(p[:, 0], p[:, 1]); ok = g.inside(rr, cc)
        if not ok.any():
            continue
        d = float(np.percentile(den[rr[ok], cc[ok]], 75))
        top = max(r["points"], key=lambda q: q[2])
        t_old = 1.0 if any(math.hypot(top[0] - x, top[1] - y) < 150 for x, y in lift_tops) else 0.8
        t_new = 0.8 + 0.2 * float(smooth(0.3, 0.7, d))
        sc = r["mogulScore"]
        ratio[i] = min(1.0, sc / t_old * t_new) / sc if sc < 1 else min(1.0, t_new / t_old)
    f607 = np.clip(main_m * ratio[near_run], 0, 1)

    # between runs: cells past every run's ridden half-width (plus the 2 m spill)
    off_corr = (F.near_d > S["hw"][F.near] + 2.0).reshape(g.H, g.W)
    ha = T.RES * T.RES / 1e4
    stats = {}
    for name, m in (("main", main_m), ("f607", f607), ("turns", turns)):
        f = m > FIELD
        stats[name] = dict(ha=round(float(f.sum() * ha), 1), mean=round(float(m[f].mean()), 3),
                           ha_strong=round(float((m > 0.3).sum() * ha), 1),
                           ha_between=round(float((f & off_corr).sum() * ha), 1))
    fm, ft = main_m > FIELD, turns > FIELD
    stats["iou_main_turns"] = round(float((fm & ft).sum() / max((fm | ft).sum(), 1)), 3)
    stats["corr_main_turns_on_union"] = round(float(np.corrcoef(main_m[fm | ft], turns[fm | ft])[0, 1]), 3)
    stats["cref"] = round(cref, 3)

    # the phase check: raw (unblurred) cells, R against the random walk's 1/sqrt(n)
    A = R["apex"]
    rr, cc = g.cell(A[:, 0].astype(np.float64), A[:, 1].astype(np.float64)); ok = g.inside(rr, cc)
    f = (rr * g.W + cc)[ok]; A = A[ok]
    fx, fy = F.fall[0, f], F.fall[1, f]; fl = np.maximum(np.hypot(fx, fy), 1e-6)
    ph = 2 * math.pi * (A[:, 0] * fx / fl + A[:, 1] * fy / fl) / A[:, 3]
    n = np.bincount(f, None, g.H * g.W); pc = np.bincount(f, np.cos(ph), g.H * g.W); ps = np.bincount(f, np.sin(ph), g.H * g.W)
    sel = (n >= 20) & (turns.ravel() > FIELD)
    Rr = np.hypot(pc[sel], ps[sel]) / n[sel]
    stats["phase"] = dict(cells=int(sel.sum()), R_median=round(float(np.median(Rr)), 3),
                          random_walk_median=round(float(np.median(np.sqrt(math.pi / 4 / n[sel]))), 3),
                          R_p95=round(float(np.percentile(Rr, 95)), 3))

    # per area: the runs named, inside their box
    lam, coh = R["lam"], R["coh"]
    per = {}
    for name, (x0, y0, x1, y1) in BOXES.items():
        c0, c1 = int((x0 - g.x0) / T.RES), int(math.ceil((x1 - g.x0) / T.RES))
        r0, r1 = int((g.yT - y1) / T.RES), int(math.ceil((g.yT - y0) / T.RES))
        b = np.s_[r0:r1, c0:c1]
        row = {}
        for nm, m in (("main", main_m), ("f607", f607), ("turns", turns)):
            fb = m[b] > FIELD
            row[nm] = dict(ha=round(float(fb.sum() * ha), 2), mean=round(float(m[b][fb].mean()) if fb.any() else 0, 2),
                           between_ha=round(float((fb & off_corr[b]).sum() * ha), 2))
        ft = turns[b] > FIELD
        row["lam_m"] = [round(float(v), 2) for v in np.percentile(lam[b][ft], [10, 50, 90])] if ft.any() else None
        row["line_coherence"] = [round(float(v), 2) for v in np.percentile(coh[b][ft], [10, 50, 90])] if ft.any() else None
        row["turns_per_100m2"] = round(float(C[b][ft].mean() / (T.RES * T.RES) * 100), 1) if ft.any() else 0
        row["scores"] = {r["name"]: r.get("mogulScore") for r in runs if r.get("name") in RUNS[name]}
        per[name] = row
        view(os.path.join(outdir, f"feat-684-{name}.png"), z[b], {"main": main_m[b], "FEAT-607": f607[b], "turns": turns[b]},
             lam[b], R["dirx"][b], R["diry"][b], coh[b], runs, (x0, y0, x1, y1), g, (r0, c0))
    stats["areas"] = per
    json.dump(stats, open(os.path.join(outdir, "stats.json"), "w"), indent=1)
    np.savez_compressed(os.path.join(outdir, "strength.npz"), main=main_m, f607=f607, turns=turns)
    print(json.dumps(stats, indent=1))


def hillshade(z):
    gy, gx = np.gradient(np.nan_to_num(z, nan=np.nanmean(z)), T.RES)
    nz = 1 / np.sqrt(1 + gx ** 2 + gy ** 2)
    return np.clip(nz * (math.sin(math.radians(40)) + math.cos(math.radians(40)) * (gx * -0.707 + gy * -0.707)), 0, 1)


def panel(base, m, scale):
    col = np.array([200, 40, 120], np.float64)
    a = np.clip(m * 1.2, 0, 0.9)[..., None]
    img = (base * (1 - a) + col * a).clip(0, 255).astype(np.uint8)
    return Image.fromarray(img).resize((img.shape[1] * scale, img.shape[0] * scale), Image.NEAREST)


def view(path, z, fields, lam, dx, dy, coh, runs, box, g, rc0, scale=2):
    """one picture per area: a strength panel each (magenta over the hillshade, run lines white), then the turn length
    (blue 4 m .. yellow 7 m) with the line direction ticks, as long as their coherence"""
    x0, y0, x1, y1 = box
    base = (0.35 + 0.65 * hillshade(z))[..., None] * np.array([225, 230, 240])
    r0, c0 = rc0
    px = lambda x, y: ((x - (g.x0 + c0 * T.RES)) / T.RES * scale, ((g.yT - r0 * T.RES) - y) / T.RES * scale)
    panels = []
    for label, m in fields.items():
        im = panel(base, m, scale)
        panels.append((label, im))
    t = np.clip((lam - 4) / 3, 0, 1)[..., None]
    lc = np.array([40, 80, 220]) * (1 - t) + np.array([240, 200, 30]) * t
    a = np.where(fields["turns"] > FIELD, 0.75, 0.0)[..., None]
    im = Image.fromarray((base * (1 - a) + lc * a).clip(0, 255).astype(np.uint8))
    im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
    d = ImageDraw.Draw(im)
    step = 6
    for rr in range(step // 2, lam.shape[0], step):
        for cc in range(step // 2, lam.shape[1], step):
            if fields["turns"][rr, cc] <= FIELD:
                continue
            L = 20 * coh[rr, cc]
            ax, ay = (cc + 0.5) * scale, (rr + 0.5) * scale
            d.line([(ax, ay), (ax + dx[rr, cc] * L, ay - dy[rr, cc] * L)], fill=(20, 20, 20), width=2)
    panels.append(("turn length + lines", im))
    for _, im in panels:
        d = ImageDraw.Draw(im)
        for r in runs:
            p = [px(q[0], q[1]) for q in r["points"]]
            if len(p) > 1:
                d.line(p, fill=(255, 255, 255), width=1)
    W = sum(im.width for _, im in panels) + 6 * (len(panels) - 1)
    out = Image.new("RGB", (W, panels[0][1].height + 24), (255, 255, 255))
    x = 0
    for label, im in panels:
        out.paste(im, (x, 24)); ImageDraw.Draw(out).text((x + 4, 6), label, fill=(0, 0, 0)); x += im.width + 6
    out.save(path, optimize=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
