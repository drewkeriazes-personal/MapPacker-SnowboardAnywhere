"""pipeline/retry.py (FEAT-314): the inline retry rules the probe and the fetch share."""
import json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import retry  # noqa: E402


def test_only_no_answer_408_429_5xx_and_listed_one_offs_are_transient():
    for code in (0, 200, 408, 429, 500, 502, 503, 504):
        assert retry.transient(code, "x.org"), code
    for code in (400, 401, 403, 404, 410):
        assert not retry.transient(code, "x.org"), code
    assert retry.transient(400, "elevation.nationalmap.gov") and not retry.transient(404, "elevation.nationalmap.gov")


def test_status_reads_both_of_ghs_forms():
    assert retry.status("HTTP 502: Bad Gateway (https://api.github.com/x)") == 502
    assert retry.status("gh: Not Found (HTTP 404)") == 404
    assert retry.status("stream error: INTERNAL_ERROR") == 0 and retry.status(None) == 0


def test_waits_grow_respect_retry_after_and_are_capped():
    mid = lambda: 0.5                     # no jitter
    assert [retry.wait("probe", k, rand=mid) for k in (1, 2, 3)] == [10, 30, 30]
    assert retry.wait("probe", 1, retry_after=60, rand=mid) == 60
    assert retry.wait("probe", 1, retry_after=9999, rand=mid) == retry.RULES["max_retry_after_s"]
    assert 8 <= retry.wait("probe", 1, rand=lambda: 0.0) < 10 < retry.wait("probe", 1, rand=lambda: 1.0) <= 12
    assert retry.worst_wait("fetch") == sum(retry.RULES["fetch"]["waits_s"]) * 1.2
    assert "probe 3 tries per host" in retry.caps_md()


def test_the_tally_logs_one_line_per_host(tmp_path, monkeypatch):
    t = retry.Tally()
    t.add("a.org", 1, True)
    t.add("a.org", 2, True)
    t.add("a.org", 3, False)
    t.add("b.org", 1, True)
    log = tmp_path / "x.jsonl"
    t.save("probe", str(log))
    rows = [json.loads(l) for l in log.read_text().splitlines()]
    assert rows[0] == {"tool": "probe", "host": "a.org", "calls": 3, "retried": 2, "recovered": 1, "failed": 1}
    monkeypatch.delenv("SBA_RETRY_LOG", raising=False)
    t.save("probe")                       # no log asked for: nothing written, no error


def test_fetch_ps1_reads_the_same_rules():
    """retry.json's keys fetch.ps1 reads by name"""
    with open(os.path.join(os.path.dirname(__file__), "..", "fetch.ps1"), encoding="utf-8") as f:
        ps = f.read()
    for key in ("transient_status", "one_off_4xx", "max_retry_after_s", "jitter", "fetch.tries", "fetch.waits_s"):
        assert "$rules." + key in ps, key
        node = retry.RULES
        for part in key.split("."):
            node = node[part]


def test_mirror_order_puts_demoted_hosts_last_and_keeps_each_groups_order(tmp_path, monkeypatch):
    """FEAT-350 (fetch.ps1 orders the same way)"""
    urls = ["https://a.org/x", "https://b.org/x", "https://c.org/x"]
    assert retry.mirror_order(urls, {"a.org"}) == ["https://b.org/x", "https://c.org/x", "https://a.org/x"]
    assert retry.mirror_order(urls, {"a.org", "b.org", "c.org"}) == urls      # every one demoted: as listed
    assert retry.mirror_order(urls, set()) == urls
    t = tmp_path / "host-tuning.json"
    t.write_text(json.dumps({"a.org": {"demote": True}, "b.org": {"timeout": 90, "tries": 4}, "c.org": "x"}))
    assert retry.demoted(str(t)) == {"a.org"}
    monkeypatch.setenv("SBA_HOST_TUNING", str(t))
    assert retry.demoted() == {"a.org"}
    t.write_text("not json")
    assert retry.demoted(str(t)) == set() and retry.demoted(str(tmp_path / "missing.json")) == set()
    monkeypatch.delenv("SBA_HOST_TUNING")
    assert retry.demoted() == set()


def test_log_mirror_writes_one_try_and_nothing_without_a_log(tmp_path, monkeypatch):
    monkeypatch.delenv("SBA_RETRY_LOG", raising=False)
    retry.log_mirror("a.org", False)                       # nowhere to write: nothing, no error
    log = tmp_path / "inline.jsonl"
    retry.log_mirror("a.org", False, str(log))
    retry.log_mirror("a.org", True, str(log))
    assert [json.loads(ln) for ln in log.read_text().splitlines()] == [
        {"tool": "mirror", "host": "a.org", "tries": 1, "failed": 1},
        {"tool": "mirror", "host": "a.org", "tries": 1, "failed": 0}]
