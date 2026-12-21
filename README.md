# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

329 attempts logged, 171 failed, 42 passed on a last good copy. Recovered inline: 351 calls; job re-runs: 84; real failures: 48. Retried runs: 44, of them passed in the end: 3 (6%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 640 | 306 | 226 | 80 |
| libdrive.ethz.ch | 425 | 167 | 1 | 166 |
| elevation.nationalmap.gov | 2665 | 87 | 87 | 0 |
| overpass.private.coffee | 36 | 36 | 2 | 34 |
| tnmaccess.nationalmap.gov | 257 | 34 | 13 | 21 |
| download.geofabrik.de | 257 | 30 | 0 | 30 |
| lz4.overpass-api.de | 34 | 23 | 7 | 16 |
| web.archive.org | 257 | 8 | 4 | 4 |
| planetarycomputer.microsoft.com | 1595 | 6 | 6 | 126 |
| maps.vk.com | 16 | 4 | 4 | 0 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 230 |

**By host**

| host | failures |
|---|---|
| (none) | 170 |
| download.geofabrik.de | 1 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 122 |
| unknown (real) | 28 |
| cancelled (real) | 20 |
| connect (transient) | 1 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 61 |
| build / build | 49 |
| build / fetch | 38 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |
| probe / wait for my data-host lane | 1 |

**Mirrors tried last** (`host-tuning.json`: every try failed in their last 3 runs among the last 10): overpass-api.de

