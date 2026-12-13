"""FEAT-315: prune old pack releases, keeping each resort's newest `--keep` versions (default 2).

    python pipeline/prune_releases.py [--keep 2] [--repo R]   list what it would delete and the MB freed (changes nothing)
    python pipeline/prune_releases.py --delete [--keep 2]     delete those releases and their tags, then write RELEASES.md

Per slug (`<slug>/v<N>` and the old `<slug>-v<N>` tags, test packs such as `synth` included) it keeps the newest
`--keep` published versions and never deletes:
  - a draft: a publish in flight, and every raw-data cache `raw/<folder>` (tools/ci/raw_cache.py) is one
  - a version catalog.json names, in `resorts` or in `test` (one synth per pack format)
  - a version an open `publish/<slug>-v<N>` PR is publishing
  - anything whose tag is not a pack tag (releases.parse_tag)
Keeping the newest one means publish_pack.next_version never reuses a number. A delete is
`gh release delete <tag> --cleanup-tag --yes`, which cannot be undone; without --delete nothing on GitHub changes.
After a delete, open a PR with the rewritten RELEASES.md (or let the next publish PR carry it).
"""
import argparse, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from publish_pack import RESORTS_REPO, all_entries, run  # noqa: E402
from releases import INDEX, list_releases, parse_tag, write_index  # noqa: E402
import paths  # noqa: E402


def open_publish_versions(repo: str) -> set[tuple[str, int]]:
    """(slug, version) of each open publish PR (branch `publish/<slug>-v<N>`, publish_pack.publish_branch)"""
    prs = json.loads(run(["gh", "pr", "list", "-R", repo, "--state", "open", "--limit", "200",
                          "--json", "headRefName"]) or "[]")
    return {p for pr in prs if pr["headRefName"].startswith("publish/")
            and (p := parse_tag(pr["headRefName"][len("publish/"):]))}


def plan(releases: list[dict], catalog: dict, in_flight: set, keep: int) -> list[dict]:
    """the releases to delete, oldest slug and version first"""
    protected = {(e["slug"], e["pack"]["version"]) for e in all_entries(catalog) if e.get("pack")} | set(in_flight)
    by_slug = {}
    for r in releases:
        p = parse_tag(r.get("tag_name", ""))
        if p and not r.get("draft") and p[0] != "raw":
            by_slug.setdefault(p[0], []).append((p[1], r))
    out = []
    for slug, versions in sorted(by_slug.items()):
        versions.sort(key=lambda vr: vr[0], reverse=True)
        out += [r for v, r in reversed(versions[keep:]) if (slug, v) not in protected]
    return out


def mb(r: dict) -> float:
    return sum(a.get("size") or 0 for a in r.get("assets") or []) / 1e6


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--keep", type=int, default=2, help="published versions kept per slug, at least 1 (default 2)")
    ap.add_argument("--delete", action="store_true", help="delete them (irreversible); without it, only list them")
    ap.add_argument("--repo", default=RESORTS_REPO)
    a = ap.parse_args(argv)
    if a.keep < 1:
        ap.error("--keep must be at least 1, so the newest version (and its number) stays")
    with open(os.path.join(paths.REPO, "catalog.json"), encoding="utf-8") as f:
        catalog = json.load(f)
    doomed = plan(list_releases(a.repo, run), catalog, open_publish_versions(a.repo), a.keep)
    for r in doomed:
        print(f"{'deleting' if a.delete else 'would delete'} {r['tag_name']} ({mb(r):.0f} MB)")
        if a.delete:
            run(["gh", "release", "delete", r["tag_name"], "-R", a.repo, "--cleanup-tag", "--yes"])
    total = sum(mb(r) for r in doomed)
    print(f"{len(doomed)} releases, {total:.0f} MB" + (" freed" if a.delete else ": nothing changed (--delete deletes)"))
    if a.delete and doomed:
        write_index(os.path.join(paths.REPO, INDEX), list_releases(a.repo, run), catalog, a.repo)
        print(f"wrote {INDEX}: open a PR with it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
