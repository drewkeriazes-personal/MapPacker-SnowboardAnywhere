"""FEAT-272: publish_check.py picks the catalog entries a PR changed and checks their draft zips."""
import hashlib
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from publish_check import changed_entries, zip_problems  # noqa: E402


def entry(slug, version, fmt=1, size=3, sha256="0" * 64):
    return {"slug": slug, "pack": {"version": version, "formatVersion": fmt, "bytes": size, "sha256": sha256,
                                   "url": f"https://example.invalid/{slug}-v{version}/{slug}.zip"}}


def test_changed_entries_finds_a_new_version_only():
    base = {"resorts": [entry("vail", 3)], "test": [entry("synth", 2)]}
    head = {"resorts": [entry("vail", 4)], "test": [entry("synth", 2)]}
    assert [(e["slug"], e["pack"]["version"]) for e in changed_entries(base, head)] == [("vail", 4)]


def test_changed_entries_finds_a_new_resort_and_a_new_format_beside_the_old():
    base = {"resorts": [], "test": [entry("synth", 2, fmt=1)]}
    head = {"resorts": [entry("demo", 1)], "test": [entry("synth", 2, fmt=1), entry("synth", 3, fmt=2)]}
    got = [(e["slug"], e["pack"]["formatVersion"]) for e in changed_entries(base, head)]
    assert got == [("demo", 1), ("synth", 2)]


def test_zip_problems_catches_size_and_hash(tmp_path):
    z = tmp_path / "demo.zip"
    z.write_bytes(b"abc")
    e = entry("demo", 1, size=3, sha256=hashlib.sha256(b"abc").hexdigest())
    assert zip_problems(e, str(z)) == []
    assert any("sha256" in p for p in zip_problems({**e, "pack": {**e["pack"], "sha256": "0" * 64}}, str(z)))
    assert any("bytes" in p for p in zip_problems({**e, "pack": {**e["pack"], "bytes": 4}}, str(z)))


def test_check_runs_size_hash_and_lint_on_the_downloaded_zip_without_gh(tmp_path):
    import publish_check
    data = b"abc"
    e = entry("demo", 1, size=3, sha256=hashlib.sha256(data).hexdigest())

    def fake_download(ent, repo, dest):
        assert repo == "o/r"
        p = os.path.join(dest, f"{ent['slug']}.zip")
        with open(p, "wb") as f:
            f.write(data)
        return p

    out = publish_check.check({"resorts": [], "test": []}, {"resorts": [e], "test": []}, "o/r", fetch=fake_download)
    assert list(out) == ["demo"]
    assert out["demo"], "b'abc' is not a zip: the check must say so"
    assert not any("bytes" in p or "sha256" in p for p in out["demo"])


def good_zip_fetch(data=b"abc"):
    def fetch(ent, repo, dest):
        p = os.path.join(dest, f"{ent['slug']}.zip")
        with open(p, "wb") as f:
            f.write(data)
        return p
    return fetch


def test_check_flags_a_url_that_is_not_this_repos_release():
    import publish_check
    from publish_pack import asset_url
    ok = {**entry("demo", 1), "pack": {**entry("demo", 1)["pack"], "url": asset_url("demo", 1, "o/r")}}
    out = publish_check.check({"resorts": []}, {"resorts": [ok]}, "o/r", fetch=good_zip_fetch())
    assert not any(p.startswith("url") for p in out["demo"])
    evil = {**ok, "pack": {**ok["pack"], "url": "https://evil.invalid/demo.zip"}}
    out = publish_check.check({"resorts": []}, {"resorts": [evil]}, "o/r", fetch=good_zip_fetch())
    assert any(p.startswith("url") and "evil.invalid" in p for p in out["demo"])
    other_tag = {**ok, "pack": {**ok["pack"], "url": asset_url("demo", 2, "o/r")}}
    out = publish_check.check({"resorts": []}, {"resorts": [other_tag]}, "o/r", fetch=good_zip_fetch())
    assert any(p.startswith("url") for p in out["demo"])


def test_check_refuses_a_bad_slug_or_version_before_any_download():
    import publish_check

    def never(ent, repo, dest):
        raise AssertionError("downloaded an entry whose slug or version is not checked")
    for slug, version in (("../x", 1), ("Demo", 1), ("-x", 1), ("a/b", 1), (None, 1), ("demo\n", 1),
                          ("demo", 0), ("demo", -1), ("demo", "1"), ("demo", 1.0), ("demo", True), ("demo", None)):
        e = {"slug": slug, "pack": {"version": version, "formatVersion": 1, "bytes": 3, "sha256": "0" * 64}}
        out = publish_check.check({"resorts": []}, {"resorts": [e]}, "o/r", fetch=never)
        assert len(out) == 1 and len(next(iter(out.values()))) == 1, (slug, version)


def test_a_big_change_from_the_previous_version_fails_until_accepted(monkeypatch, capsys):
    """FEAT-264: the new zip's report.json against the previous version's"""
    import publish_check
    import big_change
    old, new = entry("demo", 3), entry("demo", 4)
    report = lambda trees: {"build": "b", "failing": [], "lines": [], "numbers": {"treesPerKm2": trees}}  # noqa: E731
    monkeypatch.setattr(publish_check, "lint_zip", lambda path: [])
    monkeypatch.setattr(big_change, "zip_report", lambda path: report(17_000))
    previous = lambda slug, version, repo: report(32_000) if (slug, version) == ("demo", 3) else None  # noqa: E731
    base, head = {"resorts": [old]}, {"resorts": [new]}
    fetch = good_zip_fetch()
    monkeypatch.setattr(publish_check, "zip_problems", lambda e, p: [])
    monkeypatch.setattr(publish_check, "asset_url", lambda slug, v, repo: new["pack"]["url"])
    out = publish_check.check(base, head, "o/r", fetch=fetch, previous=previous)
    assert len(out["demo"]) == 1 and "accept-change" in out["demo"][0] and "Trees" in out["demo"][0]
    annotation = f"::error title={big_change.TITLE}::demo: big change since v3"   # FEAT-698: accept looks for it
    assert annotation in capsys.readouterr().out
    assert publish_check.check(base, head, "o/r", fetch=fetch, previous=previous, accepted=lambda: True)["demo"] == []
    assert "::error" not in capsys.readouterr().out
    same = lambda slug, version, repo: report(17_500)   # noqa: E731
    assert publish_check.check(base, head, "o/r", fetch=fetch, previous=same)["demo"] == []
    first = publish_check.check({"resorts": []}, head, "o/r", fetch=fetch,
                                previous=lambda *a: (_ for _ in ()).throw(AssertionError("no previous version")))
    assert first["demo"] == []
