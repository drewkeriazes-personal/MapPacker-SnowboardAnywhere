# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

136 attempts logged, 72 failed. Recovered inline: 154 calls; job re-runs: 20; real failures: 45. Retried runs: 13, of them passed in the end: 1 (7%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 325 | 136 | 101 | 35 |
| elevation.nationalmap.gov | 1459 | 42 | 42 | 0 |
| libdrive.ethz.ch | 213 | 16 | 1 | 15 |
| overpass.private.coffee | 15 | 15 | 1 | 14 |
| download.geofabrik.de | 95 | 12 | 0 | 12 |
| lz4.overpass-api.de | 14 | 12 | 2 | 10 |
| tnmaccess.nationalmap.gov | 95 | 9 | 4 | 5 |
| planetarycomputer.microsoft.com | 727 | 3 | 3 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 72 |

**By reason**

| reason | failures |
|---|---|
| unknown (real) | 28 |
| log-unreadable (transient) | 27 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / fetch | 21 |
| build / build | 21 |
| queue / wait for the builds started before this one | 17 |
| probe / data hosts | 8 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

