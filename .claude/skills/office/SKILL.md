---
name: office
description: Run this repo's board cards as Build X, one builder subagent per card, each ending in a ready MapPacker PR. Use when Drew says "run the board", "work through epic #n", "office FEAT-n" or "office #n", "send this card to the team", or "office retro" in a MapPacker session.
---

# Office: run the board (MapPacker)

The PR is the gate (Drew, Dec 10): Drew merges every PR by hand, and the PR bot reviews it when it is ready, so nothing before the PR is a gate. You are the lead: you claim cards and hand each one to a builder, which does the whole card as Build X (`docs/BOARD.md` rule 2 in the Unity repo) and leaves a ready PR.

`U` below is the Unity repo, `C:/Users/Drew/Projects/SA_Unity/SnowboardAnywhere_Unity`. It holds the shared board doc, `card_id.py`, `rm_worktree.mjs` and the builder and critic definitions. Its `tools/office/claim.mjs`, `queue.mjs` and `check.mjs` work on that repo only: never run them for a card here.

**Scope:** open cards in this repo except `type: epic`, `status: in progress` and `human assistance requested`. One epic at a time unless Drew names a card or an epic; within it `status: ready` first, then oldest. At most 3 cards in progress: at 6 the usage limit stopped 4 of 10 runs (the Unity office's retro 1).

## Before a card is filed or claimed
1. Pull: `git fetch origin`, and `git pull --ff-only` in the main checkout if it is clean and on `main`.
2. Read the open PRs in all three repos, `gh pr list -R drewkeriazes-personal/<repo>` for `MapPacker-SnowboardAnywhere`, `SnowboardAnywhere_Unity` and `SnowboardAnywhere`. One may already do the card, change its files or change what the pack must hold.
3. Check that the data supports the done-when: open the source (OSM, the resort's list, the raw folder, a built pack) for each resort the card names. If the data can't meet it, fix the card first.
4. If Drew is in the session, talk the approach through with them before a builder starts, and put the outcome on the card. If they are away, go on (rule 2 says when they count as present).

## Loop
1. **Claim** from the main checkout, in Bash, in this order. The push is the claim, so nothing comes before it:
   ```
   git ls-remote --heads origin "issue-<n>-*"     # any line: taken, pick another card
   git branch --list "issue-<n>-*"; ls -d ../wt-mp<n>     # any hit: a leftover, look before you go on
   c=$(git commit-tree "origin/main^{tree}" -p origin/main -m "FEAT-<id>: claimed by the agent team ($RANDOM$RANDOM)")
   git push origin "$c:refs/heads/issue-<n>-office"     # rejected: another session won it
   git fetch origin issue-<n>-office
   git worktree add -b issue-<n>-office ../wt-mp<n> origin/issue-<n>-office
   gh issue edit <n> --add-label "status: in progress" --remove-label "<its status label>"     # note which it was
   gh pr create --draft --base main --head issue-<n>-office --title "<card title>" --body "Fixes #<n>"
   gh issue comment <n> --body "Started by the agent team, branch \`issue-<n>-office\`, draft PR <url>."
   ```
   **Release** a claim: `gh pr close <pr>`, `git push origin --delete issue-<n>-office`, `node U/tools/rm_worktree.mjs <absolute path of wt-mp<n>>`, put the old status label back and take `status: in progress` off. If the branch holds work, say on the card what was left.
2. **Build:** `builder` and `critic` are not agent types in this checkout. Start one `general-purpose` agent on `opus` per card, with this brief and nothing you have not checked:
   ```
   Card: drewkeriazes-personal/MapPacker-SnowboardAnywhere#<n> <title>
   Worktree: <absolute path of wt-mp<n>>
   Read, in order: <worktree>/.claude/skills/mountain-mindset/SKILL.md, <worktree>/CLAUDE.md,
   U/.claude/agents/builder.md (your job), U/docs/BOARD.md rule 2, and
   <worktree>/.claude/skills/office/SKILL.md > What does not apply here.
   Edit only inside the worktree or a temp folder. Never open .env, credentials or secrets files.
   ```
   Write `U` out in full. The last line stands in for the builder's guard hook, which only runs for the registered agent type. The builder starts its critic the same way: `general-purpose` on `sonnet`, told to read this repo's mindset, then `U/.claude/agents/critic.md`, with the card and worktree lines.
   For a few cards at once, claim each first, then start the builders in one message.
3. **Report:** read its result, not its tone. DONE: post the run line on the PR, update the decision queue, remove the worktree with `rm_worktree.mjs`, claim the next. A PR that leaves its card open puts the card's old status label back. BLOCKED on a missing fact: find it and start a fresh builder with it in the brief; otherwise it is on the stop list. The run line's numbers come from the usage the Agent tool reports:
   ```
   gh pr comment <pr> --body "Office run: <minutes> min, <tool uses> tool calls. Cases: <n>, <n> proved to bite. Critic: <n> challenges, <n> taken. Lessons: <each PR bot finding taken, and the rule that should have caught it, or none>."
   ```
4. **End pass**, once, when the batch's builders are DONE. In a detached worktree off `origin/main`, merge the PRs' heads and run there:
   - `python -m pytest pipeline/tests`: about 5 minutes on Drew's PC (5 min 5 s on Dec 22: 1,175 passed, 11 skipped), so run it in the background. You may split the test files into groups and run them at the same time; every file must be in one group.
   - `python pipeline/contract.py`: the format against both games' `main`.
   - For a change to what a pack holds: what CLAUDE.md > Checks asks for (a real pack on the GPU), or a `Needs Drew:` line. `perf-check` has the size and budget checks.

   Fix a test or fixture failure yourself; a logic fix goes to a fresh builder on that PR with the failing output. Post `End pass: <commit> PASS` on each PR, watch its CI once (`gh pr checks <pr> --watch`) and send a red check back to it.
5. **Decision queue:** issue #315 holds only what waits on Drew. Rewrite its body by hand on each report (`gh issue edit 315 --body-file <file>`): the ready PRs in merge order (stacked and conflicting ones last), each PR's taste calls and `Needs Drew:` line, what to do after a merge, and the stop-list items. Read it first and keep what is still open. Tell Drew it changed.

## What does not apply here
From `builder.md`, `critic.md` and rule 2, skip: `Port:` lines and TS parity (`docs/port-decisions.md`, `docs/parity-audit.md`), `docs/wiki-map.md`, `docs/dev/`, the C# conventions, `dotnet` and Unity tests, `check.mjs`, `seed_library.mjs`, golden traces, compare-spot stills, the forest check, and the `GPU round:` line with its `gpu: pending` label (this repo has neither). Instead:
- Topics to code: `CLAUDE.md`, `docs/pipeline-scripts.md` and `docs/pack-format.md`.
- Named techniques: this repo's `pipeline-toolbox` skill, not the Unity `gamedev-toolbox`.
- Tests while building: the `pipeline/tests/test_<area>.py` files for what changed.
- Worktrees are `../wt-mp<n>`; `gh` commands run inside the worktree so they hit this repo.

**Never publish a pack, dispatch a workflow or start a fetch as part of a card unless Drew asks.** A card that needs a rebuild says so under `Needs Drew:`.

## Stop list (the only reasons to ping Drew)
- Credentials, secrets, licences or account actions (installing a GitHub App).
- An irreversible or outward action beyond a PR: a new public repo, deleting releases or tags, force-pushing `main`, spending money.

Everything else is decided with a cited source and goes in the PR: taste calls ("taste call, reply to flip it"), large diffs (flagged at the top), GPU renders and rides (`Needs Drew:`). On a stop: add `human assistance requested`, comment the exact action and your recommendation on the card, send a `PushNotification`, and claim the next card.

## Corrections and the retro
When Drew corrects how the team works, change the owning rule file in a normal PR, with the correction quoted. Fold it into the line that already covers the topic; add a line only when none does, and say in the PR which line it went into (Drew, Dec 11: no curator, no new noise). A step every repo runs belongs in the Unity repo's `docs/BOARD.md` or `builder.md`, by a PR there; only what differs here lives in this skill or `CLAUDE.md`.

"Office retro" is only Drew's call, and never a rules PR per card. For the merged `-office` PRs here since the last retro (`gh pr list --state merged --limit 50 --json number,title,headRefName,mergedAt`), follow the three steps under "Corrections and the retro" in `U/.claude/skills/office/SKILL.md` (gather, audit every fifth, one rules PR), with this repo's mindset, paths and rule files.
