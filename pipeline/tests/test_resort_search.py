"""FEAT-279: resort.py search --json, the ski areas a typed name finds, for the game's Find a resort box (FEAT-246).
Offline, on a small fixture index: read-only (no config written, never the runs or lifts files), the JSON shape,
and an `osm_id` that build-pack's input check accepts."""
import json
import os
import sys
import urllib.error
import urllib.request

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools", "ci"))
import resort as R  # noqa: E402
import build_pack_ci  # noqa: E402
from area_names import MAX_SLUG, cut  # noqa: E402


def area(i, name, lon, lat, lifts=1, runs=2, site=None, region="Ohio", cc="US", osm="way/1", status="operating",
         skimap=7, point=False, iso="XX"):
    d = 0.003
    return {"type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lon, lat]} if point else
                        {"type": "Polygon", "coordinates": [[[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d],
                                                             [lon - d, lat + d], [lon - d, lat - d]]]},
            "properties": {
                "id": i, "name": name, "type": "skiArea", "status": status,
                "sources": ([{"type": "openstreetmap", "id": osm}] if osm else [])
                           + ([{"type": "skimap.org", "id": skimap}] if skimap else []),
                "websites": [site] if site else [],
                "places": [{"iso3166_2": f"{cc}-{iso}", "iso3166_1Alpha2": cc,
                            "localized": {"en": {"region": region}}}],
                "statistics": {"lifts": {"byType": {"chair_lift": {"count": lifts}}} if lifts else {"byType": {}},
                               "runs": {"byActivity": {"downhill": {"byDifficulty": {"easy": {"count": runs}}}}}}}}


FEATS = [
    area("bm", "Boston Mills Ski Resort", -81.565, 41.264, lifts=7, runs=7, site="https://www.bmbw.com/",
         osm="way/452323654"),
    area("bw", "Brandywine Ski Resort", -81.555, 41.284, lifts=9, runs=9, site="https://bmbw.com", osm="way/391698033"),
    area("bh", "Boston Hills", -71.09, 42.64, lifts=0, runs=0, region="Massachusetts", osm=None, status="abandoned"),
    # FEAT-286: OpenSkiData's Beaver Creek is a Point from Skimap.org alone, its runs and lifts mapped in OSM
    area("bc", "Beaver Creek Resort (Arrowhead Mountain)", -106.53, 39.6, lifts=24, runs=247, region="Colorado",
         osm=None, skimap=497, point=True),
    area("bcn", "Beaver Creek Nordic Ski Area", -108.7, 42.55, lifts=0, runs=8, region="Wyoming", osm="way/666180090"),
    area("ghost", "Beaver Creek Ghost", -100.0, 40.0, lifts=0, runs=0, osm=None, skimap=None),   # nothing to build by
    area("bn", "Boston Nordic", -81.575, 41.262, lifts=0, runs=3, osm="relation/55"),
    area("pc1", "Pine Crest", -105.0, 40.0, lifts=3, region="Colorado", osm="way/11", iso="CO"),
    area("pc2", "Pine Crest", -89.0, 45.0, lifts=2, region="Wisconsin", osm="relation/22", iso="WI"),
    area("far", "Far Away", -81.0, 41.9, lifts=2, site="https://www.bmbw.com/", osm="way/33"),   # same site, 70 km
    {"type": "Feature", "geometry": {"type": "Point", "coordinates": [0, 0]},
     "properties": {"id": "run", "name": "Boston Run", "type": "run"}},
]


@pytest.fixture
def index(tmp_path, monkeypatch):
    """a cache folder holding only ski_areas.geojson, and no network: a download (of a missing runs or lifts index
    too) fails with exit 1"""
    cache = tmp_path / "_index"
    cache.mkdir()
    (cache / "ski_areas.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": FEATS}),
                                             encoding="utf-8")
    resorts = tmp_path / "resorts"
    resorts.mkdir()

    def no_network(*a, **k):
        raise urllib.error.URLError("no network in this test")
    monkeypatch.setattr(urllib.request, "urlopen", no_network)
    return cache, resorts


def run(index, capsys, *args):
    cache, resorts = index
    code = R.main(["--cache", str(cache), "--resorts-dir", str(resorts), "search", *args])
    out, err = capsys.readouterr()
    return code, out, err


def files(root):
    return sorted(os.path.relpath(os.path.join(d, f), root) for d, _, fs in os.walk(root) for f in fs)


def test_a_hit_and_the_area_sold_with_it(index, capsys):
    code, out, err = run(index, capsys, "boston", "--json")
    assert code == 0
    r = json.loads(out)                                   # one JSON object and nothing else on stdout
    assert r["query"] == "boston"
    names = [m["name"] for m in r["matches"]]
    # lifts first (Boston Nordic has none), Brandywine listed as its own match since bmbw.com sells both
    assert names == ["Boston Mills Ski Resort", "Brandywine Ski Resort", "Boston Nordic"]
    assert [m["sold_with"] for m in r["matches"]] == [None, "Boston Mills Ski Resort", None]
    assert r["skipped"] == 1                              # Boston Hills: no runs and no lifts, nothing to build
    assert r["closest"] == []


def test_the_json_shape_and_osm_ids_build_pack_accepts(index, capsys):
    cache, resorts = index
    (resorts / "boston-mills").mkdir()                    # already configured
    r = json.loads(run(index, capsys, "boston", "--json")[1])
    assert set(r) == {"query", "matches", "skipped", "closest"}
    bm = r["matches"][0]
    assert bm == {"openskidata_id": "bm", "osm_id": "way/452323654", "name": "Boston Mills Ski Resort",
                  "region": "Ohio", "country": "US", "lat": 41.264, "lon": -81.565, "runs": 7, "lifts": 7,
                  "status": "operating", "slug": "boston-mills", "configured": True, "sold_with": None}
    assert r["matches"][1]["configured"] is False
    for m in r["matches"]:
        got = build_pack_ci.check_inputs(m["name"], m["osm_id"], m["slug"], "uid123", resorts_dir=str(cache))
        assert got["mode"] == "new" and got["osm_id"] == m["osm_id"]
        assert R.osm_pick(FEATS, m["osm_id"]) == m["openskidata_id"]     # resort.py add --osm finds the same area


def test_two_areas_of_one_name_are_both_listed_told_apart_by_region(index, capsys):
    r = json.loads(run(index, capsys, "Pine Crest", "--json")[1])
    assert [(m["openskidata_id"], m["region"], m["osm_id"]) for m in r["matches"]] == \
        [("pc1", "Colorado", "way/11"), ("pc2", "Wisconsin", "relation/22")]   # same name, same quality: by id
    assert [m["slug"] for m in r["matches"]] == ["pine-crest-co", "pine-crest-wi"]   # FEAT-289: one area per slug


def test_no_hit_gives_the_closest_names(index, capsys):
    code, out, _ = run(index, capsys, "Bostn Mils", "--json")
    r = json.loads(out)
    assert code == 0 and r["matches"] == [] and r["skipped"] == 0
    assert "Boston Mills Ski Resort" in r["closest"]


def test_limit_and_a_query_that_looks_like_a_flag(index, capsys):
    r = json.loads(run(index, capsys, "boston", "--json", "--limit", "1")[1])
    assert [m["name"] for m in r["matches"]] == ["Boston Mills Ski Resort"] and r["skipped"] == 1
    code, out, _ = run(index, capsys, "--json", "--", "-boston")    # the game passes the query after --
    assert code == 0 and json.loads(out)["query"] == "-boston"


def test_writes_nothing_and_reads_only_the_ski_areas(index, capsys, tmp_path):
    before = files(tmp_path)
    for q in ("boston", "pine crest", "zzz"):
        assert run(index, capsys, q, "--json")[0] == 0
    run(index, capsys, "boston")                         # the text form too
    assert files(tmp_path) == before                     # no config, no resorts/<slug>/, no lifts or runs index


def test_errors_go_to_stderr_with_a_non_zero_exit(index, capsys, tmp_path):
    code, out, err = run(index, capsys, "  ", "--json")
    assert code == 2 and out == "" and "search:" in err
    code, out, err = run(index, capsys, "boston", "--json", "--limit", "0")
    assert code == 2 and out == ""
    code = R.main(["--cache", str(tmp_path / "empty"), "search", "boston", "--json"])   # missing index: download
    out, err = capsys.readouterr()
    assert code == 1 and out == ""
    assert "downloading" in err and "cannot read the OpenSkiData ski areas index" in err


def test_the_download_message_goes_to_stderr(index, capsys, tmp_path, monkeypatch):
    body = json.dumps({"features": FEATS}).encode()

    class Resp:
        def __init__(self):
            self.left = body

        def read(self, n):
            b, self.left = self.left[:n], self.left[n:]
            return b

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: Resp())
    code = R.main(["--cache", str(tmp_path / "fresh"), "--resorts-dir", str(index[1]), "search", "boston", "--json"])
    out, err = capsys.readouterr()
    assert code == 0 and "downloading" in err and json.loads(out)["matches"][0]["slug"] == "boston-mills"


def test_osm_source_prefers_a_way():
    assert R.osm_source({"sources": [{"type": "openstreetmap", "id": "relation/5"},
                                     {"type": "openstreetmap", "id": "way/6"}]}) == "way/6"
    assert R.osm_source({"sources": [{"type": "openstreetmap", "id": "relation/5"}]}) == "relation/5"
    assert R.osm_source({"sources": [{"type": "openstreetmap", "id": "node/5"}, {"type": "skimap.org", "id": 3}]}) \
        is None
    assert R.osm_source({}) is None


def test_a_skimap_only_area_is_listed_with_an_id_build_pack_takes(index, capsys):
    """FEAT-286: "beaver creek" lists Beaver Creek (no OSM outline) by its Skimap.org id. FEAT-289: its short name
    is "Beaver Creek", so it is the exact match and search lists it alone (only the best class), with a short slug"""
    r = json.loads(run(index, capsys, "beaver creek", "--json")[1])
    assert [(m["openskidata_id"], m["osm_id"], m["slug"]) for m in r["matches"]] == \
        [("bc", "skimap/497", "beaver-creek")]
    assert r["skipped"] == 0
    r = json.loads(run(index, capsys, "beaver", "--json")[1])               # the Nordic area and the ghost still match
    assert [m["openskidata_id"] for m in r["matches"]] == ["bc", "bcn"] and r["skipped"] == 1
    bc = r["matches"][0]
    got = build_pack_ci.check_inputs(bc["name"], bc["osm_id"], bc["slug"], "uid123", resorts_dir=str(index[1]))
    assert got["mode"] == "new" and got["osm_id"] == "skimap/497"
    assert R.osm_pick(FEATS, bc["osm_id"]) == "bc"                         # resort.py add --osm finds it


def test_build_source_falls_back_to_the_skimap_id():
    assert R.build_source({"sources": [{"type": "skimap.org", "id": 497}]}) == "skimap/497"
    assert R.build_source({"sources": [{"type": "skimap.org", "id": 3}, {"type": "openstreetmap", "id": "way/9"}]})         == "way/9"                                                         # OSM first, as before
    assert R.build_source({"sources": [{"type": "skimap.org", "id": "x"}]}) is None
    assert R.build_source({}) is None


# ------------------------------------------------------------------------------------------------ FEAT-289: slugs

def cfg(resorts, slug, **c):
    (resorts / slug).mkdir()
    (resorts / slug / f"{slug}.json").write_text(json.dumps(c), encoding="utf-8")


def slugs(feats, resorts):
    return R.area_slugs(feats, str(resorts))


def test_beaver_creek_gets_a_short_slug_and_name(index, capsys):
    """done-when 1, on an index with no Beaver Creek config"""
    r = json.loads(run(index, capsys, "--json", "--", "beaver creek")[1])
    assert r["matches"][0]["slug"] == "beaver-creek" and not r["matches"][0]["configured"]
    assert R.short_name(r["matches"][0]["name"]) == "Beaver Creek"


def test_twins_take_the_full_name_then_the_region_then_the_build_source(tmp_path):
    got = slugs([area("s1", "San Isidro (Sector Riopinos)", 0, 0, osm="way/1"),
                 area("s2", "San Isidro (Sector Saliencias)", 0, 0, osm="way/2"),
                 area("h1", "Hill Ski Area", 0, 0, osm="way/3", iso="CO"),
                 area("h2", "Hill", 0, 0, osm="way/4", iso="CO"),
                 area("h3", "Hill", 0, 0, osm="relation/5", iso="WI"),
                 area("c1", "Crest", 0, 0, osm="way/6", iso="CO"),
                 area("c2", "Crest", 0, 0, osm="relation/7", iso="CO"),
                 area("u", "Уязы-Тау (Uyazy-Tau)", 0, 0, osm="way/8"),      # the parenthesis is the only Latin
                 area("k", "Казань", 0, 0, osm="way/9"),                     # no Latin at all
                 area("dead", "Hill", 0, 0, lifts=0, runs=0, osm="way/10")], tmp_path)   # not buildable: no slug
    assert got == {"s1": "san-isidro-sector-riopinos", "s2": "san-isidro-sector-saliencias",
                   "h1": "hill-ski-area", "h2": "hill-co", "h3": "hill-wi",
                   "c1": "crest-way-6", "c2": "crest-relation-7", "u": "uyazy-tau", "k": "way-9"}


def test_a_build_source_slug_another_area_holds_falls_back_to_the_id(tmp_path):
    got = slugs([area("aaaaaaaa1", "Hill", 0, 0, osm="way/1"), area("b2", "Hill", 0, 0, osm="way/2"),
                 area("c3", "Hill Way 1", 0, 0, osm="way/3")], tmp_path)
    assert got == {"aaaaaaaa1": "hill-way-1-aaaaaaaa", "b2": "hill-way-2", "c3": "hill-way-1"}


# ------------------------------------------------------------------------------- BUG-232: slugs build-pack takes

LONG = "Estacion Invernal y de Montana San Isidro Sector Cebolledo y Requejines"     # 71 characters as a slug


def test_a_long_name_is_cut_at_a_word_to_build_packs_limit():
    assert MAX_SLUG == 60 and len("-".join(R.norm(LONG).split())) == 71
    assert R.slugify(LONG) == "estacion-invernal-y-de-montana-san-isidro-sector-cebolledo-y"
    assert R.slugify("A " + "x" * 70) == "a"                     # the last hyphen at or before 60, whole words
    assert R.slugify("x" * 70) == "x" * 60                       # no hyphen there: hard cut
    assert R.slugify("Hill Ski Area", short=False) == "hill-ski-area"   # at or under 60: as before


def test_long_twins_stay_unique_and_keep_their_suffix_whole(tmp_path):
    base = R.slugify(LONG)
    tail = cut(base, "way-1")                       # what the first twin would want at its last try
    got = slugs([area("aaaaaaaa1", LONG, 0, 0, osm="way/1"), area("b2", LONG + " Norte", 0, 0, osm="way/2"),
                 area("c3", tail.replace("-", " "), 0, 0, osm="way/3")], tmp_path)
    assert got == {"aaaaaaaa1": "estacion-invernal-y-de-montana-san-isidro-way-1-aaaaaaaa",
                   "b2": "estacion-invernal-y-de-montana-san-isidro-sector-way-2", "c3": tail}
    assert all(len(s) <= 60 for s in got.values()) and len(set(got.values())) == 3


def test_configured_areas_keep_their_config_slug(index, capsys):
    """done-when 3: the published Beaver Creek, hand configs by their OSM way, an OpenSkiData twin inside one
    config, two configs of one area, and a config that names no area (as today)"""
    resorts = index[1]
    cfg(resorts, "beaver-creek-resort-arrowhead-mountain", openskidata={"ids": ["bc"]})
    r = json.loads(run(index, capsys, "--json", "--", "beaver creek")[1])
    assert [(m["slug"], m["configured"]) for m in r["matches"]] == [("beaver-creek-resort-arrowhead-mountain", True)]
    cfg(resorts, "bigsky", osm_ski_area_way=9)
    cfg(resorts, "atzmannig", openskidata={"ids": ["a1", "a2"]})
    cfg(resorts, "boston-mills", openskidata={"ids": ["bm", "bw"]})
    cfg(resorts, "ohio-hills", openskidata={"ids": ["bm", "bw"]})
    cfg(resorts, "breckenridge")
    got = slugs([area("big", "Big Sky Resort", 0, 0, osm="way/9"),
                 area("a1", "Atzmännig", 0, 0, osm="way/1"), area("a2", "Atzmännig", 0, 0, osm="relation/2"),
                 area("bm", "Boston Mills Ski Resort", 0, 0, osm="way/3"),
                 area("bw", "Brandywine Ski Resort", 0, 0, osm="way/4"),     # sold with it, built alone
                 area("br1", "Breckenridge", 0, 0, osm="way/5"), area("br2", "Breckenridge", 0, 0, osm="way/6")],
                resorts)
    assert got == {"big": "bigsky", "a1": "atzmannig", "a2": "atzmannig", "bm": "boston-mills", "bw": "brandywine",
                   "br1": "breckenridge", "br2": "breckenridge"}


def test_another_area_of_a_configured_name_never_gets_its_slug(tmp_path):
    """the Michigan Crystal Mountain would rebuild the Washington pack; a config whose area left the index still
    holds its slug"""
    cfg(tmp_path, "crystal-mountain", openskidata={"ids": ["wa"]})
    cfg(tmp_path, "vail", openskidata={"ids": ["gone"]})
    got = slugs([area("wa", "Crystal Mountain", 0, 0, osm="relation/1", iso="WA"),
                 area("mi", "Crystal Mountain", 0, 0, osm="way/2", iso="MI"),
                 area("v", "Vail", 0, 0, osm="way/3", iso="CO")], tmp_path)
    assert got == {"wa": "crystal-mountain", "mi": "crystal-mountain-mi", "v": "vail-co"}
