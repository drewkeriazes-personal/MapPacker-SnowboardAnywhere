"""FEAT-239: the pack format contract (docs/pack-format.md > Contract) against the game's main: FEAT-421, its copy
of contract/pack-contract.json (game/src/pack/contract.json); FEAT-422, every consumer in contract/consumers.json;
FEAT-423, the pack formats each one reads and a synth for every format in use.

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


def test_format_in_range_passes_ahead_says_land_the_game_first_behind_says_land_ours():
    assert C.format_mismatch(1, 1) is None
    assert C.format_mismatch(2, 1, 3) is None and C.format_mismatch(3, 1, 3) is None
    ahead = C.format_mismatch(2, 1)
    assert "land the game's format PR first" in ahead and "--checkout" in ahead and "reads.json" in ahead
    assert "reads 1 to 3" in C.format_mismatch(4, 1, 3)
    behind = C.format_mismatch(1, 2)
    assert "needs rebuild" in behind and "contract/pack-contract.json" in behind


def test_value_mismatch_names_the_key_and_the_sync():
    assert C.value_mismatch("widthStep", 100, 100) is None
    bad = C.value_mismatch("course", {"minDrop": 60.0}, {"minDrop": 50.0})
    assert "course" in bad and "50.0" in bad and "sync_contract.mjs" in bad
    unity = next(c for c in C.CONSUMERS if c["name"] == "unity")
    bad = C.value_mismatch("shadowH", 9, 8, unity)
    assert "SnowboardAnywhere_Unity" in bad and "tools/sync_contract.mjs" in bad


UNITY = next(c for c in C.CONSUMERS if c["name"] == "unity")


@pytest.fixture
def advisory_unity(monkeypatch):
    """Unity as an advisory game: the advisory path stays for a game that has not turned blocking (FEAT-470 made
    Unity blocking)"""
    monkeypatch.setitem(UNITY, "blocking", False)


def copy(root, consumer=C.TS, **change):
    """write `consumer`'s contract copy into the made-up checkout `root`, with `change` on top of the contract"""
    import json
    p = root.joinpath(*consumer["contract"].split("/"))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({**C.SHARED, "$schema": "elsewhere", **change}), encoding="utf-8")
    return str(root)


def reads(root, consumer=C.TS, value=(FORMAT_VERSION, FORMAT_VERSION)):
    """write `consumer`'s declared formats (FEAT-423) into the made-up checkout `root`"""
    import json
    p = root.joinpath(*consumer["reads"].split("/"))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"reads": list(value) if isinstance(value, tuple) else value}), encoding="utf-8")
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


def test_the_registry_names_each_game_once_both_blocking():
    """FEAT-422: contract/consumers.json; FEAT-470 (M-9): Unity is blocking too, so a format bump needs both games"""
    keys = {"name", "repo", "contract", "reads", "checkoutEnv", "sync", "blocking"}
    assert all(set(c) == keys for c in C.CONSUMERS)
    assert len({c["name"] for c in C.CONSUMERS}) == len(C.CONSUMERS)
    assert {c["name"]: c["blocking"] for c in C.CONSUMERS} == {"ts": True, "unity": True}
    assert C.TS["contract"] == "game/src/pack/contract.json"
    assert all(c["reads"].rsplit("/", 1)[0] == c["contract"].rsplit("/", 1)[0] for c in C.CONSUMERS)   # beside it


def test_an_advisory_mismatch_warns_and_passes_a_blocking_one_fails(advisory_unity, tmp_path, capsys, monkeypatch):
    """FEAT-422's done-when: the same stale value fails on a blocking game and only warns on an advisory one (an
    annotation in Actions); Unity stands in for an advisory game here (FEAT-470 made it blocking)"""
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setitem(UNITY, "blocking", False)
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


def test_an_advisory_game_without_a_copy_warns_no_copy_yet(advisory_unity, tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    code, out = run(capsys, copy(tmp_path / "ts"), str(tmp_path / "unity"))
    assert code == 0
    assert any(l.startswith("WARN  unity: ") and l.endswith("no copy yet") for l in out)
    assert not any(l.startswith("::warning") for l in out)   # annotations only in Actions


def test_an_advisory_game_with_bad_json_warns_instead_of_crashing(advisory_unity, tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    p = tmp_path.joinpath("unity", *UNITY["contract"].split("/"))
    p.parent.mkdir(parents=True)
    p.write_text("{ half-written", encoding="utf-8")
    code, out = run(capsys, copy(tmp_path / "ts"), str(tmp_path / "unity"))
    assert code == 0
    assert any(l.startswith("WARN  unity: ") and "is not valid JSON" in l for l in out)


def test_offline_is_game_unreachable_not_a_failure(advisory_unity, monkeypatch):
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
        assert C.check_consumer(UNITY) == (0, None)   # an advisory game offline only warns
    finally:
        C._fetch.cache_clear()


# ------------------------------------------------------------------ FEAT-423: the formats each game reads
def test_a_game_without_a_reads_file_reads_exactly_its_copys_format(tmp_path):
    ts = copy(tmp_path / "ts")
    lo, hi, where = C.readable(C.TS, ts)
    assert (lo, hi) == (FORMAT_VERSION, FORMAT_VERSION) and "no game/src/pack/reads.json yet" in where
    reads(tmp_path / "ts", value=(1, FORMAT_VERSION + 2))
    assert C.readable(C.TS, ts)[:2] == (1, FORMAT_VERSION + 2)


@pytest.mark.parametrize("bad", [[2, 1], [0, 1], [1], [1, 2, 3], [1.0, 2], [True, 1], "1", None])
def test_a_malformed_reads_file_is_a_value_error(tmp_path, bad):
    ts = reads(tmp_path / "ts", value=bad)
    with pytest.raises(ValueError, match="want"):
        C.readable(C.TS, ts)
    tmp_path.joinpath("ts", *C.TS["reads"].split("/")).write_text("{ half-written", encoding="utf-8")
    with pytest.raises(ValueError, match="not valid"):
        C.readable(C.TS, ts)


def test_a_declared_range_replaces_the_format_equality(tmp_path, capsys):
    """M-3's done-when: FORMAT_VERSION inside a blocking game's range passes, even with the game's copy still on an
    older formatVersion (it syncs after the bump lands here); outside it fails"""
    ts, unity = copy(tmp_path / "ts", formatVersion=FORMAT_VERSION - 1), copy(tmp_path / "unity", UNITY)
    reads(tmp_path / "ts", value=(max(1, FORMAT_VERSION - 1), FORMAT_VERSION))
    assert {name: bad for name, bad, _ in C.check(C.TS, ts)}["formatVersion"] is None
    code, out = run(capsys, ts, unity)
    assert code == 0 and any("ts (blocking) side:" in l and "reads.json" in l for l in out)
    reads(tmp_path / "ts", value=(FORMAT_VERSION + 1, FORMAT_VERSION + 2))   # the game no longer reads ours
    code, out = run(capsys, ts, unity)
    assert code == 1 and any(l.startswith("FAIL  ts: ") and "needs rebuild" in l for l in out)


def test_format_version_past_a_blocking_range_fails_past_an_advisory_one_warns(advisory_unity, tmp_path, capsys,
                                                                               monkeypatch):
    """a bump to FORMAT_VERSION + 1: only Unity's range short of it warns (and the new synth, which only main can
    publish, warns); the TS game's short of it fails"""
    new = FORMAT_VERSION + 1
    monkeypatch.setattr(C, "SHARED", {**C.SHARED, "formatVersion": new})
    old = {"formatVersion": FORMAT_VERSION}   # both copies as synced from main before the bump
    ts, unity = copy(tmp_path / "ts", **old), copy(tmp_path / "unity", UNITY, **old)
    reads(tmp_path / "ts", value=(FORMAT_VERSION, new))
    code, out = run(capsys, ts, unity)
    assert code == 0, out
    assert any(l.startswith("WARN  unity: this pipeline writes pack format") for l in out)
    assert any(l.startswith(f"WARN  synth: no synth at pack format {new}") for l in out)
    assert not any(l.startswith("FAIL") for l in out)
    reads(tmp_path / "ts", value=(FORMAT_VERSION, FORMAT_VERSION))
    reads(tmp_path / "unity", UNITY, value=(FORMAT_VERSION, new))
    code, out = run(capsys, ts, unity)
    assert code == 1 and any(l.startswith("FAIL  ts: this pipeline writes pack format") for l in out)


def test_a_malformed_reads_file_fails_a_blocking_game_and_warns_an_advisory_one(advisory_unity, tmp_path, capsys):
    ts, unity = copy(tmp_path / "ts"), copy(tmp_path / "unity", UNITY)
    reads(tmp_path / "unity", UNITY, value=[2, 1])
    code, out = run(capsys, ts, unity)
    assert code == 0 and any(l.startswith("WARN  unity: ") and "want" in l for l in out)
    reads(tmp_path / "ts", value=[2, 1])
    assert run(capsys, ts, unity)[0] == 1


# ------------------------------------------------------------------ FEAT-423: a synth for every format in use
def synth(fmt, tag):
    """a catalog test entry, as publish_pack.py --synth writes it"""
    return {"slug": "synth", "status": "test", "pack": {"formatVersion": fmt, "url":
            f"https://github.com/{C.RESORTS_REPO}/releases/download/{tag}/synth.zip"}}


def release(tag, draft=False, assets=("synth.zip", "meta.json")):
    """a record as releases.list_releases gives it"""
    return {"tag_name": tag, "draft": draft, "assets": [{"name": a, "size": 1} for a in assets]}


CATALOG = {"resorts": [], "test": [synth(1, "synth/v5"), synth(2, "synth/v7"), synth(3, "synth/v9")]}
RELEASES = [release("synth/v5"), release("synth/v7"), release("synth/v9"), release("vail/v4", assets=("vail.zip",))]


def problems(ranges, catalog=CATALOG, newest=3, releases=None):
    return {f: (level, bad) for f, level, bad, _ in C.synth_problems(ranges, catalog, newest, releases)}


def test_formats_in_use_are_every_format_some_game_reads_up_to_ours():
    ranges = {"ts": (2, 3, True), "unity": (1, 5, False)}
    assert C.formats_in_use(ranges, 3) == {1: ["unity"], 2: ["ts", "unity"], 3: ["ts", "unity"]}
    assert C.formats_in_use({"ts": (4, 5, True)}, 3) == {}   # nothing is built in a format past ours
    assert C.release_of(CATALOG["test"][0]["pack"]["url"]) == "synth/v5" and C.release_of(None) is None


def test_every_format_in_use_has_its_synth_offline_and_live():
    ranges = {"ts": (1, 3, True), "unity": (2, 2, False)}
    assert all(bad is None for _, bad in problems(ranges).values())
    assert all(bad is None for _, bad in problems(ranges, releases=RELEASES).values())


def test_a_missing_synth_fails_for_a_blocking_game_warns_for_an_advisory_one_or_the_newest_format():
    got = problems({"ts": (2, 3, True), "unity": (1, 1, False)}, {"test": [synth(3, "synth/v9")]})
    assert got[1][0] == "WARN" and "unity reads it" in got[1][1]   # only the advisory game reads 1
    assert got[2][0] == "FAIL" and "ts reads it" in got[2][1]      # a blocking game reads 2
    assert got[3] == ("WARN", None)
    got = problems({"ts": (2, 3, True)}, {"test": [synth(2, "synth/v7")]})
    assert got[3][0] == "WARN" and "publish_pack.py --synth from main" in got[3][1]   # the bump's own synth


def test_live_a_draft_or_zipless_synth_release_is_not_published():
    ranges = {"ts": (1, 2, True)}
    got = problems(ranges, newest=2, releases=[release("synth/v5", draft=True), release("synth/v7", assets=())])
    assert got[1] == ("FAIL", "the catalog's synth at pack format 1 is release synth/v5, which is not published")
    assert got[2][0] == "WARN" and "no synth.zip" in got[2][1]
    assert "not published" in problems(ranges, newest=2, releases=[])[1][1]


def test_check_synth_prints_and_fails_on_a_blocking_gap(capsys, monkeypatch):
    monkeypatch.setattr(C, "SHARED", {**C.SHARED, "formatVersion": 3})
    assert C.check_synth({"ts": (1, 3, True)}, catalog=CATALOG) == 0
    assert "ok    synth: pack format 2 (synth/v7)" in capsys.readouterr().out
    monkeypatch.setattr(C, "list_releases", lambda repo, run: RELEASES[:1])
    assert C.check_synth({"ts": (1, 3, True)}, live=True, catalog=CATALOG) == 1
    assert "FAIL  synth: the catalog's synth at pack format 2 is release synth/v7" in capsys.readouterr().out


def test_this_repos_catalog_has_the_synth_of_every_format_in_use():
    """the done-when, offline: every game reads exactly FORMAT_VERSION today (no reads file yet), and catalog.json's
    test list has its synth"""
    import json
    ranges = {c["name"]: (FORMAT_VERSION, FORMAT_VERSION, c["blocking"]) for c in C.CONSUMERS}
    with open(os.path.join(C.REPO, "catalog.json"), encoding="utf-8") as f:
        catalog = json.load(f)
    assert [bad for _, _, bad, _ in C.synth_problems(ranges, catalog, FORMAT_VERSION)] == [None]


def test_a_format_bump_needs_both_games(tmp_path, capsys, monkeypatch):
    """FEAT-470's done-when: this repo bumps the format and the TS game reads it, Unity does not yet: fails"""
    bumped = FORMAT_VERSION + 1
    ts = reads(tmp_path / "ts", value=(FORMAT_VERSION, bumped))
    unity = copy(tmp_path / "unity", UNITY)                 # no reads.json: exactly its copy's formatVersion
    copy(tmp_path / "ts")
    monkeypatch.setitem(C.SHARED, "formatVersion", bumped)
    code, out = run(capsys, ts, unity)
    assert code == 1
    assert any(l.startswith(f"FAIL  unity: this pipeline writes pack format {bumped}") for l in out)
    assert not any(l.startswith("FAIL  ts: this pipeline writes") for l in out)
    reads(tmp_path / "unity", UNITY, (FORMAT_VERSION, bumped))            # Unity's format PR landed
    code, out = run(capsys, ts, unity)
    assert not any(l.startswith("FAIL  unity: this pipeline writes") for l in out)


def test_a_stale_unity_value_fails(tmp_path, capsys):
    code, out = run(capsys, copy(tmp_path / "ts"), copy(tmp_path / "unity", UNITY, shadowH=C.SHARED["shadowH"] + 1))
    assert code == 1 and any(l.startswith("FAIL  unity: shadowH") for l in out)


def test_unity_main_unreachable_is_exit_2(monkeypatch, capsys):
    def down(*a, **k):
        raise C.GameUnreachable("offline")
    monkeypatch.setattr(C, "game_source", down)
    code, _ = C.check_consumer(UNITY)
    assert code == 2 and "FAIL  unity: can't read" in capsys.readouterr().out


def test_a_format_only_unity_reads_needs_its_synth():
    """an older format only Unity reads, with no synth in the catalog, fails now that Unity is blocking"""
    probs = C.synth_problems({"unity": (1, 1, UNITY["blocking"])}, {"test": []}, 2)
    assert [(f, level) for f, level, bad, _ in probs if bad] == [(1, "FAIL")]
