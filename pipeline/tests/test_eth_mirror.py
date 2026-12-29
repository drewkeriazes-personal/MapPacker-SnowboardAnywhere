"""tools/ci/eth_mirror.py (FEAT-706): the ETH canopy mirror release, what it lacks, and the download check before an
upload. No network: gh and libdrive are fakes."""
import hashlib, io, json, os, subprocess, sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "ci"))
import eth_mirror as em  # noqa: E402
import gen_manifest  # noqa: E402
import paths  # noqa: E402

TIF = b"II*\x00" + b"\x00" * 96


def done(code=0, out="", err=""):
    return subprocess.CompletedProcess([], code, out, err)


class Resp(io.BytesIO):
    def __init__(self, body, length, sha1=None):
        super().__init__(body)
        self.headers = {"Content-Length": str(length)}
        if sha1:
            self.headers["OC-Checksum"] = f"SHA1:{sha1} MD5:0 ADLER32:0"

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
    assets = {gen_manifest.ETH_FILE.format(t="N39W108")}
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
    out = json.dumps({"assets": [{"name": gen_manifest.ETH_FILE.format(t="N39W108"), "state": "uploaded"}]})
    calls = []
    assert em.sync(run=lambda *a: calls.append(a[:2]) or done(0, out), fetch=None) == 0
    assert calls == [("release", "view")]


# ------------------------------------------------------------------------------------------------ upload (FEAT-708)

SHA1 = hashlib.sha1(TIF).hexdigest()


def asset(tile):
    return gen_manifest.ETH_FILE.format(t=tile)


class Release:
    """a fake gh with the mirror release in it: {asset name: state}"""
    def __init__(self, **tiles):
        self.assets, self.calls, self.broken = {asset(t): s for t, s in tiles.items()}, [], None

    def __call__(self, *args):
        self.calls.append(args)
        if self.broken == args[1]:
            return done(1, err="HTTP 502")
        if args[1] == "view":
            return done(0, json.dumps({"assets": [{"name": n, "state": s} for n, s in self.assets.items()]}))
        assert args[:3] == ("release", "upload", em.TAG)
        name = os.path.basename(args[3])
        if name in self.assets and "--clobber" not in args:
            return done(1, err="asset under the same name already exists")
        with open(args[3], "rb") as f:
            assert f.read() == TIF
        self.assets[name] = "uploaded"
        return done()

    @property
    def uploads(self):
        return [os.path.basename(c[3]) for c in self.calls if c[1] == "upload"]


class Libdrive:
    """a fake libdrive that answers HEAD only"""
    def __init__(self, length=len(TIF), sha1=SHA1, down=()):
        self.length, self.sha1, self.down, self.asked = length, sha1, down, []

    def __call__(self, req, timeout):
        assert req.get_method() == "HEAD"
        self.asked.append(req.full_url)
        if any(t in req.full_url for t in self.down):
            raise OSError("timed out")
        return Resp(b"", self.length, self.sha1)


@pytest.fixture
def raw(tmp_path, monkeypatch):
    """raw(folder, tile, body): a file in a raw folder of a build of `new`, which builds on `base`"""
    monkeypatch.setenv("SBA_RAW_ROOT", str(tmp_path))
    monkeypatch.setenv("GH_TOKEN", "app")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(em.build_pack_ci, "from_env", lambda: {"slug": "new", "deps": ["base"]})
    monkeypatch.setattr(em.build_pack_ci, "data_slug", lambda s: ({"new": "new-raw"}.get(s, s), {}))

    def put(folder, tile, body=TIF):
        d = tmp_path / folder / "landcover" / "eth_canopy"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{tile}.tif").write_bytes(body)
        return d / f"{tile}.tif"
    return put


def test_upload_mirrors_each_folders_missing_tiles_and_check_then_passes(raw, capsys):
    """raw_from (new reads new-raw) and a resort it builds on; a tile in both goes once, a mirrored one is not asked for"""
    for folder, tile in (("new-raw", "N42E003"), ("new-raw", "N39W108"), ("base", "N42E003"), ("base", "N45E003"),
                         ("other", "N48E006"), ("base", "notes")):
        raw(folder, tile)
    rel, lib = Release(N39W108="uploaded"), Libdrive()
    assert em.upload(rel, lib) == 0
    assert rel.uploads == [asset("N42E003"), asset("N45E003")] and len(lib.asked) == 2
    assert em.missing(["N39W108", "N42E003", "N45E003"], em.release_assets(rel)) == []
    out = capsys.readouterr().out
    assert "| eth mirror | mirrored N42E003, N45E003 | |" in out and "::warning::" not in out


@pytest.mark.parametrize("body,lib", [
    (TIF[:50], Libdrive()), (b"<html>" + TIF[6:], Libdrive(sha1=None)), (TIF[:-1] + b"\x01", Libdrive()),
    (TIF, Libdrive(length=0))], ids=["cut", "not a TIFF", "a flipped byte", "no size"])
def test_upload_refuses_a_tile_that_is_not_libdrives_and_leaves_the_raw_file(raw, capsys, body, lib):
    path, rel = raw("base", "N42E003", body), Release()
    assert em.upload(rel, lib) == 0
    assert rel.uploads == [] and path.read_bytes() == body
    assert "::warning::ETH mirror: N42E003: " in capsys.readouterr().out


def test_upload_without_a_checksum_goes_by_size(raw):
    raw("base", "N42E003")
    rel = Release()
    em.upload(rel, Libdrive(sha1=None))
    assert rel.uploads == [asset("N42E003")]


def test_upload_with_libdrive_down_for_one_tile_still_sends_the_others(raw, capsys):
    raw("base", "N42E003"), raw("base", "N45E003")
    rel = Release()
    assert em.upload(rel, Libdrive(down=["N42E003"])) == 0
    assert rel.uploads == [asset("N45E003")]
    assert "::warning::ETH mirror: N42E003: timed out" in capsys.readouterr().out


@pytest.mark.parametrize("call", ["view", "upload"])
def test_upload_never_fails_the_build_when_gh_does(raw, capsys, call):
    raw("base", "N42E003")
    rel = Release()
    rel.broken = call
    assert em.upload(rel, Libdrive()) == 0
    out = capsys.readouterr().out
    assert "::warning::ETH mirror: " in out and "HTTP 502" in out


def test_upload_without_a_token_calls_nothing(raw, monkeypatch, capsys):
    """the App step failed: on Drew's PC gh would go on with his own login"""
    raw("base", "N42E003")
    monkeypatch.setenv("GH_TOKEN", "")
    rel, lib = Release(), Libdrive()
    assert em.upload(rel, lib) == 0
    assert rel.calls == [] and lib.asked == [] and "::warning::ETH mirror: no GH_TOKEN" in capsys.readouterr().out


def test_upload_replaces_a_cut_upload(raw):
    """GitHub leaves it as an asset in state `starter`, and refuses a second one of its name"""
    raw("base", "N42E003")
    rel = Release(N42E003="starter")
    em.upload(rel, Libdrive())
    assert rel.assets == {asset("N42E003"): "uploaded"}


def test_upload_with_no_canopy_tiles_is_quiet(raw, capsys):
    rel = Release()
    assert em.upload(rel, Libdrive()) == 0
    out = capsys.readouterr().out
    assert rel.calls == [] and "::warning::" not in out and "| eth mirror |" not in out


def test_upload_with_refused_inputs_warns(raw, monkeypatch, capsys):
    def refuse():
        raise em.build_pack_ci.Refused("bad slug")
    monkeypatch.setattr(em.build_pack_ci, "from_env", refuse)
    assert em.upload(Release(), Libdrive()) == 0
    assert "::warning::ETH mirror: bad slug" in capsys.readouterr().out


def test_a_download_with_the_wrong_checksum_is_refused(tmp_path):
    with pytest.raises(RuntimeError, match="SHA1"):
        em.download("N39W108", str(tmp_path), opener=lambda req, timeout: Resp(TIF, len(TIF), "0" * 40))
    assert os.listdir(tmp_path) == []
