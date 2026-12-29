#!/usr/bin/env python3
"""FEAT-898: the trail signs of a pack, `trailSigns` in its features.json (docs/pack-format.md > Trail signs).

    python pipeline/sign_gen.py <pack_dir> [--slug <slug>] [--resorts <resorts dir>]

Where a sign goes and what it says is the Unity game's own rule, asked at UNITY_REF (unity_tool.py), so no distance or
angle is written here. SBA_SIGNS_UNITY=<a Unity checkout> asks that checkout's rule instead, uncommitted edits included.
Hand fixes are in resorts/<slug>/signs.json: {"<sign id>": {"x", "y", "heading", "hide", "note"}}, pack metres, degrees
clockwise from north, each key optional; the note stays there.

A pack never keeps signs made for something else: the old block goes before the rule is asked, so when the rule can't
answer the pack has none and the game works them out itself. What the pack must not carry (the rule's commit, the counts,
why there are none) is in <pack_dir>/.signs.json, a dot file, which publish_pack.py leaves out of the zip and the content key.

build_resort.py's `signs` stage runs it after the hand content, which the signs keep clear of.
"""
import argparse
import collections
import hashlib
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import unity_tool  # noqa: E402

# a commit of SnowboardAnywhere_Unity that has SignPlan. None: no signs are made. After moving it, make the signs again at
# the pipeline-toolbox's test set (build_resort.py --from signs) and compare
UNITY_REF = None
LOCAL_ENV = "SBA_SIGNS_UNITY"
TOOL = "dotnet/SnowboardAnywhere.SignPlan"
NEEDS = (TOOL, "dotnet/SnowboardAnywhere.Pack", "dotnet/SnowboardAnywhere.Sim",
         "unity/Packages/com.snowboardanywhere.pack/Runtime", "unity/Packages/com.snowboardanywhere.sim/Runtime",
         "unity/Assets/Game/Props", "unity/Assets/Game/World", "unity/Assets/StreamingAssets/pack")
VERSION = 1                               # of the block
BLOCK = "trailSigns"
NOTES = ".signs.json"
ANSWER_S = 600                            # the rule reads the pack's fine tiles
AT_M, AT_DEG = 0.06, 0.51                 # the block's rounding: metres to 0.1, whole degrees
FIX_KEYS = {"x": (int, float), "y": (int, float), "heading": (int, float), "hide": bool, "note": str}


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _features(pack_dir):
    """the pack's features, or None without the file"""
    path = os.path.join(pack_dir, "features.json")
    return _load(path) if os.path.isfile(path) else None


def fixes_path(slug, resorts=None):
    """resorts/<slug>/signs.json. Not in paths.py: that is build code, and a new line there builds every pack again"""
    return os.path.join(paths.resort_dir(slug, resorts), "signs.json")


def read_fixes(slug, resorts=None):
    """the resort's hand fixes without their notes, {} without the file; raises SystemExit on one that can't be used"""
    path = fixes_path(slug, resorts)
    if not os.path.isfile(path):
        return {}
    try:
        fixes = _load(path)
    except ValueError as e:
        raise SystemExit(f"{path} is not JSON: {e}")
    if not isinstance(fixes, dict):
        raise SystemExit(f"{path}: an object of fixes by sign id expected")
    for sign, fix in fixes.items():
        if not isinstance(fix, dict) or not fix.keys() <= FIX_KEYS.keys():
            raise SystemExit(f"{path}: {sign!r} takes {', '.join(FIX_KEYS)}")
        for k, v in fix.items():
            if not isinstance(v, FIX_KEYS[k]) or (k in ("x", "y", "heading") and isinstance(v, bool)):
                raise SystemExit(f"{path}: {sign!r} has a {k} that can't be used: {v!r}")
        if ("x" in fix) != ("y" in fix):
            raise SystemExit(f"{path}: {sign!r} needs both x and y, or neither")
    return {sign: {k: v for k, v in fix.items() if k != "note"} for sign, fix in fixes.items()}


def rule_version():
    """the commit whose rule is asked: the local checkout's when LOCAL_ENV names one, else the pin"""
    local = os.environ.get(LOCAL_ENV)
    return unity_tool.checkout_version(local, NEEDS) if local else UNITY_REF


def ask(pack_dir, fixes):
    """what the game's rule says of the pack: {"trailSigns", "unknownFixes", "runs"}"""
    local = os.environ.get(LOCAL_ENV)
    dll = unity_tool.build(local, TOOL) if local else unity_tool.pinned("_sign_plan", UNITY_REF, TOOL, NEEDS)
    with tempfile.TemporaryDirectory() as tmp:
        args = [pack_dir]
        if fixes:
            args.append(os.path.join(tmp, "fixes.json"))
            with open(args[1], "w", encoding="utf-8") as f:
                json.dump(fixes, f)
        got = unity_tool.answer("the trail sign rule", dll, *args, timeout=ANSWER_S)
    block = got.get(BLOCK) if isinstance(got, dict) else None
    if not isinstance(block, dict) or block.get("version") != VERSION or not isinstance(block.get("signs"), list):
        raise unity_tool.Unavailable(f"the trail sign rule's answer has no {BLOCK} of version {VERSION}")
    return got


def leans_on(pack_dir, meta):
    """a hash of what the signs keep clear of and point at: the pack's features and its landmarks"""
    feats = {k: v for k, v in (_features(pack_dir) or {}).items() if k != BLOCK}
    return hashlib.sha256(json.dumps([feats, meta.get("landmarks")], sort_keys=True).encode()).hexdigest()


def strip(pack_dir):
    """take the signs and their notes out of the pack; -> were there any?"""
    from packwriter import write_features     # here, not at the top: numpy, which build_resort.py's importers may lack
    notes = os.path.join(pack_dir, NOTES)
    if os.path.isfile(notes):
        os.remove(notes)
    feats = _features(pack_dir)
    if not feats or BLOCK not in feats:
        return False
    del feats[BLOCK]
    write_features(pack_dir, feats)
    return True


def fixes_missing(feats, slug, resorts=None):
    """why the pack's signs do not follow resorts/<slug>/signs.json, or None (also for a pack with no signs)"""
    signs = {s["id"]: s for s in (feats.get(BLOCK) or {}).get("signs") or []}
    for sign, fix in read_fixes(slug, resorts).items() if signs else ():
        got = signs.get(sign)
        if got is None:
            continue
        turn = (fix.get("heading", got["heading"]) - got["heading"] + 180) % 360 - 180
        if fix.get("hide") or abs(turn) > AT_DEG or any(abs(fix.get(k, got[k]) - got[k]) > AT_M for k in ("x", "y")):
            return f"{slug}'s trail sign {sign!r} is not as resorts/{slug}/signs.json has it (python pipeline/sign_gen.py)"
    return None


def make(pack_dir, slug=None, resorts=None, log=print):
    """write the pack's `trailSigns`; -> False when the rule could not be asked (the pack then has none)"""
    from packwriter import write_features
    if _features(pack_dir) is None:
        log("no features.json: no trail signs")
        return False
    meta = _load(os.path.join(pack_dir, "meta.json"))
    fixes = read_fixes(slug or meta["slug"], resorts)
    strip(pack_dir)
    notes = {"build": meta.get("build")}
    try:
        notes["rule"] = rule_version()
        got = ask(pack_dir, fixes)
    except unity_tool.Unavailable as e:
        log(f"WARNING: no trail signs in the pack, so the game works them out itself: {e}")
        notes["unavailable"] = str(e)
        got = None
    if got:
        block = got[BLOCK]
        write_features(pack_dir, {**_features(pack_dir), BLOCK: block})
        left = collections.Counter(s["why"] for s in block.get("left") or [])
        notes |= {"signs": len(block["signs"]), "left": dict(sorted(left.items())), "runs": got.get("runs"),
                  "unknownFixes": got.get("unknownFixes") or []}
        log(f"{len(block['signs'])} trail signs" + "".join(f", {n} {why}" for why, n in sorted(left.items()))
            + f"; runs {json.dumps(got.get('runs'))}; rule {notes['rule']}")
        for sign in notes["unknownFixes"]:
            log(f"WARNING: signs.json fixes {sign!r}, which is no sign here: was a run renamed?")
    with open(os.path.join(pack_dir, NOTES), "w", encoding="utf-8", newline="\n") as f:
        json.dump(notes, f, indent=1, ensure_ascii=False)
        f.write("\n")
    return got is not None


# ------------------------------------------------------------------------------- build_resort.py's stage (r: its Resort)

def signs_inputs(r):
    try:
        rule = rule_version()
    except unity_tool.Unavailable as e:
        rule = str(e)
    h = hashlib.sha256()
    for path in (fixes_path(r.slug, r.resorts), os.path.abspath(__file__)):
        if os.path.isfile(path):
            with open(path, "rb") as f:
                h.update(f.read())
        h.update(b"\0")
    meta = os.path.join(r.out, "meta.json")
    build = _load(meta).get("build") if os.path.isfile(meta) else None
    h.update(json.dumps([build, r.state.get("content"), rule]).encode())
    return h.hexdigest()[:16]


def signs_present(r):
    return BLOCK in (_features(r.out) or {})


def signs_run(r, ctx):
    return make(r.out, r.slug, r.resorts, log=lambda s: print("  " + s, flush=True))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pack_dir")
    ap.add_argument("--slug", help="the resort (default: the pack's meta.json slug)")
    ap.add_argument("--resorts", help="the folder of resort folders (default resorts/)")
    a = ap.parse_args(argv)
    if not os.path.isfile(os.path.join(a.pack_dir, "meta.json")):
        ap.error(f"no meta.json in {a.pack_dir}")
    return 0 if make(a.pack_dir, a.slug, a.resorts) else 1


if __name__ == "__main__":
    sys.exit(main())
