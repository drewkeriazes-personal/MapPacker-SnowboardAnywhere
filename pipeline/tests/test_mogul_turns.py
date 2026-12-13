"""FEAT-687: the mogul strength from the traffic riders' turns (mogul_turns.py), on test_traffic's small pack (a slope
falling south, a groomer, a cat track across the top, an ungroomed chute, a lift up the west side). Recording the
riders leaves the traffic map as it was; the chute bumps, the cat track and the lift's queue stay smooth, a groomer's
own term holds inside its width and gives way past it; the same pack gives the same field."""
import json, os, sys
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import mogul_turns as M  # noqa: E402
import traffic  # noqa: E402
from moguls import FIELD_FADE, FIELD_SPILL, run_turn_term  # noqa: E402
from test_traffic import GROOMER_X, OFF_X, TRACK_Y, lifts, make_pack  # noqa: E402

RES = 2.0


@pytest.fixture(scope="module")
def pack(tmp_path_factory):
    """the pack ridden once, with the riders recorded: (dir, meta, features, (entry, field, paths))"""
    d = make_pack(str(tmp_path_factory.mktemp("rode") / "a"))
    meta = json.load(open(os.path.join(d, "meta.json")))
    features = json.load(open(os.path.join(d, "features.json")))
    built = traffic.build_traffic(d, meta, features, log=lambda *a: None, riders=True)
    meta["traffic"] = built[0]
    return d, meta, features, built


def strength(F, paths, terms, ground=None):
    shape = (F.g.H * 2, F.g.W * 2)
    ground = np.ones(shape, np.float32) if ground is None else ground
    return M.build_moguls(F, paths, ground, terms, lifts(), RES, log=lambda *a: None)


def tiles(d):
    t = os.path.join(d, "traffic")
    return {f: open(os.path.join(t, f), "rb").read() for f in sorted(os.listdir(t))}


def test_recording_the_riders_leaves_the_traffic_map(pack, tmp_path):
    d, meta, features, (entry, F, paths) = pack
    plain = make_pack(str(tmp_path / "plain"))
    assert traffic.build_traffic(plain, meta, features, log=lambda *a: None) == entry and tiles(plain) == tiles(d)
    assert len(paths) and np.all(np.diff(paths[:, 0]) >= 0)   # by rider, each rider's steps in order


def test_paths_are_the_traffic_riders(pack):
    """the recorded steps, deposited the way traffic.accumulate does, are the map's density"""
    d, meta, _, (_, F, paths) = pack
    g = F.g
    rr, cc = g.cell(paths[:, 1], paths[:, 2])
    assert g.inside(rr, cc).all()
    dep = (rr * g.W + cc, paths[:, 3], paths[:, 4], np.ones(len(paths), np.float32))
    rgb, _ = traffic.read_traffic(d, meta)
    density, _ = traffic.encode(*traffic.accumulate(F, dep))
    assert np.array_equal(density[..., 2], rgb[..., 2])


def test_turns_follow_the_paths_at_the_bump_spacing(pack):
    _, _, _, (_, F, paths) = pack
    ax, ay = M.lay_turns(F, paths)
    same = np.diff(paths[:, 0]) == 0   # consecutive steps of one rider
    length = np.hypot(np.diff(paths[:, 1]), np.diff(paths[:, 2]))[same].sum()
    per_m = len(ax) / length
    assert 1 / M.LAM_MAX - 0.01 < per_m < 1 / M.LAM_MIN + 0.01
    ax2, ay2 = M.lay_turns(F, paths)
    assert np.array_equal(ax, ax2) and np.array_equal(ay, ay2)


def at(F, x, y):
    return int((F.g.yT - y) / RES), int((x - F.g.x0) / RES)


def test_chute_bumps_cat_track_and_queue_stay_smooth(pack):
    _, _, features, (_, F, paths) = pack
    m = strength(F, paths, [1.0] * len(features["runs"]))
    chute = m[at(F, OFF_X - 20, 0)[0] - 50:at(F, OFF_X - 20, 0)[0] + 50, at(F, OFF_X - 20, 0)[1]:at(F, OFF_X + 20, 0)[1]]
    assert chute.mean() > 0.3
    assert m[at(F, 100.0, TRACK_Y)] == 0.0   # the cat track, whatever its run's term
    bottom = min(lifts()[0]["stations"], key=lambda s: s[2])
    assert m[at(F, bottom[0], bottom[1] + 5)] == 0.0
    assert np.array_equal(m, strength(F, paths, [1.0] * len(features["runs"])))


def test_ground_scales_the_field(pack):
    _, _, features, (_, F, paths) = pack
    terms = [1.0] * len(features["runs"])
    full = strength(F, paths, terms)
    ground = np.ones_like(full)
    ground[:, : ground.shape[1] // 2] = 0.0   # the west half is corduroy or trees
    half = strength(F, paths, terms, ground)
    assert half[:, : half.shape[1] // 2].max() == 0.0
    assert half[:, half.shape[1] // 2 + 50:].max() > 0.3


def test_a_groomer_keeps_its_strip_and_bumps_past_it(pack):
    """FEAT-149: the groomer's own term (0, a nightly groomer) holds across its ridden width and gives way to the open
    snow's over FIELD_FADE past it"""
    _, _, _, (_, F, _) = pack
    terms = [0.0, 1.0, 1.0]   # the groomer, the cat track, the chute
    keep = M.run_term_grid(F, terms)
    g = F.g
    row = int((g.yT - 0) / traffic.RES)
    k = F.near.reshape(g.H, g.W)[row, int((GROOMER_X - g.x0) / traffic.RES)]
    hw = F.S["hw"][k]
    col = lambda x: int((x - g.x0) / traffic.RES)
    assert keep[row, col(GROOMER_X)] == 0.0 and keep[row, col(GROOMER_X + hw)] == 0.0
    assert keep[row, col(GROOMER_X + hw + FIELD_SPILL + FIELD_FADE + 4)] == 1.0


def test_no_riders_no_bumps():
    ground = np.ones((10, 10), np.float32)
    assert not M.build_moguls(None, None, ground, [], [], RES, log=lambda *a: None).any()


def run(**kw):
    base = {"name": "Prima", "difficulty": "expert", "gladed": False, "area": False}
    base.update(kw)
    return base


def test_run_turn_term():
    # FEAT-149: ungroomed blues and blacks bump, blacks more; greens, roads, parks and other piste types never
    black, blue = (run_turn_term(run(difficulty=d), 0.0, False) for d in ("advanced", "intermediate"))
    assert black > blue > 0.3
    for r in (run(difficulty="easy"), run(difficulty="novice"), run(difficulty=None), run(name="Minnie's Mile Road"),
              run(name="Golden Peak Terrain Park", difficulty="intermediate"), run(pisteType="nordic")):
        assert run_turn_term(r, 0.0, False) == 0.0
    assert run_turn_term(run(name="Gorky Park", difficulty="advanced"), 0.0, False) > 0   # a run, not a park
    # a nightly groomer has none; OSM's piste:grooming=mogul has all
    assert run_turn_term(run(difficulty="advanced"), 0.9, False) == 0.0
    assert run_turn_term(run(difficulty="easy"), 0.9, True) == 1.0
    # FEAT-149: no grooming reports (Atzmannig): the blues stay smooth, the blacks keep the default
    assert run_turn_term(run(difficulty="intermediate"), None, False) == 0.0
    assert run_turn_term(run(difficulty="advanced"), None, False) > 0.5
