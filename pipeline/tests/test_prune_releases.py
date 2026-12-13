"""FEAT-315: prune_releases keeps each slug's newest versions and never touches drafts, raw caches, the catalog's
versions or an open publish PR's."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import prune_releases  # noqa: E402
from prune_releases import plan  # noqa: E402
from publish_pack import next_version  # noqa: E402


def rel(tag, draft=False, size=100_000_000):
    return {"tag_name": tag, "draft": draft, "assets": [{"name": "x.zip", "size": size}]}


def entry(slug, version):
    return {"slug": slug, "pack": {"version": version, "formatVersion": 1}}


CATALOG = {"resorts": [entry("vail", 7), entry("bigsky", 2)], "test": [entry("synth", 3)]}
RELEASES = ([rel(f"vail/v{n}") for n in range(1, 8)] + [rel("vail-v0x"), rel("bigsky-v1"), rel("bigsky/v2")]
            + [rel("bigsky/v3"), rel("bigsky/v4"), rel("synth/v1"), rel("synth/v2"), rel("synth/v3")]
            + [rel("vail/v8", draft=True), rel("raw/vail", draft=True), rel("raw/v1"), rel("notes")])


def tags(rs):
    return [r["tag_name"] for r in rs]


def test_keeps_the_newest_two_per_slug_and_deletes_the_rest_oldest_first():
    assert tags(plan(RELEASES, CATALOG, set(), 2)) == [
        "bigsky-v1", "synth/v1", "vail/v1", "vail/v2", "vail/v3", "vail/v4", "vail/v5"]


def test_never_deletes_the_catalog_version_an_open_publish_or_a_draft():
    doomed = tags(plan(RELEASES, CATALOG, {("vail", 3)}, 1))
    assert "bigsky/v2" not in doomed            # the catalog's, though v3 and v4 are newer
    assert "synth/v3" not in doomed             # the catalog's test pack
    assert "vail/v3" not in doomed              # an open publish/vail-v3 PR
    assert "vail/v7" not in doomed              # newest published (the v8 draft doesn't count)
    assert "vail/v6" in doomed and "bigsky/v3" in doomed
    for keep in ("vail/v8", "raw/vail", "raw/v1", "notes", "vail-v0x"):
        assert keep not in doomed


def test_next_version_after_a_prune_still_counts_past_every_deleted_number():
    doomed = set(tags(plan(RELEASES, CATALOG, set(), 1)))
    left = [t for t in tags(RELEASES) if t not in doomed]
    assert next_version("vail", left, CATALOG) == next_version("vail", tags(RELEASES), CATALOG) == 9
    assert next_version("bigsky", left, CATALOG) == 5


def fake_gh(calls, prs=()):
    def run(cmd, cwd=None, capture=True):
        calls.append(cmd)
        if cmd[:2] == ["gh", "api"]:
            return "\n".join(json.dumps(r) for r in RELEASES)
        if cmd[:3] == ["gh", "pr", "list"]:
            return json.dumps([{"headRefName": h} for h in prs])
        return ""
    return run


def with_catalog(monkeypatch, tmp_path):
    monkeypatch.setattr(prune_releases.paths, "REPO", str(tmp_path))
    (tmp_path / "catalog.json").write_text(json.dumps(CATALOG))


def test_lists_only_by_default(monkeypatch, capsys, tmp_path):
    calls = []
    monkeypatch.setattr(prune_releases, "run", fake_gh(calls, ["publish/vail-v5", "issue-1-x"]))
    with_catalog(monkeypatch, tmp_path)
    assert prune_releases.main([]) == 0
    assert not [c for c in calls if c[:3] == ["gh", "release", "delete"]]
    out = capsys.readouterr().out
    assert "would delete vail/v4 (100 MB)" in out and "vail/v5" not in out
    assert "nothing changed" in out


def test_delete_removes_release_and_tag_then_writes_the_index(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(prune_releases, "run", fake_gh(calls))
    with_catalog(monkeypatch, tmp_path)
    prune_releases.main(["--delete", "--keep", "6"])
    assert [c for c in calls if c[:3] == ["gh", "release", "delete"]] == [
        ["gh", "release", "delete", "vail/v1", "-R", prune_releases.RESORTS_REPO, "--cleanup-tag", "--yes"]]
    assert (tmp_path / "RELEASES.md").exists()


def test_keep_zero_is_refused():
    with pytest.raises(SystemExit):
        prune_releases.main(["--keep", "0"])
