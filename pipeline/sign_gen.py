#!/usr/bin/env python3
"""FEAT-898: the trail signs of a pack, `trailSigns` in its features.json (docs/pack-format.md > Trail signs).

    python pipeline/sign_gen.py <pack_dir> [--slug <slug>] [--resorts <resorts dir>]

Where a sign goes and what it says is the Unity game's own rule, asked at UNITY_REF (unity_tool.py), so no distance or
angle is written here. SBA_SIGNS_UNITY=<a Unity checkout> asks that checkout's rule instead, uncommitted edits included.
Hand fixes are in resorts/<slug>/signs.json: {"<sign id>": {"x", "y", "heading", "hide", "note"}}, pack metres, degrees
clockwise from north, each key optional (x and y together); the note says why and stays there.

A pack never keeps signs made for something else. When the rule can't answer, signs made from this very pack, these fixes
and this rule stay; any others come out, and the game works them out itself. What the pack must not carry (what the signs
were made from, the rule's commit, why a run has none) is in <pack_dir>/.signs.json, a dot file, which publish_pack.py
leaves out of the zip and the content key.

build_resort.py's `signs` stage runs it after the hand content, which the signs keep clear of. Anything that changes the
features or the landmarks afterwards (pack_content.py by hand) leaves signs that `stale` finds: the next build makes them
again, and publish_pack.py refuses the pack until then.
"""
import argparse
import hashlib
import json
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import sign_checks  # noqa: E402
import unity_tool  # noqa: E402
from sign_checks import BLOCK  # noqa: E402
from stages import Failed, warn  # noqa: E402

# a commit of SnowboardAnywhere_Unity that has SignPlan. None: no signs are made. After moving it, make the signs of every
# published pack again and read line 24 of each: a rule tuned on open runs failed in the forest (MapPacker#572)
UNITY_REF = "9c56f3194623e71ca0c50313c26c6baa13ec6e53"
LOCAL_ENV = "SBA_SIGNS_UNITY"
TOOL = "dotnet/SnowboardAnywhere.SignPlan"
NEEDS = (TOOL, "dotnet/SnowboardAnywhere.Pack", "dotnet/SnowboardAnywhere.Sim", "dotnet/SnowboardAnywhere.Trees",
         "unity/Packages/com.snowboardanywhere.pack/Runtime", "unity/Packages/com.snowboardanywhere.sim/Runtime",
         "unity/Assets/Game/Props", "unity/Assets/Game/World", "unity/Assets/Game/Trees/Generation",
         "unity/Assets/StreamingAssets/pack")
NOTES = ".signs.json"
ANSWER_S = 600                            # a resort took 2 to 26 s (Dec 29, all 21)
FIX_KEYS = ("x", "y", "heading", "hide", "note")


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _features(pack_dir):
    """the pack's features, or None without the file"""
    path = os.path.join(pack_dir, "features.json")
    return _load(path) if os.path.isfile(path) else None


def _write_features(pack_dir, feats):
    from packwriter import write_features     # here, not at the top: numpy, which build_resort.py's importers may lack
    write_features(pack_dir, feats)


# ------------------------------------------------------------------------------------------------ the hand fixes

def fixes_path(slug, resorts=None):
    """resorts/<slug>/signs.json. Not in paths.py: that is build code, and a new line there builds every pack again"""
    return os.path.join(paths.resort_dir(slug, resorts), "signs.json")


def _fix_problem(fix):
    if not isinstance(fix, dict):
        return "is not an object"
    if set(fix) - set(FIX_KEYS):
        return f"has {', '.join(sorted(set(fix) - set(FIX_KEYS)))}: a fix takes {', '.join(FIX_KEYS)}"
    for k in ("x", "y", "heading"):
        if k in fix and (isinstance(fix[k], bool) or not isinstance(fix[k], (int, float)) or not math.isfinite(fix[k])):
            return f"has a {k} that is not a number: {fix[k]!r}"
    if ("x" in fix) != ("y" in fix):
        return "needs both x and y, or neither"
    if not isinstance(fix.get("hide", False), bool):
        return f"has a hide that is not true or false: {fix['hide']!r}"
    return None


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
        if why := _fix_problem(fix):
            raise SystemExit(f"{path}: {sign!r} {why}")
    return {sign: {k: v for k, v in fix.items() if k != "note"} for sign, fix in fixes.items()}


# ------------------------------------------------------------------------------------------------ the rule

def rule_version():
    """the commit whose rule is asked: the local checkout's when LOCAL_ENV names one, else the pin"""
    local = os.environ.get(LOCAL_ENV)
    return unity_tool.checkout_version(local, NEEDS) if local else UNITY_REF


def ask(pack_dir, fixes):
    """what the game's rule says of the pack: {"trailSigns", "runs", "unknownFixes", "fixWarnings"}, its block sound"""
    local = os.environ.get(LOCAL_ENV)
    dll = unity_tool.build(local, TOOL) if local else unity_tool.pinned("_sign_plan", UNITY_REF, TOOL, NEEDS)
    with tempfile.TemporaryDirectory() as tmp:
        args = [pack_dir]
        if fixes:
            args.append(os.path.join(tmp, "fixes.json"))
            with open(args[1], "w", encoding="utf-8") as f:
                json.dump(fixes, f)
        got = unity_tool.answer("the trail sign rule", dll, *args, timeout=ANSWER_S)
    if not isinstance(got, dict) or BLOCK not in got:
        raise unity_tool.Unavailable(f"the trail sign rule's answer has no {BLOCK}")
    wrong = sign_checks.problems({**_features(pack_dir), BLOCK: got[BLOCK]}, _load(os.path.join(pack_dir, "meta.json")))
    if wrong:
        raise unity_tool.Unavailable(f"the trail sign rule's answer has {len(wrong)} bad signs: {wrong[0]}")
    return got


# ------------------------------------------------------------------------------------------------ the pack

def read_notes(pack_dir):
    """what make() wrote beside this build of the pack; {} for a downloaded one"""
    path = os.path.join(pack_dir, NOTES)
    notes = _load(path) if os.path.isfile(path) else {}
    return notes if notes.get("build") == _load(os.path.join(pack_dir, "meta.json")).get("build") else {}


def _write_notes(pack_dir, notes):
    with open(os.path.join(pack_dir, NOTES), "w", encoding="utf-8", newline="\n") as f:
        json.dump(notes, f, indent=1, ensure_ascii=False)
        f.write("\n")


def made_from(pack_dir, slug, resorts=None):
    """a hash of all the signs depend on: the build, the features but the signs, the landmarks, the trees a park took out,
    the fixes file and the rule; None when one can't be told"""
    feats = _features(pack_dir)
    try:
        rule = rule_version()
    except unity_tool.Unavailable:
        return None
    if feats is None:
        return None
    feats.pop(BLOCK, None)
    meta, fixes = _load(os.path.join(pack_dir, "meta.json")), b""
    if os.path.isfile(fixes_path(slug, resorts)):
        with open(fixes_path(slug, resorts), "rb") as f:      # its bytes: a bad file is make()'s to say
            fixes = f.read()
    parts = [feats, [meta.get(k) for k in ("build", "landmarks", "parkTrees")], rule]
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode() + fixes).hexdigest()[:16]


def fresh(pack_dir, slug, resorts=None):
    """the pack has signs, and they were made from what is here now"""
    if BLOCK not in (_features(pack_dir) or {}):
        return False
    made = made_from(pack_dir, slug, resorts)
    return made is not None and read_notes(pack_dir).get("madeFrom") == made


def stale(pack_dir, slug, resorts=None):
    """why the pack's signs may not be published, or None: a pack without any may be, since the game has its own rule"""
    if BLOCK not in (_features(pack_dir) or {}) or fresh(pack_dir, slug, resorts):
        return None
    return (f"{slug}'s trail signs were made before its features, landmarks, resorts/{slug}/signs.json or the sign rule changed: "
            f"python pipeline/sign_gen.py {pack_dir}")


def make(pack_dir, slug=None, resorts=None, log=print):
    """write the pack's `trailSigns`; -> False when it has none because the rule could not be asked"""
    feats = _features(pack_dir)
    if feats is None:
        log("no features.json: no trail signs")
        return False
    meta = _load(os.path.join(pack_dir, "meta.json"))
    slug = slug or meta["slug"]
    fixes = read_fixes(slug, resorts)
    good = feats.get(BLOCK) if fresh(pack_dir, slug, resorts) else None
    notes = {"build": meta.get("build"), "madeFrom": made_from(pack_dir, slug, resorts)}
    if feats.pop(BLOCK, None) is not None:
        _write_features(pack_dir, feats)      # out before the rule is asked, so old signs can't sway it
    try:
        notes["rule"] = rule_version()
        got = ask(pack_dir, fixes)
    except unity_tool.Unavailable as e:
        if good:
            _write_features(pack_dir, {**feats, BLOCK: good})
            log(f"kept the trail signs already here, made from this same pack, fixes and rule: {e}")
            return True
        log(f"no trail signs in the pack, so the game works them out itself: {e}")
        _write_notes(pack_dir, {**notes, "unavailable": str(e)})
        return False
    feats[BLOCK] = got[BLOCK]
    _write_features(pack_dir, feats)
    notes |= {"unsigned": (got.get("runs") or {}).get("unsigned") or [], "unknownFixes": got.get("unknownFixes") or [],
              "fixWarnings": got.get("fixWarnings") or []}
    _write_notes(pack_dir, notes)
    log(f"trail signs: {sign_checks.line(feats, notes)[1]}")
    return True


# ------------------------------------------------------------------------------- build_resort.py's stage (r: its Resort)

def signs_inputs(r):
    return made_from(r.out, r.slug, r.resorts)


def signs_present(r):
    return fresh(r.out, r.slug, r.resorts)


def signs_run(r, ctx):
    try:
        done = make(r.out, r.slug, r.resorts, log=lambda s: print("  " + s, flush=True))
    except SystemExit as e:
        raise Failed(f"sign_gen.py: {e}")
    status, detail = sign_checks.line(_features(r.out) or {}, read_notes(r.out))
    if status == sign_checks.FAIL:
        warn(f"trail signs: {detail}")
    return done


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
