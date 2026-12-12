# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

140 attempts logged, 74 failed. Recovered inline: 162 calls; job re-runs: 22; real failures: 45. Retried runs: 14, of them passed in the end: 1 (7%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 337 | 141 | 106 | 35 |
| elevation.nationalmap.gov | 1463 | 44 | 44 | 0 |
| libdrive.ethz.ch | 217 | 20 | 1 | 19 |
| overpass.private.coffee | 15 | 15 | 1 | 14 |
| download.geofabrik.de | 99 | 12 | 0 | 12 |
| tnmaccess.nationalmap.gov | 99 | 12 | 5 | 7 |
| lz4.overpass-api.de | 14 | 12 | 2 | 10 |
| planetarycomputer.microsoft.com | 738 | 3 | 3 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 74 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 29 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 22 |
| build / fetch | 21 |
| queue / wait for the builds started before this one | 17 |
| probe / data hosts | 9 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

