"""FEAT-824: the Unity game's park check (its docs/dev/park.md > The park check): what the game builds of a proposed park and
whether a rider lands each jump. It is the game's own code, fetched at UNITY_REF and built once with the .NET SDK, so this
repo holds no jump number.
"""
import json
import os
import tempfile

import unity_tool
from unity_tool import Unavailable  # noqa: F401  (what a caller catches)

# a commit of SnowboardAnywhere_Unity's main (Dec 23 2026: FEAT-827's rails, BUG-301's smoothed lanes). After moving it,
# remake the generated parks (build_resort.py --force parks) and compare
UNITY_REF = "6f2f43291516d906dba7b4aaa594488b8e6dd970"
TOOL = "dotnet/SnowboardAnywhere.ParkCheck"
NEEDS = (TOOL, "dotnet/SnowboardAnywhere.Pack", "dotnet/SnowboardAnywhere.Sim", "dotnet/SnowboardAnywhere.Trees",
         "unity/Packages/com.snowboardanywhere.pack/Runtime", "unity/Packages/com.snowboardanywhere.sim/Runtime",
         "unity/Assets/Game/Ride", "unity/Assets/Game/World", "unity/Assets/Game/Trees", "unity/Assets/StreamingAssets/pack")


def tool():
    """the built check's dll, fetched and built the first time (a few MB, under a minute)"""
    return unity_tool.pinned("_park_check", UNITY_REF, TOOL, NEEDS)


def ask(pack_dir, block):
    """the check's report on `block` (the shape of a pack's `parks`) laid on the pack in place of its own"""
    dll = tool()
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "candidates.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(block, f)
        # 1: something in the list is not ok, which is an answer
        return unity_tool.answer("the park check", dll, pack_dir, path, ok=(0, 1))
