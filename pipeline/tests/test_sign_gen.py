"""FEAT-898: a pack's trail signs (sign_gen.py), the tools they come from (unity_tool.py) and the `signs` stage. The rule here
is a fake that answers as the Unity game's SignPlan does; nothing is fetched or built."""
import json
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build_resort as B  # noqa: E402
import pack_content  # noqa: E402
import publish_pack  # noqa: E402
import sign_gen as S  # noqa: E402
import unity_tool  # noqa: E402

SIGN = {"id": "split Évettes, Pylônes", "reason": "split", "x": 10.1, "y": 20.0, "heading": 289,
        "panels": [{"name": "Évettes", "kind": "run", "difficulty": "easy", "groomed": True, "leaves": 270}]}
OLD = {"version": 1, "estimated": True, "signs": [{**SIGN, "id": "old"}], "left": []}


def answer(signs=(SIGN,), left=(), unknown=()):
    return {"trailSigns": {"version": 1, "estimated": True, "signs": list(signs), "left": list(left)},
            "unknownFixes": list(unknown), "runs": {"named": 3, "signed": 2}}


@pytest.fixture
def resort(tmp_path, monkeypatch):
    """a built pack and its resort folder; `asked` keeps what the rule saw, `says` is its answer or an exception"""
    (tmp_path / "resorts" / "demo").mkdir(parents=True)
    (tmp_path / "resorts" / "demo" / "demo.json").write_text('{"slug": "demo", "name": "Demo"}')
    pack = tmp_path / "packs" / "demo"
    pack.mkdir(parents=True)
    (pack / "meta.json").write_text('{"slug": "demo", "build": "b1", "generated": {}}')
    (pack / "features.json").write_text('{"runs": [], "lifts": []}')
    monkeypatch.delenv(S.LOCAL_ENV, raising=False)
    monkeypatch.setattr(S, "UNITY_REF", "ref1")
    monkeypatch.setattr(unity_tool, "pinned", lambda *a: "SignPlan.dll")
    r = B.Resort("demo", str(tmp_path / "raw" / "demo"), str(pack), str(tmp_path / "resorts"), str(tmp_path / "manifests"))
    r.asked, r.says = [], answer()

    def rule(what, dll, pack_dir, fixes=None, **kw):
        r.asked.append((features(r), json.load(open(fixes, encoding="utf-8")) if fixes else None))
        if isinstance(r.says, Exception):
            raise r.says
        return r.says
    monkeypatch.setattr(unity_tool, "answer", rule)
    return r


def features(r):
    with open(os.path.join(r.out, "features.json"), encoding="utf-8") as f:
        return json.load(f)


def notes(r):
    with open(os.path.join(r.out, S.NOTES), encoding="utf-8") as f:
        return json.load(f)


def put_old(r):
    with open(os.path.join(r.out, "features.json"), "w") as f:
        json.dump({"runs": [], "trailSigns": OLD, "lifts": []}, f)


def fix(r, fixes):
    with open(S.fixes_path("demo", r.resorts), "w", encoding="utf-8") as f:
        f.write(fixes if isinstance(fixes, str) else json.dumps(fixes))


def stage(r, *force):
    lines = []
    B.build(r, B.Context(force=force), "signs", "signs", out=lines.append)
    return lines


def raw_bytes(r):
    with open(os.path.join(r.out, "features.json"), "rb") as f:
        return f.read()


# ------------------------------------------------------------------------------------------------ the block

def test_the_signs_go_in_and_the_rest_of_the_pack_stays(resort):
    assert S.make(resort.out, "demo", resort.resorts) is True
    assert features(resort) == {"runs": [], "lifts": [], "trailSigns": answer()["trailSigns"]}
    with open(os.path.join(resort.out, "meta.json")) as f:
        assert json.load(f)["build"] == "b1"


def test_an_old_block_is_never_seen_by_the_rule_and_twice_is_the_same(resort):
    put_old(resort)
    S.make(resort.out, "demo", resort.resorts)
    once = raw_bytes(resort)
    S.make(resort.out, "demo", resort.resorts)
    assert raw_bytes(resort) == once and all(S.BLOCK not in seen for seen, _ in resort.asked)


def test_no_sign_here_is_an_answer(resort):
    resort.says = answer(signs=())
    assert stage(resort)[-1].startswith("[signs] done")
    assert features(resort)["trailSigns"]["signs"] == []
    assert stage(resort) == ["[signs] skip: inputs unchanged"]


def test_the_commit_and_the_counts_stay_out_of_the_zip_and_the_content_key(resort, monkeypatch):
    resort.says = answer(left=[{"id": "a", "why": "noRoom"}, {"id": "b", "why": "noRoom"}], unknown=["gone"])
    S.make(resort.out, "demo", resort.resorts)
    key = publish_pack.content_key(resort.out)
    assert notes(resort) == {"build": "b1", "rule": "ref1", "signs": 1, "left": {"noRoom": 2},
                             "runs": {"named": 3, "signed": 2}, "unknownFixes": ["gone"]}
    monkeypatch.setattr(S, "UNITY_REF", "ref2")
    S.make(resort.out, "demo", resort.resorts)
    assert notes(resort)["rule"] == "ref2" and publish_pack.content_key(resort.out) == key
    assert S.NOTES not in publish_pack.pack_files(resort.out)


# ------------------------------------------------------------------------------------------------ no rule

@pytest.mark.parametrize("says", [unity_tool.Unavailable("no network"), {}, [], {"trailSigns": {"version": 2, "signs": []}},
                                  {"trailSigns": {"version": 1}}])
def test_without_an_answer_the_old_signs_go_and_the_build_goes_on(resort, says, capsys):
    put_old(resort)
    resort.says = says
    assert stage(resort)[-1] == "[signs] not done, the build goes on"
    assert S.BLOCK not in features(resort) and "signs" not in resort.state
    assert "WARNING: no trail signs" in capsys.readouterr().out and notes(resort)["unavailable"]
    resort.says = answer()
    assert stage(resort)[0] == "[signs] run: not done yet" and S.BLOCK in features(resort)


def test_signs_lost_to_a_failed_remake_are_made_the_next_time(resort):
    stage(resort)
    good, resort.says = resort.says, unity_tool.Unavailable("no network")
    stage(resort, "signs")
    resort.says = good
    assert stage(resort)[0] == "[signs] run: output missing" and S.BLOCK in features(resort)


def test_no_pin_is_no_rule(resort, monkeypatch, tmp_path):
    monkeypatch.undo()
    monkeypatch.delenv(S.LOCAL_ENV, raising=False)
    monkeypatch.setattr(S, "UNITY_REF", None)
    assert stage(resort)[-1] == "[signs] not done, the build goes on"
    assert "no Unity commit is pinned" in notes(resort)["unavailable"]


def test_a_pack_with_no_features_is_left_alone(resort):
    os.remove(os.path.join(resort.out, "features.json"))
    assert stage(resort)[-1] == "[signs] not done, the build goes on"
    assert not resort.asked and os.listdir(resort.out) == ["meta.json"]


# ------------------------------------------------------------------------------------------------ hand fixes

def test_a_fix_reaches_the_rule_without_its_note(resort):
    fix(resort, {"a": {"x": 1, "y": 2.5, "heading": -71, "note": "the race fence"}, "b": {"hide": True}})
    S.make(resort.out, "demo", resort.resorts)
    assert resort.asked[0][1] == {"a": {"x": 1, "y": 2.5, "heading": -71}, "b": {"hide": True}}


@pytest.mark.parametrize("bad", ["[]", "{", {"a": []}, {"a": {"z": 1}}, {"a": {"x": 1}}, {"a": {"heading": "north"}},
                                 {"a": {"heading": True}}, {"a": {"hide": 1}}])
def test_a_bad_fix_stops_before_the_old_signs_are_touched(resort, bad):
    put_old(resort)
    fix(resort, bad)
    with pytest.raises(SystemExit, match="signs.json"):
        S.make(resort.out, "demo", resort.resorts)
    assert features(resort)["trailSigns"] == OLD


@pytest.mark.parametrize("one, follows", [
    ({"x": 10.12, "y": 20, "heading": -71}, True), ({"x": 11, "y": 20}, False), ({"heading": 84}, False), ({"hide": True}, False)])
def test_a_pack_that_does_not_follow_a_fix_is_not_published(resort, one, follows):
    S.make(resort.out, "demo", resort.resorts)
    fix(resort, {SIGN["id"]: one, "a run renamed since": {"x": 0, "y": 0}})
    with open(os.path.join(resort.out, "meta.json")) as f:
        why = pack_content.missing(json.load(f), "demo", resort.resorts, resort.out)
    assert (why is None) == follows and (follows or "signs.json" in why)


def test_vails_fixes_can_be_read():
    assert len(S.read_fixes("vail")) == 2


# ------------------------------------------------------------------------------------------------ the stage

def test_what_makes_the_stage_run_again(resort, monkeypatch):
    stage(resort)
    assert stage(resort) == ["[signs] skip: inputs unchanged"]
    fix(resort, {"a": {"hide": True}})
    assert stage(resort)[0] == "[signs] run: inputs changed"
    monkeypatch.setattr(S, "UNITY_REF", "ref2")
    assert stage(resort)[0] == "[signs] run: inputs changed"
    resort.state["content"] = "new hand content"
    assert stage(resort)[0] == "[signs] run: inputs changed"
    with open(os.path.join(resort.out, "meta.json"), "w") as f:
        f.write('{"slug": "demo", "build": "b2"}')
    assert stage(resort)[0] == "[signs] run: inputs changed"
    assert stage(resort) == ["[signs] skip: inputs unchanged"]


def test_the_stage_comes_after_what_the_signs_keep_clear_of_and_before_the_stills():
    at = B.STAGES.index
    assert at("parks") < at("content") < at("signs") < at("attract")
    assert {"pipeline/sign_gen.py", "pipeline/unity_tool.py"} <= set(B.NOT_BUILD)      # no pack is built again for them


def test_hand_content_that_moves_takes_the_signs_out_and_a_rerun_that_changes_nothing_does_not(resort):
    S.make(resort.out, "demo", resort.resorts)
    pack_content.apply(resort.out, "demo", resort.resorts, log=lambda s: None)
    assert S.BLOCK in features(resort)
    with open(os.path.join(resort.resorts, "demo", "landmarks.json"), "w") as f:
        json.dump([{"id": "g", "kind": "gateway", "name": "The Gate", "x": 5, "y": 6, "heading": 90}], f)
    said = []
    pack_content.apply(resort.out, "demo", resort.resorts, log=said.append)
    assert S.BLOCK not in features(resort) and any("sign_gen.py" in s for s in said)


# ------------------------------------------------------------------------------------------------ the tools

def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, capture_output=True)


def test_a_local_checkouts_version_follows_its_commit_and_its_edits(tmp_path):
    needs = ("tool",)
    git(tmp_path, "init", "-q")
    (tmp_path / "tool").mkdir()
    (tmp_path / "tool" / "Évettes.cs").write_text("1")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "one")
    clean = unity_tool.checkout_version(str(tmp_path), needs)
    assert len(clean) == 40
    (tmp_path / "elsewhere.cs").write_text("not the tool's")
    assert unity_tool.checkout_version(str(tmp_path), needs) == clean
    seen = {clean}
    (tmp_path / "tool" / "Évettes.cs").write_text("2")
    seen.add(unity_tool.checkout_version(str(tmp_path), needs))
    (tmp_path / "tool" / "New.cs").write_text("3")
    seen.add(unity_tool.checkout_version(str(tmp_path), needs))
    git(tmp_path, "add", ".")                                      # staged is an edit too
    seen.add(unity_tool.checkout_version(str(tmp_path), needs))
    assert len(seen) == 3 and all(v.startswith(clean) for v in seen)


def test_a_local_checkout_that_is_not_there_is_no_rule(resort, monkeypatch, tmp_path):
    monkeypatch.setenv(S.LOCAL_ENV, str(tmp_path / "nowhere"))
    assert stage(resort)[-1] == "[signs] not done, the build goes on" and "unavailable" in notes(resort)


def test_the_two_tools_have_their_own_folders(monkeypatch, tmp_path):
    ran = []
    monkeypatch.setattr(unity_tool.subprocess, "run", lambda cmd, **kw: ran.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", ""))
    monkeypatch.setenv("SBA_RAW_ROOT", str(tmp_path))
    dll = unity_tool.pinned("_sign_plan", "abc", S.TOOL, S.NEEDS)
    assert dll == os.path.join(str(tmp_path), "_sign_plan", "abc", "dotnet", "SnowboardAnywhere.SignPlan", "bin", "Release", "net8.0",
                               "SnowboardAnywhere.SignPlan.dll")
    assert "abc" in ran[2] and ran[-1][:2] == ["dotnet", "build"]
