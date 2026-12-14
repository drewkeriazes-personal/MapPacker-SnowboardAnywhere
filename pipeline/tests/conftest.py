"""Shared test helpers. The game is a separate repo now (FEAT-238): tests that compare with a game file read it from
the SnowboardAnywhere checkout next to this one (pipeline/paths.py: SBA_GAME_REPO overrides) and skip without it.

Those tests, and test_contract.py's live checks (its `game` fixture), are marked `game` (FEAT-240): CI's
format-check job runs them with `-m game` against a checkout of the game's main, and SBA_REQUIRE_GAME=1 turns a
missing game file into a failure there instead of a skip. FEAT-696: `unity_file` is the same for the Unity checkout
(paths.unity_repo: SBA_UNITY_REPO), and its tests are marked `game` too."""
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import paths  # noqa: E402


class _HiddenPopen(subprocess.Popen):
    """every child a test starts gets no console window on Windows (pytest from a shell with no console, as an agent's,
    opened one per powershell call), and is counted for the summary"""
    launched = {}

    def __init__(self, args, *rest, **kw):
        if os.name == "nt":
            kw["creationflags"] = kw.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW
        exe = args if isinstance(args, str) else (args[0] if args else "")
        name = os.path.splitext(os.path.basename(str(exe).split()[0] if exe else ""))[0].lower() or "?"
        _HiddenPopen.launched[name] = _HiddenPopen.launched.get(name, 0) + 1
        super().__init__(args, *rest, **kw)


subprocess.Popen = _HiddenPopen      # subprocess.run and check_output look Popen up here at call time


def pytest_terminal_summary(terminalreporter):
    n = _HiddenPopen.launched
    if n:
        terminalreporter.write_line("child processes started by tests (no window): "
                                    + ", ".join(f"{k} {v}" for k, v in sorted(n.items(), key=lambda kv: -kv[1])))


def pytest_configure(config):
    config.addinivalue_line("markers", "game: compares with a game file (the game_file fixture, or test_contract.py's game)")


def pytest_collection_modifyitems(config, items):
    for item in items:
        if {"game_file", "unity_file", "game"} & set(getattr(item, "fixturenames", ())):
            item.add_marker(pytest.mark.game)


def checkout_file(root, name, env):
    """a get(*parts) -> the path in the checkout at `root`, skipping the test (failing with SBA_REQUIRE_GAME=1) when
    the file is not there"""
    def get(*parts):
        p = os.path.join(root, *parts)
        if not os.path.isfile(p):
            msg = f"no {'/'.join(parts)}: no {name} checkout at {root} ({env})"
            if os.environ.get("SBA_REQUIRE_GAME") == "1":
                pytest.fail(msg)
            pytest.skip(msg)
        return p
    return get


@pytest.fixture
def game_file():
    """game_file("game", "src", ...) -> the path in the game checkout; skips the test when the file is not there"""
    return checkout_file(paths.game_repo(), paths.GAME_NAME, "SBA_GAME_REPO")


@pytest.fixture
def unity_file():
    """unity_file("unity", "Assets", ...) -> the path in the Unity checkout; skips the test when the file is not there"""
    return checkout_file(paths.unity_repo(), paths.UNITY_NAME, "SBA_UNITY_REPO")
