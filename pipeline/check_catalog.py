"""FEAT-265: check catalog.json, every entry at once, against this repo and the published releases.

    python pipeline/check_catalog.py [--offline] [--deep] [--wait-drafts MIN] [--issue] [--catalog F] [--repo R]

publish_check.py checks the one entry a publish PR changes; this checks what a PR never sees: the whole catalog on
main, a release deleted or edited by hand, a key a script dropped. Run by .github/workflows/catalog.yml on each push
to main that changes catalog.json, weekly and by hand. It only reads: no release or tag is ever changed.

  schema    the keys publish_pack.catalog_entry writes, ints where the game expects them, `status` playable or
            preview (test packs: test), unique slugs (test packs: unique slug and format), `pack.sha256` 64 hex
            digits, `pack.url` this repo's release url, `resorts/<slug>/<slug>.json` and the `report` file present
            for each resort (test packs have neither)
  releases  release `<slug>/v<version>` is published, with `<slug>.zip` whose size is `pack.bytes` and whose
            GitHub digest is `pack.sha256` (no download: GitHub hashes every asset it stores; an asset with no
            digest is left to --deep). A token that can't push (the workflow's) does not list drafts, so a draft
            reads as missing; --wait-drafts re-lists once a minute while only missing releases are left (a
            hand-merged publish PR whose draft publish-merge's sweep releases within 15 minutes)
  --deep    downloads each zip and checks its size and sha256 itself (slow: every pack, one at a time)
  orphans   listed, never a failure: a slug with published releases and no catalog entry, and a resorts/<slug>/
            folder with no catalog entry (a source_only config, which is never built, is not one). Older versions of a
            listed slug are its history, and non-pack tags (the raw-data cache's raw/<folder>) are not packs
  --offline the schema checks only (no gh)
  --issue   on a failure, comment on the open `bug` issue titled TITLE, or open one; on a pass, say so on that issue
            (it stays open for a person to close). A new issue becomes a sub-issue of EPIC (an issue opened with
            the workflow's token starts no workflow, so add-to-project.yml never puts it on the board)
Prints `<slug>: <field>: <what>` per problem; exit 1 if there are any.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from publish_check import download, entry_problem, zip_problems  # noqa: E402
from publish_pack import RESORTS_REPO, asset_url, run  # noqa: E402
from releases import list_releases, parse_tag, release_tag  # noqa: E402
import paths  # noqa: E402

ENTRY_KEYS = ("slug", "name", "region", "country", "lonlat", "tier", "status", "pack", "report")
PACK_KEYS = ("version", "formatVersion", "build", "built", "pipeline", "bytes", "sha256", "url")
STATUSES = {"resorts": ("playable", "preview"), "test": ("test",)}
SHA256 = re.compile(r"[0-9a-f]{64}")
MISSING = "is missing or still a draft"
TITLE = "Catalog integrity check failed"
EPIC = 9                    # EPIC-16, on the board
MAX_BODY = 60000            # GitHub refuses an issue body or comment over 65,536 characters


def is_int(v) -> bool:
    return type(v) is int   # bool is an int subclass, and JSON true is no version


def entry_problems(e: dict, kind: str, repo_dir: str, repo: str) -> list[str]:
    """`<field>: <what>` for one entry of the catalog's `kind` list (resorts or test)"""
    if not isinstance(e, dict):
        return [f"entry: {e!r} is not an object"]
    pack = e.get("pack") if isinstance(e.get("pack"), dict) else {}
    out = [f"{k}: missing" for k in ENTRY_KEYS if k not in e]
    out += [f"pack.{k}: missing" for k in PACK_KEYS if k not in pack]
    if (bad := entry_problem(e)):
        return out + [bad]          # nothing below: the slug and version name paths and releases
    slug, version = e["slug"], pack["version"]
    if not is_int(pack.get("formatVersion")):
        out.append(f"pack.formatVersion: {pack.get('formatVersion')!r} is not an integer")
    if not is_int(pack.get("bytes")) or pack["bytes"] < 1:
        out.append(f"pack.bytes: {pack.get('bytes')!r} is not a positive integer")
    if not isinstance(pack.get("sha256"), str) or not SHA256.fullmatch(pack["sha256"]):
        out.append(f"pack.sha256: {pack.get('sha256')!r} is not 64 lowercase hex digits")
    want = asset_url(slug, version, repo)
    if str(pack.get("url")).lower() != want.lower():
        out.append(f"pack.url: the catalog says {pack.get('url')}, the release is {want}")
    if e.get("status") not in STATUSES[kind]:
        out.append(f"status: {e.get('status')!r} is not {' or '.join(STATUSES[kind])}")
    report = e.get("report")
    if kind == "test":
        if report is not None:
            out.append(f"report: {report!r} on a test pack, which has none")
        return out
    if not os.path.isfile(paths.config_path(slug, os.path.join(repo_dir, "resorts"))):
        out.append(f"slug: no resorts/{slug}/{slug}.json")
    if not isinstance(report, str) or os.path.normpath(report).startswith("..") or os.path.isabs(report) \
            or not os.path.isfile(os.path.join(repo_dir, report)):
        out.append(f"report: {report!r} is not a file in the repo")
    return out


def label(e, kind: str) -> str:
    """the name a problem line starts with: the slug, and for a test pack its format too"""
    if not isinstance(e, dict):
        return f"{kind} entry"
    pack = e.get("pack") if isinstance(e.get("pack"), dict) else {}
    return f"{e.get('slug')} (test, format {pack.get('formatVersion')})" if kind == "test" else str(e.get("slug"))


def schema_problems(catalog, repo_dir: str, repo: str) -> list[str]:
    if not isinstance(catalog, dict):
        return ["catalog: not a JSON object"]
    out = [] if is_int(catalog.get("formatVersion")) else \
        [f"catalog: formatVersion {catalog.get('formatVersion')!r} is not an integer"]
    for kind in ("resorts", "test"):
        entries = catalog.get(kind, [] if kind == "test" else None)
        if not isinstance(entries, list):
            out.append(f"catalog: {kind} is not a list")
            continue
        seen = set()
        for e in entries:
            out += [f"{label(e, kind)}: {p}" for p in entry_problems(e, kind, repo_dir, repo)]
            key = label(e, kind)
            if key in seen:
                out.append(f"{key}: slug: listed twice")
            seen.add(key)
    return out


def entries(catalog) -> list[tuple[str, dict]]:
    """(kind, entry) for each object in the catalog's resorts and test lists, whatever else is wrong with it"""
    if not isinstance(catalog, dict):
        return []
    return [(kind, e) for kind in ("resorts", "test") if isinstance(catalog.get(kind), list)
            for e in catalog[kind] if isinstance(e, dict)]


def valid_entries(catalog) -> list[tuple[str, dict]]:
    """(label, entry) for each entry whose slug and version can name a release"""
    return [(label(e, kind), e) for kind, e in entries(catalog)
            if isinstance(e.get("pack"), dict) and not entry_problem(e)]


def release_problems(catalog, releases: list[dict]) -> tuple[list[str], list[str]]:
    """(missing, other): `<label>: <field>: <what>` for each entry against the published release listing"""
    published = {r.get("tag_name"): r for r in releases if not r.get("draft")}
    missing, other = [], []
    for name, e in valid_entries(catalog):
        slug, pack = e["slug"], e["pack"]
        tag = release_tag(slug, pack["version"])
        r = published.get(tag)
        if r is None:
            missing.append(f"{name}: release: {tag} {MISSING}")
            continue
        asset = next((a for a in r.get("assets") or [] if a.get("name") == f"{slug}.zip"), None)
        if asset is None:
            other.append(f"{name}: release: {tag} has no {slug}.zip")
            continue
        if asset.get("size") != pack.get("bytes"):
            other.append(f"{name}: pack.bytes: the catalog says {pack.get('bytes')}, the asset is {asset.get('size')}")
        digest = asset.get("digest")
        if digest and digest != f"sha256:{pack.get('sha256')}":
            other.append(f"{name}: pack.sha256: the catalog says {pack.get('sha256')}, the asset is {digest}")
    return missing, other


def deep_problems(catalog, repo: str, fetch=download) -> list[str]:
    """each zip downloaded and hashed, one at a time (the temp folder goes with each)"""
    out = []
    for name, e in valid_entries(catalog):
        with tempfile.TemporaryDirectory() as tmp:
            try:
                out += [f"{name}: {p}" for p in zip_problems(e, fetch(e, repo, tmp))]
            except (subprocess.CalledProcessError, OSError) as err:
                out.append(f"{name}: download: {err}")
    return out


def orphans(catalog, releases: list[dict], repo_dir: str) -> list[str]:
    listed = {e.get("slug") for _, e in entries(catalog)}
    resorts = {e.get("slug") for kind, e in entries(catalog) if kind == "resorts"}
    versions = {}
    for r in releases:
        if not r.get("draft") and (p := parse_tag(r.get("tag_name", ""))) and p[0] not in listed:
            versions.setdefault(p[0], []).append(p[1])
    out = [f"releases {slug} v{', v'.join(map(str, sorted(v)))}: no catalog entry" for slug, v in sorted(versions.items())]
    root = os.path.join(repo_dir, "resorts")
    for slug in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        cfg = paths.config_path(slug, root)
        if slug in resorts or not os.path.isfile(cfg):
            continue
        with open(cfg, encoding="utf-8") as f:
            if json.load(f).get("source_only"):
                continue
        out.append(f"resorts/{slug}/: no catalog entry")
    return out


def check(catalog, repo_dir: str, repo: str, list_fn=None, *, deep=False, fetch=download, wait_min=0.0,
          clock=time.monotonic, sleep=time.sleep) -> tuple[list[str], list[str]]:
    """(problems, orphans). `list_fn()` gives the release listing (releases.list_releases); None is --offline"""
    problems = schema_problems(catalog, repo_dir, repo)
    if list_fn is None:
        return problems, []
    deadline = clock() + wait_min * 60
    while True:
        try:
            releases = list_fn()
        except (SystemExit, subprocess.CalledProcessError, OSError) as err:
            return problems + [f"releases: could not list {repo}: {err}"], []
        missing, other = release_problems(catalog, releases)
        if not missing or other or clock() >= deadline:
            break
        print(f"waiting for {len(missing)} release(s) to be published", flush=True)
        sleep(60)
    problems += missing + other
    if deep:
        problems += deep_problems(catalog, repo, fetch)
    return problems, orphans(catalog, releases, repo_dir)


def report_text(problems: list[str], orphan_lines: list[str], checked: int) -> str:
    lines = [f"{checked} catalog entries checked, {len(problems)} problem(s)"] + [f"- {p}" for p in problems]
    if orphan_lines:
        lines += ["", "Orphans (listed, not a failure):"] + [f"- {o}" for o in orphan_lines]
    return "\n".join(lines)


def run_url() -> str | None:
    server, repo, run_id = (os.environ.get(k) for k in ("GITHUB_SERVER_URL", "GITHUB_REPOSITORY", "GITHUB_RUN_ID"))
    return f"{server}/{repo}/actions/runs/{run_id}" if server and repo and run_id else None


def file_issue(report: str, ok: bool, repo: str, run_fn=run) -> None:
    """comment on the open TITLE issue, or open it (on a failure only); a pass is noted on an open one"""
    rows = json.loads(run_fn(["gh", "issue", "list", "-R", repo, "--state", "open", "--label", "bug",
                              "--search", f'"{TITLE}" in:title', "--json", "number,title"]) or "[]")
    number = next((i["number"] for i in rows if i.get("title") == TITLE), None)
    where = f"Run: {run_url() or 'by hand'} ({os.environ.get('GITHUB_EVENT_NAME', 'local')})"
    if ok:
        if number:
            run_fn(["gh", "issue", "comment", str(number), "-R", repo, "--body",
                    f"Passes again. {where}\n\nClose this issue once the cause is understood."])
        return
    body = f"{where}\n\n```\n{report[:MAX_BODY]}\n```"
    if number:
        run_fn(["gh", "issue", "comment", str(number), "-R", repo, "--body", body])
        print(f"commented on #{number}")
        return
    url = run_fn(["gh", "issue", "create", "-R", repo, "--title", TITLE, "--label", "bug", "--body",
                  "`python pipeline/check_catalog.py` (FEAT-265, .github/workflows/catalog.yml) found problems in "
                  f"catalog.json. Each later failing run comments here.\n\n{body}"])
    print(f"opened {url}")
    try:
        issue_id = run_fn(["gh", "api", f"repos/{repo}/issues/{url.rstrip('/').rsplit('/', 1)[-1]}", "--jq", ".id"])
        run_fn(["gh", "api", "-X", "POST", f"repos/{repo}/issues/{EPIC}/sub_issues", "-F", f"sub_issue_id={issue_id}"])
    except SystemExit as err:
        print(f"::warning::could not make it a sub-issue of #{EPIC} (add it to the board by hand): {err}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--catalog", default=os.path.join(paths.REPO, "catalog.json"))
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY") or RESORTS_REPO)
    ap.add_argument("--offline", action="store_true", help="schema checks only, no gh")
    ap.add_argument("--deep", action="store_true", help="download each zip and check its size and sha256")
    ap.add_argument("--wait-drafts", type=float, default=0, help="minutes to wait for missing releases")
    ap.add_argument("--issue", action="store_true", help="open or update the bug issue on a failure")
    a = ap.parse_args(argv)
    repo_dir = os.path.dirname(os.path.abspath(a.catalog))
    try:
        with open(a.catalog, encoding="utf-8") as f:
            catalog = json.load(f)
    except (OSError, ValueError) as err:
        problems, orphan_lines, catalog = [f"catalog: can't read {a.catalog}: {err}"], [], None
    else:
        list_fn = None if a.offline else (lambda: list_releases(a.repo, run))
        problems, orphan_lines = check(catalog, repo_dir, a.repo, list_fn, deep=a.deep, wait_min=a.wait_drafts)
    report = report_text(problems, orphan_lines, len(entries(catalog)))
    print(report)
    if a.issue:
        try:
            file_issue(report, not problems, a.repo)
        except SystemExit as err:       # publish_pack.run's gh failure: the alert itself is broken, so fail
            print(f"::error::could not file the issue: {err}")
            return 1
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
