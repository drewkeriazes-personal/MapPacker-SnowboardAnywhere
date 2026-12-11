"""where the turn fields land that main's do not: by the nearest run's difficulty, on or off the network"""
import json, os, sys, collections
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pipeline"))
import traffic as T
pack, sdir = sys.argv[1:3]
meta = json.load(open(os.path.join(pack, "meta.json"), encoding="utf-8")); feats = json.load(open(os.path.join(pack, "features.json"), encoding="utf-8"))
F = T.Field(pack, meta, feats); S = F.S; runs = feats["runs"]
st = np.load(os.path.join(sdir, "strength.npz"))
m, t = st["main"].ravel() > 0.05, st["turns"].ravel() > 0.05
run = S["run"][F.near]; on = F.near_d < S["hw"][F.near] + 2.0
diff = np.array([runs[i].get("difficulty") or "none" for i in run])
ha = 16 / 1e4
out = collections.Counter()
for sel, lab in ((t & ~m, "turns only"), (m & ~t, "main only"), (t & m, "both")):
    for d in np.unique(diff[sel]):
        out[(lab, "corridor" if True else "", d)] = 0
    for corr, cl in ((on, "in corridor"), (~on, "between runs")):
        c = collections.Counter(diff[sel & corr])
        print(lab, cl, {k: round(v * ha, 1) for k, v in c.most_common()})
