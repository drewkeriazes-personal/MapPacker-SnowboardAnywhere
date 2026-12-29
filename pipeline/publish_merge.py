"""FEAT-272: decide whether a publish PR releases its draft and merges itself (design section 3 and 4).

    python pipeline/publish_merge.py ready <pr>     refresh onto main, release the draft then merge, wait, or refuse
    python pipeline/publish_merge.py pure <pr>      print true when it is a publish PR changing only the publish file set
    python pipeline/publish_merge.py closed <pr>    merged: publish a draft still unpublished; unmerged: delete it
                                                    and the publish/ branch
    python pipeline/publish_merge.py sweep          the schedule and a manual run: no PR of its own; `closed` for the
                                                    recently closed publish PRs (BUG-168: there is no closed event)
    python pipeline/publish_merge.py accept         FEAT-698: re-run publish-check where a maintainer accepted a big
                                                    change (accept-change.yml, the workflow token; not the App's)

Every run but `pure` and `accept` then does `ready` for each open `publish/` PR labelled `automerge` (advance_open), so a PR whose own run
was dropped from the queue, or that waited on the activity log or a check still running, is picked up again.

`ready` merges only a `publish/<slug>-v<N>` PR from this repo (not a fork) into main, labelled `publish` and
`automerge`, whose latest `automerge` label came from a maintainer (.github/maintainers.txt, main's copy) or from
the App (PUBLISH_APP_LOGIN) on a PR whose `Run:` line names a run a maintainer started (BUG-167: its first attempt,
when build-pack-retry.yml re-ran it; FEAT-342: or a run the workflow token started for a Refresh packs run a
maintainer started, the PR's `Refresh:` line); with no push to the branch
after that label (GitHub's activity log) except the App's own refresh; changing only the publish file set and in
catalog.json only <slug> v<N>, at this repo's release url; with every check run on the head success or skipped and
`publish-check` success. Then it re-checks the release `<slug>/v<N>` (FEAT-271; the branch keeps `-v<N>`), publishes it if it is still a draft (a rollback's release
is already out), and squash-merges pinned to the head it checked (a branch that moved stops it, no retry). Any gh
failure or missing data waits or refuses, never merges. A refusal comments on the PR once per reason (counting
only the tool's own comments). Env: GITHUB_REPOSITORY, PUBLISH_APP_LOGIN, GITHUB_RUN_ID (this run's jobs don't count as
checks); gh signed in with the App token, run from a full-history checkout of main.
Trust assumption: GitHub's server-side push record is accurate and only this workflow holds the App's token, so a
push by the App after the label is the refresh."""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time
from datetime import datetime
from typing import Callable
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import big_change  # noqa: E402
from publish_check import changed_entries  # noqa: E402
from publish_pack import REPO, RESORTS_REPO, all_entries, asset_url, maintainers, run, update_catalog  # noqa: E402
from releases import INDEX, list_releases, release_tag, write_index  # noqa: E402

SLUG = r"[a-z0-9][a-z0-9-]*"
BRANCH = re.compile(rf"^publish/({SLUG})-v([1-9][0-9]*)$")
RUN_LINE = re.compile(r"^Run: https://github\.com/([^/\s]+/[^/\s]+)/actions/runs/(\d+)\s*$", re.M)
GOOD = ("success", "skipped")
BUILD_WORKFLOW = ".github/workflows/build-pack.yml"   # FEAT-245: the only workflow whose publish PRs the App labels
REFRESH_LINE = re.compile(r"^Refresh: https://github\.com/([^/\s]+/[^/\s]+)/actions/runs/(\d+)\s*$", re.M)
REFRESH_WORKFLOW = ".github/workflows/refresh-packs.yml"   # FEAT-342: starts Build pack runs as the workflow token
BOT = "github-actions[bot]"           # the triggering actor of a run the workflow token started
REFRESH_SLACK_S = 600                 # a build counts as the refresh's when created while it ran, or 10 min after
RETRY_WORKFLOW = ".github/workflows/build-pack-retry.yml"   # FEAT-314: re-runs a Build pack run's failed jobs
RETRY_SLACK_S = 600                   # an attempt counts as the retry's when it began while that ran, or 10 min after
REQUIRED = "publish-check"            # the check that downloads the draft zip and lints it: must be success
SELF_JOBS = {"publish-merge", "accept-change"}   # job names whose own check runs never count (FEAT-698: the second's
                                                 # sits on the PR's head and is still running when it starts this one)
PREFIX = "[publish-merge]"
UNTRUSTED = "refuse: the automerge label is not trusted"
sleep = time.sleep


# --- pure ----------------------------------------------------------------------------------------------------------

def publish_file_patterns(slug: str) -> list[str]:
    return ["catalog.json", "RELEASES.md", f"reports/{slug}.md", f"resorts/{slug}/**", f"manifests/{slug}.json"]


def parse_branch(ref: str) -> tuple[str, int] | None:
    m = BRANCH.match(ref or "")
    return (m.group(1), int(m.group(2))) if m else None


def files_ok(files: list[str], slug: str) -> bool:
    """every path is in the publish file set; an empty list, or a path with `..`, `\\` or an empty part, is not"""
    pats = publish_file_patterns(slug)
    exact, dirs = {p for p in pats if not p.endswith("/**")}, [p[:-2] for p in pats if p.endswith("/**")]

    def ok(f):
        if "\\" in f or any(part in ("", ".", "..") for part in f.split("/")):
            return False
        return f in exact or any(f.startswith(d) for d in dirs)
    return bool(files) and bool(re.fullmatch(SLUG, slug)) and all(ok(f) for f in files)


def last_label(events: list[dict], label: str) -> dict | None:
    evs = [e for e in events if e.get("event") == "labeled" and (e.get("label") or {}).get("name") == label]
    return sorted(evs, key=lambda e: e.get("created_at") or "")[-1] if evs else None


def _is(login, logins) -> bool:
    return bool(login) and login.lower() in {m.lower() for m in logins}


def label_ok(events: list[dict], label: str, maintainers: set[str], app_login: str, body: str,
             run_actor: Callable[[int], str | None], repo: str | None = None) -> bool:
    """the latest `labeled` event for `label` was by a maintainer, or by `app_login` on a PR whose body has exactly
    one `Run:` line (in `repo`, when given) whose run `run_actor` says a maintainer started"""
    ev = last_label(events, label)
    if not ev or not ev.get("created_at"):
        return False
    who = (ev.get("actor") or {}).get("login")
    if _is(who, maintainers):
        return True
    runs = set(RUN_LINE.findall(body or ""))
    if not app_login or who != app_login or len(runs) != 1:
        return False
    run_repo, run_id = runs.pop()
    if repo and run_repo.lower() != repo.lower():
        return False
    try:
        return _is(run_actor(int(run_id)), maintainers)
    except (Exception, SystemExit):
        return False


def build_run_actor(run: dict, retry_runs: Callable[[dict], list[dict]] | None = None,
                    maint: set[str] | None = None) -> str | None:
    """FEAT-245: who started `run` (the API's workflow run), only when it is the build-pack workflow dispatched on
    main. A copy of the workflow changed on another branch can read the App's secrets, so a run from anywhere else
    never vouches for a PR, even one a maintainer started. BUG-167: an attempt build-pack-retry.yml re-ran is who
    started the first attempt (retried_run_actor)."""
    if run.get("path") != BUILD_WORKFLOW or run.get("head_branch") != "main" or run.get("event") != "workflow_dispatch":
        return None
    who = (run.get("triggering_actor") or {}).get("login")
    return retried_run_actor(run, retry_runs, maint) if who == BOT and (run.get("run_attempt") or 1) > 1 else who


def retry_vouches(run: dict, retry: dict, maint: set[str]) -> bool:
    """BUG-167: `retry` (the API's workflow run) is the Build pack retry workflow on main, dispatched by the workflow
    token (Build pack's outcome job) or a maintainer, for `run`, and `run`'s latest attempt began while it ran (from
    its start to its last update, plus RETRY_SLACK_S): the one way the bot re-runs a build"""
    if (retry.get("path") != RETRY_WORKFLOW or retry.get("head_branch") != "main"
            or retry.get("event") != "workflow_dispatch"
            or retry.get("display_title") != f"Retry Build pack run {run.get('id')}"):
        return False
    by = (retry.get("triggering_actor") or {}).get("login")
    if by != BOT and not _is(by, maint):
        return False
    try:
        start, end, began = _time(retry["created_at"]), _time(retry["updated_at"]), _time(run["run_started_at"])
        return _time(run["created_at"]) <= start <= began and (began - end).total_seconds() <= RETRY_SLACK_S
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def retried_run_actor(run: dict, retry_runs: Callable[[dict], list[dict]] | None = None,
                      maint: set[str] | None = None) -> str | None:
    """BUG-167: a Build pack run whose latest attempt the workflow token started (build-pack-retry.yml's `gh run rerun`
    makes the bot its triggering actor) is vouched for by who started its first attempt (`actor`), only when a retry
    run vouches for that attempt (retry_vouches); otherwise, as before, by the bot, who is no maintainer. A first
    attempt the bot started too (FEAT-342's Refresh packs) stays the bot's."""
    first = (run.get("actor") or {}).get("login")
    if not first or first == BOT:
        return BOT
    try:
        retries = (retry_runs or fetch_retry_runs)(run)
        maint = maintainers() if maint is None else maint
    except (Exception, SystemExit):
        return BOT
    return first if any(retry_vouches(run, r, maint) for r in retries) else BOT


def refresh_run_actor(build: dict, refresh: dict) -> str | None:
    """FEAT-342: who started `refresh` (the API's workflow run), only when it is refresh-packs.yml dispatched on main
    and the build run `build` was created while it ran (from its attempt's start to its last update, plus
    REFRESH_SLACK_S): Refresh packs starts its builds in its one step, so a later build can't borrow an old refresh"""
    if refresh.get("path") != REFRESH_WORKFLOW or refresh.get("head_branch") != "main" or             refresh.get("event") != "workflow_dispatch":
        return None
    start, end, made = refresh.get("run_started_at") or refresh.get("created_at"), refresh.get("updated_at"),         build.get("created_at")
    try:
        if not (_time(start) <= _time(made) and (_time(made) - _time(end)).total_seconds() <= REFRESH_SLACK_S):
            return None
    except (TypeError, ValueError, AttributeError):
        return None
    return (refresh.get("triggering_actor") or {}).get("login")


def vouching_actor(build: dict, body: str, get_run: Callable[[int], dict], repo: str | None = None) -> str | None:
    """who vouches for a publish PR's build run `build`: build_run_actor, or, for a run the workflow token started
    (BOT), the maintainer behind the one `Refresh:` run the PR body names (in `repo`, when given)"""
    who = build_run_actor(build)
    if who != BOT:
        return who
    refs = set(REFRESH_LINE.findall(body or ""))
    if len(refs) != 1:
        return None
    ref_repo, ref_id = refs.pop()
    if repo and ref_repo.lower() != repo.lower():
        return None
    return refresh_run_actor(build, get_run(int(ref_id)))


def _time(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def activity_complete(activity: list[dict], label_time: str, head_sha: str) -> bool:
    """the branch's activity log covers the label: some entry is at or before it, and the newest one left the branch
    at `head_sha` (else the log is stale or cut short)"""
    try:
        acts = sorted(activity, key=lambda a: _time(a["timestamp"]))
        return bool(acts) and _time(acts[0]["timestamp"]) <= _time(label_time) and acts[-1].get("after") == head_sha
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def pushes_after_label_ok(activity: list[dict], label_time: str, app_login: str) -> bool:
    """no entry in the branch's activity log (push, force_push, branch_deletion, ...) at or after `label_time` by
    anyone but `app_login`; a branch_creation at the label's second is before it (a PR needs its branch first)"""
    try:
        t = _time(label_time)
        for a in activity:
            ts, who = _time(a["timestamp"]), (a.get("actor") or {}).get("login")
            if app_login and who == app_login:
                continue
            if ts > t or (ts == t and a.get("activity_type") != "branch_creation"):
                return False
        return True
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def rebase_catalog(base: dict, pr: dict, main: dict) -> dict:
    """main's catalog plus the entries the PR changed against base (test packs stay in the test list)"""
    out = main
    for e in changed_entries(base, pr):
        out = update_catalog(out, e, test=any(e is t for t in pr.get("test", [])))
    return out


def catalog_problem(base: dict, head: dict, slug: str, version: int, repo: str) -> str | None:
    """None when head only adds or changes <slug> v<version> against base, at this repo's release url"""
    gone = {e.get("slug") for e in all_entries(base)} - {e.get("slug") for e in all_entries(head)}
    if gone:
        return f"the catalog drops {', '.join(sorted(gone))}"
    changed = changed_entries(base, head)
    if not changed:
        return f"no change to {slug} in the catalog"
    other = [f"{e.get('slug')} v{(e.get('pack') or {}).get('version')}" for e in changed
             if e.get("slug") != slug or (e.get("pack") or {}).get("version") != version]
    if other:
        return f"the catalog changes {', '.join(other)}, not only {slug} v{version}"
    want = asset_url(slug, version, repo).lower()
    if any(str(e["pack"].get("url", "")).lower() != want for e in changed):
        return f"the {slug} entry's url is not {want}"
    return None


def decide(*, labels: list[str], files: list[str], branch: str, checks: list[dict], automerge_ok: bool,
           behind_main: bool) -> str:
    """"merge", "refresh", "wait" or "refuse: <why>"; checks are {"name", "conclusion"}"""
    parsed = parse_branch(branch)
    if not parsed:
        return f"refuse: {branch} is not a publish/<slug>-v<N> branch"
    if "publish" not in labels:
        return "refuse: no publish label"
    if not files_ok(files, parsed[0]):
        return f"refuse: it changes files outside the publish set ({', '.join(publish_file_patterns(parsed[0]))})"
    if "automerge" not in labels:
        return "wait"
    if not automerge_ok:
        return UNTRUSTED
    if behind_main:
        return "refresh"
    if not any(c.get("name") == REQUIRED and c.get("conclusion") == "success" for c in checks):
        return "wait"
    return "wait" if any(c.get("conclusion") not in GOOD for c in checks) else "merge"


# --- gh ------------------------------------------------------------------------------------------------------------

def gh(*args: str) -> str:
    return run(["gh", *args], cwd=REPO)


def api(path: str):
    return json.loads(gh("api", path))


def api_pages(path: str, key: str | None = None) -> list:
    """every page of a paginated list (gh prints the pages one after another)"""
    text, dec, out = gh("api", path, "--paginate").strip(), json.JSONDecoder(), []
    while text:
        page, end = dec.raw_decode(text)
        out += page[key] if key else page
        text = text[end:].lstrip()
    return out


def fetch_retry_runs(run: dict) -> list[dict]:
    """the Build pack retry runs dispatched on main since `run` was created (retried_run_actor checks each)"""
    repo = (run.get("repository") or {}).get("full_name") or os.environ["GITHUB_REPOSITORY"]
    since = quote(f">={run['created_at']}")
    return api_pages(f"repos/{repo}/actions/workflows/{os.path.basename(RETRY_WORKFLOW)}/runs"
                     f"?event=workflow_dispatch&branch=main&created={since}&per_page=100", "workflow_runs")


def catalog_at(repo: str, ref: str) -> dict:
    return json.loads(gh("api", f"repos/{repo}/contents/catalog.json?ref={ref}",
                         "-H", "Accept: application/vnd.github.raw+json"))


def release_created(tag: str) -> str | None:
    """when the release was created (ISO time), None when it can't be read"""
    try:
        return gh("release", "view", tag, "--json", "createdAt", "--jq", ".createdAt") or None
    except SystemExit:
        return None


def branch_head(repo: str, branch: str) -> str | None:
    """the branch's head sha, "" when the branch is gone (404), None when it can't be read"""
    try:
        return api(f"repos/{repo}/git/ref/heads/{quote(branch)}")["object"]["sha"]
    except SystemExit as e:
        return "" if "404" in str(e) or "Not Found" in str(e) else None
    except (KeyError, TypeError, ValueError):
        return None


def release_draft(tag: str) -> bool | None:
    """True for a draft, False for a published release, None when it can't be read"""
    try:
        return gh("release", "view", tag, "--json", "isDraft", "--jq", ".isDraft") == "true"
    except SystemExit:
        return None


def whoami(app_login: str) -> str | None:
    """the login comments are posted as: the App's in the workflow, else gh's signed-in user (None if unknown)"""
    if app_login:
        return app_login
    try:
        return gh("api", "user", "--jq", ".login") or None
    except SystemExit:
        return None


def say(n: int, repo: str, text: str, me: str | None) -> None:
    """comment `[publish-merge] text` on the PR, unless it is already the last such comment by `me` (anyone can
    post the prefix; with `me` unknown it always comments)"""
    body = f"{PREFIX} {text}"
    try:
        mine = [c.get("body") for c in api_pages(f"repos/{repo}/issues/{n}/comments") if me and
                (c.get("user") or {}).get("login") == me and str(c.get("body", "")).startswith(PREFIX)]
        if mine and mine[-1] == body:
            return print(f"already said: {body}")
        gh("pr", "comment", str(n), "--body", body)
    except SystemExit as e:
        print(f"warning: could not comment: {e}")


def checks_on(repo: str, sha: str) -> list[dict]:
    runs = api_pages(f"repos/{repo}/commits/{sha}/check-runs", key="check_runs")
    me = os.environ.get("GITHUB_RUN_ID")
    mine = lambda c: c.get("name") in SELF_JOBS or (me and f"/actions/runs/{me}/" in str(c.get("details_url")))
    return [{"name": c.get("name"), "conclusion": c.get("conclusion") if c.get("status") == "completed" else None}
            for c in runs if not mine(c)]


def assess(n: int, repo: str, pr: dict, app_login: str) -> tuple[str, dict]:
    """(decision, facts) for an open PR; raises (gh failure, odd data) when something can't be read"""
    labels = [lb["name"] for lb in pr.get("labels", [])]
    branch, sha = pr["head"]["ref"], pr["head"]["sha"]
    if (pr["head"].get("repo") or {}).get("full_name", "").lower() != repo.lower():
        return "refuse: the branch is in a fork, not this repo", {}
    if pr["base"]["ref"] != "main":
        return f"refuse: it targets {pr['base']['ref']}, not main", {}
    listed = api_pages(f"repos/{repo}/pulls/{n}/files")
    if len(listed) != pr.get("changed_files"):
        return f"refuse: listed {len(listed)} of its {pr.get('changed_files')} files", {}
    files = [f["filename"] for f in listed] + [f["previous_filename"] for f in listed if f.get("previous_filename")]
    trusted = False
    if "automerge" in labels:
        events = api_pages(f"repos/{repo}/issues/{n}/timeline")
        ref = f"refs/heads/{branch}"
        activity = [a for a in api_pages(f"repos/{repo}/activity?ref={quote(ref)}&per_page=100")
                    if a.get("ref") in (ref, branch)]
        ev, maint = last_label(events, "automerge"), maintainers()
        get_run = lambda i: json.loads(gh("api", f"repos/{repo}/actions/runs/{i}") or "{}")   # noqa: E731
        run_actor = lambda i: vouching_actor(get_run(i), pr.get("body") or "", get_run, repo)   # noqa: E731
        if not ev or not label_ok(events, "automerge", maint, app_login, pr.get("body") or "", run_actor, repo):
            who = ((ev or {}).get("actor") or {}).get("login")
            return f"{UNTRUSTED}: added by {who}, not a maintainer (nor by the App on a maintainer's run)", {}
        if not activity_complete(activity, ev["created_at"], sha):
            print(f"the activity log of {branch} does not reach {sha[:7]} or back to the label yet: next run")
            return "wait", {}
        if not pushes_after_label_ok(activity, ev["created_at"], app_login):
            return f"{UNTRUSTED}: someone other than the App pushed to {branch} after it", {}
        trusted = True
    cmp = json.loads(gh("api", f"repos/{repo}/compare/main...{sha}", "--jq",
                        "{behind_by: .behind_by, base: .merge_base_commit.sha}"))
    decision = decide(labels=labels, files=files, branch=branch, checks=checks_on(repo, sha), automerge_ok=trusted,
                      behind_main=cmp["behind_by"] > 0)
    parsed = parse_branch(branch)
    if not decision.startswith("refuse"):
        problem = catalog_problem(catalog_at(repo, cmp["base"]), catalog_at(repo, sha), *parsed, repo)
        decision = f"refuse: {problem}" if problem else decision
    return decision, {"slug": parsed and parsed[0], "version": parsed and parsed[1], "sha": sha, "branch": branch}


def refresh_branch(branch: str, sha: str, name: str, email: str, src: str = REPO, releases: list | None = None,
                   repo: str = RESORTS_REPO) -> str:
    """merge origin/main into `branch` at `sha` with catalog.json rebuilt by rebase_catalog and RELEASES.md rewritten
    from it and `releases` (list_releases records, read here when None; the PR's own draft counts as out), committed as
    `name <email>`, pushed to that branch (only a publish/ one); stops when the branch is no longer at `sha` and
    raises, pushing nothing, when the merge did not start (no MERGE_HEAD) or conflicts in any other file"""
    if not parse_branch(branch):
        raise SystemExit(f"refusing to push {branch}: not a publish branch")
    run(["git", "fetch", "origin", "main", f"+refs/heads/{branch}:refs/remotes/origin/{branch}"], cwd=src)
    if run(["git", "rev-parse", f"origin/{branch}"], cwd=src) != sha:
        return f"{branch} moved since it was checked: the next run looks again"
    tmp = tempfile.mkdtemp(prefix="publish-refresh-")
    wt, who = os.path.join(tmp, "wt"), ["-c", f"user.name={name}", "-c", f"user.email={email}"]
    try:
        run(["git", "worktree", "add", "--detach", wt, sha], cwd=src)
        base = run(["git", "merge-base", "origin/main", sha], cwd=wt)
        base_c, pr_c, main_c = (json.loads(run(["git", "show", f"{ref}:catalog.json"], cwd=wt))
                                for ref in (base, sha, "origin/main"))
        try:
            run(["git", *who, "merge", "--no-commit", "--no-ff", "origin/main"], cwd=wt)
        except SystemExit as e:       # a conflict (catalog.json and RELEASES.md are rewritten below) leaves MERGE_HEAD
            merge_error = e
        else:
            merge_error = None
        try:
            run(["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"], cwd=wt)
        except SystemExit:
            raise SystemExit(f"git merge of main did not start, nothing pushed: {merge_error}")
        with open(os.path.join(wt, "catalog.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(catalog := rebase_catalog(base_c, pr_c, main_c), f, indent=1)
            f.write("\n")
        slug, version = parse_branch(branch)
        write_index(os.path.join(wt, INDEX), list_releases(repo, run) if releases is None else releases, catalog,
                    repo, own=release_tag(slug, version))
        run(["git", "add", "catalog.json", INDEX], cwd=wt)
        if left := run(["git", "diff", "--name-only", "--diff-filter=U"], cwd=wt):
            raise SystemExit(f"conflicts with main outside catalog.json and {INDEX}: {left.split()}")
        run(["git", *who, "commit", "-q", "-m", f"{branch[8:]}: catalog refreshed onto main (FEAT-272)"], cwd=wt)
        run(["git", "push", "origin", f"HEAD:refs/heads/{branch}"], cwd=wt)
        return f"refreshed {branch} onto main: checks run again"
    finally:
        if os.path.isdir(wt):
            subprocess.run(["git", "worktree", "remove", "--force", wt], cwd=src, capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)


def refresh(repo: str, branch: str, sha: str, app_login: str) -> str:
    uid = api(f"users/{quote(app_login)}")["id"]
    return refresh_branch(branch, sha, app_login, f"{uid}+{app_login}@users.noreply.github.com", repo=repo)


def head_moved(n: int, repo: str, sha: str, err: SystemExit) -> bool:
    """the merge failed because the branch is no longer at `sha` (--match-head-commit)"""
    if "head branch was modified" in str(err).lower():
        return True
    try:
        return api(f"repos/{repo}/pulls/{n}")["head"]["sha"] != sha
    except (Exception, SystemExit):
        return False


def release_then_merge(n: int, repo: str, tag: str, sha: str, me: str | None) -> int:
    draft = release_draft(tag)        # re-read right before publishing
    if draft is None:
        say(n, repo, f"Not merging: can't read release {tag}", me)
        return 0
    try:
        if draft:
            gh("release", "edit", tag, "--draft=false")
    except SystemExit as e:           # no merge without a live release
        say(n, repo, f"Not merging: publishing release {tag} failed: {e}", me)
        return 1
    for attempt in range(4):
        try:
            gh("pr", "merge", str(n), "--squash", "--match-head-commit", sha)
            return 0
        except SystemExit as e:
            err = e
            if head_moved(n, repo, sha, e):
                say(n, repo, "Not merged: the branch moved after the check; the next run looks again", me)
                return 0
            if attempt < 3:
                sleep(20)
    say(n, repo, f"Release {tag} is published but the merge failed 4 times: {err}", me)
    return 1


SWEEP = 20     # how many recently closed PRs the sweep looks through for a publish PR with work left


def sweep(repo: str, skip: int | None = None) -> None:
    """BUG-168: no workflow runs on a PR's `closed` event (pull_request_target is blocked by default in public repos
    from 2026-12-02), so the schedule and each `ready` run do what `closed` would for the last SWEEP closed publish/
    PRs: a merged one's draft still unpublished whose tag main's catalog names is published, an unmerged one's draft
    and branch are deleted (closed() keeps its fail-closed rules and leaves a newer publish of the same version
    alone). Never raises: a failure here must not stop `ready`."""
    try:
        listed = api(f"repos/{repo}/pulls?state=closed&sort=updated&direction=desc&per_page={SWEEP}")[:SWEEP]  # page 1 only
    except (Exception, SystemExit) as e:
        return print(f"sweep: could not list closed PRs: {e}") or None
    for p in listed:
        if p.get("number") == skip or not parse_branch((p.get("head") or {}).get("ref", "")):
            continue
        try:
            closed(p["number"], repo)
        except (Exception, SystemExit) as e:
            print(f"sweep: #{p.get('number')}: {e}")


def ready(n: int, repo: str, app_login: str, sweep_closed: bool = True) -> int:
    pr = api(f"repos/{repo}/pulls/{n}")
    labels = [lb["name"] for lb in pr.get("labels", [])]
    if not parse_branch(pr["head"]["ref"]) and "publish" not in labels:
        return print(f"#{n} is not a publish PR") or 0
    if pr.get("state") != "open":
        return print(f"#{n} is {pr.get('state')}") or 0
    if sweep_closed:
        sweep(repo, skip=n)
    try:
        decision, facts = assess(n, repo, pr, app_login)
    except (Exception, SystemExit) as e:
        return print(f"wait: could not read #{n}: {e}") or 1
    print(f"#{n}: {decision}")
    me = whoami(app_login) if decision.startswith("refuse") or decision in ("refresh", "merge") else None
    if decision.startswith("refuse"):
        say(n, repo, f"Not merging: {decision.split(': ', 1)[1]}", me)
    elif decision == "refresh":
        if not app_login:
            return say(n, repo, "Not merging: behind main, and PUBLISH_APP_LOGIN is not set to refresh it", me) or 0
        try:
            print(refresh(repo, facts["branch"], facts["sha"], app_login))
        except SystemExit as e:
            say(n, repo, f"Not merging: the refresh onto main failed: {e}", me)
            return 1
    elif decision == "merge":
        return release_then_merge(n, repo, release_tag(facts["slug"], facts["version"]), facts["sha"], me)
    return 0


def delete_branch(repo: str, branch: str) -> None:
    """delete the remote publish/ branch of a closed, unmerged PR, so the next publish of the slug can push it again
    (deleting the draft frees its version number); only warns on failure"""
    if not parse_branch(branch):
        return print(f"not deleting {branch}: not a publish branch") or None
    try:
        gh("api", "-X", "DELETE", f"repos/{repo}/git/refs/heads/{branch}")
        print(f"deleted the branch {branch}")
    except SystemExit as e:
        print(f"warning: could not delete the branch {branch}: {e}")


def closed(n: int, repo: str) -> int:
    pr = api(f"repos/{repo}/pulls/{n}")
    parsed = parse_branch(pr["head"]["ref"])
    same_repo = (pr["head"].get("repo") or {}).get("full_name", "").lower() == repo.lower()
    if not parsed or not same_repo or pr["base"]["ref"] != "main":
        return print(f"#{n} is not a publish PR of this repo") or 0
    tag, branch = release_tag(*parsed), pr["head"]["ref"]
    if pr.get("merged"):
        draft = release_draft(tag)
        if not draft:
            return print(f"{tag}: {'no draft release' if draft is False else 'release not readable'}") or 0
        try:
            cat = catalog_at(repo, pr["merge_commit_sha"])
            if not any(e.get("slug") == parsed[0] and (e.get("pack") or {}).get("version") == parsed[1]
                       for e in all_entries(cat)):
                return print(f"main's catalog does not name {tag}: leaving the draft") or 1
            gh("release", "edit", tag, "--draft=false")
        except SystemExit as e:
            return print(f"{tag}: {e}") or 1
        return 0
    owner = repo.split("/")[0]
    try:
        if api_pages(f"repos/{repo}/pulls?state=open&head={owner}:{branch}"):
            return print(f"another open PR uses {branch}: keeping {tag} and the branch") or 0
    except SystemExit as e:
        return print(f"{tag}: can't tell whether another open PR uses {branch}, keeping both: {e}") or 1
    # BUG-168: the sweep comes back to this PR every run, and a deleted draft frees its version, so the next publish
    # of the slug can be pushing the same branch and draft again (draft, push, then PR: no open PR yet). Only what is
    # this PR's own goes: a draft made before it closed, a branch still at its head.
    closed_at = pr.get("closed_at")
    rc, draft = 0, release_draft(tag)
    if draft:
        made = release_created(tag)
        if not made or not closed_at or _time(made) > _time(closed_at):
            return print(f"{tag}: the draft is newer than #{n}'s close (or the dates can't be read): keeping it "
                         "and the branch") or 0
        try:
            gh("release", "delete", tag, "--yes")
        except SystemExit as e:
            rc = print(f"{tag}: {e}") or 1
    else:
        print(f"{tag}: {'no draft release' if draft is False else 'release not readable'}")
    head = branch_head(repo, branch)
    if head == "":
        print(f"{branch}: already deleted")
    elif head != pr["head"].get("sha"):
        print(f"{branch}: {'not readable' if head is None else 'moved since #' + str(n) + ' closed'}: keeping it")
    else:
        delete_branch(repo, branch)
    return rc


ADVANCE = 20   # how many open publish PRs each run looks at (one page, most recently updated first)


def is_publish_pr(p: dict, repo: str, label: str) -> bool:
    """a listed PR from this repo's publish/ branch into main that carries `label`"""
    head = p.get("head") or {}
    return (bool(parse_branch(head.get("ref", ""))) and (p.get("base") or {}).get("ref") == "main"
            and (head.get("repo") or {}).get("full_name", "").lower() == repo.lower()
            and label in [lb.get("name") for lb in p.get("labels") or []])


def advance_open(repo: str, app_login: str, skip: int | None = None) -> None:
    """`ready` for each open, same-repo, base-main publish/ PR labelled `automerge`, other than `skip` (the one this
    run already handled): GitHub keeps one pending run per concurrency group, so a PR's own run can be dropped, and a
    `wait` (activity log behind, a check still running) has no event of its own to come back on. One page of
    ADVANCE; each PR in its own try (a failure is printed and the next one runs); never raises."""
    try:
        listed = api(f"repos/{repo}/pulls?state=open&base=main&sort=updated&direction=desc&per_page={ADVANCE}")
    except (Exception, SystemExit) as e:
        return print(f"advance: could not list open PRs: {e}") or None
    for p in listed[:ADVANCE]:
        try:
            n = p.get("number")
            if n == skip or not is_publish_pr(p, repo, "automerge"):
                continue
            print(f"advance: #{n}")
            ready(n, repo, app_login, sweep_closed=False)
        except (Exception, SystemExit) as e:
            print(f"advance: #{p.get('number') if isinstance(p, dict) else p}: {e}")


# --- FEAT-698: the accept-change label re-runs publish-check ---------------------------------------------------------

MERGE_WORKFLOW = "publish-merge.yml"
POLL_S, POLLS = 15, 40                # wait for the re-runs, 10 minutes in all


def rerun_due(check: dict, events: list[dict]) -> bool:
    """`check` (the API's check run) failed and the label came after it started: the check reads the label while it
    runs, so one added mid-run was missed too. The re-run starts after the label, so a label gives one re-run"""
    return (check.get("status") == "completed" and check.get("conclusion") == "failure"
            and _time(last_label(events, big_change.ACCEPT)["created_at"]) > _time(check["started_at"]))


def rerun_accepted(n: int, repo: str, sha: str, events: list[dict]) -> tuple[str, int] | None:
    """re-run the failed jobs of the Checks run whose publish-check failed on a big change before the label; returns
    (its run id, the attempt that failed), None when nothing was due. One run per PR and sweep: a PR's Checks runs
    share a concurrency group that cancels the one in progress, so a second re-run, or one of an old head, would
    cancel another"""
    due = next((c for c in api_pages(f"repos/{repo}/commits/{sha}/check-runs?check_name={REQUIRED}", "check_runs")
                if rerun_due(c, events) and any(a.get("title") == big_change.TITLE for a in
                                                api_pages(f"repos/{repo}/check-runs/{c['id']}/annotations"))), None)
    if not due:
        return None
    run_id = re.search(r"/actions/runs/(\d+)/", due["details_url"])[1]
    r = api(f"repos/{repo}/actions/runs/{run_id}")
    if r["status"] != "completed":
        return print(f"#{n}: run {run_id} is still {r['status']}: its end starts this again")
    if api(f"repos/{repo}/pulls/{n}")["head"]["sha"] != sha:
        return print(f"#{n}: the branch moved: its new head has Checks of its own")
    try:
        gh("run", "rerun", run_id, "--failed", "--repo", repo)
    except SystemExit:                # someone clicked Re-run first: fine
        if api(f"repos/{repo}/actions/runs/{run_id}")["run_attempt"] <= r["run_attempt"]:
            raise
    print(f"#{n}: re-ran the failed jobs of run {run_id}")
    return run_id, r["run_attempt"]


def wait_reruns(repo: str, runs: dict[str, int]) -> None:
    """until each run {id: the attempt before} has finished a later attempt, POLLS * POLL_S at most"""
    for _ in range(POLLS):
        for run_id, before in list(runs.items()):
            r = api(f"repos/{repo}/actions/runs/{run_id}")
            if r["run_attempt"] > before and r["status"] == "completed":
                print(f"run {run_id}: {r['conclusion']}")
                del runs[run_id]
        if not runs:
            return
        sleep(POLL_S)
    print(f"still running: {', '.join(runs)}")


def accept(repo: str) -> int:
    """each open publish PR a maintainer labelled accept-change: rerun_accepted; then, for those labelled automerge,
    wait and start Publish merge, whether or not this sweep did the re-run (an earlier one may have died after it).
    Publish merge has no event of its own here: a run the workflow token started fires no workflow_run. 1 when
    something could not be read or re-run, after the other PRs had their turn"""
    rc, runs, merge = 0, {}, False
    maint = maintainers()
    for p in api_pages(f"repos/{repo}/pulls?state=open&base=main&per_page=100"):
        if not is_publish_pr(p, repo, big_change.ACCEPT):
            continue
        n = p["number"]
        try:
            events = api_pages(f"repos/{repo}/issues/{n}/timeline")
            if not big_change.accepted(events, maint):
                print(f"#{n}: {big_change.ACCEPT} was not added by a maintainer")
                continue
            automerge = is_publish_pr(p, repo, "automerge")
            merge = merge or automerge
            rerun = rerun_accepted(n, repo, p["head"]["sha"], events)
            if rerun and automerge:
                runs[rerun[0]] = rerun[1]
        except (Exception, SystemExit) as e:
            print(f"::error::#{n}: {' '.join(str(e).split())}")
            rc = 1
    try:
        wait_reruns(repo, runs)
    except (Exception, SystemExit) as e:
        print(f"::error::waiting for the re-runs: {' '.join(str(e).split())}")
        rc = 1
    if merge:
        gh("workflow", "run", MERGE_WORKFLOW, "--ref", "main", "--repo", repo)
        print("started Publish merge")
    return rc


def pure(n: int, repo: str) -> bool:
    """a `publish`-labelled publish/<slug>-v<N> PR whose every changed path (renames count both names) is in the
    publish file set: the Claude reviewer has nothing to review there. Anything unreadable or odd is False."""
    try:
        pr = api(f"repos/{repo}/pulls/{n}")
        parsed = parse_branch(pr["head"]["ref"])
        if not parsed or "publish" not in [lb["name"] for lb in pr.get("labels", [])]:
            return False
        if (pr["head"].get("repo") or {}).get("full_name", "").lower() != repo.lower() or pr["base"]["ref"] != "main":
            return False
        listed = api_pages(f"repos/{repo}/pulls/{n}/files")
        if len(listed) != pr.get("changed_files"):
            return False
        files = [f["filename"] for f in listed] + [f["previous_filename"] for f in listed if f.get("previous_filename")]
        return files_ok(files, parsed[0])
    except (SystemExit, KeyError, TypeError, ValueError):
        return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=["ready", "closed", "pure", "sweep", "accept"])
    ap.add_argument("pr", type=int, nargs="?")
    a = ap.parse_args(argv)
    if (a.pr is None) != (a.action in ("sweep", "accept")):
        ap.error("ready, closed and pure take a PR number; sweep and accept take none")
    repo = os.environ.get("GITHUB_REPOSITORY") or RESORTS_REPO
    if a.action == "pure":
        print("true" if pure(a.pr, repo) else "false")
        return 0
    if a.action == "accept":
        return accept(repo)
    app_login = os.environ.get("PUBLISH_APP_LOGIN", "")
    try:              # the run's own PR first; its exit code is the run's
        if a.action == "closed":
            rc = closed(a.pr, repo)
        elif a.action == "ready":
            rc = ready(a.pr, repo, app_login)
        else:
            sweep(repo)
            rc = 0
    except (Exception, SystemExit) as e:
        print(f"#{a.pr}: {e}")
        rc = 1
    advance_open(repo, app_login, skip=a.pr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
