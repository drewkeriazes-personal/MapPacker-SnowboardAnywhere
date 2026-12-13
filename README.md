# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

163 attempts logged, 94 failed. Recovered inline: 222 calls; job re-runs: 36; real failures: 45. Retried runs: 23, of them passed in the end: 1 (4%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 389 | 162 | 126 | 36 |
| elevation.nationalmap.gov | 1784 | 81 | 81 | 0 |
| libdrive.ethz.ch | 244 | 47 | 1 | 46 |
| tnmaccess.nationalmap.gov | 112 | 17 | 7 | 10 |
| overpass.private.coffee | 16 | 16 | 1 | 15 |
| download.geofabrik.de | 112 | 13 | 0 | 13 |
| lz4.overpass-api.de | 15 | 12 | 2 | 10 |
| planetarycomputer.microsoft.com | 887 | 4 | 4 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 94 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 49 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 29 |
| build / fetch | 26 |
| probe / data hosts | 17 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

