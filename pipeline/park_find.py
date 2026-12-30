"""FEAT-822: which runs of a resort are its terrain parks, from combined evidence.

`find(features, entries, research, layout)` is pure: no files, no network. It is record linkage (pipeline-toolbox): the
resort's trail list on one side (what a person read, where it has none), OpenStreetMap's runs on the other, and the evidence in one table, `SIGNALS`. A strong
signal is enough alone: the park is `placed`. Supporting ones add up: a listed park is `estimated` on a run when
`MIN_SIGNALS` of them agree and the run leads the next one by `MIN_LEAD`, else it is `unplaced` and `why` says what was
missing. An estimate is a guess and is always called one. The resort's hand layout (`parks.json`) is final.

A park is what the trail list codes as one, what OSM tags `snow_park` or maps as a halfpipe, or a run named Terrain
Park, Halfpipe or the like; a plain "... Park" (Gorky Park, Falcon Park) is a run. pack_report.py line 22 shows the
answer; nothing is written to a pack.
"""
import math
import re
from collections import Counter
from dataclasses import dataclass, field, replace
from typing import Callable

import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import Polygon

from moguls import NO_MOGUL_NAME, TERRAIN_PARK
from parks import RACE_NAME, TOP_MOVED, Line, centre_line
from published import FEED_DIFFICULTY, match_trails, name_key, osm_edit_link

LISTED = FEED_DIFFICULTY[5]               # "terrain park" on the resort's trail list
PARK_WORDS = {"terrain", "snow", "fun", "park", "and", "half", "super", "pipe", "halfpipe", "superpipe"}
PARK_NOUN = re.compile(r"park\b|pipe\b", re.I)                   # the name itself says it is one
PIPE_NAME = re.compile(r"\b(half|super|mini) ?pipe\b", re.I)
NOT_A_PARK = re.compile(r"\b(natural|exit|access)\b", re.I)      # Harbor's Natural Halfpipe, Blackcomb Terrain Park Exit

MIN_SIGNALS, MIN_LEAD = 3, 2
AREA_NEAR_M = 150                         # a run this close to an area's runs is in it, whichever area is nearest
AREA_STEP_M = 40                          # how far apart a run is sampled for that
LIFT_NEAR_M = 150                         # as build_pack.py's "starts at a lift top"
PARK_LENGTH_M, PARK_PITCH_DEG = (200, 1800), (4, 18)
FACT_OFF = 0.25                           # how far a published length or vertical may be from the mapped run's
LEVELS = {"novice": "easy", "freeride": "expert", "extreme": "expert"}     # OSM difficulties a trail map draws as one
FACT_TYPES = {"run": int, "name": str, "lift": str, "level": str, "length_m": (int, float), "vertical_m": (int, float),
              "part": list, "style": str}
STYLES = ("natural", "pipe")              # a park with none of our jumps and rails in it (park_gen.py)


@dataclass(frozen=True)
class Found:
    """one park, pipe or race course: `runs` are its OSM ways, the main one first; `listed` the resort's own names;
    `at` its top, or for an unplaced one where to look (pack x, y)"""
    name: str | None
    kind: str                             # park, pipe or race
    outcome: str                          # placed, estimated or unplaced
    runs: tuple = ()
    listed: tuple = ()
    area: str | None = None
    signals: tuple = ()
    sources: tuple = ()
    why: str = ""
    score: int = 0
    parts: tuple = ()                     # (way, from, to): the metres down a run that are the park, where a source says so
    style: tuple = ()                     # (one of STYLES, the source that says so)
    at: tuple | None = field(default=None, compare=False)


def kind_of(name):
    name = name or ""
    if RACE_NAME.search(name):
        return "race"
    return "pipe" if PIPE_NAME.search(name) and not re.search(r"\bpark\b", name, re.I) else "park"


def mapped_park(run):
    """OSM itself says the run is a park or a pipe, by its tag or its name"""
    return run.get("pisteType") == "snow_park" or any(TERRAIN_PARK.search(n) for n in _names(run))


def _bare(name):
    """a name without its park words: "Bobcat Park" is "bobcat", "Freeway Terrain Park & Pipe" is "freeway" """
    return " ".join(w for w in name_key(name).split() if w not in PARK_WORDS)


def _names(run):
    return [n for n in (run.get("name"), run.get("altName")) if n]


def _usable(run):
    """a downhill run or snow park a line can be drawn down, that no name rules out"""
    pts = run.get("points") or []
    return (run.get("osmId") is not None and run.get("pisteType") in (None, "snow_park") and len(pts) >= 2
            and not any(NOT_A_PARK.search(n) for n in _names(run))
            and (not run.get("area") or len(pts) >= 4 and Polygon([p[:2] for p in pts]).area > 0))


class Resort:
    """what the signals read: the pack's runs and lifts, the trail list, and the facts that hold up"""

    def __init__(self, features, entries, research=None):
        research = research or {}
        facts, no = research.get("parks") or {}, {n.get("run") for n in research.get("notParks") or []}
        # a resort with no trail list has the parks somebody read about; a list that leaves one out has dropped it
        entries = entries or [{"name": n, "area": None, "difficulty": LISTED, "read": True} for n in facts]
        self.runs = sorted((r for r in features.get("runs") or [] if _usable(r) and r["osmId"] not in no), key=lambda r: r["osmId"])
        self.lines = {r["osmId"]: Line(centre_line(r["points"], r.get("area"))) for r in self.runs}
        self.lifts = {l["name"]: max(l["stations"], key=lambda s: s[2]) for l in features.get("lifts") or []
                      if l.get("name") and l.get("stations")}
        self.parks = [e for e in entries if e.get("difficulty") == LISTED]
        names = [n for r in self.runs for n in _names(r)]
        listed = [e["name"] for e in self.parks if kind_of(e["name"]) != "race"]
        self.same = {p: o for p, o in match_trails(listed, names)["matched"] if self._same_kind_of_name(p, o)}
        area = {e["name"]: e.get("area") for e in entries if e.get("difficulty") != LISTED}
        self.other_trails = {o: area[p] for p, o in match_trails(list(area), names)["matched"]}
        self.areas = self._areas()
        self._off = {}
        self.problems = []
        self.facts = {name: self._facts(name, rows) for name, rows in facts.items()}

    @staticmethod
    def _same_kind_of_name(listed, osm):
        """match_trails drops "Terrain Park" and "Road", so it pairs Golden Peak Terrain Park with Golden Peak Road
        and Eldorado Terrain Park with the plain run Eldorado: a pair counts when both names say park, or neither"""
        return name_key(listed) == name_key(osm) or (
            bool(PARK_NOUN.search(listed)) == bool(PARK_NOUN.search(osm)) and not NO_MOGUL_NAME.search(osm))

    def _areas(self):
        """each list area as the ground of the runs it lists"""
        pts = {}
        for r in self.runs:
            a = next((self.other_trails[n] for n in _names(r) if n in self.other_trails), None)
            if a:
                pts.setdefault(a, []).extend(self.spots(r))
        return {a: cKDTree(p) for a, p in pts.items()}

    def moved(self, way, top):
        """why evidence that names a way no longer holds, or None: the way is gone, or starts somewhere else"""
        line = self.lines.get(way)
        if line is None:
            return f"way {way} is not in the pack's runs"
        if top and math.dist(top, line.p[0, :2]) > TOP_MOVED:
            return f"way {way} now starts at {line.p[0, 0]:.0f}, {line.p[0, 1]:.0f}, not {top}"
        return None

    def _facts(self, name, rows):
        """a park's usable facts; what nothing can be made of goes to `problems` and does not count"""
        if name not in {e["name"] for e in self.parks}:
            self.problems.append(f"park-research.json names {name}, which is not a park on the resort's list")
        good = []
        for f in rows:
            values = {k: v for k, v in f.items() if k not in ("source", "top")}
            wrong = [k for k, v in values.items() if not isinstance(v, FACT_TYPES.get(k, ())) or isinstance(v, bool)]
            why = None
            if not f.get("source"):
                why = "no source"
            elif wrong or not values:
                why = f"nothing readable for {', '.join(wrong) or 'any of ' + ', '.join(FACT_TYPES)}"
            elif f.get("style", STYLES[0]) not in STYLES:
                why = f"style {f['style']} is not one of {', '.join(STYLES)}"
            elif "lift" in f and f["lift"] not in self.lifts:
                why = f"the pack has no lift {f['lift']}"
            elif "run" in f and (moved := self.moved(f["run"], f.get("top"))):
                why = f"the evidence moved: {moved}"
            elif "part" in f and (wrong := self._no_part(f)):
                why = wrong
            if why:
                self.problems.append(f"park-research.json, {name}: {why} (not counted)")
            else:
                good.append(f)
        return good

    def _no_part(self, f):
        """what is wrong with a row's `part`, or None: [from, to] in metres down its run, from its top"""
        if "run" not in f:
            return "a part needs its run"
        part, length = f["part"], self.lines[f["run"]].length
        if len(part) != 2 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in part) or not (
                0 <= part[0] < part[1] <= length + 1):
            return f"part {part} is not [from, to] in metres down way {f['run']}, which is {length:.0f} m long"
        return None

    def spots(self, run):
        line = self.lines[run["osmId"]]
        d = np.linspace(0, line.length, max(2, int(line.length / AREA_STEP_M)))
        return np.column_stack([np.interp(d, line.s, line.p[:, k]) for k in (0, 1)])

    def in_area(self, run, area):
        """the run lies along the area's other runs: they are its nearest, or `AREA_NEAR_M` off on average"""
        if area not in self.areas:
            return False
        off = self._off.get(run["osmId"])
        if off is None:
            spots = self.spots(run)
            off = self._off[run["osmId"]] = {a: float(t.query(spots)[0].mean()) for a, t in self.areas.items()}
        return off[area] <= max(AREA_NEAR_M, min(off.values()))

    def named(self, entry, run):
        """a source names the run itself, and OSM calls that way so: I-70 is OSM's I-70 Cross Course"""
        return any(f.get("run") == run["osmId"] and f.get("name")
                   and any(set(name_key(f["name"]).split()) <= set(name_key(n).split()) for n in _names(run))
                   for f in self.facts.get(entry["name"], []))

    def sources(self, entry):
        """where the entry itself comes from, and its facts"""
        read = dict.fromkeys(f["source"] for f in self.facts.get(entry["name"], []))
        return (*(() if entry.get("read") else ("the resort's trail list",)), *read)

    def fact(self, entry, key):
        return [f[key] for f in self.facts.get(entry["name"], []) if key in f]

    def top(self, run):
        return tuple(round(float(v), 1) for v in self.lines[run["osmId"]].p[0, :2])

    def drop(self, run):
        top, foot = self.lines[run["osmId"]].p[[0, -1], 2]
        return float(top - foot)


def _bare_name(entry, run):
    """the run's names that are the park's once the park words are dropped; a road by any name is not the park (Vail's
    Golden Peak Road has the altName Golden Peak)"""
    if any(NO_MOGUL_NAME.search(n) for n in _names(run)):
        return []
    return [n for n in _names(run) if _bare(n) and _bare(n) == _bare(entry["name"])]


def _loose_name(r, entry, run):
    return r.in_area(run, entry.get("area")) and any(PARK_NOUN.search(n) or n not in r.other_trails
                                                     for n in _bare_name(entry, run))


def _shape(r, entry, run):
    length = r.lines[run["osmId"]].length
    pitch = math.degrees(math.atan2(r.drop(run), length))
    return PARK_LENGTH_M[0] <= length <= PARK_LENGTH_M[1] and PARK_PITCH_DEG[0] <= pitch <= PARK_PITCH_DEG[1]


def _at_lift(r, entry, run):
    return any(math.dist(r.lifts[l][:2], r.top(run)) <= LIFT_NEAR_M for l in r.fact(entry, "lift"))


def _level(r, entry, run):
    return LEVELS.get(run.get("difficulty"), run.get("difficulty")) in r.fact(entry, "level")


def _close(value, facts):
    return any(abs(value - f) <= FACT_OFF * f for f in facts)


@dataclass(frozen=True)
class Signal:
    name: str
    value: int                            # what it adds to the score
    test: Callable                        # (resort, entry, run) -> bool
    strong: bool = False                  # enough alone


SIGNALS = (
    Signal("a source names its runs", 10, lambda r, e, run: r.named(e, run), strong=True),
    Signal("the same name", 10, lambda r, e, run: r.same.get(e["name"]) in _names(run), strong=True),
    Signal("the same name but for the park words, in the listed area", 9, _loose_name, strong=True),
    # Breckenridge lists both Eldorado and Eldorado Terrain Park: a hint, and less than MIN_LEAD over an unlisted run
    Signal("a run of the park's name", 2, lambda r, e, run: bool(_bare_name(e, run))),
    Signal("in the listed area", 1, lambda r, e, run: r.in_area(run, e.get("area"))),
    Signal("not on the list as another trail", 1, lambda r, e, run: not any(n in r.other_trails for n in _names(run))),
    Signal("a park's length and pitch", 1, _shape),
    Signal("starts at the park's lift", 1, _at_lift),
    Signal("the park's level", 1, _level),
    Signal("the park's length", 1, lambda r, e, run: _close(r.lines[run["osmId"]].length, r.fact(e, "length_m"))),
    Signal("the park's vertical", 1, lambda r, e, run: _close(r.drop(run), r.fact(e, "vertical_m"))),
    # a person's reading of a drawn map: the one fact that names a run, so it outweighs the rest
    Signal("the run a trail map draws it on", 3, lambda r, e, run: run["osmId"] in r.fact(e, "run")),
)


def _placed(resort, runs, name, signal, sources, score=10, entry=None):
    """a park on `runs`, the longest line first (an area only when it has no line)"""
    runs = sorted(runs, key=lambda r: (bool(r.get("area")), -resort.lines[r["osmId"]].length))
    return Found(name, kind_of(name), "placed", tuple(r["osmId"] for r in runs), (entry["name"],) if entry else (),
                 entry and entry.get("area"), (signal,), (*sources, f"OpenStreetMap way {runs[0]['osmId']}"),
                 score=score, at=resort.top(runs[0]))


def _unplaced(resort, entry, why, run=None):
    """a listed park nobody can place, `at` its best guess, else the middle of its area's runs"""
    tree = resort.areas.get(entry.get("area"))
    at = resort.top(run) if run else tuple(round(float(v), 1) for v in tree.data.mean(axis=0)) if tree else None
    return Found(entry["name"], kind_of(entry["name"]), "unplaced", listed=(entry["name"],), area=entry.get("area"),
                 why=why, at=at)


def _hand(resort, layout):
    """the hand layout's parks and pipes: final"""
    by_id = {r["osmId"]: r for r in resort.runs}
    for p in layout.get("parks") or []:
        moved = resort.moved(p.get("osm"), p.get("top"))
        if moved:
            resort.problems.append(f"parks.json, {p.get('name')}: the evidence moved: {moved}")
        if p.get("osm") in by_id:
            yield _placed(resort, [by_id[p["osm"]]], p.get("name"), "the hand layout", ("parks.json",))
    for p in layout.get("pipes") or []:
        yield Found(p.get("name"), "pipe", "placed", (p["osm"],) if "osm" in p else (), signals=("the hand layout",),
                    sources=("parks.json",), score=10, why=f"in {p['park']}" if p.get("park") else "")


def _claims(resort):
    """the listed parks with a strong signal, the strongest first; a loose name never adds to an exact one"""
    out = []
    for e in resort.parks:
        for s in (s for s in SIGNALS if s.strong and kind_of(e["name"]) != "race"):
            runs = [r for r in resort.runs if s.test(resort, e, r)]
            if runs:
                out.append((e, _placed(resort, runs, e["name"], s.name, resort.sources(e), s.value, e)))
                break
    return sorted(out, key=lambda c: -c[1].score)


def _sections(a, b):
    """one park under two names: the same but for a part after " - " """
    return name_key((a or "").split(" - ")[0]) == name_key(b.split(" - ")[0])


def _mapped(resort, owner):
    """the parks and pipes OSM maps that nothing listed claimed; ways of one name are one park"""
    groups = {}
    for r in resort.runs:
        if r["osmId"] not in owner and mapped_park(r):
            groups.setdefault(name_key(r["name"]) if r.get("name") else r["osmId"], []).append(r)
    for runs in groups.values():
        tagged = any(r.get("pisteType") == "snow_park" for r in runs)
        yield _placed(resort, runs, runs[0].get("name"), "tagged piste:type=snow_park" if tagged else "its name says so",
                      ("OpenStreetMap",))


def rank(resort, entry, runs):
    """[(score, signals, run)] of a listed park over `runs` on supporting evidence, the best first"""
    out = []
    for run in runs:
        hits = [s for s in SIGNALS if not s.strong and s.test(resort, entry, run)]
        out.append((sum(s.value for s in hits), hits, run))
    return sorted(out, key=lambda c: -c[0])           # ties keep the way order


def _estimate(resort, entry, runs, owner):
    """a listed park's best run on supporting evidence, or why there is none"""
    ranked = rank(resort, entry, runs)
    if not ranked:
        return _unplaced(resort, entry, "no run to place it on")
    score, hits, run = ranked[0]
    lead = score - (ranked[1][0] if len(ranked) > 1 else 0)
    names = tuple(s.name for s in hits)
    if lead == 0:
        ties = sum(c[0] == score for c in ranked)
        return _unplaced(resort, entry, f"{ties} runs fit it equally well ({'; '.join(names) or 'no signal'})", run)
    why = (f"best guess {run.get('name') or 'an unnamed run'}, way {run['osmId']} ({'; '.join(names)}), "
           f"{lead} ahead of the next")
    if len(hits) < MIN_SIGNALS or lead < MIN_LEAD:
        return _unplaced(resort, entry, why, run)
    if run["osmId"] in owner:
        return _unplaced(resort, entry, f"{why}, but that is {owner[run['osmId']]}", run)
    return Found(entry["name"], "park", "estimated", (run["osmId"],), (entry["name"],), entry.get("area"), names,
                 resort.sources(entry), score=score, at=resort.top(run))


def _contested(guesses):
    """each run keeps its one strongest estimate, or none when two are as strong"""
    best = {}
    for g in guesses:
        for i in g.runs:
            best[i] = max(best.get(i, 0), g.score)
    ways = Counter(i for g in guesses for i in g.runs if g.score == best[i])
    for g in guesses:
        if g.runs and (g.score < best[g.runs[0]] or ways[g.runs[0]] > 1):
            g = replace(g, outcome="unplaced", runs=(), signals=(), sources=(), score=0,
                        why=f"another listed park has as good a claim to its best guess, way {g.runs[0]}")
        yield g


def find(features, entries, research=None, layout=None):
    """-> ([Found], [problem]): the parks, pipes and race courses the resort lists or OSM maps. `entries` is the trail
    list (published.trail_entries); `research` the resort's park-research.json (park_research.py), whose `parks` are {park:
    [{"source": where it says so, and one or more of "run" (with its "top" [x, y], and its "name" when the source gives
    it), "lift", "level", "length_m", "vertical_m", "part" of its run, "style"}]}; `layout` the resort's parks.json, or None"""
    resort = Resort(features, entries, research)
    layout = None if (layout or {}).get("generated") else layout
    out = list(_hand(resort, layout)) if layout else []
    owner = {i: f.name for f in out for i in f.runs}
    todo = {e["name"]: e for e in resort.parks}
    for e, claim in _claims(resort):
        del todo[e["name"]]
        mine = min((i for i, f in enumerate(out) if set(f.runs) & set(claim.runs)),      # two parks may share a run: its own first
                   key=lambda i: name_key(out[i].name or "") != name_key(claim.name), default=None)
        if mine is None and not layout:
            out.append(claim)
            owner.update(dict.fromkeys(claim.runs, claim.name))
        elif mine is not None and _sections(out[mine].name, claim.name):       # Vail lists three parts of one park
            out[mine] = replace(out[mine], listed=out[mine].listed + claim.listed, area=claim.area)
        else:
            out.append(_unplaced(resort, e, "the hand layout leaves it out" if mine is None else
                                 f"{out[mine].name} has the better claim to way {claim.runs[0]}"))
    free = [r for r in resort.runs if r["osmId"] not in owner and not r.get("area")]
    for f in _mapped(resort, owner):
        out.append(f)
        owner.update(dict.fromkeys(f.runs, f"{f.name or 'a park'} on OpenStreetMap"))
    no = {n.get("run") for n in (research or {}).get("notParks") or []}
    out += [Found(h.get("name"), "pipe", "placed", (h["osmId"],), signals=("mapped as a halfpipe",),
                  sources=(f"OpenStreetMap way {h['osmId']}",), score=10)
            for h in features.get("halfpipes") or [] if h["osmId"] not in owner and h["osmId"] not in no]
    guesses = []
    for e in todo.values():
        kind = kind_of(e["name"])
        if kind == "park" and not layout:
            guesses.append(_estimate(resort, e, free, owner))
        else:
            guesses.append(_unplaced(resort, e, "a race course, not a park" if kind == "race" else
                                     "the hand layout leaves it out" if layout else "no run of that name"))
    return [_told(resort, f) for f in out + list(_contested(guesses))], resort.problems


def _told(resort, f):
    """a found park with what its sources say of which part of a run it is, and of its style"""
    rows = [row for name in f.listed for row in resort.facts.get(name, [])]
    return replace(f, parts=tuple((r["run"], *r["part"]) for r in rows if "part" in r and r["run"] in f.runs),
                   style=next(((r["style"], r["source"]) for r in rows if "style" in r), ()))


def summary(found, problems, no_park=None):
    """(nothing to look at, the scorecard line's text); `no_park` the research's word that the resort has none"""
    n = Counter(f.outcome for f in found)
    text = (f"{n['placed']} placed, {n['estimated']} estimated (a guess), {n['unplaced']} not placed" if found else
            f"the resort has none ({no_park['source']})" if no_park else
            "none on the resort's trail list or in OpenStreetMap")
    return not (n["estimated"] or n["unplaced"] or problems), text + (f"; {len(problems)} to fix" if problems else "")


def markdown(found, problems, to_lonlat=None):
    """the report's table: each park with its evidence, and where to map one that is not placed"""
    if not found and not problems:
        return []
    out = ["", "## Terrain parks (park_find.py)", "", "| Park | Kind | Outcome | OpenStreetMap | Evidence |",
           "|---|---|---|---|---|"]
    for f in found:
        where = ", ".join(f"[{i}](https://www.openstreetmap.org/way/{i})" for i in f.runs)
        if f.outcome == "unplaced" and f.at and to_lonlat:
            where = f"[edit]({osm_edit_link(to_lonlat(*f.at))})"
        outcome = {"estimated": "**estimated, a guess**", "unplaced": "not placed"}.get(f.outcome, f.outcome)
        out.append(f"| {f.name or 'unnamed'} | {f.kind} | {outcome} | {where} | "
                   f"{'; '.join([*f.signals, *([f.why] if f.why else [])])} |")
    return out + ([""] + [f"- {p}" for p in problems] if problems else [])
