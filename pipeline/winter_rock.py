#!/usr/bin/env python3
"""Winter rock (FEAT-874): the ground that stays dark in winter on the mountains round the resort, from satellite photos.

python pipeline/winter_rock.py <slug> <raw_dir> packs/<slug>

Optional: only for a config with `winter_rock`, and it writes only winter-rock.png and the `winterRock` entry of
meta.json. build_pack.py runs it after the cover levels, whose `mid` forest it reads; it also runs on a built pack.

The source is Sentinel-2 L2A (10 m, global) on clear late winter days: `winter_rock.scenes` in the config, each with
its date, the sun's [azimuth, elevation] and its items with the quadrants of the mid ring they cover
("<x><y>", 0 = west / south). gen_manifest.py turns them into crops of the green and short-wave infrared bands.

Per date, on 10 m cells:
  bare   1 - the snow share from the snow index (green - swir) / (green + swir), by the fit of Gascoin et al. 2020
         (doi.org/10.3390/rs12182904). The infrared is 20 m, so ribs blur
  dark   how much darker the cell is in green (10 m) than snow lit the same way: it sharpens the ribs, and counts
         only where the snow index drops a little too, so a shaded snow gully is not rock
Cells the terrain shades (its own slope, or a ridge toward the sun) are unknown on that date. The value is the median
over the dates, so one storm or one thaw does not decide it, and needs MIN_DATES of them; else the cell is unknown and
the reader falls back to steepness. Trees and snow-free valley ground are dark too: the cover's forest is taken out
(not above the treeline, where WorldCover calls some cliffs forest), and below the treeline only steep or bare ground counts.
"""
import glob, json, math, os, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
from cover import heights_at, read_height_set, smoothstep  # noqa: E402

RES = 10.0              # m per cell, Sentinel-2's own
SHADE_RES = 16.0        # m: the mid heights, for slope and shade
FILE = "winter-rock.png"
BOA_OFFSET = 1000       # L2A reflectance is (value - 1000) / 10000 since processing baseline 04.00 (January 2022)
FSC = (2.65, -1.42)     # Gascoin et al. 2020: snow share = 0.5 tanh(a NDSI + b) + 0.5
BARE = (0.2, 0.6)       # bare share that starts and completes rock: fresh snow alone reads up to about 0.3
DARK = (0.85, 0.45)     # green against lit snow where a dark cell starts and completes
DARK_NEEDS = (0.13, 0.33)   # bare share a dark cell needs (clean snow in shade reads up to 0.12), and where it counts in full
SKY = 0.15              # share of the light on flat ground that is sky, not sun
MIN_COS = 0.17          # a slope lit more grazingly than this (about 10 degrees) is unknown
SHADOW_M = 1600         # m of relief a shadow is followed through
MIN_DATES = 2
LEVELS = 32             # steps of the rock share, to keep the file small


def attribution(cfg):
    years = sorted({s["date"][:4] for s in cfg["winter_rock"]["scenes"]})
    return (f"Winter rock: Contains modified Copernicus Sentinel data {', '.join(years)}, "
            "via Microsoft Planetary Computer")


def ramp(x, lo, hi):
    """0 at lo to 1 at hi, linear (hi may be the lower one)"""
    return np.clip((x - lo) / (hi - lo), 0, 1)


def slopes(h, res):
    """(rise per metre east, rise per metre north) of a grid whose row 0 is north"""
    gy, gx = np.gradient(h, res)
    return gx, -gy


def light(h, res, az, el):
    """the cosine of the sun on each cell, and the cells in another cell's shadow"""
    a, e = math.radians(az), math.radians(el)
    gx, gn = slopes(h, res)
    cos = (math.sin(e) - math.cos(e) * (gx * math.sin(a) + gn * math.cos(a))) / np.sqrt(1 + gx ** 2 + gn ** 2)
    cast = np.zeros(h.shape, bool)
    H, W = h.shape
    k, relief = 1, min(SHADOW_M, float(h.max() - h.min()))
    while k * res * math.tan(e) < relief:
        dc, dr = round(math.sin(a) * k), round(-math.cos(a) * k)     # the cell k steps toward the sun
        r0, r1, c0, c1 = max(0, -dr), min(H, H - dr), max(0, -dc), min(W, W - dc)
        if r1 <= r0 or c1 <= c0:
            break
        cast[r0:r1, c0:c1] |= h[r0 + dr:r1 + dr, c0 + dc:c1 + dc] - h[r0:r1, c0:c1] > k * res * math.tan(e) + 3
        k += 1 if k < 60 else 2
    return cos, cast


def finer(a, n):
    """a square grid on n x n cells over the same ground"""
    from scipy import ndimage
    return ndimage.zoom(a.astype(np.float32), n / a.shape[0], order=1, grid_mode=True, mode="nearest")


def scene(raw_dir, date, n):
    """(green, swir) reflectance of one date on the n x n grid, 0 where no crop has data"""
    import tifffile
    out = np.zeros((2, n, n), np.float32)
    q = n // 2
    for f in sorted(glob.glob(os.path.join(raw_dir, "winter", date, "*.tif"))):
        a = tifffile.imread(f)
        a = a if a.shape[0] < 8 else np.moveaxis(a, -1, 0)
        x, y = (int(c) for c in os.path.splitext(f)[0][-2:])
        part = out[:, (1 - y) * q:(2 - y) * q, x * q:(x + 1) * q]
        new = (a[:2] > 0).all(0) & (part[0] == 0)
        part[:, new] = np.maximum((a[:2, new].astype(np.float32) - BOA_OFFSET) / 1e4, 1e-4)
    return out


def date_rock(green, swir, cos, cast, sun_el, snowfield):
    """rock share of one date, NaN where shaded or without data. `snowfield`: open cells to read lit snow's green from"""
    have = green > 0
    with np.errstate(invalid="ignore", divide="ignore"):
        index = (green - swir) / (green + swir)
    bare = 0.5 - 0.5 * np.tanh(FSC[0] * index + FSC[1])
    lit = have & (cos > MIN_COS) & ~cast
    if not (lit & snowfield).any():
        return np.full(green.shape, np.nan, np.float32)
    bright = green / (SKY + (1 - SKY) * np.clip(cos, 0, 1) / math.sin(math.radians(sun_el)))
    bright /= np.percentile(bright[lit & snowfield], 60)
    dark = np.minimum(ramp(bright, *DARK), ramp(bare, *DARK_NEEDS))
    return np.where(lit, np.maximum(ramp(bare, *BARE), dark), np.nan).astype(np.float32)


def combine(rocks):
    """(rock, known) over the dates: the median of the dates that saw the cell, known from MIN_DATES of them"""
    q = np.sort(np.stack(rocks), axis=0)               # NaN sorts last
    n = np.isfinite(q).sum(0)
    lo, hi = np.maximum(n - 1, 0) // 2, n // 2
    at = lambda k: np.take_along_axis(q, np.minimum(k, len(q) - 1)[None], 0)[0]  # noqa: E731
    known = n >= MIN_DATES
    return np.where(known, (at(lo) + at(hi)) / 2, 0).astype(np.float32), known


def ground(h, forest, bare, treeline):
    """(share of each cell where dark means rock, forest that counts), 0..1. No treeline (None): forest anywhere"""
    from scipy import ndimage
    gx, gn = slopes(h, SHADE_RES)
    steep = smoothstep(30, 38, np.degrees(np.arctan(np.hypot(gx, gn))))
    over = lambda lo, hi: 0.0 if treeline is None else smoothstep(treeline + lo, treeline + hi, h)  # noqa: E731
    forest = ndimage.maximum_filter(forest, 3) * (1 - over(-50, 70))
    can = np.maximum(np.maximum(steep, smoothstep(0.3, 0.55, bare)), over(-200, -50))
    return (1 - smoothstep(0.05, 0.3, forest)) * can, forest


def mid_cover(pack_dir, meta, xs, ys):
    """(forest, bare) of the mid cover level at cell centres xs (east) by ys (falling), or None without the level"""
    lv = next((v for v in (meta.get("cover") or {}).get("levels", []) if v["name"] == "mid"), None)
    if lv is None:
        return None
    px = np.asarray(Image.open(os.path.join(pack_dir, lv["file"])), np.float32) / 255
    top = lv["minY"] + lv["h"] * lv["res"]
    return tuple(np.nan_to_num(heights_at((px[..., c], lv["res"], lv["minX"], top), xs, ys)) for c in (0, 2))


def build_winter_rock(pack_dir, raw_dir, cfg, meta, log=print):
    """write winter-rock.png and return the meta entry, or None when the config, the scenes or the cover lack it"""
    if not cfg.get("winter_rock"):
        return None
    half = cfg["mid_ring"]["size_m"] / 2
    n, n16 = int(2 * half / RES), int(2 * half / SHADE_RES)
    c = -half + (np.arange(n16) + 0.5) * SHADE_RES
    hs, cov = read_height_set(pack_dir, meta, "mid"), mid_cover(pack_dir, meta, c, -c)
    scenes = [s for s in cfg["winter_rock"]["scenes"] if glob.glob(os.path.join(raw_dir, "winter", s["date"], "*.tif"))]
    if hs is None or cov is None or len(scenes) < MIN_DATES:
        log(f"  no winter rock: {len(scenes)} dates in raw/<slug>/winter/, mid heights {hs is not None}, "
            f"mid cover {cov is not None}")
        return None
    h = heights_at(hs, c, -c)
    h = np.where(np.isnan(h), np.nanmin(h), h)
    keep, forest = ground(h, *cov, meta.get("treeline"))
    keep, open_ground = finer(keep, n), finer(forest, n) < 0.05

    def one(s):
        cos, cast = light(h, SHADE_RES, *s["sun"])
        r = date_rock(*scene(raw_dir, s["date"], n), finer(cos, n), finer(cast, n) > 0.5, s["sun"][1], open_ground)
        log(f"  {s['date']}: {np.isfinite(r).mean() * 100:.1f}% in sun")
        return r

    with ThreadPoolExecutor(2) as ex:
        rock, known = combine(list(ex.map(one, scenes)))
    rock *= keep
    known |= keep < 0.02                                # forest and valley ground: no rock, whatever the light
    px = np.zeros((n, n, 3), np.uint8)
    px[..., 0] = np.round(np.round(rock * LEVELS) * 255 / LEVELS)
    px[..., 1] = known * 255
    path = os.path.join(pack_dir, FILE)
    Image.fromarray(px, "RGB").save(path, optimize=True)
    log(f"  winter rock {n} x {n} at {RES:g} m from {len(scenes)} dates: rock {rock.mean() * 100:.2f}%, unknown "
        f"{(1 - known.mean()) * 100:.2f}%; {os.path.getsize(path) / 1e6:.2f} MB")
    return {"res": RES, "minX": -half, "minY": -half, "w": n, "h": n, "file": FILE,
            "dates": [s["date"] for s in scenes]}


def add_to(pack_dir, raw_dir, cfg, meta, log=print):
    """the layer and its credit into `meta`; nothing changes without it"""
    entry = build_winter_rock(pack_dir, raw_dir, cfg, meta, log)
    if entry:
        meta["winterRock"] = entry
        meta["attribution"] = [a for a in meta.get("attribution", []) if a != attribution(cfg)] + [attribution(cfg)]
    return entry


def main(argv):
    slug, raw, pack = argv
    from packwriter import stamp_build
    mp = os.path.join(pack, "meta.json")
    with open(mp, encoding="utf-8") as f:
        meta = json.load(f)
    with open(paths.config_path(slug), encoding="utf-8") as f:
        cfg = json.load(f)
    if add_to(pack, raw, cfg, meta):
        stamp_build(meta)
        with open(mp, "w") as f:
            json.dump(meta, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
