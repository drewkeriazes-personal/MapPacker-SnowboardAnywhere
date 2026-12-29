"""FEAT-824: a rideable lineup for a terrain park park_find.py found, written to resorts/<slug>/parks.json.

Generate and test (pipeline-toolbox): this proposes a spot and a size, and the game's own check (park_check.py) says what it
builds there and whether a rider lands it, so no jump's length or speed is written here. The rules here are about the line
(FEAT-890, from the hand layouts of Golden Peak, Freeway and Eldorado): a main line and a small one beside it where the cut
is wide enough (park_ground.py measures it), each a run of sections, jumps then rails and boxes, down to the end of the
run, with open snow between one section and the next; the main line's jumps a size smaller each section, so the way down
gets easier; room to set up between features; and nothing bigger than the park's level. Trees are not looked at one by one: one in the park stays, and
one in a line's way is taken out of the pack (park_trees.py, FEAT-838). Nothing is random: the same pack and the same
check give the same file.

build_resort.py's `parks` stage runs it. A file without `"generated": true` is a person's and is never written.
"""
import json
import math
import os
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace

import shapely

import pack_content
import park_check
import park_find
import park_research
import parks
import paths
import published
from canopy_spots import run_half_width
from park_ground import EDGE_M, STEP_M, Ground, in_the_way, read, stretches

# the parks to make a lineup for, and () where the resort has none and park_invent.py makes one: Drew rides these before any
# other resort gets one (MapPacker#558)
PARKS = {"park-city-mountain": ("3 Kings",), "keystone": ("A51", "Freda's Incubator"), "deer-valley": ()}

JUMP_PITCH_DEG = 5                        # no jump is asked for where the ground falls less over 40 m: the game builds none
MAX_ASIDE = 1                             # nor where the hill above it falls more to a side than down the line (Ground.aside)
# the longest of each size in the hand layouts (44, 59 and 65 m): a line that has picked up more speed than that gets a rail
LONGEST_JUMP_M = {"small": 45, "medium": 60, "large": 66}
JIB_PITCH_DEG = 4                         # and no rail or box where a rider would stop (the hand layouts' mellowest is 6)
WINDOW_M = 30                             # a jump's spots: every STEP_M, and this much further for a bigger one
START_M = 60                              # and this much for one that fits but needs more hill above it, from a stand
JOIN_M = 120                              # the game carries a rider's speed this far to the next jump; past it a new line starts
JIB_WINDOW_M = 10                         # a rail or box may move this far for even ground (MapPacker#490)
MAX_UNEVEN_M = 0.15                       # the ground off the straight line under a rail or box
WAY_OUT_M = 25                            # nothing on the last of the run
REST_M = 130                              # open snow after a section: past JOIN_M, so the next starts from a stand
SIDEWAYS = 4                              # metres down the run for each one across, where the cut's middle moves (taste call)
LONGEST_M = 1550                          # no park goes on for longer: Golden Peak's, the longest laid out by hand, is on a run of 1,547
SHORT_M = 300                             # a run this short is a beginner's place: room for a third line when it is easy


@dataclass(frozen=True)
class Level:
    name: str
    sizes: tuple                          # the jumps to try in each section down the run, the biggest first; the last again after
    gap: float                            # metres from a feature's end to the next one
    section: str                          # what one is, from the top: J a jump, or a rail or box where none fits; R a rail or box
    jibs: tuple                           # the rails and boxes, taken in turn


def jib(kind, profile, length, **make):
    """a rail or box: its length by level, and a `width` or `shape` where it is not the usual one, from MapPacker#490"""
    return {"type": kind, "kind": profile, "length": length, **make}


MAIN = Level("Main", (("large", "medium", "small"), ("medium", "small"), ("small",)), 20, "JJJJRRR", (
    jib("box", "flat-down", 10), jib("rail", "down", 11, shape="flat-bar"), jib("box", "down-flat-down", 12),
    jib("rail", "kinked", 12), jib("rail", "rainbow", 9, shape="tube")))
SIDE = Level("Small", (("small",),), 30, "JRRJJRR", (
    jib("box", "flat", 4.5, width=0.9), jib("box", "flat-down", 6, width=0.7), jib("rail", "flat", 6, shape="double"),
    jib("box", "down", 7.3), jib("rail", "flat-down", 7.3)))
RAILS = Level("Rails", ((),), 30, "RRRRR", (
    jib("rail", "flat", 6, shape="flat-bar"), jib("box", "rainbow", 6), jib("rail", "down-flat-down", 7.3),
    jib("box", "down", 7), jib("rail", "flat-down", 7, shape="double")))
EASY, UNKNOWN = "easy", "unknown"         # an easy park gets the small line's jumps, rails and boxes, mostly rails and boxes,
                                          # none longer than 7.3 m, a hand-made small park's longest
BIGGEST = {EASY: "small", "intermediate": "medium", UNKNOWN: "medium"}       # by level_of; any other level takes any size
NAMED = ((re.compile(r"beginner|progression|learn|first|little|kids|family", re.I), EASY),
         (re.compile(r"intermediate", re.I), "intermediate"), (re.compile(r"expert|advanced", re.I), "advanced"))


def levels(level, short=False):
    """the lines of a park of this level (`level_of`), across the run; a third only on an easy, `short` one, as at Eldorado"""
    if level == EASY:
        # as Eldorado's hand layout: a line of a jump and a box by turns, and lines with no jump beside it
        return (replace(SIDE, name=MAIN.name, section="JRJR"), RAILS, replace(RAILS, name="Boxes", jibs=SIDE.jibs))[:3 if short else 2]
    top = parks.SIZES.index(BIGGEST.get(level, parks.SIZES[-1]))
    return tuple(replace(ln, sizes=tuple(tuple(s for s in row if parks.SIZES.index(s) <= top) for row in ln.sizes))
                 for ln in (MAIN, SIDE))


def flows(answer):
    """the check's yes, and a rider who only points it is at least as fast as the jump's sign, so a setup turn does not
    leave him short"""
    j = answer.get("jump")
    return answer["ok"] and (j is None or j["pointed"]["speed"] >= j["sign"]["speed"])


class Walk:
    """one line, laid from the top down: a jump's speed comes from the jump above it"""

    def __init__(self, ground, ask, level, pieces, seed=0):
        """`pieces`: (start, end, the line's offset) of each stretch it runs through; `seed`: where its rails and boxes start in
        the level's list, so two runs of a park are not the same"""
        self.ground, self.ask, self.level, self.pieces, self.seed = ground, ask, level, pieces, seed
        self.features, self.free = [], 0

    def section(self, n):
        """what the line's section `n` is made of: "J", and rails and boxes from where the last section stopped in the list"""
        have, rails = self.level.jibs, self.level.section.count("R")
        jibs = iter(range(self.seed + n * rails, self.seed + (n + 1) * rails))
        return ["J" if c == "J" else have[next(jibs) % len(have)] for c in self.level.section]

    def down(self):
        section, todo, offset = 0, self.section(0), None
        at, stand = 0, 0      # where a rider starts with no speed for the check: the top, or below a rail, which it leaves out
        for start, end, self.offset in self.pieces:
            if offset not in (None, self.offset) and self.features:
                at = max(at, STEP_M * math.ceil((self.free + SIDEWAYS * abs(self.offset - offset)) / STEP_M))
            offset = self.offset
            at, self.end = max(at, start), min(end, self.ground.line.length - WAY_OUT_M)
            while at < self.end:
                if stand is None and at - self.free > JOIN_M:
                    stand = self.free
                sizes = self.level.sizes[min(section, len(self.level.sizes) - 1)] if todo[0] == "J" else ()
                f, length = self.jump(at, stand, sizes)
                if f:
                    stand = None
                    del todo[0]
                else:                     # no jump fits here, so the next rail or box comes first
                    i = next(i for i, what in enumerate(todo) if what != "J")
                    f = self.jib(at, todo[i])
                    if not f:
                        at += STEP_M
                        continue
                    del todo[i]
                    length = f["length"]
                    stand = f["at"] + length
                self.features.append({**f, "length": round(length, 1)})
                self.free = f["at"] + math.ceil(length)
                at = self.free + self.level.gap
                if all(what == "J" for what in todo):
                    section, todo = section + 1, self.section(section + 1)
                    at = self.free + REST_M
        return self.features

    def jump(self, at, stand, sizes):
        """(the biggest jump of `sizes` within WINDOW_M of `at`, its length), or (None, 0). From a stand, its speed mark must
        be below `stand`"""
        best, last, answers = (None, 0), at + WINDOW_M, {}
        above = split("", self.features)[-1]["features"] if self.features and at - self.free <= JOIN_M else []
        end = reach(above)

        def asked(a):
            f = {"type": "jump", "size": sizes[0], "at": a, "offset": self.offset}
            line = {"name": self.level.name, "features": (above if a - self.free <= JOIN_M else []) + [f]}
            return self.ask([line])[0]["features"][-1]["sizes"]
        while sizes and at <= min(last, end) and at < self.end and self.ground.pitch(at, self.offset) >= JUMP_PITCH_DEG:
            f = {"type": "jump", "size": sizes[0], "at": at, "offset": self.offset}
            if at not in answers:         # the first spot alone, as it mostly fits; then the rest of the window at once
                spots = [a for a in range(at, last + 1, STEP_M) if a < self.end][:None if answers else 1]
                with ThreadPoolExecutor(len(spots)) as ex:
                    answers.update(zip(spots, ex.map(asked, spots)))
            wait = []                     # how much further down each size that fits has its speed mark on the run
            for size in sizes[:sizes.index(best[0]["size"])] if best[0] else sizes:
                length = self._fits(answers[at][size], size, at, end == math.inf)
                if not length:
                    continue
                if stand is not None:
                    mark = answers[at][size]["jump"].get("speedMark")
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

    def _fits(self, answer, size, at, first):
        """the jump's length, or None; `first`: no jump above it gives a rider speed"""
        if not flows(answer):
            return None
        length = answer["jump"]["length"]
        return length if (length <= LONGEST_JUMP_M[size] and at + length <= self.end and self.ground.fits(at, self.offset, length)
                          and self.ground.aside(at, self.offset, first) <= MAX_ASIDE) else None

    def jib(self, at, what):
        """the rail or box on the evenest ground within JIB_WINDOW_M of `at`, or None"""
        length = what["length"]
        spots = [(self.ground.uneven(a, self.offset, length), a) for a in range(at, at + JIB_WINDOW_M + 1)
                 if a + length <= self.end and self.ground.pitch(a, self.offset) >= JIB_PITCH_DEG
                 and self.ground.fits(a, self.offset, length)]
        uneven, a = min(spots, default=(math.inf, at))
        return {**what, "at": a, "offset": self.offset} if uneven <= MAX_UNEVEN_M else None


def reach(above):
    """how far down a line the next jump may stand: past JOIN_M below the last one the game has a rider start from a stand, but
    he comes off the rails between at speed"""
    return max((f["at"] + f["length"] + JOIN_M for f in above if f["type"] == "jump"), default=math.inf)


def split(name, features):
    """a line's features as the lines the game rides: past JOIN_M with nothing the next one starts from a stand"""
    out = []
    for f in features:
        if not out or f["at"] - out[-1][-1]["at"] - out[-1][-1].get("length", 0) > JOIN_M:
            out.append([])
        out[-1].append(f)
    return [{"name": f"{name} {i + 1}" if i else name, "features": fs} for i, fs in enumerate(out)]


def whole(lines):
    """the lines with something in them, without a jump, rail or box that stands alone, unless that is all there is"""
    lines = [ln for ln in lines if ln["features"]]
    return [ln for ln in lines if len(ln["features"]) > 1] or lines


def lineup(ground, ask, level=None, log=print, seed=0):
    """-> (lines, what the whole list's check took out, with why); no lines when nothing fits"""
    across = levels(level, ground.line.length < SHORT_M)
    pieces = stretches(ground.bands, len(across))
    bottom = pieces[0].start + LONGEST_M if pieces else 0
    walks = [Walk(ground, ask, lv, [(s.start, min(s.end, bottom), s.offsets[i]) for s in pieces
                                   if i < len(s.offsets) and s.start < bottom], seed)
             for i, lv in enumerate(across)]
    with ThreadPoolExecutor(len(walks)) as ex:          # no line's jumps are asked about beside another's, so the order is free
        lines = [part for w, fs in zip(walks, ex.map(Walk.down, walks)) for part in split(w.level.name, fs)]
    lines = whole(lines)
    for ln in lines:
        log(f"{ln['name']}: " + ", ".join(f"{f.get('size') or f['kind']} {f['type']} at {f['at']} m" for f in ln["features"]))
    dropped = []
    while lines := whole(lines):
        got = [(ln, i, a) for ln, row in zip(lines, ask(lines)) for i, a in enumerate(row["features"])]
        bad = [(ln, i, a) for ln, i, a in got
               if not flows(a) or "jump" in a and ln["features"][i]["at"] > reach(ln["features"][:i])]
        if not bad:
            for ln, i, a in got:          # a jump's length, for the trees in its way (park_trees.py); no pack or game reads it
                if "jump" in a:
                    ln["features"][i]["length"] = round(a["jump"]["length"], 1)
            return lines, dropped
        ln, i, a = bad[0]                 # one at a time: taking it out changes the speed of what is below
        f = ln["features"].pop(i)
        dropped.append(f"{ln['name']}, {f.get('size') or f['kind']} {f['type']} at {f['at']} m: "
                       f"{a.get('reason') or ('pointed, slower than its sign' if not flows(a) else 'too far below the last jump')}")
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


def fails(pack_dir, slug, resorts=None):
    """what the game no longer builds or lands on this build's ground, as text, or None (also when the check cannot run)"""
    try:
        report = park_check.ask(pack_dir, pack_content.parks_for(pack_dir, slug, resorts)[1])
    except park_check.Unavailable as e:
        print(f"  the lineup was not checked on this build: {e}")
        return None
    bad = [f"{p['name']}, {ln['name']}, {f['type']} at {f['at']} m: {f.get('reason')}"
           for p in report["parks"] for ln in p["lines"] for f in ln["features"] if not f["ok"]]
    return "; ".join(bad) or None


def done(pack_dir, slug, resorts=None):
    """nothing to make: a person's file, no park of PARKS here, or a generated one that places and passes the check on this
    build's ground (a new park's first build is groomed only from the second on)"""
    have = pack_content.read_parks(slug, resorts)
    if have is None:
        return slug not in PARKS
    if have.get("generated") and not have.get("parks"):
        return have.get("check") == park_check.UNITY_REF     # `none`: asked again when the game's jumps change
    return not have.get("generated") or (places(pack_dir, slug, resorts) is None and fails(pack_dir, slug, resorts) is None)


def pieces_of(found, feats, research):
    """[(name, run)] of a park, a layout park for each of its runs: A51 is A51 I-70, A51 Park Lane and A51 Main Street"""
    by_id = {r["osmId"]: r for r in feats["runs"]}
    said = {f["run"]: f["name"] for f in (research.get("parks") or {}).get(found.name, []) if f.get("run") and f.get("name")}
    if len(found.runs) == 1:
        return [(found.name, by_id[found.runs[0]])]
    out = []
    for i, way in enumerate(found.runs):
        own = said.get(way) or by_id[way].get("name")
        out.append((f"{found.name} {own if own and own != found.name else i + 1}", by_id[way]))
    return out


def level_of(name, run, research):
    """the park's level: a source's word, else its name's, else easy on an easy run. A run with no difficulty is easy when it is
    short and UNKNOWN when not: not known is not "any size" (MapPacker#485). A harder run says nothing of a park on it:
    Golden Peak's and Freeway's are intermediate, with Larges"""
    said = [f["level"] for f in (research.get("parks") or {}).get(name, []) if "level" in f]
    said += [level for words, level in NAMED if words.search(name)]
    if said:
        return said[0]
    if run.get("difficulty"):
        return EASY if run["difficulty"] in ("novice", EASY) else None
    return EASY if parks.Line(parks.centre_line(run["points"], run.get("area"))).length < SHORT_M else UNKNOWN


def lay(pack_dir, feats, meta, park, run, level, blocked, pipes=(), log=print):
    """-> (the park with its lines, size and width, or None when nothing fits; its Ground). `pipes` stand beside it, in a
    layout's shape"""
    line = parks.Line(parks.centre_line(run["points"], run.get("area")))
    ground = Ground.of(pack_dir, meta, line, blocked)
    wide = 2 * max([run_half_width(run)] + [abs(o) + EDGE_M for s in stretches(ground.bands, 3) + stretches(ground.bands) for o in s.offsets])
    park = {**park, "osm": run["osmId"], "top": [round(float(v), 1) for v in line.p[0, :2]], "size": "small", "width": wide}

    def ask(lines):
        block = parks.build(feats, {"season": "a try", "sources": ["a try"], "parks": [{**park, "lines": lines}], "pipes": list(pipes)})
        return park_check.ask(pack_dir, {"parks": block["parks"][:1], "pipes": block["pipes"]})["parks"][0]["lines"]

    with park_check.loaded(pack_dir):
        lines, dropped = lineup(ground, ask, level, lambda s: log("  " + s), run["osmId"])
    if not lines:
        return None, ground
    fs = [f for ln in lines for f in ln["features"]]
    return {**park, "size": max((f["size"] for f in fs if f["type"] == "jump"), key=parks.SIZES.index, default="small"),
            "width": 2 * max(run_half_width(run), *(abs(f["offset"]) + EDGE_M for f in fs)), "lines": lines,
            **({"dropped": dropped} if dropped else {})}, ground


def invented(pack_dir, feats, meta, research, out, log):
    """a park of our own in the layout `out`, or its `none`: why no run here takes one"""
    import park_invent                    # here: it builds on this module
    park, why = park_invent.invent(pack_dir, feats, meta, research, log)
    out["sources"].append((research.get("noPark") or {}).get("source") or "no source names a terrain park here")
    if park:
        out["parks"].append(park)
        out["note"] += " The resort has no such park: this one is invented."
    else:
        out["none"] = why
        log(f"no park: {why}")


def make(pack_dir, slug, resorts=None, log=print):
    """write resorts/<slug>/parks.json; -> False when a park of PARKS got no lineup (the reason is logged)"""
    have = pack_content.read_parks(slug, resorts)
    if have is not None and not have.get("generated"):
        log(f"resorts/{slug}/parks.json is hand-written: left alone")
        return True
    if slug not in PARKS:
        log("no park here gets a generated lineup yet (park_gen.py PARKS)")
        return True
    feats, meta = read(pack_dir, "features.json"), read(pack_dir, "meta.json")
    trails = (published.load(slug, resorts) or {}).get("trails")
    research = park_research.read(slug, resorts)
    found = {p.name: p for p in park_find.find(feats, published.trail_entries(trails), research)[0] if p.runs and p.kind == "park"}
    out = {"generated": True, "check": park_check.UNITY_REF, "season": season(trails) if trails else research.get("season"),
           "sources": [trails["source"]] if trails else [],
           "note": "Made by pipeline/park_gen.py (FEAT-824), not the resort's own lineup: the jumps the game's park check (Unity "
                   "commit `check`) builds and lands, with rails and boxes. To take it over, edit it and remove `generated`.",
           "parks": []}
    missing, laid = [name for name in PARKS[slug] if name not in found], shapely.Polygon()
    try:
        park_check.tool()                 # once, before several ask at the same time
        if not PARKS[slug]:
            invented(pack_dir, feats, meta, research, out, log)
        for p in (found[name] for name in PARKS[slug] if name in found):
            got = 0
            for name, run in pieces_of(p, feats, research):
                log(f"{name}, {p.outcome}:")
                blocked = in_the_way(feats, run).union(laid)
                park, ground = lay(pack_dir, feats, meta, {"name": name, "found": p.outcome}, run,
                                   level_of(p.name, run, research), blocked, log=log)
                if not park:
                    log(f"  {name}: no jump, rail or box fits")
                    continue
                got += 1
                out["parks"].append(park)
                laid = laid.union(ground.keep_off(f for ln in park["lines"] for f in ln["features"]))
            if not got:
                missing.append(p.name)
                continue
            out["sources"] += [s for s in p.sources if s not in out["sources"]]
    except park_check.Unavailable as e:
        log(f"no lineup written: {e}")
        return False
    if missing:
        log(f"no lineup for {', '.join(missing)}")
    path = paths.parks_path(slug, resorts)
    if out["parks"] or "none" in out:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text(out) + "\n")
        log(f"wrote {path}")
    elif have and (why := places(pack_dir, slug, resorts)):
        os.remove(path)
        log(f"took out the old lineup: {why}")
    return not missing
