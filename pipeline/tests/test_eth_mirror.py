"""tools/ci/eth_mirror.py (FEAT-706): the ETH canopy mirror release, what it lacks, and the download check before an
upload. No network: gh and libdrive are fakes."""
import io, json, os, subprocess, sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "ci"))
import eth_mirror as em  # noqa: E402
import gen_manifest  # noqa: E402
import paths  # noqa: E402

TIF = b"II*\x00" + b"\x00" * 96


def done(code=0, out="", err=""):
    return subprocess.CompletedProcess([], code, out, err)


class Resp(io.BytesIO):
    def __init__(self, body, length):
        super().__init__(body)
        self.headers = {"Content-Length": str(length)}

    def __exit__(self, *a):
        self.close()


def test_every_committed_manifest_fetches_eth_from_the_mirror_then_libdrive():
    tiles = em.manifest_tiles()
    assert "N39W108" in tiles and len(tiles) == len(set(tiles))
    for m in [m for m in os.listdir(paths.MANIFESTS) if m.endswith(".json")]:
        with open(os.path.join(paths.MANIFESTS, m), encoding="utf-8") as f:
            d = json.load(f)
        assert d["manifestVersion"] == gen_manifest.MANIFEST_VERSION, m
        for it in d["items"]:
            if it["path"].startswith("landcover/eth_canopy/"):
                t = os.path.basename(it["path"])[:-4]
                assert it["url"] == gen_manifest.ETH_MIRROR_URL.format(t=t), m
                assert it["alts"] == [gen_manifest.ETH_URL.format(t=t)], m
                assert "meta" in it          # fetch_index keys the file by its meta: a new URL fetches nothing


def test_the_mirror_tag_is_not_a_pack_release():
    import releases
    assert releases.parse_tag(em.TAG) is None


def test_missing_and_a_release_that_is_not_there():
    assets = {gen_manifest.ETH_FILE.format(t="N39W108"): 1}
    assert em.missing(["N36W108", "N39W108"], assets) == ["N36W108"]
    assert em.missing(["N39W108"], None) == ["N39W108"]
    assert em.release_assets(lambda *a: done(1, err="release not found")) is None
    with pytest.raises(RuntimeError):
        em.release_assets(lambda *a: done(1, err="HTTP 502"))


@pytest.mark.parametrize("body,length", [(b"", 0), (b"<html>", 6), (TIF[:50], len(TIF))])
def test_a_download_that_is_not_a_whole_tiff_is_refused_and_removed(tmp_path, body, length):
    with pytest.raises(RuntimeError):
        em.download("N39W108", str(tmp_path), opener=lambda req, timeout: Resp(body, length))
    assert os.listdir(tmp_path) == []


def test_a_whole_tiff_downloads_from_libdrives_file_route(tmp_path):
    seen = []
    path = em.download("N39W108", str(tmp_path),
                       opener=lambda req, timeout: seen.append(req.full_url) or Resp(TIF, len(TIF)))
    assert open(path, "rb").read() == TIF and seen == [gen_manifest.ETH_URL.format(t="N39W108")]


def test_sync_creates_the_release_uploads_what_is_missing_and_fails_on_a_bad_tile(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(em, "manifest_tiles", lambda: ["N36W108", "N39W108", "N42W111"])
    calls = []

    def run(*args):
        calls.append(args[:2])
        if args[:2] == ("release", "view"):
            return done(1, err="release not found")
        return done()

    def fetch(t, d):
        if t == "N42W111":
            raise RuntimeError("0 bytes (Content-Length -1), not a TIFF")
        p = os.path.join(d, t)
        open(p, "wb").write(TIF)
        return p

    assert em.sync(run=run, fetch=fetch) == 1
    assert calls == [("release", "view"), ("release", "create"), ("release", "upload"), ("release", "upload")]
    out = capsys.readouterr().out
    assert "mirrored N36W108" in out and "FAILED N42W111" in out


def test_sync_with_everything_mirrored_uploads_nothing(monkeypatch):
    monkeypatch.setattr(em, "manifest_tiles", lambda: ["N39W108"])
    out = json.dumps({"assets": [{"name": gen_manifest.ETH_FILE.format(t="N39W108"), "size": 1}]})
    calls = []
    assert em.sync(run=lambda *a: calls.append(a[:2]) or done(0, out), fetch=None) == 0
    assert calls == [("release", "view")]
