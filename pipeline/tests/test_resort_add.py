"""FEAT-224: resort.py add runs resolve, plan, the build_resort.py stages, the headless ride and publish in order,
skips what is done, prints the DATA-022 gate and stops on the first failure. Everything that talks to a host, the
GPU or GitHub is replaced."""
import argparse
import json
import os
import sys
import types

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import resort as R  # noqa: E402

PLANNED = {"slug": "demo", "name": "Demo", "country": "US", "crs": "EPSG:26917", "tier": "gold",
           "openskidata": {"ids": ["a"]}}
REPORT = {"build": "b1", "playable": False, "failing": ["8b"], "lines": [
    {"id": "7", "item": "Trees", "status": "pass", "detail": "ok", "mvp": True},
    {"id": "8b", "item": "Far tree ring", "status": "fail", "detail": "none: set lidar.far", "mvp": True},
    {"id": "17", "item": "Main menu shot", "status": "fail", "detail": "missing", "mvp": False}]}


class World:
    """the fakes: resolve writes a stub, plan writes the planned config, build_resort's build writes a pack"""

    def __init__(self, tmp, monkeypatch, hand=False):
        self.tmp, self.calls = tmp, []
        self.resorts = tmp / "resorts"
        (self.resorts / "demo").mkdir(parents=True)   # FEAT-244: a folder per resort
        self.out = tmp / "packs" / "demo"
        if hand:
            json.dump({"slug": "demo", "name": "Demo", "crs": "EPSG:26913"}, open(self.resorts / "demo" / "demo.json", "w"))
        world = self

        def resolve_and_write(a, hosts, keep_planned=False):
            world.calls.append(("resolve", keep_planned))
            p = world.resorts / "demo" / "demo.json"
            if p.exists() and (json.load(open(p)).get("openskidata") is None) and not a.force:
                return 4, None
            if not (keep_planned and p.exists() and "crs" in json.load(open(p))):
                json.dump({"slug": "demo", "name": "Demo", "openskidata": {"ids": ["a"]}}, open(p, "w"))
            return 0, "demo"

        def cmd_plan(a, hosts):
            world.calls.append(("plan", a.slug))
            json.dump(PLANNED, open(world.resorts / "demo" / "demo.json", "w"))
            (world.resorts / "demo" / "demo-plan.md").write_text("# plan")
            return 0

        def ride(slug, raw, out, engines=("ts",), runner=None, log=print, game_repo=None, unity_repo=None):
            world.calls.append(("ride", slug, tuple(engines)))
            if world.ride_fails:
                raise SystemExit("ride: unity exited 1")
            return {e: "rode" for e in engines}

        monkeypatch.setattr(R, "resolve_and_write", resolve_and_write)
        monkeypatch.setattr(R, "cmd_plan", cmd_plan)
        monkeypatch.setattr(R, "ride", ride)
        monkeypatch.setattr(R, "published", lambda slug, pack, repo_dir=None: world.is_published)
        self.is_published = False
        self.pending = None
        monkeypatch.setattr(R, "publish_pending", lambda slug, build, runner=None: world.pending)
        self.fail_at = None
        self.ride_fails = False

        class Failed(Exception):
            pass

        def build(r, ctx, first, last, dry=False, out=print):
            world.calls.append(("build_resort", first, last))
            if world.fail_at == first:
                raise Failed("raw data incomplete")
            if first == "build":
                os.makedirs(world.out, exist_ok=True)
                json.dump({"build": "b1"}, open(world.out / "meta.json", "w"))
            if first == "report":
                json.dump(REPORT, open(world.out / "report.json", "w"))

        self.br = types.SimpleNamespace(STAGES=["nodes", "manifest", "fetch", "landfire", "grooming", "build", "index",
                                                "report"], Failed=Failed, build=build,
                                        Resort=lambda slug, raw, out: (slug, raw, out),
                                        Context=lambda force, email, interactive: ("ctx", tuple(force)))

    def publish(self, argv):
        self.calls.append(("publish", tuple(argv)))

    def add(self, **kw):
        a = argparse.Namespace(name="Demo", id=None, with_=None, alone=False, slug=None, first=None, last=None,
                               force=False, force_list=[], raw_root=str(self.tmp / "raw"), out=str(self.out),
                               email=None, no_publish=False, ride=False, engine=None, resorts_dir=str(self.resorts))
        for k, v in kw.items():
            setattr(a, k, v)
        return R.cmd_add(a, None, publish=self.publish, br=self.br)


@pytest.fixture
def world(tmp_path, monkeypatch):
    return World(tmp_path, monkeypatch)


def test_add_runs_every_stage_in_order_and_prints_the_gate(world, capsys):
    assert world.add() == 0
    assert world.calls == [("resolve", True), ("plan", "demo"),
                           ("build_resort", "nodes", "grooming"), ("build_resort", "build", "index"),
                           ("build_resort", "report", "report"),
                           ("publish", (str(world.out), "--tier", "gold"))]
    out = capsys.readouterr().out
    assert "Pack report gate: preview, held back by:" in out and "8b Far tree ring: none: set lidar.far" in out
    assert "17 Main menu shot" not in out              # not an MVP line


def test_add_skips_the_ride_unless_asked(world):
    world.add()
    assert "ride" not in [c[0] for c in world.calls]
    world.calls.clear()
    world.add(ride=True)
    assert ("ride", "demo", ("ts",)) in world.calls                 # --ride alone rides the TS game, as before


def test_engine_picks_the_games_and_implies_the_ride(world, capsys):
    world.add(engine=["unity"])
    assert ("ride", "demo", ("unity",)) in world.calls and world.calls[-1][0] == "publish"
    world.calls.clear()
    world.add(ride=True, engine=["ts", "unity", "ts"])
    assert ("ride", "demo", ("ts", "unity")) in world.calls        # in order, once each
    assert "== ride: from the start in ts, unity" in capsys.readouterr().out
    world.calls.clear()
    world.ride_fails = True
    assert world.add(engine=["unity"]) == 1
    assert world.calls[-1][0] == "ride" and "stopped at ride: ride: unity exited 1" in capsys.readouterr().out
    assert R.ENGINES == ["ts", "unity"]                             # the choices: contract/consumers.json


def test_an_open_publish_pr_for_this_build_skips_publish(world, capsys):
    world.pending = "https://github.com/o/r/pull/9"
    world.add()
    assert not any(c[0] == "publish" for c in world.calls)
    assert "publish: skip: https://github.com/o/r/pull/9 is open for this build" in capsys.readouterr().out


def _runner(prs):
    def run(cmd, cwd, env=None):
        assert cmd[:3] == ["gh", "pr", "list"] and "publish" in cmd
        return types.SimpleNamespace(returncode=0, stdout=json.dumps(prs), stderr="")
    return run


def test_publish_pending_matches_branch_and_build():
    prs = [{"url": "u1", "headRefName": "publish/demo-v1", "body": "x\nBuild: b0\n"},
           {"url": "u2", "headRefName": "publish/other-v1", "body": "Build: b1"},
           {"url": "u3", "headRefName": "publish/demo-v2", "body": "Build: b1\n"}]
    assert R.publish_pending("demo", "b1", _runner(prs)) == "u3"
    assert R.publish_pending("demo", "b9", _runner(prs)) is None
    assert R.publish_pending("dem", "b1", _runner(prs)) is None


def test_publish_pending_is_none_when_gh_fails():
    bad = lambda cmd, cwd, env=None: types.SimpleNamespace(returncode=1, stdout="", stderr="no auth")
    assert R.publish_pending("demo", "b1", bad) is None


def test_published_reads_origin_main_and_falls_back_offline(tmp_path):
    pack = tmp_path / "demo"
    pack.mkdir()
    json.dump({"build": "b1"}, open(pack / "meta.json", "w"))
    local = tmp_path / "mp"
    local.mkdir()
    json.dump({"resorts": []}, open(local / "catalog.json", "w"))          # stale checkout
    remote = {"resorts": [{"slug": "demo", "pack": {"build": "b1"}}]}
    seen = []

    def online(cmd, cwd, env=None):
        seen.append(cmd)
        out = json.dumps(remote) if cmd[1] == "show" else ""
        return types.SimpleNamespace(returncode=0, stdout=out, stderr="")

    assert R.published("demo", str(pack), str(local), online)
    assert seen[0][:4] == ["git", "fetch", "origin", "main"] and seen[1] == ["git", "show", "origin/main:catalog.json"]
    offline = lambda cmd, cwd, env=None: types.SimpleNamespace(returncode=128, stdout="", stderr="unreachable")
    assert not R.published("demo", str(pack), str(local), offline)          # the local file is the fallback
    json.dump(remote, open(local / "catalog.json", "w"))
    assert R.published("demo", str(pack), str(local), offline)


def test_a_second_run_skips_the_plan_and_a_published_build(world, capsys):
    world.add()
    world.calls.clear()
    world.is_published = True
    assert world.add() == 0
    assert ("plan", "demo") not in world.calls and not any(c[0] == "publish" for c in world.calls)
    out = capsys.readouterr().out
    assert "plan: skip: planned" in out and "publish: skip: the catalog already has this build" in out
    world.calls.clear()
    world.add(force_list=["plan", "publish"])
    assert ("plan", "demo") in world.calls and any(c[0] == "publish" for c in world.calls)


def test_stop_after_plan_fetches_nothing(world):
    assert world.add(last="plan") == 0
    assert world.calls == [("resolve", True), ("plan", "demo")]


def test_review_plan_stops_after_a_new_plan_only(world, capsys):
    assert world.add(review_plan=True) == 0
    assert [c[0] for c in world.calls] == ["resolve", "plan"]
    assert "then run the same command again" in capsys.readouterr().out
    world.calls.clear()
    assert world.add(review_plan=True) == 0                  # planned now: the run goes on
    assert [c[0] for c in world.calls][-1] == "publish"


def test_a_failed_stage_stops_the_run(world, capsys):
    world.fail_at = "nodes"
    assert world.add() == 1
    assert world.calls[-1] == ("build_resort", "nodes", "grooming")
    assert "stopped at fetch: raw data incomplete" in capsys.readouterr().out


def test_no_publish_and_from(world, capsys):
    world.add(no_publish=True)
    assert not any(c[0] == "publish" for c in world.calls)
    world.calls.clear()
    assert world.add(first="ride", slug="demo") == 0
    assert [c[0] for c in world.calls] == ["publish"]            # --from ride alone does not ride
    assert world.add(first="publish", last="plan") == 2


def test_a_hand_written_config_is_kept_unless_forced(tmp_path, monkeypatch, capsys):
    w = World(tmp_path, monkeypatch, hand=True)
    assert w.add() == 4                                   # resolve refuses to replace it
    assert w.add(first="plan", slug="demo", last="plan") == 0
    assert "skip: demo.json is hand-written" in capsys.readouterr().out
    assert w.add(force=True, force_list=["resolve"], last="plan") == 0
    assert ("plan", "demo") in w.calls


def test_gate_lines_and_published(tmp_path):
    pack = tmp_path / "demo"
    pack.mkdir()
    json.dump(REPORT, open(pack / "report.json", "w"))
    json.dump({"build": "b1"}, open(pack / "meta.json", "w"))
    assert R.gate_lines(str(pack)) == (False, [("8b", "Far tree ring", "none: set lidar.far")])
    repo = tmp_path / "mp"
    repo.mkdir()
    json.dump({"resorts": [{"slug": "demo", "pack": {"build": "b0"}}]}, open(repo / "catalog.json", "w"))
    assert not R.published("demo", str(pack), str(repo))
    json.dump({"resorts": [{"slug": "demo", "pack": {"build": "b1"}}]}, open(repo / "catalog.json", "w"))
    assert R.published("demo", str(pack), str(repo))
    assert not R.published("demo", str(pack), str(tmp_path / "nowhere"))


def test_same_areas():
    old = {"crs": "x", "openskidata": {"ids": ["a", "b"]}, "exclude": [{"name": "Club", "openskidata_id": "c"},
                                                                       {"name": "Drawn", "lonlat": []}]}
    assert R.same_areas(old, {"openskidata": {"ids": ["a", "b"]}, "exclude": [{"name": "Club"}]})
    assert not R.same_areas(old, {"openskidata": {"ids": ["a"]}, "exclude": [{"name": "Club"}]})
    assert not R.same_areas(old, {"openskidata": {"ids": ["a", "b"]}})
    assert not R.same_areas({"openskidata": {"ids": ["a"]}}, {"openskidata": {"ids": ["a"]}})     # not planned


def test_add_after_resolve_finds_the_config_of_the_typed_name(world):
    """FEAT-289: with resolve skipped and no --slug, a name a config holds (an OpenSkiData name whose short slug is
    not the config's) gives that config's slug"""
    json.dump({**PLANNED, "openskidata": {"ids": ["a"], "names": ["Big Hill Resort (North)"]}},
              open(world.resorts / "demo" / "demo.json", "w"))
    world.add(name="Big Hill Resort (North)", first="plan", last="plan")
    assert world.calls == [("plan", "demo")]
