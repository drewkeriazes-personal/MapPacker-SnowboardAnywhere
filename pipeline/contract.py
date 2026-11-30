"""FEAT-239: the pack format contract, checked against the game.

The pack format is the contract between this repo (the producer) and SnowboardAnywhere (the reader); its spec is
docs/pack-format.md here, and its Contract section lists every value both sides must agree on. FEAT-420: the
values a reader shares live in contract/pack-contract.json (schema beside it), loaded here as SHARED; the pipeline
reads them from SHARED and holds no copy. FEAT-421 (SnowboardAnywhere#895): the game reads its own copy of that file,
game/src/pack/contract.json (its tools/sync_contract.mjs; its CI fails on a copy that differs from this repo's main),
and this module compares the two key by key.

The game's side comes from its `main` on GitHub (raw.githubusercontent.com), which is what a published pack has to
load in. `game_repo` (--game-repo, or SBA_GAME_REPO) reads a checkout's working file instead: point it at the
game's contract PR to check the pair before either lands. A contract change lands in the game first or together.

    python pipeline/contract.py [--game-repo DIR]      one line per value; exit 1 on a mismatch, 2 offline
"""
import argparse, json, os, sys, urllib.error, urllib.request
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from paths import CONTRACT, GAME_REPO_URL  # noqa: E402

with open(CONTRACT, encoding="utf-8") as _f:
    SHARED = json.load(_f)

GAME_MAIN_RAW = GAME_REPO_URL.replace("https://github.com/", "https://raw.githubusercontent.com/") + "/main/"
GAME_CONTRACT = "game/src/pack/contract.json"   # FEAT-421: the game's copy of contract/pack-contract.json


class GameUnreachable(Exception):
    """the game's main could not be read (offline, or GitHub down)"""


def game_source(rel: str, game_repo: str | None = None, timeout: float = 5.0) -> tuple[str, str]:
    """(text of the game file `rel`, where it came from). `game_repo` or SBA_GAME_REPO: that checkout's working
    file; else the game's main on GitHub. Raises GameUnreachable when GitHub can't be reached, FileNotFoundError
    when the file is not there."""
    repo = game_repo or os.environ.get("SBA_GAME_REPO")
    if repo:
        p = os.path.join(repo, *rel.split("/"))
        with open(p, encoding="utf-8") as f:
            return f.read(), p
    return _fetch_main(rel, timeout), GAME_MAIN_RAW + rel


@lru_cache(maxsize=None)
def _fetch_main(rel: str, timeout: float) -> str:
    url = GAME_MAIN_RAW + rel
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise FileNotFoundError(f"{url}: 404, the game's main has no {rel}") from e
        raise GameUnreachable(f"{url}: HTTP {e.code}") from e
    except (urllib.error.URLError, OSError) as e:   # no network, DNS, timeout
        raise GameUnreachable(f"{url}: {getattr(e, 'reason', e)}") from e


# ------------------------------------------------------------------ comparisons: None when they agree
def format_mismatch(ours: int, game: int) -> str | None:
    """the bump rule (docs/pack-format.md > formatVersion): the game reads a new format first or together"""
    if ours == game:
        return None
    if ours > game:
        return (f"this pipeline writes pack format {ours}, the game's main reads {game}: land the game's format PR "
                f"first (formatVersion in {GAME_CONTRACT}), or test the pair with --game-repo / SBA_GAME_REPO")
    return (f"the game's main reads pack format {game}, this pipeline writes {ours}: every pack built here would show "
            f"'needs rebuild'; land this repo's format PR (formatVersion in contract/pack-contract.json)")


def value_mismatch(key: str, ours, game) -> str | None:
    if ours == game:
        return None
    return f"{key} {json.dumps(ours)} here, {json.dumps(game)} in the game's {GAME_CONTRACT}: run node tools/sync_contract.mjs in the game"


def check(game_repo: str | None = None) -> list[tuple[str, str | None, str]]:
    """[(value, mismatch or None, where the game's side came from)], one row per top-level key of the contract.
    Raises GameUnreachable when the game's main can't be read, FileNotFoundError when it has no copy."""
    src, where = game_source(GAME_CONTRACT, game_repo)
    game = json.loads(src)
    out = []
    for key in sorted((set(SHARED) | set(game)) - {"$schema"}):
        if key == "formatVersion":
            bad = format_mismatch(SHARED[key], game.get(key, 0))
        else:
            bad = value_mismatch(key, SHARED.get(key), game.get(key))
        out.append((key, bad, where))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--game-repo", help="read this game checkout's working file instead of the game's main on GitHub")
    a = ap.parse_args(argv)
    try:
        rows = check(a.game_repo)
    except GameUnreachable as e:
        print(f"can't read the game's main ({e}); offline? --game-repo checks against a local checkout")
        return 2
    except FileNotFoundError as e:
        print(f"FAIL  no {GAME_CONTRACT} in the game ({e}): the game's FEAT-421 PR lands first")
        return 1
    for name, bad, where in rows:
        print(f"{'FAIL' if bad else 'ok  '}  {name}" + (f": {bad}" if bad else ""))
    print(f"game side: {a.game_repo or os.environ.get('SBA_GAME_REPO') or GAME_MAIN_RAW}")
    return 1 if any(bad for _, bad, _ in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
