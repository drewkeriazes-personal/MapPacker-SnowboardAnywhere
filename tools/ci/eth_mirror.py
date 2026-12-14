"""FEAT-706: this repo's mirror of the ETH Global Canopy Height 2020 tiles, so a build does not hang on libdrive.

    python tools/ci/eth_mirror.py check              the tiles the committed manifests name that the mirror lacks
    python tools/ci/eth_mirror.py sync [--dry-run]   download each of those from libdrive and upload it

The mirror is the public release `gen_manifest.ETH_MIRROR_TAG` on this repo, one asset per 3 x 3 degree tile under
ETH's own file name. It is public because fetch.ps1 sends no token (a draft needs push access), and its tag is not
`<slug>/v<N>`, so releases.parse_tag and everything built on it (the catalog check, RELEASES.md, pruning) skip it.
The manifests list the mirror first and libdrive (gen_manifest.ETH_URL) as its alt; fetch.ps1 moves on to libdrive
when the mirror lacks a tile, so a new resort builds before its tiles are mirrored. Run `sync` after adding one
(from Drew's PC: libdrive is not reachable from the cloud sandbox); `check` exits 1 while a tile is missing.

sync checks each download before it uploads it: a TIFF header and the size libdrive's Content-Length gave (its old
share-link route answered HTTP 200 with no body). Licence: CC BY 4.0 (the dataset record, ETH Research Collection
hdl:20.500.11850/609802), so the tiles may be passed on with the credit the release notes carry. Needs gh, signed in
with push access to this repo."""
import argparse, glob, json, os, subprocess, sys, tempfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "pipeline"))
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


def release_assets(run=gh) -> dict | None:
    """{asset name: size} of the mirror release, None when there is none"""
    r = run("release", "view", TAG, "-R", REPO, "--json", "assets")
    if r.returncode:
        if "not found" in (r.stderr or "").lower():
            return None
        raise RuntimeError(f"gh release view {TAG}: {r.stderr.strip()[:300]}")
    return {a["name"]: a["size"] for a in json.loads(r.stdout)["assets"]}


def missing(tiles, assets) -> list[str]:
    return [t for t in tiles if gen_manifest.ETH_FILE.format(t=t) not in (assets or {})]


def download(tile: str, folder: str, opener=urllib.request.urlopen) -> str:
    """the tile from libdrive into `folder`; raises, leaving no file, when the body is not a whole TIFF"""
    req = urllib.request.Request(gen_manifest.ETH_URL.format(t=tile), headers={"User-Agent": "mappacker-eth-mirror"})
    path = os.path.join(folder, gen_manifest.ETH_FILE.format(t=tile))
    with opener(req, timeout=120) as resp, open(path, "wb") as f:
        want = int(resp.headers.get("Content-Length") or -1)
        while chunk := resp.read(1 << 20):
            f.write(chunk)
    with open(path, "rb") as f:
        head = f.read(4)
    got = os.path.getsize(path)
    if head not in TIFF or got != want:
        os.remove(path)
        raise RuntimeError(f"{got} bytes (Content-Length {want}), {'a TIFF' if head in TIFF else 'not a TIFF'}")
    return path


def sync(dry_run=False, run=gh, fetch=download) -> int:
    tiles, assets = manifest_tiles(), release_assets(run)
    todo = missing(tiles, assets)
    print(f"{len(tiles)} tiles in the manifests, {len(tiles) - len(todo)} mirrored, {len(todo)} to mirror")
    if dry_run or not todo:
        print("\n".join(todo))
        return 0
    if assets is None:
        r = run("release", "create", TAG, "-R", REPO, "--latest=false", "--title", "ETH canopy height 2020 tiles",
                "--notes", NOTES)
        if r.returncode:
            print(f"FAILED gh release create {TAG}: {r.stderr.strip()[:300]}")
            return 1
    failed = []
    for t in todo:
        with tempfile.TemporaryDirectory() as d:
            try:
                path = fetch(t, d)
            except (OSError, RuntimeError) as err:
                failed.append(f"{t}: {err}")
                continue
            r = run("release", "upload", TAG, path, "-R", REPO)
            if r.returncode:
                failed.append(f"{t}: gh release upload: {r.stderr.strip()[:300]}")
                continue
            print(f"mirrored {t} ({os.path.getsize(path) / 1e6:.0f} MB)", flush=True)
    for f in failed:
        print(f"FAILED {f}")
    return 1 if failed else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("command", choices=["check", "sync"])
    ap.add_argument("--dry-run", action="store_true", help="sync: list what it would mirror")
    a = ap.parse_args(argv)
    if a.command == "sync":
        return sync(a.dry_run)
    todo = missing(manifest_tiles(), release_assets())
    print("every manifest tile is mirrored" if not todo else f"not mirrored: {', '.join(todo)}")
    return 1 if todo else 0


if __name__ == "__main__":
    sys.exit(main())
