"""FEAT-898: is a pack's `trailSigns` block sound, and does it name the resort's runs? pack_lint.py asks the first,
pack_report.py's line 24 the second, and sign_gen.py both. Standard library only: the publish-check job has little else.
"""
import collections
import math

BLOCK = "trailSigns"
VERSION = 1
REASONS = ("liftTop", "split", "runTop")
WHYS = ("offMap", "noGround", "trees", "rock", "bank", "run", "lift", "building", "park", "gate", "sign", "sight",
        "lamp")
MAX_PANELS = 7
# line 24 warns when a smaller share of the named runs is on a sign. On the 21 packs of Dec 29 it was 82% (Snowbird) to
# 100%; a rule that failed in forest gave Mount Bohemia 40%. Bowls drawn as areas count too, signed or not: the rest are
# those that need a climb or a long ride, lesson areas, runs off the map, and names with no room on a sign
SIGNED_WARN = 0.80
PASS, WARN, FAIL, SKIP = "pass", "warn", "fail", "skip"      # pack_report.py's, which imports this


def named_runs(features):
    """the names a rider could look for on a sign: every named downhill run and terrain park"""
    return {r["name"] for r in features.get("runs") or []
            if (r.get("name") or "").strip() and (r.get("pisteType") or "downhill") in ("downhill", "snow_park")}


# ------------------------------------------------------------------------------------------------ the block's shape

def _finite(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _degrees(v):
    return isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 359


def _panel_problems(p, names):
    if not isinstance(p, dict) or p.get("kind") not in names:
        return ["a panel is neither a run nor a lift"]
    out = []
    if p.get("name") not in names[p["kind"]]:
        out.append(f"the pack has no {p['kind']} {p.get('name')!r}")
    if not _degrees(p.get("leaves")):
        out.append(f"{p.get('name')!r} leaves at {p.get('leaves')!r}, not 0 to 359")
    return out


def _sign_problems(s, names, bounds):
    out = [] if s.get("reason") in REASONS else [f"reason {s.get('reason')!r} is not one of {', '.join(REASONS)}"]
    x, y = s.get("x"), s.get("y")
    if not (_finite(x) and _finite(y)):
        out.append(f"x {x!r}, y {y!r} is not a place")
    elif bounds and not (bounds["minX"] <= x <= bounds["maxX"] and bounds["minY"] <= y <= bounds["maxY"]):
        out.append(f"{x}, {y} is outside the pack")
    if not _degrees(s.get("heading")):
        out.append(f"heading {s.get('heading')!r} is not 0 to 359")
    panels = s.get("panels")
    if not isinstance(panels, list) or not 1 <= len(panels) <= MAX_PANELS:
        return out + [f"it needs 1 to {MAX_PANELS} panels"]
    return out + [why for p in panels for why in _panel_problems(p, names)]


def _left_problems(s):
    out = [] if s.get("why") in WHYS else [f"why {s.get('why')!r} is not one of {', '.join(WHYS)}"]
    return out + ([] if _finite(s.get("x")) and _finite(s.get("y")) else ["it has no x and y"])


def problems(features, meta):
    """what is wrong with the features' `trailSigns`, one line a sign; [] for a sound block or none"""
    if BLOCK not in features:
        return []
    block = features[BLOCK]
    if not isinstance(block, dict) or block.get("version") != VERSION:
        return [f"{BLOCK}: not version {VERSION}"]
    if not all(isinstance(block.get(k), list) for k in ("signs", "left")):
        return [f"{BLOCK}: signs and left are not both lists"]
    names = {kind: {f.get("name") for f in features.get(key) or []} - {None, ""} for kind, key in (("run", "runs"), ("lift", "lifts"))}
    out, seen = [], set()
    for key in ("signs", "left"):
        for i, s in enumerate(block[key]):
            sign = s.get("id") if isinstance(s, dict) else None
            if not isinstance(sign, str) or not sign:
                out.append(f"{BLOCK}: {key}[{i}] has no id")
                continue
            wrong = ["its id is there twice"] if sign in seen else []
            seen.add(sign)
            wrong += _sign_problems(s, names, meta.get("bounds")) if key == "signs" else _left_problems(s)
            if wrong:
                out.append(f"{BLOCK}: {sign!r}: {'; '.join(wrong)}")
    return out


# ------------------------------------------------------------------------------------------------ the report's line 24

def tally(whys):
    """"7 offMap, 1 trees", the most first"""
    return ", ".join(f"{n} {why}" for why, n in sorted(collections.Counter(whys).items(), key=lambda kv: (-kv[1], kv[0])))


def measure(features):
    """(signs standing, the named runs on no sign, all the named runs)"""
    signs = (features.get(BLOCK) or {}).get("signs") or []
    named = named_runs(features)
    on = {p["name"] for s in signs for p in s["panels"] if p["kind"] == "run"}
    return len(signs), sorted(named - on), named


def line(features, notes):
    """(status, detail). `notes` is what sign_gen.py wrote beside the pack ({} for a downloaded pack, whose own numbers
    are enough): the rule's commit, why each run has no sign, and what is wrong with the hand fixes"""
    signs, without, named = measure(features)
    if not named:
        return SKIP, "no named downhill run"
    if BLOCK not in features:
        return FAIL, (f"none in the pack: {notes.get('unavailable') or 'the signs stage has not run on it'}. The game works them "
                      "out itself")
    left = [s["why"] for s in features[BLOCK].get("left") or []]
    share = 1 - len(without) / len(named)
    parts = [f"{signs} stand" + (f", {len(left)} have no place ({tally(left)})" if left else ""),
             f"{len(named) - len(without)} of {len(named)} named downhill runs are on one ({int(share * 100)}%)"
             + (f"; the rest: {tally(r['why'] for r in notes['unsigned'])}" if notes.get("unsigned") else "")]
    if notes.get("rule"):
        parts.append(f"rule {notes['rule'][:8]}{' with local edits' if '+' in notes['rule'] else ''}")
    unknown, warned = notes.get("unknownFixes") or [], notes.get("fixWarnings") or []
    if unknown:
        parts.append(f"signs.json fixes no sign here: {', '.join(unknown)}")
    if warned:
        parts.append("placed by hand, to look at: " + ", ".join(f"{w['id']} ({w['why']})" for w in warned))
    status = FAIL if not signs else WARN if share < SIGNED_WARN or unknown or warned else PASS
    return status, "; ".join(parts)
