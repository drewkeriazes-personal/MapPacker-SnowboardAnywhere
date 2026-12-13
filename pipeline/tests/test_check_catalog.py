"""FEAT-265: check_catalog.py checks every catalog entry against the repo and the release listing, read only."""
import copy
import hashlib
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import check_catalog as cc  # noqa: E402
from publish_pack import asset_url, catalog_entry  # noqa: E402

REPO = "o/r"
ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
SHA = hashlib.sha256(b"abc").hexdigest()


def entry(slug, version=2, fmt=1, status="playable", report=None):
    return {"slug": slug, "name": slug.title(), "region": "", "country": "US", "lonlat": [0, 0], "tier": "gold",
            "status": status, "report": report,
            "pack": {"version": version, "formatVersion": fmt, "build": "b", "built": "2026-12-12", "pipeline": "abc",
                     "bytes": 3, "sha256": SHA, "url": asset_url(slug, version, REPO)}}


@pytest.fixture
def repo(tmp_path):
    """a repo with resorts/demo/, its report, a source_only folder and an unpublished one"""
    for slug, cfg in (("demo", {}), ("source", {"source_only": True}), ("lonely", {})):
        (tmp_path / "resorts" / slug).mkdir(parents=True)
        (tmp_path / "resorts" / slug / f"{slug}.json").write_text(json.dumps(cfg))
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "demo.md").write_text("report")
    return str(tmp_path)


def catalog():
    return {"formatVersion": 1, "resorts": [entry("demo", report="reports/demo.md")],
            "test": [entry("synth", version=5, status="test")]}


def release(slug, version, size=3, digest=f"sha256:{SHA}", draft=False, name=None):
    asset = {"name": name or f"{slug}.zip", "size": size}
    if digest:
        asset["digest"] = digest
    return {"tag_name": f"{slug}/v{version}", "draft": draft, "assets": [asset]}


RELEASES = [release("demo", 1), release("demo", 2), release("synth", 5)]


def run_check(cat, repo_dir, releases=RELEASES, **kw):
    return cc.check(cat, repo_dir, REPO, lambda: copy.deepcopy(releases), **kw)


def test_a_good_catalog_passes_and_lists_only_real_orphans(repo):
    problems, orphans = run_check(catalog(), repo, RELEASES + [release("gone", 1), release("gone", 3),
                                                              {"tag_name": "raw/demo", "draft": False, "assets": []}])
    assert problems == []
    assert orphans == ["releases gone v1, v3: no catalog entry", "resorts/lonely/: no catalog entry"]


def test_the_repos_own_catalog_passes_the_schema():
    with open(os.path.join(ROOT, "catalog.json"), encoding="utf-8") as f:
        cat = json.load(f)
    assert cc.schema_problems(cat, ROOT, cc.RESORTS_REPO) == []


def test_required_keys_are_the_ones_publish_pack_writes():
    e = catalog_entry({"slug": "x", "name": "X"}, {}, version=1, size=1, sha256=SHA, pipeline="p", tier="gold",
                      status="preview", report=None)
    assert set(e) == set(cc.ENTRY_KEYS) and set(e["pack"]) == set(cc.PACK_KEYS)


def test_edited_sha256_fails_with_slug_and_field(repo):
    cat = catalog()
    cat["resorts"][0]["pack"]["sha256"] = "1" * 64
    problems, _ = run_check(cat, repo)
    assert problems == [f"demo: pack.sha256: the catalog says {'1' * 64}, the asset is sha256:{SHA}"]


def test_edited_url_fails_with_slug_and_field(repo):
    cat = catalog()
    cat["resorts"][0]["pack"]["url"] = "https://evil.invalid/demo.zip"
    problems, _ = run_check(cat, repo)
    assert len(problems) == 1 and problems[0].startswith("demo: pack.url: the catalog says https://evil.invalid")


def test_bytes_against_the_asset_size(repo):
    problems, _ = run_check(catalog(), repo, [release("demo", 2, size=4), release("synth", 5)])
    assert problems == ["demo: pack.bytes: the catalog says 3, the asset is 4"]


def test_an_asset_without_a_digest_is_left_to_deep(repo):
    assert run_check(catalog(), repo, [release("demo", 2, digest=None), release("synth", 5)])[0] == []


def test_a_release_without_the_zip(repo):
    problems, _ = run_check(catalog(), repo, [release("demo", 2, name="other.zip"), release("synth", 5)])
    assert problems == ["demo: release: demo/v2 has no demo.zip"]


def test_a_missing_or_draft_release(repo):
    problems, _ = run_check(catalog(), repo, [release("demo", 2, draft=True)])
    assert problems == ["demo: release: demo/v2 is missing or still a draft",
                        "synth (test, format 1): release: synth/v5 is missing or still a draft"]


def test_wait_drafts_relists_until_published(repo):
    listings = [[release("demo", 2, draft=True), release("synth", 5)], RELEASES]
    now, slept = [0.0], []

    def sleep(s):
        slept.append(s)
        now[0] += s
    problems, _ = cc.check(catalog(), repo, REPO, lambda: listings.pop(0), wait_min=20, clock=lambda: now[0],
                           sleep=sleep)
    assert problems == [] and slept == [60]


def test_wait_drafts_gives_up_at_the_deadline_and_never_waits_on_a_real_problem(repo):
    now, calls = [0.0], []

    def listing():
        calls.append(1)
        return [release("synth", 5)]

    def sleep(s):
        now[0] += s
    problems, _ = cc.check(catalog(), repo, REPO, listing, wait_min=2, clock=lambda: now[0], sleep=sleep)
    assert problems == ["demo: release: demo/v2 is missing or still a draft"] and len(calls) == 3
    calls.clear()
    cc.check(catalog(), repo, REPO, lambda: calls.append(1) or [release("synth", 5, size=9)], wait_min=20,
             clock=lambda: now[0], sleep=sleep)
    assert len(calls) == 1


@pytest.mark.parametrize("field, value, want", [
    ("version", True, "version True is not a positive integer"),
    ("version", "2", "version '2' is not a positive integer"),
    ("formatVersion", 1.0, "pack.formatVersion: 1.0 is not an integer"),
    ("formatVersion", True, "pack.formatVersion: True is not an integer"),     # JSON true is an int to Python
    ("bytes", 0, "pack.bytes: 0 is not a positive integer"),
    ("sha256", "ABC", "pack.sha256: 'ABC' is not 64 lowercase hex digits"),
])
def test_pack_types(repo, field, value, want):
    cat = catalog()
    cat["resorts"][0]["pack"][field] = value
    assert f"demo: {want}" in cc.schema_problems(cat, repo, REPO)


def test_a_bad_slug_names_no_path_or_release(repo):
    cat = catalog()
    cat["resorts"][0]["slug"] = "../x"
    calls = []
    problems, _ = cc.check(cat, repo, REPO, lambda: calls.append(1) or RELEASES)
    assert problems == ["../x: slug '../x' does not match [a-z0-9][a-z0-9-]*"]
    assert cc.valid_entries(cat) == [("synth (test, format 1)", cat["test"][0])]


def test_missing_keys_status_folder_and_report(repo):
    cat = catalog()
    e = cat["resorts"][0]
    del e["tier"], e["pack"]["built"]
    e["status"] = "beta"
    cat["resorts"].append(entry("nofolder", report="reports/nofolder.md"))
    cat["test"][0]["report"] = "reports/synth.md"
    got = cc.schema_problems(cat, repo, REPO)
    assert got == ["demo: tier: missing", "demo: pack.built: missing", "demo: status: 'beta' is not playable or preview",
                   "nofolder: slug: no resorts/nofolder/nofolder.json",
                   "nofolder: report: 'reports/nofolder.md' is not a file in the repo",
                   "synth (test, format 1): report: 'reports/synth.md' on a test pack, which has none"]


def test_a_report_outside_the_repo_is_refused(repo):
    cat = catalog()
    cat["resorts"][0]["report"] = "../outside.md"
    open(os.path.join(repo, "..", "outside.md"), "w").close()
    assert cc.schema_problems(cat, repo, REPO) == ["demo: report: '../outside.md' is not a file in the repo"]


def test_duplicates(repo):
    cat = catalog()
    cat["resorts"].append(copy.deepcopy(cat["resorts"][0]))
    cat["test"].append(entry("synth", version=6, status="test"))      # same slug and format
    cat["test"].append(entry("synth", version=7, fmt=2, status="test"))  # a new format beside it: fine
    assert cc.schema_problems(cat, repo, REPO) == ["demo: slug: listed twice",
                                                   "synth (test, format 1): slug: listed twice"]


@pytest.mark.parametrize("cat, want", [
    ([], ["catalog: not a JSON object"]),
    ({"formatVersion": "1", "resorts": {}}, ["catalog: formatVersion '1' is not an integer",
                                             "catalog: resorts is not a list"]),
])
def test_a_catalog_of_the_wrong_shape(repo, cat, want):
    problems, orphans = run_check(cat, repo)
    assert problems == want
    assert cc.entries(cat) == []


def test_a_catalog_that_is_not_json(tmp_path, capsys):
    p = tmp_path / "catalog.json"
    p.write_text("{nope")
    assert cc.main(["--catalog", str(p), "--offline"]) == 1
    assert "catalog: can't read" in capsys.readouterr().out


def test_a_listing_that_fails_is_a_problem_not_a_crash(repo):
    def boom():
        raise SystemExit("gh api failed (1): HTTP 502")
    problems, orphans = cc.check(catalog(), repo, REPO, boom)
    assert problems == ["releases: could not list o/r: gh api failed (1): HTTP 502"] and orphans == []


def test_deep_downloads_and_hashes_each_zip(repo):
    def fetch(e, r, dest):
        if e["slug"] == "synth":
            raise OSError("no space")
        p = os.path.join(dest, "demo.zip")
        with open(p, "wb") as f:
            f.write(b"abd")
        fetch.dirs.append(dest)
        return p
    fetch.dirs = []
    problems, _ = run_check(catalog(), repo, deep=True, fetch=fetch)
    assert [p.split(":")[1].strip() for p in problems] == ["sha256", "download"]
    assert problems[1] == "synth (test, format 1): download: no space"
    assert not os.path.exists(fetch.dirs[0])


class FakeGh:
    def __init__(self, open_issues=(), fail=()):
        self.calls, self.open, self.fail = [], list(open_issues), fail

    def __call__(self, cmd):
        self.calls.append(cmd)
        if any(f in cmd for f in self.fail):
            raise SystemExit(f"{' '.join(cmd)} failed")
        if cmd[1:3] == ["issue", "list"]:
            return json.dumps(self.open)
        if cmd[1:3] == ["issue", "create"]:
            return "https://github.com/o/r/issues/77"
        if cmd[1] == "api" and cmd[2] == "repos/o/r/issues/77":
            return "12345"
        return ""

    def verbs(self):
        return [" ".join(c[1:3]) for c in self.calls]


def test_issue_opened_with_bug_label_and_linked_to_the_epic(monkeypatch):
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setenv("GITHUB_RUN_ID", "9")
    gh = FakeGh(open_issues=[{"number": 3, "title": "Catalog integrity check failed (old)"}])
    cc.file_issue("1 problem", False, REPO, gh)
    assert gh.verbs() == ["issue list", "issue create", "api repos/o/r/issues/77", "api -X"]
    create = gh.calls[1]
    assert create[create.index("--label") + 1] == "bug" and create[create.index("--title") + 1] == cc.TITLE
    assert "https://github.com/o/r/actions/runs/9" in create[-1] and "1 problem" in create[-1]
    assert gh.calls[3][-3:] == ["repos/o/r/issues/9/sub_issues", "-F", "sub_issue_id=12345"]


def test_an_open_issue_gets_one_comment_per_failing_run_and_a_pass_note():
    gh = FakeGh(open_issues=[{"number": 5, "title": cc.TITLE}])
    cc.file_issue("2 problems", False, REPO, gh)
    assert gh.verbs() == ["issue list", "issue comment"] and gh.calls[1][3] == "5" and "2 problems" in gh.calls[1][-1]
    gh = FakeGh(open_issues=[{"number": 5, "title": cc.TITLE}])
    cc.file_issue("ok", True, REPO, gh)
    assert gh.verbs() == ["issue list", "issue comment"] and gh.calls[1][-1].startswith("Passes again")
    gh = FakeGh()
    cc.file_issue("ok", True, REPO, gh)
    assert gh.verbs() == ["issue list"]


def test_a_failed_epic_link_only_warns(capsys):
    gh = FakeGh(fail=("repos/o/r/issues/9/sub_issues",))
    cc.file_issue("1 problem", False, REPO, gh)
    assert "::warning::could not make it a sub-issue of #9" in capsys.readouterr().out


def test_main_files_the_issue_and_fails_when_filing_fails(repo, monkeypatch, capsys):
    cat = catalog()
    cat["resorts"][0]["status"] = "beta"
    path = os.path.join(repo, "catalog.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cat, f)
    seen = []
    monkeypatch.setattr(cc, "file_issue", lambda report, ok, r: seen.append((ok, report)))
    assert cc.main(["--catalog", path, "--offline", "--issue"]) == 1
    assert seen[0][0] is False and "demo: status: 'beta'" in seen[0][1]

    def broken(*a):
        raise SystemExit("gh issue list failed")
    monkeypatch.setattr(cc, "file_issue", broken)
    cat["resorts"][0]["status"] = "playable"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cat, f)
    assert cc.main(["--catalog", path, "--offline", "--issue"]) == 1
    assert "::error::could not file the issue" in capsys.readouterr().out


def test_the_workflow_reads_only_and_runs_on_main():
    yaml = pytest.importorskip("yaml")
    with open(os.path.join(ROOT, ".github", "workflows", "catalog.yml"), encoding="utf-8") as f:
        wf = yaml.safe_load(f)
    on = wf.get("on", wf.get(True))
    assert on["push"] == {"branches": ["main"], "paths": ["catalog.json"]}
    assert "schedule" in on and "deep" in on["workflow_dispatch"]["inputs"]
    assert not {"pull_request", "pull_request_target"} & set(on)
    assert wf["permissions"] == {"contents": "read", "issues": "write"}
    steps = [s for job in wf["jobs"].values() for s in job["steps"]]
    assert all(s["with"]["ref"] == "main" for s in steps if s.get("uses", "").startswith("actions/checkout"))
    tool = next(s for s in steps if "check_catalog.py" in s.get("run", ""))
    assert "${{" not in tool["run"] and "--issue" in tool["run"]
