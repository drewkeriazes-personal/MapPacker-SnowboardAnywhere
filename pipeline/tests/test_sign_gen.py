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
MOUNTAIN = {"runs": [{"name": "Évettes"}, {"name": "Flat Run"}], "lifts": []}
OLD = {"version": 1, "estimated": True, "signs": [{**SIGN, "id": "old"}], "left": []}


def answer(signs=(SIGN,), left=(), unknown=(), warned=()):
    return {"trailSigns": {"version": 1, "estimated": True, "signs": list(signs), "left": list(left)},
            "unknownFixes": list(unknown),
            "fixWarnings": list(warned), "runs": {"named": 2, "signed": 1, "unsigned": [{"name": "Flat Run", "why": "flat"}]}}


@pytest.fixture
def resort(tmp_path, monkeypatch):
    """a built pack and its resort folder; `asked` keeps what the rule saw, `says` is its answer or an exception"""
    (tmp_path / "resorts" / "demo").mkdir(parents=True)
    (tmp_path / "resorts" / "demo" / "demo.json").write_text('{"slug": "demo", "name": "Demo"}')
    pack = tmp_path / "packs" / "demo"
    pack.mkdir(parents=True)
    (pack / "meta.json").write_text(json.dumps({"slug": "demo", "build": "b1", "generated": {},
                                                "bounds": {"minX": 0, "minY": 0, "maxX": 100, "maxY": 100}}))
    (pack / "features.json").write_text(json.dumps(MOUNTAIN))
    monkeypatch.delenv(S.LOCAL_ENV, raising=False)
    monkeypatch.setattr(S, "UNITY_REF", "ref1")
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)                    # there warn() prints a marker instead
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
        json.dump({"runs": MOUNTAIN["runs"], "trailSigns": OLD, "lifts": []}, f)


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
    assert features(resort) == {**MOUNTAIN, "trailSigns": answer()["trailSigns"]}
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


def test_the_rules_commit_stays_out_of_the_zip_and_the_content_key(resort, monkeypatch):
    resort.says = answer(unknown=["gone"], warned=[{"id": SIGN["id"], "why": "trees"}])
    S.make(resort.out, "demo", resort.resorts)
    key, was = publish_pack.content_key(resort.out), notes(resort)
    assert was["rule"] == "ref1" and was["unknownFixes"] == ["gone"] and was["fixWarnings"][0]["why"] == "trees"
    assert was["unsigned"] == [{"name": "Flat Run", "why": "flat"}] and S.read_notes(resort.out) == was
    monkeypatch.setattr(S, "UNITY_REF", "ref2")
    S.make(resort.out, "demo", resort.resorts)
    assert notes(resort)["rule"] == "ref2" and publish_pack.content_key(resort.out) == key
    assert S.NOTES not in publish_pack.pack_files(resort.out)


# ------------------------------------------------------------------------------------------------ no rule

@pytest.mark.parametrize("says", [unity_tool.Unavailable("no network"), {}, [], {"trailSigns": {"version": 2, "signs": []}},
                                  {"trailSigns": {"version": 1}}, answer(signs=[{**SIGN, "x": 500}])])
def test_without_an_answer_the_old_signs_go_and_the_build_goes_on(resort, says, capsys):
    put_old(resort)
    resort.says = says
    assert stage(resort)[-1] == "[signs] not done, the build goes on"
    assert S.BLOCK not in features(resort) and "signs" not in resort.state
    assert "warning: trail signs: none in the pack" in capsys.readouterr().out and notes(resort)["unavailable"]
    resort.says = answer()
    assert stage(resort)[0].startswith("[signs] run") and S.BLOCK in features(resort)


def test_good_signs_stay_when_the_rule_cannot_be_asked_again(resort, capsys):
    stage(resort)
    before = raw_bytes(resort), notes(resort)
    resort.says = unity_tool.Unavailable("no network")
    assert stage(resort, "signs")[-1].startswith("[signs] done")
    out = capsys.readouterr().out
    assert (raw_bytes(resort), notes(resort)) == before and "kept the trail signs" in out and "warning" not in out
    assert all(S.BLOCK not in seen for seen, _ in resort.asked)            # still never shown to the rule


@pytest.mark.parametrize("change", ["features", "landmarks", "build", "fixes", "rule", "no record"])
def test_signs_made_from_something_else_go_when_the_rule_cannot_be_asked(resort, monkeypatch, change):
    stage(resort)
    changed(resort, monkeypatch, change)
    resort.says = unity_tool.Unavailable("no network")
    assert stage(resort, "signs")[-1] == "[signs] not done, the build goes on"
    assert S.BLOCK not in features(resort)
    resort.says = answer()
    assert stage(resort)[0].startswith("[signs] run") and S.BLOCK in features(resort)


def test_a_github_run_marks_a_build_with_no_signs(resort, monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    stage(resort)
    assert "::warning::" not in capsys.readouterr().out
    resort.says = answer(signs=())
    stage(resort, "signs")
    assert "::warning::trail signs: 0 stand" in capsys.readouterr().out


def test_no_pin_is_no_rule(resort, monkeypatch, tmp_path):
    monkeypatch.undo()                                             # the real unity_tool.pinned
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
                                 {"a": {"heading": True}}, {"a": {"hide": 1}}, {"a": {"x": float("nan"), "y": 1}}])
def test_a_bad_fix_stops_before_the_old_signs_are_touched(resort, bad):
    put_old(resort)
    fix(resort, bad)
    with pytest.raises(SystemExit, match="signs.json"):
        S.make(resort.out, "demo", resort.resorts)
    with pytest.raises(B.Failed, match="signs.json"):                       # the build's own way to stop
        stage(resort)
    assert features(resort)["trailSigns"] == OLD and not resort.asked


def test_vails_fixes_can_be_read():
    fixes = S.read_fixes("vail")
    assert set(fixes) == {"top Compromise"} and all(set(f) == {"x", "y", "heading"} for f in fixes.values())


# ------------------------------------------------------------------------------------------------ the stage

def changed(r, monkeypatch, what):
    """change one thing the signs are made from"""
    meta = os.path.join(r.out, "meta.json")
    with open(meta, encoding="utf-8") as f:
        m = json.load(f)
    if what == "features":
        moved = {**features(r), "lifts": [{"name": "New Chair"}]}
        with open(os.path.join(r.out, "features.json"), "w", encoding="utf-8") as f:
            json.dump(moved, f)
    elif what == "fixes":
        fix(r, {"a": {"hide": True}})
    elif what == "rule":
        monkeypatch.setattr(S, "UNITY_REF", "ref2")
    elif what == "no record":                                               # a downloaded pack
        os.remove(os.path.join(r.out, S.NOTES))
    else:
        m[what] = {"build": "b2", "landmarks": [{"id": "g"}]}[what]
        with open(meta, "w", encoding="utf-8") as f:
            json.dump(m, f)


@pytest.mark.parametrize("change", ["features", "landmarks", "build", "fixes", "rule", "no record"])
def test_what_the_signs_are_made_from_runs_the_stage_again_and_stops_a_publish(resort, monkeypatch, change):
    stage(resort)
    assert stage(resort) == ["[signs] skip: inputs unchanged"] and S.stale(resort.out, "demo", resort.resorts) is None
    changed(resort, monkeypatch, change)
    assert "sign_gen.py" in (S.stale(resort.out, "demo", resort.resorts) or "not stale")
    assert stage(resort)[0].startswith("[signs] run")
    assert stage(resort) == ["[signs] skip: inputs unchanged"] and S.stale(resort.out, "demo", resort.resorts) is None


def test_a_menu_or_a_start_that_moves_makes_no_new_signs(resort):
    stage(resort)
    path = os.path.join(resort.out, "meta.json")
    with open(path) as f:
        m = json.load(f)
    with open(path, "w") as f:
        json.dump({**m, "start": {"x": 1}, "attract": {}}, f)
    assert stage(resort) == ["[signs] skip: inputs unchanged"]


def test_a_pack_with_no_signs_may_be_published(resort):
    assert S.stale(resort.out, "demo", resort.resorts) is None


def test_the_stage_comes_after_what_the_signs_keep_clear_of_and_before_the_stills():
    at = B.STAGES.index
    assert at("parks") < at("content") < at("signs") < at("attract")
    ours = ("sign_gen", "sign_checks", "unity_tool", "stages", "pack_lint", "big_change")     # no pack is built again for them
    assert {f"pipeline/{f}.py" for f in ours} <= set(B.NOT_BUILD)


def test_what_left_the_build_code_is_counted_as_it_was(monkeypatch):
    """a pack recorded while pack_lint.py and big_change.py were build code is not built again because they left"""
    other = "100644 blob aaaa\tpipeline/build_pack.py", "100644 blob bbbb\tpipeline/zz.py"

    def code(*lint):
        tree = "\n".join(sorted([*other, *lint], key=lambda ln: ln.split("\t")[1])) + "\n"
        monkeypatch.setattr(B.subprocess, "run",
                            lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, tree if "ls-tree" in cmd else "", ""))
        return B.pipeline_code()
    then = ("100644 blob 168ab8e44ba0d149fe7a8e12be3eb79c98a3890d\tpipeline/big_change.py",      # main's, when they left
            "100644 blob d507535e3293c9e0ae068c4262317314cee6b3f4\tpipeline/pack_lint.py")
    was = B.sha("\n".join(sorted([*other, *then], key=lambda ln: ln.split("\t")[1])), [])
    assert code(*then) == was and code("100644 blob cccc\tpipeline/pack_lint.py") == was


def test_hand_content_put_in_by_hand_makes_the_signs_stale_only_when_it_changes_something(resort):
    S.make(resort.out, "demo", resort.resorts)
    pack_content.apply(resort.out, "demo", resort.resorts, log=lambda s: None)
    assert S.stale(resort.out, "demo", resort.resorts) is None
    with open(os.path.join(resort.resorts, "demo", "landmarks.json"), "w") as f:
        json.dump([{"id": "g", "kind": "gateway", "name": "The Gate", "x": 5, "y": 6, "heading": 90}], f)
    pack_content.apply(resort.out, "demo", resort.resorts, log=lambda s: None)
    assert S.stale(resort.out, "demo", resort.resorts)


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
    (tmp_path / "tool" / "Évettes.cs").write_text("2")
    edited = unity_tool.checkout_version(str(tmp_path), needs)
    (tmp_path / "tool" / "New.cs").write_text("3")
    added = unity_tool.checkout_version(str(tmp_path), needs)
    assert len({clean, edited, added}) == 3 and edited.startswith(clean) and added.startswith(clean)
    git(tmp_path, "add", ".")                                      # staged, the same edits
    assert unity_tool.checkout_version(str(tmp_path), needs) == added


def test_a_local_checkout_that_is_not_there_is_no_rule(resort, monkeypatch, tmp_path):
    monkeypatch.setenv(S.LOCAL_ENV, str(tmp_path / "nowhere"))
    assert stage(resort)[-1] == "[signs] not done, the build goes on" and "unavailable" in notes(resort)


def test_the_two_tools_have_their_own_folders(monkeypatch, tmp_path):
    ran, envs = [], []
    monkeypatch.setattr(unity_tool.subprocess, "run", lambda cmd, env, **kw: (
        ran.append(cmd), envs.append(env), subprocess.CompletedProcess(cmd, 0, "", ""))[-1])
    monkeypatch.setenv("SBA_RAW_ROOT", str(tmp_path))
    dll = unity_tool.pinned("_sign_plan", "abc", S.TOOL, S.NEEDS)
    assert dll == os.path.join(str(tmp_path), "_sign_plan", "abc", "dotnet", "SnowboardAnywhere.SignPlan", "bin", "Release", "net8.0",
                               "SnowboardAnywhere.SignPlan.dll")
    assert "abc" in ran[2] and ran[-1][:2] == ["dotnet", "build"]
    assert all(e["GIT_LFS_SKIP_SMUDGE"] == "1" for e in envs)               # no texture or model is downloaded
