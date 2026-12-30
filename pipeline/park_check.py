"""FEAT-824: the Unity game's park check (its docs/dev/park.md > The park check): what the game builds of a proposed park and
whether a rider lands each jump. It is the game's own code, fetched at UNITY_REF and built once with the .NET SDK, so this
repo holds no jump number. park_ride/ is ours: built beside the check on the same code, it asks it and rides whole lanes too.
"""
import contextlib
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import threading

import paths

# a commit of SnowboardAnywhere_Unity main (Dec 29 2026: many questions from one load of the pack, FEAT-894, its PR #1002). After moving
# it, remake the generated parks (build_resort.py --force parks) and compare
UNITY_REF = "47e13b1f96aeb651961f4e7ab484d37445a87b7e"
UNITY_URL = "https://github.com/drewkeriazes-personal/SnowboardAnywhere_Unity.git"
TOOL = "dotnet/SnowboardAnywhere.ParkCheck"
NEEDS = (TOOL, "dotnet/SnowboardAnywhere.Pack", "dotnet/SnowboardAnywhere.Sim", "dotnet/SnowboardAnywhere.Trees",
         "unity/Packages/com.snowboardanywhere.pack/Runtime", "unity/Packages/com.snowboardanywhere.sim/Runtime",
         "unity/Assets/Game/Ride", "unity/Assets/Game/World", "unity/Assets/Game/Trees", "unity/Assets/StreamingAssets/pack")
AT_ONCE = 4                               # checks of a pack side by side, half a gigabyte or more each
ANSWER_S = 300                            # a check that takes longer hangs
RIDE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "park_ride")
FASTER = 0.08                             # how far a whole ride's speed at a lip may be off the one the jump was built for: what
                                          # the game's own test takes (Unity ParkFlowTests.TheFlowSpeedIsTheRidesOwn)


class Unavailable(Exception):
    """the check can't answer: no .NET SDK, no network, a pack it does not read"""


def _run(cmd, timeout):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=timeout, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Unavailable(f"{cmd[0]}: {e}")


def tool():
    """the built check's dll, fetched and built the first time (a few MB, under a minute) and when park_ride/ changes"""
    repo = os.path.join(paths.raw_root(), "_park_check", UNITY_REF)
    source = "".join(open(os.path.join(RIDE, f), encoding="utf-8").read() for f in ("Program.cs", "ParkLaneRide.csproj"))
    ours = os.path.join(repo, "dotnet", "ParkLaneRide-" + hashlib.sha256(source.encode()).hexdigest()[:8])
    dll = os.path.join(ours, "bin", "Release", "net8.0", "ParkLaneRide.dll")
    if os.path.isfile(dll):
        return dll
    git = ["git", "-C", repo]
    for cmd in (["git", "init", "-q", repo], git + ["sparse-checkout", "set", *NEEDS],
                git + ["fetch", "-q", "--depth", "1", "--filter=blob:none", os.environ.get("UNITY_URL", UNITY_URL), UNITY_REF],
                git + ["checkout", "-q", "-f", "FETCH_HEAD"]):
        _done(cmd)
    shutil.copytree(RIDE, ours, dirs_exist_ok=True)
    _done(["dotnet", "build", "-c", "Release", "--nologo", "-v", "q", ours])
    return dll


def _done(cmd):
    r = _run(cmd, 600)
    if r.returncode:
        raise Unavailable(f"{' '.join(cmd[:4])}: {(r.stderr.strip() or r.stdout.strip())[-500:]}")


class _Loaded:
    """checks that hold one pack and answer a question each at a time; another is started when all are busy, up to AT_ONCE"""

    def __init__(self, pack_dir):
        self.pack_dir, self.room, self.started, self.idle = pack_dir, threading.Semaphore(AT_ONCE), [], []

    def _start(self):
        err = tempfile.TemporaryFile()    # not a pipe: a full one would stop the check
        try:
            p = subprocess.Popen(["dotnet", tool(), self.pack_dir, "--questions"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=err, text=True, encoding="utf-8")
        except OSError as e:
            err.close()
            raise Unavailable(f"dotnet: {e}")
        self.started.append((p, err))
        return p, err

    def ask(self, block):
        with self.room:
            try:
                p, err = self.idle.pop()
            except IndexError:
                p, err = self._start()
            late = threading.Timer(ANSWER_S, p.kill)
            late.start()
            try:
                p.stdin.write(json.dumps(block) + "\n")
                p.stdin.flush()
                got = json.loads(p.stdout.readline())
            except (OSError, ValueError):     # no line: it stopped, and said why on stderr
                p.kill()
                p.wait()
                err.seek(0)
                raise Unavailable(f"the park check: {err.read().decode('utf-8', 'replace').strip()[-500:] or 'it stopped'}")
            finally:
                late.cancel()
            self.idle.append((p, err))
        if "error" in got:
            raise Unavailable(f"the park check: {got['error']}")
        return got

    def close(self):
        for p, err in self.started:
            with contextlib.suppress(OSError):
                p.stdin.close()               # its end of questions
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            p.stdout.close()
            err.close()


_loaded, _users, _lock = {}, {}, threading.Lock()


@contextlib.contextmanager
def loaded(pack_dir):
    """while it is open, `ask` about this pack keeps the pack in memory: for many questions in a row, from any thread. The
    pack must not change meanwhile"""
    with _lock:
        checks = _loaded.setdefault(pack_dir, _Loaded(pack_dir))
        _users[pack_dir] = _users.get(pack_dir, 0) + 1
    try:
        yield
    finally:
        with _lock:                       # the last one out closes them: two parks of a pack may be laid at once
            _users[pack_dir] -= 1
            last = not _users[pack_dir]
            if last:
                del _loaded[pack_dir], _users[pack_dir]
        if last:
            checks.close()


def ask(pack_dir, block):
    """the check's report on `block` (the shape of a pack's `parks`) laid on the pack in place of its own"""
    if pack_dir in _loaded:
        return _loaded[pack_dir].ask(block)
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


def ride(pack_dir, block):
    """every lane of `block` ridden whole, straight and with setup carves between its jumps: for each park, a row a lane of what
    is wrong at each feature, or None. Only while the pack is `loaded`"""
    got = _loaded[pack_dir].ask({**block, "ride": True})
    return [[[_off(*both) for both in zip(ln["pointed"], ln["carved"])] for ln in p["lines"]] for p in got["parks"]]


def _off(pointed, carved):
    if pointed is None:
        return None
    if abs(pointed["Lip"] / pointed["Built"] - 1) > FASTER:
        return f"built for {pointed['Built']:.1f} m/s, and the line brings {pointed['Lip']:.1f}"
    bad = [how for how, r in (("pointed", pointed), ("with setup carves", carved)) if not r or r["Quality"] != "Clean"]
    return f"no clean landing {bad[0]} in a whole line" if bad else None
