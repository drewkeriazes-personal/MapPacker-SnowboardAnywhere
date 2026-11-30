"""FEAT-239: the pack format contract (docs/pack-format.md > Contract) against the game's main: FEAT-421, its copy
of contract/pack-contract.json (game/src/pack/contract.json); FEAT-422, every consumer in contract/consumers.json.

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
    """game() -> the TS game's contract copy from its main (or SBA_GAME_REPO); skips with a warning when offline"""
    def get():
        try:
            return C.game_source()[0]
        except C.GameUnreachable as e:
            warnings.warn(f"pack format contract not checked: {e}")
            pytest.skip(f"offline: {e}")
    return get


# ------------------------------------------------------------------ live: this pipeline against the game's main
def test_the_game_copy_is_the_contract(game):
    """FEAT-421: the game's game/src/pack/contract.json equals contract/pack-contract.json, key by key (formatVersion by
    the bump rule)"""
    game()   # skips offline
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
    assert "land the game's format PR first" in ahead and "--checkout" in ahead
    behind = C.format_mismatch(1, 2)
    assert "needs rebuild" in behind and "contract/pack-contract.json" in behind


def test_value_mismatch_names_the_key_and_the_sync():
    assert C.value_mismatch("widthStep", 100, 100) is None
    bad = C.value_mismatch("course", {"minDrop": 60.0}, {"minDrop": 50.0})
    assert "course" in bad and "50.0" in bad and "sync_contract.mjs" in bad
    unity = next(c for c in C.CONSUMERS if c["name"] == "unity")
    bad = C.value_mismatch("shadowH", 9, 8, unity)
    assert "SnowboardAnywhere_Unity" in bad and "sync" not in bad


UNITY = next(c for c in C.CONSUMERS if c["name"] == "unity")


def copy(root, consumer=C.TS, **change):
    """write `consumer`'s contract copy into the made-up checkout `root`, with `change` on top of the contract"""
    import json
    p = root.joinpath(*consumer["contract"].split("/"))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({**C.SHARED, "$schema": "elsewhere", **change}), encoding="utf-8")
    return str(root)


def run(capsys, ts, unity):
    """main() on made-up checkouts of both games: (exit code, printed lines)"""
    code = C.main(["--game-repo", ts, "--checkout", f"unity={unity}"])
    return code, capsys.readouterr().out.splitlines()


def test_game_repo_reads_a_checkout_and_check_reports_each_value(tmp_path, capsys):
    """--game-repo: the pair can be checked before either PR lands; a one-off format or value mismatch fails"""
    ts, unity = copy(tmp_path / "ts"), copy(tmp_path / "unity", UNITY)
    rows = C.check(C.TS, ts)
    assert {name for name, _, _ in rows} == set(C.SHARED) - {"$schema"}
    assert all(bad is None for _, bad, _ in rows)
    assert run(capsys, ts, unity)[0] == 0
    copy(tmp_path / "ts", formatVersion=FORMAT_VERSION - 1)
    res = {name: bad for name, bad, _ in C.check(C.TS, ts)}
    assert "land the game's format PR first" in res["formatVersion"]
    assert run(capsys, ts, unity)[0] == 1
    copy(tmp_path / "ts", shadowH=C.SHARED["shadowH"] + 1, extra=1)
    res = {name: bad for name, bad, _ in C.check(C.TS, ts)}
    assert res["shadowH"] and res["extra"] and res["formatVersion"] is None


def test_a_blocking_game_without_a_copy_fails(tmp_path, capsys):
    code, out = run(capsys, str(tmp_path / "ts"), copy(tmp_path / "unity", UNITY))
    assert code == 1 and any(l.startswith("FAIL  ts: no ") for l in out)


def test_the_registry_names_each_game_once_ts_blocking_unity_advisory():
    """FEAT-422: contract/consumers.json; Unity turns blocking with M-9"""
    keys = {"name", "repo", "contract", "checkoutEnv", "sync", "blocking"}
    assert all(set(c) == keys for c in C.CONSUMERS)
    assert len({c["name"] for c in C.CONSUMERS}) == len(C.CONSUMERS)
    assert {c["name"]: c["blocking"] for c in C.CONSUMERS} == {"ts": True, "unity": False}
    assert C.TS["contract"] == "game/src/pack/contract.json"


def test_an_advisory_mismatch_warns_and_passes_a_blocking_one_fails(tmp_path, capsys, monkeypatch):
    """FEAT-422's done-when: the same stale value fails on the TS game and only warns on Unity (an annotation in
    Actions)"""
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    ts, good = copy(tmp_path / "ts"), copy(tmp_path / "good", UNITY)
    stale = copy(tmp_path / "stale", UNITY, shadowH=C.SHARED["shadowH"] + 1, formatVersion=FORMAT_VERSION - 1)
    code, out = run(capsys, ts, stale)
    assert code == 0
    assert any(l.startswith("WARN  unity: shadowH") for l in out)
    assert any(l.startswith("WARN  unity: this pipeline writes pack format") for l in out)
    assert any(l.startswith("::warning title=pack contract: unity (advisory)::shadowH") for l in out)
    assert not any(l.startswith("FAIL") for l in out)
    code, out = run(capsys, copy(tmp_path / "ts", shadowH=C.SHARED["shadowH"] + 1), good)
    assert code == 1 and any(l.startswith("FAIL  ts: shadowH") for l in out)
    assert not any(l.startswith("::warning") for l in out)


def test_an_advisory_game_without_a_copy_warns_no_copy_yet(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    code, out = run(capsys, copy(tmp_path / "ts"), str(tmp_path / "unity"))
    assert code == 0
    assert any(l.startswith("WARN  unity: ") and l.endswith("no copy yet") for l in out)
    assert not any(l.startswith("::warning") for l in out)   # annotations only in Actions


def test_an_advisory_game_with_bad_json_warns_instead_of_crashing(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    p = tmp_path.joinpath("unity", *UNITY["contract"].split("/"))
    p.parent.mkdir(parents=True)
    p.write_text("{ half-written", encoding="utf-8")
    code, out = run(capsys, copy(tmp_path / "ts"), str(tmp_path / "unity"))
    assert code == 0
    assert any(l.startswith("WARN  unity: ") and "is not valid JSON" in l for l in out)


def test_offline_is_game_unreachable_not_a_failure(monkeypatch):
    for c in C.CONSUMERS:
        monkeypatch.delenv(c["checkoutEnv"], raising=False)
    def no_network(*a, **k):
        raise C.urllib.error.URLError("getaddrinfo failed")
    monkeypatch.setattr(C.urllib.request, "urlopen", no_network)
    C._fetch.cache_clear()
    try:
        with pytest.raises(C.GameUnreachable):
            C.game_source(timeout=1)
        assert C.main([]) == 2
        assert C.check_consumer(UNITY) == 0   # an advisory game offline only warns
    finally:
        C._fetch.cache_clear()
