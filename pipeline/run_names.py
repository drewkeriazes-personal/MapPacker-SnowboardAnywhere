"""FEAT-896: run names a trail sign can print. The game groups a run's pieces by name (FEAT-863), so one run spelled two
ways is two runs with two signs, and text that is not a name stands on the mountain."""
import re
from itertools import combinations

from shapely.geometry import LineString

from published import name_key

SAME_RUN_M = 100        # one run's spellings lie 0 to 41 m apart in the 21 packs of Dec 29; two real runs (Park City's Snow
                        # Dancer and Snowdancer) 2.9 km
# a map site's search box pasted in front (Whistler's way 1323298990), and a season's note (its "East Ridge (CLOSED FOR 2027)")
NOT_NAME = re.compile(r"^search ski areas, lifts, and runs\b|\(\s*closed\b[^)]*\)", re.I)
SLIP = re.compile(r"\b[A-Z]{2,}[a-z]|(?<![\w'’])[a-z]")     # "Upper MAinline", "wombat chutes"; not "Fool's"


def clean(name):
    """the name alone with single spaces, or None"""
    return " ".join(NOT_NAME.sub(" ", name or "").split()) or None


def one_spelling(runs):
    """Give the pieces of one run one spelling, in place: the one that kept its accents, then the fewest slips of the shift key,
    then the most metres.    Returns [(old, new)]."""
    kin = {}
    for r in runs:
        if r["name"]:
            kin.setdefault(name_key(r["name"]).replace(" ", ""), []).append(r)
    changed = set()
    for key, pieces in kin.items():
        if not key or len({r["name"] for r in pieces}) == 1:
            continue
        for group in _near(pieces):
            metres = {}
            for r, line in group:
                metres[r["name"]] = metres.get(r["name"], 0) + line.length
            best = min(metres, key=lambda n: (-sum(c > "\x7f" for c in n), len(SLIP.findall(n)), -metres[n], n))
            for r, _ in group:
                if r["name"] != best:
                    changed.add((r["name"], best))
                    r["name"] = best
    return sorted(changed)


def _near(pieces):
    """the pieces as groups of (run, line), each within SAME_RUN_M of another in its group"""
    groups = [[(r, LineString([p[:2] for p in r["points"]]))] for r in pieces]
    while True:
        pair = next(((a, b) for a, b in combinations(groups, 2)
                     if any(m.distance(n) <= SAME_RUN_M for _, m in a for _, n in b)), None)
        if pair is None:
            return groups
        pair[0].extend(pair[1])
        groups = [g for g in groups if g is not pair[1]]
