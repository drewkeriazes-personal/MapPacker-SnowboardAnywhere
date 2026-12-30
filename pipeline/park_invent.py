"""FEAT-890: a terrain park for a resort that has none, or whose own no source can place.

It picks the run and park_gen.lay builds the park on it, checked by the game like any other. The run: a beginner's or an
intermediate's, plain and named like one (no road, no race course, no glade), long enough, one you can lap from a lift;
of those, the SEARCHED with the most ground that is open wide enough and steady at a park's pitch, less what the traffic map
says others ride there, and of them the ones with the best open slope (park_slope.py). Grooming only breaks
ties: Deer Valley's and Mount Bohemia's runs are not tagged groomed at all. The best slope that takes a jump wins, of TRIES laid
out; with none, the one with the most rails and boxes. It is `"found": "invented"` and has its own name, never the resort's.
"""
import math
from dataclasses import dataclass

import numpy as np

import park_gen
import park_slope
import parks
from moguls import NO_MOGUL_NAME
from pack_report import sample
from park_ground import PITCH_OVER_M, STEP_M, bands, in_the_way, stretches
from park_slope import MIN_M, PITCH_DEG
from piste_dir import read_mask_channel

NAME = "Snowboard Anywhere Park"          # taste call
LEVELS = ("novice", "easy", "intermediate")
ENOUGH_M = 900                            # more good ground than this makes no better park
LIFT_M = 250                              # from the run's top to a lift's: you can lap it
SEARCHED = 10                             # runs whose slopes are looked for, some 10 s each
TRIES = 3


@dataclass(frozen=True)
class Place:
    run: dict
    lapped: bool                          # a lift's top is near its own
    room: float                           # metres of good ground, a metre with two lines side by side counted twice


def _good(line, cut):
    """metres a park line fits on at a park's pitch; `cut`: the run's park_ground.bands"""
    d = np.arange(0, line.length, STEP_M)
    z = lambda at: np.interp(np.minimum(at, line.length), line.s, line.p[:, 2])  # noqa: E731
    over = np.maximum(np.minimum(d + PITCH_OVER_M, line.length) - d, 1)
    pitch = np.degrees(np.arctan2(z(d) - z(d + PITCH_OVER_M), over))
    steady = (pitch >= PITCH_DEG[0]) & (pitch <= PITCH_DEG[1])
    return sum(STEP_M * len(s.offsets) * int(steady[s.start // STEP_M:s.end // STEP_M].sum()) for s in stretches(cut))


def places(feats, canopy, traffic=lambda x, y: 0 * x, not_parks=()):
    """the runs a park could go on, the best first. `canopy`, `traffic`: the forest's share and how much others ride, 0 to 1,
    at arrays of places"""
    tops = [max(l["stations"], key=lambda s: s[2])[:2] for l in feats.get("lifts") or [] if l.get("stations")]
    out = []
    for run in feats["runs"]:
        name = run.get("name") or ""
        if (run.get("difficulty") not in LEVELS or run.get("pisteType") or run.get("area") or run.get("gladed")
                or run["osmId"] in not_parks or len(run["points"]) < 2
                or NO_MOGUL_NAME.search(name) or parks.RACE_NAME.search(name)):
            continue
        line = parks.Line(parks.centre_line(run["points"], False))
        if line.length < MIN_M:
            continue
        mid = np.array([line.point(d)[:2] for d in np.arange(0, line.length, STEP_M)])
        room = min(_good(line, bands(line, canopy)), 2 * ENOUGH_M) * (1 - float(np.mean(traffic(mid[:, 0], mid[:, 1]))))
        if room:
            out.append(Place(run, any(math.dist(line.p[0, :2], t) <= LIFT_M for t in tops), room))
    return sorted(out, key=lambda p: (not p.lapped, -round(p.room), not p.run.get("groomed"), p.run["osmId"]))


def slope_score(pack_dir, feats, meta, run):
    """what the best park slope round a run is worth"""
    line = parks.Line(parks.centre_line(run["points"], run.get("area")))
    return park_slope.choose(park_slope.Field.of(pack_dir, meta, feats, run, line, in_the_way(feats, run)))[0].score


def invent(pack_dir, feats, meta, research, log=print, old=(), off=()):
    """-> (the park in parks.json's shape, and the one below it where there is one, None), or ([], why there is none). `old`: the
    parks of an earlier lineup; `off`: ways that are a park of another style"""
    canopy = read_mask_channel(pack_dir, meta, 3)
    ridden = read_mask_channel(pack_dir, meta, 2, "traffic") if meta.get("traffic") else None
    traffic = {} if ridden is None else {"traffic": lambda x, y: sample(ridden, meta["traffic"], x, y)}
    found = places(feats, lambda x, y: sample(canopy, meta["mask"], x, y),
                   not_parks={*off, *(n.get("run") for n in research.get("notParks") or [])}, **traffic)
    if chosen := research.get("inventOn"):
        found = [p for p in found if p.run["osmId"] == chosen["run"]]
        if not found:
            return [], f"the run chosen for the park (inventOn, way {chosen['run']}) is not open and steady enough for one"
    if not found:
        return [], f"no easy or intermediate run of {MIN_M} m is open and steady enough for a park"
    best, lines = None, {p["osm"]: p["line"] for p in old if len(p.get("line", ())) == 2 and p["name"] == NAME}
    scores = {p.run["osmId"]: slope_score(pack_dir, feats, meta, p.run) for p in found[:SEARCHED]}
    log("open slopes: " + ", ".join(f"{p.run.get('name') or p.run['osmId']} {scores[p.run['osmId']]:.0f}" for p in found[:SEARCHED]))
    found = sorted(found[:SEARCHED], key=lambda p: -round(scores[p.run["osmId"]]))      # a tie keeps the order above
    for p in found[:TRIES]:
        run = p.run
        log(f"{NAME}, tried on {run.get('name') or run['osmId']} ({p.room:.0f} m of good ground, slope {scores[run['osmId']]:.0f}):")
        # never Larges: nobody says a park for them is here
        level = park_gen.EASY if run["difficulty"] in ("novice", park_gen.EASY) else "intermediate"
        made, _ = park_gen.lay(pack_dir, feats, meta, {"name": NAME, "found": "invented"}, run, level,
                               in_the_way(feats, run), log=log, keep=lines.get(run["osmId"]))
        if made:
            fs = [f for ln in made[0][0]["lines"] for f in ln["features"]]
            if any(f["type"] == "jump" for f in fs):      # the best slope that takes one
                return [park for park, _ in made], None
            if best is None or len(fs) > best[0]:
                best = len(fs), [park for park, _ in made]
    if best is None:
        return [], "no jump, rail or box fits on " + ", ".join(str(p.run.get("name") or p.run["osmId"]) for p in found[:TRIES])
    return best[1], None
