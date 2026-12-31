"""FEAT-898: sign_checks.py on a pack's trail signs, and what asks it: pack_lint.py, pack_report.py's line 24 and
big_change.py's sign count."""
import copy
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import big_change  # noqa: E402
import pack_report  # noqa: E402
import sign_checks as C  # noqa: E402
from pack_fixtures import BUILD, tiny_pack, write_json  # noqa: E402
from pack_lint import lint  # noqa: E402
from test_pack_report import line as report_line, make_pack  # noqa: E402

META = {"bounds": {"minX": 0, "minY": 0, "maxX": 1000, "maxY": 1000}}
RUNS = [{"name": "Évettes"}, {"name": "Main", "pisteType": "downhill"}, {"name": "Kings", "pisteType": "snow_park"},
        {"name": "Main"}, {"name": "Skate Loop", "pisteType": "nordic"}, {"name": ""}, {"name": None}]


def panel(name, kind="run"):
    return {"name": name, "kind": kind, "leaves": 0}


def sign(id_, *names, **over):
    return {"id": id_, "reason": "split", "x": 10.5, "y": 20, "heading": 359, "panels": [panel(n) for n in names], **over}


def pack(*signs, left=()):
    return {"runs": copy.deepcopy(RUNS), "lifts": [{"name": "Chair 1"}],
            "trailSigns": {"version": 1, "estimated": True, "signs": list(signs), "left": list(left)}}


# ------------------------------------------------------------------------------------------------ the block's shape

def test_a_sound_block_and_no_block_have_no_problems():
    feats = pack(sign("a", "Évettes", "Main"), {**sign("b"), "panels": [panel("Chair 1", "lift")]},
                 left=[{"id": "c", "x": 5000, "y": -1.5, "why": "offMap"}])
    assert C.problems(feats, META) == [] and C.problems({"runs": [], "lifts": []}, META) == []


@pytest.mark.parametrize("block", [None, [], {}, {"version": 2, "signs": [], "left": []}, {"version": 1, "signs": []},
                                   {"version": 1, "signs": {}, "left": []}])
def test_a_block_of_another_shape_is_one_line(block):
    assert len(C.problems({**pack(), "trailSigns": block}, META)) == 1


@pytest.mark.parametrize("bad, said", [
    ({"id": ""}, "has no id"), ({"id": 3}, "has no id"), ({"reason": "why not"}, "why not"), ({"x": None}, "not a place"),
    ({"x": True}, "not a place"), ({"y": float("nan")}, "not a place"), ({"x": 1000.1}, "outside the pack"), ({"heading": 360}, "360"),
    ({"heading": -1}, "-1"), ({"heading": 1.5}, "1.5"), ({"panels": []}, "1 to 7"), ({"panels": [panel("Main")] * 8}, "1 to 7"),
    ({"panels": [panel("Mian")]}, "no run 'Mian'"), ({"panels": [panel("Main", "lift")]}, "no lift 'Main'"),
    ({"panels": [panel("Main", "road")]}, "neither"), ({"panels": [{**panel("Main"), "leaves": 400}]}, "400"),
    ({"panels": ["Main"]}, "neither")])
def test_a_bad_sign_is_one_line_that_says_what(bad, said):
    got = C.problems(pack(sign("good", "Main"), sign("bad", "Main", **bad)), META)
    assert len(got) == 1 and said in got[0]


def test_two_faults_of_a_sign_are_still_one_line():
    assert len(C.problems(pack(sign("a", "Main", heading=400, reason="x")), META)) == 1


def test_an_id_is_there_once_among_both_lists():
    left = {"id": "a", "x": 0, "y": 0, "why": "trees"}
    assert "twice" in C.problems(pack(sign("a", "Main"), sign("a", "Main")), META)[0]
    assert "twice" in C.problems(pack(sign("a", "Main"), left=[left]), META)[0]


def test_a_sign_with_no_place_clear_of_the_lamps_is_sound():
    assert C.problems(pack(left=[{"id": "a", "x": 0, "y": 0, "why": "lamp"}]), META) == []


@pytest.mark.parametrize("bad, said", [({"why": "noRoom"}, "noRoom"), ({"x": None}, "no x and y")])
def test_a_sign_left_out_says_where_and_a_known_why(bad, said):
    assert said in C.problems(pack(left=[{"id": "a", "x": 0, "y": 0, "why": "trees", **bad}]), META)[0]


def test_the_lint_reads_the_signs(tmp_path):
    p = tiny_pack(tmp_path)
    write_json(os.path.join(p, "features.json"), pack(sign("a", "Main")))
    assert lint(p) == []
    write_json(os.path.join(p, "features.json"), pack(sign("a", "Mian")))
    assert len(lint(p)) == 1 and "'a'" in lint(p)[0]
    write_json(os.path.join(p, "features.json"), {**pack(sign("a", "Main")), "runs": None})
    assert lint(p) == ["features.json: runs is not a list"]


# ------------------------------------------------------------------------------------------------ line 24

ALL = sign("a", "Évettes", "Main", "Kings")


def test_parks_count_and_other_trails_do_not():
    assert C.named_runs(pack()) == {"Évettes", "Main", "Kings"}


def test_a_resort_whose_runs_are_all_on_a_sign_passes():
    status, said = C.line(pack(ALL), {"rule": "0123456789ab"})
    assert status == C.PASS and said == "1 stand; 3 of 3 named downhill runs are on one (100%); rule 01234567"


def test_a_downloaded_pack_is_judged_from_its_own_block():
    left = [{"id": str(i), "x": 0, "y": 0, "why": why} for i, why in enumerate(("trees", "offMap", "trees"))]
    status, said = C.line(pack(ALL, left=left), {})
    assert status == C.PASS and "3 have no place (2 trees, 1 offMap)" in said and "rule" not in said


def test_no_sign_where_there_are_runs_fails_and_says_why():
    feats = pack()
    assert C.line(feats, {})[0] == C.FAIL                                   # an empty list
    del feats["trailSigns"]
    assert C.line(feats, {"unavailable": "no network"}) == (C.FAIL, "none in the pack: no network. The game works them out itself")
    assert "has not run" in C.line(feats, {})[1]
    assert C.line({"runs": [{"name": "Loop", "pisteType": "nordic"}]}, {})[0] == C.SKIP
    assert C.line({}, {})[0] == C.SKIP


def test_a_bowl_drawn_as_an_area_is_a_run_on_a_lift_top_sign():
    feats = pack(sign("top Chair 1", "Main", "North Bowl", reason="liftTop"))
    feats["runs"] = [{"name": "Main"}, {"name": "North Bowl", "area": True}, {"name": "South Bowl", "area": True}]
    assert C.problems(feats, META) == []
    assert C.measure(feats) == (1, ["South Bowl"], {"Main", "North Bowl", "South Bowl"})


def test_the_rest_says_why_a_bowl_has_no_sign():
    whys = ("far", "climb", "lesson", "climb", "noPlace")
    feats = pack(ALL)
    feats["runs"] += [{"name": f"Bowl {i}", "area": True} for i in range(len(whys))]
    notes = {"unsigned": [{"name": f"Bowl {i}", "why": why} for i, why in enumerate(whys)]}
    assert "3 of 8 named downhill runs are on one (37%); the rest: 2 climb, 1 far, 1 lesson, 1 noPlace" in C.line(feats, notes)[1]


def test_a_low_share_warns_and_says_what_the_rest_are(monkeypatch):
    notes = {"unsigned": [{"name": "Kings", "why": "flat"}]}
    status, said = C.line(pack(sign("a", "Évettes", "Main")), notes)
    assert status == C.WARN and "2 of 3" in said and "(66%); the rest: 1 flat" in said
    monkeypatch.setattr(C, "SIGNED_WARN", 2 / 3)
    assert C.line(pack(sign("a", "Évettes", "Main")), notes)[0] == C.PASS


def test_a_lost_run_is_never_rounded_away():
    feats = pack(ALL)
    feats["runs"] += [{"name": f"R{i}"} for i in range(300)]
    feats["trailSigns"]["signs"] += [sign(f"s{i}", f"R{i}") for i in range(299)]
    assert "302 of 303" in C.line(feats, {})[1] and "(99%)" in C.line(feats, {})[1]


@pytest.mark.parametrize("notes, said", [({"unknownFixes": ["top Gone"]}, "top Gone"),
                                         ({"fixWarnings": [{"id": "a", "why": "trees"}]}, "a (trees)")])
def test_a_hand_fix_to_look_at_warns(notes, said):
    status, detail = C.line(pack(ALL), notes)
    assert status == C.WARN and said in detail


def test_the_report_has_the_line_and_the_count_and_never_holds_the_pack_back(tmp_path):
    d = make_pack(tmp_path / "packs")
    rep = pack_report.build_report(str(d), repo=str(tmp_path))
    got = report_line(rep, "24")
    assert got["status"] == pack_report.FAIL and not got["mvp"] and rep.numbers["trailSigns"] == 0
    assert "24" not in rep.to_json()["failing"] and "on no trail sign:** Main" in rep.to_markdown()
    path = d / "features.json"
    feats = json.loads(path.read_text(encoding="utf-8"))
    feats["trailSigns"] = pack(sign("a", "Main"))["trailSigns"]
    path.write_text(json.dumps(feats), encoding="utf-8")
    (d / ".signs.json").write_text(json.dumps({"build": "another build", "rule": "ffffffff"}))
    rep = pack_report.build_report(str(d), repo=str(tmp_path))
    assert report_line(rep, "24")["status"] == pack_report.PASS and rep.numbers["trailSigns"] == 1
    assert "ffffffff" not in report_line(rep, "24")["detail"]               # notes of an older build are not this one's


# ------------------------------------------------------------------------------------------------ the drift

@pytest.mark.parametrize("before, after, big", [(None, 192, False), (0, 192, False), (192, 0, True), (192, 150, True),
                                                (192, 185, False), (0, 0, None), (None, None, None), (192, None, None)])
def test_the_sign_count_against_the_last_version(before, after, big):
    def report(n):
        return {"build": BUILD, "numbers": {} if n is None else {"trailSigns": n}}
    rows = [r for r in big_change.compare(report(before), report(after), {}, {}) if r["label"] == "Trail signs"]
    assert [r["big"] for r in rows] == ([] if big is None else [big])
    if rows:
        assert "| Trail signs |" in big_change.table(rows, 1)
