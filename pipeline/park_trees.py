"""FEAT-838: the trees that block a generated park's lines, taken out of the pack. Every other tree in the park stays.

A line is blocked from RUN_IN_M above its first feature to RUN_OUT_M straight below its last one: LANE_CLEAR_M either side all the way
down (the run-in and the way between features), and JUMP_CLEAR_M beside a jump bigger than a small, from its run-in to its run-out.
Past a rail or box so is the way a rider glides who does not steer (`glide`), which on a side slope is not down the line. A
tree is a crown of trees/ or a 4 m cell of stands/ the game may grow a stem in; that cell is the smallest piece the pack
holds, so one that only touches a line loses its stem too. Only a `"generated": true` layout cuts: in a person's layout the
features with trees in their way are named (`standing`), for that person to move. What came out is kept in meta.json `parkTrees`
and put back before the next cut, so a pack is the same whether its layout changed or was always the last one; a build starts
without it.
"""
import glob
import math
import os

import numpy as np
import shapely
from PIL import Image

import parks
from park_slope import RUN_IN_M

KEY = "parkTrees"
LANE_CLEAR_M = 4
RUN_OUT_M = 40                            # how far a rider goes in the 4 s after a rail (Unity ParkFlowTests.Slide)
# that ride: from so far above a rail, at so many m/s, for so many seconds. And what slows him, a steady part and one by the square
# of his speed: over 206 rides past the rails of five parks the game's rider ends 0 m to a side of `glide` on average, and 4 m
# either way (one sd), so it is cleared LANE_CLEAR_M wide at the top and that much more at its end
GLIDE_ABOVE_M, GLIDE_MS, GLIDE_S = 15, 8, 6
SNOW_DRAG, AIR_DRAG = 0.5, 0.004
JUMP_CLEAR_M = 8


def glide(height, x, y, h):
    """the ground a rider takes with no steering, (x, y) every tenth of a second: he comes to a rail at (x, y) down its heading `h`,
    and the hill takes him to the side it falls to. `height`: at a place"""
    vx, vy, step = GLIDE_MS * math.sin(h), GLIDE_MS * math.cos(h), 0.1
    x, y, out = x - GLIDE_ABOVE_M * math.sin(h), y - GLIDE_ABOVE_M * math.cos(h), []
    for _ in range(round(GLIDE_S / step)):
        out.append((x, y))
        gx, gy = (height(x + 2, y) - height(x - 2, y)) / 4, (height(x, y + 2) - height(x, y - 2)) / 4
        speed, level = math.hypot(vx, vy), 1 + gx * gx + gy * gy
        if not (math.isfinite(level) and speed > 0.1):      # off the pack's ground, or stopped
            break
        slow = (SNOW_DRAG + AIR_DRAG * speed * speed) / speed
        vx, vy = vx - (9.81 * gx / level + slow * vx) * step, vy - (9.81 * gy / level + slow * vy) * step
        x, y = x + vx * step, y + vy * step
    return out


def lanes(feats, layout, height, where="parks.json"):
    """the ground a generated layout's lines need clear, as one shape; empty for a person's layout or none. `height`: at a place"""
    if not (layout or {}).get("generated"):
        return shapely.Polygon()
    runs, out = {r["osmId"]: r for r in feats["runs"]}, []
    for p in layout["parks"]:
        run = runs[p["osm"]]
        line = parks.Line(parks.own_line(p, run, where))
        for ln in p["lines"]:
            down, end = [], max(0, ln["features"][0]["at"] - RUN_IN_M)
            for f in ln["features"]:
                if "length" not in f:
                    raise SystemExit(f"{where}: {p['name']}, the jump at {f['at']} m has no length: --force parks makes the park again")
                start, end, offset = end, f["at"] + f["length"], f["offset"]
                down += [line.point(d, offset)[:2] for d in np.append(np.arange(start, end), end)]
                x, y, h = line.point(f["at"], offset)
                if f["type"] != "jump":
                    way = glide(height, x, y, h)
                    out += [shapely.LineString(way[i:i + 6]).buffer(LANE_CLEAR_M * (1 + i / len(way))) for i in range(0, len(way) - 1, 5)]
                elif f["size"] != "small":
                    out.append(shapely.LineString([(x, y), (x + np.sin(h) * f["length"], y + np.cos(h) * f["length"])]).buffer(JUMP_CLEAR_M))
            x, y, h = line.point(end, offset)
            down.append((x + np.sin(h) * RUN_OUT_M, y + np.cos(h) * RUN_OUT_M))
            out.append(shapely.LineString(down).buffer(LANE_CLEAR_M))
    return shapely.union_all(out)


def blocking(pack_dir, meta, ground):
    """what stands on `ground`: {"trees": {cell: [[its place in the file, its record...]]}, "stands": {cell: [[row, column,
    chance byte]]}}, a kind with nothing left out"""
    trees, chances = {}, {}
    if ground.is_empty:
        return {}
    shapely.prepare(ground)
    for path in sorted(glob.glob(os.path.join(pack_dir, "trees", "*.bin"))):
        t = np.fromfile(path, "<f4").reshape(-1, 6)
        hit = np.flatnonzero(shapely.intersects_xy(ground, t[:, 0], t[:, 1]))
        if len(hit):
            trees[os.path.basename(path)[:-4]] = [[int(i), *t[i].tolist()] for i in hit]
    inst, st = meta.get("instances"), meta.get("stands")
    for name in st["cells"] if st else ():
        cx, cy = map(int, name.split("_"))
        size, x0, y1 = inst["cellSize"], inst["minX"] + cx * inst["cellSize"], inst["minY"] + (cy + 1) * inst["cellSize"]
        if not shapely.intersects(ground, shapely.box(x0, y1 - size, x0 + size, y1)):
            continue
        p = _image(pack_dir, name)[:st["size"], :, 0]
        r, c = np.nonzero(p)
        x, y = x0 + c * st["res"], y1 - r * st["res"]
        hit = shapely.intersects(ground, shapely.box(x, y - st["res"], x + st["res"], y))
        if hit.any():
            chances[name] = np.column_stack([r[hit], c[hit], p[r[hit], c[hit]]]).tolist()
    return {k: v for k, v in (("trees", trees), ("stands", chances)) if v}


def standing(pack_dir, meta, block):
    """the features and pipes of a `parks` block with a tree in their way, as text"""
    ways = [(f"{p['name']}, {ln['name']}, the {f['type']} at {f['at']} m",
             parks.way_of(f).buffer(LANE_CLEAR_M if f.get("size", "small") == "small" else JUMP_CLEAR_M))
            for p in block["parks"] for ln in p["lines"] for f in ln["features"]]
    ways += [(p["name"] or "a pipe", shapely.LineString(p["line"]).buffer(p["width"] / 2 + parks.PIPE_DECK_M))
             for p in block["pipes"] if p.get("width")]
    if not blocking(pack_dir, meta, shapely.union_all([w for _, w in ways])):
        return []                         # one reading of the forest, as nearly always
    return [f"trees stand in the way of {what}" for what, w in ways if blocking(pack_dir, meta, w)]


def cut(pack_dir, meta, ground):
    """put back what an earlier cut took, then take what blocks `ground` out of the pack and its counts and keep it in
    `meta[KEY]` (the caller writes meta.json); -> (crowns, stand cells) out"""
    if KEY in meta:
        _change(pack_dir, meta, meta.pop(KEY), back=True)
    found = blocking(pack_dir, meta, ground)
    if found:
        _change(pack_dir, meta, found, back=False)
        meta[KEY] = found
    return tuple(sum(map(len, found.get(k, {}).values())) for k in ("trees", "stands"))


def _change(pack_dir, meta, what, back):
    """take `what` (of `blocking`) out of the pack, or put it back as it was"""
    sign = 1 if back else -1
    for cell, rows in what.get("trees", {}).items():
        path = os.path.join(pack_dir, "trees", f"{cell}.bin")
        t = np.fromfile(path, "<f4").reshape(-1, 6) if os.path.isfile(path) else np.zeros((0, 6), "<f4")
        at = np.array([r[0] for r in rows])
        if back:                          # each one's place counts the ones before it, as np.insert's does not
            t = np.insert(t, at - np.arange(len(at)), np.array([r[1:] for r in rows], "<f4"), axis=0)
        else:
            t = np.delete(t, at, axis=0)
        if len(t):
            t.tofile(path)
        else:
            os.remove(path)               # packwriter.write_meta lists the cells again
        meta["instances"]["treeCount"] += sign * len(rows)
    stems = 0
    for cell, rows in what.get("stands", {}).items():
        img, (r, c, p) = _image(pack_dir, cell), np.array(rows).T
        img[r, c, 0] = p if back else 0
        Image.fromarray(img, "RGB").save(os.path.join(pack_dir, "stands", f"{cell}.png"), optimize=True)
        stems += int(p.sum())
    if stems:
        meta["stands"]["stems"] += sign * round(stems / 255)


def _image(pack_dir, cell):
    return np.array(Image.open(os.path.join(pack_dir, "stands", f"{cell}.png")).convert("RGB"))
