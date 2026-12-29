"""FEAT-890: a terrain park for a resort that has none, or whose own no source can place.

It picks the run and park_gen.lay builds the park on it, checked by the game like any other. The run: a beginner's or an
intermediate's, plain and named like one (no road, no race course, no glade), long enough, one you can lap from a lift;
of those, the one with the most ground that is open wide enough and steady at a park's pitch, less what the traffic map
says others ride there. Grooming only breaks ties: Deer Valley's and Mount Bohemia's runs are not tagged groomed at all.
The best TRIES are laid out and the fullest wins. It is `"found": "invented"` and has its own name, never the resort's.
"""
import math
from dataclasses import dataclass

import numpy as np

import park_gen
import parks
from moguls import NO_MOGUL_NAME
from pack_report import sample
from park_ground import PITCH_OVER_M, STEP_M, bands, in_the_way, stretches
from piste_dir import read_mask_channel

NAME = "Snowboard Anywhere Park"          # taste call
LEVELS = ("novice", "easy", "intermediate")
MIN_M = 250                               # as long as Eldorado, the shortest park laid out by hand
ENOUGH_M = 900                            # more good ground than this makes no better park
LIFT_M = 250                              # from the run's top to a lift's: you can lap it
PITCH_DEG = (5, 17)                       # the game builds no jump under 5; Golden Peak's steepest line is on 17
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


def invent(pack_dir, feats, meta, research, log=print):
    """-> (the park in parks.json's shape, None), or (None, why there is none)"""
    canopy = read_mask_channel(pack_dir, meta, 3)
    ridden = read_mask_channel(pack_dir, meta, 2, "traffic") if meta.get("traffic") else None
    traffic = {} if ridden is None else {"traffic": lambda x, y: sample(ridden, meta["traffic"], x, y)}
    found = places(feats, lambda x, y: sample(canopy, meta["mask"], x, y),
                   not_parks={n.get("run") for n in research.get("notParks") or []}, **traffic)
    if not found:
        return None, f"no easy or intermediate run of {MIN_M} m is open and steady enough for a park"
    best = None
    for p in found[:TRIES]:
        run = p.run
        log(f"{NAME}, tried on {run.get('name') or run['osmId']} ({p.room:.0f} m of good ground):")
        # never Larges: nobody says a park for them is here
        level = park_gen.EASY if run["difficulty"] in ("novice", park_gen.EASY) else "intermediate"
        park, _ = park_gen.lay(pack_dir, feats, meta, {"name": NAME, "found": "invented"}, run, level,
                               in_the_way(feats, run), log=log)
        if park:
            fs = [f for ln in park["lines"] for f in ln["features"]]
            full = any(f["type"] == "jump" for f in fs), len(fs)
            if best is None or full > best[0]:
                best = full, park
    if best is None:
        return None, "no jump, rail or box fits on " + ", ".join(str(p.run.get("name") or p.run["osmId"]) for p in found[:TRIES])
    return best[1], None
