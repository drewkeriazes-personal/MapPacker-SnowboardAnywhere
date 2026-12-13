"""FEAT-427: the headless ride stage of `resort.py add --ride`, per engine (`--engine ts`, `unity` or both).

Each engine rides the pack from its start and records the pack build it rode in <raw>/shots/, so a re-run of the
same build skips it: `ts` (the TS game's game/tools/shoot.mjs, on the GPU) in ride.json, `unity` (the Unity game's
batchmode RideCheck, no GPU) in ride-unity.json, which the Unity tool writes itself. An engine that is not there
(no checkout, no Unity.exe, a Unity checkout older than its ride check, the project open in the Editor) is skipped
with the reason; a ride that runs and fails raises SystemExit. The engines are the games in contract/consumers.json.
"""
import datetime, json, os, re, shutil, subprocess, sys

import paths
from contract import CONSUMERS

ENGINES = [c["name"] for c in CONSUMERS]
RECORDS = {"ts": "ride.json", "unity": "ride-unity.json"}
RIDE_CHECK = os.path.join("unity", "Assets", "Game", "Ride", "Editor", "RideCheck.cs")
UNITY_TIMEOUT_S = 30 * 60   # a fresh checkout's first Library import takes minutes; a hung Editor must not hang add


class Skip(Exception):
    """the engine is not there to ride: the message says why and how to point at it"""


def default_runner(cmd, cwd, env=None, timeout=None):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout)


def recorded_build(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f).get("build")
    except (OSError, ValueError):
        return None


def ride(slug, raw_dir, out_dir, engines=("ts",), runner=default_runner, log=print, game_repo=None, unity_repo=None):
    """ride the pack in each engine, in order: {engine: "rode" | "recorded" | "skipped: <reason>"}"""
    # absolute: shoot.mjs runs in game/ and RideCheck in the Unity checkout, where a relative path finds no pack
    raw_dir, out_dir = os.path.abspath(raw_dir), os.path.abspath(out_dir)
    with open(os.path.join(out_dir, "meta.json"), encoding="utf-8") as f:
        build = json.load(f).get("build")
    shots = os.path.join(raw_dir, "shots")
    done = {}
    for engine in engines:
        rec = os.path.join(shots, RECORDS[engine])
        if recorded_build(rec) == build:
            log(f"  {engine}: ride already passed for build {build}")
            done[engine] = "recorded"
            continue
        try:
            if engine == "ts":
                ride_ts(slug, out_dir, shots, rec, build, runner, log, game_repo)
            else:
                ride_unity(slug, out_dir, shots, rec, build, runner, log, unity_repo)
        except Skip as e:
            log(f"  {engine}: skipped: {e}")
            done[engine] = f"skipped: {e}"
            continue
        done[engine] = "rode"
    return done


def ride_ts(slug, out_dir, shots, rec, build, runner, log, game_repo):
    """the TS game must build, then load the pack, ride and fly in shoot.mjs without a page error; stills in shots/"""
    try:
        game = os.path.join(paths.require_game("the ts ride", game_repo), "game")
    except SystemExit as e:
        raise Skip(str(e)) from None
    r = runner([shutil.which("npx") or "npx", "vite", "build"], game)
    if r.returncode:
        log((r.stdout or "")[-2000:] + (r.stderr or "")[-2000:])
        raise SystemExit("ride: the game did not build (cd game && npx vite build)")
    env = {**os.environ, "SHOT_PACKS": os.path.dirname(os.path.normpath(out_dir))}
    r = runner(["node", os.path.join("tools", "shoot.mjs"), slug, shots], game, env)
    out = (r.stdout or "") + (r.stderr or "")
    log("\n".join("  " + l for l in out.strip().splitlines()[-25:]))
    errors = [l.strip() for l in out.splitlines() if "pageerror" in l]
    if r.returncode or errors:
        raise SystemExit(f"ride: shoot.mjs {'exited ' + str(r.returncode) if r.returncode else 'saw page errors'}; "
                         f"stills in {shots}")
    os.makedirs(shots, exist_ok=True)
    with open(rec, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"build": build, "engine": "ts", "at": datetime.datetime.now().isoformat(timespec="seconds")}, f,
                  indent=2)
        f.write("\n")


def unity_editor(checkout):
    """the Unity.exe for the checkout: UNITY_EDITOR, else Unity Hub's install of its ProjectVersion.txt (the rule of
    the Unity repo's tools/unity_tests.mjs); Skip when there is none"""
    if os.environ.get("UNITY_EDITOR"):
        exe = os.environ["UNITY_EDITOR"]
    else:
        pv = os.path.join(checkout, "unity", "ProjectSettings", "ProjectVersion.txt")
        try:
            with open(pv, encoding="utf-8") as f:
                m = re.search(r"m_EditorVersion: (\S+)", f.read())
        except OSError:
            m = None
        if not m:
            raise Skip(f"no Unity version in {pv}")
        exe = (f"/Applications/Unity/Hub/Editor/{m[1]}/Unity.app/Contents/MacOS/Unity" if sys.platform == "darwin"
               else f"C:\\Program Files\\Unity\\Hub\\Editor\\{m[1]}\\Editor\\Unity.exe")
    if not os.path.isfile(exe):
        raise Skip(f"no Unity Editor at {exe} (install it with Unity Hub, or set UNITY_EDITOR)")
    return exe


def ride_unity(slug, out_dir, shots, rec, build, runner, log, unity_repo):
    """the Unity game's RideCheck (its docs/dev/testing.md > the ride check) rides the pack from its start in
    batchmode and writes `rec` on a pass; exit 0 and a record of this build mean the ride passed"""
    checkout = paths.unity_repo(unity_repo)
    if not os.path.isdir(os.path.join(checkout, "unity")):
        raise Skip(f"no {paths.UNITY_NAME} checkout at {checkout} (pass --unity-repo <path> or set SBA_UNITY_REPO)")
    if not os.path.isfile(os.path.join(checkout, RIDE_CHECK)):
        raise Skip(f"{checkout} has no ride check ({RIDE_CHECK}): pull its main")
    if os.path.exists(os.path.join(checkout, "unity", "Temp", "UnityLockfile")):
        raise Skip(f"the project in {checkout} is open in the Editor (close it: unity close unity)")
    exe = unity_editor(checkout)
    if os.path.exists(rec):
        os.remove(rec)   # the tool writes nothing on a failure: an old record must not pass for this run
    cmd = [exe, "-batchmode", "-nographics", "-projectPath", "unity", "-executeMethod",
           "SnowboardAnywhere.Game.EditorTools.RideCheck.Run", "-logFile", "-", "-pack", slug,
           "-packs", os.path.dirname(os.path.normpath(out_dir)), "-out", rec]
    try:
        r = runner(cmd, checkout, None, timeout=UNITY_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        raise SystemExit(f"ride: unity did not finish in {UNITY_TIMEOUT_S // 60} min") from None
    out = (r.stdout or "") + (r.stderr or "")
    # its RideCheck lines, not the stack line batchmode logs under each
    lines = [l for l in out.splitlines() if l.lstrip().startswith("RideCheck:")] or out.strip().splitlines()[-25:]
    log("\n".join("  " + l.strip() for l in lines))
    if r.returncode:
        raise SystemExit(f"ride: unity exited {r.returncode} (a failed ride, the project open in the Editor, or no "
                         f"active licence: unity license status)")
    got = recorded_build(rec)
    if got != build:
        raise SystemExit(f"ride: unity exited 0 but {rec} " + (f"is for build {got}, not {build}" if got
                                                                  else "was not written"))
