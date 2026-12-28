"""FEAT-175 step 1: pack_report.py on a tiny hand-built pack, its measures, and publish_pack's status gate."""
import json
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from packwriter import FORMAT_VERSION, write_features, write_height_set, write_instances, write_mask_set, write_meta  # noqa: E402
import fetch_index  # noqa: E402
import pack_report as pr  # noqa: E402
from publish_pack import report_status  # noqa: E402

HALF = 300.0          # the pack is 600 x 600 m round the origin
START = (100.0, 200.0)


def ground(x, y):
    return 2500.0 + 0.3 * y          # falls 0.3 m per m to the south (17 deg)


def make_pack(root, trees_at_start=False, cover=False):
    d = root / "demo"
    d.mkdir(parents=True)
    ys = HALF - np.arange(int(2 * HALF))
    xs = -HALF + np.arange(int(2 * HALF))
    fine = np.broadcast_to(ground(xs[None, :], ys[:, None]), (len(ys), len(xs))).astype(np.float32)
    meta = {"version": 1, "formatVersion": FORMAT_VERSION, "slug": "demo", "name": "Demo Mountain", "crs": "EPSG:26913",
            "origin": [400000, 4400000], "bounds": {"minX": -HALF, "minY": -HALF, "maxX": HALF, "maxY": HALF},
            "terrain": {"fine": write_height_set(str(d), "fine", fine, 1.0, -HALF, -HALF),
                        "mid": write_height_set(str(d), "mid", np.full((64, 64), 2500, np.float32), 16.0, -512, -512),
                        "far": write_height_set(str(d), "far", np.full((32, 32), 2500, np.float32), 128.0, -2048, -2048)}}
    n = int(HALF)                     # 2 m mask cells across the pack
    rgba = np.zeros((n, n, 4), np.uint8)
    rgba[:, : n // 2, 3] = 200        # canopy over the west half
    rgba[:30, -30:, 0] = 255          # a rock patch in the north-east corner: 900 of 90,000 cells
    col = int((START[0] + HALF) / 2)
    rgba[:, col - 5:col + 5, 2] = 255  # the groomed run
    meta["mask"] = write_mask_set(str(d), rgba, 2.0, -HALF, -HALF)
    for k in ("ao", "dir", "moguls"):
        meta[k] = write_mask_set(str(d), np.full((n, n), 128, np.uint8), 2.0, -HALF, -HALF, kind=k)
    rng = np.random.default_rng(1)
    tx, ty = rng.uniform(-HALF + 5, -5, 400), rng.uniform(-HALF + 5, HALF - 5, 400)
    trees = np.stack([tx, ty, ground(tx, ty), np.full(400, 12.0), np.full(400, 1.5), np.zeros(400)], 1).astype(np.float32)
    if trees_at_start:
        trees = np.vstack([trees, [[START[0] + 1, START[1], ground(*START), 10, 1.5, 0]]]).astype(np.float32)
    rocks = np.array([[250, 280, ground(250, 280), 2, 0, 0]], np.float32)
    inst = {"cellSize": 1000.0, "minX": -HALF, "minY": -HALF, "cellsX": 1, "cellsY": 1, "treeCells": ["0_0"], "rockCells": ["0_0"],
            "treeCount": write_instances(str(d), "trees", trees, 1000.0, -HALF, -HALF, 1, 1),
            "rockCount": write_instances(str(d), "rocks", rocks, 1000.0, -HALF, -HALF, 1, 1)}
    meta.update({"instances": inst, "treeSpecies": 2, "start": {"x": START[0], "y": START[1], "heading": math.pi, "run": "Main"},
                 "attribution": ["Elevation: USGS 3DEP", "Canopy: 3DEP lidar", "Imagery: NAIP", "Background terrain: Mapterhorn",
                                 "OpenStreetMap contributors (ODbL)"]})
    if cover:
        (d / "cover").mkdir()
        meta["cover"] = {"levels": [{"name": nm, "file": f"cover/{nm}.png"} for nm in ("pack", "mid", "far")]}
        for nm in ("pack", "mid", "far"):
            (d / "cover" / f"{nm}.png").write_bytes(b"png")
    run = [[START[0], y, ground(START[0], y)] for y in np.linspace(HALF - 10, -HALF + 10, 30)]
    lift = [[150.0, -HALF + 10, ground(150, -HALF + 10)], [150.0, HALF - 10, ground(150, HALF - 10)]]
    write_features(str(d), {"runs": [{"name": "Main", "difficulty": "easy", "groomed": True, "gladed": False, "area": False,
                                      "points": run, "mogulScore": 0.0}],
                            "lifts": [{"name": "Chair 1", "type": "chair_lift", "stations": lift, "towers": [[150, 0, 2500, 10]]}],
                            "buildings": [], "roads": [], "water": [], "peaks": [], "labels": []})
    write_meta(str(d), meta)
    return d


def line(rep, id_):
    return next(ln for ln in rep.lines if ln["id"] == id_)


def test_tiny_pack(tmp_path):
    pack = make_pack(tmp_path / "packs")
    rep = pr.build_report(str(pack), repo=str(tmp_path))
    assert line(rep, "F")["status"] == pr.PASS
    assert line(rep, "1")["status"] == pr.FAIL                     # no resort config
    assert line(rep, "2")["status"] == pr.PASS                     # from the pack, no --raw
    assert line(rep, "4")["status"] == pr.SKIP                     # no LANDFIRE credit, no raw: cannot tell
    assert line(rep, "5")["status"] == pr.PASS
    assert line(rep, "7")["status"] == pr.FAIL                     # no stands/
    assert line(rep, "8")["status"] == pr.FAIL and line(rep, "8b")["status"] == pr.FAIL
    assert line(rep, "10")["status"] == pr.PASS, line(rep, "10")["detail"]
    assert line(rep, "12")["status"] == pr.PASS                    # 580 m long, 174 m drop
    assert line(rep, "13")["status"] == pr.PASS
    assert rep.numbers["rockShare"] == pytest.approx(0.01, abs=1e-4)
    assert rep.numbers["canopyShare"] == pytest.approx(0.5 * 200 / 255, abs=1e-3)
    assert rep.numbers["runCanopy"] == 0.0
    assert rep.numbers["voidShare"] == 0.0
    assert rep.numbers["zMin"] == pytest.approx(2410, abs=3) and rep.numbers["zMax"] == pytest.approx(2590, abs=3)
    assert rep.numbers["treesPerKm2"] == round(400 / 0.36)
    playable, failing = pr.gate(rep.lines)
    assert not playable and {"1", "4", "7", "8", "8b"} <= set(failing)
    assert "15" not in failing                                     # polish lines never gate


def report_with(tmp_path, monkeypatch, trees_per_km2=None, items=("co_m_1_ne_13_060_20230907",), cfg=None):
    """the tiny pack's report with this config, and with this many trees counted"""
    pack = make_pack(tmp_path / "packs")
    meta = json.loads((pack / "meta.json").read_text(encoding="utf-8"))
    meta["stands"] = {"cells": [], "stems": 0, "res": 4.0, "size": 250, "zBase": 0, "zScale": 32.0, "hStep": 0.25}
    (pack / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    for slug, c in {"demo": {"naip": {"item_bboxes_ll": dict.fromkeys(items)}, "lidar": {"ept": "x"}, **(cfg or {})},
                    "other": {"naip": {"item_bboxes_ll": {"ut_m_1_ne_12_060_20211121": None}}}}.items():
        d = tmp_path / "resorts" / slug
        d.mkdir(parents=True)
        (d / f"{slug}.json").write_text(json.dumps({"slug": slug, **c}), encoding="utf-8")
    if trees_per_km2 is not None:
        measure = pr.Report.measure

        def counted(self):
            measure(self)
            self.numbers["treesPerKm2"] = trees_per_km2
            if not trees_per_km2:
                self.trees = self.trees[:0]
        monkeypatch.setattr(pr.Report, "measure", counted)
    return pr.build_report(str(pack), repo=str(tmp_path))


@pytest.mark.parametrize("trees, cfg, status", [
    (401, {}, pr.FAIL), (1999, {}, pr.FAIL), (2000, {}, pr.WARN),
    (401, {"treeless": "all glacier"}, pr.WARN), (0, {"treeless": "all glacier"}, pr.WARN), (0, {}, pr.FAIL)])
def test_a_map_with_almost_no_trees_fails(tmp_path, monkeypatch, trees, cfg, status):
    """BUG-312: Snowbird v10 went out as playable with 401 trees per km2"""
    ln = line(report_with(tmp_path, monkeypatch, trees, cfg=cfg), "7")
    assert ln["status"] == status, ln["detail"]
    assert ("all glacier" in ln["detail"]) == bool(cfg)


@pytest.mark.parametrize("items, cfg, said", [
    (("ut_m_1_ne_12_060_20211121", "ut_m_1_nw_12_060_20211128"), {}, "2 of 2 photos flown 2021-11-21, 2021-11-28"),
    (("ut_m_1_ne_12_060_20240816",), {}, None),
    (("ut_m_1_ne_12_060_20240816",), {"relocate": [{"source": "other"}]}, "1 of 2 photos flown 2021-11-21"),
    (("ut_m_1_ne_12_060_20211121",), {"sources": "WorldCover"}, None)])
def test_photos_from_outside_the_growing_season_are_said(tmp_path, monkeypatch, items, cfg, said):
    if cfg.get("sources"):          # Bronze: the masks are not from the photos
        monkeypatch.setattr(pr.tiers, "layer_sources", lambda c: {
            k: {"source": s, "tier": "gold"} for k, s in (("terrain", "3DEP 1 m"), ("trees", "lidar"), ("surface", "WorldCover 10 m"))})
        cfg = {}
    ln = line(report_with(tmp_path, monkeypatch, items=items, cfg=cfg), "6")
    assert (said or "photos flown") in ln["detail"] if said else "photos flown" not in ln["detail"]
    assert not said or ln["status"] == pr.WARN


def test_start_in_trees_and_cover(tmp_path):
    pack = make_pack(tmp_path / "packs", trees_at_start=True, cover=True)
    rep = pr.build_report(str(pack), repo=str(tmp_path))
    assert line(rep, "10")["status"] == pr.FAIL and "crowns within" in line(rep, "10")["detail"]
    assert line(rep, "8")["status"] == pr.PASS
    assert line(rep, "13")["status"] == pr.FAIL                    # mid / far cover without the WorldCover credit


def test_hand_content_lines_read_the_pack_not_the_game(tmp_path):
    """FEAT-243: lines 10, 11, 17 and 18 read what pack_content.py put in the pack, with no game checkout"""
    pack = make_pack(tmp_path / "packs")
    rep = pr.build_report(str(pack), repo=str(tmp_path), game=str(tmp_path / "no-game"))
    assert line(rep, "18")["status"] == pr.FAIL and "resorts/demo/landmarks.json" in line(rep, "18")["detail"]
    assert line(rep, "11")["status"] == pr.PASS and "resorts.ts" not in line(rep, "11")["detail"]
    meta = json.load(open(pack / "meta.json", encoding="utf-8"))
    meta["landmarks"] = [{"id": "g", "kind": "gateway", "name": "The Gate", "x": 0, "y": 0, "heading": 0}]
    meta["start"] = dict(meta["start"], label="Starts at Main Lodge", source="landmark")
    meta["attract"] = {"generated": False}
    (pack / "attract").mkdir()
    (pack / "attract" / "index.json").write_text(json.dumps({"shots": True, "hand": True}))
    write_meta(str(pack), meta)
    rep = pr.build_report(str(pack), repo=str(tmp_path), game=str(tmp_path / "no-game"))
    assert line(rep, "18")["status"] == pr.PASS and "The Gate" in line(rep, "18")["detail"]
    assert "Starts at Main Lodge (landmark, resorts/demo/landmarks.json)" in line(rep, "10")["detail"]
    assert line(rep, "10")["detail"].endswith(", on Main")      # BUG-319: also when start.run is Main and the label has the word
    assert line(rep, "17")["status"] == pr.PASS and "resorts/demo/attract/" in line(rep, "17")["detail"]
    assert line(rep, "19")["status"] == pr.FAIL                    # FEAT-426: no spots in resorts/demo/compare
    for spot, link in (("top", "https://www.google.com/maps/@1,2"), ("base", "")):
        (tmp_path / "resorts" / "demo" / "compare" / spot).mkdir(parents=True)
        (tmp_path / "resorts" / "demo" / "compare" / spot / "spot.json").write_text(json.dumps(
            {"game": {"x": 0, "y": 0}, "views": [{"id": "n", "streetview": link}]}))
    rep = pr.build_report(str(pack), repo=str(tmp_path), game=str(tmp_path / "no-game"))
    assert line(rep, "19")["status"] == pr.PASS
    assert line(rep, "19")["detail"] == ("1 spots with a Street View or photo in resorts/demo/compare, "
                                         "1 proposed waiting for a Street View link or photo (propose_spots.py)")


def test_line_20_passes_on_a_measured_treeline_or_a_measured_none(tmp_path):
    """FEAT-234: `treeline: null` is measured (forest to the top of the box); absent is an older pack"""
    pack = make_pack(tmp_path / "packs")
    meta = json.load(open(pack / "meta.json", encoding="utf-8"))
    derived = {"canopy.veg_ndvi": 0.41, "rock.ndvi": 0.25}
    for tl, want, words in ((None, pr.PASS, "forested to the top"), (2700, pr.PASS, "2700 m measured"), ("absent", pr.FAIL, "3,480")):
        m = dict(meta, derived=dict(derived, **({} if tl == "absent" else {"treeline": tl})))
        if tl != "absent":
            m["treeline"] = tl
        write_meta(str(pack), m)
        got = line(pr.build_report(str(pack), repo=str(tmp_path)), "20")
        assert got["status"] == want and words in got["detail"], (tl, got)
        assert "treeline None" not in got["detail"]


def test_main_writes_json_and_markdown(tmp_path):
    pack = make_pack(tmp_path / "packs")
    with pytest.raises(SystemExit):
        pr.main([str(pack), "--gate"])
    j = json.load(open(pack / "report.json", encoding="utf-8"))
    assert j["slug"] == "demo" and j["playable"] is False and j["build"]
    md = open(pack / "report.md", encoding="utf-8").read()
    assert md.startswith("# Pack report: Demo Mountain") and "| 8b |" in md


def test_the_report_names_what_was_built_on_a_cached_copy(tmp_path):
    pack, raw, src = make_pack(tmp_path / "packs"), tmp_path / "raw" / "demo", tmp_path / "raw" / "src"
    raw.mkdir(parents=True), src.mkdir()
    with pytest.raises(SystemExit):
        pr.main([str(pack), "--raw", str(raw), "--gate"])
    assert json.load(open(pack / "report.json", encoding="utf-8"))["fallbacks"] == []    # no file: none
    assert "Built on cached copies" not in open(pack / "report.md", encoding="utf-8").read()
    fell = [{"path": "osm/natural.json", "host": "overpass-api.de", "fetched": "2026-11-22",
             "why": "the OpenStreetMap change check failed"}]
    fetch_index.write_fallbacks(str(raw), fell)
    fetch_index.write_fallbacks(str(src), [{"path": "dem1m/a.tif", "host": "h", "fetched": "2026-10-01",
                                            "why": "the fetch failed"}])
    with pytest.raises(SystemExit):        # FEAT-714: --raw's, then each --fallbacks folder's, a folder read once
        pr.main([str(pack), "--raw", str(raw), "--fallbacks", str(src), "--fallbacks", str(raw), "--gate"])
    j = json.load(open(pack / "report.json", encoding="utf-8"))
    assert [e["path"] for e in j["fallbacks"]] == ["osm/natural.json", "dem1m/a.tif"] and j["fallbacks"][0] == fell[0]
    md = open(pack / "report.md", encoding="utf-8").read()
    assert md.index("| 8b |") < md.index(fetch_index.BUILT_ON_CACHE) < md.index("## Numbers")
    assert "- `osm/natural.json` from 2026-11-22, the OpenStreetMap change check failed\n" in md
    open(raw / fetch_index.FALLBACKS, "w").write("{not json")       # unreadable: no section, no crash
    with pytest.raises(SystemExit):
        pr.main([str(pack), "--raw", str(raw), "--gate"])
    assert json.load(open(pack / "report.json", encoding="utf-8"))["fallbacks"] == []


def test_steepest_pitch():
    flat_then_steep = [[0, 0, 100], [0, 100, 100], [0, 130, 100 - 30 * math.tan(math.radians(35))], [0, 200, 70]]
    assert pr.steepest_pitch(flat_then_steep) == pytest.approx(35, abs=1.5)
    assert pr.steepest_pitch([[0, 0, 10], [0, 10, 10]]) == 0.0


def test_density_by_band():
    z = np.array([2005.0] * 4 + [2105.0] * 4)          # 8 cells of 0.25 km2: two 1 km2 bands
    rows = pr.density_by_band(z, 0.25, np.array([2010.0, 2150.0]), np.array([2050.0]), np.array([0.5]))
    assert [(r["z"], r["areaKm2"], r["crowns"], r["perKm2"]) for r in rows] == [(2000.0, 1.0, 1, 2), (2100.0, 1.0, 1, 1)]


def test_trees_per_ha():
    trees = np.array([[0, 0, 0, 10, 1, 0], [50, 0, 0, 10, 1, 0], [150, 0, 0, 10, 1, 0]], np.float32)
    stands = np.array([[10, 10, 0, 0.5], [500, 0, 0, 1.0]], np.float32)
    assert pr.trees_per_ha(trees, stands, 0, 0) == pytest.approx(2.5 / math.pi)


def test_publish_status_follows_the_report(tmp_path):
    meta = {"build": "b1"}
    assert report_status(str(tmp_path), meta, None)[0] == "preview"
    with pytest.raises(SystemExit):
        report_status(str(tmp_path), meta, "playable")
    (tmp_path / "report.json").write_text(json.dumps({"build": "b1", "playable": True, "failing": []}))
    assert report_status(str(tmp_path), meta, None)[0] == "playable"
    (tmp_path / "report.json").write_text(json.dumps({"build": "b0", "playable": True, "failing": []}))
    assert report_status(str(tmp_path), meta, None)[0] == "preview"      # made for another build
    (tmp_path / "report.json").write_text(json.dumps({"build": "b1", "playable": False, "failing": ["8b"]}))
    with pytest.raises(SystemExit, match="8b"):
        report_status(str(tmp_path), meta, "playable")


# ------------------------------------------------------------------ FEAT-232: courses scale with the resort


def test_course_thresholds_scale_with_the_hill():
    assert pr.course_thresholds(900.0) == (300.0, 60.0)       # a mountain keeps 300 m and 60 m
    assert pr.course_thresholds(120.0) == (300.0, 60.0)
    assert pr.course_thresholds(60.0) == (150.0, 30.0)        # Boston Mills
    assert pr.course_thresholds(10.0) == (100.0, 20.0)        # never under 20 m of drop
    assert pr.course_thresholds(0.0) == (100.0, 20.0)


def run(name, length, drop):
    return {"name": name, "points": [[0.0, 0.0, drop], [length, 0.0, 0.0]]}


def test_course_candidates_on_a_small_hill_and_a_mountain():
    hill = [run("Buttermilk", 358, 60.0), run("Outer Limits", 401, 52.3), run("Croyle", 222, 56.8),
            run("Downdraft", 199, 33.9), run("Summit", 133, 20.2), run("Frosty", 113, 10.4)]
    names, th = pr.course_candidates(hill)
    assert th == (150.0, 30.0) and names == ["Buttermilk", "Croyle", "Downdraft", "Outer Limits"]
    mountain = hill + [run("Riva Ridge", 5800, 900.0)]
    names, th = pr.course_candidates(mountain)
    assert th == (300.0, 60.0) and names == ["Buttermilk", "Riva Ridge"]     # Buttermilk: 358 m, 60 m: still one


@pytest.mark.parametrize("slug,expect", [("vail", (300.0, 60.0)), ("breckenridge", (300.0, 60.0)),
                                         ("bigsky", (300.0, 60.0)), ("boston-mills", (150.0, 30.0))])
def test_real_packs_keep_or_gain_courses(slug, expect):
    import paths
    for root in (paths.PACKS, os.path.join(paths.main_checkout(), "packs"), os.path.join(paths.game_repo(), "packs")):
        f = os.path.join(root, slug, "features.json")
        if os.path.isfile(f):
            break
    else:
        pytest.skip(f"no {slug} pack on this machine")
    runs = json.load(open(f, encoding="utf-8"))["runs"]
    names, th = pr.course_candidates(runs)
    assert th == pytest.approx(expect, abs=0.5) and names


def test_landfire_line_logs_the_unknown_evt_share(tmp_path):
    """FEAT-233: line 4 carries the share of the forest in EVT classes species.classify_evt doesn't name, and warns
    over species.UNKNOWN_WARN"""
    pack = make_pack(tmp_path / "packs")
    meta_p = pack / "meta.json"
    for unk, want in ((0.012, pr.PASS), (0.35, pr.WARN)):
        meta = json.load(open(meta_p, encoding="utf-8"))
        meta["attribution"] = meta["attribution"] + ["Vegetation type: LANDFIRE, USGS and U.S. Forest Service (public domain)"]
        meta["vegetation"] = {"region": "east", "evtUnknown": unk}
        json.dump(meta, open(meta_p, "w", encoding="utf-8"))
        ln = line(pr.build_report(str(pack), repo=str(tmp_path)), "4")
        assert ln["status"] == want and f"{unk:.1%} of the forest" in ln["detail"] and "east rules" in ln["detail"], ln


def test_line_22_terrain_parks(tmp_path):
    """FEAT-822: passes when every park is placed, warns (never gates) on one that is not, and lists each in a table"""
    import published
    pack = make_pack(tmp_path / "packs")
    rep = pr.build_report(str(pack), repo=str(tmp_path))
    assert line(rep, "22")["status"] == pr.PASS and line(rep, "22")["detail"].startswith("none")
    assert "## Terrain parks" not in rep.to_markdown() and rep.to_json()["parks"] == []
    entries = [{"name": n, "area": "Front", "difficulty": published.FEED_DIFFICULTY[5]} for n in ("Main", "Lost Park")]
    published.write({"version": 2, "slug": "demo", "figures": {}, "trails": {"source": "demo", "list": entries}}, "demo",
                    str(tmp_path / "resorts"))
    f = json.load(open(pack / "features.json", encoding="utf-8"))
    f["runs"][0]["osmId"] = 7
    json.dump(f, open(pack / "features.json", "w", encoding="utf-8"))
    rep = pr.build_report(str(pack), repo=str(tmp_path))
    got = line(rep, "22")
    assert got["status"] == pr.WARN and got["detail"].startswith("1 placed") and not got["mvp"]
    assert "| Main | park | placed | [7]" in rep.to_markdown() and "| Lost Park | park | not placed |" in rep.to_markdown()
    assert json.loads(json.dumps(rep.to_json()["parks"]))[0]["runs"] == [7]
    assert "lineup" not in got["detail"]
    layout = {"generated": True, "season": "2025-26", "sources": ["x"], "parks": [{"name": "Main", "osm": 7}]}
    (tmp_path / "resorts" / "demo" / "parks.json").write_text(json.dumps(layout))        # FEAT-824
    got = line(pr.build_report(str(pack), repo=str(tmp_path)), "22")
    assert got["detail"].endswith("; generated lineup: Main") and got["detail"].startswith("1 placed")


def test_line_21_published_figures(tmp_path):
    """FEAT-293: skips without resorts/<slug>/<slug>-published.json, passes on figures that fit, warns (never fails)
    on ones that don't, and lists the published trails with no OSM run"""
    import published
    pack = make_pack(tmp_path / "packs")
    rep = pr.build_report(str(pack), repo=str(tmp_path))
    assert line(rep, "21")["status"] == pr.SKIP and "published.py demo" in line(rep, "21")["detail"]
    fig = lambda v, u="": {"value": v, "unit": u, "source": "Wikipedia: Demo Mountain", "text": str(v)}
    rec = {"version": 1, "slug": "demo", "fetched": "2026-11-13", "areas": [],
           "figures": {"summit": fig(2590, "m"), "base": fig(2410, "m"), "vertical": fig(178, "m"), "lifts": fig(1),
                       "runs": fig(1), "area": fig(0.07, "km2")},
           "trails": {"source": "demo.example terrain status, 2026-04-01", "names": ["Main"]}}
    published.write(rec, "demo", str(tmp_path / "resorts"))
    rep = pr.build_report(str(pack), repo=str(tmp_path))
    assert line(rep, "21")["status"] == pr.PASS, rep.published_rows
    assert "6 figures match" in line(rep, "21")["detail"]
    rec["figures"]["lifts"], rec["trails"]["names"] = fig(12), ["Main", "Back Bowl", "Ridge"]
    published.write(rec, "demo", str(tmp_path / "resorts"))
    rep = pr.build_report(str(pack), repo=str(tmp_path))
    assert line(rep, "21")["status"] == pr.WARN and line(rep, "21")["detail"].startswith("lifts, runs off")
    assert not line(rep, "21")["mvp"]
    md = rep.to_markdown()
    assert "## Published figures" in md and "| Summit | 2,590 m (8,497 ft) |" in md
    assert "OSM to-do" in md and "| Back Bowl |  |  |  |" in md            # a version 1 list: no area, no link
    assert rep.to_json()["published"]["trails"]["unmatched"] == ["Back Bowl", "Ridge"]


def test_far_ring_from_the_canopy_height_passes_8b(tmp_path):
    # FEAT-257: a ring generated on the ETH canopy height passes 8b and says what it is made of
    pack = make_pack(tmp_path / "packs", cover=True)
    meta = json.loads((pack / "meta.json").read_text(encoding="utf-8"))
    meta["instances"].update({"farTreeCount": 1234, "farTreeCells": ["-1_0", "1_0"], "farTreeSource": "eth"})
    write_meta(str(pack), meta)
    ln = line(pr.build_report(str(pack), repo=str(tmp_path)), "8b")
    assert ln["status"] == pr.PASS and "ETH canopy height" in ln["detail"] and "not lidar" in ln["detail"]
    del meta["instances"]["farTreeSource"]                       # the lidar ring: no source field, no note
    write_meta(str(pack), meta)
    ln = line(pr.build_report(str(pack), repo=str(tmp_path)), "8b")
    assert ln["status"] == pr.PASS and "ETH" not in ln["detail"]


def test_groomed_runs_off_the_mask_and_few_groomers_are_flagged(tmp_path):
    """BUG-115: a groomed run the mask leaves ungroomed fails line 14, few groomed greens and blues warn line 15"""
    pack = make_pack(tmp_path / "packs")
    rep = pr.build_report(str(pack), repo=str(tmp_path))
    assert rep.numbers["groomedRunsOnMask"] == 1.0 and rep.numbers["mainRunsGroomed"] == 1.0
    assert "groomed mask" not in line(rep, "14")["detail"]
    assert "100% of the green and blue run length groomed" in line(rep, "15")["detail"]

    feats = json.load(open(pack / "features.json", encoding="utf-8"))
    def blue(name, x, length):
        pts = [[x, y, ground(x, y)] for y in np.linspace(HALF - 10, HALF - 10 - length, 30)]   # off the painted strip
        return {"name": name, "difficulty": "intermediate", "groomed": True, "gladed": False, "area": False,
                "points": pts, "mogulScore": 0.0}
    feats["runs"].append(blue("Cashier", -200.0, 190.0))            # 190 m against Main's 580 m: 75% on the mask
    write_features(str(pack), feats)
    rep = pr.build_report(str(pack), repo=str(tmp_path))
    assert rep.numbers["groomedRunsOnMask"] == pytest.approx(0.75, abs=0.02)
    assert line(rep, "14")["status"] == pr.WARN and "groomed mask on only 75%" in line(rep, "14")["detail"]
    feats["runs"].append(blue("Swinger", -150.0, 580.0))            # now under half: the pack fails line 14
    write_features(str(pack), feats)
    rep = pr.build_report(str(pack), repo=str(tmp_path))
    assert rep.numbers["groomedRunsOnMask"] < pr.GROOMED_ON_MASK_FAIL and line(rep, "14")["status"] == pr.FAIL

    feats["runs"] = feats["runs"][:1] + [dict(blue(f"Blue {i}", -250.0 + 20 * i, 580.0), groomed=False) for i in range(4)]
    write_features(str(pack), feats)
    rep = pr.build_report(str(pack), repo=str(tmp_path))
    assert rep.numbers["groomedRunsOnMask"] == 1.0                      # only Main is groomed now, and it is painted
    assert rep.numbers["mainRunsGroomed"] == pytest.approx(0.2, abs=0.01)
    assert line(rep, "15")["status"] == pr.FAIL                        # no grooming record at all
    feats["runs"][0]["groomNights"] = 3
    write_features(str(pack), feats)
    l15 = line(pr.build_report(str(pack), repo=str(tmp_path)), "15")
    assert l15["status"] == pr.WARN and "few groomers" in l15["detail"]


def test_spaced_towers_are_a_note_not_a_warning(tmp_path):
    """BUG-102: a lift whose towers the pipeline spaced (no OSM pylons) does not warn; one with none still does"""
    pack = make_pack(tmp_path / "packs")
    f = json.load(open(pack / "features.json", encoding="utf-8"))
    f["buildings"], f["roads"] = [{"name": "Lodge"}], [{"name": "Road"}]
    f["lifts"][0]["towersSpaced"] = True
    write_features(str(pack), f)
    d = line(pr.build_report(str(pack), repo=str(tmp_path)), "9")
    assert d["status"] == pr.PASS and "1 lifts with towers spaced by the pipeline" in d["detail"], d["detail"]
    f["lifts"][0]["towers"] = []
    del f["lifts"][0]["towersSpaced"]
    write_features(str(pack), f)
    d = line(pr.build_report(str(pack), repo=str(tmp_path)), "9")
    assert d["status"] == pr.WARN and "1 of 1 chairs and gondolas without towers" in d["detail"]
