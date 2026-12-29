#!/usr/bin/env python3
"""FEAT-890: the generator against the hand layouts. Each is hidden, its park is generated on the same run, and the two are
set side by side with a pass line (level-design-toolbox, step 9).

python pipeline/park_blind.py <folder with the vail and breckenridge packs> [--out blind.json]

Exits 1 when a gate fails. Writes nothing to resorts/. A pass earns a ride: Drew's ride decides.
"""
import argparse
import json
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pack_content  # noqa: E402
import park_check  # noqa: E402
import park_gen  # noqa: E402
import parks  # noqa: E402
from park_ground import in_the_way, read  # noqa: E402

# from the hand layouts, with room either side of them (taste calls, MapPacker#558): features from and to, lines side by
# side, sizes that must be there, Larges, where the last feature may not end above, the longest stretch with nothing, and
# the least share of rails and boxes (by hand 57, 70 and 80 %)
GATES = {"Golden Peak Terrain Park": dict(features=(24, 38), abreast=(2, 2), jibs=0.4, sizes={"small", "medium", "large"}, last=1350, empty=378),
         "Freeway Terrain Park": dict(features=(8, 14), abreast=(2, 2), jibs=0.4, sizes={"large"}, larges=2),
         "Eldorado Terrain Park": dict(features=(8, 13), abreast=(2, 3), jibs=0.5, sizes={"small"})}


def measure(park):
    fs = sorted((f for ln in park["lines"] for f in ln["features"]), key=lambda f: f["at"])
    ends = [f["at"] + f.get("length", 0) for f in fs]
    sizes = [f["size"] for f in fs if f["type"] == "jump"]
    spans = [(ln["features"][0]["at"], ln["features"][-1]["at"]) for ln in park["lines"] if ln["features"]]
    return {"features": len(fs), "lines": len(spans), "abreast": max(sum(a <= d <= b for a, b in spans) for d, _ in spans), "sizes": {s: sizes.count(s) for s in parks.SIZES},
            "first": fs[0]["at"], "last": fs[-1]["at"],
            "empty": max((b["at"] - max(ends[:i + 1]) for i, b in enumerate(fs[1:])), default=0)}


def misses(m, gate):
    """the gates a generated park fails"""
    have = {s for s, n in m["sizes"].items() if n}
    out = [f"{k} {m[k]}, want {gate[k][0]} to {gate[k][1]}" for k in ("features", "abreast") if not gate[k][0] <= m[k] <= gate[k][1]]
    if have != gate["sizes"] if gate["sizes"] == {"small"} else not gate["sizes"] <= have:
        out.append(f"sizes {sorted(have)}, want {sorted(gate['sizes'])}")
    if m["sizes"]["large"] < gate.get("larges", 0):
        out.append(f"{m['sizes']['large']} Larges, want {gate['larges']}")
    if 1 - sum(m["sizes"].values()) / m["features"] < gate["jibs"]:
        out.append(f"{sum(m['sizes'].values())} of {m['features']} are jumps, want {gate['jibs']:.0%} rails and boxes")
    if m["last"] < gate.get("last", 0):
        out.append(f"the last at {m['last']} m, want {gate['last']}")
    if m["empty"] > gate.get("empty", math.inf):
        out.append(f"{m['empty']:.0f} m with nothing, want {gate['empty']} at most")
    return out


def blind(pack_dir, hand, layout):
    """the hand park's run laid out by the generator, with the resort's pipes where they are"""
    feats, meta = read(pack_dir, "features.json"), read(pack_dir, "meta.json")
    run = next(r for r in feats["runs"] if r["osmId"] == hand["osm"])
    pipes = [p for p in layout.get("pipes") or [] if p.get("park") in (None, hand["name"])]
    stand = [p for p in parks.build(feats, {**layout, "parks": [{**hand, "lines": []}], "pipes": pipes})["pipes"]]
    log = []
    park, _ = park_gen.lay(pack_dir, feats, meta, {"name": hand["name"]}, run, park_gen.level_of(hand["name"], run, {}),
                           in_the_way(feats, run, stand), pipes, log.append)
    return park, log


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("packs")
    ap.add_argument("--out", help="write the generated parks here, in parks.json's shape by resort")
    a = ap.parse_args(argv)
    park_check.tool()
    todo = [(s, h, lay) for s in ("vail", "breckenridge") for lay in [pack_content.read_parks(s)] for h in lay["parks"] if h["name"] in GATES]
    with ThreadPoolExecutor(len(todo)) as ex:
        got = list(ex.map(lambda t: blind(os.path.join(a.packs, t[0]), t[1], t[2]), todo))
    failed, out = False, {}
    for (slug, hand, _), (park, log) in zip(todo, got):
        print(f"\n{hand['name']}\n" + "\n".join(log) + f"\n  by hand   {measure(hand)}")
        bad = misses(measure(park), GATES[hand["name"]]) if park else ["nothing fits"]
        print(f"  generated {measure(park) if park else None}\n  " + ("FAILS: " + "; ".join(bad) if bad else "passes"))
        failed |= bool(bad)
        out.setdefault(slug, []).append(park)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
    return failed


if __name__ == "__main__":
    sys.exit(main())
