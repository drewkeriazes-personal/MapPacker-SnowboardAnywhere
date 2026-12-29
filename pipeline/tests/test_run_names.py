"""FEAT-896: run names a trail sign can print (run_names.py), on the names the packs of Dec 29 held"""
import pytest

import osm_filter
from run_names import clean, one_spelling


def run(name, x0, x1, y=0.0, **kw):
    return {"name": name, "points": [[x0, y, 2500.0], [x1, y, 2400.0]], **kw}


def names(runs):
    return [r["name"] for r in runs]


@pytest.mark.parametrize("raw, name", [
    ("Search Ski Areas, Lifts, and Runs Stuie's Slope", "Stuie's Slope"),
    ("East Ridge (CLOSED FOR 2027)", "East Ridge"),
    ("Aspen  Meadows", "Aspen Meadows"),
    ("Closed Captions", "Closed Captions"),                     # Whistler's real run
    ("Secrect Bowl Traverse (High Side)", "Secrect Bowl Traverse (High Side)"),
    ("1/2 Load", "1/2 Load"),
    ("(closed)", None), ("  ", None), (None, None)])
def test_clean_keeps_only_the_name(raw, name):
    assert clean(raw) == name


def test_run_names_are_clean():
    assert osm_filter.run_names({"name": "Aspen  Meadows", "piste:name": "Aspen Meadows"}) == ("Aspen Meadows", None)


@pytest.mark.parametrize("wrong, right", [("Upper MAinline", "Upper Mainline"), ("wombat chutes", "Wombat Chutes"),
                                          ("Pylones", "Pylônes"), ("Evettes", "Évettes")])      # Chamonix
def test_a_typing_slip_loses_to_a_shorter_piece(wrong, right):
    runs = [run(wrong, 0, 600), run(right, 600, 700)]
    assert one_spelling(runs) == [(wrong, right)]
    assert names(runs) == [right, right]


def test_else_the_most_metres_win_in_any_order():
    """Park City: Homerun is one long way, Home Run two shorter ones that lead into it"""
    pieces = [run("Home Run", 0, 480), run("Home Run", 480, 1500), run("Homerun", 1500, 5800)]
    for runs in ([dict(r) for r in pieces], [dict(r) for r in reversed(pieces)]):
        one_spelling(runs)
        assert set(names(runs)) == {"Homerun"}


def test_two_real_runs_far_apart_keep_their_names():
    """Park City: Snow Dancer and Snowdancer are 2.9 km apart"""
    runs = [run("Snow Dancer", 0, 1700), run("Snowdancer", 4600, 5900)]
    assert one_spelling(runs) == []
    assert names(runs) == ["Snow Dancer", "Snowdancer"]


def test_a_chain_of_pieces_is_one_run():
    """the ends are over 100 m apart, the piece between touches both"""
    runs = [run("Fools Gold", 0, 100), run("Fool's Gold", 700, 1500), run("Fools Gold", 150, 650)]
    one_spelling(runs)
    assert set(names(runs)) == {"Fool's Gold"}


def test_other_runs_and_unnamed_ones_are_left_alone():
    runs = [run("Upper Lodgepole", 0, 100), run("Lower Lodgepole", 100, 200), run(None, 0, 100), run("???", 0, 100)]
    before = names(runs)
    assert one_spelling(runs) == []
    assert names(runs) == before


@pytest.mark.parametrize("country, grading", [("US", "north_america"), ("CA", "north_america"), ("NZ", "north_america"),
                                              ("FR", "europe"), ("CH", "europe"), ("JP", "japan")])
def test_grading(country, grading):
    assert osm_filter.grading(country) == grading
