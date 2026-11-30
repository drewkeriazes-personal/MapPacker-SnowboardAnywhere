"""FEAT-426: the spots stage proposes compare spots into resorts/<slug>/compare/, with no game."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import propose_spots as ps  # noqa: E402

META = {"slug": "demo", "crs": "EPSG:32613", "origin": [390000.0, 4385000.0],
        "bounds": {"minX": -2000, "maxX": 2000, "minY": -2000, "maxY": 2000}}
FEATURES = {
    "lifts": [{"name": "Big Chair", "type": "chair_lift", "stations": [[0, -1000, 2500], [0, 500, 3200]]},
              {"name": "Little Chair", "type": "chair_lift", "stations": [[100, -1000, 2500], [800, -200, 2900]]},
              {"name": "Magic Carpet", "type": "magic_carpet", "stations": [[0, -900, 2500], [0, -850, 2510]]}],
    "runs": [{"points": [[30, 480, 0], [30, -900, 0]]}],
    "peaks": [{"name": "Hill Top", "x": -1500, "y": 1500, "z": 3400}, {"name": "Outside", "x": 1990, "y": 0, "z": 3500}],
}


def pack(tmp_path):
    d = tmp_path / "packs" / "demo"
    d.mkdir(parents=True)
    (d / "meta.json").write_text(json.dumps(META))
    (d / "features.json").write_text(json.dumps(FEATURES))
    return str(d)


def test_proposes_lift_tops_bases_and_peaks_into_the_compare_folder(tmp_path):
    out = tmp_path / "resorts" / "demo" / "compare"
    written = ps.propose(pack(tmp_path), str(out))
    assert written == ["top-of-big-chair", "top-of-little-chair", "base-of-big-chair", "hill-top"]
    spot = json.loads((out / "top-of-big-chair" / "spot.json").read_text())
    assert [v["id"] for v in spot["views"]] == ["down", "across"]
    assert spot["views"][0]["h"] == 180.0 and spot["views"][0]["streetview"] == ""
    assert "?pack=demo&" in spot["views"][0]["game"] and "spot=top-of-big-chair/down" in spot["views"][0]["game"]
    assert spot["proposed"].startswith("FEAT-426") and 39.5 < spot["latlon"][0] < 39.7
    assert spot["game"] == {"x": 20, "y": 480}            # 20 m down the line, on the run's side


def test_a_spot_with_a_street_view_is_left_alone_and_replace_redoes_only_proposals(tmp_path):
    p, out = pack(tmp_path), tmp_path / "compare"
    ps.propose(p, str(out))
    linked = out / "hill-top" / "spot.json"
    spec = json.loads(linked.read_text())
    spec["views"][0]["streetview"] = "https://www.google.com/maps/@1,2"
    linked.write_text(json.dumps(spec))
    assert ps.propose(p, str(out)) == []
    assert ps.propose(p, str(out), replace=True) == ["top-of-big-chair", "top-of-little-chair", "base-of-big-chair"]
    assert json.loads(linked.read_text())["views"][0]["streetview"]


def test_main_defaults_to_the_resorts_compare_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(ps.paths, "RESORTS", str(tmp_path / "resorts"))
    assert ps.main([pack(tmp_path), "--count", "2"]) == 0
    assert sorted(os.listdir(tmp_path / "resorts" / "demo" / "compare")) == ["base-of-big-chair", "top-of-big-chair"]
    assert ps.main([str(tmp_path / "nowhere")]) == 2
