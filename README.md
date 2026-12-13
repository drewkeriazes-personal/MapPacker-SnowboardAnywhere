# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

170 attempts logged, 101 failed. Recovered inline: 225 calls; job re-runs: 43; real failures: 45. Retried runs: 30, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 396 | 166 | 129 | 37 |
| elevation.nationalmap.gov | 1791 | 81 | 81 | 0 |
| libdrive.ethz.ch | 251 | 54 | 1 | 53 |
| tnmaccess.nationalmap.gov | 119 | 17 | 7 | 10 |
| overpass.private.coffee | 17 | 17 | 1 | 16 |
| download.geofabrik.de | 119 | 13 | 0 | 13 |
| lz4.overpass-api.de | 16 | 12 | 2 | 10 |
| planetarycomputer.microsoft.com | 907 | 4 | 4 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 101 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 56 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 29 |
| build / fetch | 26 |
| probe / data hosts | 24 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

