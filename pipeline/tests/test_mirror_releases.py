"""tools/ci/mirror_releases.py (FEAT-641): which packs the public mirror is missing, and the catalog it gets."""
import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "ci"))
import mirror_releases as mr  # noqa: E402

SRC = "https://github.com/drewkeriazes-personal/MapPacker-SnowboardAnywhere/releases/download"


def entry(slug, version, fmt=1):
    return {"slug": slug, "name": slug.title(), "report": f"reports/{slug}.md",
            "pack": {"version": version, "formatVersion": fmt, "url": f"{SRC}/{slug}/v{version}/{slug}.zip"}}


CATALOG = {"formatVersion": 1, "resorts": [entry("vail", 10), entry("bigsky", 6)], "test": [entry("synth", 5)]}


def test_url_rewrite():
    e = entry("vail", 10)
    assert mr.source_tag(e) == "vail/v10"
    assert mr.mirror_url(e) == ("https://github.com/drewkeriazes/releases/releases/download/"
                                "snowboardanywhere/packs/vail/v10/vail.zip")


def test_missing_skips_mirrored_tags_and_includes_test_packs():
    have = {"snowboardanywhere/packs/vail/v10", "snowboardanywhere/web/0.1.2"}
    assert [e["slug"] for e in mr.missing(CATALOG, have)] == ["bigsky", "synth"]


def test_catalog_points_at_the_mirror_without_reports():
    tags = {mr.mirror_tag(e) for e in mr.entries(CATALOG)}
    out = mr.mirror_catalog(CATALOG, tags, None)
    assert out["formatVersion"] == 1 and [e["slug"] for e in out["test"]] == ["synth"]
    for e in mr.entries(out):
        assert e["pack"]["url"].startswith("https://github.com/drewkeriazes/releases/") and "report" not in e
    assert CATALOG["resorts"][0]["pack"]["url"].startswith(SRC)   # the input is untouched


def test_unmirrored_entry_keeps_the_previous_one_or_is_left_out():
    previous = mr.mirror_catalog({"resorts": [entry("vail", 9)]}, {"snowboardanywhere/packs/vail/v9"}, None)
    out = mr.mirror_catalog(CATALOG, {"snowboardanywhere/packs/synth/v5"}, previous)
    assert [e["pack"]["version"] for e in out["resorts"]] == [9]          # vail v10 failed: v9 stays, bigsky left out
    assert out["resorts"][0]["pack"]["url"].endswith("/packs/vail/v9/vail.zip")
