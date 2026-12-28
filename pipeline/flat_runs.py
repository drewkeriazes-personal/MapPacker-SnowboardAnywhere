"""FEAT-275: of the advanced or harder runs that are never steep, which are really mislabelled (pack_report.py line 14).

`judge(runs, entries, facts, slope_at)` is pure: no files, no network. A flat run keeps its rating when something
explains it, asked in this order: the resort rates it so; it is a piece of a run that is steep further along; it cuts
across steep ground; it is an unnamed piece you can only reach down a steep advanced run. The rest are for a person to
check against the trail map and fix in OpenStreetMap: the resort rates them easier, or nothing explains them.
"Advanced" here is any rating in HARD."""
from dataclasses import dataclass

import numpy as np

from osm_filter import is_downhill
from published import name_key

HARD = {"advanced", "expert", "extreme", "freeride"}
LEVELS = {"novice", "easy", "intermediate"} | HARD
STEEP_DEG = 15.0        # an advanced or harder run never steeper than this over 30 m is flat
SHORT_M = 150.0         # a shorter way is a connector: not judged
ACROSS = 0.45           # a line dropping less than this share of the ground's slope cuts across it (traffic.TRACK_K)
ACROSS_SHARE = 0.75     # ... for this much of it: Breckenridge's and Big Sky's traverses read 0.81 to 1, the rest 0.51 at most
LINE_M = 30.0           # the line's own slope is measured over this (traffic.LINE_SLOPE_M)
STEP_M = 2.0
TOUCH_M = 1.0           # OSM ways that meet share a node


@dataclass(frozen=True)
class FlatRun:
    name: str
    way: int | None
    difficulty: str
    pitch: float
    why: str
    explained: bool | None      # False: the resort rates it easier; None: nothing explains it

    def __str__(self):
        way = f"; [way {self.way}](https://www.openstreetmap.org/way/{self.way})" if self.way else ""
        return f"{self.name} ({self.difficulty}, {self.pitch:.0f} deg; {self.why}{way})"


class _Line:
    """a downhill run, top first"""

    def __init__(self, run):
        from pack_report import polyline_length, steepest_pitch   # pack_report imports this module
        p = np.asarray(run["points"], np.float64)
        self.p = p[::-1] if p[0, 2] < p[-1, 2] else p
        self.name, self.way, self.difficulty = run.get("name"), run.get("osmId"), run.get("difficulty")
        self.names = [n for n in (self.name, run.get("altName")) if n]
        self.key = name_key(self.name) if self.name else None
        self.hard = self.difficulty in HARD
        self.length, self.pitch = polyline_length(self.p), steepest_pitch(self.p)
        self.steep = self.hard and self.pitch >= STEEP_DEG

    def meets(self, other, mine=slice(None)):
        """the index in other's points of the node it shares with my `mine` points, or None"""
        d = np.hypot(*(self.p[mine][:, None, :2] - other.p[None, :, :2]).transpose(2, 0, 1))
        return int(np.unravel_index(d.argmin(), d.shape)[1]) if d.size and d.min() <= TOUCH_M else None


def _squashed(name):
    """"Sun Down Catwalk" is OSM's Sundown Catwalk. Stricter than published.loose_key, which drops Road and Catwalk
    too: an unlisted X Road must not borrow X's rating"""
    return "".join(w for w in name_key(name).split() if w not in ("upper", "lower", "middle"))


class Ratings:
    """what the resort rates its runs: the config's `run_ratings` {name: {"level", "source"}}, else its trail list
    (published.trail_entries)"""

    def __init__(self, entries, facts, names):
        self.problems, self.hand = [], {}
        for name, f in (facts or {}).items():
            why = ("the pack has no such run" if name not in names else "no source" if not f.get("source")
                   else f"level {f.get('level')} is not one of {', '.join(sorted(LEVELS))}" if f.get("level") not in LEVELS else None)
            if why:
                self.problems.append(f"run_ratings, {name}: {why} (not counted)")
            else:
                self.hand[name] = f["level"]
        self.listed = {}
        for e in entries:
            if e.get("difficulty") in LEVELS:
                for key in {("exact", name_key(e["name"])), ("squashed", _squashed(e["name"]))}:
                    self.listed.setdefault(key, set()).add(e["difficulty"])

    def of(self, line):
        """(levels, who says so), or (None, None)"""
        if line.name in self.hand:
            return {self.hand[line.name]}, "the resort's trail map"
        for kind, key in (("exact", name_key), ("squashed", _squashed)):
            for n in line.names:
                if levels := self.listed.get((kind, key(n))):
                    return levels, "the resort's trail list"
        return None, None


def _steep_piece(line, lines):
    """the steep advanced piece of the same run that `line` is joined to, straight or through other pieces, or None"""
    if not line.key:
        return None
    seen, queue = {line}, [line]
    while queue:
        at = queue.pop()
        for o in lines:
            if o.key == line.key and o not in seen and at.meets(o) is not None:
                if o.steep:
                    return o
                seen.add(o)
                queue.append(o)
    return None


def _across(line, slope_at):
    """the ground's median slope (degrees) when the line cuts across steep ground, else None"""
    if slope_at is None:
        return None
    from pack_report import resample
    q = resample(line.p, STEP_M)
    k = int(LINE_M / 2 / STEP_M)
    i = np.arange(len(q))
    a, b = np.maximum(i - k, 0), np.minimum(i + k, len(q) - 1)
    own = np.abs(q[a, 2] - q[b, 2]) / np.maximum((b - a) * STEP_M, STEP_M)
    ground = slope_at(q[:, 0], q[:, 1])
    if not np.isfinite(ground).all():
        return None
    deg = float(np.degrees(np.arctan(np.median(ground))))
    return deg if deg >= STEEP_DEG and (own < ACROSS * ground).mean() >= ACROSS_SHARE else None


def _joins(line, lines):
    """(the steep advanced runs you come down to reach the line's top, the easier or unrated runs that join it above
    its foot)"""
    from pack_report import steepest_pitch
    above, easier = [], []
    for o in lines:
        if o is line:
            continue
        if not o.hard:
            if line.meets(o, slice(0, -1)) is not None:
                easier.append(o)
        elif (j := line.meets(o, slice(0, 1))) and steepest_pitch(o.p[:j + 1]) >= STEEP_DEG:
            above.append(o)
    return above, easier


def _verdict(line, lines, ratings, slope_at):
    """(why, explained)"""
    levels, source = ratings.of(line)
    if levels:
        return f"{source} rates it {' and '.join(sorted(levels))}", bool(levels & HARD)
    if piece := _steep_piece(line, lines):
        return f"a piece of a run that reaches {piece.pitch:.0f} deg", True
    if (deg := _across(line, slope_at)) is not None:
        return f"a traverse across {deg:.0f} deg ground", True
    above, easier = _joins(line, lines)
    if not line.name and above and not easier and line.length <= max(o.length for o in above):
        return f"the foot of {max(above, key=lambda o: o.length).name or 'an unnamed run'}", True
    joins = sorted({f"{o.name} ({o.difficulty})" for o in easier if o.name and o.difficulty})
    return "nothing explains it" + (f", and it is joined by {' and '.join(joins)}" if joins else ""), None


def judge(runs, entries=(), facts=None, slope_at=None):
    """([FlatRun], problems), flattest first. `slope_at(x, y)` is the ground's slope as rise over run, NaN where it
    is unknown."""
    lines = [_Line(r) for r in runs if is_downhill(r) and not r.get("area") and len(r["points"]) > 1 and len(r["points"][0]) > 2]
    ratings = Ratings(entries, facts, {x.name for x in lines})
    flat = [x for x in lines if x.hard and not x.steep and x.length > SHORT_M]
    return [FlatRun(x.name or "unnamed", x.way, x.difficulty, x.pitch, *_verdict(x, lines, ratings, slope_at))
            for x in sorted(flat, key=lambda x: x.pitch)], ratings.problems


def notes(flat, problems):
    """line 14's notes: the runs the resort rates easier apart from the ones nothing explains"""
    verdicts = [f.explained for f in flat]
    counts = (verdicts.count(False), "that the resort rates easier"), (verdicts.count(None), "that nothing explains")
    return [f"{n} advanced+ runs never over {STEEP_DEG:.0f} deg {what}" for n, what in counts if n] + problems
