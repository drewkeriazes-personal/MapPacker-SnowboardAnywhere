"""FEAT-272: static checks on the publish workflows' YAML, and the `pure` subcommand the reviewer skip runs. FEAT-266:
the issue forms against the form schema and the build-pack inputs."""
import json
import os
import re
import sys

import pytest

yaml = pytest.importorskip("yaml")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import publish_merge  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")


def load(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return yaml.safe_load(f)


def all_steps(wf):
    return [s for job in wf["jobs"].values() for s in job.get("steps", [])]


def triggers(wf):
    return wf.get("on", wf.get(True))     # YAML 1.1 reads a bare `on` as True


def test_publish_merge_never_checks_out_the_pr():
    wf = load(".github/workflows/publish-merge.yml")
    seen = [s for s in all_steps(wf) if s.get("uses", "").startswith("actions/checkout")]
    assert seen
    for step in seen:
        assert step.get("with", {}).get("ref") == "main"
        assert step["with"].get("fetch-depth") == 0


def test_publish_merge_uses_the_app_token_and_one_at_a_time():
    wf = load(".github/workflows/publish-merge.yml")
    job = wf["jobs"]["publish-merge"]
    assert "concurrency" not in wf                      # per job: a run the job's `if` skips must not queue
    assert job["concurrency"] == {"group": "publish-merge", "cancel-in-progress": False}
    assert any("create-github-app-token" in s.get("uses", "") for s in all_steps(wf))
    assert list(wf["jobs"]) == ["publish-merge"] and wf["jobs"]["publish-merge"].get("name", "publish-merge") == "publish-merge"


def test_publish_merge_triggers_and_branch_gate():
    wf = load(".github/workflows/publish-merge.yml")
    on = triggers(wf)
    assert on["workflow_run"] == {"workflows": ["Checks", "Claude PR review"], "types": ["completed"]}
    assert "pull_request_target" not in on   # BUG-168: blocked by default in public repos; the sweep covers it
    assert "pull_request_target" not in str(wf["jobs"]["publish-merge"]["if"])
    assert "publish/" in str(wf["jobs"]["publish-merge"]["if"])


def test_the_review_workflow_name_is_the_one_publish_merge_waits_on():
    waits_on = triggers(load(".github/workflows/publish-merge.yml"))["workflow_run"]["workflows"]
    assert load(".github/workflows/pr-review.yml")["name"] in waits_on
    assert load(".github/workflows/checks.yml")["name"] == "Checks"


def test_publish_merge_also_runs_on_a_schedule_and_by_hand():
    wf = load(".github/workflows/publish-merge.yml")
    on, job = triggers(wf), wf["jobs"]["publish-merge"]
    assert on["schedule"] == [{"cron": "*/15 * * * *"}] and "workflow_dispatch" in on
    cond = " ".join(str(job["if"]).split())
    assert "github.event_name == 'schedule' && vars.PUBLISH_APP_LOGIN != ''" in cond   # no App yet: no failing run
    assert "github.event_name == 'workflow_dispatch'" in cond
    assert "'sweep'" in job["env"]["ACTION"] and "schedule" in job["env"]["ACTION"]
    tool = next(s for s in all_steps(wf) if "publish_merge.py" in s.get("run", ""))
    assert "publish_merge.py sweep" in tool["run"] and 'publish_merge.py "$ACTION" "$PR_NUMBER"' in tool["run"]


def test_publish_merge_narrows_the_app_token():
    wf = load(".github/workflows/publish-merge.yml")
    app = next(s for s in all_steps(wf) if "create-github-app-token" in s.get("uses", ""))
    perms = {k: v for k, v in app["with"].items() if k.startswith("permission-")}
    assert perms == {"permission-contents": "write", "permission-pull-requests": "write",
                     "permission-issues": "read", "permission-actions": "read", "permission-checks": "read"}


def test_publish_merge_runs_no_pr_code_and_keeps_the_token_for_the_tool():
    wf = load(".github/workflows/publish-merge.yml")
    steps = all_steps(wf)
    tool = next(s for s in steps if "publish_merge.py" in s.get("run", ""))
    assert tool["env"]["GH_TOKEN"] == "${{ steps.app.outputs.token }}"
    for s in steps:
        assert "pr checkout" not in s.get("run", "") and "pull/" not in s.get("run", "")
        if s.get("uses", "").startswith("actions/checkout"):
            assert "repository" not in s.get("with", {})
    names = [s.get("uses", "") + s.get("run", "") for s in steps]
    pip = next(i for i, n in enumerate(names) if "pip install" in n)
    checkout = next(i for i, n in enumerate(names) if n.startswith("actions/checkout"))
    assert pip < checkout                                # nothing installs while the App token is persisted


def test_publish_merge_hands_the_tool_its_env():
    wf = load(".github/workflows/publish-merge.yml")
    text = open(os.path.join(ROOT, ".github/workflows/publish-merge.yml"), encoding="utf-8").read()
    for name in ("GH_TOKEN", "GITHUB_REPOSITORY", "PUBLISH_APP_LOGIN", "PUBLISH_APP_ID", "PUBLISH_APP_KEY"):
        assert name in text
    assert any("publish_merge.py" in s.get("run", "") for s in all_steps(wf))


def test_accept_change_runs_mains_script_on_the_workflow_token_only():
    """FEAT-698: it can re-run and start workflows, so no secret, no PR code and no pull_request_target"""
    path = ".github/workflows/accept-change.yml"
    wf = load(path)
    (name, job), = wf["jobs"].items()
    assert name in publish_merge.SELF_JOBS and "name" not in job          # its check run sits on the PR's head
    assert job["permissions"] == {"actions": "write", "checks": "read", "contents": "read", "pull-requests": "read"}
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        assert "secrets." not in f.read()
    checkout, = [s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout")]
    assert checkout["with"] == {"ref": "main", "persist-credentials": False}
    runs = [s["run"] for s in job["steps"] if "run" in s]
    assert runs == ["pip install numpy pillow", "python pipeline/publish_merge.py accept"]
    assert job["concurrency"] == {"group": "accept-change", "cancel-in-progress": False}
    assert job["timeout-minutes"] * 60 > publish_merge.POLLS * publish_merge.POLL_S


def test_accept_change_starts_on_the_label_a_failed_publish_check_and_the_schedule():
    wf = load(".github/workflows/accept-change.yml")
    on, cond = triggers(wf), " ".join(str(wf["jobs"]["accept-change"]["if"]).split())
    assert set(on) == {"pull_request", "workflow_run", "schedule", "workflow_dispatch"}
    assert on["pull_request"] == {"types": ["labeled"], "paths": ["catalog.json"]}
    assert on["workflow_run"] == {"workflows": ["Checks"], "types": ["completed"]}     # not Publish merge: a loop
    assert f"github.event.label.name == '{publish_merge.big_change.ACCEPT}'" in cond
    assert "head.repo.full_name == github.repository" in cond and "startsWith(github.head_ref, 'publish/')" in cond
    merge = load(f".github/workflows/{publish_merge.MERGE_WORKFLOW}")
    assert "workflow_dispatch" in triggers(merge)


def test_publish_nudge_starts_publish_merge_on_the_automerge_label_and_on_close():
    """BUG-336: GitHub runs Publish merge's schedule hours late. The job only starts main's Publish merge: no secret,
    no checkout, no pull_request_target"""
    path = ".github/workflows/publish-nudge.yml"
    wf = load(path)
    assert triggers(wf) == {"pull_request": {"types": ["labeled", "closed"], "paths": ["catalog.json"]}}
    (name, job), = wf["jobs"].items()
    assert name in publish_merge.SELF_JOBS and "name" not in job          # its check run sits on the PR's head
    assert " ".join(job["if"].split()) == (
        "(github.event.action == 'closed' || github.event.label.name == 'automerge') && "
        "startsWith(github.head_ref, 'publish/') && "
        "github.event.pull_request.head.repo.full_name == github.repository")
    assert wf["permissions"] == {} and job["permissions"] == {"actions": "write"}
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        assert "secrets." not in f.read()
    step, = job["steps"]
    assert step["env"] == {"GH_TOKEN": "${{ github.token }}"}
    assert step["run"] == (f"gh workflow run {publish_merge.MERGE_WORKFLOW} --ref main "      # main: the environment's
                           '--repo "$GITHUB_REPOSITORY"')                                      # rule; no checkout: --repo


def test_review_runs_on_a_publish_pr_with_code():
    assert publish_merge.files_ok(["catalog.json", "pipeline/x.py"], "a") is False   # pure -> false -> review runs
    wf = load(".github/workflows/pr-review.yml")
    assert any("publish_merge.py pure" in s.get("run", "") for s in all_steps(wf))


def test_a_manual_review_run_is_never_skipped():
    wf = load(".github/workflows/pr-review.yml")
    step = next(s for s in all_steps(wf) if "publish_merge.py pure" in s.get("run", ""))
    assert step["env"]["EVENT"] == "${{ github.event_name }}"
    assert "workflow_dispatch" in step["run"] and step["run"].index("workflow_dispatch") < step["run"].index("publish_merge.py")


def test_review_steps_after_the_pure_check_are_skipped_when_true():
    wf = load(".github/workflows/pr-review.yml")
    steps = all_steps(wf)
    i = next(i for i, s in enumerate(steps) if "publish_merge.py pure" in s.get("run", ""))
    pure_id = steps[i]["id"]
    for s in steps[i + 1:]:
        assert f"steps.{pure_id}.outputs.pure != 'true'" in str(s.get("if", "")), s
    co = steps[i - 1] if "checkout" in steps[i - 1].get("uses", "") else None
    assert co and co["with"]["ref"] == "main"
    label = next(m[1] for s in steps if (m := re.search(r"labels\[\]=([\w-]+)", s.get("run", ""))))
    assert f"'{label}'" in str(wf["jobs"]["review"]["if"])      # FEAT-823: the skip names the label this file adds


def fake_pr(monkeypatch, *, labels=("publish",), branch="publish/a-v1", files=("catalog.json",), changed=None, fail=False,
            fork=False, base="main", renamed=None):
    pr = {"labels": [{"name": n} for n in labels], "base": {"ref": base},
          "head": {"ref": branch, "repo": {"full_name": "x/fork" if fork else "o/r"}},
          "changed_files": len(files) if changed is None else changed}

    def api(path):
        if fail:
            raise SystemExit("gh failed")
        return pr
    monkeypatch.setattr(publish_merge, "api", api)
    listed = [{"filename": f, **({"previous_filename": renamed} if renamed and f == files[0] else {})} for f in files]
    monkeypatch.setattr(publish_merge, "api_pages", lambda path, key=None: listed)
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")


@pytest.mark.parametrize("kw, want", [
    ({}, "true"),
    ({"files": ("catalog.json", "reports/a.md", "resorts/a/a.json")}, "true"),
    ({"files": ("catalog.json", "pipeline/x.py")}, "false"),
    ({"labels": ()}, "false"),
    ({"branch": "feature/x"}, "false"),
    ({"branch": "publish/b-v1", "files": ("reports/a.md",)}, "false"),
    ({"changed": 9}, "false"),
    ({"fail": True}, "false"),
    ({"fork": True}, "false"),
    ({"base": "dev"}, "false"),
    ({"files": ("resorts/a/x.py",), "renamed": "pipeline/x.py"}, "false"),
])
def test_pure_prints_true_only_for_a_publish_pr_changing_only_its_files(monkeypatch, capsys, kw, want):
    fake_pr(monkeypatch, **kw)
    assert publish_merge.main(["pure", "7"]) == 0
    assert capsys.readouterr().out.strip().splitlines()[-1] == want


# ------------------------------------------------------------------------------------------------ build-pack (FEAT-245)

BUILD = ".github/workflows/build-pack.yml"


def test_build_pack_never_interpolates_an_input_or_a_secret_into_a_shell_line():
    for step in all_steps(load(BUILD)):
        run = step.get("run", "")
        assert "${{" not in run, f"step {step.get('name') or run[:40]!r} puts an expression in its shell line"


def test_build_pack_inputs_reach_the_steps_as_env():
    wf = load(BUILD)
    assert set(triggers(wf)["workflow_dispatch"]["inputs"]) == {"rebuild", "slug", "name", "osm_id", "requested_by",
                                                                "build_on", "refresh_run", "fresh_data", "host_after"}
    assert wf["env"] == {"SLUG": "${{ inputs.slug }}", "REBUILD": "${{ inputs.rebuild }}", "NAME": "${{ inputs.name }}",
                         "OSM_ID": "${{ inputs.osm_id }}", "REQUESTED_BY": "${{ inputs.requested_by }}",
                         "BUILD_ON": "${{ inputs.build_on }}", "REFRESH_RUN": "${{ inputs.refresh_run }}",
                         "FRESH_DATA": "${{ inputs.fresh_data }}", "HOST_AFTER": "${{ inputs.host_after }}"}


def test_build_pack_rebuild_list_names_only_packs_that_can_be_rebuilt():
    """FEAT-297: a choice list, the new-resort entry first, then packs with a config that is not a relocate source.
    Only this direction is checked: a publish PR adds a resort to the catalog but can't edit the workflow (the App
    has no Workflows permission), so a new resort waits for rebuild_choices.py --write"""
    sys.path.insert(0, os.path.join(ROOT, "tools", "ci"))
    import rebuild_choices as rc
    inp = triggers(load(BUILD))["workflow_dispatch"]["inputs"]["rebuild"]
    assert inp["type"] == "choice" and inp["required"] is False and inp["default"] == rc.NEW
    assert inp["options"][0] == rc.NEW and len(inp["options"]) > 1
    assert inp["options"] == rc.read_list(open(os.path.join(ROOT, BUILD), encoding="utf-8").read())
    for slug in inp["options"][1:]:
        assert rc.rebuildable(slug, os.path.join(ROOT, "resorts")), f"{slug} is on the rebuild list but can't be rebuilt"
    assert inp["options"][1:] == sorted(inp["options"][1:])
    assert triggers(load(BUILD))["workflow_dispatch"]["inputs"]["slug"]["required"] is False
    assert load(BUILD)["run-name"] == "Build pack ${{ inputs.slug || inputs.rebuild }}"   # the game reads the slug off it


def test_the_rebuild_list_check_runs_everywhere_and_only_warns_on_a_publish_pr():
    """BUG-166: main and every PR fail on a stale rebuild list, but a publish PR passes (with a warning) so
    publish-merge still merges a new resort, whose PR can't change the workflow"""
    wf = load(".github/workflows/checks.yml")
    job = wf["jobs"]["rebuild-list"]
    assert "if" not in job and "needs" not in job
    (step,) = [s for s in job["steps"] if "rebuild_choices.py" in s.get("run", "")]
    run = step["run"]
    assert "${{" not in run and step["env"]["HEAD_REF"] == "${{ github.head_ref }}"
    assert "--write" not in run.splitlines()[0] and "publish/*)" in run and "::warning::" in run
    assert run.strip().endswith("exit 1")


def test_rebuild_choices_writes_the_list_in_place():
    sys.path.insert(0, os.path.join(ROOT, "tools", "ci"))
    import rebuild_choices as rc
    text = "a:\n  options:\n    " + rc.MARKER + "\n    - '" + rc.NEW + "'\n    - old\n  next: 1\n"
    out = rc.write_list(text, [rc.NEW, "bigsky", "vail"])
    assert rc.read_list(out) == [rc.NEW, "bigsky", "vail"] and out.endswith("    - vail\n  next: 1\n")
    assert rc.write_list(out, [rc.NEW, "bigsky", "vail"]) == out


def test_build_pack_queues_then_probes_then_builds_on_hosted_runners():
    wf = load(BUILD)
    jobs = wf["jobs"]
    assert list(jobs) == ["queue", "probe", "build", "outcome"]
    assert jobs["probe"]["needs"] == "queue" and jobs["build"]["needs"] == "probe"
    # FEAT-314: every attempt is judged and logged, and that job never turns the run red
    assert jobs["outcome"]["needs"] == ["queue", "probe", "build"] and jobs["outcome"]["if"] == "always()"
    (rec,) = [s for s in jobs["outcome"]["steps"] if "build_failures.py" in s.get("run", "")]
    assert rec["continue-on-error"] is True and rec["run"].strip().endswith("build_failures.py record")
    assert all(j["runs-on"] == "ubuntu-latest" for n, j in jobs.items() if n != "build")   # build: FEAT-344, below
    assert "concurrency" not in wf and not any("concurrency" in j for j in jobs.values())   # wait_turn.py queues
    assert any("wait_turn.py" in s.get("run", "") for s in jobs["queue"]["steps"])
    assert any("probe_hosts.py" in s.get("run", "") for s in jobs["probe"]["steps"])


def test_build_pack_takes_drews_pc_only_for_a_dispatch_on_main():
    """FEAT-344: the repo is public, so the self-hosted runner must never run PR code. build_on: pc reaches it only
    through the probe job's where step (build_pack_ci.where: workflow_dispatch, main, a maintainer) and the build
    job's own `if:`; the cloud keeps the free runner. The job stays `build` (the game's progress reads it)."""
    wf = load(BUILD)
    inp = triggers(wf)["workflow_dispatch"]["inputs"]["build_on"]
    assert inp["type"] == "choice" and inp["default"] == "cloud" and inp["options"] == ["cloud", "pc"]
    assert set(triggers(wf)) == {"workflow_dispatch"}
    probe, build = wf["jobs"]["probe"], wf["jobs"]["build"]
    (step,) = [s for s in probe["steps"] if s.get("id") == "where"]
    assert step["run"].strip() == "python tools/ci/build_pack_ci.py where"
    assert probe["outputs"]["runner"] == "${{ steps.where.outputs.runner }}"
    cond = " ".join(build["if"].split())
    assert cond == ("needs.probe.outputs.runner == 'cloud' || (needs.probe.outputs.runner == 'pc' && "
                    "github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main')")
    assert build["runs-on"] == ("${{ needs.probe.outputs.runner == 'pc' && "
                                "fromJSON('[\"self-hosted\", \"windows\", \"sba-pc\"]') || 'ubuntu-latest' }}")
    pc = [s.get("name") or s.get("uses") for s in build["steps"] if s.get("if", "").endswith("runner.os == 'Windows'")]
    assert "pc setup" in pc and "game" in pc
    game = next(s for s in build["steps"] if s.get("with", {}).get("path") == "sba-game")
    assert game["with"]["repository"] == "drewkeriazes-personal/SnowboardAnywhere" and game["with"]["ref"] == "main"
    names = [s.get("name") for s in build["steps"]]
    # the menu picture's Unity checkout: main, outside the job's folder (its Library lives on), never a failed build
    unity = build["steps"][names.index("unity game")]
    assert unity["continue-on-error"] is True and unity["if"] == "runner.os == 'Windows'"
    assert 'dir="$RUNNER_WORKSPACE/sba-unity"' in unity["run"] and "fetch -q --depth 1 origin main" in unity["run"]
    assert "drewkeriazes-personal/SnowboardAnywhere_Unity" in unity["run"] and "SBA_UNITY_REPO=" in unity["run"]
    assert names.index("unity game") < names.index("build")
    assert names.index("pc setup") < names.index("inputs")      # its summary line goes above the stage table


def test_build_pack_runs_main_without_kept_credentials():
    for step in all_steps(load(BUILD)):
        if step.get("uses", "").startswith("actions/checkout"):
            assert step["with"]["ref"] == "main" and step["with"]["persist-credentials"] is False


def test_build_pack_names_a_step_per_stage_in_order():
    names = [s.get("name") for s in load(BUILD)["jobs"]["build"]["steps"]]
    stages = ["inputs", "resolve", "fetch", "build", "report", "publish"]
    assert [n for n in names if n in stages] == stages
    for s in load(BUILD)["jobs"]["build"]["steps"]:
        if s.get("name") in stages:
            assert s["run"].strip().splitlines()[-1] == f"python tools/ci/build_pack_ci.py {s['name']}"


def test_build_pack_gives_the_secrets_only_to_the_steps_that_need_them():
    steps = load(BUILD)["jobs"]["build"]["steps"]
    holders = {s.get("name") or s.get("id"): s for s in steps if "secrets." in str(s) or "steps.app" in str(s)}
    assert set(holders) == {"fetch", "the App is set up", "app", "publish", "restore_token", "save_token",
                            "mirror_token"}
    assert holders["fetch"]["env"] == {"LANDFIRE_EMAIL": "${{ secrets.LANDFIRE_EMAIL }}"}
    names = [s.get("name") or s.get("id") for s in steps]
    # each token is minted right before the one step that holds it (it lasts an hour), and no other step sees it
    for token, user in (("app", "publish"), ("restore_token", "restore"), ("save_token", "save"),
                        ("mirror_token", "eth mirror")):
        assert names.index(token) == names.index(user) - 1
        assert [n for n, s in zip(names, steps) if f"steps.{token}." in str(s)] == [user]
        assert steps[names.index(user)]["env"]["GH_TOKEN"] == f"${{{{ steps.{token}.outputs.token }}}}"


def workflow_files():
    names = sorted(os.listdir(os.path.join(ROOT, ".github", "workflows")))
    return [f".github/workflows/{n}" for n in names if n.endswith((".yml", ".yaml"))]


PUBLISH_SECRETS = ("PUBLISH_APP_ID", "PUBLISH_APP_KEY", "LANDFIRE_EMAIL")
PUBLISH_JOBS = {(BUILD, "probe"), (BUILD, "build"), (".github/workflows/publish-merge.yml", "publish-merge")}


def test_only_the_publish_jobs_read_the_publish_secrets_and_they_name_the_main_only_environment():
    """BUG-113: the App's secrets and the LANDFIRE email are environment secrets of `publish` (deployment branches
    main only), so a branch's copy of a workflow can't read them. Every job that names one of them must name that
    environment, without a deployment record (publish-merge runs many times a day), and no other job may name them:
    a new job reading them would get nothing, or, while repository copies still exist, read them from any branch."""
    seen = set()
    for path in workflow_files():
        wf = load(path)
        assert not any(k in str({k: v for k, v in wf.items() if k != "jobs"}) for k in PUBLISH_SECRETS), path
        for job_id, job in wf["jobs"].items():
            if not any(f"secrets.{k}" in str(job) for k in PUBLISH_SECRETS):
                assert job.get("secrets") != "inherit", (path, job_id)     # a reusable workflow handed them all
                continue
            seen.add((path, job_id))
            assert job.get("environment") == {"name": "publish", "deployment": False}, (path, job_id)
    assert seen == PUBLISH_JOBS


def test_build_pack_narrows_the_app_tokens():
    tokens = {s["id"]: s for s in all_steps(load(BUILD)) if "create-github-app-token" in s.get("uses", "")}
    perms = {i: {k for k in s["with"] if k.startswith("permission-")} for i, s in tokens.items()}
    assert perms == {"app": {"permission-contents", "permission-pull-requests"},
                     "restore_token": {"permission-contents"}, "save_token": {"permission-contents"},   # FEAT-346
                     "cache_token": {"permission-contents"},                                              # FEAT-347
                     "mirror_token": {"permission-contents"}}                                             # FEAT-708


def test_the_probe_reads_the_raw_cache_with_its_own_token_and_never_fails_on_it():
    """FEAT-347: the probe job mints the App token just before the one step that reads cache.json, and that step
    writes the file probe_hosts.py reads; the pip install, the token and the check carry on when they fail, so the
    probe is then as before"""
    steps = load(BUILD)["jobs"]["probe"]["steps"]
    names = [s.get("name") or s.get("id") or s.get("run") or s.get("uses") for s in steps]
    holders = [n for n, s in zip(names, steps) if "secrets." in str(s)]
    assert holders == ["cache_token"]
    assert names.index("cache_token") == names.index("raw cache") - 1 < names.index("data hosts") - 1
    assert [n for n, s in zip(names, steps) if "steps.cache_token." in str(s)] == ["raw cache"]
    check, probe = steps[names.index("raw cache")], steps[names.index("data hosts")]
    assert check["env"]["GH_TOKEN"] == "${{ steps.cache_token.outputs.token }}"
    out = '"$RUNNER_TEMP/raw-cache-covers.json"'
    assert check["run"].strip() == f"python tools/ci/raw_cache.py covered --out {out}"
    assert probe["run"].strip().endswith(f"--raw-cache {out}")
    pip = next(s for s in steps if "pip install" in s.get("run", ""))
    for s in (pip, steps[names.index("cache_token")], check):
        assert s["continue-on-error"] is True
    assert "continue-on-error" not in probe


def test_the_raw_cache_runs_on_the_free_runner_around_the_fetch_and_never_fails_the_build():
    """FEAT-346: Drew's PC keeps its raw data; raw_cache.py itself never exits non-zero, and a missing App only
    means a miss (the token steps carry on)"""
    steps = load(BUILD)["jobs"]["build"]["steps"]
    names = [s.get("name") or s.get("id") for s in steps]
    assert names.index("resolve") < names.index("restore") < names.index("fetch") < names.index("save") < names.index("build")
    for n in ("restore_token", "restore"):
        assert steps[names.index(n)]["if"] == "runner.os == 'Linux'"
    for n in ("save_token", "save"):      # FEAT-349: after a failed fetch too, never after a cancel or a fetch not run
        assert steps[names.index(n)]["if"] == ("runner.os == 'Linux' && !cancelled() && "
                                               "contains(fromJSON('[\"success\", \"failure\"]'), steps.fetch.outcome)")
    assert steps[names.index("fetch")].get("id") == "fetch"
    for n in ("restore_token", "save_token"):
        assert steps[names.index(n)]["continue-on-error"] is True


def test_the_eth_mirror_step_runs_on_both_runners_after_the_fetch_and_never_fails_the_build():
    """FEAT-708: after a failed fetch too (its whole tiles are good), never after a cancel or a fetch not run"""
    steps = load(BUILD)["jobs"]["build"]["steps"]
    names = [s.get("name") or s.get("id") for s in steps]
    assert names.index("save") < names.index("mirror_token") < names.index("eth mirror") < names.index("build")
    for n in ("mirror_token", "eth mirror"):
        step = steps[names.index(n)]
        assert step["if"] == "!cancelled() && contains(fromJSON('[\"success\", \"failure\"]'), steps.fetch.outcome)"
        assert step["continue-on-error"] is True
    assert step["run"] == "python tools/ci/eth_mirror.py upload" and step["timeout-minutes"] <= 60   # the token's hour


def test_build_pack_retry_reruns_a_run_from_env_only():
    """FEAT-314: the retry workflow is a workflow_dispatch (the one event the workflow token may start), its inputs
    reach the step as env, and it re-runs runs and pushes only the metrics row of a re-run that did not start"""
    wf = load(".github/workflows/build-pack-retry.yml")
    assert set(triggers(wf)["workflow_dispatch"]["inputs"]) == {"run_id", "attempt", "wait"}
    assert wf["permissions"] == {"actions": "write", "contents": "write"}
    for step in all_steps(wf):
        assert "${{" not in step.get("run", "")
        if step.get("uses", "").startswith("actions/checkout"):
            assert step["with"]["ref"] == "main" and step["with"]["persist-credentials"] is False
    (run,) = [s for s in all_steps(wf) if "run" in s]
    assert run["env"]["RETRY_RUN_ID"] == "${{ inputs.run_id }}" and run["env"]["GH_TOKEN"] == "${{ github.token }}"
    assert run["env"]["RETRY_WAIT"] == "${{ inputs.wait }}"     # FEAT-703
    assert wf["jobs"]["retry"]["timeout-minutes"] >= 20 + 2 * 15 + 5
    assert run["run"].split("\n")[:2] == ["gh auth setup-git", "python tools/ci/build_failures.py retry"]


def test_build_pack_queues_with_the_build_slots_variable():
    """FEAT-342: both queue checks read the repo variable BUILD_SLOTS (wait_turn.py: unset or empty is 1); FEAT-703:
    the probe's first step waits for the data-host lane, and the build job's check waits for both before the fetch,
    so a re-run of either waits its lane again"""
    wf = load(BUILD)
    def waits(job):
        return [s for s in wf["jobs"][job]["steps"] if "wait_turn.py" in s.get("run", "")]
    (queue,), (still,) = waits("queue"), waits("build")
    for s in (queue, still):
        assert s["env"]["BUILD_SLOTS"] == "${{ vars.BUILD_SLOTS }}"
    assert queue["run"] == "python tools/ci/wait_turn.py"
    assert still["run"] == "python tools/ci/wait_turn.py --wait both"
    names = [s.get("name") for s in wf["jobs"]["build"]["steps"]]
    assert names.index("still my turn") < names.index("fetch")
    probe = wf["jobs"]["probe"]
    (lane,) = waits("probe")
    assert lane["run"].startswith("python tools/ci/wait_turn.py --wait lane") and lane["env"] == {"GH_TOKEN": "${{ github.token }}"}
    steps = probe["steps"]
    assert steps.index(lane) == min(i for i, s in enumerate(steps) if "run" in s), "before any other step runs"
    assert probe["permissions"]["actions"] == "read"
    assert probe["timeout-minutes"] > 120


# ------------------------------------------------------------------------------------------------ refresh-packs (FEAT-342)

REFRESH = ".github/workflows/refresh-packs.yml"


def test_refresh_packs_takes_a_mode_and_packs_through_env_only():
    wf = load(REFRESH)
    mode = triggers(wf)["workflow_dispatch"]["inputs"]["mode"]
    packs = triggers(wf)["workflow_dispatch"]["inputs"]["packs"]
    assert set(triggers(wf)) == {"workflow_dispatch"}, "by hand only: on every merge it would pile up builds"
    assert mode["type"] == "choice" and mode["default"] == "needs updating"
    sys.path.insert(0, os.path.join(ROOT, "tools", "ci"))
    import refresh_packs
    assert tuple(mode["options"]) == refresh_packs.MODES
    assert packs["type"] == "choice" and packs["default"] == "every pack"
    assert packs["options"] == list(refresh_packs.PACKS), "FEAT-780"
    assert wf["env"] == {"MODE": "${{ inputs.mode }}", "PACKS": "${{ inputs.packs }}"}
    for step in all_steps(wf):
        assert "${{" not in step.get("run", ""), step


def test_refresh_packs_runs_main_and_may_only_start_runs():
    wf = load(REFRESH)
    assert wf["permissions"] == {"contents": "read"}
    assert set(wf["jobs"]) == {"refresh", "pc"}
    job = wf["jobs"]["refresh"]
    assert job["permissions"] == {"actions": "write", "contents": "read"}
    assert job["if"] == "github.ref == 'refs/heads/main'"
    assert job["runs-on"] == "ubuntu-latest"
    assert "environment" not in job
    for step in all_steps(wf):
        if step.get("uses", "").startswith("actions/checkout"):
            assert step["with"]["ref"] == "main" and step["with"]["persist-credentials"] is False
    (tool,) = [s for s in job["steps"] if "refresh_packs.py" in s.get("run", "")]
    assert tool["env"] == {"GH_TOKEN": "${{ github.token }}", "HOST_SLOTS": "${{ vars.HOST_SLOTS }}"}


def test_refresh_packs_uses_the_pc_token_in_one_step_on_main():
    """the PC runner takes only a maintainer's dispatch: Drew's token starts the PC builds, in one step of one job,
    an environment secret of `publish` (main only), and nothing else in the file names a secret"""
    wf = load(REFRESH)
    pc = wf["jobs"]["pc"]
    assert pc["needs"] == "refresh" and "github.ref == 'refs/heads/main'" in pc["if"]
    assert pc["environment"] == {"name": "publish", "deployment": False}
    assert pc["permissions"] == {"contents": "read"}, "the token dispatches; the job's own token only reads"
    named = [s for s in all_steps(wf) if "secrets." in json.dumps(s)]
    assert len(named) == 1 and named[0] in pc["steps"]
    assert named[0]["env"] == {"GH_TOKEN": "${{ secrets.PC_DISPATCH_TOKEN }}", "PC_SLUGS": "${{ needs.refresh.outputs.pc }}",
                               "PC_AFTER": "${{ needs.refresh.outputs.after }}", "HOST_SLOTS": "${{ vars.HOST_SLOTS }}"}
    assert named[0]["run"].startswith("python tools/ci/refresh_packs.py --start-pc")
    text = open(os.path.join(ROOT, REFRESH), encoding="utf-8").read()
    assert text.count("secrets.") == 1
    assert wf["jobs"]["refresh"]["outputs"] == {"pc": "${{ steps.pick.outputs.pc }}",
                                                "after": "${{ steps.pick.outputs.after }}"}


def test_refresh_packs_starts_build_pack_with_inputs_it_has():
    sys.path.insert(0, os.path.join(ROOT, "tools", "ci"))
    import build_pack_ci
    import refresh_packs
    inputs = triggers(load(BUILD))["workflow_dispatch"]["inputs"]
    assert refresh_packs.WORKFLOW == os.path.basename(BUILD)
    assert {"slug", "requested_by", "refresh_run", "build_on", "host_after"} <= set(inputs)
    assert "pc" in inputs["build_on"]["options"]
    assert build_pack_ci.REQUESTED_BY_RE.fullmatch(refresh_packs.REQUESTED_BY)
    sys.path.insert(0, os.path.join(ROOT, "pipeline"))
    import publish_merge as pm
    assert pm.REFRESH_WORKFLOW == REFRESH


# ------------------------------------------------------------------------------------------------ issue forms (FEAT-266)

FORMS = [".github/ISSUE_TEMPLATE/resort-request.yml", ".github/ISSUE_TEMPLATE/pack-bug.yml"]
ELEMENT_KEYS = {"markdown": {"value"}, "input": {"label", "description", "placeholder", "value"},
                "textarea": {"label", "description", "placeholder", "value", "render"},
                "dropdown": {"label", "description", "multiple", "options", "default"},
                "checkboxes": {"label", "description", "options"}, "upload": {"label", "description"}}


@pytest.mark.parametrize("path", FORMS)
def test_issue_forms_follow_the_form_schema(path):
    form = load(path)
    assert {"name", "description", "body"} <= set(form) <= {"name", "description", "body", "title", "labels",
                                                           "assignees", "projects", "type"}
    ids = []
    for el in form["body"]:
        assert set(el["attributes"]) <= ELEMENT_KEYS[el["type"]], el
        if el["type"] == "markdown":
            assert "id" not in el and el["attributes"]["value"]
        else:
            assert el["attributes"]["label"] and re.fullmatch(r"[A-Za-z0-9_-]+", el["id"])
            ids.append(el["id"])
    assert len(ids) == len(set(ids))
    names = [load(p)["name"] for p in FORMS]
    assert len(names) == len(set(names))


def form_fields(path):
    return {el["id"]: el for el in load(path)["body"] if "id" in el}


def test_a_resort_request_asks_for_every_build_pack_input_in_its_shape():
    sys.path.insert(0, os.path.join(ROOT, "tools", "ci"))
    import build_pack_ci as ci
    fields = form_fields(FORMS[0])
    inputs = set(triggers(load(BUILD))["workflow_dispatch"]["inputs"])
    assert {"name", "osm_id", "slug"} <= set(fields) and {"name", "osm_id", "slug"} <= inputs
    assert fields["name"]["validations"]["required"] and fields["osm_id"]["validations"]["required"]
    assert ci.SLUG_RE.fullmatch(fields["slug"]["attributes"]["placeholder"])
    assert ci.OSM_RE.fullmatch(fields["osm_id"]["attributes"]["placeholder"])
    assert len(fields["name"]["attributes"]["placeholder"]) <= ci.MAX_NAME
    assert "type: resort-request" in load(FORMS[0])["labels"]


def test_a_pack_bug_asks_for_the_release_tag_and_points_gameplay_at_the_game():
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*/v[1-9][0-9]*", form_fields(FORMS[1])["version"]["attributes"]["placeholder"])
    links = load(".github/ISSUE_TEMPLATE/config.yml")["contact_links"]
    assert any(link["url"].startswith("https://github.com/drewkeriazes-personal/SnowboardAnywhere/") for link in links)


def test_the_build_job_runs_python_in_utf8_mode():
    """BUG-172: on the Windows runner a pipe is cp1252, and the game's vite build prints a check mark"""
    assert load(BUILD)["jobs"]["build"]["env"]["PYTHONUTF8"] == "1"


# The first major of each action whose action.yml runs on node24; GitHub warns on every run of an older one
# and will stop running node20 actions. A SHA pin carries its version in the trailing comment. An action not listed
# fails until its action.yml is checked and it is added.
NODE24_FLOOR = {"actions/checkout": 5, "actions/setup-python": 6, "actions/setup-node": 5, "actions/setup-dotnet": 5,
                "actions/cache": 5, "actions/upload-artifact": 6, "actions/download-artifact": 7,
                "actions/create-github-app-token": 3, "actions/add-to-project": 2, "dorny/paths-filter": 4,
                "anthropics/claude-code-action": 1}     # composite; its one inner action (setup-bun v2.2.0) is node24


def test_every_action_is_on_a_node24_major():
    old = []
    for path in workflow_files():
        with open(os.path.join(ROOT, path), encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                m = re.match(r"\s*(?:-\s*)?uses:\s*([\w.-]+/[\w.-]+)(?:/[\w./-]+)?@(\S+)(?:\s*#\s*(\S+))?", line)
                if not m:
                    continue
                major = re.match(r"v(\d+)", m[3] or m[2])
                if not major or int(major[1]) < NODE24_FLOOR.get(m[1], 10**6):
                    old.append(f"{os.path.basename(path)}:{n}: {line.strip()}")
    assert not old


def test_app_tokens_name_the_app_by_client_id():
    """create-github-app-token v3 marks `app-id` deprecated (a warning on every run); `client-id` takes the App ID too"""
    steps = [s for p in workflow_files() for s in all_steps(load(p)) if "create-github-app-token" in s.get("uses", "")]
    assert len(steps) == 7
    assert all("client-id" in s["with"] and "app-id" not in s["with"] for s in steps)
