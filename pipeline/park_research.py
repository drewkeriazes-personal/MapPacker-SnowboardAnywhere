"""FEAT-890: what a person read about a resort's terrain parks, in resorts/<slug>/park-research.json.

Its own file and not the config: a config edit builds the whole pack again, and what is read here does not shape the ground.

    {"season": "2026-27", "read": "2026-12-29",
     "parks": {"<park>": [{"source": "<where it says so>", and one or more of park_find.FACT_TYPES, "top", "name"}]},
                                                            "run" is an OSM way; "part": [from, to], the metres down it, from its
                                                            top, that are the park; "style": "natural" (logs and snow shapes in the
                                                            woods) or "pipe", which get none of our jumps and rails
     "noPark": {"source"},                                  the resort has none
     "notParks": [{"run", "why"}],                          OSM tags it snow_park or maps it as a halfpipe and it is not one,
                                                            or no park is invented on it
     "inventOn": {"run", "why"},                            the run a person chose for an invented park
     "night": [{"source", "open"?, "until"?: "19:00", "runs"?: [<OSM way>]}]}

Every row keeps its own source, so two that disagree both stand. `season` is the winter the parks are read for: a lineup's
season where the resort has no trail list.
"""
import json
import os
import re

import paths

KEYS = {"season": str, "read": str, "parks": dict, "noPark": dict, "notParks": list, "inventOn": dict, "night": list}
NIGHT = {"open": bool, "until": str, "runs": list}


def read(slug, resorts=None):
    """the resort's research, or {} without the file"""
    path = paths.research_path(slug, resorts)
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def problems(research):
    """what in the file nothing can use. The parks' own rows are park_find.py's to judge, against the pack"""
    out = [f"{k} is not a key of it, or not a {KEYS[k].__name__ if k in KEYS else 'known one'}"
           for k, v in research.items() if not isinstance(v, KEYS.get(k, ()))]
    if research and not re.fullmatch(r"\d{4}-\d{2}", str(research.get("season"))):
        out.append("no `season` like 2026-27")
    if "noPark" in research and not research["noPark"].get("source"):
        out.append("noPark has no source")
    if "noPark" in research and research.get("parks"):
        out.append("it says both noPark and parks")
    out += [f"{k}, way {n.get('run')}: needs `run` and `why`" for k in ("notParks", "inventOn")
            for n in (research.get(k) or [] if k == "notParks" else filter(None, [research.get(k)]))
            if not (isinstance(n.get("run"), int) and n.get("why"))]
    for n in research.get("night", []):
        said = {k: v for k, v in n.items() if k != "source"}
        if not n.get("source") or not said or not all(isinstance(v, NIGHT.get(k, ())) for k, v in said.items()):
            out.append(f"night: needs a source and one of {', '.join(NIGHT)}, got {n}")
    return [f"park-research.json: {p}" for p in out]
