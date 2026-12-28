"""BUG-312: when a resort's NAIP photos were flown, and whether that is in the growing season.

The canopy test asks a photo how green each lidar tree is, and snow or bare branches answer "not a tree": Snowbird
v10, built from photos of Nov 21 and 28, 2021, kept 401 trees per km2 (Vail 32,000). `resort.py plan` picks photos
flown in season and `pack_report.py` line 6 says when a pack's were not. Tests: tests/test_naip_dates.py.
"""
import datetime
import json
import os
import re

import paths

LEAF_ON = range(5, 11)      # May to October; resort.season() reads lidar flights by the same months


def flight_date(item_id):
    """the flight date in a NAIP item id (its first 8-digit part; a second one is the publication date), or None"""
    m = re.search(r"_(\d{8})(?:_|$)", item_id)
    try:
        return datetime.datetime.strptime(m.group(1), "%Y%m%d").date() if m else None
    except ValueError:
        return None


def in_season(item_id) -> bool:
    """flown May to October; an id with no date is not known to be"""
    d = flight_date(item_id)
    return d is not None and d.month in LEAF_ON


def off_season(item_ids):
    """"3 of 9 photos flown 2021-11-21, ..." for the items not known to be in season, or None"""
    off = [i for i in item_ids if not in_season(i)]
    days = sorted({str(flight_date(i) or "on an unknown date") for i in off})
    return f"{len(off)} of {len(item_ids)} photos flown {', '.join(days)}, outside May to October" if off else None


def naip_items(slug, resorts_dir=None, seen=None) -> list:
    """every NAIP item id the config of `slug` names, then those of the configs it builds on (`raw_from`, relocate
    sources: the build fetches their manifests too); [] when it has no config (a new resort)"""
    seen = set() if seen is None else seen
    if slug in seen:
        return []
    seen.add(slug)
    path = paths.config_path(slug, resorts_dir)
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    out = list((cfg.get("naip") or {}).get("item_bboxes_ll") or {})
    for dep in ([cfg["raw_from"]] if cfg.get("raw_from") else []) + \
            [m["source"] for m in cfg.get("relocate") or [] if m.get("source")]:
        out += [i for i in naip_items(dep, resorts_dir, seen) if i not in out]
    return out
