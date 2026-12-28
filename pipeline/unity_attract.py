"""FEAT-470: the Unity game's main menu still, shot by its StillCapture (docs/pack-format.md > Main menu > Stills per
engine).

The menu's shot (the first in attract/shots.json, as the TS game's tools/auto_attract.mjs stills only that one) is
written as the one view of a temporary compare spot, and the Unity repo's batchmode StillCapture shoots it at
1920 x 1080 in the shot's conditions: its eye camera takes the shot's pose fields as they are (x, y, h, pitch, fov,
eye). The jpg goes to attract/unity/<shot>.jpg and index.json gets `engines.unity`, with the shot it shows, so later
builds keep it while the camera is the same, and when it was taken, so the game can show the newer of this and its own. Needs the Unity checkout
(paths.unity_repo), its Editor version installed, an active Unity licence and the GPU; the project must not be
open in the Editor.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time

import attract_engines
import paths

TOOL = os.path.join("unity", "Assets", "Game", "Editor", "StillCapture.cs")
METHOD = "SnowboardAnywhere.Game.EditorTools.StillCapture.Run"
SIZE = "1920x1080"                         # the TS menu still's (auto_attract.mjs's viewport)
DRAWN = {"newSnow": "none", "snowDay": "mid"}   # what StillCapture always draws (its TreesStillStep, TerrainLook)
LOG_LINE = re.compile(r"^StillCapture:|Exception|error CS")


class ShootFailed(Exception):
    """the Editor ran and did not leave a still"""


def editor(repo):
    """(the Editor for the checkout's Unity version, None), else (None, why)"""
    try:
        with open(os.path.join(repo, "unity", "ProjectSettings", "ProjectVersion.txt"), encoding="utf-8") as f:
            version = re.search(r"m_EditorVersion: (\S+)", f.read()).group(1)
    except (OSError, AttributeError):
        return None, f"no m_EditorVersion in {repo}/unity/ProjectSettings/ProjectVersion.txt"
    exe = paths.unity_editor(version)
    return (exe, None) if os.path.isfile(exe) else (None, f"no Unity {version} Editor at {exe} (UNITY_EDITOR)")


def find(repo=None):
    """(the Unity checkout, None) when this PC can shoot with it, else (None, why)"""
    repo = repo or paths.unity_repo()
    if not os.path.isfile(os.path.join(repo, TOOL)):
        return None, f"no {TOOL.replace(os.sep, '/')} in a Unity checkout at {repo} (SBA_UNITY_REPO)"
    exe, why = editor(repo)
    if why:
        return None, why
    if os.path.exists(os.path.join(repo, "unity", "Temp", "UnityLockfile")):
        return None, f"the project at {repo} is open in the Editor (unity close unity)"
    return repo, None


def spot(shot):
    """the shot as a compare spot.json with one view, in StillCapture's (EyePose.FromSpot) fields"""
    eye = {k: shot[k] for k in ("x", "y", "h", "pitch", "fov", "eye") if k in shot}
    return {"views": [{"id": shot["id"], "eye": eye, "weather": (shot.get("conditions") or {}).get("clouds")}]}


def condition_args(cond):
    """StillCapture's flags for a shot's conditions (TS AttractShots.ts ShotConditions); `clouds` is the view's"""
    args = []
    if isinstance(cond.get("timeOfDay"), (int, float)) and not isinstance(cond["timeOfDay"], bool):
        args += ["-time", str(cond["timeOfDay"])]          # "pack": none, StillCapture's default is the pack sun
    args += ["-month", str(cond.get("month", 2)), "-cloudtime", str(cond.get("cloudTime", 0))]
    return args + (["-valleyfog"] if cond.get("valleyFog") else [])


def head(repo):
    out = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True)
    return out.stdout.strip()[:16] or "unknown"


def shoot(pack, slug, repo, run, log=print):
    """shoot the menu still of `pack` (a folder named `slug`) with the Unity checkout `repo` (find's) through
    `run(cmd, cwd)`, and list it in index.json engines.unity; raises ShootFailed when the Editor leaves no still"""
    att = os.path.join(pack, "attract")
    with open(os.path.join(att, "shots.json"), encoding="utf-8") as f:
        shot = json.load(f)[0]
    cond = shot.get("conditions") or {}
    odd = {k: cond[k] for k, v in DRAWN.items() if cond.get(k, v) != v}
    if odd:
        log(f"  warning: unity draws {DRAWN}, not the shot's {odd}: shot anyway")
    logfile = os.path.join(repo, "unity", "Logs", f"attract-{slug}.log")
    os.makedirs(os.path.dirname(logfile), exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="unity_attract-") as tmp:
        os.makedirs(os.path.join(tmp, "compare", shot["id"]))
        with open(os.path.join(tmp, "compare", shot["id"], "spot.json"), "w", encoding="utf-8") as f:
            json.dump(spot(shot), f, indent=2)
        cmd = [editor(repo)[0], "-batchmode", "-projectPath", os.path.join(repo, "unity"), "-executeMethod", METHOD,
               "-logFile", logfile, "-spot", f"{slug}/{shot['id']}", "-compare", os.path.join(tmp, "compare"),
               "-out", os.path.join(tmp, "out"), "-size", SIZE,
               "-packs", os.path.dirname(os.path.abspath(pack)), *condition_args(cond)]
        code = run(cmd, repo)
        try:
            with open(logfile, encoding="utf-8", errors="replace") as f:
                for line in f:
                    if LOG_LINE.search(line):
                        log("  " + line.strip()[:240])
        except OSError:
            pass
        jpg = os.path.join(tmp, "out", f"eye-{shot['id']}.jpg")
        if code or not os.path.isfile(jpg):
            raise ShootFailed(f"StillCapture exited {code}" + ("" if code else " with no still")
                              + f" (log {logfile}; is the Unity licence active? unity license status)")
        os.makedirs(os.path.join(att, "unity"), exist_ok=True)
        taken = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        shutil.copyfile(jpg, os.path.join(att, "unity", f"{shot['id']}.jpg"))
    with open(os.path.join(pack, "meta.json"), encoding="utf-8") as f:
        build = json.load(f).get("build")
    with open(os.path.join(att, "index.json"), encoding="utf-8") as f:
        index = json.load(f)
    index.setdefault("engines", {})["unity"] = {"stills": [shot["id"]],
                                                "looks": {shot["id"]: {"code": head(repo), "pack": build, "taken": taken,
                                                                       "shot": attract_engines.view(shot)}}}
    with open(os.path.join(att, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2)
    log(f"  unity: the menu still attract/unity/{shot['id']}.jpg (build {build})")
