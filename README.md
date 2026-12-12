# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

143 attempts logged, 75 failed. Recovered inline: 176 calls; job re-runs: 23; real failures: 45. Retried runs: 15, of them passed in the end: 1 (6%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 347 | 147 | 112 | 35 |
| elevation.nationalmap.gov | 1542 | 50 | 50 | 0 |
| libdrive.ethz.ch | 222 | 25 | 1 | 24 |
| tnmaccess.nationalmap.gov | 102 | 15 | 7 | 8 |
| overpass.private.coffee | 15 | 15 | 1 | 14 |
| download.geofabrik.de | 102 | 12 | 0 | 12 |
| lz4.overpass-api.de | 14 | 12 | 2 | 10 |
| planetarycomputer.microsoft.com | 767 | 3 | 3 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 75 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 30 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / fetch | 22 |
| build / build | 22 |
| queue / wait for the builds started before this one | 17 |
| probe / data hosts | 9 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

