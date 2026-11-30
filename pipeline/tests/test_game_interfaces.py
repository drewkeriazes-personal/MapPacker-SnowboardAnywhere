"""FEAT-428 (M-8): the names the games read from this repo, pinned (README > Interfaces the games read). The TS game's
Build it and build progress (game/tools/resort_build_routes.mjs, game/tools/build_progress.mjs) start build-pack.yml
and follow a run by its run name, job names and build step names to its publish PR; its Find a resort box reads
`resort.py search --json`. The Unity port's Build it companion (U-75) reads the same. Renaming any of these here fails
a test below; change the games first (the `game` tests check the TS game's copies against its main)."""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import publish_pack  # noqa: E402
from test_resort_search import index, run  # noqa: E402,F401  (the offline fixture index)
from test_workflows import load, triggers  # noqa: E402  (skips without pyyaml)

WORKFLOW = "build-pack.yml"
RUN_NAME = "Build pack ${{ inputs.slug || inputs.rebuild }}"        # the game: ^Build pack (<slug>)$
DISPATCH_INPUTS = ["slug", "name", "osm_id", "requested_by"]         # gh workflow run -f, from Build it
JOBS = ["queue", "probe", "build"]                                   # gh run view --json jobs: name
STAGES = ["resolve", "fetch", "build", "report", "publish"]          # the build job's step names, in order
PUBLISH_HEAD = "publish/{slug}-v{version}"                           # gh pr list --label publish: headRefName
PUBLISH_LABEL = "publish"
SEARCH_SCHEMA = os.path.join(HERE, "search.schema.json")


def build_pack():
    return load(f".github/workflows/{WORKFLOW}")


def test_the_run_name_carries_the_slug():
    assert build_pack()["run-name"] == RUN_NAME


def test_build_it_dispatches_with_inputs_the_workflow_takes():
    inputs = triggers(build_pack())["workflow_dispatch"]["inputs"]
    for name in DISPATCH_INPUTS:
        assert inputs[name]["type"] == "string", name


def test_the_job_names_the_progress_reads():
    jobs = build_pack()["jobs"]
    for job in JOBS:
        assert job in jobs and jobs[job].get("name", job) == job, f"job {job!r}: gh reports it by this name"


def test_the_build_step_names_are_the_stages_in_order():
    names = [s.get("name") for s in build_pack()["jobs"]["build"]["steps"]]
    assert [n for n in names if n in STAGES] == STAGES


def test_the_publish_pr_head_and_label():
    assert publish_pack.publish_branch("boston-mills", 3) == PUBLISH_HEAD.format(slug="boston-mills", version=3)
    with open(publish_pack.__file__, encoding="utf-8") as f:
        assert f'*[arg for label in ["{PUBLISH_LABEL}", *labels]' in f.read()


# ------------------------------------------------------------------ resort.py search --json
def problems(v, s, at="search"):
    """v against the JSON schema subset search.schema.json uses (every object additionalProperties: false)"""
    types = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool,
             "null": type(None)}
    want = s["type"] if isinstance(s["type"], list) else [s["type"]]
    if not any(isinstance(v, types[t]) and (t == "boolean" or not isinstance(v, bool)) for t in want):
        return [f"{at}: not {s['type']}"]
    out = []
    if isinstance(v, dict):
        out += [f"{at}: no {k}" for k in s.get("required", []) if k not in v]
        for k, x in v.items():
            out += problems(x, s["properties"][k], f"{at}.{k}") if k in s["properties"] else [f"{at}: {k} not in the schema"]
    elif isinstance(v, list):
        out += [p for i, x in enumerate(v) for p in problems(x, s["items"], f"{at}[{i}]")]
    elif isinstance(v, str) and "pattern" in s and not re.fullmatch(s["pattern"], v):
        out.append(f"{at}: {v!r} not {s['pattern']}")
    elif isinstance(v, int) and not isinstance(v, bool) and v < s.get("minimum", v):
        out.append(f"{at}: {v} below {s['minimum']}")
    return out


def schema():
    with open(SEARCH_SCHEMA, encoding="utf-8") as f:
        return json.load(f)


def test_search_json_follows_its_schema(index, capsys):
    (index[1] / "boston-mills").mkdir()                         # one configured, the rest not
    seen = []
    # a hit with one sold with it, a Skimap.org-only id, two of one name, and no hit (closest only)
    for q in ("boston", "beaver creek", "Pine Crest", "Bostn Mils"):
        code, out, _ = run(index, capsys, "--json", "--", q)
        assert code == 0
        r = json.loads(out)
        assert problems(r, schema()) == [], q
        seen += r["matches"]
    assert {m["configured"] for m in seen} == {True, False}
    assert any(m["sold_with"] for m in seen) and any(m["osm_id"].startswith("skimap/") for m in seen)


def test_the_schema_check_catches_a_renamed_or_retyped_field():
    m = {"openskidata_id": "a", "osm_id": "way/1", "name": "A", "region": None, "country": "US", "lat": 1.0,
         "lon": 2.0, "runs": 1, "lifts": 0, "status": "operating", "slug": "a", "configured": False, "sold_with": None}
    ok = {"query": "a", "matches": [m], "skipped": 0, "closest": []}
    assert problems(ok, schema()) == []
    renamed = {**ok, "matches": [{**{k: v for k, v in m.items() if k != "osm_id"}, "osm": "way/1"}]}
    assert problems(renamed, schema()) == ["search.matches[0]: no osm_id", "search.matches[0]: osm not in the schema"]
    assert problems({**ok, "skipped": "0"}, schema()) == ["search.skipped: not integer"]
    assert problems({**ok, "matches": [{**m, "configured": 0}]}, schema()) == ["search.matches[0].configured: not boolean"]
    assert problems({**ok, "matches": [{**m, "osm_id": "node/1"}]}, schema())[0].startswith("search.matches[0].osm_id")


# ------------------------------------------------------------------ the TS game's copies, against its main
def game_text(game_file, *parts):
    with open(game_file("game", *parts), encoding="utf-8") as f:
        return f.read()


def test_the_game_reads_these_build_names(game_file):
    progress = game_text(game_file, "tools", "build_progress.mjs")
    routes = game_text(game_file, "tools", "resort_build_routes.mjs")
    assert f"export const BUILD_WORKFLOW = '{WORKFLOW}';" in routes
    for name in DISPATCH_INPUTS:
        assert f"`{name}=$" in routes, name
    assert "new RegExp(`^Build pack (${SLUG})$`)" in progress
    assert "new RegExp(`^publish/(${SLUG})-v(\\\\d+)$`)" in progress
    assert f"--label', '{PUBLISH_LABEL}'" in routes
    stages = re.search(r"export const STAGES = \[([^\]]*)\]", progress).group(1)
    assert re.findall(r"'([a-z]+)'", stages) == STAGES
    assert set(re.findall(r"by\('([a-z]+)'\)", progress)) == set(JOBS)


def test_the_game_reads_only_search_fields_the_schema_has(game_file):
    picker = game_text(game_file, "src", "ui", "ResortPicker.ts")
    body = re.search(r"export interface SearchMatch \{([^}]*)\}", picker).group(1)
    fields = dict(re.findall(r"(\w+)(\??):", body))
    item = schema()["properties"]["matches"]["items"]
    assert set(fields) <= set(item["properties"])
    assert {k for k, opt in fields.items() if not opt} <= set(item["required"])
    reply = re.search(r"interface SearchReply \{([^}]*)\}", picker).group(1)
    assert set(re.findall(r"(\w+)\??:", reply)) <= set(schema()["properties"])
