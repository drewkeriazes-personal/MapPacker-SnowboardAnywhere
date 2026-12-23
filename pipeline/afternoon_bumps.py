#!/usr/bin/env python3
"""FEAT-843: where a groomed run would bump up by the afternoon, 0..1 (docs/pack-format.md > Afternoon bumps).

python pipeline/afternoon_bumps.py packs/<slug>     adds the layer to a built pack, with no raw data

A groomer is smooth corduroy in the morning and gets soft bumps through the day where the most riders turn on a steep
pitch. This says where and how strongly; the game grows them by its clock and takes them away overnight. The `moguls` set
is the bumps that stay, and is 0 on corduroy. On the traffic map's grid (4 m):

  strength = busy (the baked traffic density over BUSY) x moguls.slope_window x the mask's groomed channel
             x the nearest run's term inside its ridden width (1, or 0 for a smooth_run; 0 on a cat track and off the runs)

and none in a lift's queue, or within GROOMED_CORE of a smooth run's own line, so a green keeps its middle where a blue
runs across or beside it (a tagged park or a Nordic trail keeps its whole corridor). A terrain park laid out on an ordinary run is known only once the build is done
(resorts/<slug>/parks.json): pack_content.py runs `clear_parks` for it. Pure: the same pack gives the same layer.
"""
import json
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import traffic as T  # noqa: E402
from canopy_spots import run_half_width  # noqa: E402
from mogul_turns import lift_maze_grid, run_term_grid  # noqa: E402
from moguls import (FIELD_FADE, GROOMED_CORE, NO_MOGUL_NAME, TERRAIN_PARK, TURN_DIFFICULTY,  # noqa: E402
                    slope_window)
from pack_geom import smooth as smoothstep  # noqa: E402
from packwriter import write_mask_set, write_meta  # noqa: E402

KIND = "afternoonBumps"
# taste call: traffic density over which a pitch starts to bump and is full. Steep corduroy at Vail and Breckenridge reads
# 0.49 at the median and about 0.81 at the 95th percentile, so the quieter half stays smooth all day
BUSY = (0.45, 0.85)
PIPE_WIDTH = 20.0             # m: a halfpipe with no width of its own


def smooth_run(run):
    """a run that never bumps up: a green or an unrated one, another piste type, a road or a park by name"""
    name = run.get("name") or ""
    return bool(run.get("difficulty") not in TURN_DIFFICULTY or run.get("pisteType")
                or NO_MOGUL_NAME.search(name) or TERRAIN_PARK.search(name))


def distance(shape, res, x0, y_top, lines=(), areas=()):
    """metres from each cell to the nearest of `lines` (points, width) and filled `areas` (points); inf with none"""
    im = Image.new("L", shape[::-1], 0)
    d = ImageDraw.Draw(im)
    px = lambda pts: [((p[0] - x0) / res, (y_top - p[1]) / res) for p in pts]
    for pts, width in lines:
        d.line(px(pts), fill=1, width=max(1, round(width / res)))
    for pts in areas:
        d.polygon(px(pts), fill=1)
    a = np.asarray(im)
    return ndimage.distance_transform_edt(a == 0) * res if a.any() else np.full(shape, np.inf)


def strength(F, density, groomed, lifts):
    """the layer, 0..1 on the traffic grid. F: the grids the riders read (traffic.Field)"""
    g = F.g
    shape = (g.H, g.W)
    gr, gc = np.gradient(ndimage.gaussian_filter(F.z.reshape(shape), T.SMOOTH / T.RES, mode="nearest"), T.RES)
    smooth = [smooth_run(r) for r in F.runs]
    # a ski tour's way up often follows a piste, and takes no strip of it. No rider follows another piste type
    # (traffic.run_samples), so the nearest run's term can't see one: its whole corridor is kept
    width = lambda r: 2 * run_half_width(r) - GROOMED_CORE if r.get("pisteType") else 0
    strips = [r for r, s in zip(F.runs, smooth) if s and r.get("pisteType") != "skitour"]
    d = distance(shape, T.RES, g.x0, g.yT, [(r["points"], width(r)) for r in strips if not r.get("area")],
                 [r["points"] for r in strips if r.get("area")])
    return (smoothstep(*BUSY, density) * slope_window(np.degrees(np.arctan(np.hypot(gr, gc)))) * groomed
            * run_term_grid(F, [0.0 if s else 1.0 for s in smooth], 0.0) * lift_maze_grid(g, lifts)
            * smoothstep(GROOMED_CORE, GROOMED_CORE + FIELD_FADE, d))


def build(pack_dir, meta, lifts, F, log=print):
    """write the tiles and `meta[KIND]`, or neither where nothing bumps up. F: build_traffic's field, None without riders"""
    shutil.rmtree(os.path.join(pack_dir, KIND), ignore_errors=True)
    meta.pop(KIND, None)
    groomed = T.read_mask(pack_dir, meta, F.g)[0] if F is not None and T.KIND in meta else None
    if groomed is None:
        log("  afternoon bumps: no traffic or no groomed mask, none")
        return
    s = strength(F, T.decode(T.read_traffic(pack_dir, meta)[0])[2], groomed, lifts)
    a = np.rint(s * 255).astype(np.uint8)
    ha = lambda over: (s > over).sum() * T.RES ** 2 / 1e4
    log(f"  afternoon bumps: {ha(0.05):.1f} ha of groomed runs, {ha(0.5):.1f} ha over half strength")
    if a.any():
        meta[KIND] = write_mask_set(pack_dir, a, T.RES, F.g.x0, F.g.y0, kind=KIND, pad=0)


def clear_parks(pack_dir, meta, parks):
    """take the bumps out of the pack's terrain parks and halfpipes (features.json `parks`), fading back in over
    FIELD_FADE; a second run changes nothing"""
    from pack_report import grid_top, read_mask
    m = meta.get(KIND)
    if not m or not parks:
        return
    a = read_mask(pack_dir, m, KIND)[..., 0]
    d = distance(a.shape, m["res"], m["minX"], grid_top(m),
                 [(p["line"], p.get("width", PIPE_WIDTH)) for p in parks["pipes"]], [p["outline"] for p in parks["parks"]])
    write_mask_set(pack_dir, np.minimum(a, np.rint(smoothstep(0, FIELD_FADE, d) * 255).astype(np.uint8)), m["res"],
                   m["minX"], m["minY"], kind=KIND, pad=0)


def main(argv):
    if len(argv) != 1:
        sys.exit(__doc__)
    pack_dir = argv[0]
    meta, features = (json.load(open(os.path.join(pack_dir, f), encoding="utf-8")) for f in ("meta.json", "features.json"))
    build(pack_dir, meta, features.get("lifts", []), T.Field(pack_dir, meta, features, tree_lines=False))
    clear_parks(pack_dir, meta, features.get("parks"))
    write_meta(pack_dir, meta)


if __name__ == "__main__":
    main(sys.argv[1:])
