"""FEAT-239: the pack format contract (docs/pack-format.md > Contract) against the game's main: FEAT-421, its copy
of contract/pack-contract.json (game/src/pack/contract.json).

The live checks read the game's main on GitHub (SBA_GAME_REPO: a checkout's working files instead) and skip with
a warning offline. The rest test the comparisons on made-up sources, so the bump rule is checked without a network.
"""
import os
import sys
import warnings

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import contract as C  # noqa: E402
from packwriter import FORMAT_VERSION  # noqa: E402


@pytest.fixture
def game():
    """game(rel) -> the game file's text from its main (or SBA_GAME_REPO); skips with a warning when offline"""
    def get(rel):
        try:
            return C.game_source(rel)[0]
        except C.GameUnreachable as e:
            warnings.warn(f"pack format contract not checked: {e}")
            pytest.skip(f"offline: {e}")
    return get


# ------------------------------------------------------------------ live: this pipeline against the game's main
def test_the_game_copy_is_the_contract(game):
    """FEAT-421: the game's game/src/pack/contract.json equals contract/pack-contract.json, key by key (formatVersion by
    the bump rule)"""
    game(C.GAME_CONTRACT)   # skips offline
    bad = [b for _, b, _ in C.check()]
    assert [b for b in bad if b] == []


# ------------------------------------------------------------------ the comparisons, offline
def conforms(v, s, at="contract"):
    """the problems with v against the JSON schema subset pack-contract.schema.json uses"""
    t = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float)}[s["type"]]
    if not isinstance(v, t) or isinstance(v, bool):
        return [f"{at}: not {s['type']}"]
    out = []
    if t is dict:
        out += [f"{at}: no {k}" for k in s.get("required", []) if k not in v]
        for k, x in v.items():   # every object in the schema is additionalProperties: false
            out += conforms(x, s["properties"][k], f"{at}.{k}") if k in s["properties"] else [f"{at}: {k} not in the schema"]
    elif t is list:
        if not s.get("minItems", 0) <= len(v) <= s.get("maxItems", len(v)):
            out.append(f"{at}: {len(v)} items")
        out += [p for i, x in enumerate(v) for p in conforms(x, s["items"], f"{at}[{i}]")]
    elif t is not str and (v <= s.get("exclusiveMinimum", float("-inf")) or not s.get("minimum", v) <= v <= s.get("maximum", v)):
        out.append(f"{at}: {v} out of range")
    return out


def test_the_contract_follows_its_schema():
    """FEAT-420: contract/pack-contract.json against its schema, and one crown ratio per species name"""
    import json
    with open(C.CONTRACT.replace(".json", ".schema.json"), encoding="utf-8") as f:
        schema = json.load(f)
    assert conforms(C.SHARED, schema) == []
    assert len(C.SHARED["species"]["crownRatio"]) == len(C.SHARED["species"]["names"])
    assert conforms({**C.SHARED, "extra": 1}, schema) == ["contract: extra not in the schema"]


def test_format_equal_passes_ahead_says_land_the_game_first_behind_says_land_ours():
    assert C.format_mismatch(1, 1) is None
    ahead = C.format_mismatch(2, 1)
    assert "land the game's format PR first" in ahead and "--game-repo" in ahead
    behind = C.format_mismatch(1, 2)
    assert "needs rebuild" in behind and "contract/pack-contract.json" in behind


def test_value_mismatch_names_the_key_and_the_sync():
    assert C.value_mismatch("widthStep", 100, 100) is None
    bad = C.value_mismatch("course", {"minDrop": 60.0}, {"minDrop": 50.0})
    assert "course" in bad and "50.0" in bad and "sync_contract.mjs" in bad


def test_game_repo_reads_a_checkout_and_check_reports_each_value(tmp_path):
    """--game-repo: the pair can be checked before either PR lands; a one-off format or value mismatch fails"""
    import json
    p = tmp_path.joinpath(*C.GAME_CONTRACT.split("/"))
    p.parent.mkdir(parents=True)

    def write(**change):
        p.write_text(json.dumps({**C.SHARED, "$schema": "elsewhere", **change}), encoding="utf-8")

    write()
    rows = C.check(str(tmp_path))
    assert {name for name, _, _ in rows} == set(C.SHARED) - {"$schema"}
    assert all(bad is None for _, bad, _ in rows)
    assert C.main(["--game-repo", str(tmp_path)]) == 0
    write(formatVersion=FORMAT_VERSION - 1)
    res = {name: bad for name, bad, _ in C.check(str(tmp_path))}
    assert "land the game's format PR first" in res["formatVersion"]
    assert C.main(["--game-repo", str(tmp_path)]) == 1
    write(shadowH=C.SHARED["shadowH"] + 1, extra=1)
    res = {name: bad for name, bad, _ in C.check(str(tmp_path))}
    assert res["shadowH"] and res["extra"] and res["formatVersion"] is None


def test_a_game_without_a_copy_fails(tmp_path):
    assert C.main(["--game-repo", str(tmp_path)]) == 1


def test_offline_is_game_unreachable_not_a_failure(monkeypatch):
    monkeypatch.delenv("SBA_GAME_REPO", raising=False)
    def no_network(*a, **k):
        raise C.urllib.error.URLError("getaddrinfo failed")
    monkeypatch.setattr(C.urllib.request, "urlopen", no_network)
    C._fetch_main.cache_clear()
    try:
        with pytest.raises(C.GameUnreachable):
            C.game_source(C.GAME_CONTRACT, timeout=1)
        assert C.main([]) == 2
    finally:
        C._fetch_main.cache_clear()
