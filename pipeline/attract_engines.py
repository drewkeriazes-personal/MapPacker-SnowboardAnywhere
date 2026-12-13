"""FEAT-425: the main menu's stills per game engine (docs/pack-format.md > Main menu).

The shots, the ghost takes and their index are one set for every engine. The stills are rendered per engine:
the TS game's (`ROOT`) are `attract/<shot>.jpg`, listed in `index.json`'s own `stills` and `looks`, as every pack
had them before; any other engine's are `attract/<engine>/<shot>.jpg`, listed in `index.json` `engines.<engine>`
(`{"stills", "looks"}`). The engines are the games in contract/consumers.json. A still is named by its path under
`attract/` without `.jpg`: `<shot>` for the root layer, `<engine>/<shot>` for the others.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from contract import CONSUMERS  # noqa: E402

ROOT = "ts"                                   # the layer at attract/'s root: TS packs stay as they were
ENGINES = [c["name"] for c in CONSUMERS]
SHOT_ID = re.compile(r"^[a-z0-9][a-z0-9_-]*$")      # the game's shot ids (game/tools/attract_files.mjs SLUG)


def layers(index: dict) -> list:
    """[(engine, layer)] for the root layer and each engine layer of an attract/index.json; raises ValueError on an
    `engines` key that is not an object of known, non-root engines with object layers"""
    engines = index.get("engines") or {}
    if not isinstance(engines, dict):
        raise ValueError("attract/index.json engines is not an object")
    out = [(ROOT, index)]
    for e, layer in engines.items():
        if e == ROOT or e not in ENGINES or not isinstance(layer, dict):
            raise ValueError(f"attract/index.json engines.{e} is not an engine layer (engines: "
                             f"{', '.join(n for n in ENGINES if n != ROOT)}, each an object)")
        out.append((e, layer))
    return out


def still_name(engine: str, shot) -> str:
    """the still's name, its path under attract/ without .jpg; raises ValueError on an id that is not a shot id"""
    if not isinstance(shot, str) or not SHOT_ID.match(shot):
        raise ValueError(f"attract/index.json names the still {shot!r}, not a file in attract/")
    return shot if engine == ROOT else f"{engine}/{shot}"


def stills(index: dict) -> list:
    """[(engine, shot id, still name)] for every still the index lists, in every layer"""
    return [(e, s, still_name(e, s)) for e, layer in layers(index) for s in layer.get("stills") or []]


def still_path(attract_dir: str, name: str) -> str:
    return os.path.join(attract_dir, *f"{name}.jpg".split("/"))


def drop_still(index: dict, name: str) -> None:
    """take the still `name` out of its layer's `stills` and `looks`"""
    for e, layer in layers(index):
        for s in list(layer.get("stills") or []):
            if still_name(e, s) == name:
                layer["stills"].remove(s)
                (layer.get("looks") or {}).pop(s, None)
