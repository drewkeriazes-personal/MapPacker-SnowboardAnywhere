"""FEAT-427: the ride stage per engine. The TS game and Unity are replaced by fake checkouts and a fake runner."""
import json
import os
import re
import subprocess
import sys
import types

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import ride as RD  # noqa: E402

QUIET = dict(log=lambda *a: None)


def fake_game(tmp_path):
    game = tmp_path / "SnowboardAnywhere"
    (game / "game").mkdir(parents=True)
    (game / "game" / "package.json").write_text("{}")
    return str(game)


def fake_unity(tmp_path, version="6000.3.29f1"):
    """a Unity checkout with the ride check, its ProjectVersion.txt and an Editor at UNITY_EDITOR's path"""
    u = tmp_path / "SnowboardAnywhere_Unity"
    (u / "unity" / "ProjectSettings").mkdir(parents=True)
    (u / "unity" / "ProjectSettings" / "ProjectVersion.txt").write_text(f"m_EditorVersion: {version}\n")
    check = u / RD.RIDE_CHECK
    check.parent.mkdir(parents=True)
    check.write_text("// RideCheck")
    exe = tmp_path / "Unity.exe"
    exe.write_text("")
    return str(u), str(exe)


def pack(tmp_path, build="b1"):
    out = tmp_path / "packs" / "demo"
    out.mkdir(parents=True, exist_ok=True)
    json.dump({"build": build}, open(out / "meta.json", "w"))
    return out


def ok(cmd, cwd, env=None, timeout=None):
    return types.SimpleNamespace(returncode=0, stdout="console issues: 0", stderr="")


def unity_runner(seen, code=0, write=True, build=None):
    """a RideCheck: writes -out with the pack's build (or `build`) when `write`, exits `code`"""
    def run(cmd, cwd, env=None, timeout=None):
        seen.append((cmd, cwd, timeout))
        out = cmd[cmd.index("-out") + 1]
        if write:
            meta = json.load(open(os.path.join(cmd[cmd.index("-packs") + 1], "demo", "meta.json")))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            json.dump({"build": build or meta["build"], "engine": "unity"}, open(out, "w"))
        log = "noise\nRideCheck: wrote x\nSnowboardAnywhere.Game.EditorTools.RideCheck:Run () (at x.cs:46)"
        return types.SimpleNamespace(returncode=code, stdout=log, stderr="")
    return run


@pytest.fixture
def unity(tmp_path, monkeypatch):
    checkout, exe = fake_unity(tmp_path)
    monkeypatch.setenv("UNITY_EDITOR", exe)
    return checkout


def test_ts_builds_the_game_shoots_and_records_the_build(tmp_path):
    game = fake_game(tmp_path)
    out = pack(tmp_path)
    raw = tmp_path / "raw" / "demo"
    seen = []

    def runner(cmd, cwd, env=None, timeout=None):
        seen.append((os.path.basename(cmd[0]).split(".")[0], cmd[1:3], (env or {}).get("SHOT_PACKS")))
        assert cwd == os.path.join(game, "game")
        text = "first frame ms 900\nconsole issues: 1\n   warning: slow" if "shoot.mjs" in " ".join(cmd) else "built"
        return types.SimpleNamespace(returncode=0, stdout=text, stderr="")
    assert RD.ride("demo", str(raw), str(out), runner=runner, game_repo=game, **QUIET) == {"ts": "rode"}
    assert seen[0][0] == "npx" and seen[0][1] == ["vite", "build"]
    assert seen[1][1] == [os.path.join("tools", "shoot.mjs"), "demo"] and seen[1][2] == str(tmp_path / "packs")
    rec = json.load(open(raw / "shots" / "ride.json"))
    assert rec["build"] == "b1" and rec["engine"] == "ts"
    assert RD.ride("demo", str(raw), str(out), runner=runner, game_repo=game, **QUIET) == {"ts": "recorded"}
    pack(tmp_path, "b2")

    def bad(cmd, cwd, env=None, timeout=None):
        return types.SimpleNamespace(returncode=0, stdout="console issues: 1\n   pageerror: x is undefined", stderr="")
    with pytest.raises(SystemExit, match="page errors"):
        RD.ride("demo", str(raw), str(out), runner=bad, game_repo=game, **QUIET)


def test_an_old_ts_record_with_no_engine_still_counts(tmp_path):
    out = pack(tmp_path)
    shots = tmp_path / "raw" / "demo" / "shots"
    shots.mkdir(parents=True)
    json.dump({"build": "b1", "at": "2026-11-12T10:00:00"}, open(shots / "ride.json", "w"))   # before FEAT-427

    def never(*a, **k):
        raise AssertionError("rode again")
    assert RD.ride("demo", str(shots.parent), str(out), runner=never, game_repo=str(tmp_path / "none"),
                   **QUIET) == {"ts": "recorded"}


def test_ts_serves_packs_by_absolute_path(tmp_path, monkeypatch):
    game = fake_game(tmp_path)
    pack(tmp_path)
    monkeypatch.chdir(tmp_path)
    seen = []

    def runner(cmd, cwd, env=None, timeout=None):
        seen.append((env or {}).get("SHOT_PACKS"))
        return ok(cmd, cwd)
    RD.ride("demo", os.path.join("raw", "demo"), os.path.join("packs", "demo"), runner=runner, game_repo=game, **QUIET)
    assert seen[-1] == str(tmp_path / "packs")           # not "packs", which shoot.mjs would read from game/
    assert (tmp_path / "raw" / "demo" / "shots" / "ride.json").exists()


def test_a_missing_ts_game_is_skipped_with_where_it_looked(tmp_path):
    out = pack(tmp_path)
    logged = []
    done = RD.ride("demo", str(tmp_path / "raw" / "demo"), str(out), runner=None, log=logged.append,
                   game_repo=str(tmp_path / "nowhere"))
    assert done["ts"].startswith("skipped: the ts ride needs the game: no SnowboardAnywhere checkout at ")
    assert "--game-repo" in done["ts"] and "ts: skipped:" in logged[-1]
    assert not (tmp_path / "raw" / "demo" / "shots" / "ride.json").exists()


def test_unity_runs_ride_check_and_skips_the_same_build(tmp_path, unity, monkeypatch):
    out = pack(tmp_path)
    monkeypatch.chdir(tmp_path)
    seen, logged = [], []
    raw = os.path.join("raw", "demo")
    assert RD.ride("demo", raw, os.path.join("packs", "demo"), ["unity"], runner=unity_runner(seen),
                   log=logged.append, unity_repo=unity) == {"unity": "rode"}
    cmd, cwd, timeout = seen[0]
    rec = str(tmp_path / "raw" / "demo" / "shots" / "ride-unity.json")
    assert cwd == unity and timeout == RD.UNITY_TIMEOUT_S
    assert cmd == [os.environ["UNITY_EDITOR"], "-batchmode", "-nographics", "-projectPath", "unity", "-executeMethod",
                   "SnowboardAnywhere.Game.EditorTools.RideCheck.Run", "-logFile", "-", "-pack", "demo",
                   "-packs", str(tmp_path / "packs"), "-out", rec]       # absolute, from any cwd
    assert logged[-1] == "  RideCheck: wrote x"                          # its RideCheck lines, not the Editor noise
    assert RD.ride("demo", raw, str(out), ["unity"], runner=unity_runner(seen), unity_repo=unity,
                   **QUIET) == {"unity": "recorded"} and len(seen) == 1
    pack(tmp_path, "b2")
    assert RD.ride("demo", raw, str(out), ["unity"], runner=unity_runner(seen), unity_repo=unity,
                   **QUIET) == {"unity": "rode"} and json.load(open(rec))["build"] == "b2"


def test_both_engines_ride_in_order_each_with_its_record(tmp_path, unity):
    game, out, raw = fake_game(tmp_path), pack(tmp_path), tmp_path / "raw" / "demo"
    seen = []
    ts_and_unity = lambda cmd, cwd, env=None, timeout=None: (  # noqa: E731
        unity_runner(seen)(cmd, cwd, env, timeout) if "-batchmode" in cmd else ok(cmd, cwd))
    assert RD.ride("demo", str(raw), str(out), ["ts", "unity"], runner=ts_and_unity, game_repo=game, unity_repo=unity,
                   **QUIET) == {"ts": "rode", "unity": "rode"}
    assert sorted(os.listdir(raw / "shots")) == ["ride-unity.json", "ride.json"]


def lock(u, exe):
    os.makedirs(os.path.join(u, "unity", "Temp"))
    open(os.path.join(u, "unity", "Temp", "UnityLockfile"), "w").close()


@pytest.mark.parametrize("break_it, reason", [
    (lambda u, exe: None, "no SnowboardAnywhere_Unity checkout at .*--unity-repo"),
    (lambda u, exe: os.remove(os.path.join(u, RD.RIDE_CHECK)), "has no ride check .*pull its main"),
    (lock, "open in the Editor .*unity close unity"),
    (lambda u, exe: os.remove(exe), "no Unity Editor at .*UNITY_EDITOR"),
])
def test_a_missing_unity_is_skipped_with_the_reason(tmp_path, unity, break_it, reason):
    out = pack(tmp_path)
    repo = unity if "checkout at" not in reason else str(tmp_path / "nowhere")
    break_it(unity, os.environ["UNITY_EDITOR"])
    seen = []
    done = RD.ride("demo", str(tmp_path / "raw" / "demo"), str(out), ["unity"], runner=unity_runner(seen),
                   unity_repo=repo, **QUIET)
    assert done["unity"].startswith("skipped: ") and re.search(reason, done["unity"]) and not seen


def test_unity_editor_from_the_project_version(tmp_path, monkeypatch):
    checkout, _ = fake_unity(tmp_path, "6000.9.1f1")
    monkeypatch.delenv("UNITY_EDITOR", raising=False)
    with pytest.raises(RD.Skip, match=r"no Unity Editor at .*6000\.9\.1f1"):
        RD.unity_editor(checkout)
    open(os.path.join(checkout, "unity", "ProjectSettings", "ProjectVersion.txt"), "w").write("garbage")
    with pytest.raises(RD.Skip, match="no Unity version in"):
        RD.unity_editor(checkout)


def test_a_failed_unity_ride_stops_and_leaves_no_record(tmp_path, unity):
    out, raw = pack(tmp_path), tmp_path / "raw" / "demo"
    with pytest.raises(SystemExit, match="unity exited 1 .*project open in the Editor.*licence"):
        RD.ride("demo", str(raw), str(out), ["unity"], runner=unity_runner([], code=1, write=False),
                unity_repo=unity, **QUIET)
    assert not (raw / "shots" / "ride-unity.json").exists()


def test_exit_0_without_this_builds_record_is_a_failure(tmp_path, unity):
    out, raw = pack(tmp_path, "b2"), tmp_path / "raw" / "demo"
    with pytest.raises(SystemExit, match="is for build b0, not b2"):
        RD.ride("demo", str(raw), str(out), ["unity"], runner=unity_runner([], build="b0"), unity_repo=unity, **QUIET)
    rec = raw / "shots" / "ride-unity.json"
    json.dump({"build": "b1"}, open(rec, "w"))          # an earlier build's pass

    def quiet_exit(cmd, cwd, env=None, timeout=None):
        assert not rec.exists()                          # gone before the tool runs, so it can't pass for this one
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")
    with pytest.raises(SystemExit, match="was not written"):
        RD.ride("demo", str(raw), str(out), ["unity"], runner=quiet_exit, unity_repo=unity, **QUIET)


def test_a_unity_timeout_stops_the_run(tmp_path, unity):
    out = pack(tmp_path)

    def hang(cmd, cwd, env=None, timeout=None):
        raise subprocess.TimeoutExpired(cmd, timeout)
    with pytest.raises(SystemExit, match="unity did not finish in 30 min"):
        RD.ride("demo", str(tmp_path / "raw" / "demo"), str(out), ["unity"], runner=hang, unity_repo=unity, **QUIET)
