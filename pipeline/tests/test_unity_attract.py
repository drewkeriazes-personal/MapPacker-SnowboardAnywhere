"""FEAT-470: the Unity game's menu still, shot by its batchmode StillCapture (pipeline/unity_attract.py)."""
import datetime
import json
import os
import sys
import types

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build_resort as B  # noqa: E402
import unity_attract as U  # noqa: E402
from test_attract_engines import with_game  # noqa: E402
from test_build_resort import Fake, go, resort  # noqa: E402,F401  (the resort fixture)

SHOT = {"id": "top-of-lift-3", "x": 10.5, "y": -20, "h": 135, "pitch": -12, "fov": 75, "eye": 14, "place": "Top",
        "conditions": {"clouds": "few", "timeOfDay": "pack", "month": 2, "newSnow": "none", "snowDay": "mid",
                       "valleyFog": False, "cloudTime": 0}}


def unity(tmp_path, version="6000.3.29f1", editor=True):
    """a made-up Unity checkout with StillCapture.cs and its ProjectVersion.txt, and an Editor at UNITY_EDITOR"""
    repo = tmp_path / "unity-repo"
    (repo / U.TOOL).parent.mkdir(parents=True)
    (repo / U.TOOL).write_text("// StillCapture", encoding="utf-8")
    (repo / "unity" / "ProjectSettings").mkdir(parents=True)
    (repo / "unity" / "ProjectSettings" / "ProjectVersion.txt").write_text(
        f"m_EditorVersion: {version}\n" if version else "nothing\n", encoding="utf-8")
    exe = tmp_path / "Unity.exe"
    if editor:
        exe.write_text("", encoding="utf-8")
    return str(repo), str(exe)


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    repo, exe = unity(tmp_path)
    monkeypatch.setenv("SBA_UNITY_REPO", repo)
    monkeypatch.setenv("UNITY_EDITOR", exe)
    return repo, exe


def pack(tmp_path, shot=SHOT, slug="demo"):
    p = tmp_path / "packs" / slug
    (p / "attract").mkdir(parents=True)
    (p / "meta.json").write_text(json.dumps({"slug": slug, "build": "b1"}), encoding="utf-8")
    (p / "attract" / "shots.json").write_text(json.dumps([shot, dict(shot, id="second")]), encoding="utf-8")
    (p / "attract" / f"{shot['id']}.jpg").write_bytes(b"ts still")
    idx = {"shots": True, "generated": True, "stills": [shot["id"]], "ghosts": ["t.json"],
           "looks": {shot["id"]: {"code": "c0de", "pack": "b1"}}, "shotGhosts": {}}
    (p / "attract" / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    return str(p)


class Editor:
    """stands in for Unity.exe running StillCapture: records the command and the spot.json it was given, writes
    eye-<view>.jpg into -out unless `still` is False, and returns `code`"""

    def __init__(self, code=0, still=True):
        self.code, self.still, self.cmds, self.spots = code, still, [], []

    def __call__(self, cmd, cwd=None, env=None):
        self.cmds.append(cmd)
        arg = lambda k: cmd[cmd.index(k) + 1]  # noqa: E731
        slug, spot = arg("-spot").split("/")
        self.spots.append(json.load(open(os.path.join(arg("-compare"), spot, "spot.json"))))
        open(arg("-logFile"), "w").write("noise\nStillCapture: wrote eye.png\nmore noise\n")
        if self.still:
            os.makedirs(arg("-out"), exist_ok=True)
            open(os.path.join(arg("-out"), f"eye-{spot}.jpg"), "wb").write(b"unity still")
        return self.code


def index(p):
    return json.load(open(os.path.join(p, "attract", "index.json")))


# ------------------------------------------------------------------ find: skipped with why, never run
def test_find_without_a_checkout_says_where_it_looked(tmp_path, monkeypatch):
    monkeypatch.setenv("SBA_UNITY_REPO", str(tmp_path / "nowhere"))
    tool, why = U.find()
    assert tool is None and str(tmp_path / "nowhere") in why and "SBA_UNITY_REPO" in why


def test_find_without_an_editor_version(tmp_path):
    repo, _ = unity(tmp_path, version=None)
    assert U.find(repo) == (None, f"no m_EditorVersion in {repo}/unity/ProjectSettings/ProjectVersion.txt")


def test_find_without_the_editor(tmp_path, monkeypatch):
    repo, exe = unity(tmp_path, editor=False)
    monkeypatch.setenv("UNITY_EDITOR", exe)
    tool, why = U.find(repo)
    assert tool is None and exe in why and "6000.3.29f1" in why


def test_the_hub_path_is_the_versions(monkeypatch):
    monkeypatch.delenv("UNITY_EDITOR", raising=False)
    monkeypatch.setattr(U.paths.sys, "platform", "win32")
    assert U.paths.unity_editor("6000.3.29f1") == r"C:\Program Files\Unity\Hub\Editor\6000.3.29f1\Editor\Unity.exe"


def test_find_with_the_project_open(checkout):
    repo, _ = checkout
    os.makedirs(os.path.join(repo, "unity", "Temp"))
    open(os.path.join(repo, "unity", "Temp", "UnityLockfile"), "w").close()
    tool, why = U.find()
    assert tool is None and "open in the Editor" in why and "unity close unity" in why


def test_find_a_ready_checkout(checkout):
    assert U.find() == (checkout[0], None)


# ------------------------------------------------------------------ shoot
def test_the_shot_is_one_batchmode_stillcapture_view(checkout, tmp_path):
    repo, exe = checkout
    p, ed = pack(tmp_path), Editor()
    U.shoot(p, "demo", repo, ed, log=lambda s: None)
    cmd = ed.cmds[0]
    assert cmd[:6] == [exe, "-batchmode", "-projectPath", os.path.join(repo, "unity"), "-executeMethod", U.METHOD]
    assert "-nographics" not in cmd and "-quit" not in cmd          # the GPU; StillCapture exits by itself
    assert cmd[cmd.index("-spot") + 1] == "demo/top-of-lift-3"       # the first shot only, the menu's
    assert cmd[cmd.index("-size") + 1] == "1920x1080"
    assert cmd[cmd.index("-packs") + 1] == str(tmp_path / "packs") and os.path.isabs(cmd[cmd.index("-packs") + 1])
    assert ed.spots == [{"views": [{"id": "top-of-lift-3", "weather": "few",
                                    "eye": {"x": 10.5, "y": -20, "h": 135, "pitch": -12, "fov": 75, "eye": 14}}]}]


def test_conditions_become_stillcapture_flags():
    base = SHOT["conditions"]
    assert U.condition_args(base) == ["-month", "2", "-cloudtime", "0"]            # "pack": the pack sun, no -time
    assert U.condition_args(dict(base, timeOfDay=16.5, month=3, cloudTime=40, valleyFog=True)) == \
        ["-time", "16.5", "-month", "3", "-cloudtime", "40", "-valleyfog"]


def test_a_condition_unity_cannot_draw_warns_and_shoots(checkout, tmp_path):
    shot = dict(SHOT, conditions=dict(SHOT["conditions"], newSnow="deep", snowDay="spring"))
    lines, ed = [], Editor()
    U.shoot(pack(tmp_path, shot), "demo", checkout[0], ed, log=lines.append)
    assert any("warning: unity draws" in l and "deep" in l for l in lines) and len(ed.cmds) == 1


def test_a_shot_still_lands_in_the_unity_layer(checkout, tmp_path):
    p = pack(tmp_path)
    before = index(p)
    lines = []
    U.shoot(p, "demo", checkout[0], Editor(), log=lines.append)
    assert open(os.path.join(p, "attract", "unity", "top-of-lift-3.jpg"), "rb").read() == b"unity still"
    idx = index(p)
    looks = idx["engines"]["unity"]["looks"]["top-of-lift-3"]
    assert idx["engines"]["unity"]["stills"] == ["top-of-lift-3"] and looks["pack"] == "b1" and looks["code"]
    assert looks["shot"] == {k: SHOT[k] for k in ("x", "y", "h", "pitch", "fov", "eye", "conditions")}
    datetime.datetime.strptime(looks["taken"], "%Y-%m-%dT%H:%M:%SZ")      # the form the Unity game reads
    assert {k: v for k, v in idx.items() if k != "engines"} == before                # the TS layer untouched
    assert open(os.path.join(p, "attract", "top-of-lift-3.jpg"), "rb").read() == b"ts still"
    assert "  StillCapture: wrote eye.png" in lines and not any("noise" in l for l in lines)


@pytest.mark.parametrize("ed", [Editor(code=1), Editor(code=0, still=False)])
def test_a_shoot_that_leaves_no_still_fails_and_lists_nothing(checkout, tmp_path, ed):
    p = pack(tmp_path)
    before = index(p)
    with pytest.raises(U.ShootFailed, match="attract-demo.log"):
        U.shoot(p, "demo", checkout[0], ed, log=lambda s: None)
    assert index(p) == before and not os.path.exists(os.path.join(p, "attract", "unity"))


# ------------------------------------------------------------------ the attract stage
class Both(Fake):
    """the build's scripts, with Unity's StillCapture answered by an Editor"""

    def __init__(self, r, editor):
        super().__init__(r)
        self.editor = editor

    def __call__(self, cmd, cwd=None, env=None):
        if "-batchmode" in cmd:
            self.calls.append("StillCapture")
            return self.editor(cmd, cwd, env)
        return super().__call__(cmd, cwd, env)


def test_the_stage_shoots_unity_after_ts_and_is_then_done(resort, checkout, monkeypatch, tmp_path):  # noqa: F811
    with_game(monkeypatch, tmp_path)
    f = Both(resort, Editor())
    go(resort, f)
    assert f.calls.index("auto_attract.mjs") < f.calls.index("StillCapture")
    idx = B.attract_index(resort)
    assert idx["engines"]["unity"]["stills"] == [idx["stills"][0]]
    assert B.attract_present(resort)
    look = idx["engines"]["unity"]["looks"][idx["stills"][0]]
    look["pack"] = "an-older-build"                                                          # a carried picture
    json.dump(idx, open(os.path.join(resort.out, "attract", "index.json"), "w"))
    assert not B.attract_present(resort)                                                     # this runner takes its own


def test_a_hand_menu_gets_its_unity_picture_and_nothing_else(resort, checkout, monkeypatch, tmp_path, capsys):  # noqa: F811
    with_game(monkeypatch, tmp_path)
    go(resort, Both(resort, Editor()))
    att = os.path.join(resort.out, "attract")
    idx = B.attract_index(resort)
    hand = {"shots": True, "hand": True, "ghosts": idx["ghosts"]}
    json.dump(hand, open(os.path.join(att, "index.json"), "w"))
    assert not B.attract_present(resort)
    f = Both(resort, Editor())
    capsys.readouterr()
    B.attract_run(resort, B.Context(runner=f))
    assert f.calls == ["StillCapture"]                                                       # not the TS game's tool
    assert "ts: skipped: the pack's attract/ is hand-made: left alone" in capsys.readouterr().out
    new = B.attract_index(resort)
    assert {k: v for k, v in new.items() if k != "engines"} == hand and new["engines"]["unity"]["stills"]
    assert B.attract_present(resort)
    monkeypatch.setenv("SBA_UNITY_REPO", str(tmp_path / "nowhere"))
    json.dump(hand, open(os.path.join(att, "index.json"), "w"))
    assert B.attract_present(resort)                                                         # no Unity here: done


def test_a_failed_unity_shoot_warns_and_the_build_goes_on(resort, checkout, monkeypatch, tmp_path, capsys):  # noqa: F811
    with_game(monkeypatch, tmp_path)
    lines = go(resort, Both(resort, Editor(code=1)))
    assert "  warning: unity: StillCapture exited 1" in capsys.readouterr().out
    assert "[attract] not done, the build goes on" in lines
    assert any(l.startswith("[report] ") for l in lines)                                     # later stages ran
    state = os.path.join(resort.raw, "build_resort.json")
    assert "attract" not in (json.load(open(state)) if os.path.exists(state) else {})    # runs again next time


def test_a_pack_folder_not_named_by_its_slug_fails(checkout, tmp_path):
    r = types.SimpleNamespace(slug="demo", out=pack(tmp_path, slug="other"))
    with pytest.raises(B.Failed, match="must be named demo"):
        B.unity_attract_run(r, B.Context(runner=Editor()), checkout[0])
