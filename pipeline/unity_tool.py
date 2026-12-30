"""The Unity game's own .NET tools, for the stages that ask the game instead of copying its rules (park_check.py,
sign_gen.py). A tool is fetched at a pinned commit and built once with the .NET SDK, under the raw root; each asker has its
own pin and folder.
"""
import hashlib
import json
import os
import subprocess

import paths

UNITY_URL = "https://github.com/drewkeriazes-personal/SnowboardAnywhere_Unity.git"


class Unavailable(Exception):
    """the tool can't answer: no pin, no git or .NET SDK, no network, a pack it does not read"""


def run(cmd, timeout):
    # the tools need no LFS file (textures, models), so none is downloaded
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"}
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=timeout, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Unavailable(f"{cmd[0]}: {e}")


def _must(cmd, timeout=600):
    r = run(cmd, timeout)
    if r.returncode:
        raise Unavailable(f"{' '.join(cmd[:4])}: {(r.stderr.strip() or r.stdout.strip())[-500:]}")
    return r.stdout


def _dll(repo, project):
    return os.path.join(repo, *project.split("/"), "bin", "Release", "net8.0", project.split("/")[-1] + ".dll")


def build(repo, project):
    """build `project` (its folder in the Unity repo) in the checkout at `repo`; -> its dll"""
    _must(["dotnet", "build", "-c", "Release", "--nologo", "-v", "q", os.path.join(repo, *project.split("/"))])
    return _dll(repo, project)


def fetch(repo, ref, needs):
    """the repo folders `needs` at commit `ref`, checked out into `repo`"""
    git = ["git", "-C", repo]
    for cmd in (["git", "init", "-q", repo], git + ["sparse-checkout", "set", *needs],
                git + ["fetch", "-q", "--depth", "1", "--filter=blob:none", os.environ.get("UNITY_URL", UNITY_URL), ref],
                git + ["checkout", "-q", "-f", "FETCH_HEAD"]):
        _must(cmd)


def pinned(folder, ref, project, needs):
    """`project`'s dll at commit `ref`, fetched and built the first time into <raw root>/<folder>/<ref>/ (a few MB, under a
    minute). `needs`: the repo folders its build reads"""
    if not ref:
        raise Unavailable(f"{project}: no Unity commit is pinned yet")
    repo = os.path.join(paths.raw_root(), folder, ref)
    dll = _dll(repo, project)
    if os.path.isfile(dll):
        return dll
    fetch(repo, ref, needs)
    return build(repo, project)


def checkout_version(repo, needs):
    """the commit a local checkout is at, with a hash of its uncommitted edits under `needs` when it has any"""
    git = ["git", "-C", repo]
    head = _must(git + ["rev-parse", "HEAD"]).strip()
    edited = (_must(git + ["diff", "--name-only", "-z", "HEAD", "--", *needs])
              + _must(git + ["ls-files", "-z", "--others", "--exclude-standard", "--", *needs]))
    if not edited:
        return head
    h = hashlib.sha256()
    for name in sorted(filter(None, edited.split("\0"))):
        h.update(name.encode())
        path = os.path.join(repo, name)
        if os.path.isfile(path):               # else deleted
            with open(path, "rb") as f:
                h.update(f.read())
    return f"{head}+edits-{h.hexdigest()[:12]}"


def answer(what, dll, *args, ok=(0,), timeout=300):
    """the JSON the tool prints; `ok`: the exit codes that are an answer"""
    r = run(["dotnet", dll, *args], timeout)
    if r.returncode not in ok:
        raise Unavailable(f"{what}: {r.stderr.strip()[-500:] or f'exit {r.returncode}'}")
    try:
        return json.loads(r.stdout)
    except ValueError as e:
        raise Unavailable(f"{what}'s answer is not JSON: {e}")
