"""FEAT-239: the pack format contract, checked against every game that reads packs.

The pack format is the contract between this repo (the producer) and the games that read packs; its spec is
docs/pack-format.md here, and its Contract section lists every value both sides must agree on. FEAT-420: the
values a reader shares live in contract/pack-contract.json (schema beside it), loaded here as SHARED; the pipeline
reads them from SHARED and holds no copy. FEAT-421 (SnowboardAnywhere#895): a game reads its own copy of that file
(the TS game's game/src/pack/contract.json, its tools/sync_contract.mjs), and this module compares the two key by key.
FEAT-422: contract/consumers.json lists the games (CONSUMERS) and where each one's copy lives. A blocking consumer's
mismatch or missing copy fails; an advisory one's warns (a GitHub annotation in Actions) and passes.

Each game's side comes from its `main` on GitHub (raw.githubusercontent.com), which is what a published pack has to
load in. A local checkout's working file is read instead with --checkout NAME=DIR or the consumer's `checkoutEnv`
(SBA_GAME_REPO for the TS game, which --game-repo also sets): point it at a game's contract PR to check the pair
before either lands. A contract change lands in the blocking games first or together.

    python pipeline/contract.py [--game-repo DIR] [--checkout NAME=DIR]
        one line per consumer and value; exit 1 on a blocking mismatch, 2 when a blocking game can't be read
"""
import argparse, json, os, sys, urllib.error, urllib.request
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from paths import CONTRACT  # noqa: E402

with open(CONTRACT, encoding="utf-8") as _f:
    SHARED = json.load(_f)
with open(os.path.join(os.path.dirname(CONTRACT), "consumers.json"), encoding="utf-8") as _f:
    CONSUMERS = json.load(_f)["consumers"]
TS = next(c for c in CONSUMERS if c["name"] == "ts")   # the TS game: game/src/pack/contract.json (FEAT-421)


class GameUnreachable(Exception):
    """a game's main could not be read (offline, or GitHub down)"""


def main_url(consumer: dict) -> str:
    return f"https://raw.githubusercontent.com/{consumer['repo']}/main/{consumer['contract']}"


def game_source(consumer: dict = TS, checkout: str | None = None, timeout: float = 5.0) -> tuple[str, str]:
    """(text of the consumer's contract copy, where it came from). `checkout`, else the consumer's `checkoutEnv`:
    that checkout's working file; else its main on GitHub. Raises GameUnreachable when GitHub can't be reached,
    FileNotFoundError when the file is not there."""
    repo = checkout or os.environ.get(consumer["checkoutEnv"])
    if repo:
        p = os.path.join(repo, *consumer["contract"].split("/"))
        with open(p, encoding="utf-8") as f:
            return f.read(), p
    return _fetch(main_url(consumer), timeout), main_url(consumer)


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


# ------------------------------------------------------------------ comparisons: None when they agree
def format_mismatch(ours: int, game: int, consumer: dict = TS) -> str | None:
    """the bump rule (docs/pack-format.md > formatVersion): the game reads a new format first or together"""
    if ours == game:
        return None
    if ours > game:
        return (f"this pipeline writes pack format {ours}, {consumer['repo']} main reads {game}: land the game's "
                f"format PR first (formatVersion in {consumer['contract']}), or test the pair with --checkout")
    return (f"{consumer['repo']} main reads pack format {game}, this pipeline writes {ours}: every pack built here "
            f"would show 'needs rebuild'; land this repo's format PR (formatVersion in contract/pack-contract.json)")


def value_mismatch(key: str, ours, game, consumer: dict = TS) -> str | None:
    if ours == game:
        return None
    fix = f": run {consumer['sync']} there" if consumer["sync"] else ""
    return f"{key} {json.dumps(ours)} here, {json.dumps(game)} in {consumer['repo']}'s {consumer['contract']}{fix}"


def check(consumer: dict = TS, checkout: str | None = None) -> list[tuple[str, str | None, str]]:
    """[(value, mismatch or None, where the game's side came from)], one row per top-level key of the contract.
    Raises GameUnreachable when the game's main can't be read, FileNotFoundError when it has no copy."""
    src, where = game_source(consumer, checkout)
    game = json.loads(src)
    out = []
    for key in sorted((set(SHARED) | set(game)) - {"$schema"}):
        if key == "formatVersion":   # M-3: the consumer's readable range (consumers.json) replaces this equality
            bad = format_mismatch(SHARED[key], game.get(key, 0), consumer)
        else:
            bad = value_mismatch(key, SHARED.get(key), game.get(key), consumer)
        out.append((key, bad, where))
    return out


def report(level: str, consumer: dict, msg: str) -> None:
    """one line; an advisory WARN is a GitHub warning annotation too, in Actions"""
    print(f"{level}  {consumer['name']}: {msg}")
    if level == "WARN" and os.environ.get("GITHUB_ACTIONS") == "true":
        print(f"::warning title=pack contract: {consumer['name']} (advisory)::{msg}")


def check_consumer(consumer: dict, checkout: str | None = None) -> int:
    """print the consumer's lines; 1 for a blocking mismatch or missing copy, 2 for a blocking game that can't be
    read, else 0 (an advisory consumer's problems only warn)"""
    blocking = consumer["blocking"]
    level = "FAIL" if blocking else "WARN"
    try:
        rows = check(consumer, checkout)
    except GameUnreachable as e:
        report(level, consumer, f"can't read {consumer['repo']} main ({e}); offline? --checkout reads a local one")
        return 2 if blocking else 0
    except FileNotFoundError as e:
        report(level, consumer, f"no {consumer['contract']} in {consumer['repo']} ({e}): "
                                + ("the game's contract PR lands first" if blocking else "no copy yet"))
        return int(blocking)
    except json.JSONDecodeError as e:
        report(level, consumer, f"{consumer['contract']} in {consumer['repo']} is not valid JSON: {e}")
        return int(blocking)
    for name, bad, _ in rows:
        if bad:
            report(level, consumer, bad)
        else:
            print(f"ok    {consumer['name']}: {name}")
    print(f"      {consumer['name']} ({'blocking' if blocking else 'advisory'}) side: {rows[0][2]}")
    return int(blocking and any(bad for _, bad, _ in rows))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--game-repo", help="the TS game's checkout (the same as --checkout ts=DIR)")
    ap.add_argument("--checkout", action="append", default=[], metavar="NAME=DIR",
                    help="read this consumer's copy from a checkout's working file instead of its main on GitHub")
    a = ap.parse_args(argv)
    checkouts = dict(c.split("=", 1) for c in a.checkout)
    if a.game_repo:
        checkouts["ts"] = a.game_repo
    codes = [check_consumer(c, checkouts.get(c["name"])) for c in CONSUMERS]
    return 1 if 1 in codes else max(codes)


if __name__ == "__main__":
    sys.exit(main())
