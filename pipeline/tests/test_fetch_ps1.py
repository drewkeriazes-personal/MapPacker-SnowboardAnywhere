"""FEAT-245: fetch.ps1 downloads a manifest's nested paths to real folders, under Windows PowerShell on Drew's PC
and under pwsh on the Linux build runner (CI's pytest job), and a rerun skips what is already there. A local http
server stands in for the data hosts."""
import functools
import http.server
import json
import os
import shutil
import subprocess
import threading

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
FETCH = os.path.join(HERE, "..", "fetch.ps1")
SHELL = shutil.which("powershell") or shutil.which("pwsh")

pytestmark = pytest.mark.skipif(SHELL is None, reason="no powershell or pwsh on PATH")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture
def server(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    try:
        yield site, f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()


def fetch(raw, manifest):
    return subprocess.run([SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", FETCH, "-Slug", "t",
                           "-RawDir", str(raw), "-ManifestPath", str(manifest), "-Concurrency", "2"],
                          capture_output=True, text=True, timeout=120)


def test_fetch_writes_nested_paths_and_a_rerun_skips_them(tmp_path, server):
    site, base = server
    data = os.urandom(5000)
    (site / "file.bin").write_bytes(data)
    manifest = tmp_path / "t.json"
    manifest.write_text(json.dumps({"slug": "t", "items": [{"url": f"{base}/file.bin", "path": "sub/dir/file.bin"}]}))
    raw = tmp_path / "raw"

    p = fetch(raw, manifest)
    assert p.returncode == 0, p.stdout + p.stderr
    got = raw / "t" / "sub" / "dir" / "file.bin"
    assert got.read_bytes() == data
    assert (raw / "t" / "FETCH_COMPLETE.txt").is_file()
    assert not list((raw / "t").rglob("*.part"))
    assert not [f for f in os.listdir(raw / "t") if "\\" in f]   # no file named with a backslash (Linux)

    (site / "file.bin").unlink()      # a rerun must not ask for it again
    p = fetch(raw, manifest)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "Skipping 1 already downloaded; 0 to fetch" in p.stdout
    assert got.read_bytes() == data



class Flaky(Quiet):
    """FEAT-314: /flaky answers 503 once, then the file; /gone is a 404 every time"""
    hits = {}

    def do_GET(self):
        Flaky.hits[self.path] = Flaky.hits.get(self.path, 0) + 1
        if self.path == "/flaky" and Flaky.hits[self.path] == 1:
            self.send_response(503)
            self.send_header("Retry-After", "1")
            self.end_headers()
            return
        if self.path in ("/gone", "/gone2"):
            self.send_error(404)
            return
        if self.path == "/empty":       # FEAT-706: libdrive's old route, HTTP 200 with no body
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.path = "/file.bin"
        super().do_GET()


@pytest.fixture
def flaky(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "file.bin").write_bytes(b"x" * 100)
    Flaky.hits = {}
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Flaky, directory=str(site)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()


def run_items(tmp_path, items, monkeypatch):
    manifest = tmp_path / "t.json"
    manifest.write_text(json.dumps({"slug": "t", "items": items}))
    log = tmp_path / "inline.jsonl"
    monkeypatch.setenv("SBA_RETRY_LOG", str(log))
    p = fetch(tmp_path / "raw", manifest)
    return p, [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []


def test_a_503_is_retried_inline_and_logged(tmp_path, flaky, monkeypatch):
    p, rows = run_items(tmp_path, [{"url": f"{flaky}/flaky", "path": "a.bin"}], monkeypatch)
    assert p.returncode == 0, p.stdout + p.stderr
    assert Flaky.hits["/flaky"] == 2 and "retry a.bin (1) in" in p.stdout
    assert rows == [{"tool": "fetch", "host": "127.0.0.1", "calls": 1, "retried": 1, "recovered": 1, "failed": 0}]


def test_a_404_is_not_retried_and_exits_3(tmp_path, flaky, monkeypatch):
    p, rows = run_items(tmp_path, [{"url": f"{flaky}/gone", "path": "b.bin"}], monkeypatch)
    assert p.returncode == 3, p.stdout + p.stderr
    assert Flaky.hits["/gone"] == 1 and "a 4xx: not retried" in p.stdout
    assert rows[0]["failed"] == 1 and rows[0]["retried"] == 0


def test_a_404_moves_on_to_an_untried_mirror_at_no_cost(tmp_path, flaky, monkeypatch):
    """FEAT-706: the ETH mirror lacks a tile (a new resort's): the fetch takes it from libdrive at once"""
    p, rows = run_items(tmp_path, [{"url": f"{flaky}/gone", "path": "c.bin", "alts": [f"{flaky}/file.bin"]}],
                        monkeypatch)
    assert p.returncode == 0, p.stdout + p.stderr
    assert (tmp_path / "raw" / "t" / "c.bin").read_bytes() == b"x" * 100
    assert Flaky.hits == {"/gone": 1, "/file.bin": 1} and "retry" not in p.stdout
    assert rows[0]["retried"] == 0 and rows[0]["failed"] == 0


def test_a_404_on_every_mirror_tries_each_once_and_exits_3(tmp_path, flaky, monkeypatch):
    p, rows = run_items(tmp_path, [{"url": f"{flaky}/gone", "path": "d.bin", "alts": [f"{flaky}/gone2"]}],
                        monkeypatch)
    assert p.returncode == 3, p.stdout + p.stderr
    assert Flaky.hits == {"/gone": 1, "/gone2": 1} and "a 4xx: not retried" in p.stdout
    assert rows[0]["failed"] == 1


def test_an_empty_200_rotates_to_the_mirror(tmp_path, flaky, monkeypatch):
    """the `HTTP 200, empty` of run 49147449268: a bad body, retried on the next mirror"""
    p, _ = run_items(tmp_path, [{"url": f"{flaky}/empty", "path": "e.bin", "alts": [f"{flaky}/file.bin"]}],
                     monkeypatch)
    assert p.returncode == 0, p.stdout + p.stderr
    assert Flaky.hits == {"/empty": 1, "/file.bin": 1}


# ---------------------------------------------------------------- FEAT-350: a mirror that keeps failing goes last


class Second(Quiet):
    """a second mirror host (127.0.0.2): the file every time, its hits counted"""
    hits = 0

    def do_GET(self):
        Second.hits += 1
        self.path = "/file.bin"
        super().do_GET()


@pytest.fixture
def second(tmp_path, flaky):
    site = tmp_path / "site"           # the flaky fixture's folder, with its file.bin
    Second.hits = 0
    httpd = http.server.ThreadingHTTPServer(("127.0.0.2", 0), functools.partial(Second, directory=str(site)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.2:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()


@pytest.mark.parametrize("tuning", [None, "missing", "not json", {"127.0.0.2": {"demote": True}}])
def test_without_a_demotion_of_the_first_mirror_the_manifest_order_holds(tmp_path, flaky, second, monkeypatch, tuning):
    if tuning is None:
        monkeypatch.delenv("SBA_HOST_TUNING", raising=False)
    else:
        path = tmp_path / "host-tuning.json"
        if tuning != "missing":
            path.write_text(tuning if isinstance(tuning, str) else json.dumps(tuning))
        monkeypatch.setenv("SBA_HOST_TUNING", str(path))
    p, rows = run_items(tmp_path, [{"url": f"{flaky}/flaky", "path": "f.bin", "alts": [f"{second}/x"]}], monkeypatch)
    assert p.returncode == 0, p.stdout + p.stderr
    # the 503 rotates to the second host, which answers
    assert Flaky.hits == {"/flaky": 1} and Second.hits == 1
    assert {"tool": "mirror", "host": "127.0.0.1", "tries": 1, "failed": 1} in rows
    assert {"tool": "mirror", "host": "127.0.0.2", "tries": 1, "failed": 0} in rows


def test_a_demoted_first_mirror_is_tried_after_the_others(tmp_path, flaky, second, monkeypatch):
    """the FOSSGIS server refusing the runner for 3 runs: the next build asks the other instance first, and the
    item's tally stays on its manifest url's host (fell_back and the fetch index name that one)"""
    tune = tmp_path / "host-tuning.json"
    tune.write_text(json.dumps({"127.0.0.1": {"demote": True}, "other.org": {"timeout": 90, "tries": 4}}))
    monkeypatch.setenv("SBA_HOST_TUNING", str(tune))
    p, rows = run_items(tmp_path, [{"url": f"{flaky}/flaky", "path": "g.bin", "alts": [f"{second}/x"]},
                                   {"url": f"{flaky}/file.bin", "path": "h.bin"}], monkeypatch)
    assert p.returncode == 0, p.stdout + p.stderr
    assert (tmp_path / "raw" / "t" / "g.bin").read_bytes() == b"x" * 100
    assert Second.hits == 1 and "/flaky" not in Flaky.hits and Flaky.hits == {"/file.bin": 1}   # no alts: as before
    assert {"tool": "fetch", "host": "127.0.0.1", "calls": 2, "retried": 0, "recovered": 0, "failed": 0} in rows
    assert [r for r in rows if r["tool"] == "mirror"] == [{"tool": "mirror", "host": "127.0.0.2", "tries": 1,
                                                          "failed": 0}]
