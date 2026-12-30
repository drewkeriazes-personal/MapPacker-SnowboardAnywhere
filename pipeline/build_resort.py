#!/usr/bin/env python3
"""FEAT-175 step 3: one command builds a resort, from its config to a scored pack.

    python pipeline/build_resort.py <slug> [<raw_dir>] [<out_dir>] [--from <stage>] [--stop-after <stage>]
                                    [--force <stage>]... [--email <address>] [--dry-run]

`raw_dir` is the resort's raw folder (default <raw root>/<slug>, the raw root being SBA_RAW_ROOT or raw/ in the main
checkout; its last folder must be the slug, as fetch.ps1 writes <RawDir>/<slug>), `out_dir` the pack (default
packs/<slug>). The config is resorts/<slug>/<slug>.json, the manifest manifests/<slug>.json (pipeline/paths.py). Stages:

  nodes     ept_select.py: the EPT node lists (resort.py plan writes them too)
  manifest  gen_manifest.py: the download list
  fetch     fetch.ps1: everything in the manifest (resumable; retries by retry.json; stops when an item failed)
  landfire  fetch_landfire.mjs EVT, EVC, EVH (US only; the LFPS service wants an email: --email or LANDFIRE_EMAIL)
  grooming  fetch_grooming.py, when the config has a terrain_status_url
  build     build_pack.py (DEM, lidar, NAIP, masks, moguls, piste directions, AO, trees, far trees, cover)
  published published.py (FEAT-293): the resort's published figures and trail list, resorts/<slug>/<slug>-published.json,
            for the report's line 21, and (FEAT-296) the resort's own runs and lifts OpenSkiData has outside the box (Wikidata and Wikipedia; when they can't be reached the line skips, the build
            goes on, and the next run tries again)
  parks     park_gen.py (FEAT-824): a lineup for the terrain parks it is told to make one for, checked by the game's own
            code (park_check.py), to resorts/<slug>/parks.json. Never over a hand-written file; an existing generated one
            stays until --force parks. Without the check it writes nothing and the build goes on
  content   gen_content.py (FEAT-175 step 4): the default start and the main menu shots, from the pack; then
            pack_content.py (FEAT-243): the hand content in resorts/<slug>/ (landmarks, a placed start, a menu) over them
  signs     sign_gen.py (FEAT-898): the trail signs, by the Unity game's own rule (git, the .NET SDK and the network the
            first time), with the fixes in resorts/<slug>/signs.json. Without the rule: none
            (or the ones made from this same pack), and the build goes on
  attract   the game's tools/auto_attract.mjs: the menu still and ghost takes down the start run (on the GPU; skipped
            without a SnowboardAnywhere checkout that has the tool, paths.game_repo); FEAT-425: per engine, each game
            in contract/consumers.json renders its own still or says why it can't; FEAT-470: the Unity game's
            StillCapture shoots its still (unity_attract.py; skipped without a Unity checkout, paths.unity_repo)
  spots     propose_spots.py (FEAT-426): 10 proposed compare spots in resorts/<slug>/compare/, for Drew to add Street
            View links (once, while the resort has none there; no game needed: each game shoots its own stills)
  index     packs/index.json lists the pack
  report    pack_report.py: the DATA-022 scorecard (report.json, report.md in the pack)

A stage is skipped when its inputs have not changed since it last ran: each stage's input fingerprint is kept in
<raw_dir>/build_resort.json. The first run trusts outputs already on disk (node lists, manifest, LANDFIRE clips,
grooming reports, a pack built by a pipeline whose code matches this one) and records them, so an existing resort
is not walked, fetched or built again. A fetch from an older manifest (a new layer, a bigger box, MANIFEST_VERSION)
changes the manifest's fingerprint, so the fetch runs again and downloads only what is missing (DATA-022 item 3).
FEAT-346: pipeline/fetch_index.py deletes before the fetch what the manifest now wants made differently. FEAT-348:
an Overpass change check (pipeline/osm_check.py, once per run) asks whether the osm/ items were edited since their
fetch, and OSM past a 90-day backstop goes again unchecked; either runs the fetch stage when its inputs are unchanged,
and the build after it (state `fetch_aged`). A failed check, or a failed refetch of OSM that has a cached copy, keeps
that copy and warns. A skipped fetch stage records the index too, so an index without fetch times gets them.
After the fetch and the build come the pack-build skill's checks: every raw layer present, the OSM files real
JSON and not an Overpass error page, the pack's meta.json in this pipeline's format.

FEAT-268: a config with `"raw_from": "<slug>"` builds on that resort's raw data and manifest (Ohio Hills on Boston
Mills'): its data stages are that resort's to run, and only its state file is in <raw root>/<slug>/. A
`"source_only": true` config (a relocate source such as Mad River Mountain) runs the data stages and stops there; a
pack whose relocate moves name a `source` checks that source's raw data before it builds, and rebuilds when it changes.

`--from` and `--stop-after` limit the run to a range of stages, `--force` runs a stage even when it looks done
(`--force all` runs every one), `--dry-run` prints what would run and why. Exit status: 0 done, 1 a stage failed
(the message says which and what to do), 2 bad arguments. `build_resort.cmd` is the launcher on Drew's PC.
"""
import argparse, glob, hashlib, json, os, re, shutil, subprocess, sys, time
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import attract_engines  # noqa: E402
import fetch_index  # noqa: E402
import osm_check  # noqa: E402
import paths  # noqa: E402
import unity_attract  # noqa: E402
from stages import Failed, warn  # noqa: E402
from sign_gen import signs_inputs, signs_present, signs_run  # noqa: E402,F401  (STAGE_FN finds them by name)

STAGES = ["nodes", "manifest", "fetch", "landfire", "grooming", "build", "published", "parks", "content", "signs",
          "attract", "spots", "index", "report"]
STATE = "build_resort.json"
LANDFIRE = (("EVT", "landfire"), ("EVC", os.path.join("landfire", "evc")), ("EVH", os.path.join("landfire", "evh")))
# raw layers build_pack.py needs (pack_report.py line 2): folder, and a file that must be in it
RAW_NEED = {"1 m DEM": ("dem1m", None), "10 m DEM": ("dem10m", None), "lidar (EPT)": ("ept", "ept.json"),
            "NAIP": ("naip1m", None), "Mapterhorn": ("mapterhorn", None)}
OSM_NEED = ("ski", "built", "natural", "peaks_far")


def raw_need(cfg):
    """RAW_NEED for this config's sources (FEAT-225): Mapterhorn tiles at the plan's zooms in place of the 3DEP
    DEMs, no lidar or NAIP when the config has none (the trees and masks then come from the land cover)"""
    import tiers
    need = dict(RAW_NEED)
    for key, name, block in (("dem", "1 m DEM", cfg.get("dem")), ("mid_ring", "10 m DEM", cfg.get("mid_ring"))):
        if tiers.uses_mapterhorn(block):
            del need[name]
            need[f"Mapterhorn z{block['zoom']} ({'resort box' if key == 'dem' else 'mid ring'})"] = (
                os.path.join("mapterhorn", str(block["zoom"])), None)
    if not cfg.get("lidar"):
        del need["lidar (EPT)"]
    if not cfg.get("naip"):
        del need["NAIP"]
    return need


def sha(*parts) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p if isinstance(p, bytes) else json.dumps(p, sort_keys=True).encode())
    return h.hexdigest()[:16]


def file_sha(path) -> str | None:
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as f:
        return sha(f.read())


# pipeline/ paths that do not shape the pack: inputs of their own, or tools around the build (pipeline/resorts and
# pipeline/manifests are where the configs lived in SnowboardAnywhere: MOVED below fingerprints that tree)
# BUG-092: contract.py checks the format against the game (FEAT-239); prep_textures.py wrote the game's own textures
# and went back to the game (FEAT-242), so neither shapes a pack
NOT_BUILD = ("pipeline/tests", "pipeline/resorts", "pipeline/manifests", "pipeline/build_resort.py",
             "pipeline/resort.py", "pipeline/publish_pack.py", "pipeline/pack_report.py", "pipeline/contract.py",
             "pipeline/prep_textures.py", "pipeline/gen_content.py", "pipeline/published.py",
             "pipeline/pack_content.py", "pipeline/park_find.py", "pipeline/park_research.py", "pipeline/park_gen.py", "pipeline/park_ground.py",
             "pipeline/park_slope.py", "pipeline/park_blind.py", "pipeline/park_check.py", "pipeline/park_ride", "pipeline/park_invent.py", "pipeline/park_lights.py",
             "pipeline/park_trees.py", "pipeline/structures.py", "pipeline/naip_dates.py", "pipeline/flat_runs.py",
             "pipeline/sign_gen.py", "pipeline/sign_checks.py", "pipeline/unity_tool.py", "pipeline/stages.py",
             "pipeline/pack_lint.py", "pipeline/big_change.py", "contract/consumers.json")
# build code until FEAT-898, though they shape no pack. Counted as they were then, so that leaving builds no pack again; drop
# this with the next change that builds every pack anyway
LEFT_BUILD = ("100644 blob 168ab8e44ba0d149fe7a8e12be3eb79c98a3890d\tpipeline/big_change.py",
              "100644 blob d507535e3293c9e0ae068c4262317314cee6b3f4\tpipeline/pack_lint.py")
# FEAT-175 step 4: gen_content.py is its own stage (content) after the build, with its own fingerprint; FEAT-243:
# pack_content.py (the hand content) runs in it too
NOT_BUILD_SPEC = [f":!{p}" for p in NOT_BUILD]
# FEAT-420: contract/pack-contract.json holds values the build reads (contract.py's SHARED); FEAT-422: its
# consumers.json (the games contract.py checks) shapes no pack, so it is in NOT_BUILD
BUILD_TREES = ["pipeline/", "contract/"]


def pipeline_code(repo=REPO) -> str | None:
    """a fingerprint of the code that builds the pack: the git tree of BUILD_TREES without NOT_BUILD, plus the
    contents of any uncommitted change to it (an edited build script builds again); None outside git"""
    try:
        tree = subprocess.run(["git", "ls-tree", "-r", "HEAD"] + BUILD_TREES, cwd=repo, capture_output=True,
                              text=True, check=True).stdout
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "--"] + BUILD_TREES
                               + NOT_BUILD_SPEC, cwd=repo, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    keep = sorted([l for l in tree.splitlines() if not l.split("\t")[-1].startswith(NOT_BUILD)] + list(LEFT_BUILD),
                  key=lambda l: l.split("\t")[-1])
    changed = sorted(l[3:].strip().strip('"') for l in dirty.splitlines() if l.strip())
    blobs = [(p, file_sha(os.path.join(repo, p))) for p in changed]
    return sha("\n".join(keep), blobs) + ("+dirty" if changed else "")


def same_code(commit, repo=REPO) -> bool:
    """True when the pipeline code at `commit` (a pack's meta.json `pipeline`) is this checkout's"""
    if not commit or commit.endswith("+dirty"):
        return False
    r = subprocess.run(["git", "diff", "--quiet", commit, "HEAD", "--"] + BUILD_TREES + NOT_BUILD_SPEC, cwd=repo,
                       capture_output=True)
    return r.returncode == 0 and not (pipeline_code(repo) or "").endswith("+dirty")


def default_raw_root(repo=REPO) -> str:
    """where raw data lives: SBA_RAW_ROOT, else raw/ in the main checkout (paths.raw_root)"""
    return paths.raw_root(repo)


# FEAT-238: the pipeline moved here from SnowboardAnywhere at its commit 2a0b12f. A build recorded there (its
# fingerprint has the game's pipeline code and the game checkout's packs/<slug>) still counts here, so the packs
# built before the move are not built again: only while this checkout's build code is still the moved code
# (`code`, pipeline_code() right after the move; any later change to the build code builds again, as it should).
# `same`: later build code that differs from the moved code only in where it reads files, so it builds the same
# packs (FEAT-244, a folder per resort; BUG-092, FEAT-239's comment changes with contract.py and prep_textures.py
# out of the build code). build_resort.py is not build code, so listing one here does not change it.
MOVED = {"from": "SnowboardAnywhere 2a0b12f",
         "game_code": "80d9391a499fed00",
         "code": "1df239f500ce0922",
         "same": ("1cdddd3bff92c566", "16675d25ca2bb68f")}
MOVED_WHY = "built before the move to MapPacker, inputs unchanged"  # FEAT-238


def run(cmd, cwd=REPO, env=None):
    """run a stage's command with its output on the console; -> exit code. `env` is added to the child's
    environment and never echoed (BUG-111: the LANDFIRE email goes this way, not as an argument)"""
    print("  $ " + " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=cwd, env={**os.environ, **env} if env else None).returncode


class Resort:
    """the paths and config one run works on. `raw_dir` is the folder the data is in: with `raw_from` in the config
    (FEAT-268), that resort's, and the state file goes in <raw_dir>/../<slug>/ instead"""

    def __init__(self, slug, raw_dir, out_dir, resorts_dir=None, manifests_dir=None):
        self.slug, self.raw, self.out = slug, os.path.abspath(raw_dir), os.path.abspath(out_dir)
        self.resorts = resorts_dir or paths.RESORTS
        self.manifests = manifests_dir or paths.MANIFESTS
        self.cfg_path = paths.config_path(slug, self.resorts)
        with open(self.cfg_path, encoding="utf-8") as f:
            self.cfg = json.load(f)
        self.data = self.cfg.get("raw_from") or slug
        self.man_path = os.path.join(self.manifests, f"{self.data}.json")
        self.state_path = os.path.join(self.raw if self.data == slug else
                                       os.path.join(os.path.dirname(self.raw), slug), STATE)
        try:
            with open(self.state_path, encoding="utf-8") as f:
                self.state = json.load(f)
        except (OSError, ValueError):
            self.state = {}
        self.osm_again = None     # FEAT-348: osm_plan's answer, once per run
        self.fallbacks = []       # FEAT-704: the items this run served from their last good copy (fell_back)

    def save(self):
        os.makedirs(os.path.dirname(self.state_path), exist_ok=True)
        with open(self.state_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(self.state, f, indent=1, sort_keys=True)
            f.write("\n")

    def node_files(self):
        L = self.cfg.get("lidar") or {}
        files = [s["nodes_file"] for s in [L] + list(L.get("extra", [])) if s.get("nodes_file")]
        if L.get("far"):
            files.append(L["far"]["nodes_file"])
        return [os.path.join(paths.resort_dir(self.data, self.resorts), f) for f in files]

    def sources(self):
        """FEAT-268: Resorts for the relocate sources the config's moves cut from (their raw folders beside this
        one's)"""
        slugs = list(dict.fromkeys(m["source"] for m in self.cfg.get("relocate") or [] if m.get("source")))
        for s in slugs:
            if not os.path.isfile(paths.config_path(s, self.resorts)):
                raise Failed(f"relocate source {s} has no config ({paths.config_path(s, self.resorts)})")
        return [Resort(s, os.path.join(os.path.dirname(self.raw), s), self.out, self.resorts, self.manifests)
                for s in slugs]


# ------------------------------------------------------------------------------------------------ stages
# Each stage: inputs(r) -> fingerprint, present(r) -> outputs on disk, run(r, ctx) -> None or raises Failed.

def nodes_inputs(r):
    L = {k: v for k, v in (r.cfg.get("lidar") or {}).items()}
    return sha(r.cfg.get("crs"), r.cfg.get("utm_bbox"), r.cfg.get("lonlat_bbox"), L)


def nodes_present(r):
    return all(os.path.isfile(p) for p in r.node_files())


def nodes_run(r, ctx):
    if not r.cfg.get("lidar"):
        print("  no lidar in the config: nothing to select")
        return
    if ctx.run([sys.executable, os.path.join(HERE, "ept_select.py"), r.slug]):
        raise Failed("ept_select.py failed (the EPT hierarchy is on the usgs-lidar-public bucket: Drew's PC only)")


def manifest_inputs(r):
    import gen_manifest
    return sha(file_sha(r.cfg_path), [file_sha(p) for p in r.node_files()], gen_manifest.MANIFEST_VERSION)


def manifest_items_sha(r):
    """the manifest's download list (not its bytes: a new manifestVersion key alone fetches nothing)"""
    try:
        return sha(manifest_items(r))
    except (OSError, ValueError, KeyError):
        return None


def manifest_items(r) -> list[dict]:
    with open(r.man_path, encoding="utf-8") as f:
        return json.load(f)["items"]


def manifest_present(r):
    """the manifest is there and from this MANIFEST_VERSION: an older one (Breckenridge's, from before land cover)
    is made again, and the fetch then gets the layers it lacked (DATA-022 item 3)"""
    import gen_manifest
    try:
        with open(r.man_path, encoding="utf-8") as f:
            return json.load(f).get("manifestVersion") == gen_manifest.MANIFEST_VERSION
    except (OSError, ValueError):
        return False


def manifest_run(r, ctx):
    if ctx.run([sys.executable, os.path.join(HERE, "gen_manifest.py"), r.slug]):
        raise Failed("gen_manifest.py failed")


def fetch_inputs(r):
    return manifest_items_sha(r)


def fetch_present(r):
    return os.path.isfile(os.path.join(r.raw, fetch_index.COMPLETE))


def powershell():
    """Windows PowerShell where there is one (Drew's PC), else PowerShell 7 (`pwsh`: the Linux build runner,
    FEAT-245); fetch.ps1 runs on both"""
    for exe in ("powershell", "pwsh"):
        if shutil.which(exe):
            return exe
    raise Failed("fetch.ps1 needs PowerShell: neither powershell nor pwsh is on PATH (install PowerShell 7)")


def fetch_run(r, ctx):
    if os.path.basename(os.path.normpath(r.raw)) != r.slug:
        raise Failed(f"fetch.ps1 writes <RawDir>\\{r.slug}; the raw folder {r.raw} is not named {r.slug}")
    items, now = manifest_items(r), ctx.now()
    again = osm_plan(r, ctx)                     # FEAT-348: OSM edited upstream, or past the 90-day backstop
    gone = fetch_index.prune(r.raw, items, now, again)   # FEAT-346: what the manifest now wants made differently
    changed = [p for p in gone if p not in again]
    if changed:
        print(f"  {len(changed)} file(s) fetched for an older manifest item, fetched again: {few(changed)}")
    fetched = fetch_index.missing(r.raw, items)
    code = ctx.run([powershell(), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(HERE, "fetch.ps1"),
                    "-Slug", r.slug, "-RawDir", os.path.dirname(os.path.normpath(r.raw))])
    back = fetch_index.restore_kept(r.raw, items) if code else []    # a failed refetch: the old copy goes back
    failed = failed_items(r.raw) if code in (2, 3) else None
    if back and failed and set(failed) <= set(back):    # FEAT-704: every failed item has its last good copy
        fell_back(r, items, back, "the fetch failed")
        fetched = [p for p in fetched if p not in back]    # their index entries (and fetch times) stay
    elif code:
        record_partial(r, items, fetched, now)   # FEAT-349: the raw cache saves what came, a retry fetches the rest
        if code == 3:   # FEAT-314: a 4xx, never retried (retry.json)
            raise Failed(f"a download was refused (a 4xx: not retried; {os.path.join(r.raw, 'fetch_log.txt')} lists "
                         "it): fix the manifest or the config, then run again")
        if code == 2:
            raise Failed(f"some downloads failed ({os.path.join(r.raw, 'fetch_log.txt')} lists them): run again, "
                         "it resumes")
        raise Failed(f"fetch.ps1 exited {code}")
    check_raw(r)
    fetch_index.drop_kept(r.raw, items)
    if set(again) & set(fetched):
        r.state["fetch_aged"] = fetch_index.stamp(now)   # a build input: the pack is built again on the new OSM
    fetch_index.record(r.raw, items, fetched, now)


def record_partial(r, items, fetched, now):
    """FEAT-349: after a failed fetch, fetch_index.json for the items whose file is on disk. Each is right for this
    manifest (prune removed the stale ones; the rest were kept or just fetched, and fetch.ps1 renames a file into place
    only once it is whole); a missing item gets no entry, and a kept OSM copy keeps its old one. FETCH_COMPLETE.txt
    goes: it may be left from a whole fetch for an older manifest, and this folder is not whole for this one."""
    try:
        os.remove(os.path.join(r.raw, fetch_index.COMPLETE))
    except FileNotFoundError:
        pass
    have = [i for i in items if os.path.isfile(fetch_index._file(r.raw, i["path"]))]
    fetch_index.record(r.raw, have, [p for p in fetched if os.path.isfile(fetch_index._file(r.raw, p))], now)


def fell_back(r, items, fell, why):
    """FEAT-704: the items in `fell` are served from their last good copy: a warning each, with the day it was
    fetched, a fetch_fallbacks.json entry (the run summary and the publish PR name them) and a line per host in
    $SBA_RETRY_LOG (build_failures.py counts them on the metrics branch)"""
    index, hosts = fetch_index.load(r.raw), {}
    for item in items:
        if item["path"] in fell:
            host = urlparse(item["url"]).hostname or ""
            day = fetch_index.fetched_day(index, item["path"])
            warn(f"fell back: {item['path']} (fetched {day}, {why})")
            r.fallbacks.append({"path": item["path"], "host": host, "fetched": day, "why": why})
            hosts[host] = hosts.get(host, 0) + 1
    if os.environ.get("SBA_RETRY_LOG") and hosts:
        with open(os.environ["SBA_RETRY_LOG"], "a", encoding="utf-8") as f:
            f.writelines(json.dumps({"tool": "fallback", "host": h, "fallbacks": n}) + "\n" for h, n in hosts.items())


def failed_items(raw):
    """the paths fetch.ps1's last run listed as failed (fetch_log.txt, which every run appends to); None when the
    log has no such list"""
    try:
        with open(os.path.join(raw, "fetch_log.txt"), encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    starts = [k for k, ln in enumerate(lines) if FETCH_START.search(ln)]
    run = lines[starts[-1]:] if starts else lines
    marks = [k for k, ln in enumerate(run) if ln.endswith(FETCH_FAILED)]
    if not marks:
        return None
    return [ln.split("  ", 1)[1].strip() for ln in run[marks[-1] + 1:] if "  " in ln and ln.split("  ", 1)[1].strip()]


FETCH_START = re.compile(r"^\S+  Manifest \S+: \d+ items -> ")   # fetch.ps1's first log line
FETCH_FAILED = "Failed items (re-run this script to retry them):"


def few(paths):
    return ", ".join(paths[:5]) + (", ..." if len(paths) > 5 else "")


def osm_plan(r, ctx):
    """FEAT-348, once per build (decide and fetch_run both ask): the osm/ items to fetch again, the ones past the
    90-day backstop and the ones the Overpass change check finds edited, saying so in the log"""
    if r.osm_again is None:
        r.osm_again = plan_osm(r, ctx)
    return r.osm_again


def plan_osm(r, ctx):
    try:
        items = manifest_items(r)
    except (OSError, ValueError, KeyError):
        return []
    now, index = ctx.now(), fetch_index.load(r.raw)
    aged = fetch_index.over_age(r.raw, items, now, index)
    if aged:
        oldest = min(index[p]["fetched"] for p in aged)[:10]
        print(f"  osm: last fetched {oldest}, over {fetch_index.MAX_AGE_DAYS['osm/']} days, fetched again "
              f"({few(aged)})")
    look = [i for i in items if i["path"].startswith(osm_check.PREFIX) and i["path"] not in aged
            and (e := index.get(i["path"])) and e["fetched"] and e["key"] == fetch_index.item_key(i)
            and os.path.isfile(fetch_index._file(r.raw, i["path"]))]
    if not look:          # nothing fetched yet, or no fetch time yet (recorded now, checked from then)
        return aged
    since = {i["path"]: index[i["path"]]["fetched"] for i in look}
    day = min(since.values())[:10]
    try:
        got = osm_check.check(look, since, ctx.overpass)
    except osm_check.CheckFailed as e:
        warn(f"osm: check failed, kept the cached copy ({e})")
        fell_back(r, items, since, "the OpenStreetMap change check failed")
        return aged
    edited = [p for p, n in got.items() if n > 0]
    if edited:
        print(f"  osm: {sum(got.values())} elements edited since {day}, fetched again ({few(edited)})")
    else:
        print(f"  osm: unchanged since {day}")
    return aged + edited


def no_pistes_anywhere(r, d):
    """FEAT-314: an empty pistes_wide is a real answer, not an Overpass error, when it carries no remark and the
    resort's own OSM data has no downhill piste either (Aspen Hills, skimap/18287: no OSM runs in the whole box).
    cover.py reads an empty list as no strips to burn in."""
    if d.get("remark") or not isinstance(d.get("elements"), list):
        return False
    try:
        with open(os.path.join(r.raw, "osm", "ski.json"), encoding="utf-8") as fh:
            own = json.load(fh).get("elements") or []
    except (OSError, ValueError):
        return False
    return not any((e.get("tags") or {}).get("piste:type") == "downhill" for e in own)


def check_raw(r):
    """the pack-build skill's raw checks: every layer there, the OSM files real JSON (an Overpass error page is
    HTML or a JSON "remark" with no elements). Land cover and pistes_wide are required unless the config turns
    land cover off (DATA-022 item 8: cover.py skips the far levels without them, and the far terrain reads as camo),
    the far ring's lidar when the config has lidar.far (item 8b), and place names in the US (FEAT-235)"""
    miss = []
    need = raw_need(r.cfg)
    osm_need = list(OSM_NEED)
    if not (r.cfg.get("lidar") and r.cfg.get("naip")) and not (r.cfg.get("landcover") or {}).get("enabled", True):
        raise Failed("the config has no lidar or no NAIP, so its trees or masks come from the land cover, "  # FEAT-225
                     "but landcover.enabled is false: turn it on and run again with --force manifest")
    if (r.cfg.get("landcover") or {}).get("enabled", True):
        need["WorldCover land cover"] = (os.path.join("landcover", "worldcover"), None)
        need["ETH canopy height"] = (os.path.join("landcover", "eth_canopy"), None)
        osm_need.append("pistes_wide")
    if (r.cfg.get("lidar") or {}).get("far"):
        need["far ring lidar (ept_far)"] = ("ept_far", None)
    if r.cfg.get("winter_rock"):   # FEAT-874
        need["winter photos (Sentinel-2)"] = ("winter", None)
    import placenames
    if placenames.states_of(r.cfg) and not r.cfg.get("source_only"):   # FEAT-235: GNIS and Census towns (US only;
        # FEAT-268: a relocate source's names are never read)
        need["place names (GNIS)"] = ("names", None)
    for name, (d, f) in need.items():
        p = os.path.join(r.raw, d)
        if not os.path.isdir(p) or not os.listdir(p) or (f and not os.path.isfile(os.path.join(p, f))):
            miss.append(name)
    for q in osm_need:
        p = os.path.join(r.raw, "osm", f"{q}.json")
        try:
            with open(p, encoding="utf-8") as fh:
                d = json.load(fh)
            if not d.get("elements") and not (q == "pistes_wide" and no_pistes_anywhere(r, d)):
                miss.append(f"OSM {q} (no elements{': ' + d['remark'][:80] if d.get('remark') else ''})")
        except (OSError, ValueError):
            miss.append(f"OSM {q} (missing or not JSON)")
    if miss:
        raise Failed(f"raw data incomplete in {r.raw}: {', '.join(miss)}. Delete any bad files and run again with "
                     "--force fetch (it downloads only what is missing)")


def landfire_needed(r):
    return r.cfg.get("country", "US") == "US"


def landfire_inputs(r):
    return sha(r.cfg.get("lonlat_bbox"), r.cfg.get("crs"))


def landfire_present(r):
    return all(glob.glob(os.path.join(r.raw, d, "*.tif")) for _, d in LANDFIRE)


def landfire_run(r, ctx):
    if not landfire_needed(r):
        print("  outside the US: no LANDFIRE")
        return
    email = ctx.email or os.environ.get("LANDFIRE_EMAIL")
    if not email and ctx.interactive:
        try:
            email = input("Email address for the LANDFIRE service (LFPS asks for one for its statistics): ").strip()
        except EOFError:          # no console after all (a background run)
            email = None
    if not email:
        raise Failed("LANDFIRE needs an email address for the LFPS service: --email <address> or set LANDFIRE_EMAIL")
    force = ctx.forced("landfire") or (r.state.get("landfire") not in (None, landfire_inputs(r)))
    for prod, _ in LANDFIRE:
        cmd = ["node", os.path.join(HERE, "fetch_landfire.mjs"), r.slug, prod,
               "--raw", os.path.dirname(os.path.normpath(r.raw))] + (["--force"] if force else [])
        if ctx.run(cmd, env={"LANDFIRE_EMAIL": email}):
            raise Failed(f"fetch_landfire.mjs {prod} failed (LFPS jobs queue; run again later)")


def grooming_inputs(r):
    return sha(r.cfg.get("terrain_status_url"))


def grooming_present(r):
    return not r.cfg.get("terrain_status_url") or bool(glob.glob(os.path.join(r.raw, "grooming", "*.json")))


def grooming_run(r, ctx):
    if not r.cfg.get("terrain_status_url"):
        print("  no terrain_status_url: groomed runs come from OSM tags only")
        return
    if ctx.run([sys.executable, os.path.join(HERE, "fetch_grooming.py"), r.slug, r.raw]):
        raise Failed("fetch_grooming.py failed (the Internet Archive is slow at times; run again, it resumes)")


def build_inputs(r, code=None, out=None):
    groom = sorted(os.path.basename(p) for p in glob.glob(os.path.join(r.raw, "grooming", "*.json")))
    parts = [file_sha(r.cfg_path), manifest_items_sha(r), r.state.get("fetch"), r.state.get("landfire"), groom,
             code or pipeline_code(), out or r.out]
    for s in r.sources():      # FEAT-268: a relocate source's data is an input too (none: the formula as before)
        parts.append([s.slug, file_sha(s.cfg_path), manifest_items_sha(s), s.state.get("fetch"), s.state.get("landfire")]
                     + ([fetch_aged(s)] if fetch_aged(s) else []))
    if fetch_aged(r):          # FEAT-348: data fetched again for age (none: the formula as before)
        parts.append(fetch_aged(r))
    if os.path.isfile(paths.parks_path(r.slug, r.resorts)):      # BUG-304: the parks whose ground is groomed (none: as before)
        import parks
        with open(paths.parks_path(r.slug, r.resorts), encoding="utf-8") as f:
            key = parks.build_key(json.load(f))
        parts += [key] if key else []
    return sha(*parts)


def fetch_aged(r):
    """FEAT-348: when the fetch last got files again for their age, from the raw folder's state (with raw_from,
    the data resort's)"""
    if r.data == r.slug:
        return r.state.get("fetch_aged")
    try:
        with open(os.path.join(r.raw, STATE), encoding="utf-8") as f:
            return json.load(f).get("fetch_aged")
    except (OSError, ValueError, AttributeError):
        return None


def built_before_move(r, seen):
    """FEAT-238: True when the recorded build fingerprint `seen` is this build's inputs as SnowboardAnywhere saw
    them (the game's pipeline code at the move, the pack in the game checkout's packs/), this checkout's build code
    is still the moved code, and the pack here is that build (the same build id as the game checkout's copy)"""
    if pipeline_code() not in (MOVED["code"], *MOVED.get("same", ())):
        return False
    old_out = os.path.join(paths.game_repo(), "packs", r.slug)
    if seen != build_inputs(r, MOVED["game_code"], old_out):
        return False
    try:
        with open(os.path.join(old_out, "meta.json"), encoding="utf-8") as f:
            old_build = json.load(f).get("build")
    except (OSError, ValueError):
        old_build = None
    return old_build is None or old_build == (meta(r) or {}).get("build")


def meta(r):
    try:
        with open(os.path.join(r.out, "meta.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def build_present(r):
    """the pack is there, in this pipeline's format"""
    from packwriter import FORMAT_VERSION
    m = meta(r)
    return bool(m) and m.get("formatVersion") == FORMAT_VERSION


def build_adoptable(r):
    """a pack with no recorded build counts as built only when its pipeline commit has this pipeline's code"""
    return build_present(r) and same_code(meta(r).get("pipeline"))


def check_sources(r):
    """FEAT-268: every relocate source fetched (raw layers, LANDFIRE) before the pack that pastes it builds"""
    for s in r.sources():
        if not s.cfg.get("source_only"):
            raise Failed(f"relocate source {s.slug} is not marked \"source_only\": true in {s.cfg_path}")
        if not fetch_present(s) or not os.path.isfile(s.man_path):
            raise Failed(f"relocate source {s.slug} is not fetched ({s.raw}): python pipeline/build_resort.py "
                         f"{s.slug} --stop-after landfire")
        check_raw(s)
        if landfire_needed(s) and not landfire_present(s):
            raise Failed(f"relocate source {s.slug} has no LANDFIRE clips: python pipeline/build_resort.py "
                         f"{s.slug} --stop-after landfire")


def build_run(r, ctx):
    from packwriter import FORMAT_VERSION
    check_sources(r)
    t = time.time()
    if ctx.run([sys.executable, os.path.join(HERE, "build_pack.py"), r.slug, r.raw, r.out]):
        raise Failed("build_pack.py failed: the log above names the stage (pack-build skill, Common failures)")
    m = meta(r)
    if not m:
        raise Failed(f"build_pack.py wrote no {os.path.join(r.out, 'meta.json')}")
    if m.get("formatVersion") != FORMAT_VERSION:
        raise Failed(f"meta.json is format {m.get('formatVersion')}, this pipeline writes {FORMAT_VERSION}")
    print(f"  built in {time.time() - t:.0f} s, build {m.get('build')}")


# FEAT-175 step 4: the generated start, menu shots, still, ghosts and compare spots (gen_content.py, the game's
# auto_attract.mjs, propose_spots.py);
# FEAT-243: the hand content from resorts/<slug>/ over them (pack_content.py)
def hand_content(r):
    """FEAT-243: the resort's hand content (pack_content.py copies it into the pack): names and bytes"""
    files = [paths.landmarks_path(r.slug, r.resorts), paths.start_path(r.slug, r.resorts),
             paths.parks_path(r.slug, r.resorts), paths.research_path(r.slug, r.resorts), paths.structures_path(r.slug, r.resorts)]
    d = paths.attract_dir(r.slug, r.resorts)
    files += sorted(glob.glob(os.path.join(d, "*")))
    return [(os.path.relpath(f, paths.resort_dir(r.slug, r.resorts)).replace(os.sep, "/"), file_sha(f))
            for f in files if os.path.isfile(f)]


def parks_inputs(r):
    return sha(r.slug)      # once: a park stays put between builds, and only --force parks makes it again


def parks_present(r):
    import park_gen
    return park_gen.done(r.out, r.slug, r.resorts)


def parks_run(r, ctx):
    import park_gen           # FEAT-824
    try:
        return park_gen.make(r.out, r.slug, r.resorts, log=lambda s: print("  " + s))
    except park_gen.Failed as e:
        raise Failed(str(e))


def content_inputs(r):
    m = meta(r) or {}
    return sha(m.get("build"), file_sha(os.path.join(HERE, "gen_content.py")), file_sha(r.cfg_path),
               file_sha(os.path.join(HERE, "pack_content.py")), file_sha(os.path.join(HERE, "parks.py")),
               *(file_sha(os.path.join(HERE, f)) for f in ("park_trees.py", "park_lights.py", "park_ground.py", "structures.py")),
               hand_content(r))


def content_present(r):
    """gen_content.py ran on this build (meta.generated, also when it found no start or shots; a build drops it)"""
    m = meta(r) or {}
    return "generated" in m or (m.get("start") or {}).get("source") == "generated"


def content_run(r, ctx):
    if ctx.run([sys.executable, os.path.join(HERE, "gen_content.py"), r.out, "--config", r.cfg_path, "--no-hand"]):
        raise Failed("gen_content.py failed: the log above says where")
    # FEAT-243: then the hand content (landmarks, a placed start, a hand-made menu), which wins over the generated
    import pack_content       # in process: a copy of a few small files
    try:
        pack_content.apply(r.out, r.slug, r.resorts, log=lambda s: print("  " + s))
    except SystemExit as e:
        raise Failed(f"pack_content.py: {e}")


def game_tool(rel):
    """the game checkout's file `rel` (game/tools/...), or None without one (paths.game_repo: SBA_GAME_REPO)"""
    p = os.path.join(paths.game_repo(), *rel.split("/"))
    return p if os.path.isfile(p) else None


def attract_index(r):
    try:
        with open(os.path.join(r.out, "attract", "index.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def attract_inputs(r):
    m = meta(r) or {}
    start = m.get("start") or {}
    # BUG-319: the takes ride from a hand start, which can move with the shots unchanged
    hand = [[start.get(k) for k in ("x", "y", "run")]] if start.get("source") in ("landmark", "placed") else []
    return sha(m.get("build"), file_sha(os.path.join(r.out, "attract", "shots.json")), *hand)


def attract_present(r):
    """a generated menu is done when it has its ghost takes and stills in the TS layer and in the layer of every
    other engine that has a still tool here (attract_engines), so a game that gains a tool gets its stills"""
    idx = attract_index(r)
    if idx is None:                     # done when gen_content.py found no camera spot: nothing to render
        return ((meta(r) or {}).get("generated") or {}).get("shots") == 0
    if not idx:
        return False
    layers, build = dict(attract_engines.layers(idx)), (meta(r) or {}).get("build")
    # a hand-made menu brings its own takes and TS still, or none
    ts = not idx.get("generated") or bool(idx.get("ghosts") and layers[attract_engines.ROOT].get("stills"))
    # the others are pictures of this very build: a carried one is only for a runner that can't take its own
    return ts and all(any(look.get("pack") == build for look in ((layers.get(e) or {}).get("looks") or {}).values())
                      for e, (find, _) in ATTRACT_TOOLS.items() if e != attract_engines.ROOT and find()[0])


def packs_folder(r):
    """the folder that holds the pack; the games read <folder>/<slug>/, so the pack's folder must be its slug"""
    if os.path.basename(os.path.normpath(r.out)) != r.slug:
        raise Failed(f"the game serves packs by slug: {r.out} must be named {r.slug}")
    return os.path.dirname(os.path.normpath(r.out))


def with_packs(r, fn):
    """run fn() with SHOT_PACKS at the folder that holds the pack (the game's tools serve /packs/<slug>/ from it)"""
    folder = packs_folder(r)
    old = os.environ.get("SHOT_PACKS")
    os.environ["SHOT_PACKS"] = folder
    try:
        return fn()
    finally:
        if old is None:
            os.environ.pop("SHOT_PACKS", None)
        else:
            os.environ["SHOT_PACKS"] = old


def attract_run(r, ctx):
    """FEAT-425: each engine (attract_engines.ENGINES) renders its stills with its tool, or is skipped with why. A
    hand-made menu's shots, takes and TS still are left alone; the other engines still picture its shot."""
    idx = attract_index(r)
    hand = idx is not None and not idx.get("generated")
    if not os.path.isfile(os.path.join(r.out, "attract", "shots.json")):
        print("  no generated shots (gen_content.py found no camera spot): no menu still or ghosts")
        return
    done = True
    for engine in attract_engines.ENGINES:
        find, render = ATTRACT_TOOLS.get(engine, (lambda: (None, NO_ATTRACT_TOOL), None))
        tool, why = find()
        if hand and engine == attract_engines.ROOT:
            tool, why = None, "the pack's attract/ is hand-made: left alone"
        if tool:
            print(f"  {engine}: {tool}")
            done = render(r, ctx, tool) is not False and done
        else:
            print(f"  {engine}: skipped: {why}")
    return None if done else False


def ts_attract(r, ctx, tool):
    """the TS game's tools/auto_attract.mjs: the root layer's still and the ghost takes, after `npx vite build`"""
    game = os.path.dirname(os.path.dirname(tool))
    if ctx.run([shutil.which("npx") or "npx", "vite", "build"], game):
        raise Failed("the game did not build (cd game && npx vite build)")
    code = with_packs(r, lambda: ctx.run(["node", os.path.join("tools", "auto_attract.mjs"), r.slug], game))
    if code == 1:
        print("  warning: auto_attract.mjs has things to look at (above); the still and takes are written")
    elif code:
        raise Failed(f"auto_attract.mjs exited {code} (above)")


def unity_attract_run(r, ctx, repo):
    """FEAT-470: the Unity game's menu still (unity_attract.py), after the TS tool wrote its layer and the takes.
    A failed shoot is a soft failure: the stage is not recorded and runs again, but one broken Editor setup
    (a lapsed licence, a compile error) does not stop the later stages or the publish."""
    packs_folder(r)
    try:
        unity_attract.shoot(r.out, r.slug, repo, ctx.run)
    except unity_attract.ShootFailed as e:
        print(f"  warning: unity: {e}")
        return False


def ts_find():
    tool = game_tool(TS_ATTRACT)
    return tool, None if tool else f"no {TS_ATTRACT} in a game checkout at {paths.game_repo()}"


def spots_inputs(r):
    return sha(r.slug)            # once: the proposals are a start; Drew's own spots then live there


def spots_present(r):
    return bool(glob.glob(os.path.join(paths.compare_dir(r.slug, r.resorts), "*", "spot.json")))


def spots_run(r, ctx):
    code = ctx.run([sys.executable, os.path.join(HERE, "propose_spots.py"), r.out, "--out", paths.compare_dir(r.slug, r.resorts)])
    if code:
        raise Failed(f"propose_spots.py exited {code} (above)")


def index_inputs(r):
    return None      # always: cheap, and another pack may have changed the index


def index_present(r):
    return False


def index_run(r, ctx):
    from packwriter import index_packs
    packs = os.path.dirname(os.path.normpath(r.out))
    index_packs(packs)
    with open(os.path.join(packs, "index.json"), encoding="utf-8") as f:
        if r.slug not in json.load(f)["packs"]:
            raise Failed(f"{r.slug} is not in {os.path.join(packs, 'index.json')}: is {r.out} named {r.slug}?")


def published_inputs(r):
    import published
    groom = sorted(os.path.basename(p) for p in glob.glob(os.path.join(r.raw, "grooming", "*.json")))
    ident = {k: r.cfg.get(k) for k in ("name", "openskidata", "osm_ski_area_way", "relocate", "terrain_status_url",
                                       "utm_bbox", "pack_bbox")}      # FEAT-296: the outside scan reads the box
    return sha(published.VERSION, ident, groom[-1:])


def published_present(r):
    import published
    return os.path.isfile(published.published_path(r.slug, r.resorts))


def published_run(r, ctx):
    cmd = [sys.executable, os.path.join(HERE, "published.py"), r.slug, "--raw", r.raw, "--resorts", r.resorts]
    if ctx.run(cmd):
        print("  published.py failed (Wikidata or Wikipedia not reached?): line 21 uses the figures already in the "
              "resort's folder, or skips without them; the next run tries again")
        return False      # not recorded: a new fingerprint must not sit on figures gathered for older inputs


def report_inputs(r):
    return None      # always: 15 s, and the summary is what the run is for


def report_present(r):
    return False


def report_run(r, ctx):
    cmd = [sys.executable, os.path.join(HERE, "pack_report.py"), r.out, "--raw", r.raw, "--config", r.cfg_path]
    for src in r.sources():     # FEAT-714: what a relocate source's fetch fell back on is in this pack too
        cmd += ["--fallbacks", src.raw]
    code = ctx.run(cmd + (["--gate"] if ctx.gate else []))
    if code and ctx.gate:
        raise Failed("the pack report has MVP lines that do not pass (report.md in the pack): the pack is preview")  # DATA-022
    if code:
        raise Failed(f"pack_report.py exited {code}")


STAGE_FN = {s: (globals()[f"{s}_inputs"], globals()[f"{s}_present"], globals()[f"{s}_run"]) for s in STAGES}
ADOPT = {"build": build_adoptable}     # stricter than "present" for outputs this tool did not record
TS_ATTRACT = "game/tools/auto_attract.mjs"
GAME_TOOL = {"attract": TS_ATTRACT}   # stages that need the game: the TS tool also rides the engine-neutral takes
# FEAT-425: the engines that can render menu stills here, each (find: (its tool, None) or (None, why), render)
ATTRACT_TOOLS = {"ts": (ts_find, ts_attract), "unity": (unity_attract.find, unity_attract_run)}
NO_ATTRACT_TOOL = "no attract still tool for this game in build_resort.py ATTRACT_TOOLS"


# ------------------------------------------------------------------------------------------------ runner

class Context:
    def __init__(self, force=(), email=None, interactive=False, gate=False, runner=run, clock=fetch_index.utc_now,
                 overpass=osm_check.send):
        self.force, self.email, self.interactive, self.gate, self.run = set(force), email, interactive, gate, runner
        self.now, self.overpass = clock, overpass   # FEAT-348: the fetch index's clock, the change check's sender

    def forced(self, stage):
        return "all" in self.force or stage in self.force


DATA_STAGES = ("nodes", "manifest", "fetch", "landfire", "grooming")
SOURCE_WHY = "source only (a relocate source for another pack, not a pack)"


def raw_from_why(r):
    return f"the raw data is from {r.data} (python pipeline/build_resort.py {r.data} fetches it)"


def decide(r, stage, ctx):
    """(run?, why) for one stage"""
    inputs, present, _ = STAGE_FN[stage]
    if r.cfg.get("source_only") and stage not in DATA_STAGES:
        return False, SOURCE_WHY
    if r.data != r.slug and stage in DATA_STAGES:
        return False, raw_from_why(r)
    if stage in GAME_TOOL and not game_tool(GAME_TOOL[stage]):
        return False, f"no {GAME_TOOL[stage]} in a game checkout at {paths.game_repo()} (SBA_GAME_REPO)"
    if ctx.forced(stage):
        return True, "forced"
    fp = inputs(r)
    if fp is None:
        return True, "always runs"
    if stage == "landfire" and not landfire_needed(r):
        return False, "outside the US"
    if stage == "grooming" and not r.cfg.get("terrain_status_url"):
        return False, "no terrain_status_url"
    if stage == "fetch" and present(r) and (again := osm_plan(r, ctx)):
        return True, f"OpenStreetMap to fetch again ({few(again)})"
    seen = r.state.get(stage)
    here = seen is not None and present(r)    # once: the parks' runs the game's check
    if seen == fp and here:
        return False, "inputs unchanged"
    if stage == "build" and here and built_before_move(r, seen):
        return False, MOVED_WHY
    if seen is None and ADOPT.get(stage, present)(r):
        return False, "already on disk (adopted)"
    if seen is None:
        return True, "not done yet"
    return True, "inputs changed" if here else "output missing"


def build(r, ctx, first=None, last=None, dry=False, out=print):
    """run the stages from `first` to `last`; -> 0, or raises Failed"""
    a = STAGES.index(first) if first else 0
    b = STAGES.index(last) if last else len(STAGES) - 1
    for stage in STAGES[a:b + 1]:
        if stage == "fetch" and r.data == r.slug and not dry:
            fetch_index.write_fallbacks(r.raw, [])     # FEAT-704: this run's, written once the stage is done
        go, why = decide(r, stage, ctx)
        out(f"[{stage}] {'run' if go else 'skip'}: {why}")
        if dry:
            continue
        inputs, present, fn = STAGE_FN[stage]
        if go:
            t = time.time()
            if fn(r, ctx) is False:  # a soft failure (published): not recorded, so the next run tries again
                out(f"[{stage}] not done, the build goes on")
                continue
            out(f"[{stage}] done in {time.time() - t:.0f} s")
        elif stage == "fetch":
            check_raw(r)             # data fetched earlier gets the same checks before it is built
            if r.data == r.slug:     # FEAT-348: an index without fetch times (or none) gets them, from now
                fetch_index.record(r.raw, manifest_items(r), now=ctx.now())
        if stage == "fetch" and r.data == r.slug:
            fetch_index.write_fallbacks(r.raw, r.fallbacks)
        if stage in ("nodes", "manifest", "fetch", "build"):
            r.cfg = json.load(open(r.cfg_path, encoding="utf-8"))
        if why == SOURCE_WHY:
            continue
        fp = inputs(r)
        if fp is not None and (go or r.state.get(stage) is None or why == MOVED_WHY):
            r.state[stage] = fp
            r.save()
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("slug")
    ap.add_argument("raw_dir", nargs="?", help="the resort's raw folder (default raw/<slug> in the main checkout, "
                                               "or SBA_RAW_ROOT/<slug>)")
    ap.add_argument("out_dir", nargs="?", help="the pack folder (default packs/<slug>)")
    ap.add_argument("--from", dest="first", choices=STAGES, help="start at this stage")
    ap.add_argument("--stop-after", dest="last", choices=STAGES, help="stop after this stage")
    ap.add_argument("--force", action="append", default=[], choices=STAGES + ["all"], help="run a stage even if done")
    ap.add_argument("--email", help="email for the LANDFIRE service (or LANDFIRE_EMAIL)")
    ap.add_argument("--gate", action="store_true", help="fail unless every MVP line of the pack report passes")  # DATA-022
    ap.add_argument("--dry-run", action="store_true", help="print what would run and why")
    a = ap.parse_args(argv)
    if not os.path.isfile(paths.config_path(a.slug)):
        print(f"no resorts/{a.slug}/{a.slug}.json: `python pipeline/resort.py resolve \"<name>\"` and `plan` make one")
        return 2
    if a.first and a.last and STAGES.index(a.first) > STAGES.index(a.last):
        print("--from comes after --stop-after")
        return 2
    with open(paths.config_path(a.slug), encoding="utf-8") as f:
        data = json.load(f).get("raw_from") or a.slug       # FEAT-268: the resort whose raw data this builds on
    raw = a.raw_dir or os.path.join(default_raw_root(), data)
    out = a.out_dir or os.path.join(paths.PACKS, a.slug)
    r = Resort(a.slug, raw, out)
    print(f"{r.cfg.get('name', a.slug)}: raw {r.raw}, pack {r.out}")
    ctx = Context(a.force, a.email, sys.stdin.isatty(), a.gate)
    t = time.time()
    try:
        build(r, ctx, a.first, a.last, a.dry_run)
    except Failed as e:
        print(f"\nstopped: {e}")
        return 1
    print(f"\n{a.slug}: {'checked' if a.dry_run else 'done'} in {time.time() - t:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
