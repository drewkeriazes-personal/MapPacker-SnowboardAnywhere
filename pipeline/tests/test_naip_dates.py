"""BUG-312: naip_dates.py, when a resort's photos were flown."""
import datetime
import json
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build_resort  # noqa: E402
import naip_dates as N  # noqa: E402
import paths  # noqa: E402


def test_the_flight_date_is_the_first_date_in_the_id():
    assert N.flight_date("co_m_3910630_sw_13_030_20230907_20240104") == datetime.date(2023, 9, 7)
    assert N.flight_date("ut_m_4011127_ne_12_060_20211121") == datetime.date(2021, 11, 21)
    assert N.flight_date("ut_m_4011127_ne_12_060") is None and N.flight_date("x_20211399") is None


@pytest.mark.parametrize("day, ok", [("20240430", False), ("20240501", True), ("20241031", True), ("20241101", False),
                                     ("20211399", False), ("", False)])
def test_the_season_is_may_to_october_and_an_unknown_date_is_not_a_pass(day, ok):
    assert N.in_season(f"ut_m_1_ne_12_060_{day}") is ok


def test_off_season_counts_and_names_the_days():
    assert N.off_season([]) is None and N.off_season(["a_20240816"]) is None
    assert N.off_season(["a_20211121", "b_20240816", "c"]) == \
        "2 of 3 photos flown 2021-11-21, on an unknown date, outside May to October"


@pytest.mark.parametrize("slug, count", [("snowbird", 6), ("park-city-mountain", 9)])
def test_a_resort_moved_off_its_snow_photos_stays_off_them(slug, count):
    """BUG-312, BUG-329: the config's two photo lists, its credit and the download list all name the same summer photos"""
    with open(paths.config_path(slug), encoding="utf-8") as f:
        cfg = json.load(f)
    with open(os.path.join(paths.MANIFESTS, f"{slug}.json"), encoding="utf-8") as f:
        fetched = {i["meta"]["item"] for i in json.load(f)["items"] if i["path"].startswith("naip1m/")}
    items = N.naip_items(slug)
    assert len(items) == count and N.off_season(items) is None
    assert items == cfg["naip"]["items"] and set(items) == fetched
    years = {str(N.flight_date(i).year) for i in items}
    credit = next(a for a in cfg["attribution"] if a.startswith("Imagery"))
    assert set(re.findall(r"\b20\d\d\b", credit)) == years


def test_it_shapes_no_pack():
    """a change here rebuilds no resort"""
    assert "pipeline/naip_dates.py" in build_resort.NOT_BUILD
