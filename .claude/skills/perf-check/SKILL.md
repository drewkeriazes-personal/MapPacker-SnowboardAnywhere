---
name: perf-check
description: Measure what a resort pack costs, in build time per stage, pack size, file and tree counts against the publish ceilings, and the game's render budgets. Use when Drew asks why a build is slow or a pack is big, before and after work on a slow stage, or when a pipeline change adds anything that scales with the resort (trees, tiles, a new layer, a finer grid).
---

# Performance check (the pack's cost)

A pack costs time to build, megabytes to download and work for the game to draw. Measure before and after, on the same resort and raw data. How to build: the `pack-build` skill. A full build is a heavy check: once, at the end (`CLAUDE.md` > Checks).

## Pick the baseline
Look at `pipeline` and `build` in the pack's `meta.json` first. A local `packs/<slug>/` can be months behind the release (on Dec 22 the main checkout's Vail was a Nov 17 build with no tree lines or traffic map). For the published pack's numbers use `reports/<slug>.md`; `catalog.json` has its zip size (`pack.bytes`).

## Build time
- `build_resort.py` prints `[<stage>] done in <n> s` for each stage it runs.
- Inside the build stage, `build_pack.py` starts every log line with the seconds since its start: the gap between two headings (`lidar -> DSM`, `NAIP`, `masks`, `trees`) is that step's time. Tree lines run beside the far tree ring, cover and canopy grid, so those do not add up.
- `traffic.py` and `mogul_turns.py` log their own split.
- In GitHub Actions the run's summary has a time per stage.
- To time one step without a rebuild, run a script that works on a built pack (`docs/pipeline-scripts.md`): `coarse_set.py`, `piste_dir.py`, `canopy.py`, `tree_lines.py`, `traffic.py`. They write into the pack, so use a copy of it outside `packs/`.

No build time budget is enforced. The hard limits are the Actions job timeouts in `build-pack.yml`: 350 minutes on the free runner, 1,440 on Drew's PC.

## Memory
No tool here measures it. The whole resort sits in memory as rasters, and the documented figures are estimates: about 6 GB for Vail (`pack-build`), about 3 GB for its far tree ring (`far_trees.py`), against 16 GB on the free runner (`docs/pc-runner.md`). For a change that adds a raster, work out rows x columns x bytes per cell and say it is a calculation. Watching the process in Task Manager is an observation, so report it as one.

## Size and counts
- `python pipeline/pack_lint.py packs/<slug>` fails over 600 MB, 5,000 files or 80,000 trees per km2 (crowns plus stems), the same check a publish runs. It prints only problems, not the totals.
- `python pipeline/pack_report.py packs/<slug> --out <scratch folder>` writes `report.md` and `report.json`: its Layers table has files and MB per layer, its Numbers table the trees per km2. Without `--out` it overwrites the pack's own report. `--against <old report.json>` compares tree density, rock and canopy only; set the two Layers tables side by side for size.
- A republish that moves a measure in `pipeline/big_change.py` by over 15% fails `publish-check` until `accept-change` is added, so explain such a move in the PR.

The ceilings are about twice the largest pack when they were set. Getting near one is a finding, and raising one is Drew's call.

## What it costs the game
`node tools/ci/local_render_budgets.mjs` in the PR's worktree (clean tree, HEAD already the PR's head, or `--push`) draws the synthetic pack from `main` and from the PR in the TS game, and fails when a scene count is more than 10% over `main`. On a pass it posts its report on the PR. CI does the same on every PR that changes the pipeline, so run it on the PC only when CI can't (FEAT-832).

It does not draw a real resort or the Unity game. Frame time on a real pack is the Unity repo's own `/perf-check`, on Drew's PC: ask for it under `Needs Drew:` when a change adds trees, shrubs, rocks or tiles a rider will see.

## Report
Put before and after in the PR: resort, both `pipeline` commits, the stage times that moved, MB and files for the layers that moved, trees per km2, the render-budgets result, and what was not measured.
