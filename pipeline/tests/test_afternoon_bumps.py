"""FEAT-843: where a groomed run would bump up by the afternoon (afternoon_bumps.py), on test_traffic's small pack (a
slope falling south at 22 degrees, a groomer, a cat track across the top, an ungroomed chute, a lift up the west side)."""
import json, os, shutil, sys
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import afternoon_bumps as A  # noqa: E402
import pack_content  # noqa: E402
import pack_lint  # noqa: E402
import test_traffic as TT  # noqa: E402
import traffic as T  # noqa: E402
from pack_report import grid_top, read_mask  # noqa: E402
from test_traffic import GROOMER_X, OFF_X, TRACK_Y, line, make_pack, runs  # noqa: E402

quiet = lambda *a: None
load = lambda d, f="meta.json": json.load(open(os.path.join(d, f), encoding="utf-8"))
files = lambda d: {f: open(os.path.join(d, A.KIND, f), "rb").read() for f in sorted(os.listdir(os.path.join(d, A.KIND)))}


def made(d, rs=None):
    """a pack with its traffic and the layer: (dir, meta, field)"""
    make_pack(d, rs)
    meta, features = load(d), load(d, "features.json")
    meta["traffic"], F, _ = T.build_traffic(d, meta, features, log=quiet, riders=True)
    A.build(d, meta, features["lifts"], F, log=quiet)
    json.dump(meta, open(os.path.join(d, "meta.json"), "w"))
    return d, meta, F


@pytest.fixture(scope="module")
def pack(tmp_path_factory):
    return made(str(tmp_path_factory.mktemp("bumps") / "p"))


def reader(d, meta):
    """the layer's value at a pack point, as a game reads it: from meta's corner, tile size and resolution"""
    m = meta[A.KIND]
    a = read_mask(d, m, A.KIND)[..., 0] / 255
    return lambda x, y: float(a[int((grid_top(m) - y) / m["res"]), int((x - m["minX"]) / m["res"])])


def rules(rs, lifts=()):
    """the strength at (x, y) with every cell groomed and as busy as it gets: what the runs, the pitch and the lifts allow"""
    def on(tmp_path):
        d = make_pack(str(tmp_path / "r"), rs)
        F = T.Field(d, load(d), load(d, "features.json"), tree_lines=False)
        full = np.ones((F.g.H, F.g.W), np.float32)
        s = A.strength(F, full, full, list(lifts))
        return lambda x, y: float(s[int((F.g.yT - y) / T.RES), int((x - F.g.x0) / T.RES)])
    return on


def groomer(**kw):
    return {**runs()[0], **kw}


def test_a_busy_steep_groomer_bumps_up_with_its_traffic(pack):
    d, meta, F = pack
    at = reader(d, meta)
    density = T.decode(T.read_traffic(d, meta)[0])[2]
    busy = lambda x, y: float(density[int((F.g.yT - y) / T.RES), int((x - F.g.x0) / T.RES)])
    mid, edge = (GROOMER_X, 0), (GROOMER_X + 12, 0)
    assert busy(*mid) > busy(*edge)
    assert at(*mid) > 0.2 and at(*mid) > at(*edge)
    assert at(OFF_X, 100) == 0 and busy(OFF_X, 100) > 0          # ungroomed: the mogul set's
    assert at(50, TRACK_Y) == 0 and busy(50, TRACK_Y) > 0        # the cat track


def test_tiles_on_the_masks_corner_and_in_the_lint(pack, tmp_path):
    d, meta, _ = pack
    m = meta[A.KIND]
    assert (m["res"], m["tileSize"], m["minX"], m["minY"]) == (4.0, 512, meta["mask"]["minX"], meta["mask"]["minY"])
    a = read_mask(d, m, A.KIND)[..., 0]
    assert a.any() and not a[:-300].any() and not a[:, 200:].any()   # 0 in the padding past the bounds
    assert len(files(d)) == m["tilesX"] * m["tilesY"]
    e = shutil.copytree(d, str(tmp_path / "short"))
    os.remove(os.path.join(e, A.KIND, "0_0.png"))
    assert [p for p in pack_lint.lint(e) if A.KIND in p] and not [p for p in pack_lint.lint(d) if A.KIND in p]


def test_the_same_pack_gives_the_same_layer_and_so_does_the_command(pack, tmp_path):
    d, meta, _ = pack
    e = shutil.copytree(d, str(tmp_path / "again"))
    shutil.rmtree(os.path.join(e, A.KIND))
    A.main([e])
    assert files(e) == files(d) and load(e)[A.KIND] == meta[A.KIND]


def test_none_under_15_degrees(tmp_path, monkeypatch):
    # 22 degrees above y = 0, 14 below it
    monkeypatch.setattr(TT, "ground", lambda x, y: 3000 + np.where(np.asarray(y, np.float64) > 0, 0.4, 0.25) * y + 0 * np.asarray(x))
    at = rules([groomer(points=[[p[0], p[1], float(TT.ground(*p[:2]))] for p in groomer()["points"]])])(tmp_path)
    assert at(GROOMER_X, 200) > 0.9
    assert all(at(GROOMER_X, y) == 0 for y in range(-500, -40, 20))


@pytest.mark.parametrize("change", [{"difficulty": "easy"}, {"difficulty": "novice"}, {"difficulty": None},
                                    {"name": "Riva Catwalk"}, {"name": "Golden Peak Terrain Park"}])
def test_none_on_greens_roads_and_parks_by_name(tmp_path, change):
    assert rules([groomer()])(tmp_path)(GROOMER_X, 0) > 0.9
    assert rules([groomer(**change)])(tmp_path)(GROOMER_X, 0) == 0


@pytest.mark.parametrize("kind", [{"difficulty": "easy"}, {"pisteType": "snow_park"}, {"pisteType": "nordic"}])
def test_a_smooth_run_across_a_groomer_keeps_its_own_strip(tmp_path, kind):
    across = {"name": "Across", "difficulty": "intermediate", "groomed": True, "gladed": False, "area": False, **kind,
              "points": line([(GROOMER_X - 60, 4), (GROOMER_X + 60, -4)])}
    at = rules([groomer(), across])(tmp_path)
    assert at(GROOMER_X, 0) == 0 and at(GROOMER_X, 60) > 0.9
    # another piste type keeps its whole corridor, not only its middle
    assert (at(GROOMER_X, 14) == 0) == ("pisteType" in kind)


def test_a_green_beside_a_groomer_keeps_its_middle(tmp_path):
    green = groomer(name="Green", difficulty="easy", points=line([(GROOMER_X + 5, 500), (GROOMER_X + 5, -500)]))
    at = rules([groomer(), green])(tmp_path)
    assert at(GROOMER_X, 0) == 0                # on the blue's own line, but inside the green's 7 m
    assert at(GROOMER_X - 18, 0) > 0.5


def test_a_cat_track_by_its_line_whatever_its_name_and_none_off_the_runs(tmp_path):
    at = rules([groomer(), {**runs()[1], "name": "Long Way", "difficulty": "intermediate"}])(tmp_path)
    assert at(50, TRACK_Y) == 0 and at(GROOMER_X + 150, 0) == 0


def test_an_area_park_is_smooth_all_over_and_a_ski_tour_takes_no_strip(tmp_path):
    x = GROOMER_X
    ring = {"name": "Yard", "difficulty": "intermediate", "groomed": True, "gladed": False, "area": True,
            "pisteType": "snow_park", "points": line([(x - 40, 60), (x + 40, 60), (x + 40, -60), (x - 40, -60), (x - 40, 60)])}
    at = rules([groomer(), ring])(tmp_path)
    assert at(x, 0) == at(x, 50) == at(x, -50) == 0 and at(x, 120) > 0.9
    assert rules([groomer(), groomer(name="Skin track", pisteType="skitour")])(tmp_path)(x, 0) > 0.9


def test_none_in_a_lift_queue(tmp_path):
    lift = {"stations": line([(GROOMER_X, -300), (GROOMER_X, 500)])}
    at = rules([groomer()], [lift])(tmp_path)
    assert at(GROOMER_X, -300) == at(GROOMER_X, -280) == 0 and at(GROOMER_X, -200) > 0.9


def test_a_park_laid_out_on_an_ordinary_run_is_cleared_once(pack, tmp_path):
    """3 Kings: the park is known only from the resort's layout, after the build; the content stage clears it"""
    d = shutil.copytree(pack[0], str(tmp_path / "packs" / "t"))
    before = reader(d, load(d))
    folder = tmp_path / "resorts" / "t"
    folder.mkdir(parents=True)
    json.dump({"season": "2026-27", "sources": ["test"], "parks": [{"name": "Kings", "osm": 1, "size": "small", "lines": []}],
               "pipes": []}, open(folder / "parks.json", "w"))
    pack_content.apply(d, resorts=str(tmp_path / "resorts"), log=quiet)
    after, once = reader(d, load(d)), files(d)
    assert before(GROOMER_X, 0) > 0.2 and after(GROOMER_X, 0) == 0
    pack_content.apply(d, resorts=str(tmp_path / "resorts"), log=quiet)
    assert files(d) == once


def test_clear_parks_fades_and_takes_pipes_and_packs_without_the_layer(pack, tmp_path):
    d = shutil.copytree(pack[0], str(tmp_path / "p"))
    meta = load(d)
    before = reader(d, meta)
    A.clear_parks(d, meta, {"parks": [], "pipes": [{"line": [[GROOMER_X, 100], [GROOMER_X, 40]]}]})
    after = reader(d, meta)
    assert after(GROOMER_X, 70) == 0 and after(GROOMER_X, 0) == before(GROOMER_X, 0) > 0.2
    A.clear_parks(d, {}, {"parks": [], "pipes": []})
    A.clear_parks(d, meta, None)


def test_nothing_to_bump_leaves_no_layer(pack, tmp_path):
    """no riders, no traffic, or a resort of greens: no key, and an older build's tiles go"""
    for case in ("riders", "traffic", "greens"):
        d = shutil.copytree(pack[0], str(tmp_path / case))
        meta, features = load(d), load(d, "features.json")
        if case == "greens":
            features["runs"] = [{**r, "difficulty": "easy"} for r in features["runs"]]
        F = None if case == "riders" else T.Field(d, meta, features, tree_lines=False)
        if case == "traffic":
            del meta["traffic"]
        A.build(d, meta, features["lifts"], F, log=quiet)
        assert A.KIND not in meta and not os.path.exists(os.path.join(d, A.KIND)), case
