"""Mirror releases (FEAT-641, .github/workflows/mirror-releases.yml): copy every pack catalog.json points at, and the
catalog itself, to the public repo drewkeriazes/releases (EPIC-35), so shipped games keep their resorts if this repo
goes private.

    python tools/ci/mirror_releases.py --dry-run          every read, then what it would copy and the catalog diff
    python tools/ci/mirror_releases.py [--wait-drafts 20]  copy the missing packs, then commit the catalog if it changed

Packs: each entry in `resorts` and `test` (synth: the game's CI reads it from the catalog) whose release
`snowboardanywhere/packs/<slug>/v<N>` is missing there gets one: the zip comes from this repo's release (the tag and
file name from `pack.url`, `<slug>/v<N>`), is checked against `pack.bytes` and `pack.sha256`, uploaded with
--latest=false and deleted before the next (the runner's disk is small, packs are 100-300 MB). Only a published
source release is copied; a draft is waited for up to --wait-drafts minutes (a hand-merged publish PR: the
publish-merge run its close starts releases it), then reported and skipped. A leftover draft in the mirror (an upload
that died) is deleted and made again.

Catalog: `snowboardanywhere/catalog.json` on the mirror's main, this catalog with each `pack.url` pointing at the
mirror and no `report` (build reports are pipeline paths; neither game reads them). An entry whose mirror release is
missing keeps the entry the mirror's catalog had for that slug, so a game never gets a url that 404s; with none it is
left out. Committed through the contents API only when the text changed.

Tokens: reads of this repo with GH_TOKEN as the job sets it (GITHUB_TOKEN; on Drew's PC gh's own login), writes to
the mirror with RELEASES_TOKEN (the releases App's token). --dry-run needs no RELEASES_TOKEN.
"""
import argparse, base64, difflib, json, os, subprocess, sys, tempfile, time

SOURCE = os.environ.get("GITHUB_REPOSITORY") or "drewkeriazes-personal/MapPacker-SnowboardAnywhere"
MIRROR = "drewkeriazes/releases"
APP = "snowboardanywhere"
CATALOG_PATH = f"{APP}/catalog.json"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
from publish_check import download, zip_problems  # noqa: E402
from publish_pack import all_entries  # noqa: E402
from releases import release_tag  # noqa: E402


def entries(catalog: dict) -> list[dict]:
    """the entries with a pack (resorts, then test)"""
    return [e for e in all_entries(catalog) if (e.get("pack") or {}).get("url")]


def source_tag(e: dict) -> str:
    return release_tag(e["slug"], e["pack"]["version"])


def mirror_tag(e: dict) -> str:
    return f"{APP}/packs/{e['slug']}/v{e['pack']['version']}"


def mirror_url(e: dict) -> str:
    return f"https://github.com/{MIRROR}/releases/download/{mirror_tag(e)}/{e['slug']}.zip"


def missing(catalog: dict, mirrored: set[str]) -> list[dict]:
    """the entries whose mirror release is not out yet, each tag once"""
    out, seen = [], set(mirrored)
    for e in entries(catalog):
        if (t := mirror_tag(e)) not in seen:
            seen.add(t)
            out.append(e)
    return out


def mirror_catalog(catalog: dict, mirrored: set[str], previous: dict | None) -> dict:
    """the mirror's catalog: urls to the mirror, no reports; an entry not mirrored keeps `previous`'s entry for its
    slug and pack format, else is left out"""
    def key(e):
        return e["slug"], (e.get("pack") or {}).get("formatVersion")
    before = {key(e): e for e in entries(previous or {})}
    out = {k: v for k, v in catalog.items() if k not in ("resorts", "test")}
    for name in ("resorts", "test"):
        if name not in catalog:
            continue
        out[name] = []
        for e in catalog[name]:
            e = {k: v for k, v in e.items() if k != "report"}
            if (e.get("pack") or {}).get("url"):
                if mirror_tag(e) in mirrored:
                    e = {**e, "pack": {**e["pack"], "url": mirror_url(e)}}
                elif (e := before.get(key(e))) is None:
                    continue
            out[name].append(e)
    return out


def dumps(catalog: dict) -> str:
    return json.dumps(catalog, indent=1, ensure_ascii=False) + "\n"   # catalog.json's own layout (publish_pack.py)


# ------------------------------------------------------------------------------------------------ GitHub

def gh(*args: str, token: str | None = None, stdin: str | None = None, check: bool = True) -> str:
    env = dict(os.environ, **({"GH_TOKEN": token} if token else {}))
    r = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", env=env, input=stdin)
    if r.returncode and check:
        raise RuntimeError(f"gh {' '.join(args[:4])} failed: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout if not r.returncode else ""


def releases(repo: str, token: str | None) -> dict[str, bool]:
    """tag -> is a draft"""
    rows = json.loads(gh("release", "list", "-R", repo, "--limit", "1000", "--json", "tagName,isDraft",
                         token=token) or "[]")
    return {r["tagName"]: r["isDraft"] for r in rows}


def mirror_catalog_file(token: str | None) -> tuple[dict | None, str | None, str]:
    """(parsed, blob sha, text) of the mirror's catalog; (None, None, "") when there is none yet"""
    out = gh("api", f"repos/{MIRROR}/contents/{CATALOG_PATH}", token=token, check=False)
    if not out:
        return None, None, ""
    f = json.loads(out)
    text = base64.b64decode(f["content"]).decode("utf-8")
    return json.loads(text), f["sha"], text


def copy_pack(e: dict, token: str) -> None:
    """download the source zip (gh's own token), check it, release it in the mirror, delete it"""
    with tempfile.TemporaryDirectory() as d:
        path = download(e, SOURCE, d)
        if problems := zip_problems(e, path):
            raise RuntimeError("; ".join(problems))
        gh("release", "create", mirror_tag(e), path, "-R", MIRROR, "--latest=false",
           "--title", f"SnowboardAnywhere pack: {e['name']} v{e['pack']['version']}",
           "--notes", f"Built {e['pack'].get('built', '?')}, pack format {e['pack'].get('formatVersion', '?')}.",
           token=token)


def commit_catalog(text: str, sha: str | None, token: str) -> None:
    body = {"message": "Update the SnowboardAnywhere pack catalog", "branch": "main",
            "content": base64.b64encode(text.encode("utf-8")).decode()}
    if sha:
        body["sha"] = sha
    gh("api", "-X", "PUT", f"repos/{MIRROR}/contents/{CATALOG_PATH}", "--input", "-",
       stdin=json.dumps(body), token=token)


# ------------------------------------------------------------------------------------------------ run

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="read everything, write nothing")
    ap.add_argument("--wait-drafts", type=float, default=0, help="minutes to wait for a draft source release")
    ap.add_argument("--catalog", default=os.path.join(ROOT, "catalog.json"))
    a = ap.parse_args(argv)
    token = os.environ.get("RELEASES_TOKEN")
    if not token and not a.dry_run:
        sys.exit("RELEASES_TOKEN is not set (the releases App's token); --dry-run needs none")

    with open(a.catalog, encoding="utf-8") as f:
        catalog = json.load(f)
    out = releases(MIRROR, token)
    mirrored = {t for t, draft in out.items() if not draft}
    todo, problems, total = missing(catalog, mirrored), [], 0
    deadline = time.monotonic() + a.wait_drafts * 60
    while todo:
        src = releases(SOURCE, None)   # gh's own: GH_TOKEN in the job, the login on Drew's PC
        waiting = []
        for e in todo:
            tag = source_tag(e)
            if src.get(tag, True):   # a draft, or missing: the job's token does not list drafts
                waiting.append(e)
            elif a.dry_run:
                print(f"would mirror {tag} -> {mirror_tag(e)} ({e['pack']['bytes'] / 1e6:.0f} MB)")
                mirrored.add(mirror_tag(e))
                total += e["pack"]["bytes"]
            else:
                try:
                    if out.get(mirror_tag(e)):   # a leftover draft from an upload that died
                        gh("release", "delete", mirror_tag(e), "-R", MIRROR, "--yes", "--cleanup-tag", token=token)
                    copy_pack(e, token)
                    print(f"mirrored {tag} -> {mirror_tag(e)} ({e['pack']['bytes'] / 1e6:.0f} MB)", flush=True)
                    mirrored.add(mirror_tag(e))
                    total += e["pack"]["bytes"]
                except (RuntimeError, subprocess.CalledProcessError) as err:
                    problems.append(f"{mirror_tag(e)}: {err}")
        todo = waiting
        if todo and (a.dry_run or time.monotonic() > deadline):
            problems += [f"{mirror_tag(e)}: {source_tag(e)} is not published here" for e in todo]
            break
        if todo:
            print(f"waiting for {len(todo)} draft release(s)", flush=True)
            time.sleep(60)

    previous, sha, before = mirror_catalog_file(token)
    after = dumps(mirror_catalog(catalog, mirrored, previous))
    verb = "would mirror" if a.dry_run else "mirrored"
    print(f"{verb} {total / 1e9:.2f} GB; {sum(t.startswith(f'{APP}/packs/') for t in mirrored)} pack releases in {MIRROR}")
    if after == before:
        print(f"{CATALOG_PATH} unchanged")
    elif a.dry_run:
        sys.stdout.writelines(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                                   f"{MIRROR}/{CATALOG_PATH}", "mirrored"))
    else:
        commit_catalog(after, sha, token)
        print(f"committed {CATALOG_PATH}")
    for p in problems:
        print(f"::warning::{p}")
    return 1 if problems and not a.dry_run else 0


if __name__ == "__main__":
    sys.exit(main())
