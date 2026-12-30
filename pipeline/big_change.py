"""FEAT-264: a new version of a pack against the one before it, so a broken stage (or an intended change nobody
noticed) can't publish quietly.

The numbers come from each version's report.json (pack_report.py) and catalog entry. A measure that moves more than
THRESHOLD, or a report line that passed and now fails, is a big change: the `publish-check` job fails on it until a
maintainer adds the `accept-change` label to the publish PR, which re-runs the job (FEAT-698, accept-change.yml). publish_pack.py writes the same
table into the release notes and the PR body ("Changes since v<N>").
Thresholds (taste call, from the 62 republishes in reports/*.md history to 2026-12-13): no unchanged pipeline moved a
count by more than 6% (Aspen runs -6.2%) or a share by more than 0.2 points; every move over 15% was a tree or
relocate change made on purpose (trees -15% to -54% on 14 resorts, Vail +74%, Boston Mills range -16%)."""
import json
import os
import subprocess
import tempfile
import zipfile

from releases import release_tag

THRESHOLD = 0.15          # relative move of a count, a range or a share
SHARE_FLOOR = 0.005       # a share must also move half a point: rock 0.6% -> 0.7% is rounding, not a change
MOGUL_FLOOR = 0.05        # a mean mogul score (0 to 1) must also move 0.05: Vail's intermediate 0.05 -> 0.06 is +20%
ACCEPT = "accept-change"
TITLE = "Big change"      # the annotation publish-check fails with; publish_merge.py accept looks for it (FEAT-698)

# (label, report.json numbers key, is a share); zRange is worked out here
MEASURES = [
    ("Height range, m", "zRange", False),
    ("Void share", "voidShare", True),
    ("Rock share", "rockShare", True),
    ("Canopy share", "canopyShare", True),
    ("Trees (crowns + stems) per km2", "treesPerKm2", False),
    ("Runs", "runs", False),
    ("Lifts", "lifts", False),
]


def _numbers(report: dict) -> dict:
    n = dict(report.get("numbers") or {})
    if n.get("zMin") is not None and n.get("zMax") is not None:
        n["zRange"] = n["zMax"] - n["zMin"]
    return n


def is_big(before, after, share: bool) -> bool:
    move = abs(after - before)
    if share and move < SHARE_FLOOR:
        return False
    return move > THRESHOLD * abs(before) if before else move > 0


def compare(old_report: dict, new_report: dict, old_entry: dict, new_entry: dict) -> list[dict]:
    """rows {label, before, after, share, big}: each measure both reports have, the pack bytes, and every report
    line that passed before and fails now (an empty old report has none)"""
    old_n, new_n = _numbers(old_report), _numbers(new_report)
    rows = []
    for label, key, share in MEASURES:
        a, b = old_n.get(key), new_n.get(key)
        if a is not None and b is not None:
            rows.append({"label": label, "before": a, "after": b, "share": share, "big": is_big(a, b, share)})
    a, b = old_n.get("trailSigns") or 0, new_n.get("trailSigns")
    if b is not None and (a or b):      # FEAT-898: a pack's first signs are no big change, losing them is
        rows.append({"label": "Trail signs", "before": a, "after": b, "share": False, "big": bool(a) and is_big(a, b, False)})
    old_m, new_m = old_n.get("mogulScoreByDifficulty") or {}, new_n.get("mogulScoreByDifficulty") or {}
    for d in sorted(old_m.keys() & new_m.keys()):     # a difficulty one side lacks is a run change, counted in Runs
        a, b = old_m[d], new_m[d]
        rows.append({"label": f"Mogul score, {d}", "before": a, "after": b, "share": False,
                     "big": abs(b - a) >= MOGUL_FLOOR and is_big(a, b, False)})
    a, b = (old_entry.get("pack") or {}).get("bytes"), (new_entry.get("pack") or {}).get("bytes")
    if a and b:
        rows.append({"label": "Pack MB", "before": round(a / 1e6), "after": round(b / 1e6), "share": False,
                     "big": is_big(a, b, False)})
    if not old_report:              # no older report: nothing says which lines passed before
        return rows
    passed = {ln.get("id") for ln in old_report.get("lines") or []} - set(old_report.get("failing") or [])
    for ln in new_report.get("lines") or []:      # a line the old report did not have is not a change
        if ln.get("id") in (new_report.get("failing") or []) and ln.get("id") in passed:
            rows.append({"label": f"Line {ln['id']}: {ln.get('item')}", "before": "passes", "after": "fails",
                         "share": False, "big": True})
    return rows


def _fmt(v, share: bool) -> str:
    return f"{v:.1%}" if share else (f"{v:,}" if isinstance(v, (int, float)) else str(v))


def _move(r: dict) -> str:
    a, b = r["before"], r["after"]
    if not isinstance(a, (int, float)):
        return ""
    if r["share"]:
        return f"{(b - a) * 100:+.1f} points"
    return f"{(b - a) / a:+.0%}" if a else ""


def table(rows: list[dict], version: int, reports: bool = True) -> str:
    """the "Changes since v<N>" markdown section, big changes marked; `reports` False says a report.json was missing"""
    out = [f"### Changes since v{version}", ""]
    out += [] if reports else ["No report.json for one of the two versions: only the pack size is compared.", ""]
    out += ["| Measure | Before | After | Move | |", "|---|---:|---:|---:|---|"]
    out += [f"| {r['label']} | {_fmt(r['before'], r['share'])} | {_fmt(r['after'], r['share'])} | {_move(r)} | "
            f"{'**big**' if r['big'] else ''} |" for r in rows]
    big = [r for r in rows if r["big"]]
    out += ["", f"{len(big)} big change(s) (over {THRESHOLD:.0%}, or a report line that now fails)." if big
            else f"Nothing moved more than {THRESHOLD:.0%}."]
    return "\n".join(out) + "\n"


def zip_report(zip_path: str) -> dict | None:
    with zipfile.ZipFile(zip_path) as z:
        return json.loads(z.read("report.json")) if "report.json" in z.namelist() else None


def previous_report(slug: str, version: int, repo: str) -> dict | None:
    """release <slug>/v<version>'s report.json: its own asset (uploaded since FEAT-264), else the one in its zip;
    None when neither is there"""
    tag = release_tag(slug, version)
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("report.json", f"{slug}.zip"):
            r = subprocess.run(["gh", "release", "download", tag, "-p", name, "-D", tmp, "-R", repo],
                               capture_output=True, text=True)
            path = os.path.join(tmp, name)
            if r.returncode == 0 and os.path.isfile(path):
                if name.endswith(".zip"):
                    return zip_report(path)
                with open(path, encoding="utf-8") as f:
                    return json.load(f)
    return None


def accepted(events: list[dict], maintainers: set[str]) -> bool:
    """the PR carries `accept-change` and a maintainer added it: the PR timeline's last labeled / unlabeled event
    for it is a maintainer's `labeled`"""
    evs = [e for e in events if e.get("event") in ("labeled", "unlabeled") and (e.get("label") or {}).get("name") == ACCEPT]
    if not evs:
        return False
    last = max(evs, key=lambda e: e.get("created_at") or "")
    who = ((last.get("actor") or {}).get("login") or "").lower()
    return last["event"] == "labeled" and who in {m.lower() for m in maintainers}
