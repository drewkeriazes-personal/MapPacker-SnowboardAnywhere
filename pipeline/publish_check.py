"""FEAT-272: check a publish PR's draft release zip against the catalog entry the PR adds.

    python pipeline/publish_check.py --base <catalog.json> --head <catalog.json> --repo <owner/name>

For each entry in head that is new or whose pack differs from base: refuses a slug that is not `[a-z0-9][a-z0-9-]*`
or a version that is not a positive integer (before any gh call or path), flags a `pack.url` that is not this repo's
release url for it, downloads release `<slug>/v<version>`'s `<slug>.zip` (drafts included, with a write token),
checks its size and sha256 against the entry, then lints it (pack_lint.py). FEAT-264: a resort's new version is
compared with the one base names (big_change.py, the table goes in the log and the job summary); a big change is a
problem unless a maintainer added the `accept-change` label to PR `--pr` (read when the job runs, so a re-run after
the label passes; FEAT-698: accept-change.yml starts that re-run, for a job with the annotation written here). Prints the problems per slug, exit 1 if there are any. CI runs this from main's copy of pipeline/."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import big_change  # noqa: E402
from pack_lint import lint_zip  # noqa: E402
from publish_pack import all_entries, asset_url, find_resort, maintainers  # noqa: E402
from releases import release_tag  # noqa: E402

SLUG = re.compile(r"[a-z0-9][a-z0-9-]*")


def _key(e):
    return (e.get("slug"), (e.get("pack") or {}).get("formatVersion"))


def changed_entries(base: dict, head: dict) -> list:
    """entries of head (resorts, then test) whose (slug, formatVersion) is new or whose pack differs from base"""
    before = {_key(e): e.get("pack") for e in all_entries(base)}
    return [e for e in all_entries(head) if _key(e) not in before or before[_key(e)] != e.get("pack")]


def zip_problems(entry: dict, zip_path: str) -> list:
    """the zip's size and sha256 against the entry's pack.bytes and pack.sha256"""
    pack = entry.get("pack") or {}
    problems = []
    size = os.path.getsize(zip_path)
    if size != pack.get("bytes"):
        problems.append(f"bytes: the zip is {size}, the catalog says {pack.get('bytes')}")
    h = hashlib.sha256()
    with open(zip_path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    if h.hexdigest() != pack.get("sha256"):
        problems.append(f"sha256: the zip is {h.hexdigest()}, the catalog says {pack.get('sha256')}")
    return problems


def download(entry: dict, repo: str, dest: str) -> str:
    """gh release download of the entry's zip into dest; returns its path (a draft needs a write token)"""
    slug, version = entry["slug"], entry["pack"]["version"]
    subprocess.run(["gh", "release", "download", release_tag(slug, version), "-p", f"{slug}.zip", "-D", dest,
                    "-R", repo, "--clobber"], check=True)
    return os.path.join(dest, f"{slug}.zip")


def entry_problem(entry: dict) -> str | None:
    """why the entry's slug or version can't name a release or a file, or None"""
    slug, version = entry.get("slug"), (entry.get("pack") or {}).get("version")
    if not isinstance(slug, str) or not SLUG.fullmatch(slug):
        return f"slug {slug!r} does not match [a-z0-9][a-z0-9-]*"
    if type(version) is not int or version < 1:
        return f"version {version!r} is not a positive integer"
    return None


def summary(text: str) -> None:
    """print, and add to the job summary in Actions"""
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")


def change_problems(old: dict, new: dict, zip_path: str, repo: str, accepted, previous) -> list:
    """FEAT-264: the new version's report (in its zip) against the previous version's; [] when nothing big moved
    or it is accepted"""
    prev, version = previous(old["slug"], old["pack"]["version"], repo), old["pack"]["version"]
    rep = big_change.zip_report(zip_path)
    rows = big_change.compare(prev or {}, rep or {}, old, new)
    big = [r["label"] for r in rows if r["big"]]
    summary(f"#### {new['slug']}\n\n" + big_change.table(rows, version, bool(prev and rep)))
    if not big:
        return []
    if accepted():
        summary(f"Accepted with the `{big_change.ACCEPT}` label: {', '.join(big)}.")
        return []
    problem = (f"big change since v{version} ({', '.join(big)}): if it is intended, a maintainer adds the "
               f"`{big_change.ACCEPT}` label, which re-runs this job")
    print(f"::error title={big_change.TITLE}::{new['slug']}: {problem}")
    return [problem]


def check(base: dict, head: dict, repo: str, fetch=download, accepted=lambda: False,
          previous=big_change.previous_report) -> dict:
    """{slug: problems} for every changed entry; `fetch(entry, repo, dest)` downloads the zip, `accepted()` says
    whether the PR carries a trusted accept-change label, `previous(slug, version, repo)` reads an older report"""
    out = {}
    resorts = {e.get("slug") for e in head.get("resorts", [])}
    for e in changed_entries(base, head):
        bad = entry_problem(e)
        if bad:                       # nothing below runs: the slug and version go into a gh call and a path
            out[str(e.get("slug"))] = [bad]
            continue
        slug, version = e["slug"], e["pack"]["version"]
        want = asset_url(slug, version, repo)
        url = (e.get("pack") or {}).get("url")
        problems = [] if str(url).lower() == want.lower() else [f"url: the catalog says {url}, the release is {want}"]
        with tempfile.TemporaryDirectory() as tmp:
            try:
                path = fetch(e, repo, tmp)
            except (subprocess.CalledProcessError, OSError) as err:
                out[slug] = problems + [f"download failed: {err}"]
                continue
            problems += zip_problems(e, path)
            try:
                problems += lint_zip(path)
            except zipfile.BadZipFile:
                problems.append("not a zip file")
            old = find_resort(base, slug) if slug in resorts else None
            if old and old.get("pack") and not problems:
                problems += change_problems(old, e, path, repo, accepted, previous)
            out[slug] = problems
    return out


def pr_accepted(pr: int, repo: str) -> bool:
    """the PR's timeline says a maintainer (main's .github/maintainers.txt) added accept-change"""
    from publish_merge import api_pages   # here: publish_merge imports this module
    return big_change.accepted(api_pages(f"repos/{repo}/issues/{pr}/timeline"), maintainers())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--pr", type=int, help="the publish PR, whose accept-change label is read (FEAT-264)")
    a = ap.parse_args(argv)
    with open(a.base, encoding="utf-8") as f:
        base = json.load(f)
    with open(a.head, encoding="utf-8") as f:
        head = json.load(f)
    results = check(base, head, a.repo, accepted=lambda: bool(a.pr) and pr_accepted(a.pr, a.repo))
    if not results:
        print("no changed catalog entry to check")
    bad = False
    for slug, problems in results.items():
        if problems:
            bad = True
            print(f"{slug}: {len(problems)} problem(s)")
            for p in problems:
                print(f"  - {p}")
        else:
            print(f"{slug}: ok")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
