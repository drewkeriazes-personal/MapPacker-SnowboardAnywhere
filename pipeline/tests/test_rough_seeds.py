"""FEAT-606: the tree line seeds read the rough traffic (traffic.Rough, the riders with no tree lines) on the tree line
test pack with a mask and a lift. Seeds thin out where the run is quiet and keep where it is busy; a run the riders
never pass, a pack with no mask or nothing to ride, seed as before; the rough pass never reads the pack's own tree
lines, writes nothing, and leaves every byte but treeLines.json as it was. With SBA_SYNTH_PACK set to a built synthetic
pack (CI's synth-pack job), the same byte check runs on it."""
import hashlib, json, os, sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import tree_lines  # noqa: E402
from pack_geom import run_line  # noqa: E402
from packwriter import write_mask_set  # noqa: E402
from traffic import Rough  # noqa: E402
from test_tree_lines import B, ground, make_pack, run_down  # noqa: E402

RUN_X = -100.0
quiet = lambda *a, **k: None


def lift():
    return {"name": "Lift", "type": "chair_lift", "capacity": 2400,
            "stations": [[RUN_X - 60, y, float(ground(RUN_X - 60, y))] for y in (-560.0, 570.0)]}


def rough_pack(d, mask=True, lifts=True):
    """the tree line pack, open 14 m either side of the run (canopy elsewhere), a lift up beside it, and a file in
    each folder stages 9b to 11 write, so the byte check has them to compare"""
    d, _ = make_pack(d, [run_down()])
    meta = json.load(open(os.path.join(d, "meta.json")))
    if mask:
        xs = np.arange(B["minX"], B["maxX"], 2.0) + 1
        ys = np.arange(B["maxY"], B["minY"], -2.0) - 1
        X, _ = np.meshgrid(xs, ys)
        rgba = np.zeros(X.shape + (4,), np.uint8)
        rgba[..., 3] = np.where(np.abs(X - RUN_X) <= 14, 0, 255)
        meta["mask"] = write_mask_set(d, rgba, 2.0, B["minX"], B["minY"])
    for sub in ("stands", "cover", "farTrees"):
        os.makedirs(os.path.join(d, sub), exist_ok=True)
        open(os.path.join(d, sub, "0_0.bin"), "wb").write(sub.encode() * 10)
    open(os.path.join(d, "canopy.png"), "wb").write(b"canopy")
    json.dump(meta, open(os.path.join(d, "meta.json"), "w"))
    features = {"runs": [run_down()], "lifts": [lift()] if lifts else []}
    json.dump(features, open(os.path.join(d, "features.json"), "w"))
    return d, meta, features


def hashes(d):
    out = {}
    for root, _, files in os.walk(d):
        for f in files:
            p = os.path.join(root, f)
            out[os.path.relpath(p, d)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out


class Stub:
    """a rough traffic of `f(x, y)` everywhere"""
    def __init__(self, f):
        self.f = f

    def at(self, x, y):
        return self.f(np.asarray(x), np.asarray(y)).astype(np.float32)


def seeds_with(d, meta, features, rough):
    pl = tree_lines.Planner(d, meta, features, log=quiet, rough=rough)
    r = features["runs"][0]
    return pl.seeds(0, r, *run_line(r))


def test_rough_rides_beside_the_run_and_off_the_grid_reads_nothing(tmp_path):
    d, meta, features = rough_pack(str(tmp_path / "p"))
    rough = Rough.ride(d, meta, features, log=quiet)
    assert rough is not None
    assert rough.at([RUN_X], [300.0])[0] > 0.2           # riders come down the run
    assert rough.at([RUN_X + 300], [300.0])[0] == 0       # nobody in the trees far off it
    assert rough.at([B["maxX"] + 50, -1e6], [0.0, 0.0]).tolist() == [0, 0]   # off the grid: 0, no index error


def test_rough_never_reads_the_packs_tree_lines(tmp_path):
    d, meta, features = rough_pack(str(tmp_path / "p"))
    a = Rough.ride(d, meta, features, log=quiet).density
    tree_lines.build_tree_lines(d, meta, features, log=quiet)   # a pack with lines, as a rebuild meets it
    meta["treeLines"] = {"file": tree_lines.FILE}
    assert np.array_equal(Rough.ride(d, meta, features, log=quiet).density, a)


def test_no_mask_or_nothing_to_ride_no_rough(tmp_path):
    d, meta, features = rough_pack(str(tmp_path / "p"), mask=False)
    assert Rough.ride(d, meta, features, log=quiet) is None
    d, meta, features = rough_pack(str(tmp_path / "q"))
    assert Rough.ride(d, meta, {"runs": [], "lifts": [lift()]}, log=quiet) is None


def test_seeds_keep_to_the_busy_stretch(tmp_path):
    d, meta, features = rough_pack(str(tmp_path / "p"))
    plain = seeds_with(d, meta, features, None)
    busy = seeds_with(d, meta, features, Stub(lambda x, y: (y > 200).astype(float)))
    up = lambda sd: sum(1 for s in sd if s[1] > 200 and s[2] == 0) / sum(1 for s in sd if s[2] == 0)
    assert up(busy) > up(plain) + 0.1
    assert sum(1 for s in busy if s[1] <= 200 and s[2] == 0) > 0   # the quiet stretch keeps a few (SEED_FLOOR)


def test_a_run_nobody_passes_and_no_rough_seed_as_before(tmp_path):
    d, meta, features = rough_pack(str(tmp_path / "p"))
    plain = seeds_with(d, meta, features, None)
    assert seeds_with(d, meta, features, Stub(lambda x, y: 0 * x)) == plain


def test_tree_run_entrances_are_never_thinned(tmp_path):
    d, meta, features = rough_pack(str(tmp_path / "p"))
    sd = seeds_with(d, meta, features, Stub(lambda x, y: (y < -400).astype(float)))   # busy only far below the top
    assert sum(1 for s in sd if s[2] == tree_lines.ENTRY_OPEN) == tree_lines.ENTRY_LINES


def test_same_lines_every_build_with_the_rough_pass(tmp_path):
    d, meta, features = rough_pack(str(tmp_path / "p"))
    tree_lines.main([d])
    a = open(os.path.join(d, tree_lines.FILE), "rb").read()
    tree_lines.main([d])
    assert open(os.path.join(d, tree_lines.FILE), "rb").read() == a


def check_only_tree_lines_change(d, meta, features):
    before = hashes(d)
    before.pop(tree_lines.FILE, None)
    assert tree_lines.build_tree_lines(d, meta, features, log=quiet)
    after = hashes(d)
    assert after.pop(tree_lines.FILE)
    assert after == before


def test_the_rough_pass_changes_no_byte_but_the_tree_lines(tmp_path):
    check_only_tree_lines_change(*rough_pack(str(tmp_path / "p")))


@pytest.mark.skipif(not os.environ.get("SBA_SYNTH_PACK"), reason="SBA_SYNTH_PACK: a built synthetic pack (CI's synth-pack job)")
def test_synth_pack_changes_no_byte_but_the_tree_lines():
    d = os.environ["SBA_SYNTH_PACK"]
    meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
    features = json.load(open(os.path.join(d, "features.json"), encoding="utf-8"))
    assert Rough.ride(d, meta, features, log=quiet) is not None   # synth's seeds do read the rough traffic
    check_only_tree_lines_change(d, meta, features)
