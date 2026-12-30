"""FEAT-822: which runs are a resort's terrain parks (park_find.py), on made-up resorts and on four real ones.

park_find_runs.json is Vail, Breckenridge, Park City and Whistler: their trail lists and the runs of their packs as
published on 2026-12-22, trimmed to the fields the finder reads, each line thinned to 12 m off."""
import copy
import functools
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import park_find as F  # noqa: E402
import park_research  # noqa: E402
import paths  # noqa: E402

with open(os.path.join(os.path.dirname(__file__), "park_find_runs.json"), encoding="utf-8") as _f:
    REAL = json.load(_f)
LIFT = {"name": "Demo Express", "stations": [[0, 1000, 400], [0, 0, 500]]}


def run(way, name=None, x=0, difficulty="easy", length=600, drop=100, **kw):
    """a straight run going north from (x, 0, 500)"""
    return {"osmId": way, "name": name, "difficulty": difficulty, "area": False,
            "points": [[x, 0, 500], [x, length, 500 - drop]], **kw}


def entry(name, difficulty="easy", area="Front"):
    return {"name": name, "area": area, "difficulty": difficulty}


def listed(name, area="Front"):
    return entry(name, F.LISTED, area)


def find(runs, entries=(), facts=None, layout=None, lifts=(LIFT,), not_parks=(), **features):
    return F.find({"runs": runs, "lifts": list(lifts), **features}, list(entries),
                  {"parks": facts or {}, "notParks": list(not_parks)}, layout)


@functools.lru_cache
def real(slug):
    return F.find(REAL[slug], REAL[slug]["entries"])


def one(found, name):
    return next(f for f in found if f.name == name or name in f.listed)


# two listed greens and a run nothing lists, all alike: a park on the list could be any of them
FRONT = [run(1, "Alpha"), run(2, "Beta", x=60), run(3, x=120)]
LIST = [entry("Alpha"), entry("Beta"), listed("Zoom Room")]
MAP = {"run": 3, "source": "a trail map"}


# ------------------------------------------------------------------------------------------------ the real resorts

def test_the_real_parks_are_placed():
    want = {"vail": {"Golden Peak Terrain Park": (191547027,)},
            "breckenridge": {"Freeway Terrain Park": (127129007,), "Eldorado Terrain Park": (129586765,)},
            "park-city-mountain": {"3 Kings": (770890707,), "Pick 'N Shovel": (770890708,), "Pick Axe": (10158573,),
                                   "Transitions Terrain Park": (260779445,)},
            "whistler-blackcomb": {"Chipmunk Park": (48269891, 1175782807, 1283617112),
                                   "Blackcomb Terrain Park Intermediate Zone": (39993422,),
                                   "Blackcomb Terrain Park Expert Zone": (39993423,),
                                   "Nintendo Terrain Park": (45884513,), "Blackcomb Upper Halfpipe": (1168800865, 1168800864),
                                   "Whistler Beginner Terrain Park": (1171004996, 1171004995)}}
    for slug, parks in want.items():
        found, problems = real(slug)
        assert {f.name: f.runs for f in found if f.outcome == "placed"} == parks
        assert not problems and not [f for f in found if f.outcome == "estimated"]
    vail = real("vail")[0]
    assert len(vail) == 1 and len(vail[0].listed) == 3             # three listed parts, one park


def test_pipes_and_race_courses_are_typed():
    kinds = {f.name: (f.kind, f.outcome) for s in REAL for f in real(s)[0]}
    assert kinds["Toyota Banked Slalom"] == ("race", "unplaced")
    assert kinds["Half Pipe"] == kinds["Mini Pipe"] == ("pipe", "unplaced")
    assert kinds["Blackcomb Upper Halfpipe"] == ("pipe", "placed")
    assert kinds["Blackcomb Terrain Park Expert Zone"] == ("park", "placed")


def test_bobcat_park_is_only_a_best_guess():
    """Whistler lists the run Bobcat apart from Bobcat Park, and its trail map draws the two apart"""
    bobcat = one(real("whistler-blackcomb")[0], "Bobcat Park")
    assert bobcat.outcome == "unplaced" and "best guess Bobcat, way 48269900" in bobcat.why


HIDDEN = [("vail", "Golden Peak Terrain Park", 191547027), ("breckenridge", "Freeway Terrain Park", 127129007),
          ("breckenridge", "Eldorado Terrain Park", 129586765), ("park-city-mountain", "3 Kings", 770890707),
          ("park-city-mountain", "Pick 'N Shovel", 770890708), ("park-city-mountain", "Pick Axe", 10158573),
          ("park-city-mountain", "Transitions Terrain Park", 260779445),
          ("whistler-blackcomb", "Bobcat Park", 48269900), ("whistler-blackcomb", "Chipmunk Park", 48269891)]


def hidden_name(slug, park, way):
    """the park found with its run's name and tag taken out of OSM"""
    data = copy.deepcopy(REAL[slug])
    name = next(r["name"] for r in data["runs"] if r["osmId"] == way)
    for r in data["runs"]:
        if r.get("name") == name:
            for k in ("name", "altName", "pisteType"):
                r.pop(k, None)
    return one(F.find(data, data["entries"])[0], park)


def test_hidden_names_are_never_put_on_a_wrong_run():
    """the measured truth of a trail list alone: it finds none of the nine, and it says so instead of guessing"""
    got = [(hidden_name(*h), h[2]) for h in HIDDEN]
    assert [f.name for f, way in got if f.runs and way not in f.runs] == []
    assert sum(way in f.runs for f, way in got) == 0       # the hit rate the PR states: a better finder raises it


# ------------------------------------------------------------------------------------------------ names

@pytest.mark.parametrize("name", ["Snag Park", "Gorky Park", "Falcon Park", "Practice Parkway", "Pipe Dream",
                                  "Harbor's Natural Halfpipe", "Blackcomb Terrain Park Exit", "Terrain Park Access"])
def test_runs_that_are_not_parks(name):
    assert find([run(1, name)]) == ([], [])


@pytest.mark.parametrize("name", ["Terrain Park Exit", "Natural Halfpipe"])
def test_an_exit_is_no_park_even_when_tagged(name):
    assert find([run(1, name, pisteType="snow_park")]) == ([], [])


def test_osm_parks_without_a_list():
    ring = [[500, 0, 60], [520, 0, 60], [520, 100, 30], [500, 100, 30], [500, 0, 60]]
    found, _ = find([run(1, "Cabin", pisteType="snow_park"), run(2, "Kids", length=300, pisteType="snow_park"),
                     run(3, "Kids", length=400, pisteType="snow_park"), run(5, pisteType="snow_park"),
                     run(6, "Superpipe"), run(4, "Kids", pisteType="snow_park") | {"area": True, "points": ring}],
                    halfpipes=[{"osmId": 9, "name": "Pipe", "points": [[0, 0, 9], [0, 9, 0]], "area": False}])
    assert [(f.name, f.kind, f.runs) for f in found] == [
        ("Cabin", "park", (1,)), ("Kids", "park", (3, 2, 4)), (None, "park", (5,)), ("Superpipe", "pipe", (6,)),
        ("Pipe", "pipe", (9,))]


def test_a_loose_name_needs_the_area_and_a_run_that_is_no_other_trail():
    entries = [entry("Alpha"), entry("Beta"), listed("Bobcat Park")]
    bobcat = run(4, "Bobcat", x=180)
    assert one(find([*FRONT, bobcat], entries)[0], "Bobcat Park").runs == (4,)
    also = one(find([*FRONT, bobcat], [*entries, entry("Bobcat")])[0], "Bobcat Park")
    assert also.outcome == "unplaced" and "best guess Bobcat" in also.why
    far = [run(5, "Gamma", x=9000), run(4, "Bobcat", x=9060)]
    elsewhere = one(find([*FRONT, *far], [*entries, entry("Gamma", area="Back")])[0], "Bobcat Park")
    assert elsewhere.outcome == "unplaced"


def test_a_park_is_not_put_on_a_road_or_run_that_shares_its_name():
    entries = [entry("Alpha"), entry("Beta"), listed("Golden Peak Terrain Park")]
    got = one(find([*FRONT, run(4, "Golden Peak Road", x=180)], entries)[0], "Golden Peak Terrain Park")
    assert got.outcome == "unplaced"
    got = one(find([*FRONT, run(4, "Golden Peak Terrain Park & Pipe", x=180)], entries)[0], "Golden Peak Terrain Park")
    assert got.runs == (4,)
    got = one(find([*FRONT, run(4, "Pick Axe Road", x=180)], [entry("Alpha"), listed("Pick Axe")])[0], "Pick Axe")
    assert got.outcome == "unplaced"


# ------------------------------------------------------------------------------------------------ estimates

def test_a_tie_and_a_thin_lead_are_not_placed():
    runs = [*FRONT, run(4, x=180)]
    assert "2 runs fit it equally well" in one(find(runs, LIST)[0], "Zoom Room").why
    lead = one(find(FRONT, LIST)[0], "Zoom Room")
    assert lead.outcome == "unplaced" and "way 3" in lead.why and "1 ahead" in lead.why
    assert find([], LIST)[0][0].why == "no run to place it on"


def test_enough_evidence_is_an_estimate_with_its_sources():
    found, problems = find(FRONT, LIST, {"Zoom Room": [MAP, {"lift": "Demo Express", "level": "easy", "length_m": 610,
                                                             "vertical_m": 95, "source": "the resort"}]})
    got = one(found, "Zoom Room")
    assert not problems and (got.outcome, got.runs, got.score) == ("estimated", (3,), 10)
    assert got.sources == ("the resort's trail list", "a trail map", "the resort")
    assert "**estimated, a guess**" in "\n".join(F.markdown(found, problems))


def test_a_lead_on_fewer_than_three_signals_is_not_placed():
    alone = run(3, x=9000, length=5000)       # out of the area, too long: only "no other trail" and the map
    got = one(find([alone], LIST, {"Zoom Room": [MAP]})[0], "Zoom Room")
    assert got.outcome == "unplaced" and "best guess" in got.why


def test_two_estimates_on_one_run():
    entries = [*LIST, listed("Park 101")]
    level = {"level": "easy", "source": "the resort"}
    found, _ = find(FRONT, entries, {"Zoom Room": [MAP, level], "Park 101": [MAP]})
    assert (one(found, "Zoom Room").outcome, one(found, "Park 101").outcome) == ("estimated", "unplaced")
    found, _ = find(FRONT, entries, {"Zoom Room": [MAP], "Park 101": [MAP]})
    assert {f.outcome for f in found} == {"unplaced"} and "as good a claim" in found[0].why


def test_an_estimate_never_takes_a_park_osm_maps():
    runs = [*FRONT[:2], run(3, "Big Terrain Park", x=120)]
    found, _ = find(runs, LIST, {"Zoom Room": [MAP]})
    assert one(found, "Big Terrain Park").outcome == "placed"
    assert "that is Big Terrain Park on OpenStreetMap" in one(found, "Zoom Room").why


def test_the_stronger_name_keeps_the_run():
    entries = [entry("Alpha"), entry("Beta"), listed("Bobcat Snow Park"), listed("Bobcat Terrain Park")]
    found, _ = find([*FRONT, run(4, "Bobcat Terrain Park", x=180)], entries)
    assert one(found, "Bobcat Terrain Park").runs == (4,)
    assert "Bobcat Terrain Park has the better claim" in one(found, "Bobcat Snow Park").why


# ------------------------------------------------------------------------------------------------ facts and layouts

@pytest.mark.parametrize("fact, says", [
    ({"run": 3}, "no source"),
    ({"run": 99, "source": "x"}, "evidence moved: way 99 is not in the pack's runs"),
    ({"run": 3, "top": [500, 0], "source": "x"}, "evidence moved: way 3 now starts at 120, 0"),
    ({"run": "3", "source": "x"}, "nothing readable for run"),
    ({"lift": "Gone", "run": 3, "source": "x"}, "the pack has no lift Gone"),
    ({"length_m": True, "source": "x"}, "nothing readable for length_m"),
    ({"lenght_m": 5, "source": "x"}, "nothing readable for lenght_m"),
    ({"source": "x"}, "nothing readable for any of"),
])
def test_a_bad_fact_is_reported_and_does_not_count(fact, says):
    found, problems = find(FRONT, LIST, {"Zoom Room": [fact]})
    assert len(problems) == 1 and says in problems[0]
    assert one(found, "Zoom Room").outcome == "unplaced"
    assert F.summary(found, problems) == (False, "0 placed, 0 estimated (a guess), 1 not placed; 1 to fix")


def test_a_fact_for_a_park_the_list_dropped_is_reported():
    assert "Gone Park, which is not a park" in find(FRONT, LIST, {"Gone Park": [MAP]})[1][0]


def test_the_committed_facts_have_a_source_and_known_keys():
    read = {s: park_research.read(s) for s in os.listdir(paths.RESORTS)}
    assert [p for r in read.values() for p in park_research.problems(r)] == []
    facts = [f for r in read.values() for rows in r.get("parks", {}).values() for f in rows]
    assert facts and all(f["source"] and set(f) <= {*F.FACT_TYPES, "source", "top"} for f in facts)


# ------------------------------------------------------------------------------------------------ no trail list

def test_a_park_somebody_read_about_counts_where_the_resort_has_no_list():
    """Keystone's A51: three runs its sources name, one of them longer in OSM, and a fourth nobody names"""
    runs = [run(1, "Park Lane"), run(2, "I-70 Cross Course", x=60, length=800), run(3, "Schoolmarm", x=120), run(4, "Lane", x=180)]
    facts = {"A51": [{"run": 1, "name": "Park Lane", "source": "a guide"}, {"run": 2, "name": "I-70", "source": "a guide"}]}
    found, problems = find(runs, facts=facts)
    assert not problems and [(f.name, f.kind, f.outcome, f.runs) for f in found] == [("A51", "park", "placed", (2, 1))]
    assert found[0].sources == ("a guide", "OpenStreetMap way 2")
    also = one(find(runs, LIST, facts)[0], "Zoom Room")                 # a list that has no A51 has dropped it
    assert also and "A51, which is not a park" in find(runs, LIST, facts)[1][0]


def test_a_name_osm_does_not_have_is_a_guess_at_most():
    facts = {"Freda's Incubator": [{"run": 3, "name": "Freda's Incubator", "source": "a map"}, {"level": "easy", "source": "a paper"}]}
    got = one(find([run(3, "Freda's"), run(4, "Alpha", x=60, difficulty="advanced")], facts=facts)[0], "Freda's Incubator")
    assert (got.outcome, got.runs, got.sources) == ("estimated", (3,), ("a map", "a paper"))


def test_a_run_osm_wrongly_tags_a_park():
    kids = run(1, "Kids", pisteType="snow_park")
    assert find([kids])[0] and find([kids], not_parks=[{"run": 1, "why": "closed"}]) == ([], [])


@pytest.mark.parametrize("name", ["Piste de vitesse", "Stade Géant", "Stade de slalom", "Boardercross"])
def test_a_french_race_course_is_no_terrain_park(name):
    assert find([run(1, name, pisteType="snow_park")])[0][0].kind == "race"


def test_a_resort_that_says_it_has_no_park():
    assert F.summary([], [], {"source": "a guide"}) == (True, "the resort has none (a guide)")


@pytest.mark.parametrize("research, says", [
    ({"parks": {}}, "no `season`"), ({"season": "2026-27", "park": {}}, "park is not a key"),
    ({"season": "2026-27", "noPark": {}}, "noPark has no source"),
    ({"season": "2026-27", "noPark": {"source": "x"}, "parks": {"A": []}}, "both noPark and parks"),
    ({"season": "2026-27", "notParks": [{"run": 1}]}, "way 1: needs `run` and `why`"),
    ({"season": "2026-27", "inventOn": {"run": 1}}, "inventOn, way 1: needs `run` and `why`"),
    ({"season": "2026-27", "night": [{"open": True}]}, "night: needs a source"),
    ({"season": "2026-27", "night": [{"source": "x", "until": 19}]}, "night: needs a source"),
])
def test_research_nothing_can_use_is_reported(research, says):
    got = park_research.problems(research)
    assert len(got) == 1 and says in got[0]
    assert park_research.problems({}) == []


LAYOUT = {"parks": [{"name": "Zoom Room", "osm": 1, "top": [0, 0]}], "pipes": [{"name": "Pipe", "park": "Zoom Room"}]}


def test_a_hand_layout_is_final():
    entries = [*LIST, listed("Zoom Room - Upper"), listed("Delta Park"), listed("Park 101")]
    found, problems = find([*FRONT, run(4, "Delta", x=180)], entries, {"Zoom Room": [MAP], "Park 101": [MAP]}, LAYOUT)
    assert not problems and one(found, "Zoom Room").runs == (1,) and one(found, "Pipe").kind == "pipe"
    assert one(found, "Park 101").why == one(found, "Delta Park").why == "the hand layout leaves it out"
    # two parks laid out on one run: a listed part that is one of them is that one, any other is the first
    two = {"parks": [LAYOUT["parks"][0], {"name": "Zoom Room - Small Features", "osm": 1}]}
    zoom = [run(1, "Zoom Room"), *FRONT[1:]]
    found, _ = find(zoom, [listed(n) for n in ("Zoom Room - Small Features", "Zoom Room - Upper", "Zoom Room")], None, two)
    assert {f.name: set(f.listed) for f in found} == {"Zoom Room": {"Zoom Room", "Zoom Room - Upper"},
                                                      "Zoom Room - Small Features": {"Zoom Room - Small Features"}}
    made = find(FRONT, LIST, {"Zoom Room": [MAP]}, {**LAYOUT, "generated": True})[0]
    assert one(made, "Zoom Room").runs == (3,)                     # a generated layout is not evidence


@pytest.mark.parametrize("park, says", [({"osm": 99}, "way 99 is not in"), ({"top": [300, 0]}, "way 1 now starts at 0, 0")])
def test_a_layout_whose_run_moved_is_reported(park, says):
    problems = find(FRONT, LIST, layout={"parks": [{**LAYOUT["parks"][0], **park}]})[1]
    assert len(problems) == 1 and says in problems[0]


# ------------------------------------------------------------------------------------------------ odd input

def test_nothing_to_go_on():
    assert F.find({}, []) == ([], [])
    names_only = [{"name": "Zoom Room", "area": None, "difficulty": None}]
    odd = [{"osmId": 1, "name": "Dot Terrain Park", "points": [[0, 0, 0]]}, {"name": "No Way Terrain Park", "points": [[0, 0, 9], [0, 9, 0]]},
           {"osmId": 2, "name": "Flat Terrain Park", "area": True, "points": [[0, 0, 0], [1, 0, 0], [2, 0, 0], [0, 0, 0]]}]
    assert find(odd, names_only) == ([], [])
    assert F.summary([], []) == (True, "none on the resort's trail list or in OpenStreetMap")
    assert F.markdown([], []) == []


def test_the_order_of_the_input_does_not_matter():
    d = REAL["whistler-blackcomb"]
    assert F.find({"runs": d["runs"][::-1]}, d["entries"]) == real("whistler-blackcomb")


def test_a_park_that_is_not_placed_links_to_the_map():
    found, problems = find(FRONT, LIST)
    md = "\n".join(F.markdown(found, problems, lambda x, y: (-106 + x / 1e5, 39 + y / 1e5)))
    assert "[edit](https://www.openstreetmap.org/edit#map=16/39.00000/-105.99880)" in md


# ------------------------------------------------------------------------------------------------ a part of a run, and a style

KIDS = {"run": 1, "name": "Kids", "source": "a map"}


def test_a_source_says_which_part_of_a_run_is_the_park_and_of_what_style():
    facts = {"Kids Park": [{**KIDS, "part": [100, 250.5]}, {"style": "natural", "source": "a guide"}], "Other": [{"run": 2, "name": "Main", "source": "a map"}]}
    found, problems = find([run(1, "Kids", length=600), run(2, "Main", x=60)], facts=facts)
    assert not problems and (one(found, "Kids Park").parts, one(found, "Kids Park").style) == (((1, 100, 250.5),), ("natural", "a guide"))
    assert (one(found, "Other").parts, one(found, "Other").style) == ((), ())


@pytest.mark.parametrize("row, why", [
    ({**KIDS, "part": [100, 700]}, "600 m long"), ({**KIDS, "part": [-1, 100]}, "is not [from, to]"), ({**KIDS, "part": [200, 100]}, "is not [from, to]"),
    ({**KIDS, "part": [100]}, "is not [from, to]"), ({**KIDS, "part": ["a", 100]}, "is not [from, to]"), ({**KIDS, "part": 100}, "nothing readable for part"),
    ({"part": [0, 100], "source": "a map"}, "a part needs its run"), ({"style": "rails", "source": "a map"}, "style rails is not one of natural, pipe")])
def test_a_part_or_a_style_that_makes_no_sense_is_reported_and_not_counted(row, why):
    found, problems = find([run(1, "Kids", length=600)], facts={"Kids Park": [row]})
    assert len(problems) == 1 and why in problems[0] and not any(f.parts or f.style for f in found)


def test_a_mapped_halfpipe_a_source_says_is_none_is_not_found():
    pipe = {"osmId": 9, "name": "Old Pipe", "points": [[0, 0, 9], [0, 9, 0]], "area": False}
    assert [f.runs for f in find(FRONT, halfpipes=[pipe])[0]] == [(9,)]
    assert find(FRONT, halfpipes=[pipe], not_parks=[{"run": 9, "why": "not on the map"}])[0] == []
