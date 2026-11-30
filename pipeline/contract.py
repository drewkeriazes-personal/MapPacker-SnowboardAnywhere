"""FEAT-239: the pack format contract, checked against every game that reads packs.

The pack format is the contract between this repo (the producer) and the games that read packs; its spec is
docs/pack-format.md here, and its Contract section lists every value both sides must agree on. FEAT-420: the
values a reader shares live in contract/pack-contract.json (schema beside it), loaded here as SHARED; the pipeline
reads them from SHARED and holds no copy. FEAT-421 (SnowboardAnywhere#895): a game reads its own copy of that file
(the TS game's game/src/pack/contract.json, its tools/sync_contract.mjs), and this module compares the two key by key.
FEAT-422: contract/consumers.json lists the games (CONSUMERS) and where each one's copy lives. A blocking consumer's
mismatch or missing copy fails; an advisory one's warns (a GitHub annotation in Actions) and passes.
FEAT-423: each game declares the pack formats it reads, `{"reads": [lo, hi]}` in the file its entry's `reads` names
(beside its copy; a game without one reads exactly its copy's formatVersion). FORMAT_VERSION outside a blocking
game's range fails, outside an advisory one's warns. And every format a game reads, up to FORMAT_VERSION, needs a
synth in catalog.json's test list (with --releases, a published release too): the pack that game's CI runs on.

Each game's side comes from its `main` on GitHub (raw.githubusercontent.com), which is what a published pack has to
load in. A local checkout's working file is read instead with --checkout NAME=DIR or the consumer's `checkoutEnv`
(SBA_GAME_REPO for the TS game, which --game-repo also sets): point it at a game's contract PR to check the pair
before either lands. A contract change lands in the blocking games first or together.

    python pipeline/contract.py [--game-repo DIR] [--checkout NAME=DIR] [--releases]
        one line per consumer and value, then one per format in use; exit 1 on a blocking mismatch or a missing
        synth a blocking game reads, 2 when a blocking game can't be read
"""
import argparse, json, os, re, subprocess, sys, urllib.error, urllib.request
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from paths import CONTRACT, REPO  # noqa: E402
from releases import list_releases  # noqa: E402

with open(CONTRACT, encoding="utf-8") as _f:
    SHARED = json.load(_f)
with open(os.path.join(os.path.dirname(CONTRACT), "consumers.json"), encoding="utf-8") as _f:
    CONSUMERS = json.load(_f)["consumers"]
TS = next(c for c in CONSUMERS if c["name"] == "ts")   # the TS game: game/src/pack/contract.json (FEAT-421)
RESORTS_REPO = "drewkeriazes-personal/MapPacker-SnowboardAnywhere"
SYNTH = "synth"


class GameUnreachable(Exception):
    """a game's main could not be read (offline, or GitHub down)"""


def main_url(consumer: dict, rel: str | None = None) -> str:
    return f"https://raw.githubusercontent.com/{consumer['repo']}/main/{rel or consumer['contract']}"


def game_source(consumer: dict = TS, checkout: str | None = None, timeout: float = 5.0,
                rel: str | None = None) -> tuple[str, str]:
    """(text of the consumer's file `rel`, default its contract copy, and where it came from). `checkout`, else the
    consumer's `checkoutEnv`: that checkout's working file; else its main on GitHub. Raises GameUnreachable when
    GitHub can't be reached, FileNotFoundError when the file is not there."""
    rel = rel or consumer["contract"]
    repo = checkout or os.environ.get(consumer["checkoutEnv"])
    if repo:
        p = os.path.join(repo, *rel.split("/"))
        with open(p, encoding="utf-8") as f:
            return f.read(), p
    return _fetch(main_url(consumer, rel), timeout), main_url(consumer, rel)


@lru_cache(maxsize=None)
def _fetch(url: str, timeout: float) -> str:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise FileNotFoundError(f"{url}: 404") from e
        raise GameUnreachable(f"{url}: HTTP {e.code}") from e
    except (urllib.error.URLError, OSError) as e:   # no network, DNS, timeout
        raise GameUnreachable(f"{url}: {getattr(e, 'reason', e)}") from e


def readable(consumer: dict = TS, checkout: str | None = None) -> tuple[int, int, str]:
    """(lo, hi, where): the pack formats the consumer reads, both ends included (FEAT-423), from its `reads` file,
    `{"reads": [lo, hi]}`; a game without one reads exactly its copy's formatVersion. Raises like game_source, and
    ValueError for a `reads` file of another shape."""
    try:
        text, where = game_source(consumer, checkout, rel=consumer["reads"])
    except FileNotFoundError:
        text, where = game_source(consumer, checkout)
        v = json.loads(text).get("formatVersion", 0)
        return v, v, f"its copy's formatVersion, no {consumer['reads']} yet"
    try:
        r = json.loads(text).get("reads")
    except (json.JSONDecodeError, AttributeError) as e:
        raise ValueError(f'{where}: want {{"reads": [lo, hi]}}, not valid: {e}') from None
    if not (isinstance(r, list) and len(r) == 2 and all(type(x) is int for x in r) and 1 <= r[0] <= r[1]):
        raise ValueError(f'{where}: want {{"reads": [lo, hi]}}, whole numbers, 1 <= lo <= hi; got {json.dumps(r)}')
    return r[0], r[1], where


# ------------------------------------------------------------------ comparisons: None when they agree
def span(lo: int, hi: int) -> str:
    return f"{lo}" if lo == hi else f"{lo} to {hi}"


def format_mismatch(ours: int, lo: int, hi: int | None = None, consumer: dict = TS) -> str | None:
    """the bump rule (docs/pack-format.md > formatVersion): FORMAT_VERSION moves only within the range the game's
    main reads, so the game's PR that reads a new format lands first or together"""
    hi = lo if hi is None else hi
    if lo <= ours <= hi:
        return None
    if ours > hi:
        return (f"this pipeline writes pack format {ours}, {consumer['repo']} main reads {span(lo, hi)}: land the "
                f"game's format PR first (its {consumer['reads']}), or test the pair with --checkout")
    return (f"{consumer['repo']} main reads pack format {span(lo, hi)}, this pipeline writes {ours}: every pack "
            f"built here would show 'needs rebuild'; land this repo's format PR (formatVersion in "
            f"contract/pack-contract.json)")


def value_mismatch(key: str, ours, game, consumer: dict = TS) -> str | None:
    if ours == game:
        return None
    fix = f": run {consumer['sync']} there" if consumer["sync"] else ""
    return f"{key} {json.dumps(ours)} here, {json.dumps(game)} in {consumer['repo']}'s {consumer['contract']}{fix}"


def check(consumer: dict = TS, checkout: str | None = None) -> list[tuple[str, str | None, str]]:
    """[(value, mismatch or None, where the game's side came from)], one row per top-level key of the contract.
    Raises GameUnreachable when the game's main can't be read, FileNotFoundError when it has no copy, ValueError for
    a malformed `reads` file."""
    src, where = game_source(consumer, checkout)
    game = json.loads(src)
    lo, hi, _ = readable(consumer, checkout)
    out = []
    for key in sorted((set(SHARED) | set(game)) - {"$schema"}):
        if key == "formatVersion":   # FEAT-423: the range the game reads, not its copy's number (synced after a bump)
            bad = format_mismatch(SHARED[key], lo, hi, consumer)
        else:
            bad = value_mismatch(key, SHARED.get(key), game.get(key), consumer)
        out.append((key, bad, where))
    return out


def report(level: str, name: str, msg: str, why: str = "advisory") -> None:
    """one line; a WARN is a GitHub warning annotation too, in Actions"""
    print(f"{level}  {name}: {msg}")
    if level == "WARN" and os.environ.get("GITHUB_ACTIONS") == "true":
        print(f"::warning title=pack contract: {name} ({why})::{msg}")


def check_consumer(consumer: dict, checkout: str | None = None) -> tuple[int, tuple[int, int] | None]:
    """print the consumer's lines; (1 for a blocking mismatch or missing copy, 2 for a blocking game that can't be
    read, else 0 (an advisory consumer's problems only warn); the formats it reads, None when it can't be read)"""
    blocking, name = consumer["blocking"], consumer["name"]
    level = "FAIL" if blocking else "WARN"
    try:
        rows = check(consumer, checkout)
        lo, hi, reads_from = readable(consumer, checkout)
    except GameUnreachable as e:
        report(level, name, f"can't read {consumer['repo']} main ({e}); offline? --checkout reads a local one")
        return (2 if blocking else 0), None
    except FileNotFoundError as e:
        report(level, name, f"no {consumer['contract']} in {consumer['repo']} ({e}): "
                            + ("the game's contract PR lands first" if blocking else "no copy yet"))
        return int(blocking), None
    except json.JSONDecodeError as e:
        report(level, name, f"{consumer['contract']} in {consumer['repo']} is not valid JSON: {e}")
        return int(blocking), None
    except ValueError as e:   # a malformed reads file (readable)
        report(level, name, str(e))
        return int(blocking), None
    for key, bad, _ in rows:
        if bad:
            report(level, name, bad)
        else:
            print(f"ok    {name}: {key}")
    print(f"      {name} ({'blocking' if blocking else 'advisory'}) side: {rows[0][2]}; reads pack format "
          f"{span(lo, hi)} ({reads_from})")
    return int(blocking and any(bad for _, bad, _ in rows)), (lo, hi)


# ------------------------------------------------------------------ FEAT-423: a synth for every format in use
def formats_in_use(ranges: dict[str, tuple[int, int, bool]], newest: int) -> dict[int, list[str]]:
    """{format: [the consumers that read it]}, for every format up to `newest` (FORMAT_VERSION) some consumer reads;
    `ranges` is {name: (lo, hi, blocking)}. No pack is built in a format above FORMAT_VERSION yet."""
    out: dict[int, list[str]] = {}
    for name, (lo, hi, _) in ranges.items():
        for f in range(lo, min(hi, newest) + 1):
            out.setdefault(f, []).append(name)
    return dict(sorted(out.items()))


def release_of(url: str | None) -> str | None:
    """the release tag in a catalog url, .../releases/download/<tag>/<file>"""
    m = re.search(r"/releases/download/(.+)/[^/]+$", url or "")
    return m.group(1) if m else None


def synth_problems(ranges: dict[str, tuple[int, int, bool]], catalog: dict, newest: int,
                   releases: list[dict] | None = None) -> list[tuple[int, str, str | None, str | None]]:
    """[(format, level, problem or None, release tag)], one per format in use: the catalog's test list needs a synth
    at that format (publish_pack.find_test_pack's rule) and, given `releases` (releases.list_releases), its release
    published with the zip in it. FAIL when a blocking consumer reads the format; WARN for an advisory one's, and for
    `newest` itself, whose synth only main can build (publish_pack.py --synth after the bump merges)."""
    tags = {r["tag_name"]: r for r in releases or []}
    out = []
    for f, names in formats_in_use(ranges, newest).items():
        level = "FAIL" if f != newest and any(ranges[n][2] for n in names) else "WARN"
        entry = next((t for t in catalog.get("test", []) if t.get("slug") == SYNTH
                      and (t.get("pack") or {}).get("formatVersion") == f), None)
        tag = release_of(((entry or {}).get("pack") or {}).get("url"))
        rel = tags.get(tag)
        bad = None
        if not entry:
            bad = f"no synth at pack format {f} in catalog.json's test list, and {', '.join(names)} reads it"
            if f == newest:
                bad += ": run python pipeline/publish_pack.py --synth from main once this format is on main"
        elif releases is not None and (not rel or rel.get("draft")):
            bad = f"the catalog's synth at pack format {f} is release {tag}, which is not published"
        elif releases is not None and not any(a.get("name") == f"{SYNTH}.zip" for a in rel.get("assets", [])):
            bad = f"the catalog's synth at pack format {f} is release {tag}, which has no {SYNTH}.zip"
        out.append((f, level, bad, tag))
    return out


def gh(cmd: list) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=True).stdout


def check_synth(ranges: dict[str, tuple[int, int, bool]], live: bool = False, catalog: dict | None = None) -> int:
    """print one line per format in use; 1 when a format a blocking game reads has no published synth. `live`: ask
    GitHub for the releases too (gh signed in)."""
    if catalog is None:
        with open(os.path.join(REPO, "catalog.json"), encoding="utf-8") as f:
            catalog = json.load(f)
    releases = list_releases(RESORTS_REPO, gh) if live else None
    code = 0
    for f, level, bad, tag in synth_problems(ranges, catalog, SHARED["formatVersion"], releases):
        if bad:
            report(level, SYNTH, bad, "publish it")
            code |= level == "FAIL"
        else:
            print(f"ok    {SYNTH}: pack format {f} ({tag}{', published' if live else ''})")
    return code


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--game-repo", help="the TS game's checkout (the same as --checkout ts=DIR)")
    ap.add_argument("--checkout", action="append", default=[], metavar="NAME=DIR",
                    help="read this consumer's copy from a checkout's working file instead of its main on GitHub")
    ap.add_argument("--releases", action="store_true",
                    help="also check that each synth's release is published (gh api; gh signed in)")
    a = ap.parse_args(argv)
    checkouts = dict(c.split("=", 1) for c in a.checkout)
    if a.game_repo:
        checkouts["ts"] = a.game_repo
    codes, ranges = [], {}
    for c in CONSUMERS:
        code, reads = check_consumer(c, checkouts.get(c["name"]))
        codes.append(code)
        if reads:   # a game that can't be read puts no format in use
            ranges[c["name"]] = (*reads, c["blocking"])
    codes.append(check_synth(ranges, a.releases))
    return 1 if 1 in codes else max(codes)


if __name__ == "__main__":
    sys.exit(main())
