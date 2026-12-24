#!/usr/bin/env python3
"""Generate the download manifest for a resort.

Reads resorts/<slug>/<slug>.json and writes manifests/<slug>.json, a flat
list of {url, path, method?, body?} items that fetch.ps1 downloads on the PC.

Sources:
  - USGS 3DEP ImageServer exportImage  -> 1 m DEM chunks (F32 GeoTIFF, UTM) + 10 m mid ring (the US)
  - Microsoft Planetary Computer       -> NAIP 4-band crops per quarter-quad (GeoTIFF, UTM, at most 2048 px a side), when the config has `naip`
  - the same, Sentinel-2 L2A           -> winter crops over the mid ring, when the config has `winter_rock` (FEAT-874)
  - Mapterhorn                         -> z11 Terrarium WebP tiles for the far ring; outside the US (FEAT-225,
                                          `dem.source` / `mid_ring.source` "Mapterhorn") also the resort box at
                                          `dem.zoom` and the mid ring at `mid_ring.zoom`, in place of 3DEP
  - AWS usgs-lidar-public (EPT)        -> selected LAZ nodes (pre-selected node list), when the config has `lidar`
  - Overpass                           -> OSM features (pistes, lifts, buildings, roads, natural, peaks)
  - USGS GNIS, US Census               -> place names: summits per state, towns (placenames.py, FEAT-235)
"""
import json, math, sys, os
from urllib.parse import urlencode, quote
from pyproj import Transformer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

# Bump when the manifest gains or changes a layer, so raw data fetched from an older manifest is known to lack it
# (DATA-022 item 3: Breckenridge was fetched before land cover existed). Written into every manifest.
# 2: names/ (FEAT-235: GNIS for every state the far ring touches, Census towns)
# 3: NAIP from Planetary Computer's /item/bbox/ route (BUG-169: /item/crop/ answers 404 since 2026-11)
# 4: the ETH canopy tiles from this repo's mirror release first, then libdrive's WebDAV file route
# 5: the Overpass mirrors are OVERPASS (VK Maps in, lz4.overpass-api.de out)
# 6: halfpipes (man_made=piste:halfpipe) in the ski query (DATA-018), so every resort's osm/ski.json is fetched again
MANIFEST_VERSION = 6
# FEAT-350: the public Overpass instances, one per operator, in the order fetch.ps1 tries them (a mirror that keeps
# failing moves to the back at fetch time: build_failures.tuning). The first is each OSM item's `url`, and an item's
# fetch-index key hashes its url (fetch_index.item_key), so changing it fetches every resort's OSM again.
# overpass-api.de is FOSSGIS's two servers (lz4 and z) behind one name; overpass.kumi.systems is another name for the
# private.coffee server, so it is not listed. VK Maps: "Feel free to use our services in any project" (OSM wiki,
# Overpass API > Public Overpass API instances).
OVERPASS = ("https://overpass-api.de/api/interpreter",
            "https://maps.vk.com/osm/tools/overpass/api/interpreter",
            "https://overpass.private.coffee/api/interpreter")
MAPTERHORN_URL = "https://tiles.mapterhorn.com/{z}/{x}/{y}.webp"
# BUG-169: Planetary Computer's NAIP route, and the most pixels it sends per side. The old /item/crop/ route capped
# each side at 2048 on its own (Breckenridge's 1799 x 2691 m crop came back 1799 x 2048); /item/bbox/ sends the size
# asked for, so the manifest asks for at most this much to keep the downloads (and naip_calib's input) as they were.
NAIP_BBOX_URL = "https://planetarycomputer.microsoft.com/api/data/v1/item/bbox/"
NAIP_MAX_SIDE_PX = 2048
# FEAT-706: the ETH canopy height tiles (CC BY 4.0, Lang et al. 2023), named by their south-west corner. The share
# link's old route (index.php/s/<token>/download?path=...&files=...) now redirects to a WebDAV zip route that drops the
# folder and answers HTTP 200 with no body; the WebDAV file route serves the tile itself. The mirror is a release
# on this repo that tools/ci/eth_mirror.py fills; fetch.ps1 moves on to libdrive when it lacks a tile.
ETH_FILE = "ETH_GlobalCanopyHeight_10m_2020_{t}_Map.tif"
ETH_URL = "https://libdrive.ethz.ch/public.php/dav/files/cO8or7iOe5dT2Rt/3deg_cogs/" + ETH_FILE
ETH_MIRROR_TAG = "data/eth-canopy-2020"
ETH_MIRROR_URL = (f"https://github.com/drewkeriazes-personal/MapPacker-SnowboardAnywhere/releases/download/"
                  f"{ETH_MIRROR_TAG}/" + ETH_FILE)


def naip_url(bbox, w, h, item, crs, max_size=4000):
    """the URL of one NAIP request: the 4 bands (plus the mask the route adds) of `item` over the `crs` box `bbox`,
    at most NAIP_MAX_SIDE_PX per side. tools/ci/probe_hosts.py probes with the same URL."""
    bx0, by0, bx1, by1 = bbox
    q = urlencode({"collection": "naip", "item": item, "assets": "image", "asset_bidx": "image|1,2,3,4",
                   "coord_crs": crs, "dst_crs": crs, "resampling": "average", "max_size": str(max_size)})
    return (f"{NAIP_BBOX_URL}{bx0},{by0},{bx1},{by1}/"
            f"{min(w, NAIP_MAX_SIDE_PX)}x{min(h, NAIP_MAX_SIDE_PX)}.tif?{q}")


def sentinel_url(bbox, px, item, crs):
    """the URL of one Sentinel-2 L2A crop: green (10 m) and short-wave infrared (20 m) as uint16, plus the mask band"""
    q = urlencode([("collection", "sentinel-2-l2a"), ("item", item), ("assets", "B03"), ("assets", "B11"),
                   ("coord_crs", crs), ("dst_crs", crs), ("resampling", "bilinear"), ("max_size", str(px))])
    return f"{NAIP_BBOX_URL}{','.join(map(str, bbox))}/{px}x{px}.tif?{q}"


def lonlat_to_tile(lon, lat, z):
    """fractional web mercator tile coordinates at zoom z"""
    n = 2 ** z
    xt = (lon + 180) / 360 * n
    yt = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return xt, yt


def mapterhorn_tiles(to_ll, box, z, margin_px=2):
    """(x, y) of every Mapterhorn tile at zoom z under a UTM box (corners and edge midpoints), with `margin_px`
    tile pixels to spare on every side so a bilinear sample at the edge has its neighbours"""
    x0, y0, x1, y1 = box
    pts = [to_ll.transform(x, y) for x in (x0, (x0 + x1) / 2, x1) for y in (y0, (y0 + y1) / 2, y1)]
    t = [lonlat_to_tile(lo, la, z) for lo, la in pts]
    m = margin_px / 512
    tx0, tx1 = min(p[0] for p in t) - m, max(p[0] for p in t) + m
    ty0, ty1 = min(p[1] for p in t) - m, max(p[1] for p in t) + m
    return [(tx, ty) for ty in range(int(math.floor(ty0)), int(math.floor(ty1)) + 1)
            for tx in range(int(math.floor(tx0)), int(math.floor(tx1)) + 1)]


def manifest_items(cfg, resorts_dir=None):
    """The download list for one resort config: [{url, path, method?, body?, meta?}]. EPT node lists (the config's
    `nodes_file` names) are read from `resorts_dir`, by default the config's own folder, resorts/<slug>/."""
    resorts_dir = resorts_dir or paths.resort_dir(cfg["slug"])
    crs = cfg["crs"]
    to_utm = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    to_ll = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)

    items = []
    def add(url, path, **kw):
        items.append({"url": url, "path": path.replace("\\", "/"), **kw})

    # ---------------------------------------------------------------- 1 m DEM chunks
    x0, y0, x1, y1 = cfg["utm_bbox"]
    EXPORT = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?"
    epsg = crs.split(":")[1]
    def export_url(bx0, by0, bx1, by1, w, h):
        return EXPORT + urlencode({
            "bbox": f"{bx0},{by0},{bx1},{by1}", "bboxSR": epsg, "imageSR": epsg,
            "size": f"{w},{h}", "format": "tiff", "pixelType": "F32", "noData": "-9999",
            "interpolation": "RSP_BilinearInterpolation", "f": "image"})

    def mapterhorn(box, z, what):
        for tx, ty in mapterhorn_tiles(to_ll, box, z):
            add(MAPTERHORN_URL.format(z=z, x=tx, y=ty), f"mapterhorn/{z}/{tx}_{ty}.webp",
                meta={"z": z, "x": tx, "y": ty, "for": what})

    if cfg["dem"].get("source") == "Mapterhorn":
        # FEAT-225: no 3DEP here; the resort box from Mapterhorn's tiles at the plan's zoom (build_pack.py stage 1)
        mapterhorn(cfg["utm_bbox"], cfg["dem"]["zoom"], "fine")
    else:
        res = cfg["dem"]["res_m"]; chunk = cfg["dem"]["chunk_px"]
        nx = math.ceil((x1 - x0) / (chunk * res)); ny = math.ceil((y1 - y0) / (chunk * res))
        for j in range(ny):
            for i in range(nx):
                bx0 = x0 + i * chunk * res; by0 = y0 + j * chunk * res
                bx1 = min(bx0 + chunk * res, x1); by1 = min(by0 + chunk * res, y1)
                w = int(round((bx1 - bx0) / res)); h = int(round((by1 - by0) / res))
                add(export_url(bx0, by0, bx1, by1, w, h), f"dem1m/dem_{i}_{j}.tif",
                    meta={"bbox": [bx0, by0, bx1, by1], "size": [w, h], "res": res})

    # ---------------------------------------------------------------- 10 m mid ring
    ox, oy = cfg["origin"]; S = cfg["mid_ring"]["size_m"]; r = cfg["mid_ring"]["res_m"]
    mx0, my0 = ox - S / 2, oy - S / 2; mx1, my1 = ox + S / 2, oy + S / 2
    if cfg["mid_ring"].get("source") == "Mapterhorn":
        mapterhorn([mx0, my0, mx1, my1], cfg["mid_ring"]["zoom"], "mid")
    else:
        # Split into 2x2 chunks: the ImageServer returns HTTP 500 for single exports much above ~1500 px of
        # full-resolution data. Processing mosaics dem10m/mid_{i}_{j}.tif back together (rasterio.merge).
        half = S / 2
        for j in range(2):
            for i in range(2):
                bx0 = mx0 + i * half; by0 = my0 + j * half; bx1 = bx0 + half; by1 = by0 + half
                n = int(half / r)
                add(export_url(bx0, by0, bx1, by1, n, n), f"dem10m/mid_{i}_{j}.tif",
                    meta={"bbox": [bx0, by0, bx1, by1], "size": [n, n], "res": r})

    # ---------------------------------------------------------------- NAIP crops
    # FEAT-225: no `naip` (outside the US): the masks come from WorldCover, fetched with the land cover below
    naip = cfg.get("naip") or {"res_m": 1, "max_px": 4000, "item_bboxes_ll": {}}
    nres = naip["res_m"]; maxpx = naip["max_px"]
    for item, (ilon0, ilat0, ilon1, ilat1) in naip["item_bboxes_ll"].items():
        # item footprint in UTM (inner box to avoid nodata edges)
        cs = [to_utm.transform(lo, la) for lo, la in [(ilon0, ilat0), (ilon1, ilat0), (ilon1, ilat1), (ilon0, ilat1)]]
        xs = [c[0] for c in cs]; ys = [c[1] for c in cs]
        ix0 = max(sorted(xs)[1], x0); ix1 = min(sorted(xs)[2], x1)
        iy0 = max(sorted(ys)[1], y0); iy1 = min(sorted(ys)[2], y1)
        if ix1 - ix0 < 50 or iy1 - iy0 < 50:
            continue
        # snap to the 1 m grid
        ix0 = math.floor(ix0); iy0 = math.floor(iy0); ix1 = math.ceil(ix1); iy1 = math.ceil(iy1)
        cx = math.ceil((ix1 - ix0) / (maxpx * nres)); cy = math.ceil((iy1 - iy0) / (maxpx * nres))
        for j in range(cy):
            for i in range(cx):
                bx0 = ix0 + i * maxpx * nres; by0 = iy0 + j * maxpx * nres
                bx1 = min(bx0 + maxpx * nres, ix1); by1 = min(by0 + maxpx * nres, iy1)
                w = int(round((bx1 - bx0) / nres)); h = int(round((by1 - by0) / nres))
                # `meta` keeps the box's full 1 m size: build_pack.py resamples each crop onto the box at 2 m
                add(naip_url((bx0, by0, bx1, by1), w, h, item, crs, maxpx), f"naip1m/{item}_{i}_{j}.tif",
                    meta={"bbox": [bx0, by0, bx1, by1], "size": [w, h], "res": nres, "item": item})

    # ---------------------------------------------------------------- winter photos (FEAT-874, optional)
    # Sentinel-2 green and short-wave infrared over the quadrants of the mid ring each item covers; winter_rock.py
    for sc in (cfg.get("winter_rock") or {}).get("scenes", []):
        for item, quads in sc["items"].items():
            for q in quads:
                half = S // 2
                bx0, by0 = ox - half + int(q[0]) * half, oy - half + int(q[1]) * half
                add(sentinel_url((bx0, by0, bx0 + half, by0 + half), half // 10, item, crs),
                    f"winter/{sc['date']}/{item.split('_')[4]}_{q}.tif")

    # ---------------------------------------------------------------- Mapterhorn far ring
    z = cfg["far_ring"]["mapterhorn_zoom"]; F = cfg["far_ring"]["size_m"]
    fl = [to_ll.transform(ox - F / 2, oy - F / 2), to_ll.transform(ox + F / 2, oy + F / 2)]
    tx0, ty1 = lonlat_to_tile(fl[0][0], fl[0][1], z); tx1, ty0 = lonlat_to_tile(fl[1][0], fl[1][1], z)
    for ty in range(int(math.floor(ty0)), int(math.floor(ty1)) + 1):
        for tx in range(int(math.floor(tx0)), int(math.floor(tx1)) + 1):
            add(f"https://tiles.mapterhorn.com/{z}/{tx}/{ty}.webp", f"mapterhorn/{z}/{tx}_{ty}.webp")

    # ---------------------------------------------------------------- Lidar EPT nodes
    # The main source goes to ept/, each of cfg["lidar"]["extra"] (a second dataset over the part the first one
    # misses, e.g. Big Sky's east strip) to ept/<dataset>/: node keys repeat between datasets. No `lidar` (FEAT-225
    # Silver and Bronze): the trees are stands from the ETH canopy height, fetched with the land cover below.
    lidar = cfg.get("lidar")
    for k_src, src in enumerate([lidar] + list(lidar.get("extra", [])) if lidar else []):
        ept = src["ept"]; sub = "ept" if k_src == 0 else f"ept/{src['dataset']}"
        add(ept + "ept.json", f"{sub}/ept.json")
        nodes = open(os.path.join(resorts_dir, src["nodes_file"])).read().split()
        for k in nodes:
            add(f"{ept}ept-data/{k}.laz", f"{sub}/{k}.laz")
    # BUG-081: the far tree ring's nodes (ept_select.py, lidar.far) to ept_far/, read by far_trees.py
    far = (lidar or {}).get("far")
    if far and os.path.exists(os.path.join(resorts_dir, far["nodes_file"])):
        for k in open(os.path.join(resorts_dir, far["nodes_file"])).read().split():
            add(f"{lidar['ept']}ept-data/{k}.laz", f"ept_far/{k}.laz")

    # ---------------------------------------------------------------- Overpass
    lon0, lat0, lon1, lat1 = cfg["lonlat_bbox"]
    pad = 0.015  # ~1.3 km
    bb = f"{lat0 - pad},{lon0 - pad},{lat1 + pad},{lon1 + pad}"
    def ov(q): return "[out:json][timeout:180][maxsize:536870912];" + q + "out geom;"
    queries = {
        "ski": ov(f'(way["piste:type"]({bb});relation["piste:type"]({bb});way["aerialway"]({bb});node["aerialway"]({bb});way["landuse"="winter_sports"]({bb});way["man_made"="piste:halfpipe"]({bb}););'),
        "built": ov(f'(way["building"]({bb});relation["building"]({bb});way["highway"]({bb});way["man_made"]({bb});node["man_made"]({bb});way["amenity"]({bb});node["amenity"]({bb});node["tourism"]({bb});way["tourism"]({bb});way["parking"]({bb});way["amenity"="parking"]({bb}););'),
        "natural": ov(f'(way["natural"]({bb});relation["natural"]({bb});way["landuse"]({bb});relation["landuse"]({bb});way["waterway"]({bb});relation["waterway"]({bb});node["natural"="peak"]({bb});node["natural"="saddle"]({bb}););'),
    }
    # peaks over a wide area for the horizon
    far = [to_ll.transform(ox - F / 2, oy - F / 2), to_ll.transform(ox + F / 2, oy + F / 2)]
    fbb = f"{far[0][1]},{far[0][0]},{far[1][1]},{far[1][0]}"
    # Two light queries instead of one heavy one: the far box is ~200 km across and the combined
    # peaks+places scan was timing out (502/504) on every Overpass host.
    queries["peaks_far"] = "[out:json][timeout:300][maxsize:536870912];" + f'node["natural"="peak"]["ele"]({fbb});' + "out;"
    # places_far (towns for horizon labels) dropped: it queued for minutes on every host. FEAT-235's Census towns
    # (names/, below) replace it.
    # DATA-019: downhill pistes of every resort in view (Beaver Creek, Copper, Breckenridge, ...), burned into the
    # far land cover as cleared strips. One box cfg["landcover"]["pistes_km"] wide, geometry out.
    lc = cfg.get("landcover", {})
    pk = lc.get("pistes_km", 140) * 500.0
    wide = [to_ll.transform(ox - pk, oy - pk), to_ll.transform(ox + pk, oy + pk)]
    wbb = f"{wide[0][1]},{wide[0][0]},{wide[1][1]},{wide[1][0]}"
    if lc.get("enabled", True):     # FEAT-268: only the far land cover reads it (build_resort.check_raw agrees)
        queries["pistes_wide"] = ov(f'(way["piste:type"="downhill"]({wbb});relation["piste:type"="downhill"]({wbb}););')
    for name, q in queries.items():
        # GET rather than POST: .NET's POST sends "Expect: 100-continue", which Overpass rejects
        enc = quote(q, safe="")
        first, *rest = (base + "?data=" + enc for base in OVERPASS)
        add(first, f"osm/{name}.json", alts=rest)

    # ---------------------------------------------------------------- place names (FEAT-235)
    # GNIS domestic names for each state the far ring touches (summits), the Census Gazetteer and population
    # estimates (towns): plain files on S3 and www2.census.gov. None outside the US.
    # FEAT-268: not for a relocate source (source_only): the pack's names are its own surroundings'
    import placenames
    for it in ([] if cfg.get("source_only") else placenames.manifest_items(cfg)):
        add(it["url"], it["path"])

    # ---------------------------------------------------------------- land cover for the far terrain (DATA-019)
    # ESA WorldCover 2021 v200 (10 m classes, AWS open data) and the ETH Global Sentinel-2 canopy height 2020
    # (10 m, ETH_MIRROR_URL then ETH_URL), whole 3 x 3 degree COG tiles (80 to 290 MB each) over the far ring, named
    # by their south-west corner. cover.py reads only the windows it needs.
    WC = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{t}_Map.tif"
    if lc.get("enabled", True):
        cs = [to_ll.transform(ox + sx * F / 2, oy + sy * F / 2) for sx in (-1, 1) for sy in (-1, 1)]
        lo0, lo1 = min(c[0] for c in cs), max(c[0] for c in cs); la0, la1 = min(c[1] for c in cs), max(c[1] for c in cs)
        for la in range(int(math.floor(la0 / 3) * 3), int(math.floor(la1 / 3) * 3) + 1, 3):
            for lo in range(int(math.floor(lo0 / 3) * 3), int(math.floor(lo1 / 3) * 3) + 1, 3):
                t = f"{'N' if la >= 0 else 'S'}{abs(la):02d}{'E' if lo >= 0 else 'W'}{abs(lo):03d}"
                ll = {"sw": [lo, la], "deg": 3}
                add(WC.format(t=t), f"landcover/worldcover/{t}.tif", meta=ll)
                add(ETH_MIRROR_URL.format(t=t), f"landcover/eth_canopy/{t}.tif", meta=ll, alts=[ETH_URL.format(t=t)])
    return items


def main(argv):
    if not argv:
        sys.exit("usage: python pipeline/gen_manifest.py <slug>  (reads resorts/<slug>/<slug>.json)")
    slug = argv[0]
    cfg = json.load(open(paths.config_path(slug), encoding="utf-8"))
    items = manifest_items(cfg)
    os.makedirs(paths.MANIFESTS, exist_ok=True)
    out = os.path.join(paths.MANIFESTS, f"{slug}.json")
    json.dump({"slug": slug, "manifestVersion": MANIFEST_VERSION, "items": items}, open(out, "w"))
    from collections import Counter
    c = Counter(i["path"].split("/")[0] for i in items)
    print(f"wrote {out}: {len(items)} items", dict(c))


if __name__ == "__main__":
    main(sys.argv[1:])
