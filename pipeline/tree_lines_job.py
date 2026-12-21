"""Stage 12, the glade tree lines (tree_lines.py), in a child process, so build_pack.py runs it beside stages 9b to 11
(FEAT-608): it reads none of their output, and its Python loops hold the GIL, so a thread would not overlap. Not
multiprocessing: under spawn the child re-runs the parent's main file, and build_pack.py is module-level code. The
child gets a snapshot of the meta, the runs and the lifts (9b to 11 rewrite meta.json meanwhile) and never writes
meta.json; its log is replayed at the join, and leaving the `with` before the join (a failed stage, Ctrl-C) kills it.

python pipeline/tree_lines_job.py <pack_dir> <work_dir>   (the child: work_dir holds meta.json and features.json)
"""
import json, os, shutil, subprocess, sys, tempfile

from tree_lines import build_tree_lines

ENTRY, LOG = "entry.json", "log.txt"


class TreeLinesJob:
    def __init__(self, pack_dir, meta, runs, lifts, log=print):
        self.log = log
        self.dir = tempfile.mkdtemp(prefix="tree_lines_")
        # the lifts: the rough traffic the seeds read (FEAT-606) releases riders at their tops
        for name, obj in (("meta.json", meta), ("features.json", {"runs": runs, "lifts": lifts})):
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
    with open(os.path.join(work, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    with open(os.path.join(work, "features.json"), encoding="utf-8") as f:
        features = json.load(f)
    entry = build_tree_lines(pack_dir, meta, features)
    with open(os.path.join(work, ENTRY), "w", encoding="utf-8") as f:
        json.dump(entry, f)


if __name__ == "__main__":
    main(sys.argv[1:])
