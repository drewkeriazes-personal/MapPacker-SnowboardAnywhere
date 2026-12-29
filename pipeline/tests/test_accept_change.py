"""FEAT-698: `publish_merge.py accept` re-runs publish-check after a maintainer's accept-change label. Every gh call is
faked, no network (its own file: test_publish_merge.py would pass 1,000 lines)."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import publish_merge  # noqa: E402
from test_publish_merge import APP, REPO, fake_gh, labeled, listed_pr, merged  # noqa: E402

T_START, T_ACCEPT = "2026-11-12T10:00:00Z", "2026-11-12T12:00:00Z"
START_MERGE = ["gh", "workflow", "run", "publish-merge.yml", "--ref", "main", "--repo", REPO]


def big_check(run_id=50, **over):
    """publish-check's check run on h1, failed on a big change"""
    return {"id": run_id * 10, "name": "publish-check", "status": "completed", "conclusion": "failure",
            "started_at": T_START, "details_url": f"https://github.com/{REPO}/actions/runs/{run_id}/job/{run_id * 10}",
            **over}


class AcceptGitHub:
    """the calls `accept` makes: PRs {number: labels}, `checks` on every head, Checks runs {id: status, run_attempt};
    a re-run starts a new attempt that ends at the next sleep but one (the poll first sees the old attempt)"""

    def __init__(self, **over):
        self.prs = [listed_pr(7, labels=("publish", "automerge", "accept-change"))]
        self.checks = [big_check()]
        self.timeline = [labeled("accept-change", "drewkeriazes", T_ACCEPT)]
        self.annotations = [{"title": "", "message": "Process completed with exit code 1."},
                            {"title": "Big change", "message": "a: big change since v1 (Trees)"}]
        self.runs = {50: {"status": "completed", "conclusion": "failure", "run_attempt": 1}}
        self.head, self.fail, self.finishes, self.clicked = "h1", [], True, False
        self.calls, self.sleeps, self.pending = [], 0, []
        self.__dict__.update(over)
        for p in self.prs:
            p["head"]["sha"] = "h1"

    def sleep(self, s):
        self.sleeps += 1
        if self.sleeps == 1:
            for i in self.pending:
                self.runs[i] = {"status": "in_progress", "conclusion": None, "run_attempt": self.runs[i]["run_attempt"] + 1}
        elif self.finishes:
            for i in self.pending:
                self.runs[i].update(status="completed", conclusion="success")

    def __call__(self, cmd, cwd=None, capture=True):
        self.calls.append(list(cmd))
        if cmd[:3] == ["gh", "run", "rerun"] and self.clicked:
            self.runs[int(cmd[3])] = {"status": "completed", "conclusion": "success", "run_attempt": 2}
            raise SystemExit("run 50 cannot be rerun; it is already running")
        if any(f in " ".join(cmd) for f in self.fail):
            raise SystemExit(f"{' '.join(cmd)} failed\n(HTTP 500)")
        if cmd[:3] == ["gh", "run", "rerun"]:
            self.pending.append(int(cmd[3]))
            return ""
        if cmd == START_MERGE:
            return ""
        assert cmd[:2] == ["gh", "api"], cmd
        path = cmd[2].removeprefix(f"repos/{REPO}/")
        if path.startswith("pulls?state=open&base=main"):
            return json.dumps(self.prs)
        if path.startswith("issues/"):
            return json.dumps(self.timeline)
        if path == "commits/h1/check-runs?check_name=publish-check":
            return json.dumps({"check_runs": self.checks})
        if path.startswith("check-runs/"):
            return json.dumps(self.annotations)
        if path.startswith("actions/runs/"):
            return json.dumps(self.runs[int(path.split("/")[-1])])
        if path.startswith("pulls/"):
            return json.dumps({"head": {"sha": self.head}})
        raise AssertionError(f"unexpected api path {path}")


def run_accept(monkeypatch, **over):
    """(exit code, run ids re-run, whether Publish merge was started, the fake)"""
    fake = AcceptGitHub(**over)
    monkeypatch.setattr(publish_merge, "run", fake)
    monkeypatch.setattr(publish_merge, "sleep", fake.sleep)
    monkeypatch.setattr(publish_merge, "maintainers", lambda repo_dir=None: {"drewkeriazes"})
    monkeypatch.setenv("GITHUB_REPOSITORY", REPO)
    rc = publish_merge.main(["accept"])
    return rc, [int(c[3]) for c in fake.calls if c[:3] == ["gh", "run", "rerun"]], START_MERGE in fake.calls, fake


def test_an_accepted_big_change_is_rerun_then_publish_merge_starts(monkeypatch):
    rc, rerun, started, fake = run_accept(monkeypatch)
    assert (rc, rerun, started) == (0, [50], True)
    assert ["gh", "run", "rerun", "50", "--failed", "--repo", REPO] in fake.calls
    assert fake.calls[-1] == START_MERGE and fake.sleeps == 2, "it waits for the new attempt, not the old one's end"


@pytest.mark.parametrize("why, over", [
    ("the label was on before the run started", {"checks": [big_check(started_at="2026-11-12T13:00:00Z")]}),
    ("failed for another reason", {"annotations": [{"title": "", "message": "Process completed with exit code 1."}]}),
    ("already re-run and passed", {"checks": [big_check(conclusion="success")]}),
    ("publish-check still running", {"checks": [big_check(status="in_progress", conclusion=None)]}),
    ("a queued re-run with an old conclusion", {"checks": [big_check(status="queued")]}),
    ("another job of the run still running", {"runs": {50: {"status": "in_progress", "run_attempt": 1}}}),
    ("the branch moved", {"head": "h2"}),
    ("no publish-check", {"checks": []}),
])
def test_nothing_is_rerun_but_publish_merge_still_gets_its_turn(monkeypatch, why, over):
    rc, rerun, started, _ = run_accept(monkeypatch, **over)
    assert (rc, rerun, started) == (0, [], True), why


@pytest.mark.parametrize("why, timeline", [
    ("a stranger", [labeled("accept-change", "someone", T_ACCEPT)]),
    ("the App", [labeled("accept-change", APP, T_ACCEPT)]),
    ("taken off again", [labeled("accept-change", "drewkeriazes", T_ACCEPT),
                         {**labeled("accept-change", "drewkeriazes", "2026-11-12T12:05:00Z"), "event": "unlabeled"}]),
])
def test_only_a_maintainers_standing_label_counts(monkeypatch, why, timeline):
    assert run_accept(monkeypatch, timeline=timeline)[:3] == (0, [], False), why


ALL = ("publish", "automerge", "accept-change")


@pytest.mark.parametrize("pr", [listed_pr(7), listed_pr(7, labels=ALL, repo="x/fork"), listed_pr(7, labels=ALL, base="dev"),
                                listed_pr(7, labels=ALL, ref="feature/x")])
def test_other_prs_are_not_looked_at(monkeypatch, pr):
    rc, rerun, started, fake = run_accept(monkeypatch, prs=[pr])
    assert (rc, rerun, started) == (0, [], False) and len(fake.calls) == 1


def test_a_label_added_while_the_check_ran_counts(monkeypatch):
    check = big_check(started_at="2026-11-12T11:59:50Z", completed_at="2026-11-12T12:00:20Z")
    assert run_accept(monkeypatch, checks=[check])[1] == [50]


def test_without_automerge_the_check_is_rerun_and_nothing_else(monkeypatch):
    rc, rerun, started, fake = run_accept(monkeypatch, prs=[listed_pr(7, labels=("publish", "accept-change"))])
    assert (rc, rerun, started, fake.sleeps) == (0, [50], False, 0)


def test_two_failed_runs_on_one_head_are_not_rerun_together(monkeypatch):
    runs = {i: {"status": "completed", "run_attempt": 1} for i in (50, 51)}
    assert run_accept(monkeypatch, checks=[big_check(50), big_check(51)], runs=runs)[1] == [50]


def test_a_rerun_that_never_ends_stops_the_wait(monkeypatch):
    rc, rerun, started, fake = run_accept(monkeypatch, finishes=False)
    assert (rc, rerun, started, fake.sleeps) == (0, [50], True, publish_merge.POLLS)


def test_a_failed_rerun_call_is_red_unless_someone_clicked_first(monkeypatch, capsys):
    rc, rerun, _, _ = run_accept(monkeypatch, fail=["run rerun"])
    assert (rc, rerun) == (1, [50])
    assert "::error::#7: gh run rerun 50" in capsys.readouterr().out
    assert run_accept(monkeypatch, clicked=True)[:3] == (0, [50], True)


@pytest.mark.parametrize("fail", ["issues/7/timeline", "check-runs/500/annotations", "commits/h1/check-runs"])
def test_a_pr_that_cant_be_read_is_red_and_the_next_one_still_runs(monkeypatch, fail):
    prs = [listed_pr(7, labels=ALL), listed_pr(8, labels=ALL, ref="publish/b-v2")]
    rc, rerun, _, _ = run_accept(monkeypatch, prs=prs, fail=[fail])
    assert rc == 1 and rerun == ([50] if "7" in fail else [])


def test_an_unreadable_pr_list_is_red(monkeypatch):
    with pytest.raises(SystemExit):
        run_accept(monkeypatch, fail=["pulls?state=open"])


def test_the_accept_change_job_does_not_block_the_merge_it_starts(monkeypatch):
    calls = fake_gh(monkeypatch, pr={}, release_draft=True)
    calls.state["checks"] += [{"name": "accept-change", "status": "in_progress", "conclusion": None, "details_url": ""},
                              {"name": "accept-change", "status": "completed", "conclusion": "cancelled", "details_url": ""}]
    publish_merge.main(["ready", "7"])
    assert merged(calls)
