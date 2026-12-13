# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

165 attempts logged, 96 failed. Recovered inline: 222 calls; job re-runs: 38; real failures: 45. Retried runs: 25, of them passed in the end: 1 (4%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 391 | 162 | 126 | 36 |
| elevation.nationalmap.gov | 1786 | 81 | 81 | 0 |
| libdrive.ethz.ch | 246 | 49 | 1 | 48 |
| tnmaccess.nationalmap.gov | 114 | 17 | 7 | 10 |
| overpass.private.coffee | 16 | 16 | 1 | 15 |
| download.geofabrik.de | 114 | 13 | 0 | 13 |
| lz4.overpass-api.de | 15 | 12 | 2 | 10 |
| planetarycomputer.microsoft.com | 893 | 4 | 4 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 96 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 51 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 29 |
| build / fetch | 26 |
| probe / data hosts | 19 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

