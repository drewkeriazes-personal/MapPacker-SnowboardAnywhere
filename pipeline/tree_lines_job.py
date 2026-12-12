"""Stage 12, the glade tree lines (tree_lines.py), in a child process, so build_pack.py runs it beside the far tree
ring, the cover and the canopy grid (FEAT-608). It reads none of their output (the fine heights, the trunks in
trees/ and the runs only), and it is Python loops under the GIL, so a thread would not overlap with them.

    with TreeLinesJob(out, meta, runs, log) as job:
        ...                          # stages 9b to 11
        entry = job.result()         # the meta entry build_tree_lines returns, or None

A plain child process, not multiprocessing: under spawn the child re-runs the parent's main file, and build_pack.py is
module-level code. The child gets a snapshot of the meta and the runs, since 9b to 11 rewrite meta.json while it runs,
writes treeLines.json as build_tree_lines does and never touches meta.json; its log is replayed through `log` at the
join. Leaving the `with` before the join (a failed stage, Ctrl-C) kills it.

python pipeline/tree_lines_job.py <pack_dir> <work_dir>   (the child: work_dir holds meta.json and features.json)
"""
import json, os, shutil, subprocess, sys, tempfile

ENTRY, LOG = "entry.json", "log.txt"


class TreeLinesJob:
    def __init__(self, pack_dir, meta, runs, log=print):
        self.log = log
        self.dir = tempfile.mkdtemp(prefix="tree_lines_")
        for name, obj in (("meta.json", meta), ("features.json", {"runs": runs})):
            with open(os.path.join(self.dir, name), "w", encoding="utf-8") as f:
                json.dump(obj, f)
        with open(os.path.join(self.dir, LOG), "w", encoding="utf-8") as out:
            # utf-8: a run name outside the Windows code page would break the child's print into a file
            self.proc = subprocess.Popen([sys.executable, os.path.abspath(__file__), pack_dir, self.dir], stdout=out,
                                         stderr=subprocess.STDOUT, env={**os.environ, "PYTHONIOENCODING": "utf-8"})

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait()
        shutil.rmtree(self.dir, ignore_errors=True)

    def result(self):
        """wait for the child, replay its log, and return its meta entry; raises when it failed"""
        code = self.proc.wait()
        with open(os.path.join(self.dir, LOG), encoding="utf-8") as f:
            for line in f:
                self.log(line.rstrip("\n"))
        if code:
            raise RuntimeError(f"tree lines failed (exit {code}); its log, above, ends with the traceback")
        with open(os.path.join(self.dir, ENTRY), encoding="utf-8") as f:
            return json.load(f)


def main(argv):
    pack_dir, work = argv
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from tree_lines import build_tree_lines
    with open(os.path.join(work, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    with open(os.path.join(work, "features.json"), encoding="utf-8") as f:
        features = json.load(f)
    entry = build_tree_lines(pack_dir, meta, features)
    with open(os.path.join(work, ENTRY), "w", encoding="utf-8") as f:
        json.dump(entry, f)


if __name__ == "__main__":
    main(sys.argv[1:])
