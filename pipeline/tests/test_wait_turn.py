"""tools/ci/wait_turn.py (FEAT-245): build-pack runs queue in run-id order; FEAT-342: N of them at once."""
import json, os, subprocess, sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "ci"))
import wait_turn  # noqa: E402


def run(i, status="in_progress"):
    return {"id": i, "status": status, "run_number": i % 100, "html_url": f"https://x/runs/{i}"}


def test_blocking_is_the_earlier_runs_not_yet_completed_oldest_first():
    runs = [run(30), run(10, "queued"), run(50), run(20, "completed"), run(40, "waiting")]
    assert [r["id"] for r in wait_turn.blocking(runs, 40)] == [10, 30]


def test_the_oldest_run_is_never_blocked():
    assert wait_turn.blocking([run(10), run(11, "queued")], 10) == []


def env(monkeypatch, own=40):
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setenv("GITHUB_RUN_ID", str(own))
    monkeypatch.delenv("BUILD_SLOTS", raising=False)
    monkeypatch.delenv("BUILD_ON", raising=False)
    monkeypatch.setattr(wait_turn, "gh_on_pc", lambda repo, i: False)


def test_waits_until_the_earlier_run_completes(monkeypatch, capsys):
    env(monkeypatch)
    views = iter([[run(30), run(40)], [run(30), run(40)], [run(30, "completed"), run(40)]])
    slept = []
    code = wait_turn.main(["--poll", "5"], list_runs=lambda: next(views), sleep=slept.append, clock=lambda: 0)
    assert code == 0
    assert slept == [5, 5]
    out = capsys.readouterr().out
    assert out.count("waiting for 1 earlier build") == 1   # printed once while the queue stays the same
    assert "my turn" in out


def test_gives_up_after_max_wait(monkeypatch, capsys):
    env(monkeypatch)
    t = iter(range(0, 10_000, 60))
    code = wait_turn.main(["--poll", "60", "--max-wait", "2"], list_runs=lambda: [run(30)], sleep=lambda s: None,
                          clock=lambda: next(t))
    assert code == 1
    assert "gave up" in capsys.readouterr().out


def test_needs_the_workflow_env(monkeypatch):
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)
    assert wait_turn.main([], list_runs=lambda: []) == 2


def test_a_rerun_of_an_old_run_queues_behind_the_builds_in_flight():
    runs = [{"id": 10, "status": "in_progress", "run_started_at": "2026-11-12T12:00:00Z"},   # re-run just now
            {"id": 20, "status": "in_progress", "run_started_at": "2026-11-12T10:00:00Z"},
            {"id": 30, "status": "queued", "run_started_at": "2026-11-12T11:00:00Z"}]
    assert [r["id"] for r in wait_turn.blocking(runs, 10)] == [20, 30]
    assert wait_turn.blocking(runs, 20) == []
    assert [r["id"] for r in wait_turn.blocking(runs, 30)] == [20]


def test_slots_let_that_many_runs_build_at_once(monkeypatch, capsys):
    """FEAT-342: with 3 slots the fourth run waits until one of the three before it completes"""
    env(monkeypatch)
    views = iter([[run(10), run(20), run(30), run(40)], [run(10, "completed"), run(20), run(30), run(40)]])
    slept = []
    code = wait_turn.main(["--slots", "3", "--poll", "5"], list_runs=lambda: next(views), sleep=slept.append,
                          clock=lambda: 0)
    assert code == 0 and slept == [5]
    out = capsys.readouterr().out
    assert "waiting for 3 earlier build(s), 3 at a time" in out and "my turn" in out


def test_with_slots_a_run_with_fewer_ahead_goes_at_once(monkeypatch):
    env(monkeypatch)
    assert wait_turn.main(["--slots", "2"], list_runs=lambda: [run(30), run(40)], sleep=lambda s: 1 / 0) == 0


def test_slots_come_from_build_slots_and_an_unset_variable_is_one(monkeypatch):
    env(monkeypatch)
    monkeypatch.setenv("BUILD_SLOTS", "2")
    assert wait_turn.main([], list_runs=lambda: [run(30), run(40)], sleep=lambda s: 1 / 0) == 0
    for unset in ("", "x", "0", "-3"):
        monkeypatch.setenv("BUILD_SLOTS", unset)
        assert wait_turn.slots_from(unset) == 1
        t = iter(range(0, 10_000, 60))
        assert wait_turn.main(["--max-wait", "1"], list_runs=lambda: [run(30), run(40)], sleep=lambda s: None,
                              clock=lambda: next(t)) == 1
    assert wait_turn.slots_from(" 3 ") == 3


def test_a_pc_run_takes_no_slot_and_never_waits(monkeypatch, capsys):
    """Drew's PC runs one job at a time in GitHub's own queue, so a PC run does not wait here"""
    env(monkeypatch)
    monkeypatch.setenv("BUILD_ON", "pc")
    assert wait_turn.main([], list_runs=lambda: 1 / 0, sleep=lambda s: 1 / 0) == 0
    assert "no cloud slot" in capsys.readouterr().out


def test_a_cloud_run_does_not_wait_for_runs_building_on_the_pc(monkeypatch):
    """a PC build waiting for an offline PC holds no cloud build back; a run not yet known to be on the PC counts"""
    env(monkeypatch)
    asked = []

    def on_pc(i):
        asked.append(i)
        return i == 10
    assert wait_turn.main([], list_runs=lambda: [run(10), run(40)], sleep=lambda s: 1 / 0, on_pc=on_pc) == 0
    views = iter([[run(10), run(20), run(40)], [run(10), run(20, "completed"), run(40)]])
    asked.clear()
    slept = []
    assert wait_turn.main(["--poll", "5"], list_runs=lambda: next(views), sleep=slept.append, clock=lambda: 0,
                          on_pc=on_pc) == 0
    assert slept == [5] and asked.count(10) == 1, "a run found on the PC is not asked about again"


# ------------------------------------------------------------------------------- the data-host lane (FEAT-703)

def jobs(probe="in_progress", build=None, fetch=None):
    js = [{"name": "queue", "status": "completed"}, {"name": "probe", "status": probe}]
    if build:
        js.append({"name": "build", "status": build, "steps": [{"name": "restore", "status": "completed"},
                                                                {"name": "fetch", "status": fetch or "queued"}]})
    return js


def test_a_run_is_past_the_hosts_only_after_its_fetch_or_when_it_is_gone():
    assert not wait_turn.past_hosts(jobs())                                   # probing
    assert not wait_turn.past_hosts(jobs("completed", "in_progress"))         # before the fetch
    assert not wait_turn.past_hosts(jobs("completed", "in_progress", "in_progress"))
    assert wait_turn.past_hosts(jobs("completed", "in_progress", "completed"))
    assert wait_turn.past_hosts(jobs("completed", "completed"))               # failed or skipped build
    assert wait_turn.past_hosts([{"name": "queue", "status": "completed"}, {"name": "probe", "status": "completed"}])
    assert wait_turn.past_hosts(wait_turn.GONE)
    assert not wait_turn.past_hosts(None) and not wait_turn.past_hosts([])     # unreadable: keep waiting


def lane_main(monkeypatch, argv, views, after="30", build_on=None, max_wait=None):
    env(monkeypatch, own=60)
    monkeypatch.setenv("HOST_AFTER", after)
    if build_on:
        monkeypatch.setenv("BUILD_ON", build_on)
    views, asked, slept, t = iter(views), [], [], [0]

    def jobs_of(i):
        asked.append(i)
        return next(views)

    def sleep(s):
        slept.append(s)
        t[0] += s
    code = wait_turn.main(argv + (["--max-wait", str(max_wait)] if max_wait else []), list_runs=lambda: [],
                          sleep=sleep, clock=lambda: t[0], jobs_of=jobs_of)
    return code, asked, slept


def test_the_lane_waits_for_the_run_it_follows_to_finish_its_fetch(monkeypatch, capsys):
    code, asked, slept = lane_main(monkeypatch, ["--wait", "lane", "--poll", "60"],
                                   [jobs(), jobs("completed", "in_progress", "in_progress"),
                                    jobs("completed", "in_progress", "completed")])
    assert code == 0 and asked == ["30"] * 3 and slept == [60, 60]
    assert "waiting for run 30" in capsys.readouterr().out


def test_a_predecessor_re_run_holds_its_lane_again(monkeypatch):
    """the latest attempt counts: a re-run predecessor back in its probe holds the successor's re-run"""
    code, _, slept = lane_main(monkeypatch, ["--wait", "lane"], [jobs("in_progress"), jobs("completed", "completed")])
    assert code == 0 and len(slept) == 1


def test_a_gone_predecessor_frees_the_lane_and_an_unreadable_one_gives_up_open(monkeypatch, capsys):
    assert lane_main(monkeypatch, ["--wait", "lane"], [wait_turn.GONE])[2] == []
    code, _, slept = lane_main(monkeypatch, ["--wait", "lane", "--poll", "60"], [None] * 10, max_wait=2)
    assert code == 0 and slept == [60] * 3, "goes on after --max-wait, never fails"
    assert "::warning::run 30 still not past the data hosts after 2 min" in capsys.readouterr().out


def test_a_hand_build_has_no_lane_and_never_waits_or_asks(monkeypatch):
    for after in ("", "x1"):
        code, asked, slept = lane_main(monkeypatch, ["--wait", "both"], [], after=after)
        assert code == 0 and asked == [] and slept == []


def test_a_pc_run_waits_its_lane_but_never_the_build_slots(monkeypatch):
    """Drew's line on FEAT-703: the Vail probe runs on the free runner with the herd, so it takes a lane; its build
    still takes no BUILD_SLOTS slot (list_runs would show nothing ahead anyway; on_pc must not be asked)"""
    for wait in ("lane", "both"):
        code, asked, slept = lane_main(monkeypatch, ["--wait", wait], [jobs(), jobs("completed", "completed")],
                                       build_on="pc")
        assert code == 0 and asked == ["30", "30"] and len(slept) == 1
    code, asked, _ = lane_main(monkeypatch, ["--wait", "both"], [], after="", build_on="pc")
    assert code == 0 and asked == []


def test_the_slot_wait_alone_ignores_the_lane(monkeypatch):
    code, asked, _ = lane_main(monkeypatch, [], [])
    assert code == 0 and asked == []


# ------------------------------------------------------------------------------- the API limit

LIMIT = "gh: API rate limit exceeded for installation. (HTTP 403)"


class GitHub:
    """`gh api` as wait_turn calls it: the calls it got, and its answers by path"""

    def __init__(self, monkeypatch, runs, jobs_of=lambda i: [], limited=lambda: False, reset=None):
        self.calls, self.runs, self.jobs_of, self.limited, self.reset = [], runs, jobs_of, limited, reset
        monkeypatch.setattr(wait_turn.subprocess, "run", self.run)

    def run(self, cmd, **_):
        path = cmd[2]
        if path == "rate_limit":        # GitHub does not count this one
            return subprocess.CompletedProcess(cmd, 0, f"{self.reset or ''}\n", "")
        self.calls.append(path)
        if self.limited():
            return subprocess.CompletedProcess(cmd, 1, "", LIMIT)
        if path.endswith("/jobs"):
            return subprocess.CompletedProcess(cmd, 0, json.dumps({"jobs": self.jobs_of(int(path.split("/")[-2]))}), "")
        return subprocess.CompletedProcess(cmd, 0, "".join(json.dumps(r) + "\n" for r in self.runs()), "")


def build_job(label="ubuntu-latest"):
    return [{"name": "queue", "labels": ["ubuntu-latest"]}, {"name": "build", "labels": [label]}]


def fake_time():
    t = [0]

    def sleep(s):
        t[0] += s
    return t, sleep


def api_env(monkeypatch, own):
    on_pc = wait_turn.gh_on_pc
    env(monkeypatch, own)
    monkeypatch.setattr(wait_turn, "gh_on_pc", on_pc)       # env stubs it; these tests drive the real one


def test_a_refresh_of_21_builds_stays_far_under_the_hourly_limit(monkeypatch):
    """refresh 52730806264: 10 slots, 20 builds ahead for 37 minutes, none with a build job yet (the worst case)"""
    api_env(monkeypatch, own=21)
    t, sleep = fake_time()
    gh = GitHub(monkeypatch, lambda: [run(i, "completed" if t[0] >= 37 * 60 else "in_progress") for i in range(1, 22)])
    assert wait_turn.main(["--slots", "10"], sleep=sleep, clock=lambda: t[0]) == 0
    assert len([c for c in gh.calls if "/workflows/" in c]) == 38, "one list call a look"
    assert len(gh.calls) == 38 + 8 * 20, "each run's jobs every fifth look"
    assert 11 * len(gh.calls) < 5000 / 2, "all 11 that can wait at once"


def test_a_build_known_to_be_in_the_cloud_is_not_asked_about_again(monkeypatch):
    api_env(monkeypatch, own=40)
    t, sleep = fake_time()
    gh = GitHub(monkeypatch, lambda: [run(30, "completed" if t[0] >= 1200 else "in_progress"), run(40)],
                lambda i: build_job())
    assert wait_turn.main([], sleep=sleep, clock=lambda: t[0]) == 0
    assert len([c for c in gh.calls if c.endswith("/jobs")]) == 1


def test_a_build_that_turns_out_to_be_on_the_pc_frees_the_wait(monkeypatch):
    """its build job does not exist at the first look, so it is asked about again, ASK_EVERY looks later"""
    api_env(monkeypatch, own=40)
    t, sleep = fake_time()
    GitHub(monkeypatch, lambda: [run(30), run(40)], lambda i: build_job("sba-pc") if t[0] >= 60 else build_job()[:1])
    assert wait_turn.main([], sleep=sleep, clock=lambda: t[0]) == 0
    assert t[0] == wait_turn.ASK_EVERY * 60


def test_a_run_with_a_free_slot_reads_no_jobs(monkeypatch):
    api_env(monkeypatch, own=40)
    gh = GitHub(monkeypatch, lambda: [run(30), run(40)])
    assert wait_turn.main(["--slots", "2"], sleep=lambda s: 1 / 0) == 0
    assert len(gh.calls) == 1


def test_a_used_up_limit_sleeps_to_its_reset_and_goes_on(monkeypatch, capsys):
    api_env(monkeypatch, own=40)
    t, sleep = fake_time()
    monkeypatch.setattr(wait_turn.time, "time", lambda: 1000 + t[0])
    gh = GitHub(monkeypatch, lambda: [run(40)], limited=lambda: t[0] < 1500, reset=1000 + 1500)
    assert wait_turn.main([], sleep=sleep, clock=lambda: t[0]) == 0
    assert t[0] == 1500 + wait_turn.RESET_MARGIN_S and len(gh.calls) == 2
    out = capsys.readouterr().out
    assert "API limit is used up: looking again in 25 min" in out and "my turn" in out


def test_a_limit_on_a_jobs_read_is_waited_out_too(monkeypatch):
    api_env(monkeypatch, own=40)
    t, sleep = fake_time()

    def on_pc(i):
        if not t[0]:
            raise wait_turn.RateLimited(LIMIT)
        return True
    GitHub(monkeypatch, lambda: [run(30), run(40)])
    assert wait_turn.main([], sleep=sleep, clock=lambda: t[0], on_pc=on_pc) == 0
    assert t[0] == 60, "GitHub gave no reset time: one poll"


def test_a_limit_that_resets_after_max_wait_still_gives_up_on_time(monkeypatch, capsys):
    api_env(monkeypatch, own=40)
    t, sleep = fake_time()
    monkeypatch.setattr(wait_turn.time, "time", lambda: t[0])
    GitHub(monkeypatch, lambda: [], limited=lambda: True, reset=3600)
    assert wait_turn.main(["--max-wait", "10"], sleep=sleep, clock=lambda: t[0]) == 1
    assert t[0] == 10 * 60 + 60 and "gave up" in capsys.readouterr().out


def test_the_lane_waits_out_the_limit_and_still_never_fails(monkeypatch, capsys):
    api_env(monkeypatch, own=60)
    monkeypatch.setenv("HOST_AFTER", "30")
    t, sleep = fake_time()
    monkeypatch.setattr(wait_turn.time, "time", lambda: t[0])
    gh = GitHub(monkeypatch, lambda: [], lambda i: jobs("completed", "completed"), lambda: t[0] < 1800, reset=1800)
    assert wait_turn.main(["--wait", "lane", "--max-wait", "120"], sleep=sleep, clock=lambda: t[0]) == 0
    assert t[0] == 1800 + wait_turn.RESET_MARGIN_S and len(gh.calls) == 2
    t[0], gh.limited, gh.reset = 0, lambda: True, 9999
    assert wait_turn.main(["--wait", "lane", "--max-wait", "20"], sleep=sleep, clock=lambda: t[0]) == 0
    assert "::warning::run 30 still not past the data hosts after 20 min" in capsys.readouterr().out


def test_another_api_error_is_tried_three_times_then_fails(monkeypatch):
    api_env(monkeypatch, own=40)
    tries = []
    monkeypatch.setattr(wait_turn.time, "sleep", lambda s: None)
    monkeypatch.setattr(wait_turn.subprocess, "run", lambda cmd, **_: tries.append(1) or
                        subprocess.CompletedProcess(cmd, 1, "", "gh: Bad Gateway (HTTP 502)"))
    with pytest.raises(RuntimeError, match="502"):
        wait_turn.main([])
    assert len(tries) == 3
