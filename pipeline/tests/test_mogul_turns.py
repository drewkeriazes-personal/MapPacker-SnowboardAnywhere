"""FEAT-687: the mogul strength from the traffic riders' turns (mogul_turns.py), on test_traffic's small pack (a slope
falling south, a groomer, a cat track across the top, an ungroomed chute, a lift up the west side). Recording the
riders leaves the traffic map as it was; the chute bumps, the cat track and the lift's queue stay smooth, a groomer's
own term holds inside its width and gives way past it; the same pack gives the same field. FEAT-842: a bowl drawn as an
area has lines and lanes, and a chute and its runout stay smooth."""
import json, os, sys
from types import SimpleNamespace
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import bowl_riders  # noqa: E402
import mogul_turns as M  # noqa: E402
import traffic  # noqa: E402
from moguls import FIELD_FADE, FIELD_SPILL, run_turn_term  # noqa: E402
from test_traffic import GROOMER_X, OFF_X, TRACK_Y, lifts, line, make_pack, runs  # noqa: E402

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
    ax, ay, w = M.lay_turns(F, paths)
    assert w.min() == 1.0   # nobody told to let it run
    same = np.diff(paths[:, 0]) == 0   # consecutive steps of one rider
    length = np.hypot(np.diff(paths[:, 1]), np.diff(paths[:, 2]))[same].sum()
    per_m = len(ax) / length
    assert 1 / M.LAM_MAX - 0.01 < per_m < 1 / M.LAM_MIN + 0.01
    ax2, ay2, _ = M.lay_turns(F, paths)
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


# BUG-240: an ungroomed bowl drawn as an OSM area polygon, between the groomer and the chute, with no line through it
# (the cat track crosses its top); and a second one round the lift's bottom station
BOWL = (0.0, 150.0, 560.0, -300.0)   # x0, x1, y top, y bottom
QUEUE = (-230.0, -170.0, -480.0, -590.0)


def area(box, name="Bowl", difficulty="expert", **kw):
    x0, x1, yt, yb = box
    ring = [(x0, yt), (x1, yt), (x1, yb), (x0, yb), (x0, yt)]
    return {"name": name, "difficulty": difficulty, "groomed": False, "gladed": False, "area": True, "osmId": 9,
            "points": line(ring), **kw}


@pytest.fixture(scope="module")
def bowl(tmp_path_factory):
    """the same pack with the two area runs added: (dir, meta, features, (entry, field, paths))"""
    rs = runs() + [area(BOWL), area(QUEUE, name="Queue")]
    d = make_pack(str(tmp_path_factory.mktemp("bowl") / "a"), rs=rs)
    meta = json.load(open(os.path.join(d, "meta.json")))
    features = json.load(open(os.path.join(d, "features.json")))
    return d, meta, features, traffic.build_traffic(d, meta, features, log=lambda *a: None, riders=True)


def box_cells(F, box, inset=0.0):
    x0, x1, yt, yb = box
    r0, c0 = at(F, x0 + inset, yt - inset)
    r1, c1 = at(F, x1 - inset, yb + inset)
    return slice(max(r0, 0), r1), slice(max(c0, 0), c1)


def test_area_runs_leave_the_traffic_map_and_its_riders(pack, bowl):
    """traffic.run_samples skips area runs, so the riders and the map are the same with them"""
    (_, _, _, (entry, F, paths)), (d, _, _, (entry2, F2, paths2)) = pack, bowl
    assert entry == entry2 and tiles(pack[0]) == tiles(d) and np.array_equal(paths, paths2)


def test_an_ungroomed_area_bowl_with_no_line_bumps(pack, bowl):
    """the riders hardly cross the bowl, so it was nearly flat (BUG-240); ridden by its own riders it has strong lines
    and smooth lanes, not one even fill (FEAT-842), small at the drop-in; away from the areas nothing changes"""
    _, _, features, (_, F, paths) = bowl
    plain = strength(pack[3][1], pack[3][2], [1.0, 1.0, 1.0])
    m = strength(F, paths, [1.0, 1.0, 1.0, 1.0, 1.0])
    core = box_cells(F, BOWL, inset=40.0)
    lo, hi = np.percentile(m[core], [10, 90])
    assert plain[core].mean() < 0.15 and m[core].mean() > 0.25
    assert hi > 0.6 and hi > 1.5 * lo and m[core].min() < 0.15   # (an even 150 m plane: real bowls spread more)
    rows, cols = core
    assert m[rows.start - 15:rows.start, cols].mean() < 0.6 * m[rows.start + 60:rows.stop, cols].mean()   # 10 to 40 m in
    assert np.all(m >= plain)   # cells the riders already bump never fall
    far = np.ones(m.shape, bool)
    for b in (BOWL, QUEUE):
        far[box_cells(F, (b[0] - 48, b[1] + 48, b[2] + 48, b[3] - 48))] = False
    assert np.array_equal(m[far], plain[far])


def test_an_area_with_no_term_changes_nothing(pack, bowl):
    """a groomed blue, a green, a park or an unknown difficulty drawn as an area keeps the open snow's field"""
    _, _, _, (_, F, paths) = bowl
    plain = strength(pack[3][1], pack[3][2], [1.0, 1.0, 1.0])
    assert np.array_equal(strength(F, paths, [1.0, 1.0, 1.0, 0.0, 0.0]), plain)


def test_an_area_keeps_its_cat_track_queue_and_ground_smooth(bowl):
    _, _, _, (_, F, paths) = bowl
    terms = [1.0, 1.0, 1.0, 1.0, 1.0]
    m = strength(F, paths, terms)
    assert m[at(F, 75.0, TRACK_Y)] == 0.0   # the cat track through the bowl's top
    bottom = min(lifts()[0]["stations"], key=lambda s: s[2])
    assert m[at(F, bottom[0], bottom[1] + 5)] == 0.0   # the lift's queue inside the second area
    ground = np.ones_like(m)
    ground[:, : at(F, 75.0, 0)[1]] = 0.0   # the bowl's west half under trees or on corduroy
    half = strength(F, paths, terms, ground)
    rows = box_cells(F, BOWL, inset=40.0)[0]
    assert half[rows, at(F, 40.0, 0)[1]].max() == 0.0 and half[rows, at(F, 110.0, 0)[1]].mean() > 0.3


def test_area_term_grid_takes_the_larger_term_and_skips_non_areas(bowl):
    _, _, features, (_, F, _) = bowl
    rs = list(F.runs)
    try:
        F.runs = rs + [area((50.0, 300.0, 0.0, -100.0), name="Wider"), area((-600.0, -500.0, 900.0, 800.0)),
                       area(BOWL, pisteType="nordic"), {**area(BOWL), "points": area(BOWL)["points"][:3]}]
        g = M.area_term_grid(F, [0.0, 0.0, 0.0, 0.9, 0.0, 0.5, 1.0, 1.0, 1.0])
    finally:
        F.runs = rs
    inside = lambda x, y: g[int((F.g.yT - y) / traffic.RES), int((x - F.g.x0) / traffic.RES)]
    assert inside(100.0, -50.0) == pytest.approx(0.9)   # the bowl over the wider, lower area
    assert inside(250.0, -50.0) == pytest.approx(0.5)
    assert inside(100.0, 100.0) == pytest.approx(0.9)   # the nordic area and the three-point ring are left out
    assert inside(-300.0, 0.0) == 0.0


def test_a_bowl_is_its_own(bowl):
    """another bowl elsewhere changes nothing in this one, and a bowl drawn as two areas that touch is one face"""
    _, _, _, (_, F, paths) = bowl
    core = box_cells(F, BOWL)
    alone = strength(F, paths, [1.0, 1.0, 1.0, 1.0, 0.0])
    assert np.array_equal(alone[core], strength(F, paths, [1.0] * 5)[core])
    x0, x1, yt, yb = BOWL
    rs = F.runs
    try:
        F.runs = rs[:3] + [area((x0, x1, yt, 100.0)), area((x0, x1, 100.0, yb))]
        assert np.array_equal(alone[core], strength(F, paths, [1.0] * 5)[core])
    finally:
        F.runs = rs


def test_a_bowl_under_trees_has_no_bumps(bowl):
    _, _, _, (_, F, paths) = bowl
    m = strength(F, paths, [1.0] * 5)
    ground = np.ones_like(m)
    ground[box_cells(F, BOWL, inset=-8.0)] = 0.0
    t = strength(F, paths, [1.0] * 5, ground)
    assert np.isfinite(t).all() and t[box_cells(F, BOWL)].max() == 0.0


N = 100   # cells of traffic.RES


def field(z, **kw):
    """a stand-in for traffic.Field over an N x N cell height grid, its fall line due south"""
    size = N * traffic.RES
    g = traffic.Grid({"mask": {"minX": 0, "minY": 0}, "bounds": {"maxX": size, "maxY": size}})
    fall = np.stack([np.zeros(N * N), -np.ones(N * N)])
    return SimpleNamespace(**{**dict(g=g, z=np.asarray(z, np.float64).ravel(), S=None, runs=[], tops=[], fall=fall), **kw})


def plane(deg):
    return np.repeat(-np.arange(N)[:, None] * traffic.RES * np.tan(np.radians(deg)), N, 1)


def test_where_a_rider_lets_it_run():
    rock = np.zeros((N, N), np.float32)
    rock[:, 40:48] = rock[:, 52:60] = 1.0   # a 16 m strip between two rock bands, open snow outside
    s = M.straight_ground(field(plane(34)), rock)
    assert s[50, 48:52].min() > 0.99 and s[50, 10:36].max() == 0.0
    assert M.straight_ground(field(plane(34))).max() == 0.0          # no rock given
    assert M.straight_ground(field(plane(25)), rock).max() == 0.0    # too gentle for a chute
    assert M.straight_ground(field(plane(45)))[5:-5].min() > 0.99    # too steep for bumps, however wide
    d = np.abs(np.arange(N) - 50.0) * traffic.RES   # a run named a chute, no rock beside it
    named = field(plane(34), S={"run": np.array([0])}, near=np.zeros(N * N, int), near_d=np.tile(d, N), runs=[run(name="Zoot Chute")])
    s = M.straight_ground(named)
    assert s[50, 50] > 0.99 and s[50, 60] == 0.0
    named.runs = [run(name="Chuter's Way")]
    assert M.straight_ground(named).max() == 0.0


def test_a_chute_runs_out_and_the_turns_come_back():
    F = field(plane(25))
    n = N - 2
    y = F.g.yT - 2.0 - np.arange(n) * traffic.STEP
    path = np.stack([np.zeros(n), np.full(n, 200.0), y, np.zeros(n), -np.ones(n)], 1)
    chute = np.zeros((N, N), np.float32)
    chute[20:40] = 1.0
    _, ay, w = M.lay_turns(F, path, chute)
    down = F.g.yT - ay
    near = lambda a, b: w[(down > a) & (down < b)]
    assert near(0, 78).min() == 1.0            # above it
    assert near(120, 160).max() < 0.05         # in it
    assert near(162, 180).max() < 0.4          # its runout
    assert np.all(np.diff(near(162, 350)) >= 0) and 0.5 < near(210, 240).mean() < 0.9
    assert near(370, 400).min() == 1.0         # the speed is gone


def test_only_where_riders_run_straight_changes(pack, monkeypatch):
    _, _, features, (_, F, paths) = pack
    terms = [1.0] * len(features["runs"])
    before = strength(F, paths, terms)
    straight = np.zeros((F.g.H, F.g.W), np.float32)
    r0, r1 = (int((F.g.yT - y) / traffic.RES) for y in (100.0, 0.0))
    straight[r0:r1, int((OFF_X - 60 - F.g.x0) / traffic.RES):] = 1.0
    monkeypatch.setattr(M, "straight_ground", lambda *a: straight)
    after = strength(F, paths, terms)
    c = slice(at(F, OFF_X - 20, 0)[1], at(F, OFF_X + 20, 0)[1])
    row = lambda y: at(F, OFF_X, y)[0]
    assert before[row(60):row(5), c].mean() > 0.3 and after[row(60):row(5), c].max() < 0.05
    assert after[row(-10):row(-30), c].mean() < 0.5 * before[row(-10):row(-30), c].mean()   # the runout
    assert np.array_equal(after[:row(140)], before[:row(140)])   # above it
    west = slice(0, at(F, 50.0, 0)[1])
    assert np.array_equal(after[:, west], before[:, west])       # and beside it, the reference count too


def test_wind_takes_a_bare_top_but_not_one_in_the_trees():
    r = np.hypot(*np.meshgrid(np.arange(N) - 50, np.arange(N) - 50)) * traffic.RES
    F = field(40 * np.exp(-(r / 60) ** 2))
    bare = bowl_riders.wind_tops(F, np.zeros((N, N), np.float32))
    assert bare[50, 50] < 0.3 and bare[50, 5] == 1.0
    trees = np.zeros((N, N), np.float32)
    trees[60:] = 1.0
    assert bowl_riders.wind_tops(F, trees)[50, 50] == 1.0
    assert bowl_riders.wind_tops(F, None).min() == 1.0


def test_a_face_nobody_can_ride_and_a_pit():
    face = np.zeros((N, N), bool)
    face[20:60, 20:60] = True
    none = np.zeros((N, N))
    F = field(plane(25))
    ridden = bowl_riders.ride_face(F, face, none, bowl_riders.entries(F))
    r, c = F.g.cell(ridden[:, 1], ridden[:, 2])
    assert face[r, c].all()   # every rider stays in the face
    assert bowl_riders.ride_face(field(none, fall=np.zeros((2, N * N))), face, none, bowl_riders.entries(F)) is None   # flat
    everywhere = np.ones((N, N), bool)   # past the bounds on every side: no top edge
    assert bowl_riders.ride_face(F, everywhere, none, bowl_riders.entries(F)) is None
    y, x = np.mgrid[:N, :N]
    pit = np.stack([(40.5 - x).ravel(), (y - 40.5).ravel()]) / 5.0   # everything falls to one point, nowhere flat
    steps = np.bincount(bowl_riders.ride_face(field(none, fall=pit), face, none, bowl_riders.entries(F))[:, 0].astype(int))
    assert steps.max() == bowl_riders.MAX_STEPS   # circling there, and stopped
