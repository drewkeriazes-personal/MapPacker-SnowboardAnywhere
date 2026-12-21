"""FEAT-608: stage 12 in a child process (tree_lines_job.py) gives the same tree lines and meta entry as in the build's
own process, reads its snapshot rather than the pack's meta.json (which stages 9b to 11 rewrite meanwhile) and never
writes that file, replays its log, fails the build when it fails, and is killed when the build fails first."""
import json, os, sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import tree_lines  # noqa: E402
from tree_lines_job import TreeLinesJob  # noqa: E402
from test_tree_lines import make_pack, run_down  # noqa: E402


def pack_with(tmp_path, runs):
    d, _ = make_pack(str(tmp_path / "p"), runs)
    with open(os.path.join(d, "meta.json"), encoding="utf-8") as f:
        return d, json.load(f)


def tuple_run():
    """an in-memory run as the build holds it: tuple points, which the snapshot turns into JSON lists"""
    r = run_down()
    r["points"] = [tuple(p) for p in r["points"]]
    return r


def test_same_lines_and_entry_as_in_process(tmp_path):
    d, meta = pack_with(tmp_path, [tuple_run()])
    here = tree_lines.build_tree_lines(d, meta, {"runs": [tuple_run()]}, log=lambda *a: None)
    with open(os.path.join(d, "treeLines.json"), "rb") as f:
        lines = f.read()
    os.remove(os.path.join(d, "treeLines.json"))
    with TreeLinesJob(d, meta, [tuple_run()], [], log=lambda *a: None) as job:
        assert job.result() == json.loads(json.dumps(here))
    with open(os.path.join(d, "treeLines.json"), "rb") as f:
        assert f.read() == lines


def test_reads_its_snapshot_and_leaves_meta_json_alone(tmp_path):
    d, meta = pack_with(tmp_path, [run_down()])
    mp = os.path.join(d, "meta.json")
    with TreeLinesJob(d, meta, [run_down()], [], log=lambda *a: None) as job:
        with open(mp, "w") as f:
            f.write("junk")        # as far_trees.write_ring rewrites it while the child runs
        assert job.result()["lines"] > 0
    with open(mp) as f:
        assert f.read() == "junk"


def test_no_line_runs_no_entry_and_no_file(tmp_path):
    d, meta = pack_with(tmp_path, [run_down("intermediate")])
    open(os.path.join(d, "treeLines.json"), "w").write("{}")   # a stale file from an earlier build goes
    with TreeLinesJob(d, meta, [run_down("intermediate")], [], log=lambda *a: None) as job:
        assert job.result() is None
    assert not os.path.exists(os.path.join(d, "treeLines.json"))


def test_log_is_replayed_in_utf8(tmp_path):
    r = run_down()
    r["name"] = "Glade \u65e5\u672c"          # outside cp1252, the Windows code page a child prints in by default
    d, meta = pack_with(tmp_path, [r])
    got = []
    with TreeLinesJob(d, meta, [r], [], log=got.append) as job:
        job.result()
    assert any("Glade \u65e5\u672c" in line for line in got)


def test_a_failed_child_fails_the_build_with_its_traceback(tmp_path):
    d, meta = pack_with(tmp_path, [run_down()])
    del meta["terrain"]
    got = []
    with TreeLinesJob(d, meta, [run_down()], [], log=got.append) as job:
        with pytest.raises(RuntimeError, match="tree lines failed"):
            job.result()
    assert any("KeyError" in line for line in got)


def test_a_failed_build_kills_the_child_and_clears_its_folder(tmp_path):
    d, meta = pack_with(tmp_path, [run_down()])
    with pytest.raises(ValueError):
        with TreeLinesJob(d, meta, [run_down()], [], log=lambda *a: None) as job:
            raise ValueError("stage 10 failed")
    assert job.proc.returncode not in (None, 0)   # killed, not left to finish
    assert not os.path.exists(job.dir)


def test_the_child_rides_the_rough_traffic_with_the_lifts(tmp_path):
    # FEAT-606: the seeds read the rough traffic, whose riders start at the lift tops: the child gets the lifts too
    from test_rough_seeds import rough_pack
    d, meta, features = rough_pack(str(tmp_path / "p"))
    here = tree_lines.build_tree_lines(d, meta, features, log=lambda *a: None)
    with open(os.path.join(d, "treeLines.json"), "rb") as f:
        lines = f.read()
    os.remove(os.path.join(d, "treeLines.json"))
    with TreeLinesJob(d, meta, features["runs"], features["lifts"], log=lambda *a: None) as job:
        assert job.result() == json.loads(json.dumps(here))
    with open(os.path.join(d, "treeLines.json"), "rb") as f:
        assert f.read() == lines
