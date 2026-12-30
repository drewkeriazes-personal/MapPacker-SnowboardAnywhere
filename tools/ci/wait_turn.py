"""Wait for this run's turn among the build-pack runs (FEAT-245): N builds at a time (FEAT-342), the rest queue in order.

    python tools/ci/wait_turn.py [--wait slots|lane|both] [--workflow build-pack.yml] [--slots N] [--poll 60]
                                 [--max-wait 330]

GitHub's `concurrency` keeps only one pending run per group and cancels an older pending one when a newer one
arrives, so it cannot hold a queue of more than one. Instead every run starts at once and this waits while any
run of the same workflow that started earlier (its current attempt's `run_started_at`, then the id) has not
completed; with --slots N (FEAT-342, Refresh packs) it waits while N or more of them have not, so N build at once.
--slots defaults to the BUILD_SLOTS environment variable (build-pack.yml passes the repo variable), else 1: one
at a time, as before. The oldest run never waits, so the queue always moves. The workflow runs it again at the start of the
build job, so "Re-run failed jobs", which skips a queue job that passed, still waits its turn. Reads the runs with `gh api` (GH_TOKEN; actions: read), for GITHUB_REPOSITORY and
GITHUB_RUN_ID. Gives up after --max-wait minutes with exit 1 (a job may run 6 hours at most).

Drew's PC (build_on pc, BUILD_ON in the environment) has no slot: the runner `sba-pc` is one machine and GitHub
gives it one job at a time, holding the rest in its own queue (24 hours) while it is busy or offline, so a PC run
never waits here, and a cloud run does not count the runs ahead of it whose build job is on the PC (its labels name
sba-pc; a run whose build job does not exist yet, or whose jobs can't be read, counts). So a PC build waiting for
an offline PC holds no cloud build back.

The data-host lane (FEAT-703, --wait lane or both): Refresh packs starts each build with HOST_AFTER, the run
HOST_SLOTS starts back, and this waits while that run's latest attempt is before or in its host phase (the probe
to the end of the build job's fetch), so at most HOST_SLOTS builds of a refresh call the data hosts at once. The
probe job's first step and the build job's "still my turn" both wait, so a re-run of either waits its lane again.
A PC run waits its lane too (its probe is on the free runner with the rest); only the slot wait skips it. No
HOST_AFTER (a hand build): no wait. A run that is gone (404) is past; one that can't be read keeps the wait until
--max-wait, and then the build goes on with a warning: the lane is a courtesy to the hosts, never a reason to fail.

API calls: every waiting build looks once a minute and all of them, with every other workflow here, share one hourly
limit. So a look is one list call, and a run's jobs are read only while they could end the wait, every ASK_EVERY
looks, until its build job shows where it runs. When the limit is used up anyway, both waits sleep until it resets.
"""
import argparse, json, os, subprocess, sys, time
from typing import Callable

ACTIVE = ("queued", "in_progress", "waiting", "requested", "pending")
PC_LABEL = "sba-pc"
GONE = "gone"             # host_jobs' answer for a run GitHub does not have (404)
ASK_EVERY = 5             # looks between two reads of the jobs of a run whose build job does not exist yet
RESET_MARGIN_S = 5        # past the reset time, for clocks that differ


class RateLimited(RuntimeError):
    """GitHub refused a call because the API limit is used up"""


def gh_api(*args: str) -> subprocess.CompletedProcess:
    p = subprocess.run(["gh", "api", *args], capture_output=True, text=True)
    if p.returncode and "rate limit" in p.stderr.lower():
        raise RateLimited(p.stderr.strip())
    return p


def until_reset(poll: int) -> float:
    """seconds until the used-up hourly limit resets; `poll` when GitHub doesn't say (a secondary limit)"""
    p = subprocess.run(["gh", "api", "rate_limit", "--jq", ".resources.core | select(.remaining == 0) | .reset"],
                       capture_output=True, text=True)
    reset = p.stdout.strip()
    return max(poll, int(reset) - time.time() + RESET_MARGIN_S) if not p.returncode and reset.isdigit() else poll


def limit_wait(poll: int, left: float) -> float:
    """how long to sleep on a used-up limit: to its reset, but not past the `left` seconds of --max-wait"""
    s = min(until_reset(poll), max(poll, left))
    print(f"GitHub's API limit is used up: looking again in {s / 60:.0f} min", flush=True)
    return s


def order(r: dict, own: dict | None = None) -> tuple:
    """a run's place in the queue: when its current attempt started (`run_started_at`, which a re-run resets, so
    a re-run of an old run queues behind the builds in flight), then its id; the id alone when either run has no
    start time"""
    if own is not None and not (r.get("run_started_at") and own.get("run_started_at")):
        return ("", int(r["id"]))
    return (r.get("run_started_at") or "", int(r["id"]))


def slots_from(value, default: int = 1) -> int:
    """the slot count from --slots or BUILD_SLOTS: a whole number of at least 1; empty or anything else is `default` (an
    unset repo variable reaches the step as an empty string)"""
    try:
        return max(1, int(str(value).strip()))
    except (TypeError, ValueError):
        return default


def blocking(runs: list, own_id: int) -> list:
    """the runs ahead of `own_id`: not completed and started before it, oldest first"""
    own = next((r for r in runs if int(r["id"]) == own_id), {"id": own_id})
    key = lambda r: order(r, own)   # noqa: E731
    ahead = [r for r in runs if int(r["id"]) != own_id and r.get("status") in ACTIVE and key(r) < key(own)]
    return sorted(ahead, key=key)


def gh_runs(repo: str, workflow: str) -> list:
    """this workflow's newest 100 runs, in one call, so no run is missed while it moves from one status to the next.
    shortcut: a re-run of a run older than those is not seen and takes no slot; revisit if 100 builds start within
    --max-wait"""
    for k in range(3):     # FEAT-314: GitHub's API answers 502 at times (bigsky, run 43573684184)
        p = gh_api(f"repos/{repo}/actions/workflows/{workflow}/runs?per_page=100",
                   "--jq", ".workflow_runs[] | {id, status, run_number, html_url, run_started_at}")
        if not p.returncode:
            return [json.loads(line) for line in p.stdout.splitlines() if line.strip()]
        if k < 2:
            print(f"gh api failed, trying again in 15 s: {p.stderr.strip()}", flush=True)
            time.sleep(15)
    raise RuntimeError(f"gh api failed: {p.stderr.strip()}")


def gh_on_pc(repo: str, run_id) -> bool | None:
    """whether the run's build job is on Drew's PC (its labels); None while it has no build job or can't be read"""
    jobs = host_jobs(repo, run_id)
    build = next((j for j in jobs if j.get("name") == "build"), None) if isinstance(jobs, list) else None
    return PC_LABEL in (build.get("labels") or []) if build else None


def host_jobs(repo: str, run_id):
    """the jobs of the run's latest attempt; GONE for a 404; None when they can't be read"""
    p = gh_api(f"repos/{repo}/actions/runs/{run_id}/jobs")
    if p.returncode:
        return GONE if "HTTP 404" in p.stderr else None
    try:
        return json.loads(p.stdout)["jobs"]
    except (ValueError, KeyError):
        return None


def past_hosts(jobs) -> bool:
    """the run is past its host phase: gone, every job completed, or its build job done or past its fetch step"""
    if jobs == GONE:
        return True
    if not jobs:
        return False
    if all(j.get("status") == "completed" for j in jobs):
        return True
    build = next((j for j in jobs if j.get("name") == "build"), None)
    return bool(build) and (build.get("status") == "completed" or any(
        s.get("name") == "fetch" and s.get("status") == "completed" for s in build.get("steps") or []))


def wait_lane(after: str, jobs_of: Callable, sleep: Callable, clock: Callable, poll: int, t0: float,
              max_wait: float) -> None:
    """wait until run `after` is past its host phase, or max_wait minutes since t0 have gone by (then go on, with a
    warning)"""
    said = False
    while True:
        limited = False
        try:
            if past_hosts(jobs_of(after)):
                break
        except RateLimited:
            limited = True
        left = max_wait * 60 - (clock() - t0)
        if left < 0:
            print(f"::warning::run {after} still not past the data hosts after {max_wait:.0f} min: going on")
            return
        if not said:
            print(f"waiting for run {after} to finish with the data hosts (my lane, FEAT-703)", flush=True)
            said = True
        sleep(limit_wait(poll, left) if limited else poll)
    waited = clock() - t0
    print("my lane is clear" + (f" after {waited / 60:.0f} min" if waited >= 60 else ""), flush=True)


def describe(r: dict) -> str:
    return f"#{r.get('run_number', '?')} ({r['status']}) {r.get('html_url', r['id'])}"


def main(argv=None, list_runs: Callable | None = None, sleep: Callable = time.sleep,
         clock: Callable = time.monotonic, on_pc: Callable | None = None, jobs_of: Callable | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--wait", choices=("slots", "lane", "both"), default="slots",
                    help="the build slots (default), the data-host lane (HOST_AFTER, FEAT-703), or both")
    ap.add_argument("--workflow", default="build-pack.yml", help="workflow file name (default build-pack.yml)")
    ap.add_argument("--slots", default=None,
                    help="builds that may run at once (default: the BUILD_SLOTS environment variable, else 1)")
    ap.add_argument("--poll", type=int, default=60, help="seconds between looks (default 60)")
    ap.add_argument("--max-wait", type=float, default=330, help="minutes to wait before giving up (default 330)")
    a = ap.parse_args(argv)
    repo = os.environ.get("GITHUB_REPOSITORY")
    own = os.environ.get("GITHUB_RUN_ID")
    if not repo or not own:
        print("GITHUB_REPOSITORY and GITHUB_RUN_ID must be set (this runs inside a workflow)")
        return 2
    own_id = int(own)
    t0 = clock()          # one --max-wait for the lane and the slots together: the job's timeout holds both
    after = (os.environ.get("HOST_AFTER") or "").strip()
    if a.wait != "slots" and after.isdigit():
        wait_lane(after, jobs_of or (lambda i: host_jobs(repo, i)), sleep, clock, a.poll, t0, a.max_wait)
    if a.wait == "lane":
        return 0
    # FEAT-385
    if (os.environ.get("BUILD_ON") or "").strip() == "pc":
        print("Drew's PC: no cloud slot; its runner takes one build at a time", flush=True)
        return 0
    slots = slots_from(a.slots if a.slots is not None else os.environ.get("BUILD_SLOTS"))
    if slots > 1:
        print(f"{slots} builds at a time", flush=True)
    list_runs = list_runs or (lambda: gh_runs(repo, a.workflow))
    on_pc = on_pc or (lambda i: gh_on_pc(repo, i))
    where = {}            # run id -> its build is on the PC, once known: a re-run builds where the run did
    ahead, last, look = [], None, 0
    while True:
        limited = False
        try:
            ahead = [r for r in blocking(list_runs(), own_id) if not where.get(r["id"])]
            if len(ahead) >= slots and look % ASK_EVERY == 0:
                for r in ahead:
                    if r["id"] not in where and (known := on_pc(r["id"])) is not None:
                        where[r["id"]] = known
                ahead = [r for r in ahead if not where.get(r["id"])]
            look += 1
        except RateLimited:
            limited = True
        waited = clock() - t0
        if not limited and len(ahead) < slots:
            print("my turn" + (f" after {waited / 60:.0f} min" if waited >= 60 else ""), flush=True)
            return 0
        ids = [r["id"] for r in ahead]
        if ids != last and not limited:
            at_once = f", {slots} at a time" if slots > 1 else ""
            print(f"waiting for {len(ahead)} earlier build(s){at_once}: " + ", ".join(describe(r) for r in ahead),
                  flush=True)
            last = ids
        left = a.max_wait * 60 - waited
        if left < 0:
            print(f"gave up after {a.max_wait:.0f} min with {len(ahead)} build(s) still ahead; run it again later")
            return 1
        sleep(limit_wait(a.poll, left) if limited else a.poll)


if __name__ == "__main__":
    sys.exit(main())
