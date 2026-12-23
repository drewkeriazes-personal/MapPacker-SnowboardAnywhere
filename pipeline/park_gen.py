"""FEAT-824: a rideable lineup for a terrain park park_find.py found, written to resorts/<slug>/parks.json.

Generate and test (pipeline-toolbox): this proposes a spot and a size, and the game's own check (park_check.py) says what it
builds there and whether a rider lands it, so no jump's length or speed is written here. The rules here are about the line:
a main line of the biggest jumps that fit, a smaller one beside it where the run is wide enough, jumps where it is steep,
rails and boxes where it is mellow, room to set up between them, and clear ground all the way down. Nothing is random: the
same pack and the same check give the same file.

build_resort.py's `parks` stage runs it. A file without `"generated": true` is a person's and is never written.
"""
import json
import math
import os
import re
from dataclasses import dataclass

import numpy as np

import pack_content
import park_check
import park_find
import parks
import paths
import published
from canopy_spots import read_trees, run_half_width
from pack_geom import Heights
from pack_report import sample
from piste_dir import read_mask_channel

# the parks to make a lineup for. Drew rides 3 Kings before any other park gets one (MapPacker#485)
PARKS = {"park-city-mountain": ("3 Kings",)}

WIDE_M = 36                               # a park this wide takes two lines, LINES_APART_M apart (MapPacker#490)
LINES_APART_M = 16
SHIFTS_M = (0, 2, -2, 4, -4)              # how far the lines may move over to miss the trees, the least first
LANE_CLEAR_M = 4                          # no tree this near a line, all the way down it
JUMP_CLEAR_M = LINES_APART_M // 2         # nor this near a jump bigger than a small
MAX_MOGUL = 0.05                          # mogul strength (0..1) under a feature
JUMP_PITCH_DEG = 7                        # jumps where the ground falls this much over PITCH_OVER_M, else rails and boxes
PITCH_OVER_M = 40
MAX_JUMPS = 4                             # in one line
STEP_M, WINDOW_M = 10, 30                 # a jump's spots: every STEP_M, and this much further for a bigger one
START_M = 60                              # and this much for one that fits but needs more hill above it, from a stand
JIB_WINDOW_M = 10                         # a rail or box may move this far for even ground (MapPacker#490)
MAX_UNEVEN_M = 0.15                       # the ground off the straight line under a rail or box
MAX_BEND_M = 1.5                          # a feature is straight: how far the run may bend away from its end
WAY_OUT_M = 25                            # nothing on the last of the run


@dataclass(frozen=True)
class Level:
    name: str
    sizes: tuple                          # the jumps to try, the biggest first
    gap: float                            # metres from a feature's end to the next one
    jibs: tuple                           # (type, kind, length) in order; lengths by level from MapPacker#490


MAIN = Level("Main", ("large", "medium", "small"), 20, (
    ("box", "flat-down", 10), ("rail", "down", 11), ("box", "down-flat-down", 12), ("rail", "kinked", 12),
    ("rail", "rainbow", 9)))
SIDE = Level("Small", ("small",), 30, (
    ("box", "flat", 4.5), ("box", "flat-down", 6), ("rail", "flat", 6), ("box", "down", 7.3), ("rail", "flat-down", 7.3)))


class Ground:
    """what is under and beside a park's run, by metres down it and metres to its right"""

    def __init__(self, line, height, trees, mogul):
        self.line, self.height, self.trees, self.mogul = line, height, trees, mogul

    @classmethod
    def of(cls, pack_dir, meta, line):
        heights, trees, moguls = Heights(pack_dir, meta), read_trees(pack_dir), None
        if meta.get("moguls"):
            moguls = read_mask_channel(pack_dir, meta, 0, "moguls")
        return cls(line, lambda x, y: float(heights.window(x - 0.5, y + 0.5, 1, 1, 1)[0, 0]),
                   np.zeros((0, 2)) if trees is None else trees[:, :2],
                   lambda x, y: 0 if moguls is None else sample(moguls, meta["moguls"], x, y))

    def ahead(self, at, offset, length):
        """[x, y] every metre straight on from a feature's uphill end"""
        x, y, h = self.line.point(at, offset)
        d = np.arange(0, math.ceil(length) + 1)
        return np.column_stack([x + math.sin(h) * d, y + math.cos(h) * d])

    def pitch(self, at, offset):
        p = self.ahead(at, offset, PITCH_OVER_M)
        return math.degrees(math.atan2(self.height(*p[0]) - self.height(*p[-1]), PITCH_OVER_M))

    def uneven(self, at, offset, length):
        """how far the ground strays from the straight line from one end of a feature to the other, to the centimetre"""
        z = np.array([self.height(*p) for p in self.ahead(at, offset, length)])
        return round(float(np.abs(z - np.linspace(z[0], z[-1], len(z))).max()), 2)

    def clear(self, at, offset, length, half):
        """a feature here lies along the run, with no tree within `half` m and no moguls under it"""
        p = self.ahead(at, offset, length)
        end = self.line.point(at + length, offset)[:2]
        return (math.dist(p[-1], end) <= MAX_BEND_M and self._no_tree(p, half)
                and np.max(self.mogul(p[:, 0], p[:, 1])) <= MAX_MOGUL)

    def lane_clear(self, offset):
        lane = np.array([self.line.point(d, offset)[:2] for d in np.arange(0, self.line.length)])
        return self._no_tree(lane, LANE_CLEAR_M)

    def _no_tree(self, p, half):
        near = ((self.trees >= p.min(0) - half) & (self.trees <= p.max(0) + half)).all(1)
        return all(np.hypot(*(p - t).T).min() >= half for t in self.trees[near])


def flows(answer):
    """the check's yes, and a rider who only points it is at least as fast as the jump's sign, so a setup turn does not
    leave him short"""
    j = answer.get("jump")
    return answer["ok"] and (j is None or j["pointed"]["speed"] >= j["sign"]["speed"])


class Walk:
    """one line, laid from the top down: a jump's speed comes from the jump above it"""

    def __init__(self, ground, ask, level, offset, log):
        self.ground, self.ask, self.level, self.offset, self.log = ground, ask, level, offset, log
        self.end = ground.line.length - WAY_OUT_M
        self.features = []

    def down(self):
        at, jibs, jumps = 0, list(self.level.jibs), 0
        stand = 0             # where a rider starts with no speed for the check: the top, or below a rail, which it leaves out
        while at < self.end:
            f, length = self.jump(at, stand) if jumps < MAX_JUMPS else (None, 0)
            if f:
                jumps, stand = jumps + 1, None
            else:
                f = self.jib(at, *jibs[0]) if jibs else None
                if not f:
                    at += STEP_M
                    continue
                del jibs[0]
                length = f["length"]
                stand = f["at"] + length
            self.log(f"{self.level.name}: {f['type']} {f.get('size') or f['kind']} at {f['at']} m, {length:.0f} m long")
            self.features.append(f)
            at = f["at"] + math.ceil(length) + self.level.gap
        return self.features

    def jump(self, at, stand):
        """(the biggest jump within WINDOW_M of `at`, its length), or (None, 0). From a stand, its speed mark must be below
        `stand`"""
        sizes, best, last = self.level.sizes, (None, 0), at + WINDOW_M
        while at <= last and at < self.end and self.ground.pitch(at, self.offset) >= JUMP_PITCH_DEG:
            f = {"type": "jump", "size": sizes[0], "at": at, "offset": self.offset}
            answers = self.ask([{"name": self.level.name, "features": self.features + [f]}])[0]["features"][-1]["sizes"]
            wait = []                     # how much further down each size that fits has its speed mark on the run
            for size in sizes[:sizes.index(best[0]["size"])] if best[0] else sizes:
                length = self._fits(answers[size], at, size)
                if not length:
                    continue
                if stand is not None:
                    mark = answers[size]["jump"].get("speedMark")
                    if mark is None or mark > at - stand:
                        wait += [] if mark is None else [STEP_M * math.ceil((mark - (at - stand)) / STEP_M)]
                        continue
                best = {**f, "size": size}, length
                break
            if best[0] and best[0]["size"] == sizes[0]:
                break
            move = STEP_M
            if wait and not best[0]:
                move = min(wait)
                last = at + move + WINDOW_M
            last = max([last] + [at + w for w in wait if w <= START_M])
            at += move
        return best

    def _fits(self, answer, at, size):
        """the jump's length, or None"""
        if not flows(answer):
            return None
        length = answer["jump"]["length"]
        half = LANE_CLEAR_M if size == "small" else JUMP_CLEAR_M
        return length if at + length <= self.end and self.ground.clear(at, self.offset, length, half) else None

    def jib(self, at, kind, profile, length):
        """the rail or box on the evenest ground within JIB_WINDOW_M of `at`, or None"""
        spots = [(self.ground.uneven(a, self.offset, length), a) for a in range(at, at + JIB_WINDOW_M + 1)
                 if a + length <= self.end and self.ground.clear(a, self.offset, length, LANE_CLEAR_M)]
        uneven, a = min(spots, default=(math.inf, at))
        return {"type": kind, "kind": profile, "length": length, "at": a, "offset": self.offset} if uneven <= MAX_UNEVEN_M else None


def offsets(ground, width):
    """the lines' offsets to try, main line first: a pair where the park is wide enough, then one line"""
    half = LINES_APART_M // 2
    if width >= WIDE_M:
        for s in SHIFTS_M:
            if ground.lane_clear(s + half) and ground.lane_clear(s - half):
                yield s + half, s - half
                yield s - half, s + half
    for s in SHIFTS_M:
        if ground.lane_clear(s):
            yield (s,)


def lineup(ground, ask, width, log=print):
    """-> (lines, what the whole list's check took out, with why); no lines when nothing fits"""
    for pair in offsets(ground, width):
        lines = [{"name": level.name, "features": Walk(ground, ask, level, o, log).down()}
                 for level, o in zip((MAIN, SIDE), pair)]
        dropped = []
        while lines := [ln for ln in lines if ln["features"]]:
            bad = [(ln, i, a) for ln, got in zip(lines, ask(lines)) for i, a in enumerate(got["features"]) if not flows(a)]
            if not bad:
                return lines, dropped
            ln, i, a = bad[0]             # one at a time: taking it out changes the speed of what is below
            f = ln["features"].pop(i)
            dropped.append(f"{ln['name']}, {f.get('size') or f['kind']} {f['type']} at {f['at']} m: "
                           f"{a.get('reason') or 'pointed, slower than its sign'}")
            log("left out " + dropped[-1])
    return [], []


def season(trails):
    """the season of the resort's trail list, from the date in its source: "2025-26" for 2026-04-01"""
    y, m = map(int, re.findall(r"(\d{4})-(\d\d)-\d\d", trails["source"])[-1])
    y -= m < 8
    return f"{y}-{(y + 1) % 100:02d}"


def text(layout):
    """the layout as JSON with a feature on each line, as the hand-written ones have it"""
    return re.sub(r'\{\s+"type"[^}]*\}|\[[^][{}"]*\]', lambda m: json.dumps(json.loads(m[0])),
                  json.dumps(layout, indent=1, ensure_ascii=False))


def places(pack_dir, slug, resorts=None):
    """why the resort's parks.json no longer places on the pack's runs, or None"""
    try:
        pack_content.parks_for(pack_dir, slug, resorts)
    except SystemExit as e:
        return str(e)
    return None


def done(pack_dir, slug, resorts=None):
    """nothing to make: a person's file, a generated one that still places, or no park of PARKS here"""
    have = pack_content.read_parks(slug, resorts)
    if have is None:
        return slug not in PARKS
    return not have.get("generated") or places(pack_dir, slug, resorts) is None


def make(pack_dir, slug, cfg, resorts=None, log=print):
    """write resorts/<slug>/parks.json; -> False when a park of PARKS got no lineup (the reason is logged)"""
    have = pack_content.read_parks(slug, resorts)
    if have is not None and not have.get("generated"):
        log(f"resorts/{slug}/parks.json is hand-written: left alone")
        return True
    if slug not in PARKS:
        log("no park here gets a generated lineup yet (park_gen.py PARKS)")
        return True
    with open(os.path.join(pack_dir, "features.json"), encoding="utf-8") as f:
        feats = json.load(f)
    with open(os.path.join(pack_dir, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    trails = (published.load(slug, resorts) or {}).get("trails")
    found = {p.name: p for p in park_find.find(feats, published.trail_entries(trails), cfg.get("park_facts"))[0] if p.runs}
    out = {"generated": True, "check": park_check.UNITY_REF, "season": trails and season(trails), "sources": [trails["source"]] if trails else [],
           "note": "Made by pipeline/park_gen.py (FEAT-824), not the resort's own lineup: the biggest jumps the game's park "
                   "check (Unity commit `check`) builds and lands, then rails and boxes. To take it over, edit it and remove "
                   "`generated`.", "parks": []}
    missing = [name for name in PARKS[slug] if name not in found]
    try:
        for p in (found[name] for name in PARKS[slug] if name in found):
            run = next(r for r in feats["runs"] if r["osmId"] == p.runs[0])
            line = parks.Line(parks.centre_line(run["points"], run.get("area")))
            park = {"name": p.name, "osm": p.runs[0], "top": [round(float(v), 1) for v in line.p[0, :2]], "size": "small",
                    "found": p.outcome}

            def ask(lines):
                block = parks.build(feats, {"season": "a try", "sources": ["a try"], "parks": [{**park, "lines": lines}]})
                return park_check.ask(pack_dir, {"parks": block["parks"][:1], "pipes": block["pipes"]})["parks"][0]["lines"]

            log(f"{p.name}, {p.outcome}:")
            lines, dropped = lineup(Ground.of(pack_dir, meta, line), ask, 2 * run_half_width(run), lambda s: log("  " + s))
            if not lines:
                log(f"  {p.name}: no jump, rail or box fits on clear ground")
                missing.append(p.name)
                continue
            sizes = [f["size"] for ln in lines for f in ln["features"] if f["type"] == "jump"]
            out["parks"].append({**park, "size": max(sizes, key=parks.SIZES.index, default="small"), "lines": lines,
                                 **({"dropped": dropped} if dropped else {})})
            out["sources"] += [s for s in p.sources if s not in out["sources"]]
    except park_check.Unavailable as e:
        log(f"no lineup written: {e}")
        return False
    if missing:
        log(f"no lineup for {', '.join(missing)}")
    path = paths.parks_path(slug, resorts)
    if out["parks"]:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text(out) + "\n")
        log(f"wrote {path}")
    elif have and (why := places(pack_dir, slug, resorts)):
        os.remove(path)
        log(f"took out the old lineup: {why}")
    return not missing
