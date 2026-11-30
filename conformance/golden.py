"""FEAT-424 (Unity port M-4): golden samples of a pack, read with the pipeline's own readers, for the C# PackReader
conformance check (conformance/csharp/). Heights at seeded points in every height set, mask reads in every mask set,
instance record counts per cell with seeded records, feature and tree line counts. Points sit inside a sample cell
(10% to 90% across it): the readers agree on which cell, the edges' half-open sides are not what this checks.

python conformance/golden.py <pack_dir> <out.json> [--points 2000] [--seed 424]
"""
import argparse
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
import pack_report  # noqa: E402

HEIGHT_SETS = ("fine", "coarse", "mid", "far")
MASK_SETS = {"mask": False, "ao": True, "dir": True, "moguls": True, "traffic": False}  # name: single channel
INSTANCES = {"trees": ("treeCells", "treeCount"), "shrubs": ("shrubCells", "shrubCount"), "rocks": ("rockCells", "rockCount")}
FEATURES = ("lifts", "runs", "buildings", "roads", "water", "peaks", "labels", "boundary")


def points(rng, m, n):
    """n points inside sample cells of a tile set's padded grid"""
    cols, rows = m["tilesX"] * m["tileSize"], m["tilesY"] * m["tileSize"]
    gx = rng.integers(0, cols, n) + rng.uniform(0.1, 0.9, n)
    gy = rng.integers(0, rows, n) + rng.uniform(0.1, 0.9, n)
    return m["minX"] + gx * m["res"], m["minY"] + gy * m["res"]


def heights(pack, meta, rng, n):
    out = {}
    for name in HEIGHT_SETS:
        m = (meta.get("terrain") or {}).get(name)
        if not m:
            continue
        grid, _ = pack_report.read_heights(pack, m, name, step=1)
        xs, ys = points(rng, m, n)
        hs = pack_report.sample(grid, m, xs, ys)
        out[name] = [[float(x), float(y), None if math.isnan(h) else float(h)] for x, y, h in zip(xs, ys, hs)]
    return out


def masks(pack, meta, rng, n):
    out = {}
    for name, single in MASK_SETS.items():
        m = meta.get(name)
        if not m:
            continue
        arr = pack_report.read_mask(pack, m, name)
        if arr is None:
            arr = np.zeros((1, 1, 4), np.uint8)  # no tiles: every read is 0, as the C# reader gives
        if single:
            arr = arr[..., 0]
        xs, ys = points(rng, m, n)
        vs = pack_report.sample(arr, m, xs, ys)
        out[name] = [[float(x), float(y), np.atleast_1d(v).tolist()] for x, y, v in zip(xs, ys, vs)]
    return out


def instances(pack, meta, rng, n):
    inst = meta.get("instances") or {}
    out = {}
    for kind, (cells_key, count_key) in INSTANCES.items():
        files = {os.path.basename(p)[:-4]: p for p in pack_report.files_of(pack, kind, "*.bin")}
        cells = sorted(set(inst.get(cells_key) or []) | set(files))
        recs = {c: np.fromfile(files[c], "<f4").reshape(-1, 6) if c in files else np.zeros((0, 6), np.float32) for c in cells}
        picks = [(c, int(i)) for c in cells if len(recs[c]) for i in rng.choice(len(recs[c]), min(n, len(recs[c])), replace=False)]
        out[kind] = {
            "metaCount": inst.get(count_key),
            "cells": {c: len(r) for c, r in recs.items()},
            "records": [[c, i, *map(float, recs[c][i])] for c, i in picks],
        }
    return out


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def counts(pack, meta):
    fp = os.path.join(pack, "features.json")
    f = load(fp) if os.path.isfile(fp) else {}
    out = {k: len(f.get(k) or []) for k in FEATURES}
    out["runPoints"] = sum(len(r.get("points") or []) for r in f.get("runs") or [])
    out["liftTowers"] = sum(len(l.get("towers") or []) for l in f.get("lifts") or [])
    tl = meta.get("treeLines")
    if tl:
        lines = load(os.path.join(pack, tl["file"]))["lines"]
        out["treeLines"] = len(lines)
        out["treeLineFloats"] = sum(len(line["p"]) for line in lines)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pack")
    ap.add_argument("out")
    ap.add_argument("--points", type=int, default=2000, help="height and mask reads per set")
    ap.add_argument("--seed", type=int, default=424)
    a = ap.parse_args()
    meta = load(os.path.join(a.pack, "meta.json"))
    rng = np.random.default_rng(a.seed)
    g = {
        "slug": meta.get("slug"), "build": meta.get("build"), "seed": a.seed,
        "heights": heights(a.pack, meta, rng, a.points),
        "masks": masks(a.pack, meta, rng, a.points),
        "instances": instances(a.pack, meta, rng, 50),
        "counts": counts(a.pack, meta),
    }
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(g, f)
    n = sum(len(v) for v in g["heights"].values())
    print(f"golden: {a.out}: {n} height reads in {len(g['heights'])} sets, "
          f"{sum(len(v) for v in g['masks'].values())} mask reads in {len(g['masks'])} sets, "
          + ", ".join(f"{sum(v['cells'].values())} {k}" for k, v in g["instances"].items()))


if __name__ == "__main__":
    main()
