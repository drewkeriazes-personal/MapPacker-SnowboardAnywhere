"""Q4: the turn lines' mean direction against the fall line the game's bumps follow (MOGUL_FALL_D 30 m differences)"""
import json, math, os, sys
import numpy as np
from scipy import ndimage
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pipeline"))
import traffic as T
pack, npz, sdir = sys.argv[1:4]
meta = json.load(open(os.path.join(pack, "meta.json"), encoding="utf-8")); feats = json.load(open(os.path.join(pack, "features.json"), encoding="utf-8"))
F = T.Field(pack, meta, feats); g = F.g
R = np.load(npz); st = np.load(os.path.join(sdir, "strength.npz"))
z = F.z.reshape(g.H, g.W).astype(np.float64)
d = int(round(30 / T.RES))   # the game's +-30 m central difference
zp = np.pad(z, d, mode="edge")
fx = -(zp[d:-d, 2 * d:] - zp[d:-d, :-2 * d]) / 60; fy = -(zp[:-2 * d, d:-d] - zp[2 * d:, d:-d]) / 60
for name in ("main", "turns"):
    sel = st[name] > 0.05
    a = np.degrees(np.abs(np.arctan2(R["dirx"] * fy - R["diry"] * fx, R["dirx"] * fx + R["diry"] * fy)))[sel]
    print(name, "fields: line vs fall line, deg p50 %.0f p75 %.0f p90 %.0f; share over 20 deg %.2f" % (*np.percentile(a, [50, 75, 90]), (a > 20).mean()))
