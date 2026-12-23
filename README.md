# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

357 attempts logged, 181 failed, 51 passed on a last good copy. Recovered inline: 381 calls; job re-runs: 86 (the PC's free retry: 1); real failures: 57. Retried runs: 46, of them passed in the end: 4 (8%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 687 | 338 | 248 | 90 |
| libdrive.ethz.ch | 449 | 167 | 1 | 166 |
| elevation.nationalmap.gov | 2689 | 87 | 87 | 0 |
| tnmaccess.nationalmap.gov | 281 | 39 | 17 | 22 |
| overpass.private.coffee | 38 | 38 | 2 | 36 |
| download.geofabrik.de | 281 | 34 | 0 | 34 |
| lz4.overpass-api.de | 34 | 23 | 7 | 16 |
| maps.vk.com | 23 | 9 | 8 | 1 |
| web.archive.org | 281 | 8 | 4 | 4 |
| planetarycomputer.microsoft.com | 1664 | 6 | 6 | 126 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 262 |

**By host**

| host | failures |
|---|---|
| (none) | 180 |
| download.geofabrik.de | 1 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 122 |
| unknown (real) | 29 |
| cancelled (real) | 27 |
| connect (transient) | 1 |
| fetch-incomplete (transient) | 1 |
| build-error (real) | 1 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 61 |
| build / build | 51 |
| build / fetch | 40 |
| queue / wait for the builds started before this one | 18 |
| build /  | 3 |
| build / pc setup | 2 |
| probe / wait for my data-host lane | 2 |
| build / paths | 1 |
| build / publish | 1 |
| build / restore | 1 |

**Mirrors tried last** (`host-tuning.json`: every try failed in their last 3 runs among the last 10): overpass.private.coffee

