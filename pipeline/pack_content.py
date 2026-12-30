#!/usr/bin/env python3
"""FEAT-243: a resort's hand content, from its folder here into its pack, without a new build stamp.

    python pipeline/pack_content.py <pack_dir> [--slug <slug>] [--resorts <resorts dir>]

The game knows nothing about a resort that its pack does not carry. What a person made by hand lives in
`resorts/<slug>/` (one home per file) and this step copies it into the pack:

- **landmarks** (`resorts/<slug>/landmarks.json`, a list of the game's `Landmark`, `game/src/world/Landmarks.ts`):
  into `meta.landmarks`, without each one's `note` (the home keeps it). No file: no `meta.landmarks`.
- **the start**, resolved here so the game just reads `meta.start`: a landmark with `start: true` (the rider
  `START_BACK_M` uphill of it, facing through it, label `Starts at <name>`, `source: "landmark"`), else
  `resorts/<slug>/start.json` (`{x, y, heading, label, source, note}`, heading in degrees clockwise from north;
  `source: "placed"`), else the start the build or gen_content.py wrote. That one is kept in `meta.baseStart` while
  a hand start covers it, so a rerun (or a dropped landmark) resolves from it again. A hand start gets its `run` from
  the pack's runs, for the menu's ghost riders (BUG-319, `gen_content.ghost_run`). A hand start off every run in
  the pack's `features.json` (pack_report.py's `nearest_run`, the test line 10 makes) is said here, with how far,
  and left where it is (BUG-132): moving it is a person's call, in its file.
- **the main menu** (`resorts/<slug>/attract/`, the layout gen_content.py writes into a pack: `index.json` is the
  resort's entry, plus `shots.json`, the stills and the takes it lists): replaces the pack's `attract/` (a generated
  one included), only the listed files, and `meta.attract = {"generated": false}`. The copied `index.json` gets
  `"hand": true`, so gen_content.py leaves it alone and a later run with no hand folder takes it back out.
  A file listed but missing stops the step. Another engine's still already in the pack (this build's, or the published
  one a cloud build carried in) stays while the hand menu has the same shot and no still of its own. No folder: the
  pack's generated `attract/`, if any, stays.
- **the terrain parks** (DATA-018, `resorts/<slug>/parks.json`, parks.py): `features.json` `parks`, from the layout,
  the pack's own runs and the OSM halfpipes the build wrote. No layout and no OSM park: no `parks`. A bad layout
  (a run the pack lacks, a feature off its run) stops the step. The afternoon bumps are taken off them (FEAT-843), and
  the trees that block a generated park's lines come out (FEAT-838, park_trees.py).
- **the buildings and patios no source outlines** (FEAT-884, `resorts/<slug>/structures.json`, structures.py): into
  `features.json` `buildings` and `patios`.

`write_meta(..., stamp=False)`: `meta.build` does not change, so a menu still rendered from this build stays valid.
The format does not change either: every key here is optional and a game that does not read it ignores it.
`build_resort.py`'s `content` stage runs it after gen_content.py, and gen_content.py run by hand runs it too
(BUG-156: a hand rebuild into packs/vail lost the Back Bowls gateway and its start); on its own it puts the
content into a pack built or published earlier. `missing()` says when a pack lacks the hand content its resort
has, and publish_pack.py refuses such a pack.
"""
import argparse
import json
import math
import os
import shutil
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import afternoon_bumps  # noqa: E402
import attract_engines  # noqa: E402
import gen_content  # noqa: E402
import park_lights  # noqa: E402
import park_research  # noqa: E402
import park_trees  # noqa: E402
import parks  # noqa: E402
import paths  # noqa: E402
import release_zip  # noqa: E402
import structures  # noqa: E402
from pack_geom import Heights  # noqa: E402
from pack_report import nearest_run  # noqa: E402
from packwriter import write_features, write_meta  # noqa: E402

START_BACK_M = 15.0          # the rider spawns this far uphill of a start landmark (the game's old landmarkStart)
HAND_STARTS = ("landmark", "placed")


def _load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def read_landmarks(slug, resorts=None):
    """resorts/<slug>/landmarks.json, each without its `note`; [] without the file"""
    p = paths.landmarks_path(slug, resorts)
    if not os.path.isfile(p):
        return []
    out = _load(p)
    if not isinstance(out, list):
        raise SystemExit(f"{p}: a list of landmarks expected")
    for lm in out:
        for k in ("id", "name", "x", "y", "heading"):
            if k not in lm:
                raise SystemExit(f"{p}: landmark {lm.get('id', '?')} has no {k}")
    return [{k: v for k, v in lm.items() if k != "note"} for lm in out]


def read_placed(slug, resorts=None):
    p = paths.start_path(slug, resorts)
    if not os.path.isfile(p):
        return None
    s = _load(p)
    for k in ("x", "y", "heading"):
        if not isinstance(s.get(k), (int, float)):
            raise SystemExit(f"{p}: {k} is not a number")
    return s


def resolve_start(base, landmarks, placed):
    """-> (start, kind): kind "landmark", "placed" or "build" (base unchanged)"""
    lm = next((m for m in landmarks if m.get("start")), None)
    if lm:
        h = math.radians(lm["heading"])
        return {"x": round(lm["x"] - math.sin(h) * START_BACK_M, 2), "y": round(lm["y"] - math.cos(h) * START_BACK_M, 2),
                "heading": h, "label": f"Starts at {lm['name']}", "source": "landmark", "landmark": lm["id"]}, "landmark"
    if placed:
        s = {"x": placed["x"], "y": placed["y"], "heading": math.radians(placed["heading"]), "source": "placed"}
        if placed.get("label"):
            s["label"] = placed["label"]
        return s, "placed"
    return base, "build"


def with_run(pack_dir, start):
    """a hand start with the `run` its ghosts ride (BUG-319), or without one when the pack's runs give none"""
    fp = os.path.join(pack_dir, "features.json")
    run = gen_content.ghost_run(_load(fp).get("runs") or [], start) if os.path.isfile(fp) else None
    return {**start, "run": run} if run else start


def hand_start(pack_dir, slug, resorts=None):
    """the start apply() will give the pack from the resort's folder, or None when that places none"""
    start, _ = resolve_start(None, read_landmarks(slug, resorts), read_placed(slug, resorts)) if slug else (None, None)
    return with_run(pack_dir, start) if start else None


def read_parks(slug, resorts=None):
    """resorts/<slug>/parks.json, or None without the file"""
    p = paths.parks_path(slug, resorts)
    return _load(p) if os.path.isfile(p) else None


def parks_for(pack_dir, slug, resorts=None):
    """-> (the pack's features, the `parks` block its runs and the resort's layout make, or None); (None, None)
    when the pack has no features.json"""
    fp = os.path.join(pack_dir, "features.json")
    if not os.path.isfile(fp):
        return None, None
    feats = _load(fp)
    not_parks = {n.get("run") for n in park_research.read(slug, resorts).get("notParks") or []}
    where = f"resorts/{slug}/parks.json"
    block = parks.build(feats, read_parks(slug, resorts), where, not_parks)
    if block and (bad := parks.on_pipes(block)):
        raise SystemExit(f"{where}: {'; '.join(bad)}")
    return feats, block


def lights_for(pack_dir, slug, resorts, meta, feats, block):
    """the `lights` block (FEAT-890): the runs a source says are lit and their poles, off the park lines of `block`, or None"""
    return park_lights.lights(pack_dir, meta, {**feats, "parks": block}, park_research.read(slug, resorts))


def park_ground(pack_dir, meta, slug, resorts, feats):
    """the ground the resort's generated lines need clear of trees (park_trees.lanes)"""
    layout = read_parks(slug, resorts)
    heights = Heights(pack_dir, meta) if (layout or {}).get("generated") else None
    return park_trees.lanes(feats, layout, lambda x, y: float(heights.at(np.array([x]), np.array([y]))[0]), f"resorts/{slug}/parks.json")


def apply_parks(pack_dir, slug, resorts, meta, log=print):
    """write the pack's `parks` and `lights` (or take old ones out), and take the afternoon bumps and a generated park's blocking trees
    off them (both in its `meta`); -> (parks, pipes, lineup features) counted"""
    feats, block = parks_for(pack_dir, slug, resorts)
    if feats is None:
        return 0, 0, 0
    want = {"parks": block, "lights": lights_for(pack_dir, slug, resorts, meta, feats, block)}
    if any(feats.get(k) != v for k, v in want.items()):
        for k, v in want.items():
            if v:
                feats[k] = v
            else:
                feats.pop(k, None)
        write_features(pack_dir, feats)
    if want["lights"]:
        log(f"  lit at night: {len(want['lights']['runs'])} runs, {len(want['lights']['poles'])} poles")
    crowns, cells = park_trees.cut(pack_dir, meta, park_ground(pack_dir, meta, slug, resorts, feats))
    if crowns or cells:
        log(f"  out of the generated park's lines: {crowns} trees, {cells} stand cells")
    if not block:
        return 0, 0, 0
    afternoon_bumps.clear_parks(pack_dir, meta, block)
    layout = read_parks(slug, resorts)
    for what in park_trees.standing(pack_dir, meta, block) if layout and not layout.get("generated") else []:
        log(f"  WARNING: {what}")
    return (len(block["parks"]), len(block["pipes"]),
            sum(len(ln["features"]) for p in block["parks"] for ln in p["lines"]))


def structures_for(pack_dir, slug, resorts, meta, log=print):
    """-> (the pack's features, the same with the resort's structures in them); (None, None) without a features.json"""
    fp = os.path.join(pack_dir, "features.json")
    if not os.path.isfile(fp):
        return None, None
    feats = _load(fp)
    return feats, structures.merge(pack_dir, meta, feats, structures.read(slug, resorts), log)


def attract_files(idx):
    """the files a resort's attract/index.json lists (besides itself): release_zip.attract_files' takes and every
    engine layer's stills, and shots.json when it says so; raises SystemExit on a name that is not a file there"""
    try:
        files = release_zip.attract_files(idx)
    except ValueError as e:
        raise SystemExit(str(e))
    return [f for f in files if f != "index.json" and (f != "shots.json" or idx.get("shots"))]


def kept_stills(dst, src, idx):
    """the other engines' stills in the pack's attract/ `dst` that are right for the hand menu in `src` and that it does not
    have itself -> [(engine, shot id, look, jpg bytes)]"""
    try:
        old = _load(os.path.join(dst, "index.json"))
        layers, views = dict(attract_engines.layers(old)), attract_engines.read_views(src)
        listed = [(e, s, n) for e, s, n in attract_engines.stills(old) if e != attract_engines.ROOT]
    except (OSError, ValueError):
        return []
    mine = {n for _, _, n in attract_engines.stills(idx)}
    out = []
    for e, s, name in listed:
        look, p = (layers[e].get("looks") or {}).get(s) or {}, attract_engines.still_path(dst, name)
        if name not in mine and "shot" in look and attract_engines.fits(look, s, views, None) and os.path.isfile(p):
            with open(p, "rb") as f:
                out.append((e, s, look, f.read()))
    return out


def copy_attract(slug, pack_dir, resorts=None):
    """-> files copied, 0 when the resort has no hand-made menu, None when an earlier hand copy was taken out"""
    src = paths.attract_dir(slug, resorts)
    dst = os.path.join(pack_dir, "attract")
    ip = os.path.join(src, "index.json")
    if not os.path.isfile(ip):
        old = os.path.join(dst, "index.json")
        if os.path.isfile(old) and _load(old).get("hand"):
            shutil.rmtree(dst)
            return None
        return 0
    idx = _load(ip)
    files = attract_files(idx)
    for f in files:
        if not os.path.isfile(os.path.join(src, f)):
            raise SystemExit(f"{f} is listed in resorts/{slug}/attract/index.json but is not in that folder")
    kept = kept_stills(dst, src, idx)
    if os.path.isdir(dst):
        shutil.rmtree(dst)        # a take dropped from the index must not linger in the pack
    os.makedirs(dst)
    for f in files:
        os.makedirs(os.path.dirname(os.path.join(dst, f)), exist_ok=True)
        shutil.copyfile(os.path.join(src, f), os.path.join(dst, f))
    idx = {k: v for k, v in idx.items() if k != "generated"}
    idx["hand"] = True
    for e, s, look, jpg in kept:
        layer = idx.setdefault("engines", {}).setdefault(e, {})
        layer.setdefault("stills", []).append(s)
        layer.setdefault("looks", {})[s] = look
        p = attract_engines.still_path(dst, attract_engines.still_name(e, s))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(jpg)
    with open(os.path.join(dst, "index.json"), "w", encoding="utf-8") as f:
        json.dump(idx, f, indent=2)
        f.write("\n")
    return len(files)


def apply(pack_dir, slug=None, resorts=None, log=print):
    """copy the hand content of the pack's resort into it; -> a summary dict"""
    mp = os.path.join(pack_dir, "meta.json")
    meta = _load(mp)
    slug = slug or meta.get("slug")
    if not slug:
        raise SystemExit(f"{mp} has no slug: pass --slug")
    landmarks = read_landmarks(slug, resorts)
    if landmarks:
        meta["landmarks"] = landmarks
    else:
        meta.pop("landmarks", None)
    cur = meta.get("start")
    base = meta.get("baseStart", cur) if (cur or {}).get("source") in HAND_STARTS else cur
    start, kind = resolve_start(base, landmarks, read_placed(slug, resorts))
    meta.pop("baseStart", None)
    if kind != "build":
        meta["baseStart"] = base
        start = with_run(pack_dir, start)
    if start:
        meta["start"] = start
    copied = copy_attract(slug, pack_dir, resorts)
    if copied:
        meta["attract"] = {"generated": False}
    elif copied is None:
        meta.pop("attract", None)
        log("  the hand-made menu copied earlier is gone from the resort folder: removed from the pack too "
            "(gen_content.py makes a generated one: build_resort.py --force content)")
    feats, built = structures_for(pack_dir, slug, resorts, meta, log)
    if built != feats:
        write_features(pack_dir, built)
    n_parks, n_pipes, n_features = apply_parks(pack_dir, slug, resorts, meta, log)
    write_meta(pack_dir, meta, stamp=False)      # same build: a still rendered from it stays valid
    out = {"slug": slug, "landmarks": len(landmarks), "start": kind, "attract": copied or 0, "parks": n_parks,
           "pipes": n_pipes}
    off = start_off_run(pack_dir, start) if kind != "build" else None
    if off:
        out["startOffRun"] = round(off[0], 1)
    said = {"landmark": "a landmark", "placed": "start.json", "build": "the build"}[kind]
    log(f"{slug}: {out['landmarks']} landmarks, start from {said}"
        + (f" ({start.get('label')})" if kind != "build" and start.get("label") else "")
        + (f", its ghosts on {start.get('run') or 'no run'}" if kind != "build" else "")
        + (f", hand-made menu ({copied} files)" if copied else "")
        + (f", {n_parks} parks ({n_features} features), {n_pipes} pipes" if n_parks or n_pipes else "")
        + f"; build {meta.get('build')} kept")
    if off:
        home = f"resorts/{slug}/" + ("landmarks.json" if kind == "landmark" else "start.json")
        log(f"  the start is {off[0]:.0f} m off the nearest run" + (f" ({off[1]})" if off[1] else "")
            + f": pack_report.py line 10 fails it; move it onto a run in {home}")
    return out


def missing(meta, slug=None, resorts=None, pack_dir=None):
    """BUG-156: why the pack (its meta.json) lacks the hand content its resort folder has, or None: the landmarks
    differ from resorts/<slug>/landmarks.json, the folder gives a hand start the pack does not use, or it has a
    hand-made menu (attract/index.json) the pack does not carry (FEAT-605); with `pack_dir`, its features.json
    `parks` or `lights` are not what the resort's files make (DATA-018, FEAT-890), its structures.json is not in it
    (FEAT-884), or a tree blocks a generated line (FEAT-838)"""
    slug = slug or meta.get("slug")
    want, have = read_landmarks(slug, resorts), meta.get("landmarks") or []
    if want != have:
        return (f"{slug}'s meta.landmarks ({len(have)}) is not resorts/{slug}/landmarks.json ({len(want)})"
                if want else f"{slug}'s pack has {len(have)} landmarks, resorts/{slug}/ has none")
    _, kind = resolve_start(None, want, read_placed(slug, resorts))
    got = (meta.get("start") or {}).get("source")
    if kind != "build" and got != kind:
        return f"{slug}'s start is {got or 'missing'}, resorts/{slug}/ places one ({kind})"
    menu = os.path.isfile(os.path.join(paths.attract_dir(slug, resorts), "index.json"))
    if menu and meta.get("attract") != {"generated": False}:
        return f"{slug}'s pack does not carry resorts/{slug}/attract/ (the hand-made menu)"
    if pack_dir:
        feats, built = structures_for(pack_dir, slug, resorts, meta, log=lambda s: None)
        if feats != built:
            return f"{slug}'s features.json does not hold what resorts/{slug}/structures.json makes"
        feats, block = parks_for(pack_dir, slug, resorts)
        if feats is not None and feats.get("parks") != block:
            return f"{slug}'s features.json parks are not what resorts/{slug}/parks.json makes"
        if feats is not None and feats.get("lights") != lights_for(pack_dir, slug, resorts, meta, feats, block):
            return f"{slug}'s features.json lights are not what resorts/{slug}/park-research.json makes"
        if feats is not None and park_trees.blocking(pack_dir, meta, park_ground(pack_dir, meta, slug, resorts, feats)):
            return f"{slug}'s pack has trees in the lines of its generated park"
    return None


def start_off_run(pack_dir, start):
    """(metres, run name) when the start is off every run in the pack's features.json, else None (on a run, or
    no runs to tell by)"""
    fp = os.path.join(pack_dir, "features.json")
    if not start or not os.path.isfile(fp):
        return None
    d, name = nearest_run(_load(fp).get("runs") or [], float(start["x"]), float(start["y"]))
    return (d, name) if 0 < d < math.inf else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pack_dir")
    ap.add_argument("--slug", help="the resort (default: the pack's meta.json slug)")
    ap.add_argument("--resorts", help="the folder of resort folders (default resorts/)")
    a = ap.parse_args(argv)
    if not os.path.isfile(os.path.join(a.pack_dir, "meta.json")):
        ap.error(f"no meta.json in {a.pack_dir}")
    apply(a.pack_dir, a.slug, a.resorts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
