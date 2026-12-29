"""FEAT-824: the Unity game's park check (its docs/dev/park.md > The park check): what the game builds of a proposed park and
whether a rider lands each jump. It is the game's own code, fetched at UNITY_REF and built once with the .NET SDK, so this
repo holds no jump number.
"""
import json
import os
import subprocess
import tempfile

import paths

# a commit of SnowboardAnywhere_Unity's main (Dec 29 2026: a jump is built for the speed pumping gives, FEAT-868). After moving it,
# remake the generated parks (build_resort.py --force parks) and compare
UNITY_REF = "ea9e6f6ac61b0654ee4af3fa284d3726f22a5e90"
UNITY_URL = "https://github.com/drewkeriazes-personal/SnowboardAnywhere_Unity.git"
TOOL = "dotnet/SnowboardAnywhere.ParkCheck"
NEEDS = (TOOL, "dotnet/SnowboardAnywhere.Pack", "dotnet/SnowboardAnywhere.Sim", "dotnet/SnowboardAnywhere.Trees",
         "unity/Packages/com.snowboardanywhere.pack/Runtime", "unity/Packages/com.snowboardanywhere.sim/Runtime",
         "unity/Assets/Game/Ride", "unity/Assets/Game/World", "unity/Assets/Game/Trees", "unity/Assets/StreamingAssets/pack")


class Unavailable(Exception):
    """the check can't answer: no .NET SDK, no network, a pack it does not read"""


def _run(cmd, timeout):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=timeout, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Unavailable(f"{cmd[0]}: {e}")


def tool():
    """the built check's dll, fetched and built the first time (a few MB, under a minute)"""
    repo = os.path.join(paths.raw_root(), "_park_check", UNITY_REF)
    dll = os.path.join(repo, *TOOL.split("/"), "bin", "Release", "net8.0", "SnowboardAnywhere.ParkCheck.dll")
    if os.path.isfile(dll):
        return dll
    git = ["git", "-C", repo]
    for cmd in (["git", "init", "-q", repo], git + ["sparse-checkout", "set", *NEEDS],
                git + ["fetch", "-q", "--depth", "1", "--filter=blob:none", os.environ.get("UNITY_URL", UNITY_URL), UNITY_REF],
                git + ["checkout", "-q", "-f", "FETCH_HEAD"],
                ["dotnet", "build", "-c", "Release", "--nologo", "-v", "q", os.path.join(repo, *TOOL.split("/"))]):
        r = _run(cmd, 600)
        if r.returncode:
            raise Unavailable(f"{' '.join(cmd[:4])}: {(r.stderr.strip() or r.stdout.strip())[-500:]}")
    return dll


def ask(pack_dir, block):
    """the check's report on `block` (the shape of a pack's `parks`) laid on the pack in place of its own"""
    dll = tool()
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "candidates.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(block, f)
        r = _run(["dotnet", dll, pack_dir, path], 300)
    if r.returncode not in (0, 1):             # 1: something in the list is not ok, which is an answer
        raise Unavailable(f"the park check: {r.stderr.strip()[-500:]}")
    try:
        return json.loads(r.stdout)
    except ValueError as e:
        raise Unavailable(f"the park check's answer is not JSON: {e}")
