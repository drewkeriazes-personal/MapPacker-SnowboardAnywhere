"""FEAT-706: this repo's mirror of the ETH Global Canopy Height 2020 tiles, so a build does not hang on libdrive.

    python tools/ci/eth_mirror.py check              the tiles the committed manifests name that the mirror lacks
    python tools/ci/eth_mirror.py sync [--dry-run]   download each of those from libdrive and upload it
    python tools/ci/eth_mirror.py upload             in Build pack, after the fetch: upload the run's own tiles

The mirror is the public release `gen_manifest.ETH_MIRROR_TAG` on this repo, one asset per 3 x 3 degree tile under
ETH's own file name. It is public because fetch.ps1 sends no token (a draft needs push access), and its tag is not
`<slug>/v<N>`, so releases.parse_tag and everything built on it (the catalog check, RELEASES.md, pruning) skip it.
The manifests list the mirror first and libdrive (gen_manifest.ETH_URL) as its alt; fetch.ps1 moves on to libdrive
when the mirror lacks a tile, so a new resort builds before its tiles are mirrored, and its build then uploads them
(FEAT-708). `sync` is for a pack built by hand (from Drew's PC: libdrive is not reachable from the cloud sandbox);
`check` exits 1 while a tile is missing.

Every tile is checked before it is uploaded: a TIFF header, the size libdrive's Content-Length gives (its old
share-link route answered HTTP 200 with no body) and, when libdrive sends one, the SHA1 in its OC-Checksum.

upload reads the raw folders the build reads (as raw_cache.py: the run's slug from the environment) and asks libdrive
only for a tile's headers. It never fails the build: a tile it can't check or upload is a warning, and stays in the
raw folder or the raw cache for the resort's next build. Env: GH_TOKEN (the App's, contents: write), SBA_RAW_ROOT. Licence: CC BY 4.0 (the dataset record, ETH Research Collection
hdl:20.500.11850/609802), so the tiles may be passed on with the credit the release notes carry. Needs gh, signed in
with push access to this repo."""
import argparse, glob, hashlib, json, os, re, shutil, subprocess, sys, tempfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_pack_ci  # noqa: E402
sys.path.insert(0, build_pack_ci.PIPELINE)
import gen_manifest  # noqa: E402
import paths  # noqa: E402

REPO = "drewkeriazes-personal/MapPacker-SnowboardAnywhere"
TAG = gen_manifest.ETH_MIRROR_TAG
TIFF = (b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+")
NOTES = ("Unmodified tiles of the ETH Global Sentinel-2 10 m Canopy Height 2020 (ETH_GlobalCanopyHeight_10m_2020_"
         "version1), mirrored for the pack pipeline (tools/ci/eth_mirror.py).\n\n"
         "Lang, N., Jetz, W., Schindler, K., Wegner, J. D. (2023). A high-resolution canopy height model of the Earth. "
         "Nature Ecology & Evolution 7, 1778-1789. https://doi.org/10.1038/s41559-023-02206-6\n\n"
         "Data: https://doi.org/10.3929/ethz-b-000609802, licensed CC BY 4.0 "
         "(https://creativecommons.org/licenses/by/4.0/).")


def manifest_tiles(manifests=None) -> list[str]:
    """every tile (N39W108) a committed manifest fetches, sorted"""
    out = set()
    for m in glob.glob(os.path.join(manifests or paths.MANIFESTS, "*.json")):
        with open(m, encoding="utf-8") as f:
            out |= {os.path.basename(i["path"])[:-4] for i in json.load(f)["items"]
                    if i["path"].startswith("landcover/eth_canopy/")}
    return sorted(out)


def gh(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")


def release_assets(run=gh) -> set | None:
    """the names of the mirror release's whole assets (a cut upload leaves one in state `starter`), None when there is
    no release"""
    r = run("release", "view", TAG, "-R", REPO, "--json", "assets")
    if r.returncode:
        if "not found" in (r.stderr or "").lower():
            return None
        raise RuntimeError(f"gh release view {TAG}: {r.stderr.strip()[:300]}")
    return {a["name"] for a in json.loads(r.stdout)["assets"] if a["state"] == "uploaded"}


def missing(tiles, assets) -> list[str]:
    return [t for t in tiles if gen_manifest.ETH_FILE.format(t=t) not in (assets or {})]


def request(tile: str, method: str) -> urllib.request.Request:
    return urllib.request.Request(gen_manifest.ETH_URL.format(t=tile), method=method,
                                  headers={"User-Agent": "mappacker-eth-mirror"})


def verify(path: str, headers) -> None:
    """raises unless the file is the TIFF libdrive's response headers describe"""
    want, got = int(headers.get("Content-Length") or -1), os.path.getsize(path)
    with open(path, "rb") as f:
        tiff = f.read(4) in TIFF
        f.seek(0)
        sha1 = hashlib.file_digest(f, "sha1").hexdigest()
    if not tiff or got != want:
        raise RuntimeError(f"{got} bytes (Content-Length {want}), {'a TIFF' if tiff else 'not a TIFF'}")
    named = re.search(r"SHA1:([0-9a-f]{40})", headers.get("OC-Checksum") or "", re.I)
    if named and named[1].lower() != sha1:
        raise RuntimeError(f"SHA1 {sha1}, libdrive's is {named[1]}")


def download(tile: str, folder: str, opener=urllib.request.urlopen) -> str:
    """the tile from libdrive into `folder`; raises, leaving no file, when the body is not a whole TIFF"""
    path = os.path.join(folder, gen_manifest.ETH_FILE.format(t=tile))
    with opener(request(tile, "GET"), timeout=120) as resp, open(path, "wb") as f:
        shutil.copyfileobj(resp, f, 1 << 20)
    try:
        verify(path, resp.headers)
    except RuntimeError:
        os.remove(path)
        raise
    return path


def mirror(todo, assets, fetch, run=gh) -> tuple[list, list]:
    """upload each tile of `todo` (`fetch(tile, folder)` gives its checked file), making the release when `assets` is
    None; -> (the tiles mirrored, why each other one was not)"""
    if assets is None:
        r = run("release", "create", TAG, "-R", REPO, "--latest=false", "--title", "ETH canopy height 2020 tiles",
                "--notes", NOTES)
        if r.returncode:
            return [], [f"gh release create {TAG}: {r.stderr.strip()[:300]}"]
    sent, failed = [], []
    for t in todo:
        with tempfile.TemporaryDirectory(dir=os.environ.get("RUNNER_TEMP")) as d:
            try:
                path = fetch(t, d)
            except (OSError, RuntimeError) as err:
                failed.append(f"{t}: {err}")
                continue
            r = run("release", "upload", TAG, path, "-R", REPO, "--clobber")    # replaces a cut upload
            if r.returncode:
                failed.append(f"{t}: gh release upload: {r.stderr.strip()[:300]}")
                continue
            print(f"mirrored {t} ({os.path.getsize(path) / 1e6:.0f} MB)", flush=True)
            sent.append(t)
    return sent, failed


def sync(dry_run=False, run=gh, fetch=download) -> int:
    tiles, assets = manifest_tiles(), release_assets(run)
    todo = missing(tiles, assets)
    print(f"{len(tiles)} tiles in the manifests, {len(tiles) - len(todo)} mirrored, {len(todo)} to mirror")
    if dry_run or not todo:
        print("\n".join(todo))
        return 0
    _, failed = mirror(todo, assets, fetch, run)
    for f in failed:
        print(f"FAILED {f}")
    return 1 if failed else 0


def raw_tiles() -> dict:
    """{tile: its file} for every ETH tile in the raw folders this build reads"""
    cfg = build_pack_ci.from_env()
    out = {}
    for folder in build_pack_ci.raw_folders(cfg["slug"], cfg["deps"]):
        for path in glob.glob(os.path.join(paths.raw_root(), folder, "landcover", "eth_canopy", "*.tif")):
            if re.fullmatch(r"[NS]\d\d[EW]\d{3}", tile := os.path.basename(path)[:-4]):
                out[tile] = path
    return out


def upload(run=gh, opener=urllib.request.urlopen) -> int:
    """the build's own tiles that the mirror lacks, to the mirror; always 0"""
    def from_raw(tile, folder):
        with opener(request(tile, "HEAD"), timeout=60) as resp:
            verify(have[tile], resp.headers)
        return shutil.copyfile(have[tile], os.path.join(folder, gen_manifest.ETH_FILE.format(t=tile)))

    try:
        if not os.environ.get("GH_TOKEN"):      # on Drew's PC gh would use his own login
            raise RuntimeError("no GH_TOKEN")
        have = raw_tiles()
        assets = release_assets(run) if have else set()
        sent, failed = mirror(missing(sorted(have), assets), assets, from_raw, run)
    except Exception as err:        # never fails the build
        sent, failed = [], [str(err)]
    for f in failed:
        print(f"::warning::ETH mirror: {f}")
    if sent or failed:
        text = "; ".join([f"mirrored {', '.join(sent)}"] * bool(sent) + [f"not mirrored: {f}" for f in failed])
        build_pack_ci.summary(f"| eth mirror | {build_pack_ci.md(text)} | |")
    else:
        print(f"{len(have)} ETH tiles in the raw folders, all mirrored")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("command", choices=["check", "sync", "upload"])
    ap.add_argument("--dry-run", action="store_true", help="sync: list what it would mirror")
    a = ap.parse_args(argv)
    if a.command == "sync":
        return sync(a.dry_run)
    if a.command == "upload":
        return upload()
    todo = missing(manifest_tiles(), release_assets())
    print("every manifest tile is mirrored" if not todo else f"not mirrored: {', '.join(todo)}")
    return 1 if todo else 0


if __name__ == "__main__":
    sys.exit(main())
