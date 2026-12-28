---
name: office
description: Run this repo's board cards as Build X, one builder subagent per card, each ending in a ready MapPacker PR. Use when Drew says "run the board", "work through epic #n", "office FEAT-n" or "office #n", "send this card to the team", or "office retro" in a MapPacker session.
---

# Office: run the board (MapPacker)

The PR is the gate (Drew, Dec 10): Drew merges every PR by hand, and the PR bot reviews it when it is ready, so nothing before the PR is a gate. You are the lead: you claim cards and hand each one to a builder, which does the whole card as Build X (`docs/BOARD.md` rule 2 in the Unity repo) and leaves a ready PR.

`U` below is the Unity repo, `C:/Users/Drew/Projects/SA_Unity/SnowboardAnywhere_Unity`. It holds what the repos share: the board doc, `card_id.py` and `rm_worktree.mjs`. The builder, the critic and the office tools here are its own, fitted to this repo (FEAT-829): never run its `tools/office/` for a card here.

**Scope:** open cards in this repo except `type: epic`, `status: in progress` and `human assistance requested`. One epic at a time unless Drew names a card or an epic; within it `status: ready` first, then oldest. At most 6 cards in progress, one subagent each (Drew, Dec 28: "increase number of sub agents you can use to 6"). At 6 the usage limit once stopped 4 of 10 runs (the Unity office's retro 1): if it does again, finish the running cards before claiming more.

## Before a card is filed or claimed
1. Pull: `git fetch origin`, and `git pull --ff-only` in the main checkout if it is clean and on `main`.
2. Read the open PRs in all three repos, `gh pr list -R drewkeriazes-personal/<repo>` for `MapPacker-SnowboardAnywhere`, `SnowboardAnywhere_Unity` and `SnowboardAnywhere`. One may already do the card, change its files or change what the pack must hold.
3. Check that the data supports the done-when: open the source (OSM, the resort's list, the raw folder, a built pack) for each resort the card names. If the data can't meet it, fix the card first.
4. If Drew is in the session, talk the approach through with them before a builder starts, and put the outcome on the card. If they are away, go on (rule 2 says when they count as present).

## Loop
1. **Claim** from the main checkout: `node tools/office/claim.mjs next [--epic <ref>]`, or `claim.mjs <n>` for a named card; `--dry-run` lists what is free. It pushes `issue-<n>-office` atomically, so two sessions never get the same card, makes `../wt-mp<n>`, labels the card, opens its draft PR and prints JSON (`was` is the old status label). Exit 3: nothing free, or 6 cards in progress. Exit 4: a leftover branch or folder is in the way, with the command that clears it. Exit 1: a step after the push failed, with the commands left to run.
   **Release** a claim: `gh pr close <pr>`, `git push origin --delete issue-<n>-office`, `node U/tools/rm_worktree.mjs <absolute path of wt-mp<n>>`, put the old status label back and take `status: in progress` off. If the branch holds work, say on the card what was left.
2. **Build:** one `builder` subagent (`.claude/agents/builder.md`) per card, with only this brief and nothing you have not checked:
   ```
   Card: #<n> <title>
   Worktree: <absolute path of wt-mp<n>>
   ```
   For a few cards at once, claim each first, then start the builders in one message. Agent types load when a session starts: if `builder` is missing, start a new session on an up-to-date `main` rather than a `general-purpose` agent, which runs without the guard hook.
3. **Report:** read its result, not its tone. DONE: post the run line on the PR, update the decision queue, remove the worktree with `rm_worktree.mjs`, claim the next. A PR that leaves its card open puts the card's old status label back. BLOCKED on a missing fact: find it and start a fresh builder with it in the brief; otherwise it is on the stop list. The run line's numbers come from the usage the Agent tool reports:
   ```
   gh pr comment <pr> --body "Office run: <minutes> min, <tool uses> tool calls. Cases: <n>, <n> proved to bite. Critic: <n> challenges, <n> taken. Lessons: <each PR bot finding taken, and the rule that should have caught it, or none>."
   ```
4. **End pass**, once, when the batch's builders are DONE. CI is the full check (FEAT-832), and nobody waits for it: run `gh pr checks <pr> --watch --fail-fast` in the background on each PR, claim the next card, and come back only for a red one. It covers the whole test suite, the format against both games and `render-budgets`, so none of them runs on the PC. What is left for the lead:
   - PRs in the batch that change the same files: merge their heads in a detached worktree off `origin/main` and run the test files for what they share. CI only sees each PR merged with `main`.
   - For a change to what a pack holds: what CLAUDE.md > Checks asks for (a real pack on the GPU), or a `Needs Drew:` line. `perf-check` has the size and budget checks.

   Fix a test or fixture failure yourself; a logic fix goes to a fresh builder on that PR with the failing output. Post `End pass: <commit> PASS` on each PR once its checks are green, and send a red check back to it.
5. **Decision queue:** issue #315 holds only what waits on Drew: `node tools/office/queue.mjs --write` rebuilds its body from the PRs, so a taste call or a `Needs Drew:` line belongs in the PR body, and so does what to do after a merge (as a `Needs Drew:` line). It replaces the whole body: anything written there by hand goes. Tell Drew it changed.

## What does not apply here
From rule 2, skip: `Port:` lines and TS parity (`docs/port-decisions.md`, `docs/parity-audit.md`), `docs/wiki-map.md`, `docs/dev/`, the C# conventions, `dotnet` and Unity tests, `check.mjs`, `seed_library.mjs`, golden traces, compare-spot stills, the forest check, and the `GPU round:` line with its `gpu: pending` label (this repo has neither). Instead:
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
When Drew corrects how the team works, change the owning rule file in a normal PR, with the correction quoted. Fold it into the line that already covers the topic; add a line only when none does, and say in the PR which line it went into (Drew, Dec 11: no curator, no new noise). A step every repo runs belongs in the Unity repo's `docs/BOARD.md`, by a PR there; only what differs here lives in this skill, `builder.md`, `critic.md` or `CLAUDE.md`.

"Office retro" is only Drew's call, and never a rules PR per card. For the merged `-office` PRs here since the last retro (`gh pr list --state merged --limit 50 --json number,title,headRefName,mergedAt`), follow the three steps under "Corrections and the retro" in `U/.claude/skills/office/SKILL.md` (gather, audit every fifth, one rules PR), with this repo's mindset, paths and rule files.
