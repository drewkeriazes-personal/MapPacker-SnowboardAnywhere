# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

138 attempts logged, 73 failed. Recovered inline: 160 calls; job re-runs: 21; real failures: 45. Retried runs: 14, of them passed in the end: 1 (7%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 332 | 140 | 105 | 35 |
| elevation.nationalmap.gov | 1461 | 44 | 44 | 0 |
| libdrive.ethz.ch | 215 | 18 | 1 | 17 |
| overpass.private.coffee | 15 | 15 | 1 | 14 |
| download.geofabrik.de | 97 | 12 | 0 | 12 |
| lz4.overpass-api.de | 14 | 12 | 2 | 10 |
| tnmaccess.nationalmap.gov | 97 | 11 | 4 | 7 |
| planetarycomputer.microsoft.com | 732 | 3 | 3 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 73 |

**By reason**

| reason | failures |
|---|---|
| unknown (real) | 28 |
| log-unreadable (transient) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 22 |
| build / fetch | 21 |
| queue / wait for the builds started before this one | 17 |
| probe / data hosts | 8 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

