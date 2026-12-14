"""Build pack failures (FEAT-314): why a run failed, a retry when the cause is flaky, and a log of every attempt.

    python tools/ci/build_failures.py record     Build pack's last job (`outcome`, every attempt, pass or fail)
    python tools/ci/build_failures.py retry      build-pack-retry.yml: wait, then re-run the failed jobs
    python tools/ci/build_failures.py summary    the tables, from a metrics file (--file), to stdout

record reads this attempt's jobs and the failed job's log (`gh api`, GH_TOKEN with actions: read), sorts the failure
into a reason code (classify, below: transient or real), appends one row to `build-failures.jsonl` on the `metrics`
branch, rewrites that branch's README.md and `host-tuning.json` (the probe's timeouts, raised for a host that keeps
timing out; FEAT-350: `"demote": true` on a mirror host that keeps failing, which the fetch, the OpenStreetMap change
check and the probe then try after the other mirrors), and writes the verdict and the tables to the run summary. A
transient failure on attempt 1 or 2 starts build-pack-retry.yml (a workflow_dispatch: the one event the workflow token may start), which waits until this run
has finished, 5 minutes after attempt 1 and 15 after attempt 2 (a Refresh packs build, FEAT-703: a random 0 to that
again more, so the re-runs of one refresh do not all reach the data hosts together), and re-runs the failed jobs (`gh run rerun --failed`;
their dependents, this job among them, run again too). A real failure stops with its reason as an error annotation,
except on Drew's PC: a `build_on: pc` run whose first attempt fails for a real cause is re-run once the same way
(outcome `pc retry`), unless the cause is one a re-run can't change (PC_FINAL).

Rows: {time, run_id, pack, attempt, job, step, host, reason, transient, duration_s, outcome, inline}; outcome is
passed, fell back (passed, with items built on their last good copy: `fallbacks`, {host: items}, FEAT-704),
retrying, pc retry (real, the PC's one free re-run), stopped (real), gave up (transient, out of
retries) or retry failed (written by `retry`: the re-run call still failed after retry.json's `gh` tries). The job
re-run is the second layer: the probe and the fetch first retry a flaky call inline (pipeline/retry.json), and `inline` is what they logged this attempt ({host: {calls, retried, recovered, failed}},
from the *.jsonl files in $INLINE_DIR: the jobs' SBA_RETRY_LOG), and `mirrors` the tries of each mirror host
({host: {tries, failed}}, FEAT-350).
"""
import argparse, json, os, random, re, subprocess, sys, tempfile, time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import retry as inline  # noqa: E402  (this module has its own retry())

MAX_ATTEMPTS = 3               # the first try and 2 retries
WAITS = {1: 5, 2: 15}          # minutes before re-running after attempt N
BRANCH = "metrics"
LOG = "build-failures.jsonl"
TUNING = "host-tuning.json"
# probe_hosts.py defaults and the most the tuning may raise them to: never unlimited
BASE = {"timeout": 60, "tries": inline.RULES["probe"]["tries"]}
CAP = {"timeout": 180, "tries": 4}
# FEAT-350: a mirror host that failed every try in its last DEMOTE["runs"] runs among the last DEMOTE["window"] runs
# (of any pack) goes to the back of the mirror list. Never dropped: it is still tried after the others, and it comes
# back once a run where it answered, or the window moving past its failures, ends the streak.
DEMOTE = {"runs": 3, "window": 10}

# FEAT-388
# a build on Drew's PC takes hours and starts only when he starts it, so its first real failure gets one re-run too,
# except the causes a re-run can't change: refused inputs or runner setup (pc-setup's Refused), the disk, a cancel,
# the runner's job-started hook, and the 24 hour limit (a re-run would take another day to hit it again)
PC_FINAL = {"bad-input", "out-of-disk", "cancelled", "pc-refused", "job-timeout"}
RERUNS = ("retrying", "pc retry")
PASSED = ("passed", "fell back")    # FEAT-704: fell back passed, on the last good copy of some items
# tools/pc-runner/job_started.ps1's refusal, anywhere in the log: it fails the job before any step runs
PC_HOOK = r"takes only Build pack from main, dispatched by a maintainer"

TAIL = 30                      # lines of the failed step's end that classify reads

# (reason, transient, pattern), first match wins; real causes that would also match a transient pattern come first
RULES = [
    ("out-of-disk", False, r"No space left on device|ENOSPC"),
    ("bad-input", False, r"\*\*Refused:\*\*|is not an OSM or Skimap\.org id"),
    ("job-timeout", False, r"has exceeded the maximum execution time"),
    ("overpass-busy", True, r"runtime error|rate_limited|too busy|at capacity|Dispatcher_Client"),
    ("queue-wait", True, r"gave up after \d+ min with \d+ build"),
    ("github-api", True, r"gh api failed|gh: .*\(HTTP 5\d\d\)|api\.github\.com.*5\d\d"),
    ("timeout", True, r"curl: \(28\)|timed out|TaskCanceled|operation was canceled|Timeout"),
    ("connect", True, r"curl: \((6|7|35|52|56)\)|Could not resolve host|Connection reset|Failed to connect"),
    ("rate-limit", True, r"HTTP 429"),
    ("http-5xx", True, r"HTTP 5\d\d|Bad Gateway|Service Unavailable|Gateway Time"),
    # a known-good ArcGIS host's one-off 400 (3DEP WESM, run 43380711559; it passed on a re-run)
    ("arcgis-400", True, r'"code":\s*400,\s*"message":\s*"Failed to execute query'),
    ("lfps-queue", True, r"LFPS jobs queue"),
    ("archive-slow", True, r"Internet Archive is slow"),
    # a 4xx is never retried at any layer (retry.json): probe_hosts.py and fetch.ps1 say so on the line
    ("http-4xx", False, r"a 4xx: not retried|a download was refused|HTTP 4(?!08|29)\d\d"),
    ("fetch-incomplete", True, r"some downloads failed"),
    ("raw-incomplete", False, r"raw data incomplete"),
    ("build-error", False, r"build_pack\.py failed|gen_content\.py failed|pack_report\.py exited"),
    ("publish-refused", False, r"publish_pack|Publishing needs the GitHub App"),
    ("code-error", False, r"Traceback \(most recent call last\)"),
]


def host_of(line: str, step: str) -> str:
    if m := re.search(r"unreachable: ([\w.-]+)", line):
        return m.group(1)
    if "gh api" in line or "gh:" in line or step.startswith("wait") or step == "still my turn":
        return "api.github.com"
    for pat in (r"https?://([\w.-]+)", r"connect to ([\w.-]+\.[a-z]{2,})", r"-> ([\w.-]+\.[a-z]{2,})\s*$",
                r"host ([\w.-]+\.[a-z]{2,})"):
        if m := re.search(pat, line):
            return m.group(1)
    return ""


def classify(step: str, log: str, conclusion: str = "failure") -> dict:
    """{reason, transient, host} of a failed step from its job's log. Only the failed step's last TAIL lines before
    its `##[error]` count: earlier lines are often retries that later passed (aspen-hills' Overpass 502s before its
    real stop), and an unknown stop must stay unknown, never a stale 502. The last of those lines any rule matches
    decides; within a line, the first rule wins"""
    if conclusion == "cancelled":
        return {"reason": "cancelled", "transient": False, "host": ""}
    if re.search(PC_HOOK, log):
        return {"reason": "pc-refused", "transient": False, "host": ""}
    lines = [re.sub(r"^\S+Z ", "", l) for l in log.splitlines()]      # GitHub's timestamps
    ends = [i for i, l in enumerate(lines) if l.startswith("##[error]")]
    if ends:
        lines = lines[:ends[-1]]
    starts = [i for i, l in enumerate(lines) if l.startswith("##[group]Run ")]
    if starts:                 # the failed step's own output
        lines = lines[starts[-1]:]
    unreachable = next((l for l in reversed(lines) if l.startswith("unreachable: ")), "")
    if unreachable:            # probe_hosts.py: only its FAIL rows (an ok row can say "reachable (HTTP 500 ...)")
        lines = [l for l in lines if "FAIL" in l]
    else:
        lines = lines[-TAIL:]
    for line in reversed(lines):
        for reason, transient, pat in RULES:
            if re.search(pat, line):
                # the probe names the failed hosts on one line; else the deciding line's host
                return {"reason": reason, "transient": transient,
                        "host": host_of(unreachable, step) if unreachable else host_of(line, step)}
    return {"reason": "unknown", "transient": False, "host": host_of(unreachable, step)}


# ---------------------------------------------------------------- GitHub


def gh(*args, check=True, retry_4xx=True) -> str:
    """gh's stdout, after up to retry.json's `gh` tries with its backoff (under a minute of waiting). retry_4xx=False
    retries only what retry.json calls transient (no answer, 408, 429, 5xx): a 4xx from the re-run call is final"""
    tries = inline.RULES["gh"]["tries"]
    for k in range(1, tries + 1):
        p = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if not p.returncode:
            return p.stdout
        if k == tries or not (retry_4xx or inline.transient(inline.status(p.stderr), "api.github.com")):
            break
        time.sleep(inline.wait("gh", k))
    if check:
        raise RuntimeError(f"gh {' '.join(args)}: {p.stderr.strip()}")
    return ""


def attempt_jobs(repo: str, run_id: str, attempt: int) -> list:
    return json.loads(gh("api", f"repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100"))["jobs"]


ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")   # colour codes in a job log, which classify's patterns don't expect
LOG_WAITS = (10, 20, 40, 60, 60)   # BUG-171: s between tries; a job's log can lag its end (about 3 min in all)


def job_log(repo: str, job_id, sleep=time.sleep, api=None) -> str:
    """the job's log; "" when it still can't be read after LOG_WAITS, with the last error as a warning (BUG-171:
    the outcome job starts seconds after the job it reads, and an empty log read as `unknown` stopped every retry)"""
    def read(escapes):
        flag = ["--allow-escape-sequences"] if escapes else []
        return subprocess.run(["gh", "api", *flag, f"repos/{repo}/actions/jobs/{job_id}/logs"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
    api = api or read
    escapes = False   # newer gh refuses a log with terminal escapes without the flag; older gh has no such flag
    err = ""
    for wait in (0, *LOG_WAITS):
        sleep(wait)
        p = api(escapes)
        if p.returncode and "--allow-escape-sequences" in (p.stderr or "") and not escapes:
            escapes = True
            p = api(escapes)
        if not p.returncode and p.stdout.strip():
            return ANSI.sub("", p.stdout)
        err = (p.stderr or "").strip()[:300] or "an empty log"
    print(f"::warning::the log of job {job_id} could not be read: {err}")
    return ""


def when(s):
    return time.mktime(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ")) if s else None


def verdict(jobs: list, own: str, log_of) -> dict:
    """this attempt's row fields from its jobs (all but `own`, this one) and log_of(job) -> text"""
    jobs = [j for j in jobs if j["name"] != own]
    starts = [when(j.get("started_at")) for j in jobs if j.get("started_at")]
    ends = [when(j.get("completed_at")) for j in jobs if j.get("completed_at")]
    dur = round(max(ends) - min(starts)) if starts and ends else None
    bad = [j for j in jobs if j.get("conclusion") in ("failure", "cancelled", "timed_out")]
    if not bad:
        return {"job": "", "step": "", "host": "", "reason": "", "transient": False, "duration_s": dur, "ok": True}
    j = bad[0]
    step = next((s["name"] for s in j.get("steps", []) if s.get("conclusion") in ("failure", "cancelled")), "")
    log = log_of(j)
    if j["conclusion"] == "cancelled":
        c = classify(step, log, "cancelled")
    elif not log.strip():      # BUG-171: no log to read is no evidence of a real failure; the retry decides
        c = {"reason": "log-unreadable", "transient": True, "host": ""}
    else:
        c = classify(step, log[-200_000:])
    if j["conclusion"] == "timed_out":
        c = {"reason": "job-timeout", "transient": False, "host": ""}
    return {"job": j["name"], "step": step, **c, "duration_s": dur, "ok": False}


# ---------------------------------------------------------------- the metrics


def log_lines(folder):
    """the JSON lines of folder/**/*.jsonl (the jobs' SBA_RETRY_LOG), unreadable ones left out"""
    for dirpath, _, files in os.walk(folder or ""):
        for name in files:
            if name.endswith(".jsonl"):
                with open(os.path.join(dirpath, name), encoding="utf-8") as f:
                    for line in f:
                        try:
                            d = json.loads(line)
                        except ValueError:
                            continue
                        if isinstance(d, dict) and isinstance(d.get("host"), str):
                            yield d


def inline_counts(folder) -> dict:
    """{host: {calls, retried, recovered, failed}} summed over the retry.Tally lines in folder/**/*.jsonl"""
    out = {}
    for d in log_lines(folder):
        if d.get("tool") in ("fallback", "mirror"):
            continue
        t = out.setdefault(d["host"], {"calls": 0, "retried": 0, "recovered": 0, "failed": 0})
        try:
            for k in t:
                t[k] += int(d.get(k, 0))
        except (ValueError, TypeError):
            pass
    return out


def fallback_counts(folder) -> dict:
    """FEAT-704: {host: items served from their last good copy}, from build_resort.fell_back's lines"""
    out = {}
    for d in log_lines(folder):
        if d.get("tool") == "fallback":
            try:
                out[d["host"]] = out.get(d["host"], 0) + int(d.get("fallbacks", 0))
            except (ValueError, TypeError):
                pass
    return out


def mirror_counts(folder) -> dict:
    """FEAT-350: {host: {tries, failed}} from the fetch's and the change check's "mirror" lines"""
    out = {}
    for d in log_lines(folder):
        if d.get("tool") == "mirror":
            t = out.setdefault(d["host"], {"tries": 0, "failed": 0})
            try:
                t["tries"] += int(d.get("tries", 0))
                t["failed"] += int(d.get("failed", 0))
            except (ValueError, TypeError):
                pass
    return out


def read_rows(path: str) -> list:
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def retry_stats(rows: list) -> tuple:
    """(runs that retried, of them passed in the end)"""
    by = {}
    for r in rows:
        by.setdefault(r["run_id"], []).append(r)
    retried = [v for v in by.values() if any(r["outcome"] in RERUNS for r in v)]
    passed = [v for v in retried if max(v, key=lambda r: r["attempt"])["outcome"] in PASSED]
    return len(retried), len(passed)


def tuning(rows: list, last: int = 10) -> dict:
    """{host: {timeout, tries}}: a host whose probe timed out or failed to connect twice or more in its last `last`
    rows gets 1.5 times the timeout and one more try per two such failures, capped (CAP)"""
    out = {}
    for host in sorted({r["host"] for r in rows if r.get("host")}):
        mine = [r for r in rows if r.get("host") == host][-last:]
        n = sum(1 for r in mine if r["reason"] in ("timeout", "connect") and r.get("job") == "probe")
        if n >= 2:
            out[host] = {"timeout": min(CAP["timeout"], int(BASE["timeout"] * 1.5 ** (n - 1))),
                         "tries": min(CAP["tries"], BASE["tries"] + n // 2)}
    for host in demoted(rows):
        out.setdefault(host, {})["demote"] = True
    return out


def demoted(rows: list) -> list:
    """FEAT-350: the mirror hosts whose last DEMOTE["runs"] runs that tried them, within the last DEMOTE["window"]
    runs, failed every try; a run's attempts count together"""
    runs = {}
    for r in rows:
        runs.setdefault(r.get("run_id"), []).append(r)
    out = []
    recent = list(runs.values())[-DEMOTE["window"]:]
    for host in sorted({h for v in recent for r in v for h in (r.get("mirrors") or {})}):
        tried = []
        for v in recent:
            got = [(r.get("mirrors") or {}).get(host) or {} for r in v]
            tries, failed = sum(g.get("tries", 0) for g in got), sum(g.get("failed", 0) for g in got)
            if tries:
                tried.append(failed >= tries)
        if len(tried) >= DEMOTE["runs"] and all(tried[-DEMOTE["runs"]:]):
            out.append(host)
    return out


def table(title: str, counts: Counter, head: str) -> str:
    if not counts:
        return ""
    rows = "\n".join(f"| {k or '(none)'} | {v} |" for k, v in counts.most_common(10))
    return f"**{title}**\n\n| {head} | failures |\n|---|---|\n{rows}\n\n"


def summary_md(rows: list, tune: dict) -> str:
    fails = [r for r in rows if r["outcome"] not in PASSED]
    n, ok = retry_stats(rows)
    hosts = {}
    for r in rows:
        for h, t in (r.get("inline") or {}).items():
            a = hosts.setdefault(h, {"calls": 0, "retried": 0, "recovered": 0, "failed": 0})
            for k in a:
                a[k] += t.get(k, 0)
    count = Counter(r["outcome"] for r in rows)
    out = (f"{len(rows)} attempts logged, {len(fails)} failed"
           + (f", {count['fell back']} passed on a last good copy" if count["fell back"] else "") + ". Recovered inline: "
           f"{sum(t['recovered'] for t in hosts.values())} calls; job re-runs: "
           f"{count['retrying'] + count['pc retry'] - count['retry failed']}"
           + (f" (the PC's free retry: {count['pc retry']})" if count["pc retry"] else "")
           + (f"; re-runs that failed to start: {count['retry failed']}" if count["retry failed"] else "")
           + f"; real failures: {count['stopped'] + count['pc retry']}. Retried runs: {n}, of them passed in the end: {ok}"
           + (f" ({100 * ok // n}%)" if n else "") + ".\n\n")
    worse = sorted(((h, t) for h, t in hosts.items() if t["retried"]), key=lambda x: -x[1]["retried"])[:10]
    if worse:
        out += ("**Inline retries by host** (a host that needs more and more of them is getting worse)\n\n"
                "| host | calls | retried | recovered | failed |\n|---|---|---|---|---|\n"
                + "\n".join(f"| {h} | {t['calls']} | {t['retried']} | {t['recovered']} | {t['failed']} |"
                            for h, t in worse) + "\n\n")
    fell = Counter()
    for r in rows:
        fell.update(r.get("fallbacks") or {})
    if fell:            # FEAT-704: a host that keeps falling back
        out += ("**Fallbacks by host** (items built on their last good copy: a host here keeps failing its "
                "fetches)\n\n| host | items |\n|---|---|\n"
                + "\n".join(f"| {h} | {n} |" for h, n in fell.most_common(10)) + "\n\n")
    out += table("By host", Counter(r["host"] for r in fails), "host")
    out += table("By reason", Counter(f"{r['reason']} ({'transient' if r['transient'] else 'real'})" for r in fails),
                 "reason")
    out += table("By step", Counter(f"{r['job']} / {r['step']}" for r in fails), "job / step")
    raised = {h: t for h, t in tune.items() if "timeout" in t}
    if raised:
        out += ("**Probe timeouts raised** (`host-tuning.json`, from the last 10 rows per host; most "
                f"{CAP['timeout']} s and {CAP['tries']} tries):\n\n| host | timeout | tries |\n|---|---|---|\n"
                + "\n".join(f"| {h} | {t['timeout']} s | {t['tries']} |" for h, t in raised.items()) + "\n\n")
    last = [h for h, t in tune.items() if t.get("demote")]
    if last:            # FEAT-350
        out += (f"**Mirrors tried last** (`host-tuning.json`: every try failed in their last {DEMOTE['runs']} runs "
                f"among the last {DEMOTE['window']}): {', '.join(last)}\n\n")
    return out


def git(*args, cwd, check=True):
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and p.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {p.stderr.strip()}")
    return p


def save_row(row: dict, repo_dir: str = ROOT) -> tuple:
    """append `row` to the metrics branch and push; -> (all rows, tuning). Builds run one at a time, but a push can
    still race a re-run's: fetch, add, push, three times"""
    for k in range(3):
        d = tempfile.mkdtemp(prefix="metrics-")
        if git("fetch", "origin", BRANCH, cwd=repo_dir, check=False).returncode == 0:
            git("worktree", "add", "--detach", d, "FETCH_HEAD", cwd=repo_dir)
        else:                                    # the first row ever: an orphan branch
            git("worktree", "add", "--detach", d, cwd=repo_dir)
            git("checkout", "--orphan", "metrics-new", cwd=d)
            git("rm", "-rfq", ".", cwd=d)
        path = os.path.join(d, LOG)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        rows = read_rows(path)
        tune = tuning(rows)
        with open(os.path.join(d, TUNING), "w", encoding="utf-8") as f:
            json.dump(tune, f, indent=2)
        with open(os.path.join(d, "README.md"), "w", encoding="utf-8") as f:
            f.write("# Build pack failures\n\nWritten by `tools/ci/build_failures.py record` on every Build "  # FEAT-314
                    f"pack attempt; the rows are in `{LOG}`.\n\n" + summary_md(rows, tune))
        git("add", LOG, TUNING, "README.md", cwd=d)
        git("-c", "user.name=github-actions[bot]", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit", "-qm", f"metrics: {row['pack']} run {row['run_id']} attempt {row['attempt']}: {row['outcome']}",
            cwd=d)
        pushed = git("push", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=d, check=False).returncode == 0
        git("worktree", "remove", "--force", d, cwd=repo_dir, check=False)
        if pushed:
            return rows, tune
        time.sleep(5 * (k + 1))
    raise RuntimeError("could not push the metrics branch")


# ---------------------------------------------------------------- commands


def write_summary(text: str):
    print(text, flush=True)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def pack_name() -> str:
    sys.path.insert(0, HERE)
    import build_pack_ci
    try:
        return build_pack_ci.from_env()["slug"]
    except build_pack_ci.Refused:
        return "(refused input)"


def retry_wait(attempt: int, refresh: bool, rand=random.random) -> int:
    """minutes before the re-run: WAITS[attempt], plus up to as much again at random for a Refresh packs build"""
    return WAITS[attempt] + (round(rand() * WAITS[attempt]) if refresh else 0)


def record(save=save_row, jobs=None, log_of=None, dispatch=None, rand=random.random) -> int:
    repo, run_id = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_RUN_ID"]
    attempt = int(os.environ.get("GITHUB_RUN_ATTEMPT", "1"))
    own = os.environ.get("OWN_JOB", "outcome")
    jobs = jobs if jobs is not None else attempt_jobs(repo, run_id, attempt)
    v = verdict(jobs, own, log_of or (lambda j: job_log(repo, j["id"])))
    pc = os.environ.get("BUILD_ON", "").strip() == "pc"
    fell = fallback_counts(os.environ.get("INLINE_DIR"))
    if v.pop("ok"):
        outcome = "fell back" if fell else "passed"
    elif v["transient"]:
        outcome = "retrying" if attempt < MAX_ATTEMPTS else "gave up"
    elif pc and attempt == 1 and v["reason"] not in PC_FINAL:
        outcome = "pc retry"
    else:
        outcome = "stopped"
    wait = retry_wait(min(attempt, max(WAITS)),
                      bool((os.environ.get("REFRESH_RUN") or "").strip()), rand)
    row = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "run_id": int(run_id), "pack": pack_name(),
           "attempt": attempt, **v, "outcome": outcome, "inline": inline_counts(os.environ.get("INLINE_DIR")),
           "fallbacks": fell, "mirrors": mirror_counts(os.environ.get("INLINE_DIR"))}
    head = {"passed": f"passed on attempt {attempt}",
            "fell back": f"passed on attempt {attempt}, on the last good copy of "
                         f"{', '.join(f'{n} item(s) from {h}' for h, n in fell.items())}",
            "retrying": f"**{v['reason']}** (transient) at {v['job']} / {v['step']}"
                        + (f", host `{v['host']}`" if v["host"] else "")
                        + f": re-running the failed jobs in {wait} min (attempt {attempt + 1} of {MAX_ATTEMPTS})",
            "pc retry": f"**{v['reason']}** at {v['job']} / {v['step']}: a real failure, but a build on Drew's PC "
                        f"gets one re-run whatever the cause: re-running the failed jobs in {wait} min (attempt 2)",
            "gave up": f"**{v['reason']}** (transient) at {v['job']} / {v['step']}"
                       + (f", host `{v['host']}`" if v["host"] else "") + f": still failing after {attempt} attempts; "
                       "no more retries",
            "stopped": f"**{v['reason']}** at {v['job']} / {v['step']}: a real failure, not retried. Fix the cause "
                       "and run it again"}[outcome]
    write_summary(f"### Outcome\n\n{head}.\n\n{inline.caps_md()} Job re-runs: at most "  # FEAT-314
                  f"{MAX_ATTEMPTS - 1}, after {' then '.join(str(w) for w in WAITS.values())} min"
                  + ("; a build on Drew's PC also gets one for a real cause on its first attempt" if pc else "") + ".\n")
    try:
        rows, tune = save(row)
        write_summary("### Build failures so far\n\n" + summary_md(rows, tune))
    except Exception as e:      # the metrics are a record, never the reason a retry does not happen
        print(f"::warning::metrics not saved: {e}")
    if outcome in RERUNS:
        (dispatch or (lambda: gh("workflow", "run", "build-pack-retry.yml", "-f", f"run_id={run_id}",
                                 "-f", f"attempt={attempt}", "-f", f"wait={wait}")))()
    elif outcome in ("stopped", "gave up"):
        print(f"::error::Build pack {outcome}: {v['reason']} at {v['job']} / {v['step']}"
              + (f" ({v['host']})" if v["host"] else ""))
    return 0


def retry(run_id: str, attempt: int, sleep=time.sleep, view=None, rerun=None, save=save_row, wait=None) -> int:
    """wait for run `run_id` to finish its attempt `attempt`, then `wait` minutes (WAITS[attempt] when not given: a
    hand retry or an older outcome job), then re-run its failed jobs,
    unless someone re-ran it by hand meanwhile; a re-run call that still fails is logged (rerun_failed)"""
    repo = os.environ["GITHUB_REPOSITORY"]
    view = view or (lambda: json.loads(gh("api", f"repos/{repo}/actions/runs/{run_id}")))
    rerun = rerun or (lambda: gh("run", "rerun", run_id, "--failed", "--repo", repo, retry_4xx=False))
    if not str(view().get("path", "")).endswith("build-pack.yml"):
        print(f"run {run_id} is not a Build pack run: not re-run")
        return 2
    for _ in range(40):                          # the outcome job ends a few seconds after it starts this one
        r = view()
        if r["status"] == "completed":
            break
        sleep(30)
    else:
        print(f"run {run_id} still {r['status']} after 20 min: not re-run")
        return 1
    wait = WAITS[attempt] if wait is None else wait
    print(f"run {run_id} attempt {attempt} finished ({r['conclusion']}); waiting {wait} min", flush=True)
    sleep(wait * 60)
    r = view()
    if r.get("run_attempt") != attempt or r["status"] != "completed" or r["conclusion"] == "success":
        print(f"run {run_id} is now attempt {r.get('run_attempt')} ({r['status']}, {r.get('conclusion')}): "
              "someone re-ran it already, nothing to do")
        return 0
    try:
        rerun()
    except RuntimeError as e:
        return rerun_failed(run_id, attempt, r, str(e), view, save)
    print(f"re-ran the failed jobs of run {run_id} (attempt {attempt + 1})")
    return 0


def rerun_failed(run_id: str, attempt: int, r: dict, err: str, view, save) -> int:
    """the re-run call still failed after its tries: unless GitHub started the re-run anyway (an error after it
    acted), a summary line, a `retry failed` row with the same attempt as its `retrying` row, and a red run"""
    try:
        started = (view().get("run_attempt") or 0) > attempt
    except RuntimeError:
        started = False
    if started:
        print(f"the re-run call failed ({err}), but run {run_id} is on attempt {attempt + 1}: it started")
        return 0
    step = "re-run the failed jobs"
    c = classify(step, err)
    row = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "run_id": int(run_id),
           "pack": str(r.get("display_title", "")).removeprefix("Build pack "), "attempt": attempt, "job": "retry",
           "step": step, **c, "host": "api.github.com", "duration_s": None, "outcome": "retry failed", "inline": {}}
    write_summary(f"### Retry failed\n\nThe re-run of run {run_id} attempt {attempt} did not start: **{c['reason']}** "
                  f"({err}). Re-run it by hand: `gh run rerun {run_id} --failed`.\n")
    try:
        save(row)
    except Exception as e:      # the row is a record; the red run and the summary still say it
        print(f"::warning::metrics not saved: {e}")
    print(f"::error::Build pack retry failed: run {run_id} attempt {attempt} was not re-run: {err}")
    return 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("record")
    r = sub.add_parser("retry")
    r.add_argument("--run-id", default=os.environ.get("RETRY_RUN_ID"))
    r.add_argument("--attempt", default=os.environ.get("RETRY_ATTEMPT", ""))
    r.add_argument("--wait", default=os.environ.get("RETRY_WAIT", ""), help="minutes before the re-run (FEAT-703)")
    s = sub.add_parser("summary")
    s.add_argument("--file", default=LOG)
    a = ap.parse_args(argv)
    if a.cmd == "record":
        return record()
    if a.cmd == "retry":
        if not (a.run_id or "").isdigit() or not str(a.attempt).isdigit() or int(a.attempt) not in WAITS:
            print(f"run id must be digits and attempt one of {sorted(WAITS)}")
            return 2
        if a.wait and not (a.wait.isdigit() and int(a.wait) <= 2 * max(WAITS.values())):
            print(f"wait must be whole minutes, at most {2 * max(WAITS.values())}")
            return 2
        return retry(a.run_id, int(a.attempt), wait=int(a.wait) if a.wait else None)
    rows = read_rows(a.file)
    print(summary_md(rows, tuning(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
