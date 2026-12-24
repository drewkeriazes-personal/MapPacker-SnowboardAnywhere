"""FEAT-874: the winter rock layer (winter_rock.py) on made-up ground: snow, rock, shade, dates, forest, the file, off."""
import json, os, sys
import numpy as np
import pytest
import tifffile
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import gen_manifest, packwriter, paths, winter_rock as wr  # noqa: E402

SNOW, ROCK = (0.8, 0.04), (0.15, 0.2)      # green and short-wave infrared reflectance


def one_date(green, swir, cos=0.7, cast=False, el=45.0):
    g = np.full((40, 40), SNOW[0], np.float32); s = np.full((40, 40), SNOW[1], np.float32)
    g[10:20, 10:20], s[10:20, 10:20] = green, swir
    c = np.full(g.shape, 0.7, np.float32); c[10:20, 10:20] = cos
    k = np.zeros(g.shape, bool); k[10:20, 10:20] = cast
    r = wr.date_rock(g, s, c, k, el, np.ones(g.shape, bool))
    return r[15, 15], r[30, 30]


def test_rock_shows_and_snow_does_not():
    rock, snow = one_date(*ROCK)
    assert rock == 1 and snow == 0


def test_fresh_snow_is_not_rock():
    assert one_date(0.8, 0.14)[0] < 0.25       # storm snow is brighter in the infrared: its snow index is about 0.7


def test_a_shaded_snow_gully_is_not_rock():
    # dark because little light reaches it, and still snow by its index
    assert one_date(0.2, 0.01)[0] == 0


def test_shade_is_unknown():
    assert np.isnan(one_date(*ROCK, cast=True)[0]) and np.isnan(one_date(*ROCK, cos=0.05)[0])


def test_light_shades_the_far_side_of_a_ridge():
    h = np.zeros((60, 60)); h[30] = 200.0       # an east-west wall; row 0 is north
    cos, cast = wr.light(h, 16.0, 180.0, 45.0)  # sun in the south: the shadow is 200 m, 12 cells, to the north
    assert cast[20, 30] and not cast[10, 30] and not cast[40, 30]
    slope = np.repeat(np.arange(60)[:, None] * -8.0, 60, 1)    # rises to the north, so it faces south
    assert wr.light(slope, 16.0, 180.0, 45.0)[0][30, 30] > 0.9 > wr.light(slope, 16.0, 0.0, 45.0)[0][30, 30]


def test_median_of_the_dates_that_saw_the_cell():
    n = np.nan
    cells = np.array([[0, 0, 0, 1], [0, 1, 1, 1], [n, n, 0.4, 0.8], [n, n, n, 1], [n, n, n, n]], np.float32)
    rock, known = wr.combine([cells[:, i:i + 1] for i in range(4)])
    assert rock[:, 0] == pytest.approx([0, 1, 0.6, 0, 0]) and known[:, 0].tolist() == [True, True, True, False, False]


def test_forest_and_valley_ground_are_left_out():
    flat = np.zeros((30, 30), np.float32)
    trees = np.ones_like(flat)
    keep = lambda h, f, b, tl: wr.ground(np.full((30, 30), float(h)), f, b, tl)[0][15, 15]  # noqa: E731
    assert keep(3000, flat, flat, 3550) == 0            # gentle, green in summer, below the treeline
    assert keep(3000, flat, flat + 1, 3550) == 1        # bare in summer too
    assert keep(3700, flat, flat, 3550) == 1            # alpine
    assert keep(3000, trees, flat + 1, 3550) == 0
    assert keep(3700, trees, flat, 3550) == 1           # WorldCover calls some cliffs forest
    assert keep(3700, trees, flat + 1, None) == 0 and keep(3700, flat, flat, None) == 0   # no treeline


def make(tmp_path, dates=("2025-03-01", "2025-03-26")):
    """a 2,560 m flat pack with a rock patch in the north-east, forest over its west half"""
    pack, raw = tmp_path / "p", tmp_path / "raw"
    (pack / "mid").mkdir(parents=True); (pack / "cover").mkdir()
    h = np.full((160, 160), 3700.0, np.float32)
    Image.fromarray(packwriter.encode_terrarium(h)).save(pack / "mid" / "0_0.png")
    cov = np.zeros((160, 160, 4), np.uint8); cov[..., 3] = 255; cov[:, :80, 0] = 255
    Image.fromarray(cov).save(pack / "cover" / "mid.png")
    meta = {"slug": "t", "attribution": ["a"], "treeline": 3950,
            "terrain": {"mid": {"res": 16.0, "tileSize": 160, "tilesX": 1, "tilesY": 1, "minX": -1280, "minY": -1280}},
            "cover": {"levels": [{"name": "mid", "res": 16.0, "minX": -1280, "minY": -1280, "w": 160, "h": 160,
                                  "file": "cover/mid.png"}]}}
    cov[..., 2] = 255; Image.fromarray(cov).save(pack / "cover" / "mid.png")
    for d in dates:
        (raw / "winter" / d).mkdir(parents=True)
        for q in ("00", "10", "01", "11"):
            a = np.zeros((3, 128, 128), np.uint16)
            a[0], a[1], a[2] = SNOW[0] * 1e4 + 1000, SNOW[1] * 1e4 + 1000, 65535
            if q[1] == "1":
                a[0, 20:60, 20:60], a[1, 20:60, 20:60] = ROCK[0] * 1e4 + 1000, ROCK[1] * 1e4 + 1000
            tifffile.imwrite(raw / "winter" / d / f"T_{q}.tif", a, photometric="minisblack")
    cfg = {"mid_ring": {"size_m": 2560}, "winter_rock": {"scenes": [
        {"date": d, "sun": [150, 45], "items": {}} for d in dates]}}
    return str(pack), str(raw), cfg, meta


def test_the_file_and_its_entry(tmp_path):
    pack, raw, cfg, meta = make(tmp_path)
    e = wr.add_to(pack, raw, cfg, meta, log=lambda s: None)
    assert e == {"res": 10.0, "minX": -1280, "minY": -1280, "w": 256, "h": 256, "file": "winter-rock.png",
                 "dates": ["2025-03-01", "2025-03-26"]} and meta["winterRock"] is e
    assert "Copernicus Sentinel data 2025" in meta["attribution"][-1]
    px = np.asarray(Image.open(os.path.join(pack, e["file"])))
    assert px[40, 168].tolist() == [255, 255, 0]        # the patch in the north-east quadrant
    assert px[40, 40].tolist() == [0, 255, 0]           # the same patch in the north-west one, under forest
    assert px[200, 168].tolist() == [0, 255, 0]


@pytest.mark.parametrize("why", ["not in the config", "one date only", "no mid cover"])
def test_without_it_nothing_changes(tmp_path, why):
    pack, raw, cfg, meta = make(tmp_path, ("2025-03-01",) if why == "one date only" else ("2025-03-01", "2025-03-26"))
    if why == "not in the config":
        del cfg["winter_rock"]
    if why == "no mid cover":
        meta["cover"]["levels"] = []
    before = json.dumps(meta)
    assert wr.add_to(pack, raw, cfg, meta, log=lambda s: None) is None
    assert json.dumps(meta) == before and not os.path.exists(os.path.join(pack, wr.FILE))


def test_only_a_config_with_scenes_fetches_them():
    with open(paths.config_path("vail"), encoding="utf-8") as f:
        cfg = json.load(f)
    items = {i["path"]: i["url"] for i in gen_manifest.manifest_items(cfg)}
    winter = {p: u for p, u in items.items() if p.startswith("winter/")}
    assert len(winter) == 24
    u = winter["winter/2025-03-01/T13SCD_10.tif"]
    assert "/384300,4364250,404300,4384250/2000x2000.tif?" in u and "assets=B03&assets=B11" in u
    del cfg["winter_rock"]
    assert {i["path"]: i["url"] for i in gen_manifest.manifest_items(cfg)} == {
        p: u for p, u in items.items() if p not in winter}
