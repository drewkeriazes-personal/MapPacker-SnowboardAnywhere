# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

133 attempts logged, 71 failed. Recovered inline: 143 calls; job re-runs: 19; real failures: 45. Retried runs: 12, of them passed in the end: 1 (8%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 315 | 129 | 98 | 31 |
| elevation.nationalmap.gov | 1416 | 36 | 36 | 0 |
| overpass.private.coffee | 15 | 15 | 1 | 14 |
| download.geofabrik.de | 92 | 12 | 0 | 12 |
| lz4.overpass-api.de | 14 | 12 | 2 | 10 |
| libdrive.ethz.ch | 206 | 9 | 1 | 8 |
| tnmaccess.nationalmap.gov | 92 | 6 | 3 | 3 |
| planetarycomputer.microsoft.com | 692 | 2 | 2 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 71 |

**By reason**

| reason | failures |
|---|---|
| unknown (real) | 28 |
| log-unreadable (transient) | 26 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 21 |
| build / fetch | 20 |
| queue / wait for the builds started before this one | 17 |
| probe / data hosts | 8 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

