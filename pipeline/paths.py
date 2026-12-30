"""FEAT-238: where the pipeline reads and writes, now that it lives in MapPacker-SnowboardAnywhere.

    resorts/<slug>/                                   a folder per resort (FEAT-244): <slug>.json (the config), the
                                                      EPT node lists it names and <slug>-plan.md; resort.py
                                                      writes them, every stage reads them. Hand content (FEAT-243,
                                                      pack_content.py copies it into the pack): landmarks.json,
                                                      start.json, attract/ (FEAT-605: the menu's ghost takes and shots),
                                                      compare/ (FEAT-426: the compare spots, <spot>/spot.json);
                                                      runner.json (FEAT-342) when the free runner can't build it,
                                                      tree-line-rules.json (FEAT-690) its own tree line spots,
                                                      parks.json (DATA-018) its terrain parks' layout
                                                      (park_gen.py's when it says generated, FEAT-824)
    manifests/<slug>.json                             download lists (gen_manifest.py)
    packs/<slug>/                                     built packs (this checkout's; gitignored)
    raw/<slug>/                                       raw data: SBA_RAW_ROOT, else raw/ in the main checkout,
                                                      which every worktree shares
    ../SnowboardAnywhere                              the game, for the headless ride, the menu stage and a
                                                      hand-made menu still in the game (pack_report.py line 17):
                                                      --game-repo or SBA_GAME_REPO (contract.py reads
                                                      the game's main on GitHub unless one is given)
    ../SnowboardAnywhere_Unity                        the Unity game, for the ride with --engine unity (FEAT-427)
                                                      and its menu still (FEAT-470): --unity-repo or SBA_UNITY_REPO
"""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RESORTS = os.path.join(REPO, "resorts")
MANIFESTS = os.path.join(REPO, "manifests")
PACKS = os.path.join(REPO, "packs")
CONTRACT = os.path.join(REPO, "contract", "pack-contract.json")   # FEAT-420: the values every reader shares
GAME_NAME = "SnowboardAnywhere"
GAME_REPO_URL = "https://github.com/drewkeriazes-personal/SnowboardAnywhere"
UNITY_NAME = "SnowboardAnywhere_Unity"


def resort_dir(slug, resorts=None) -> str:
    """resorts/<slug>/, the resort's folder: its config, the EPT node lists the config names (`nodes_file`, resolved
    in this folder) and its data plan. `resorts` is the folder that holds every resort's (tests pass a temp one);
    None is resorts/ (BUG-116: callers pass their own `resorts_dir=None` straight through)"""
    return os.path.join(resorts or RESORTS, slug)


def config_path(slug, resorts=None) -> str:
    """resorts/<slug>/<slug>.json"""
    return os.path.join(resort_dir(slug, resorts), f"{slug}.json")


def attract_dir(slug, resorts=None) -> str:
    """resorts/<slug>/attract/, the menu shot, its ghost takes and their index.json (FEAT-243)"""
    return os.path.join(resort_dir(slug, resorts), "attract")


def landmarks_path(slug, resorts=None) -> str:
    """resorts/<slug>/landmarks.json, the hand-placed landmarks (FEAT-243)"""
    return os.path.join(resort_dir(slug, resorts), "landmarks.json")


def start_path(slug, resorts=None) -> str:
    """resorts/<slug>/start.json, a hand-placed Free ride start for a resort whose start is not a landmark (FEAT-243)"""
    return os.path.join(resort_dir(slug, resorts), "start.json")


def compare_dir(slug, resorts=None) -> str:
    """resorts/<slug>/compare/, the compare spots (FEAT-426): <spot>/spot.json and notes.md. Both games shoot their own
    stills from these; the stills and the real photos stay out of git (.gitignore)"""
    return os.path.join(resort_dir(slug, resorts), "compare")


def runner_path(slug, resorts=None) -> str:
    """resorts/<slug>/runner.json, where the pack can be built (FEAT-342): {"cloud": false, "reason": "too_big",
    "why": ...} for one the free GitHub runner can't build, so Refresh packs sends it to Drew's PC. Not a build input."""
    return os.path.join(resort_dir(slug, resorts), "runner.json")


def tree_line_rules_path(slug, resorts=None) -> str:
    """resorts/<slug>/tree-line-rules.json, the resort's own tree line spots (FEAT-690, tree_line_rules.py)"""
    return os.path.join(resort_dir(slug, resorts), "tree-line-rules.json")


def structures_path(slug, resorts=None) -> str:
    """resorts/<slug>/structures.json, the buildings and patios no data source outlines (FEAT-884, structures.py)"""
    return os.path.join(resort_dir(slug, resorts), "structures.json")


def parks_path(slug, resorts=None) -> str:
    """resorts/<slug>/parks.json, the terrain parks' layout (DATA-018, parks.py; pack_content.py applies it)"""
    return os.path.join(resort_dir(slug, resorts), "parks.json")


def research_path(slug, resorts=None) -> str:
    """resorts/<slug>/park-research.json, what was read about its terrain parks (FEAT-890, park_research.py)"""
    return os.path.join(resort_dir(slug, resorts), "park-research.json")


def main_checkout(repo=REPO) -> str:
    """the main checkout of this repo (a worktree's is the folder that holds the shared .git); `repo` outside git"""
    try:
        common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=repo,
                                capture_output=True, text=True, check=True).stdout.strip()
        return os.path.dirname(os.path.normpath(common))
    except (OSError, subprocess.CalledProcessError):
        return repo


def raw_root(repo=REPO) -> str:
    """where raw data lives: SBA_RAW_ROOT, else raw/ in the main checkout. Every worktree shares the main
    checkout's raw/ (a worktree's own raw/ is empty: a run there would fetch the resort again from scratch)"""
    if os.environ.get("SBA_RAW_ROOT"):
        return os.path.abspath(os.environ["SBA_RAW_ROOT"])
    return os.path.join(main_checkout(repo), "raw")


def game_repo(override=None, repo=REPO) -> str:
    """the game checkout: `override` (--game-repo), else SBA_GAME_REPO, else SnowboardAnywhere next to the main
    checkout (C:\\Users\\Drew\\git\\SnowboardAnywhere on Drew's PC). The path, whether or not it is there."""
    p = override or os.environ.get("SBA_GAME_REPO") or os.path.join(os.path.dirname(main_checkout(repo)), GAME_NAME)
    return os.path.abspath(p)


def unity_repo(override=None, repo=REPO) -> str:
    """the Unity game checkout: `override` (--unity-repo), else SBA_UNITY_REPO (its checkoutEnv in
    contract/consumers.json), else SnowboardAnywhere_Unity next to the main checkout. The path, there or not."""
    p = override or os.environ.get("SBA_UNITY_REPO") or os.path.join(os.path.dirname(main_checkout(repo)), UNITY_NAME)
    return os.path.abspath(p)


def unity_editor(version: str) -> str:
    """the Unity Editor for `version`: UNITY_EDITOR, else Unity Hub's default install path (as the Unity repo's
    tools/unity_spots.mjs finds it). The path, whether or not it is there."""
    if os.environ.get("UNITY_EDITOR"):
        return os.environ["UNITY_EDITOR"]
    if sys.platform == "darwin":
        return f"/Applications/Unity/Hub/Editor/{version}/Unity.app/Contents/MacOS/Unity"
    if sys.platform == "win32":
        return rf"C:\Program Files\Unity\Hub\Editor\{version}\Editor\Unity.exe"
    return os.path.expanduser(f"~/Unity/Hub/Editor/{version}/Editor/Unity")


def has_game(path) -> bool:
    return os.path.isfile(os.path.join(path, "game", "package.json"))


def require_game(why, override=None, repo=REPO) -> str:
    """the game checkout, or SystemExit saying what needs it and how to point at it"""
    p = game_repo(override, repo)
    if not has_game(p):
        raise SystemExit(f"{why} needs the game: no SnowboardAnywhere checkout at {p}. Clone {GAME_REPO_URL} "
                         f"next to this repo, or pass --game-repo <path> (or set SBA_GAME_REPO)")
    return p
