"""FEAT-829: tools/office, the office's claim, decision queue and builder guard. Ported with their tests from the Unity
repo; the claim's git steps run against a bare origin and a clone of it in a temp folder, and nothing calls gh."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

from paths import REPO

OFFICE = os.path.join(REPO, "tools", "office").replace("\\", "/")
CLAIM, QUEUE, GUARD = (f"{OFFICE}/{n}.mjs" for n in ("claim", "queue", "guard"))
BRANCH = "issue-7-office"
NOW = 1_766_000_000_000  # 2025-12-17 UTC, in ms
WT = "C:/Users/x/wt-mp12/"
MAIN = "C:/Users/x/MapPacker-SnowboardAnywhere/"


def call(fn, *args):
    script = (f"import {{ {fn} }} from 'file:///{CLAIM.lstrip('/')}';"
              f"console.log(JSON.stringify({fn}(...{json.dumps(list(args))}) ?? null));")
    out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(out.stderr)
    return json.loads(out.stdout)


class Checkout:
    """A bare origin with one commit on main, and the main checkout cloned from it."""

    def __init__(self, tmp):
        self.origin = os.path.join(tmp, "origin.git")
        self.main = os.path.join(tmp, "main")
        self.worktree = os.path.join(tmp, "wt-mp7")
        self.git(tmp, "init", "-q", "--bare", "-b", "main", self.origin)
        self.git(tmp, "clone", "-q", self.origin, self.main)
        self.commit("a")
        self.git(self.main, "push", "-q", "origin", "HEAD:main")

    @staticmethod
    def git(cwd, *args):
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
               "GIT_COMMITTER_EMAIL": "t@t"}
        return subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, check=True).stdout.strip()

    def commit(self, msg):
        self.git(self.main, "commit", "-q", "--allow-empty", "-m", msg)
        return self.git(self.main, "rev-parse", "HEAD")

    def push_claim(self):
        """What the claim pushes: a new commit on origin/main's tree"""
        self.git(self.main, "fetch", "-q", "origin", "main")
        tree = self.git(self.main, "rev-parse", "origin/main^{tree}")
        commit = self.git(self.main, "commit-tree", tree, "-p", "origin/main", "-m", "claimed")
        self.git(self.main, "push", "-q", "origin", f"{commit}:refs/heads/{BRANCH}")
        return commit

    def state(self):
        return call("localState", self.main, BRANCH, self.worktree)


class LocalStateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.co = Checkout(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_no_local_branch_makes_a_new_one(self):
        self.assertEqual(self.co.state(), {"reset": False})
        claim = self.co.push_claim()
        call("addWorktree", self.co.main, BRANCH, self.co.worktree, False)
        self.assertEqual(self.co.git(self.co.worktree, "rev-parse", "HEAD"), claim)

    def test_a_stale_merged_branch_is_moved_to_the_claim(self):
        # an earlier run's branch: its work merged into main, then main moved on
        self.co.git(self.co.main, "checkout", "-q", "-b", BRANCH)
        old = self.co.commit("earlier run")
        self.co.git(self.co.main, "checkout", "-q", "main")
        self.co.git(self.co.main, "merge", "-q", "--no-ff", "-m", "Merge pull request", BRANCH)
        self.co.commit("later on main")
        self.co.git(self.co.main, "push", "-q", "origin", "HEAD:main")
        self.co.git(self.co.main, "fetch", "-q", "origin", "main")
        self.assertEqual(self.co.state(), {"reset": True})
        claim = self.co.push_claim()
        call("addWorktree", self.co.main, BRANCH, self.co.worktree, True)
        self.assertEqual(self.co.git(self.co.worktree, "rev-parse", "HEAD"), claim)
        self.assertNotEqual(claim, old)
        self.assertEqual(self.co.git(self.co.worktree, "rev-parse", "--abbrev-ref", "@{upstream}"), f"origin/{BRANCH}")

    def test_an_unmerged_branch_stops_the_claim_and_is_left_alone(self):
        self.co.git(self.co.main, "branch", BRANCH)
        self.co.git(self.co.main, "checkout", "-q", BRANCH)
        tip = self.co.commit("work never merged")
        self.co.git(self.co.main, "checkout", "-q", "main")
        stop = self.co.state()["stop"]
        self.assertIn("not on origin/main", stop)
        self.assertIn(f"git branch -D {BRANCH}", stop)
        self.assertEqual(self.co.git(self.co.main, "rev-parse", BRANCH), tip)

    def test_a_branch_checked_out_in_a_live_worktree_stops_the_claim(self):
        held = os.path.join(self.tmp.name, "wt-mp7-old")
        self.co.git(self.co.main, "worktree", "add", "-q", "-b", BRANCH, held)
        stop = self.co.state()["stop"]
        self.assertIn("is checked out in", stop)
        self.assertIn("rm_worktree.mjs", stop)

    def test_a_worktree_whose_folder_is_gone_is_pruned_and_its_branch_reset(self):
        held = os.path.join(self.tmp.name, "wt-mp7-old")
        self.co.git(self.co.main, "worktree", "add", "-q", "-b", BRANCH, held)
        self.co.git(held, "commit", "-q", "--allow-empty", "-m", "earlier run")
        self.co.git(self.co.main, "merge", "-q", "--no-ff", "-m", "Merge", BRANCH)
        self.co.git(self.co.main, "push", "-q", "origin", "HEAD:main")
        self.co.git(self.co.main, "fetch", "-q", "origin", "main")
        shutil.rmtree(held)
        self.assertEqual(self.co.state(), {"reset": True})

    def test_a_non_empty_worktree_folder_stops_the_claim(self):
        os.makedirs(self.co.worktree)
        self.assertEqual(self.co.state(), {"reset": False})  # an empty folder is fine: git fills it
        open(os.path.join(self.co.worktree, "left.txt"), "w").close()
        self.assertIn("already exists", self.co.state()["stop"])

    def test_a_bad_ref_is_an_error_not_merged(self):
        self.co.git(self.co.main, "branch", BRANCH)
        self.co.git(self.co.main, "update-ref", "-d", "refs/remotes/origin/main")
        with self.assertRaises(RuntimeError):
            self.co.state()


class RunStepsTests(unittest.TestCase):
    def run_steps(self, fail_at):
        steps = ",".join(f"{{name:'s{i}',todo:'do s{i}',run:()=>{{if({i}==={fail_at})throw new Error('gh down')}}}}"
                         for i in range(4))
        script = (f"import {{ runSteps }} from 'file:///{CLAIM.lstrip('/')}';"
                  f"console.log(JSON.stringify(runSteps([{steps}])));")
        return json.loads(subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True,
                                         check=True).stdout)

    def test_a_failed_step_reports_what_is_done_and_left(self):
        self.assertEqual(self.run_steps(2), {"done": ["s0", "s1"], "error": "gh down", "left": ["do s2", "do s3"]})

    def test_all_steps_done_leaves_nothing(self):
        self.assertEqual(self.run_steps(-1), {"done": ["s0", "s1", "s2", "s3"], "left": []})


def card(n, epic="#5", *labels):
    return {"number": n, "title": f"Card {n}", "epic": epic, "labels": list(labels)}


class PickEpicTests(unittest.TestCase):
    def pick(self, cards, wanted=None):
        return [c["number"] for c in call("pickEpic", cards, wanted)]

    def test_a_ready_card_comes_first_then_the_oldest(self):
        self.assertEqual(self.pick([card(3), card(9, "#5", "status: ready"), card(1)]), [9, 1, 3])

    def test_an_epic_with_a_ready_card_wins_and_no_epic_is_last(self):
        cards = [card(1, "no epic", "status: ready"), card(2, "#6"), card(8, "#5", "status: ready")]
        self.assertEqual(self.pick(cards), [8])
        self.assertEqual(self.pick(cards[:2]), [2])

    def test_a_named_epic_is_taken_with_or_without_its_hash(self):
        self.assertEqual(self.pick([card(1), card(2, "#6")], "6"), [2])
        self.assertEqual(self.pick([card(1)], "#7"), [])


def run(fn, arg):
    script = (f"import * as q from 'file:///{QUEUE.lstrip('/')}';"
              f"console.log(JSON.stringify(q.{fn}({json.dumps(arg)})));")
    out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def pr(n, base="main", draft=False, body="", labels=(), merged_at=None):
    return {"number": n, "title": f"PR {n}", "draft": draft, "base": {"ref": base}, "head": {"ref": f"issue-{n}"},
            "body": body, "labels": [{"name": l} for l in labels], "merged_at": merged_at}


def issue(n, *labels):
    return {"number": n, "title": f"Card {n}", "labels": [{"name": l} for l in labels]}


class QueueTests(unittest.TestCase):
    def test_stacked_pr_comes_after_the_one_it_sits_on(self):
        order = run("mergeOrder", [pr(9, base="issue-7"), pr(7), pr(8), pr(10, draft=True), pr(11, base="issue-9")])
        self.assertEqual([p["number"] for p in order], [8, 7, 9, 11])

    def test_a_conflicting_pr_goes_last_with_its_stack(self):
        late = dict(pr(3), mergeable_state="dirty")
        order = run("mergeOrder", [late, pr(4, base="issue-3"), pr(5), pr(6, base="issue-5"), pr(7)])
        self.assertEqual([p["number"] for p in order], [7, 5, 6, 3, 4])
        body = run("buildQueue", {"prs": [late], "merged": [], "issues": [], "now": NOW})
        self.assertIn("**#3** PR 3. **Conflicts with its base.**", body)

    def test_decision_lines_skip_none_and_nothing(self):
        got = run("decisionLines", "- Taste call: the name `RunOptions`.\nTaste calls: none.\nNeeds Drew: a ride.\n"
                                   "Needs Drew: nothing on the GPU.\n\nNeeds Drew:\n- one\n- two\n\n## Tuning (taste calls, reply to flip)\nNot checked: Mac.")
        self.assertEqual(got, {"taste": ["Taste call: the name `RunOptions`."], "needs": ["Needs Drew: a ride.", "Needs Drew: one; two"]})

    def test_body_has_every_section(self):
        body = run("buildQueue", {
            "prs": [pr(5, body="Taste call: X.\nNeeds Drew: a look.")],
            "merged": [pr(3, body="- Taste call, reply to flip it: Y.", merged_at="2025-12-16T00:00:00Z"),
                       pr(2, body="Taste call: old.", merged_at="2025-11-01T00:00:00Z")],
            "issues": [issue(11, "human assistance requested")],
            "now": NOW, "days": 7})
        self.assertIn("1. **#5** PR 5.", body)
        self.assertIn("- #5: Taste call: X.", body)
        self.assertIn("- #3 (merged): Taste call, reply to flip it: Y.", body)
        self.assertNotIn("old.", body)
        self.assertIn("- #5: a look.", body)
        self.assertIn("- #11 Card 11", body)

    def test_the_same_ask_on_two_prs_is_listed_once(self):
        body = run("buildQueue", {"prs": [pr(5, body="Needs Drew: a ride."), pr(6, body="Needs Drew: a ride.")],
                                  "merged": [], "issues": [], "now": NOW})
        self.assertIn("- #5, #6: a ride.", body)

    def test_empty_board_says_none(self):
        body = run("buildQueue", {"prs": [], "merged": [], "issues": [], "now": NOW})
        self.assertIn("## Merge order (ready PRs)\nNone.", body)
        self.assertIn("## Stops\nNone.", body)

    def test_publish_prs_are_left_out(self):
        publish = dict(pr(4), head={"ref": "publish/vail-v19"})
        body = run("buildQueue", {"prs": [publish], "merged": [dict(publish, merged_at="2025-12-16T00:00:00Z")],
                                  "issues": [], "now": NOW})
        self.assertNotIn("#4", body)


def guard(tool, **tool_input):
    """Exit code of the guard: 0 allows the call, 2 blocks it"""
    payload = json.dumps({"tool_name": tool, "tool_input": tool_input})
    return subprocess.run(["node", GUARD], input=payload, capture_output=True, text=True).returncode


class GuardTests(unittest.TestCase):
    def test_build_x_commands_pass(self):
        for cmd in ["git commit -m x", "git -C ../wt-mp12 push", "gh pr create --fill", "python -m pytest pipeline/tests/test_parks.py"]:
            self.assertEqual(guard("Bash", command=cmd), 0, cmd)

    def test_edits_stay_in_a_worktree_or_temp(self):
        for path in [WT + "pipeline/x.py", "C:\\Users\\x\\wt-mp323a\\docs\\x.md", "C:/Users/x/AppData/Local/Temp/pr.md",
                     "C:/Users/x/wt-mp556-foot/pipeline/x.py"]:  # a worker's worktree beside its PR's
            self.assertEqual(guard("Write", file_path=path), 0, path)
        self.assertEqual(guard("Edit", file_path=MAIN + "pipeline/x.py"), 2)
        self.assertEqual(guard("Write", file_path=MAIN + "Temp/x.py"), 2)  # a Temp in a checkout
        self.assertEqual(guard("Write", file_path=WT + "../MapPacker-SnowboardAnywhere/x.py"), 2)  # ../ out of a worktree

    def test_secret_files_are_blocked(self):
        self.assertEqual(guard("Read", file_path="C:/x/.env.local"), 2)
        self.assertEqual(guard("Bash", command="cat .env"), 2)
        self.assertEqual(guard("Bash", command="cat secrets.prod.json"), 2)

    def test_another_repos_worktree_is_not_the_builders(self):
        self.assertEqual(guard("Write", file_path="C:/Users/x/wt12/docs/x.md"), 2)
