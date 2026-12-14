"""tools/ci/build_failures.py (FEAT-314): failure reasons, the retry decision and the metrics, without the network.
The four logs are trimmed from the failed runs of 2026-11-13 and 14 the card lists."""
import json, os, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "ci"))
import build_failures as bf  # noqa: E402

T = "2026-11-14T09:06:41.0723192Z "
PROBE_GEOFABRIK = "\n".join(T + l for l in [
    "ok   LANDFIRE LFPS: HTTP 500, LFPS JSON",
    "FAIL Geofabrik index: curl: (7) Failed to connect to download.geofabrik.de port 443 after 811 ms: Could not connect to server",
    "LANDFIRE LFPS                    ok                    0.2 s  HTTP 500, LFPS JSON",
    "Geofabrik index                  FAIL                 21.6 s  curl: (7) Failed to connect to download.geofabrik.de port 443",
    "unreachable: download.geofabrik.de",
    "##[error]Process completed with exit code 1.",
    "Post job cleanup.",
    "Removing HTTP extra header"])
PROBE_WESM = "\n".join(T + l for l in [
    "ok   LANDFIRE LFPS: HTTP 500, LFPS JSON",
    'FAIL 3DEP elevation index (WESM): JSON without features: {"error":{"code":400,"message":"Failed to execute query.","details":[]}}',
    "unreachable: index.nationalmap.gov",
    "##[error]Process completed with exit code 1."])
QUEUE_502 = "\n".join(T + l for l in [
    "Traceback (most recent call last):",
    '    raise RuntimeError(f"gh api failed: {p.stderr.strip()}")',
    "RuntimeError: gh api failed: gh: Server Error (HTTP 502)",
    "##[error]Process completed with exit code 1."])
ASPEN = "\n".join(T + l for l in [
    "08:16:51    retry osm/ski.json (4) after error: HTTP 502 -> overpass.private.coffee",
    "08:22:54  Finished: 1694 downloaded (1,531 MB), 0 skipped, 0 failed",
    "stopped: raw data incomplete in /home/runner/sba-raw/aspen-hills: OSM pistes_wide (no elements). Delete any bad "
    "files and run again with --force fetch (it downloads only what is missing)",
    "| fetch | **failed** (exit 1) | 724 s |",
    "##[error]Process completed with exit code 1."])


def test_the_four_failures_of_the_card_are_classified():
    assert bf.classify("data hosts", PROBE_GEOFABRIK) == {"reason": "connect", "transient": True,
                                                         "host": "download.geofabrik.de"}
    assert bf.classify("data hosts", PROBE_WESM) == {"reason": "arcgis-400", "transient": True,
                                                    "host": "index.nationalmap.gov"}
    assert bf.classify("wait for the builds started before this one", QUEUE_502) == {
        "reason": "github-api", "transient": True, "host": "api.github.com"}
    # the earlier 502 retries passed; the stop is the raw check, a real cause
    assert bf.classify("fetch", ASPEN) == {"reason": "raw-incomplete", "transient": False, "host": ""}


def test_real_causes_and_cancelled_are_not_retried():
    assert not bf.classify("build", "No space left on device\n##[error]x")["transient"]
    assert bf.classify("build", "Traceback (most recent call last):\nKeyError: 'x'\n##[error]x")["reason"] == "code-error"
    assert bf.classify("x", "something odd\n##[error]x") == {"reason": "unknown", "transient": False, "host": ""}
    assert bf.classify("fetch", "", "cancelled")["reason"] == "cancelled"
    # an Overpass error page caught by the raw check is busy, not missing data
    log = "stopped: raw data incomplete: OSM ski (no elements: runtime error: Query timed out)\n##[error]x"
    assert bf.classify("fetch", log)["reason"] == "overpass-busy"


def test_an_old_retry_line_never_makes_an_unknown_stop_transient():
    """review on #132: a fetch full of 502 retries that passed, then a stop no rule knows"""
    retries = [f"retry osm/ski.json ({k}) after error: HTTP 502 -> overpass.private.coffee" for k in range(5)]
    log = "\n".join(retries + [f"... {k} done" for k in range(40)] + ["exit status 3", "##[error]Process completed"])
    assert bf.classify("fetch", log) == {"reason": "unknown", "transient": False, "host": ""}
    # and only the failed step counts: a 502 in an earlier step's output is not this step's cause
    log = "\n".join(["##[group]Run earlier", "HTTP 502", "##[group]Run python tools/ci/build_pack_ci.py fetch",
                     "boom", "##[error]Process completed"])
    assert bf.classify("fetch", log)["reason"] == "unknown"


def job(name, conclusion, step=None, start="2026-11-14T09:00:00Z", end="2026-11-14T09:10:00Z", id=1):
    steps = [{"name": "setup", "conclusion": "success"}] + ([{"name": step, "conclusion": conclusion}] if step else [])
    return {"id": id, "name": name, "conclusion": conclusion, "started_at": start, "completed_at": end, "steps": steps}


def run_record(monkeypatch, tmp_path, jobs, attempt, logs=None):
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setenv("GITHUB_RUN_ID", "42")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", str(attempt))
    monkeypatch.setenv("SLUG", "vail")
    for k in ("REBUILD", "NAME", "OSM_ID", "REQUESTED_BY"):
        monkeypatch.delenv(k, raising=False)
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    saved, sent = [], []

    def save(row):
        saved.append(row)
        return saved, bf.tuning(saved)
    assert bf.record(save=save, jobs=jobs, log_of=lambda j: (logs or {}).get(j["name"], ""),
                     dispatch=lambda: sent.append(attempt)) == 0
    return saved[-1], sent, summary.read_text(encoding="utf-8")


def test_a_transient_failure_retries_twice_then_gives_up(monkeypatch, tmp_path):
    jobs = [job("queue", "success"), job("probe", "failure", "data hosts", id=7), job("build", "skipped"),
            job("outcome", None)]
    row, sent, text = run_record(monkeypatch, tmp_path, jobs, 1, {"probe": PROBE_GEOFABRIK})
    assert row["outcome"] == "retrying" and sent == [1] and row["pack"] == "vail"
    assert (row["job"], row["step"], row["host"], row["duration_s"]) == ("probe", "data hosts", "download.geofabrik.de", 600)
    assert "re-running the failed jobs in 5 min (attempt 2 of 3)" in text
    row, sent, _ = run_record(monkeypatch, tmp_path, jobs, 3, {"probe": PROBE_GEOFABRIK})
    assert row["outcome"] == "gave up" and sent == []


def test_a_real_failure_stops_on_the_first_try(monkeypatch, tmp_path, capsys):
    jobs = [job("queue", "success"), job("probe", "success"), job("build", "failure", "fetch"), job("outcome", None)]
    row, sent, text = run_record(monkeypatch, tmp_path, jobs, 1, {"build": ASPEN})
    assert row["outcome"] == "stopped" and sent == [] and "a real failure, not retried" in text
    assert "::error::Build pack stopped: raw-incomplete at build / fetch" in capsys.readouterr().out


def test_a_passed_attempt_is_logged_too(monkeypatch, tmp_path):
    row, sent, text = run_record(monkeypatch, tmp_path, [job("build", "success"), job("outcome", None)], 2)
    assert row["outcome"] == "passed" and row["reason"] == "" and sent == [] and "passed on attempt 2" in text


def test_the_summary_counts_hosts_reasons_and_retry_success():
    rows = [{"run_id": 1, "attempt": 1, "job": "probe", "step": "data hosts", "host": "a.org", "reason": "timeout",
             "transient": True, "outcome": "retrying"},
            {"run_id": 1, "attempt": 2, "job": "build", "step": "fetch", "host": "", "reason": "", "transient": False,
             "outcome": "passed"},
            {"run_id": 2, "attempt": 1, "job": "probe", "step": "data hosts", "host": "a.org", "reason": "timeout",
             "transient": True, "outcome": "retrying"},
            {"run_id": 2, "attempt": 2, "job": "probe", "step": "data hosts", "host": "a.org", "reason": "connect",
             "transient": True, "outcome": "retrying"}]
    assert bf.retry_stats(rows) == (2, 1)
    tune = bf.tuning(rows)
    assert tune == {"a.org": {"timeout": 135, "tries": 4}}           # 3 timeouts: 60 s * 1.5 ** 2, one more try
    text = bf.summary_md(rows, tune)
    assert "| a.org | 3 |" in text and "timeout (transient)" in text and "50%" in text and "| a.org | 135 s | 4 |" in text


def test_tuning_grows_with_the_failures_and_stops_at_the_cap():
    def rows(n):
        return [{"host": "h", "reason": "timeout", "job": "probe"} for _ in range(n)]
    assert bf.tuning(rows(1)) == {}
    assert bf.tuning(rows(2)) == {"h": {"timeout": 90, "tries": 4}}
    assert bf.tuning(rows(10)) == {"h": {"timeout": bf.CAP["timeout"], "tries": bf.CAP["tries"]}}
    assert bf.tuning([{"host": "h", "reason": "timeout", "job": "build"}] * 5) == {}    # the fetch has its own retries


def test_retry_waits_for_the_run_then_reruns_once(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    states = iter([{"path": ".github/workflows/build-pack.yml"}, {"status": "in_progress"},
                   {"status": "completed", "conclusion": "failure", "run_attempt": 1},
                   {"status": "completed", "conclusion": "failure", "run_attempt": 1}])
    slept, ran = [], []
    assert bf.retry("42", 1, sleep=slept.append, view=lambda: next(states), rerun=lambda: ran.append(1)) == 0
    assert slept == [30, 300] and ran == [1]
    # someone re-ran it by hand while it waited: nothing
    states = iter([{"path": ".github/workflows/build-pack.yml"}, {"status": "completed", "conclusion": "failure", "run_attempt": 2},
                   {"status": "completed", "conclusion": "failure", "run_attempt": 3}])
    ran = []
    assert bf.retry("42", 2, sleep=lambda s: None, view=lambda: next(states), rerun=lambda: ran.append(1)) == 0
    assert ran == []
    # never a run of another workflow
    assert bf.retry("42", 1, sleep=lambda s: None, view=lambda: {"path": ".github/workflows/checks.yml"},
                    rerun=lambda: ran.append(1)) == 2 and ran == []


def test_a_refresh_builds_retry_waits_a_random_extra_and_a_hand_builds_does_not(monkeypatch, tmp_path):
    """FEAT-703: the re-runs of one refresh spread over 5 to 10 min after attempt 1 and 15 to 30 after attempt 2; a
    hand build (no REFRESH_RUN) waits exactly 5 and 15, as before"""
    assert [bf.retry_wait(a, False, lambda: 0.99) for a in (1, 2)] == [5, 15]
    assert [bf.retry_wait(a, True, lambda: 0.0) for a in (1, 2)] == [5, 15]
    assert [bf.retry_wait(a, True, lambda: 0.999) for a in (1, 2)] == [10, 30]
    run_record(monkeypatch, tmp_path, [], 1)          # the env, and a passing attempt
    jobs = [job("queue", "success"), job("probe", "failure", "data hosts", id=7), job("build", "skipped"),
            job("outcome", None)]
    sent = []
    monkeypatch.setattr(bf, "gh", lambda *a, **k: sent.append(a[-1]) or "")
    for refresh in ("", "4242"):
        monkeypatch.setenv("REFRESH_RUN", refresh)
        bf.record(save=lambda row: ([row], {}), jobs=jobs, log_of=lambda j: PROBE_GEOFABRIK if j["name"] == "probe" else "",
                  rand=lambda: 0.6)
    assert sent == ["wait=5", "wait=8"], "the outcome job hands Build pack retry the wait it picked"
    assert "re-running the failed jobs in 8 min" in (tmp_path / "summary.md").read_text(encoding="utf-8")


def test_retry_sleeps_the_wait_it_was_given(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    done = {"path": ".github/workflows/build-pack.yml", "status": "completed", "conclusion": "failure", "run_attempt": 1}
    slept = []
    assert bf.retry("42", 1, sleep=slept.append, view=lambda: done, rerun=lambda: None, wait=8) == 0
    assert slept == [480]
    seen = []
    monkeypatch.setattr(bf, "retry", lambda run_id, attempt, wait=None: seen.append(wait) or 0)
    monkeypatch.setenv("RETRY_RUN_ID", "42")
    monkeypatch.setenv("RETRY_ATTEMPT", "1")
    for value, code in (("8", 0), ("", 0), ("31", 2), ("5; x", 2)):
        monkeypatch.setenv("RETRY_WAIT", value)
        assert bf.main(["retry"]) == code
    assert seen == [8, None]


def test_the_retry_command_refuses_bad_inputs(monkeypatch):
    monkeypatch.setenv("RETRY_RUN_ID", "42; rm -rf /")
    monkeypatch.setenv("RETRY_ATTEMPT", "1")
    assert bf.main(["retry"]) == 2
    monkeypatch.setenv("RETRY_RUN_ID", "42")
    monkeypatch.setenv("RETRY_ATTEMPT", "3")
    assert bf.main(["retry"]) == 2


def test_save_row_appends_to_the_metrics_branch(tmp_path):
    """against a local bare 'origin': the first row makes the branch, the second appends"""
    def sh(*a, cwd):
        subprocess.run(a, cwd=cwd, check=True, capture_output=True)
    origin, work = tmp_path / "origin.git", tmp_path / "work"
    sh("git", "init", "-q", "--bare", str(origin), cwd=tmp_path)
    sh("git", "init", "-q", "-b", "main", str(work), cwd=tmp_path)
    (work / "f").write_text("x")
    sh("git", "add", "f", cwd=work)
    sh("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x", cwd=work)
    sh("git", "remote", "add", "origin", str(origin), cwd=work)
    row = {"run_id": 1, "pack": "vail", "attempt": 1, "job": "probe", "step": "data hosts", "host": "h",
           "reason": "timeout", "transient": True, "duration_s": 5, "outcome": "retrying"}
    bf.save_row(row, str(work))
    rows, tune = bf.save_row(dict(row, attempt=2), str(work))
    assert [r["attempt"] for r in rows] == [1, 2] and tune == {"h": {"timeout": 90, "tries": 4}}
    out = subprocess.run(["git", "--git-dir", str(origin), "show", "metrics:build-failures.jsonl"],
                         capture_output=True, text=True).stdout
    assert len(out.splitlines()) == 2 and json.loads(out.splitlines()[1])["attempt"] == 2
    files = subprocess.run(["git", "--git-dir", str(origin), "ls-tree", "--name-only", "metrics"],
                           capture_output=True, text=True).stdout.split()
    assert sorted(files) == ["README.md", "build-failures.jsonl", "host-tuning.json"]     # nothing from main


def test_a_4xx_is_real_at_every_layer():
    """FEAT-314 refinement: the probe and the fetch say a 4xx was not retried, and the job is not re-run either"""
    probe = "\n".join(T + l for l in ["FAIL Geofabrik index: HTTP 404 (a 4xx: not retried)",
                                       "unreachable: download.geofabrik.de", "##[error]Process completed with exit code 1."])
    assert bf.classify("data hosts", probe) == {"reason": "http-4xx", "transient": False, "host": "download.geofabrik.de"}
    fetch = "\n".join(T + l for l in [
        "08:16:51    FAILED naip1m/x.tif: HTTP 403 (a 4xx: not retried)",
        "stopped: a download was refused (a 4xx: not retried; /raw/x/fetch_log.txt lists it): fix the manifest",
        "| fetch | **failed** (exit 1) | 724 s |", "##[error]Process completed with exit code 1."])
    assert bf.classify("fetch", fetch)["reason"] == "http-4xx" and not bf.classify("fetch", fetch)["transient"]
    assert bf.classify("x", T + "HTTP 429\n##[error]x")["reason"] == "rate-limit"       # 429 stays transient


def test_inline_retries_are_counted_per_host_and_summarised(tmp_path):
    (tmp_path / "inline-retries-probe-1").mkdir()
    (tmp_path / "inline-retries-probe-1" / "inline-retries.jsonl").write_text(
        json.dumps({"tool": "probe", "host": "a.org", "calls": 1, "retried": 1, "recovered": 1, "failed": 0}) + "\n")
    (tmp_path / "b.jsonl").write_text(
        json.dumps({"tool": "fetch", "host": "a.org", "calls": 40, "retried": 3, "recovered": 2, "failed": 1}) + "\nnot json\n")
    inline = bf.inline_counts(str(tmp_path))
    assert inline == {"a.org": {"calls": 41, "retried": 4, "recovered": 3, "failed": 1}}
    assert bf.inline_counts(None) == {}
    rows = [{"run_id": 1, "attempt": 1, "job": "build", "step": "fetch", "host": "", "reason": "", "transient": False,
             "outcome": "passed", "inline": inline},
            {"run_id": 2, "attempt": 1, "job": "probe", "step": "data hosts", "host": "b.org", "reason": "http-4xx",
             "transient": False, "outcome": "stopped"}]
    text = bf.summary_md(rows, {})
    assert "Recovered inline: 3 calls; job re-runs: 0; real failures: 1" in text
    assert "| a.org | 41 | 4 | 3 | 1 |" in text


# ---------------------------------------------------------------- BUG-171


class Answer:
    def __init__(self, code, out="", err=""):
        self.returncode, self.stdout, self.stderr = code, out, err


def test_job_log_waits_for_a_log_that_lags_the_job(capsys):
    """the outcome job starts seconds after the job it reads; the log can come later"""
    answers = iter([Answer(1, err="HTTP 404: Not Found"), Answer(0, ""), Answer(0, "##[error]the log")])
    waits = []
    assert bf.job_log("o/r", 7, sleep=waits.append, api=lambda escapes: next(answers)) == "##[error]the log"
    assert waits == [0, 10, 20] and "::warning::" not in capsys.readouterr().out


def test_job_log_gives_up_with_the_error_as_a_warning(capsys):
    waits = []
    assert bf.job_log("o/r", 7, sleep=waits.append, api=lambda escapes: Answer(1, err="HTTP 403: Resource not accessible")) == ""
    assert waits == [0, *bf.LOG_WAITS]
    assert "::warning::the log of job 7 could not be read: HTTP 403: Resource not accessible" in capsys.readouterr().out


def test_a_log_with_terminal_escapes_is_read_with_the_flag_and_classified_as_its_real_cause():
    """newer gh refuses a log with escapes unless asked (run 49302914935): every failure read as log-unreadable"""
    calls = []
    log = "\x1b[36;1mTraceback (most recent call last):\x1b[0m\nKeyError: 'straightInTrees'\n##[error]Process completed with exit code 1."

    def api(escapes):
        calls.append(escapes)
        return Answer(0, out=log) if escapes else Answer(1, err="the response contains terminal escape sequences; "
                                                                 "pass --allow-escape-sequences to output it anyway")
    text = bf.job_log("o/r", 7, sleep=lambda s: None, api=api)
    assert calls == [False, True] and "\x1b" not in text
    assert bf.classify("build", text)["reason"] == "code-error"


def test_a_failure_whose_log_cannot_be_read_is_retried_not_stopped(monkeypatch, tmp_path):
    """BUG-171: every failure read as `unknown` (a real stop) when the log came back empty, so no retry ever ran"""
    jobs = [job("queue", "success"), job("probe", "success"), job("build", "failure", "fetch", id=9),
            job("outcome", None)]
    row, sent, text = run_record(monkeypatch, tmp_path, jobs, 1, {})
    assert (row["reason"], row["transient"], row["outcome"]) == ("log-unreadable", True, "retrying") and sent == [1]
    assert "**log-unreadable** (transient) at build / fetch" in text


# ---------------------------------------------------------------- FEAT-388


HOOK_REFUSED = "\n".join(T + l for l in [
    "##[group]Run C:/sba-runner-hook/job_started.ps1",
    "##[error]This runner (Drew's PC) takes only Build pack from main, dispatched by a maintainer. Refused:",
    "  - actor 'someone' is not a maintainer",
    "##[error]Process completed with exit code 1."])


def test_a_pc_build_gets_one_free_retry_for_a_real_cause(monkeypatch, tmp_path):
    monkeypatch.setenv("BUILD_ON", "pc")
    jobs = [job("queue", "success"), job("probe", "success"), job("build", "failure", "build"), job("outcome", None)]
    log = {"build": "Traceback (most recent call last):\nKeyError: 'x'\n##[error]x"}
    row, sent, text = run_record(monkeypatch, tmp_path, jobs, 1, log)
    assert (row["reason"], row["transient"], row["outcome"]) == ("code-error", False, "pc retry") and sent == [1]
    assert "a build on Drew's PC gets one re-run whatever the cause" in text
    # the free retry is spent: the same cause on attempt 2 stops, and so does a run already re-run for a transient one
    row, sent, _ = run_record(monkeypatch, tmp_path, jobs, 2, log)
    assert row["outcome"] == "stopped" and sent == []
    # a transient cause keeps its two retries on the PC too
    row, sent, _ = run_record(monkeypatch, tmp_path, jobs, 2, {"build": QUEUE_502})
    assert row["outcome"] == "retrying" and sent == [2]
    # and the cloud has no free retry
    monkeypatch.setenv("BUILD_ON", "cloud")
    row, sent, _ = run_record(monkeypatch, tmp_path, jobs, 1, log)
    assert row["outcome"] == "stopped" and sent == []


def test_a_pc_build_is_not_re_run_for_a_cause_a_re_run_cannot_change(monkeypatch, tmp_path):
    monkeypatch.setenv("BUILD_ON", "pc")
    setup = "\n".join(["##[group]Run python tools/ci/build_pack_ci.py pc-setup",
                       "**Refused:** no game checkout at C:/x (GAME_CHECKOUT): the attract stage needs it",
                       "##[error]Process completed with exit code 1."])
    for conclusion, log, reason in (("failure", setup, "bad-input"),
                                    ("failure", "No space left on device\n##[error]x", "out-of-disk"),
                                    ("failure", HOOK_REFUSED, "pc-refused"),
                                    ("cancelled", "", "cancelled"),
                                    ("timed_out", "x\n##[error]x", "job-timeout")):
        jobs = [job("queue", "success"), job("probe", "success"), job("build", conclusion, "pc setup"),
                job("outcome", None)]
        row, sent, _ = run_record(monkeypatch, tmp_path, jobs, 1, {"build": log})
        assert (row["reason"], row["outcome"], sent) == (reason, "stopped", []), reason
    assert bf.classify("x", HOOK_REFUSED)["reason"] == "pc-refused"


def test_the_summary_counts_the_pc_retry_as_a_re_run_and_a_real_failure():
    rows = [{"run_id": 1, "attempt": 1, "job": "build", "step": "build", "host": "", "reason": "unknown",
             "transient": False, "outcome": "pc retry"},
            {"run_id": 1, "attempt": 2, "job": "build", "step": "build", "host": "", "reason": "", "transient": False,
             "outcome": "passed"}]
    assert bf.retry_stats(rows) == (1, 1)
    text = bf.summary_md(rows, {})
    assert "job re-runs: 1 (the PC's free retry: 1); real failures: 1" in text and "| unknown (real) | 1 |" in text


# ------------------------------------------------------------------------------------------------ the re-run call


def fake_gh(monkeypatch, answers):
    """subprocess.run for gh: each call takes the next (returncode, stderr); the calls and the sleeps are kept"""
    calls, slept = [], []
    it = iter(answers)

    def run(cmd, **kw):
        calls.append(cmd)
        code, err = next(it)
        return subprocess.CompletedProcess(cmd, code, "ok" if not code else "", err)
    monkeypatch.setattr(bf.subprocess, "run", run)
    monkeypatch.setattr(bf.time, "sleep", slept.append)
    return calls, slept


FAILED = {"path": ".github/workflows/build-pack.yml", "status": "completed", "conclusion": "failure",
          "run_attempt": 1, "display_title": "Build pack vail"}
HTTP_500 = (1, "failed to rerun: HTTP 500 (https://api.github.com/repos/o/r/actions/runs/42/rerun-failed-jobs)")


def run_retry(monkeypatch, tmp_path, answers, views=None, save=None):
    """retry() of run 42 attempt 1 with the shipped re-run call over fake_gh; `views` the run reads, in order, and a
    read past them fails as gh does"""
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary.md"))
    calls, slept = fake_gh(monkeypatch, answers)
    views = iter(views or [FAILED] * 4)
    saved = []

    def view():
        if (r := next(views, None)) is None:
            raise RuntimeError("gh api: HTTP 502")
        return r
    code = bf.retry("42", 1, sleep=lambda s: None, view=view, save=save or saved.append)
    summary = tmp_path / "summary.md"
    return code, calls, slept, saved, summary.read_text(encoding="utf-8") if summary.exists() else ""


def test_a_rerun_call_that_fails_twice_with_http_500_then_succeeds_reruns(monkeypatch, tmp_path):
    code, calls, slept, saved, _ = run_retry(monkeypatch, tmp_path, [HTTP_500, HTTP_500, (0, "")])
    assert code == 0 and saved == [] and len(calls) == 3
    assert calls[-1][:4] == ["gh", "run", "rerun", "42"] and len(slept) == 2 and slept[0] < slept[1]


def test_a_rerun_call_with_no_answer_is_retried_and_a_4xx_is_not(monkeypatch, tmp_path):
    code, calls, _, _, _ = run_retry(monkeypatch, tmp_path, [(1, "error connecting to api.github.com"), (0, "")])
    assert code == 0 and len(calls) == 2
    code, calls, slept, saved, _ = run_retry(monkeypatch, tmp_path,
                                             [(1, "failed to rerun: HTTP 403: This workflow run cannot be rerun")])
    assert code == 1 and len(calls) == 1 and slept == []
    assert (saved[0]["reason"], saved[0]["transient"], saved[0]["host"]) == ("http-4xx", False, "api.github.com")


def test_the_other_gh_calls_still_retry_a_4xx(monkeypatch):
    """a run's jobs read seconds after they end may lag; only the re-run call treats a 4xx as final"""
    calls, _ = fake_gh(monkeypatch, [(1, "gh: Not Found (HTTP 404)"), (0, "")])
    assert bf.gh("api", "x") == "ok" and len(calls) == 2


def test_the_gh_retries_wait_under_a_minute():
    assert bf.inline.worst_wait("gh") < 60 and bf.inline.RULES["gh"]["tries"] >= 3


def test_a_rerun_that_still_fails_logs_a_retry_failed_row_and_fails_the_run(monkeypatch, tmp_path, capsys):
    tries = bf.inline.RULES["gh"]["tries"]
    code, calls, slept, saved, text = run_retry(monkeypatch, tmp_path, [HTTP_500] * tries)
    assert code == 1 and len(calls) == tries and len(slept) == tries - 1
    (row,) = saved
    assert (row["run_id"], row["pack"], row["attempt"], row["job"], row["outcome"]) == (42, "vail", 1, "retry",
                                                                                       "retry failed")
    assert row["reason"] == "http-5xx" and row["transient"] and row["host"] == "api.github.com"
    assert "### Retry failed" in text and "HTTP 500" in text and "gh run rerun 42 --failed" in text
    assert "::error::Build pack retry failed" in capsys.readouterr().out


def test_a_rerun_call_that_errored_after_github_started_it_is_a_rerun(monkeypatch, tmp_path):
    started = dict(FAILED, run_attempt=2, status="queued")
    code, _, _, saved, text = run_retry(monkeypatch, tmp_path, [HTTP_500] * bf.inline.RULES["gh"]["tries"],
                                        views=[FAILED] * 3 + [started])
    assert code == 0 and saved == [] and text == ""


def test_a_failed_rerun_is_logged_when_the_check_view_fails_or_the_metrics_do(monkeypatch, tmp_path, capsys):
    n = bf.inline.RULES["gh"]["tries"]
    code, _, _, saved, _ = run_retry(monkeypatch, tmp_path, [HTTP_500] * n, views=[FAILED] * 3)   # 4th read raises
    assert code == 1 and len(saved) == 1

    def broken(row):
        raise RuntimeError("could not push the metrics branch")
    code, _, _, _, text = run_retry(monkeypatch, tmp_path, [HTTP_500] * n, save=broken)
    assert code == 1 and "### Retry failed" in text and "::warning::metrics not saved" in capsys.readouterr().out


def test_the_summary_does_not_count_a_rerun_that_failed_to_start():
    rows = [{"run_id": 1, "attempt": 1, "job": "probe", "step": "data hosts", "host": "a.org", "reason": "timeout",
             "transient": True, "outcome": "retrying"},
            {"run_id": 1, "attempt": 1, "job": "retry", "step": "re-run the failed jobs", "host": "api.github.com",
             "reason": "github-api", "transient": True, "outcome": "retry failed"}]
    assert bf.retry_stats(rows) == (1, 0)
    text = bf.summary_md(rows, {})
    assert "job re-runs: 0; re-runs that failed to start: 1;" in text and "| retry / re-run the failed jobs | 1 |" in text


# ---------------------------------------------------------------- FEAT-704


def test_a_passed_attempt_that_fell_back_is_its_own_outcome(monkeypatch, tmp_path):
    """build_resort.fell_back's lines in SBA_RETRY_LOG: the row says which hosts, and inline counts leave them out"""
    inline = tmp_path / "inline"
    inline.mkdir()
    (inline / "inline-retries.jsonl").write_text(
        json.dumps({"tool": "fetch", "host": "overpass-api.de", "calls": 5, "retried": 5, "recovered": 0, "failed": 5})
        + "\n" + json.dumps({"tool": "fallback", "host": "overpass-api.de", "fallbacks": 3}) + "\n")
    monkeypatch.setenv("INLINE_DIR", str(inline))
    row, sent, text = run_record(monkeypatch, tmp_path, [job("build", "success"), job("outcome", None)], 1)
    assert row["outcome"] == "fell back" and row["fallbacks"] == {"overpass-api.de": 3} and sent == []
    assert row["inline"] == {"overpass-api.de": {"calls": 5, "retried": 5, "recovered": 0, "failed": 5}}
    assert "passed on attempt 1, on the last good copy of 3 item(s) from overpass-api.de" in text


def test_the_summary_shows_hosts_that_keep_falling_back_and_counts_them_as_passed():
    rows = [{"run_id": 1, "attempt": 1, "job": "probe", "step": "data hosts", "host": "a.org", "reason": "timeout",
             "transient": True, "outcome": "retrying"},
            {"run_id": 1, "attempt": 2, "job": "", "step": "", "host": "", "reason": "", "transient": False,
             "outcome": "fell back", "fallbacks": {"overpass-api.de": 2}},
            {"run_id": 2, "attempt": 1, "job": "", "step": "", "host": "", "reason": "", "transient": False,
             "outcome": "fell back", "fallbacks": {"overpass-api.de": 1, "libdrive.ethz.ch": 4}}]
    assert bf.retry_stats(rows) == (1, 1)
    text = bf.summary_md(rows, {})
    assert text.startswith("3 attempts logged, 1 failed, 2 passed on a last good copy.")
    assert "**Fallbacks by host**" in text and "| libdrive.ethz.ch | 4 |" in text and "| overpass-api.de | 3 |" in text
    assert "| (none) |" not in text


# ---------------------------------------------------------------- FEAT-350


def test_mirror_lines_go_to_the_row_and_stay_out_of_the_inline_counts(monkeypatch, tmp_path):
    """fetch.ps1's and osm_check's mirror lines: summed per host into `mirrors`, never an all-zero inline row"""
    inline = tmp_path / "inline"
    inline.mkdir()
    (inline / "inline-retries.jsonl").write_text("".join(json.dumps(d) + "\n" for d in [
        {"tool": "fetch", "host": "overpass-api.de", "calls": 2, "retried": 1, "recovered": 1, "failed": 0},
        {"tool": "mirror", "host": "overpass-api.de", "tries": 3, "failed": 3},
        {"tool": "mirror", "host": "maps.vk.com", "tries": 2, "failed": 0},
        {"tool": "mirror", "host": "overpass-api.de", "tries": 1, "failed": 1}]))
    monkeypatch.setenv("INLINE_DIR", str(inline))
    row, _, _ = run_record(monkeypatch, tmp_path, [job("build", "success"), job("outcome", None)], 1)
    assert row["inline"] == {"overpass-api.de": {"calls": 2, "retried": 1, "recovered": 1, "failed": 0}}
    assert row["mirrors"] == {"overpass-api.de": {"tries": 4, "failed": 4}, "maps.vk.com": {"tries": 2, "failed": 0}}


def mirror_rows(*runs, host="a.org"):
    """one row per run: True = every try of `host` failed, False = one answered, None = not tried"""
    return [{"run_id": k, "attempt": 1, "host": "", "reason": "passed", "job": "outcome", "outcome": "passed",
             "mirrors": {} if bad is None else {host: {"tries": 2, "failed": 2 if bad else 1}}}
            for k, bad in enumerate(runs)]


def test_a_mirror_that_failed_its_last_three_runs_is_demoted():
    assert bf.tuning(mirror_rows(True, True, True)) == {"a.org": {"demote": True}}
    assert bf.tuning(mirror_rows(True, True)) == {}                               # two runs are not enough
    assert bf.tuning(mirror_rows(True, True, False)) == {}                        # one answer ends the streak
    assert bf.tuning(mirror_rows(False, True, True, True)) == {"a.org": {"demote": True}}
    assert bf.tuning(mirror_rows(True, None, True, None, True)) == {"a.org": {"demote": True}}   # untried runs skip
    assert bf.tuning([{"run_id": 1, "host": "a.org", "reason": "passed", "job": "build"}]) == {}   # rows before it
    # the window (10 runs) moves on: once a failed run leaves it, the host is back in its place, tried or not
    assert bf.tuning(mirror_rows(True, True, True, *[None] * 7)) == {"a.org": {"demote": True}}
    assert bf.tuning(mirror_rows(True, True, True, *[None] * 8)) == {}


def test_a_runs_attempts_count_as_one_run():
    rows = [{"run_id": 7, "attempt": k, "host": "", "reason": "x", "job": "build",
             "mirrors": {"a.org": {"tries": 1, "failed": 1}}} for k in (1, 2, 3)]
    assert bf.tuning(rows) == {}
    rows[1]["mirrors"]["a.org"]["failed"] = 0                                   # it answered once in that run
    assert bf.tuning(mirror_rows(True, True) + [dict(r, run_id=99) for r in rows]) == {}


def test_a_demoted_mirror_is_listed_and_joins_a_raised_timeout():
    rows = mirror_rows(True, True, True) + [{"run_id": 50 + k, "attempt": 1, "host": "a.org", "reason": "timeout",
                                             "transient": True, "job": "probe", "step": "data hosts",
                                             "outcome": "retrying"} for k in range(2)]
    tune = bf.tuning(rows)
    assert tune == {"a.org": {"timeout": 90, "tries": 4, "demote": True}}
    text = bf.summary_md(rows, tune)
    assert "| a.org | 90 s | 4 |" in text and "**Mirrors tried last**" in text and ": a.org" in text
    assert "Probe timeouts raised" not in bf.summary_md(mirror_rows(True, True, True), {"a.org": {"demote": True}})
