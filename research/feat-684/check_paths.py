"""the recorded paths give the pack's own traffic density (B) back: proof the paths are the traffic map's riders"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import turns as U
T = U.T
pack = sys.argv[1]
meta = json.load(open(os.path.join(pack, "meta.json"), encoding="utf-8")); feats = json.load(open(os.path.join(pack, "features.json"), encoding="utf-8"))
F = T.Field(pack, meta, feats)
P, N = U.simulate_paths(F)
g = F.g
rr, cc = g.cell(P[:, 1], P[:, 2])
dep = ((rr * g.W + cc).astype(np.int64), P[:, 3].astype(np.float32), P[:, 4].astype(np.float32), np.ones(len(P), np.float32))
C, VX, VY = T.accumulate(F, dep)
rgb, ref = T.encode(C, VX, VY)
pk, _ = T.read_traffic(pack, meta)
b0, b1 = pk[..., 2].astype(int), rgb[..., 2].astype(int)
print("B equal %.4f, |diff|<=1 %.4f, max diff %d, ref %.3f" % ((b0 == b1).mean(), (abs(b0 - b1) <= 1).mean(), abs(b0 - b1).max(), ref))
