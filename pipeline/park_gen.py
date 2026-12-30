"""FEAT-824: a rideable lineup for a terrain park park_find.py found, written to resorts/<slug>/parks.json.

Generate and test (pipeline-toolbox): this proposes a spot and a size, and the game's own check (park_check.py) says what it
builds there and whether a rider lands it, so no jump's length or speed is written here. The rules here are about the line
(FEAT-890, from the hand layouts of Golden Peak, Freeway and Eldorado): the park goes on the open slope park_slope.py finds
round the mapped run, with a main line and smaller ones beside it, as many as its width holds (park_ground.py), each a run of
sections, jumps then rails and boxes, down to the end of the slope, with open snow between one section and the next; the main
line's jumps a size smaller each section, so the way down gets easier; room to set up between features; and nothing bigger than
the park's level. Trees are not looked at one by one: one in the park stays, and one in a line's way is taken out of the pack
(park_trees.py, FEAT-838). Nothing is random: the same pack and the same check give the same file.

Every park found with a run gets one, and a resort where none takes a feature gets an invented one (park_invent.py). A lineup
that still places and passes the check stays as it is, so a rebuild lays only what is missing.

build_resort.py's `parks` stage runs it (park_stage.py). A file without `"generated": true` is a person's and is never written.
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
import park_slope
import parks
import paths
import published
from canopy_spots import run_half_width
from park_ground import (EDGE_M, OWN_ACROSS, SECTION_M, STEP_M, Ground, Stretch, corridor, in_the_way, own_stretches, piece, read,
                         run_stretches, share)
from park_slope import MAX_ASIDE, MIN_BELOW_M, RAIL_DEG as JIB_PITCH_DEG, SIDEWAYS
from stages import Failed

JUMP_PITCH_DEG = 5                        # no jump is asked for where the ground falls less over 40 m: the game builds none
WINDOW_M = 30                             # a jump's spots: every STEP_M, and this much further for a bigger one
START_M = 60                              # and this much for one that fits but needs more hill above it, from a stand
SLOWER_M = 60                             # and this much where the line brings him too fast: he comes off a jump faster than the
                                          # check has it, and the snow has taken most of that by here (measured, FEAT-890)
JOIN_M = 120                              # the game carries a rider's speed this far to the next jump; past it a new line starts
JIB_WINDOW_M = 10                         # a rail or box may move this far for even ground (MapPacker#490)
MAX_UNEVEN_M = 0.15                       # the ground off the straight line under a rail or box
WAY_OUT_M = 25                            # nothing on the last of the run
REST_M = 130                              # open snow after a section: past JOIN_M, so the next starts from a stand
LONGEST_M = 1550                          # no park goes on for longer: Golden Peak's, the longest laid out by hand, is on a run of 1,547
EASY_M = 600                              # nor an easy one for longer than this, its further sections with it (taste call: by hand
                                          # Eldorado's run is 247 m and Small Features 270 m, and Copper's Roundabout goes on for 2,939)
CUT_M = 50                                # a park along its run ends at the next of these below its last feature: a feature that moves
                                          # a little must not move the ground it was fitted to
MIN_FEATURES = 3                          # fewer is no park (taste call)
MIN_PIECE_M = 100                         # nor is a mapped piece shorter than this: Snowmass Park has scraps of 79 and 27 m
# a way with this much of its ground on the rest of its park, or on a park already laid, is the same park drawn twice. Measured on the
# 21 packs of Dec 29: Tremblant's four outlines lie 0.68 to 0.99 on the trails they are drawn round, and no two real parks share more
# than Heavenly's Groove Park 1 and 2 (0.29), Chipmunk 2 and 3 (0.24) or Kicker Lane and Capital Park (0.19, one start)
SAME_GROUND = 0.5
STYLED = {"natural": "a natural park: its features are logs and snow shapes, and none of ours go in it",
          "pipe": "a halfpipe, and none is made up"}
SHORT_M = 300                             # a run this short is a beginner's place: room for a third line when it is easy
STAGGER_M = 20                            # each line of an easy park starts this much below the last, half of a small rail and its gap
LIFT_M = 100                              # the small lines go on the side of a lift this near, as at Golden Peak (taste call)
UNNAMED = "Terrain Park"                  # a park OSM maps with no name
TRY = {"season": "a try", "sources": ["a try"]}      # what a layout must say, for one that is only asked about
LOWER = " - Lower"                        # the name of a park's second slope; the third is " - Lower 2"


@dataclass(frozen=True)
class Level:
    name: str
    sizes: tuple                          # the jumps to try in each section down the run, the biggest first; the last again after
    gap: float                            # metres from a feature's end to the next one
    section: str                          # what one is, from the top: J a jump, or a rail or box where none fits; R a rail or box
    jibs: tuple                           # the rails and boxes, taken in turn
    big: int = 9                          # how many jumps of a section may be the biggest size, the rest a size smaller


def jib(kind, profile, length, **make):
    """a rail or box: its length by level, and a `width` or `shape` where it is not the usual one, from MapPacker#490"""
    return {"type": kind, "kind": profile, "length": length, **make}


MAIN = Level("Main", (("large", "medium", "small"), ("medium", "small"), ("small",)), 20, "JJJJRRR", (
    jib("box", "flat-down", 10), jib("rail", "down", 11, shape="flat-bar"), jib("box", "down-flat-down", 12),
    jib("rail", "kinked", 12), jib("rail", "rainbow", 9, shape="tube")))
SIDE = Level("Small", (("small",),), 30, "JRRJJRR", (
    jib("box", "flat", 4.5, width=0.9), jib("box", "flat-down", 6, width=0.7), jib("rail", "flat", 6, shape="double"),
    jib("box", "down", 7.3), jib("rail", "flat-down", 7.3)))
# beside the main line where there is room for a third: Golden Peak's medium jumps with rails and boxes below them
MID = Level("Medium", (("medium", "small"), ("small",)), 20, "JJRRR", MAIN.jibs[2:] + MAIN.jibs[:2])
RAILS = Level("Rails", ((),), 30, "RRRRR", (
    jib("rail", "flat", 6, shape="flat-bar"), jib("box", "rainbow", 6), jib("rail", "down-flat-down", 7.3),
    jib("box", "down", 7), jib("rail", "flat-down", 7, shape="double")))
EASY, UNKNOWN = "easy", "unknown"         # an easy park gets the small line's jumps, rails and boxes, mostly rails and boxes,
                                          # none longer than 7.3 m, a hand-made small park's longest
BIGGEST = {EASY: "small", "intermediate": "medium", UNKNOWN: "medium"}       # by level_of; any other level takes any size
NAMED = ((re.compile(r"beginner|progression|learn|first|little|kids|family", re.I), EASY),
         (re.compile(r"intermediate", re.I), "intermediate"), (re.compile(r"expert|advanced", re.I), "advanced"))


def levels(level, short=False, lanes=2, after=0):
    """the lines of a park of this level (`level_of`), the biggest first; a third on an easy, `short` one, as at Eldorado, and
    on any other where its slope has room for `lanes`. `after`: the park's sections above these lines"""
    if level == EASY:
        # as Eldorado's hand layout: a line of a jump and a box by turns, and lines with no jump beside it
        return (replace(SIDE, name=MAIN.name, section="JRJR"), RAILS, replace(RAILS, name="Boxes", jibs=SIDE.jibs))[:3 if short else 2]
    top = parks.SIZES.index(BIGGEST.get(level, parks.SIZES[-1]))
    return tuple(replace(ln, sizes=tuple(tuple(s for s in row if parks.SIZES.index(s) <= top) for row in ln.sizes[after:] or ln.sizes[-1:]))
                 for ln in ((MAIN, SIDE) if lanes < 3 else (MAIN, MID, SIDE, RAILS)[:lanes]))


def flows(answer):
    """the check's yes, and a rider who only points it is at least as fast as the jump's sign, so a setup turn does not
    leave him short"""
    j = answer.get("jump")
    return answer["ok"] and (j is None or j["pointed"]["speed"] >= j["sign"]["speed"])


class Walk:
    """one line, laid from the top down: a jump's speed comes from the jump above it"""

    def __init__(self, ground, ask, level, pieces, seed=0, top=0, rests=True, ride=None):
        """`pieces`: (start, end, the line's offset) of each stretch it runs through; `seed`: where its rails and boxes start in
        the level's list, so two runs of a park are not the same; `top`: nothing stands above this; `rests`: False on an open slope
        of its own, which ends where the slope does, so it is no place to leave open snow with no room for a section below it;
        `ride`: the lines ridden whole (park_check.ride)"""
        self.ground, self.ask, self.level, self.pieces, self.seed, self.top, self.rests = ground, ask, level, pieces, seed, top, rests
        self.features, self.free, self.ride = [], 0, ride

    def section(self, n):
        """what the line's section `n` is made of: "J", and rails and boxes from where the last section stopped in the list"""
        have, rails = self.level.jibs, self.level.section.count("R")
        jibs = iter(range(self.seed + n * rails, self.seed + (n + 1) * rails))
        return ["J" if c == "J" else have[next(jibs) % len(have)] for c in self.level.section]

    def down(self):
        section, todo, offset = 0, self.section(0), None
        # where a rider starts with no speed for the check: the top or the snow above it, or below a rail, which it leaves out
        at, stand = self.top, -self.ground.above
        for start, end, self.offset in self.pieces:
            if offset not in (None, self.offset) and self.features:
                at = max(at, STEP_M * math.ceil((self.free + SIDEWAYS * abs(self.offset - offset)) / STEP_M))
            offset = self.offset
            at, self.end = max(at, start), min(end, self.ground.line.length - WAY_OUT_M)
            while at < self.end:
                if stand is None and at - self.free > JOIN_M:
                    stand = self.free
                sizes = self.level.sizes[min(section, len(self.level.sizes) - 1)] if todo[0] == "J" else ()
                if self.level.section.count("J") - todo.count("J") >= self.level.big:
                    sizes = sizes[1:] or sizes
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
                    if self.rests or self.pieces[-1][1] - self.free >= REST_M + SECTION_M:
                        at = self.free + REST_M
        return self.features

    def jump(self, at, stand, sizes):
        """(the biggest jump of `sizes` within WINDOW_M of `at`, its length), or (None, 0). From a stand, its speed mark must
        be below `stand`"""
        best, last, slower, answers = (None, 0), at + WINDOW_M, at + SLOWER_M, {}
        above = split("", self.features)[-1]["features"] if self.features and at - self.free <= JOIN_M else []
        end = reach(above)

        def above_at(a):
            return above if a - self.free <= JOIN_M else []

        def asked(a):
            f = {"type": "jump", "size": sizes[0], "at": a, "offset": self.offset}
            line = {"name": self.level.name, "features": above_at(a) + [f]}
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
                if self.ride and any(self.ride([{"name": self.level.name, "features": above_at(at) + [{**f, "size": size}]}])[0]):
                    last = slower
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
        return length if (length <= parks.LONGEST_JUMP_M[size] and at + length <= self.end and self.ground.fits(at, self.offset, length)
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


def jumped(features):
    """how much jumping a line has: a Large counts three Smalls, and of two lines with as much the one with more Larges is first"""
    sizes = [1 + parks.SIZES.index(f["size"]) for f in features if f["type"] == "jump"]
    return sum(sizes), sizes.count(3)


def lineup(ground, ask, level=None, log=print, seed=0, pieces=None, ride=None, after=0, most=LONGEST_M, bottom=math.inf):
    """-> (lines, what the whole list's check took out, with why); no lines when nothing fits. `pieces`: the stretches of a park on
    a line of its own; any other's are its run's. `ride`: the lines ridden whole; `after`: the park's sections above this one; `most`: how
    long it may be; `bottom`: where on the line it must end"""
    own = pieces is not None
    across = levels(level, ground.line.length < SHORT_M, max((len(s.offsets) for s in pieces or ()), default=2), after)
    if pieces is None:
        pieces = run_stretches(ground.bands, len(across))
    bottom = min(bottom, pieces[0].start + most) if pieces else 0
    lanes = [[(s.start, min(s.end, bottom), s.offsets[i]) for s in pieces if i < len(s.offsets) and s.start < bottom]
             for i in range(len(across))]

    easy, first = level == EASY, []

    def down(level, lane, i=0):
        return Walk(ground, ask, level, lane, seed, STAGGER_M * i if easy else 0, not own, ride).down()
    with ThreadPoolExecutor(len(across)) as ex:         # no line's jumps are asked about beside another's, so the order is free
        if not easy:                      # a pipe or a side slope takes from some lanes: the main line gets the best. And after two
            # of the biggest jumps he may come too fast for a third, but not for smaller ones
            tried = [(i, ex.submit(down, lv, lane)) for lv in (across[0], replace(across[0], big=2)) for i, lane in enumerate(lanes)]
            best, features = max(((i, t.result()) for i, t in tried), key=lambda t: jumped(t[1]), default=(0, []))
            first, lanes, across = [(across[0], features)], lanes[:best] + lanes[best + 1:], across[1:]
        rest = ex.map(down, across, lanes, range(len(across)))
        lines = [part for lv, fs in [*first, *zip(across, rest)] for part in split(lv.name, fs)]
    lines = whole(lines)
    for ln in lines:
        log(f"{ln['name']}: " + ", ".join(f"{f.get('size') or f['kind']} {f['type']} at {f['at']} m" for f in ln["features"]))
    dropped = []
    while lines := whole(lines):
        got = [(ln, i, a) for ln, row in zip(lines, ask(lines)) for i, a in enumerate(row["features"])]
        bad = [(ln, i, a) for ln, i, a in got
               if not flows(a) or "jump" in a and ln["features"][i]["at"] > reach(ln["features"][:i])]
        if not bad and ride:
            bad = [(ln, i, {"reason": why}) for ln, row in zip(lines, ride(lines)) for i, why in enumerate(row) if why]
        if not bad:
            for ln, i, a in got:          # a jump's length, for the trees in its way (park_trees.py); no pack or game reads it
                if "jump" in a:
                    ln["features"][i]["length"] = round(a["jump"]["length"], 1)
            return lines, dropped
        ln, i, a = bad[0]                 # one at a time: taking it out changes the speed of what is below
        f = ln["features"].pop(i)
        dropped.append(f"{ln['name']}, {f.get('size') or f['kind']} {f['type']} at {f['at']} m: "
                       f"{a.get('reason') or ('too far below the last jump' if flows(a) else 'pointed, slower than its sign')}")
        log("left out " + dropped[-1])
    return [], []


def season(trails):
    """the season of the resort's trail list, from the date in its source: "2025-26" for 2026-04-01"""
    y, m = map(int, re.findall(r"(\d{4})-(\d\d)-\d\d", trails["source"])[-1])
    y -= m < 8
    return f"{y}-{(y + 1) % 100:02d}"


def built(meta):
    """the day the pack was built, from its stamp: 2026-12-29 of 20261229T020421Z-5dc952"""
    return re.sub(r"^(\d{4})(\d\d)(\d\d).*", r"\1-\2-\3", meta["build"])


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
    """what the game no longer builds or lands on this build's ground, a jump at a time and in whole lines, as text, or None (also
    when the check cannot run)"""
    try:
        return "; ".join(what for _, what in park_check.wrong(pack_dir, pack_content.parks_for(pack_dir, slug, resorts)[1])[1]) or None
    except park_check.Unavailable as e:
        print(f"  the lineup was not checked on this build: {e}")
        return None


def done(pack_dir, slug, resorts=None):
    """nothing to make: a person's file, or a generated one that has each park found here, or why it has no lineup, and that
    places and passes the check on this build's ground (a new park's first build is groomed only from the second on)"""
    have = pack_content.read_parks(slug, resorts)
    if have is not None and not have.get("generated") or not _has_runs(pack_dir):
        return True
    if have is None or (have.get("none") or have.get("without")) and have.get("check") != park_check.UNITY_REF:
        return False                      # what takes no lineup is asked about again when the game's jumps change
    entries = {(p["name"], p["osm"]): p.get("found") for p in have["parks"]}
    without = {(w["name"], w["osm"]) for w in have.get("without") or []}
    trails, research = _read(slug, resorts)
    for w in wanted(read(pack_dir, "features.json"), trails, research):
        if (w.name, w.run["osmId"]) not in without and (w.park.style or entries.get((w.name, w.run["osmId"])) != w.park.outcome):
            return False
    if not have["parks"]:
        return "none" in have
    return places(pack_dir, slug, resorts) is None and fails(pack_dir, slug, resorts) is None


def _has_runs(pack_dir):
    return os.path.isfile(os.path.join(pack_dir, "features.json"))


def _read(slug, resorts):
    """-> (the resort's published trail list or None, what a person read about its parks)"""
    return (published.load(slug, resorts) or {}).get("trails"), park_research.read(slug, resorts)


@dataclass(frozen=True)
class Wanted:
    """a park found (park_find.Found), the name of its entry, its run, only the part of it that is the park where a source says
    which, and why it gets no lineup before any is tried"""
    park: park_find.Found
    name: str
    run: dict
    no: str | None


def wanted(feats, trails, research):
    """every park found with a run, the placed before the estimated. No two entries have one name, which stops the content stage:
    Whistler's Chipmunk Park is three ways called Chipmunk"""
    found = [p for p in park_find.find(feats, published.trail_entries(trails), research)[0] if p.runs and p.kind == "park"]
    out, names = [], set()
    for p in sorted(found, key=lambda p: p.outcome != "placed"):
        parts, ground = {way: part for way, *part in p.parts}, shapely.Polygon()
        for own, run in pieces_of(p, feats, research):      # an area comes after the trails it is drawn round
            own = own or UNNAMED
            name = next(n for n in (f"{own} {i}" if i > 1 else own for i in range(1, len(names) + 2)) if n not in names)
            names.add(name)
            line = parks.Line(parks.centre_line(run["points"], run.get("area")))
            if part := parts.get(run["osmId"]):
                run = {**run, "points": piece(line, part[0], min(part[1], line.length)), "area": False, "part": part}
                line = parks.Line(run["points"])
            here = corridor(run)
            no = (f"{STYLED[p.style[0]]} ({p.style[1]})" if p.style else
                  f"{line.length:.0f} m long, too short for a park" if line.length < MIN_PIECE_M else
                  "the same ground as the rest of the park" if share(here, ground) >= SAME_GROUND else None)
            ground = ground.union(here)
            out.append(Wanted(p, name, run, no))
    return out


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


def small_side(feats, line):
    """the side of a park's line its small lines go on: -1 the rider's left, 1 his right, where a lift is"""
    x, y, h = line.point(line.length / 2)
    lifts = [shapely.LineString([p[:2] for p in sorted([*l["stations"], *l["towers"]], key=lambda p: -p[2])])
             for l in feats.get("lifts") or [] if len([*l["stations"], *l["towers"]]) > 1]
    near = min(lifts, key=lambda l: l.distance(shapely.Point(x, y)), default=None)
    if near is None or near.distance(shapely.Point(x, y)) > LIFT_M:
        return -1
    p = near.interpolate(near.project(shapely.Point(x, y)))
    return 1 if (p.x - x) * math.cos(h) - (p.y - y) * math.sin(h) > 0 else -1


def open_lanes(ground, pieces):
    """`pieces` without the lanes where a pipe, a tower or another run is in the way over half of a stretch"""
    out = []
    for s in pieces:
        d = range(s.start, min(s.end, math.ceil(ground.line.length)), STEP_M)
        kept = tuple(o for o in s.offsets
                     if 2 * sum(ground.blocked.intersects(shapely.Point(ground.line.point(v, o)[:2])) for v in d) <= len(d))
        out += [Stretch(s.start, s.end, kept)] if kept else []
    return out


def lay(pack_dir, feats, meta, park, run, level, blocked, pipes=(), log=print, keep=None):
    """-> ([(a park with its lines, size and width, its Ground)], None), the park on the best slope round `run` and its further
    sections, each straight down the next slope below; or ([], why there is none). `pipes` stand beside it, in a layout's
    shape; `keep`: the line an earlier lineup had"""
    line, search = parks.Line(parks.centre_line(run["points"], run.get("area"))), blocked
    if pipes:
        block = parks.build(feats, {**TRY, "pipes": list(pipes),
                                    "parks": [{**park, "osm": run["osmId"], "size": "small", "lines": []}]})
        # the game leaves out what touches a pipe's snow, so no lane goes within half a Large of it; the search adds a cell itself
        snow = shapely.union_all([parks.pipe_snow(p) for p in block["pipes"] if p.get("width") and p.get("wall")])
        search = blocked.union(snow.buffer(parks.HALF_WIDTH_M["large"] - park_slope.CELL_M))
    field = park_slope.Field.of(pack_dir, meta, feats, run, line, search)
    whys, easy = [], level == EASY
    most = EASY_M if easy else LONGEST_M
    with park_check.loaded(pack_dir):
        for slope in park_slope.choose(field, keep):
            log(f"  {'a line of its own' if slope.own else 'the mapped line'}, {parks.Line(slope.line).length:.0f} m, score {slope.score:.0f}")
            got, ground, why = _on(pack_dir, feats, meta, park, run, level, blocked, pipes, log, field, slope, most)
            if got:
                break
            whys.append(("its own line" if slope.own else "the mapped line") + f": {why}")
            log("  " + whys[-1])
        else:
            return [], "; ".join(whys)
        out, off = [(got, ground)], blocked
        while slope.own and (slope := park_slope.lower(field, slope, _last(got), _last(got) + WAY_OUT_M)):
            if easy:                      # what is left of its length, the way down to the next section too
                most -= round(_last(got) + math.dist(ground.line.point(_last(got))[:2], slope.line[0][:2]))
                if most < MIN_BELOW_M:
                    break
            name = park["name"] + LOWER + (f" {len(out)}" if len(out) > 1 else "")
            log(f"{name}, {parks.Line(slope.line).length:.0f} m, score {slope.score:.0f}:")
            off = off.union(ground.keep_off(f for ln in got["lines"] for f in ln["features"]))
            got, ground, why = _on(pack_dir, feats, meta, {**park, "name": name}, run, level, off,
                                   [{**p, "park": name} for p in pipes], log, field, slope, most, len(out))
            if not got:
                log(f"  no further section: {why}")
                break
            out.append((got, ground))
    return out, None


def _last(park):
    """how far down its line a park's last feature ends"""
    return max(f["at"] + f["length"] for ln in park["lines"] for f in ln["features"])


def _on(pack_dir, feats, meta, park, run, level, blocked, pipes, log, field, slope, most, after=0):
    """-> (the park laid on `slope`, `most` metres of it, its Ground, None), or (None, its Ground, why); `after`: the park's sections
    above it. Every park has a `line`: one along its run ends below its last feature, so it is not the whole run"""
    line = parks.Line(slope.line)
    line = parks.Line(piece(line, 0, min(line.length, most) if slope.own else line.length))
    if line.p[0, 2] <= line.p[-1, 2]:
        return None, None, "it does not fall"
    shut = field.way(line)                # (how far down a rider gets, why no further): the park ends above it
    ground = Ground.of(pack_dir, meta, line, blocked, *([OWN_ACROSS] if slope.own else []))
    if after:
        ground.above = field.open_above(line, blocked)
    if slope.own:
        pieces = open_lanes(ground, own_stretches(ground.bands, small_side(feats, line), len(levels(level, line.length < SHORT_M, 4))))
        wide = 2 * max([abs(o) + EDGE_M for s in pieces for o in s.offsets], default=EDGE_M)
    else:
        pieces = None
        wide = 2 * max([run_half_width(run)] + [
            abs(o) + EDGE_M for s in run_stretches(ground.bands, 3) + run_stretches(ground.bands) for o in s.offsets])
    # its lanes set how wide it is groomed, and never what stands in them
    park = {**park, "osm": run["osmId"], "line": piece(line, 0, line.length), "size": "small", "width": wide}

    def block(lines):
        got = parks.build(feats, {**TRY, "parks": [{**park, "lines": lines}], "pipes": list(pipes)})
        return {"parks": got["parks"][:1], "pipes": got["pipes"]}
    lines, dropped = lineup(ground, lambda lines: park_check.ask(pack_dir, block(lines))["parks"][0]["lines"], level,
                            lambda s: log("  " + s), run["osmId"] + after, pieces,
                            lambda lines: park_check.ride(pack_dir, block(lines))[0], after, most,
                            shut[0] - WAY_OUT_M if shut else math.inf)
    fs = [f for ln in lines for f in ln["features"]]
    if len(fs) < MIN_FEATURES:
        return None, ground, (f"only {len(fs)} feature{'s' * (len(fs) > 1)} fit{'s' * (len(fs) == 1)}" if fs else
                              "no jump, rail or box fits") + (f", with {shut[1]}" if shut else "")
    park.update(size=max((f["size"] for f in fs if f["type"] == "jump"), key=parks.SIZES.index, default="small"), lines=lines,
                **({"dropped": dropped} if dropped else {}))
    if not slope.own:
        park["line"] = piece(line, 0, min(line.length, CUT_M * math.ceil((_last(park) + WAY_OUT_M) / CUT_M)))
    return park, ground, None


def invented(pack_dir, feats, meta, research, out, log, old=(), stays=(), off=()):
    """parks of our own in the layout `out`, or its `none`: why no run here takes one. `stays`: the earlier ones, where they
    still stand; `off`: ways that are a park of another style"""
    import park_invent                    # here: it builds on this module
    made, why = (stays, None) if stays else park_invent.invent(pack_dir, feats, meta, research, log, old, off)
    no_park = (research.get("noPark") or {}).get("source")
    out["sources"].append(no_park or "no source places a terrain park here that takes a lineup")
    if made:
        out["parks"] += made
        out["note"] += (" None of the resort's own parks takes a lineup (`without`): this one is invented." if "without" in out else
                        " The resort has no such park: this one is invented." if no_park else
                        " No source places a park of the resort's own: this one is invented.")
    else:
        out["none"] = why
        log(f"no park: {why}")


def kept(old, name, feats):
    """a park's entries in the earlier lineup `old`, its further sections too, that still place on these runs and off the pipes"""
    out = []
    for p in _sections(old, name):
        try:
            if not parks.on_pipes(parks.build(feats, {**TRY, "parks": [p]})):
                out.append(p)
        except SystemExit:
            continue
    return out


def _sections(old, name):
    return [p for p in old if p["name"] == name or p["name"].startswith(name + LOWER)]


def standing(pack_dir, feats, old, ways):
    """{name: its entries} of the earlier lineups that still place and pass the check, in the file's order. `ways`: {name: OSM way}
    of the parks asked about. A park and its further sections stand or go together: each starts where the one above it ends"""
    units = {p["name"]: _sections(old, p["name"]) for p in old if ways.get(p["name"]) == p["osm"]}
    units = {name: unit for name, unit in units.items() if kept(old, name, feats) == unit}
    if not units:
        return {}
    # together, as `fails` asks about them
    bad = {name for name, _ in park_check.wrong(pack_dir, parks.build(feats, {
        **TRY, "parks": [p for unit in units.values() for p in unit]}))[1]}
    return {name: unit for name, unit in units.items() if not bad & {p["name"] for p in unit}}


def make(pack_dir, slug, resorts=None, log=print, force=False, again=()):
    """write resorts/<slug>/parks.json: the lineups of the earlier one that still stand (none with `force`), then one for every
    other park found; -> False when the check cannot run (the reason is logged). A park that takes no lineup goes in `without`
    with why; one that had a lineup keeps it, and that raises Failed once the file is written. `again`: entries fitted before
    their ground was groomed (park_stage.py): each is made again where it is, or stays if it stands and no new one fits"""
    have = pack_content.read_parks(slug, resorts)
    if have is not None and not have.get("generated"):
        log(f"resorts/{slug}/parks.json is hand-written: left alone")
        return True
    if not _has_runs(pack_dir):
        log("the pack has no features.json, so no run for a park")
        return True
    feats, meta, old = read(pack_dir, "features.json"), read(pack_dir, "meta.json"), (have or {}).get("parks") or []
    lines = {(p["name"], p["osm"]): p["line"] for p in old if len(p.get("line", ())) == 2}
    trails, research = _read(slug, resorts)
    want, by_id = wanted(feats, trails, research), {r["osmId"]: r for r in feats["runs"]}
    out = {"generated": True, "check": park_check.UNITY_REF,
           "season": season(trails) if trails else research.get("season") or season({"source": built(meta)}),
           "sources": [trails["source"]] if trails else [],
           "note": "Made by pipeline/park_gen.py (FEAT-824), not the resort's own lineup: the jumps the game's park check (Unity "
                   "commit `check`) builds and lands, with rails and boxes. To take it over, edit it and remove `generated`.",
           "parks": []}
    failed, without, laid, taken = [], [], shapely.Polygon(), shapely.Polygon()

    def put(entries, found):
        """into the file, and the next park's lanes keep off all these groom, not only what stands there"""
        nonlocal laid, taken
        for p in entries:
            out["parks"].append({**p, "found": found})
            line = parks.Line(parks.own_line(p, by_id[p["osm"]], slug))
            middle = shapely.LineString(line.p[:, :2])
            taken = taken.union(middle.buffer(p["width"] / 2, cap_style="flat"))
            laid = laid.union(middle.buffer(p["width"] / 2 + EDGE_M, cap_style="flat"))
    try:
        park_check.tool()                 # once, before several ask at the same time
        ours = {p["name"]: p["osm"] for p in old if p.get("found") == "invented" and LOWER not in p["name"]}
        ways = {**ours, **{w.name: w.run["osmId"] for w in want if not w.park.style}}
        stays = {} if force else standing(pack_dir, feats, old, ways)
        again = {name for name in ways if any(p["name"] in again for p in _sections(old, name))}
        stood = {name: stays.pop(name) for name in again if name in stays}
        found = {w.name: w.park.outcome for w in want}
        for name in (n for n in stays if n in found):      # first and in their order, which the ground's fingerprint reads
            log(f"{name}: its lineup still places and passes, so it stays")
            put(stays[name], found[name])
        for w in (w for w in want if w.name not in stays):
            name, run, made = w.name, w.run, []
            log(f"{name}, {w.park.outcome}:")
            why = w.no or ("the same ground as a park already laid" if share(corridor(run), taken) >= SAME_GROUND else None)
            if not why:
                made, why = lay(pack_dir, feats, meta, {"name": name, "found": w.park.outcome}, run,
                                level_of(w.park.name or name, run, research), in_the_way(feats, run).union(laid), log=log,
                                keep=lines.get((name, run["osmId"])))
            entries = [park for park, _ in made] or stood.get(name, [])
            if not made and not w.no and name not in again and (entries := kept(old, name, feats)):
                failed.append(f"{name}: {why}")
            if why:
                log(f"  {name}: {why}")
                if not any(q["osm"] == run["osmId"] for q in entries):
                    without.append({"name": name, "osm": run["osmId"], "why": why})
            put(entries, w.park.outcome)
        if without:
            out["without"] = without
        if not out["parks"]:
            mine = [n for n in ours if n in again]
            where = {"inventOn": {"run": ours[mine[0]], "why": "where it was laid first"}} if mine else {}
            invented(pack_dir, feats, meta, {**research, **where}, out, log, old, [p for n in ours if n in stays for p in stays[n]],
                     {way for w in want if w.park.style for way in w.park.runs})
            if "none" in out and mine and mine[0] in stood:
                del out["none"]
                out["parks"] = stood[mine[0]]
            elif "none" in out and (entries := kept(old, park_name(old), feats) if old and not mine else []):
                failed.append(f"{park_name(old)}: {out.pop('none')}")
                out["parks"] = entries
    except park_check.Unavailable as e:
        log(f"no lineup written: {e}")
        return False
    there = {q["name"] for q in out["parks"]}
    for w in (w for w in want if w.name in there):
        out["sources"] += [s for s in w.park.sources if s not in out["sources"]]
    path = paths.parks_path(slug, resorts)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text(out) + "\n")
    log(f"wrote {path}")
    if failed:
        raise Failed("NO NEW PARK, the old lineup stays: " + "; ".join(failed))
    return True


def park_name(old):
    """the first park's name in an earlier lineup, or None"""
    return old[0]["name"] if old else None
