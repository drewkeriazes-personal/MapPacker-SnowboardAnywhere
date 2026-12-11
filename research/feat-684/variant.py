"""a copy of the pack whose moguls/ tiles are the turn field's strength (level a), and compare spots looking down the
four fields, for the Unity stills (SnowboardAnywhere_Unity tools/unity_spots.mjs --packs <dir> --compare <dir>)"""
import json, math, os, shutil, sys
import numpy as np
from PIL import Image
from scipy import ndimage
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pipeline"))
import traffic as T
pack, snpz, out_packs, out_spots = sys.argv[1:5]
meta = json.load(open(os.path.join(pack, "meta.json"), encoding="utf-8"))
g = T.Grid(meta); m = meta["moguls"]; n = m["tileSize"]; k = int(round(T.RES / m["res"]))
turns = np.load(snpz)["turns"]
up = np.clip(ndimage.zoom(turns, k, order=1), 0, 1)
dst = os.path.join(out_packs, os.path.basename(os.path.normpath(pack)))
if not os.path.isdir(dst):
    shutil.copytree(pack, dst)
Hp, Wp = m["tilesY"] * n, m["tilesX"] * n
full = np.zeros((Hp, Wp), np.uint8)
full[Hp - up.shape[0]:, :up.shape[1]] = np.rint(up * 255).astype(np.uint8)
for ty in range(m["tilesY"]):
    for tx in range(m["tilesX"]):
        r0 = (m["tilesY"] - 1 - ty) * n
        Image.fromarray(full[r0:r0 + n, tx * n:(tx + 1) * n], "L").save(os.path.join(dst, "moguls", f"{tx}_{ty}.png"), optimize=True)
print("variant", dst)
# spots: 30 m uphill of each area's strongest smoothed cell, looking down the fall line at -18 degrees
z = T.read_heights(pack, meta, g).astype(np.float64)
zs = ndimage.gaussian_filter(np.nan_to_num(z, nan=np.nanmean(z)), 30 / T.RES / 2)
gr, gc = np.gradient(zs, T.RES)
sm = ndimage.gaussian_filter(turns, 3)
boxes = {"feat684-steep-and-deep": (1450, -4100, 2050, -3050), "feat684-milts-face": (-700, 100, -300, 350),
         "feat684-prima": (-800, 1400, -500, 2400), "feat684-inner-mongolia": (2900, -1100, 3500, -100)}
for name, (x0, y0, x1, y1) in boxes.items():
    c0, c1 = int((x0 - g.x0) / T.RES), int((x1 - g.x0) / T.RES); r0, r1 = int((g.yT - y1) / T.RES), int((g.yT - y0) / T.RES)
    r, c = np.unravel_index(np.argmax(sm[r0:r1, c0:c1]), (r1 - r0, c1 - c0)); r += r0; c += c0
    fx, fy = -gc[r, c], gr[r, c]; l = math.hypot(fx, fy); fx, fy = fx / l, fy / l
    x = g.x0 + (c + 0.5) * T.RES - 30 * fx; y = g.yT - (r + 0.5) * T.RES - 30 * fy
    h = math.degrees(math.atan2(fx, fy)) % 360
    os.makedirs(os.path.join(out_spots, name), exist_ok=True)
    spot = {"name": f"FEAT-684 {name[8:]}: down the turn field", "game": {"x": round(x, 1), "y": round(y, 1)}, "weather": "clear",
            "views": [{"id": "down", "heading": round(h, 1), "pitch": -18.0, "fov": 62.6, "x": round(x, 1), "y": round(y, 1), "h": round(h, 1)}]}
    json.dump(spot, open(os.path.join(out_spots, name, "spot.json"), "w"), indent=1)
    print(name, spot["game"], round(h))
